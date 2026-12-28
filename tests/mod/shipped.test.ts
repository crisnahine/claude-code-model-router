// The files that ship say what the router does: the agents, the skill, the options, the eval cases and the diagrams of the levels.
import assert from 'node:assert/strict'
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import manifest from '../../plugins/model-router/.claude-plugin/plugin.json' with { type: 'json' }

const { definitionOf } = await import('../../plugins/model-router/hooks/core/agents.ts')
const { build, CHOICES } = await import('../../plugins/model-router/hooks/core/config.ts')
const { routeCall, runOf } = await import('../../plugins/model-router/hooks/core/call.ts')
const { guideOf } = await import('../../plugins/model-router/hooks/core/guide.ts')
const { asksIn } = await import('../../plugins/model-router/hooks/core/lean.ts')
const { HANDOFF } = await import('../../plugins/model-router/hooks/core/notes.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { ARGUMENTS } = await import('../../plugins/model-router/hooks/mod/command.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

const ROOT = resolve(import.meta.dirname, '../..')
const read = (...path: string[]) => readFileSync(join(ROOT, ...path), 'utf8').replaceAll('\r\n', '\n')
/** Text between two runs in a grader's pattern: anything but another run. */
const ANY = String.raw`(?:(?!"resolvedModel")[\s\S])*`
const plugin = (...path: string[]) => read('plugins/model-router', ...path)
/** The model and effort each level runs on, as config/models.json has it. */
const at = Object.fromEntries(Object.entries(shipped.levels).map(([level, { needs, effort }]) => [level, [Object.entries(shipped.models).find(([, { strength }]) => strength >= needs)![0], effort]]))
const world = (options: Record<string, unknown> = {}) => worldOf({ files: { shipped }, options, env: new Map(), settings: { policy: {}, user: {}, project: {}, local: {}, flag: {} }, marks: {}, now: 1 })
const setupOn = (session: string) => new Setup(world().from({ parent: session, nested: false, sessionModel: session }))
type Last = Parameters<typeof routeCall>[1]['last']
/** What a call from a session on `session` goes out with, and the run a redo of it would climb from. */
const runs = (session: string, toolInput: Record<string, string>, last: Last = null) => {
  const { around } = world()
  const setup = setupOn(session)
  const agent = toolInput.subagent_type || 'general-purpose'
  const call = routeCall(setup, { agent, toolInput, definition: definitionOf(agent, { source: 'built-in', description: '' }, []), kind: 'subagent', sessionEffort: 'medium', spawnerEffort: null, turnEffort: null, asked: [], last, ...around })
  const { decision } = call
  return { model: decision.model ?? decision.was, effort: call.answer?.effort ?? toolInput.effort, run: runOf(setup, call) }
}

test('$ goes to function declarations only, since Claude Code silently drops the whole mod for any other', () => {
  const files = ['router.ts', ...['mod', 'view'].flatMap(folder => readdirSync(join(ROOT, 'plugins/model-router/hooks', folder)).map(name => `${folder}/${name}`))].filter(name => name.endsWith('.ts'))
  assert.ok(files.length > 20)
  for (const name of files) assert.doesNotMatch(plugin('hooks', name), /^(?:export )?(?:const|let|var) .*=\s*(?:async )?\(\$[:,)]|\{ \$[,: ]|\.\$[^\w{]/m, name)
})

test('each role agent runs on the model of its work, and those that judge at the effort Claude Code gives it', () => {
  const levels = { scout: 'lookup', verifier: 'lookup', implementer: 'standard', architect: 'complex', reviewer: 'complex' }
  assert.deepEqual(readdirSync(join(ROOT, 'plugins/model-router/agents')).filter(name => name.endsWith('.md')).map(name => name.slice(0, -3)).sort(), Object.keys(levels).sort())
  for (const [name, level] of Object.entries(levels)) {
    const text = plugin('agents', `${name}.md`)
    const { model, effort } = definitionOf(`model-router:${name}`, { source: 'plugin', description: null }, [{ path: `${name}.md`, text }])
    assert.deepEqual([model, effort], level === 'complex' ? [at[level]![0], null] : at[level], name)
    assert.doesNotMatch(/^description: (.*)$/m.exec(text)![1]!, /\b(?:every|any) (?:diff|code change|change)\b/i, `${name} asks to run on every change`)
  }
})

test('the skill\'s table and the architect\'s step give the work the models that the guide gives it', () => {
  const rule = [...guideOf(new Setup(world().from({ parent: 'claude-opus-9', nested: false, sessionModel: 'claude-opus-9' })))!.matchAll(/^- `(\w+)`: (.*)$/gm)].map(([, model, work]) => [model, work])
  assert.equal(rule.length, 2)
  const rows = [...plugin('skills/route/SKILL.md').matchAll(/^\| (To [^|]*) \| `(\w+)` \|/gm)].map(([, work, model]) => [model, work!.replace(/^To/, 'to')])
  assert.deepEqual(rows, rule)
  for (const [model, work] of rule) assert.ok(plugin('agents/architect.md').includes(`\`${model}\` ${work}`), model)
})

test('the skill says what a brief is read for, and the plugin\'s own README what is kept and which prompts are sorted', () => {
  assert.equal(asksIn('Give your findings to ReportFindings.').all, true, 'a brief is read for what an agent is shown')
  assert.match(plugin('skills/route/SKILL.md'), / It never reads the brief to choose a model or an effort\.$/m)
  // The settings hooks keep it as `away` (classic/runs.ts), and `choose` (mod/conversation.ts) asks nothing for a conversation on the session's own model.
  assert.match(plugin('README.md'), /^\*\*What it keeps\.\*\* .* Where mods are blocked, also the command of a check that an agent left running in the background\. No prompt, /m)
  assert.match(plugin('README.md'), / sorts your prompts until your own conversation is on your session's model\. /)
})

test('each option\'s default and choices are those the router takes', () => {
  const fields: Record<string, { type: string; default: unknown; options?: string[]; title: string; description: string }> = manifest.userConfig
  const defaults = Object.fromEntries(Object.entries(fields).map(([name, field]) => [name, field.default]))
  const [none, set] = [world().options, world(defaults).options]
  assert.deepEqual(set, none, 'what /config shows as the default is what an unset option does')
  const models = Object.keys(shipped.models)
  const choices = { routing_mode: ['auto', 'off'], max_tier: ['none', ...models], min_tier: ['none', ...models.slice(1)], agent_effort: ['high', 'medium', 'session'], session_check: ['off', 'ask'], delegation: ['off', 'on'], session_routing: ['off', 'auto', 'always'], session_family: ['none', ...models] }
  for (const [name, one] of Object.entries(CHOICES)) if ('takes' in one) assert.deepEqual([one.takes[0], [...one.takes].sort()], [fields[name]?.default, [...fields[name]?.options ?? []].sort()], `hooks/core/config.ts: CHOICES.${name}`)
  assert.deepEqual(Object.keys(fields).sort(), [...Object.keys(choices), 'verify_gate'].sort())
  const reg = new Setup(world().from({ parent: null, nested: false, sessionModel: null })).reg
  assert.deepEqual(choices.agent_effort.map(most => models.map(name => reg.takesOn(name, most))), [models.map(() => 'high'), ['medium', 'medium', 'medium', 'high'], models.map(() => null)])
  // /config cuts a longer one off in the middle of a word (seen on 2.1.358).
  for (const [name, { description }] of Object.entries(fields)) assert.ok(description.length <= 1024, `${name}: ${description.length} characters`)
  // Its search reads the descriptions too, and lists what it finds in this order. So no option above another one holds that one's title.
  const all = Object.entries(fields)
  for (const [at, [, { title }]] of all.entries()) assert.deepEqual(all.slice(0, at).filter(([, { description }]) => description.toLowerCase().includes(title.toLowerCase())).map(([name]) => name), [], title)
  for (const [name, options] of Object.entries(choices)) {
    assert.deepEqual(fields[name]!.options, options, name)
    // Each choice but the default changes what the router reads.
    for (const value of options) assert.equal(JSON.stringify(world({ [name]: value }).options) !== JSON.stringify(none), value !== fields[name]!.default, `${name}: ${value}`)
  }
})

test('the delegation option and the guide name the numbers in force', () => {
  const numbers = (text: string) => text.match(/\d{1,3}(?:,\d{3})+/g)
  const [after, acted, each] = [HANDOFF.after, HANDOFF.acted, HANDOFF.each].map(n => n.toLocaleString('en-US'))
  assert.deepEqual(numbers(manifest.userConfig.delegation.description), [after, acted, each])
  assert.deepEqual(numbers(/^It comes when the main conversation's own .*$/m.exec(read('docs/GUIDE.md'))![0]), [after, acted, each])
})

test('the user guide lists each option, command, key of an override file, level and role agent as the code has it', () => {
  const guide = read('docs/GUIDE.md')
  /** The rows of the table under a head, each as its cells. */
  const rows = (head: string) => guide.split(`\n${head}\n`)[1]!.split('\n\n')[0]!.split('\n').slice(1).map(row => row.slice(2, -2).split(' | '))
  const words = (cell: string | undefined) => [...cell!.matchAll(/`([^`]+)`/g)].map(([, word]) => word!)
  const fields: Record<string, { default: unknown; options?: string[] }> = manifest.userConfig
  const options = Object.entries(fields).map(([name, one]) => [name, [...new Set([one.default, ...(one.options ?? [true, false])].map(String))]])
  assert.deepEqual(rows('| Option | Values, the default first | What it does |').map(([name, values]) => [words(name)[0], words(values)]), options)
  const commands = rows('| Command | What it does |').flatMap(([command]) => /^`\/model-router( \w+)?/.exec(command!)![1]?.trim() ?? [])
  assert.deepEqual([...new Set(commands)].sort(), ['help', ...new Set(ARGUMENTS.match(/\w+/g)!.filter(word => word !== 'off'))].sort())
  // The code names the keys it takes where it meets one it doesn't.
  const x = { x: 1 }
  const { problems } = build(shipped, { ...x, agents: { a: x }, levels: { lookup: x }, models: { m: x }, unnamed: x })
  const keys = problems.flatMap(text => /is not a known key \((.*)\)/.exec(text)?.[1]!.split(', ') ?? [])
  assert.ok(keys.length > 10, problems.join('\n'))
  const told = guide.split('\n| Key | What it does |\n')[1]!.split('\n\n').slice(0, 2).flatMap(part => words(part)).flatMap(word => word.split('.'))
  assert.deepEqual(keys.filter(key => !told.includes(key)), [])
  assert.deepEqual(rows('| Level | Model | Effort |').map(([level, model, effort]) => [words(level)[0], [model!.toLowerCase(), words(effort)[0]]]), Object.entries(at))
  for (const [cell, , model, effort] of rows('| Agent | For | Model | Effort |')) {
    const agent = words(cell)[0]!
    const file = definitionOf(agent, { source: 'plugin', description: null }, [{ path: 'a.md', text: plugin('agents', `${agent.split(':')[1]}.md`) }])
    assert.deepEqual([model!.toLowerCase(), /^`(\w+)`$/.exec(effort!)?.[1] ?? null], [file.model, file.effort], agent)
  }
  const schemas = (text: string) => [...new Set(text.match(/model-router\.\w+\/\d+/g))].sort()
  assert.deepEqual(schemas(guide), schemas(plugin('hooks/core/usage.ts') + plugin('hooks/core/report.ts')))
})

/** The prompt and what the frontmatter says each of its Agent calls runs on, for every case that tests the routing. */
const routing = () => {
  const folder = join(ROOT, 'plugins/model-router/evals')
  return readdirSync(folder).filter(name => existsSync(join(folder, name, 'prompt.md'))).map(name => ({ name, text: plugin('evals', name, 'prompt.md') }))
    .filter(({ text }) => /^tags: \[.*\brouting\b/m.test(text)).map(({ name, text }) => {
      const wants = [...(/^expected_outcome: "(.*)"$/m.exec(text)?.[1] ?? '').matchAll(/model (\w+)(?:, effort (\w+))?/g)].map(([, model, effort]) => [model!, effort])
      return { name, wants, session: `claude-${/^model: (\w+)$/m.exec(text)![1]}-9`, body: text.slice(text.indexOf('\n---\n') + 5),
        graders: readdirSync(join(folder, name, 'graders')).map(file => plugin('evals', name, 'graders', file)).join('\n') }
    })
}

test('each routing eval case leaves the model open, and expects and grades the one it then runs on', () => {
  const cases = routing()
  assert.ok(cases.length >= 6)
  const ran = new Set<string>()
  for (const { name, wants, session, body, graders } of cases) {
    // A model in the prompt would count as the person's own words, which come before the rule and the router's pick.
    assert.doesNotMatch(body, /\b(?:haiku|sonnet|opus|fable|models?|effort)\b/i, `${name}: the prompt must leave the choice open`)
    const [, family] = /^claude-(\w+)-/.exec(session)!
    const agent = /subagent_type "?([\w:-]+)/.exec(body)![1]!
    const guided = [...guideOf(setupOn(session))!.matchAll(/^- `(\w+)`: /gm)].map(([, model]) => model!)
    let last: Last = null
    const got = [...body.matchAll(/description "([^"]+)"/g)].map(([, description], n) => {
      const [model] = wants[n] ?? []
      // What the rule names a cheaper model for, Claude has to name; the router gives the rest.
      const named = agent === 'general-purpose' && model !== family
      if (named) assert.ok(guided.includes(model!), `${name}: the rule names no ${model}`)
      const run = runs(session, { subagent_type: agent, description: description!, prompt: 'x', ...(named ? { model: model! } : {}) }, last)
      last = run.run
      ran.add(run.model!)
      return [run.model, run.effort]
    })
    assert.deepEqual(got, wants, name)
    const row = wants.map(([model]) => `"resolvedModel": ?"claude-${model}-`)
    assert.ok(graders.includes(`target: trace\npattern: '${row.length > 1 ? `^${ANY}` : ''}${row.join(ANY)}'`), `${name}: no grader checks the model each run was on`)
  }
  assert.deepEqual([...ran].sort(), ['haiku', 'opus', 'sonnet'])
})

test('the diagram of a redo shows what the router does in an Opus session', () => {
  const drawn = [...read('docs/assets/redo-escalation.svg').matchAll(/<text[^>]*>((?:haiku|sonnet|opus|fable), \w+)</g)].map(([, run]) => run)
  const call = { description: 'Redo: x', prompt: 'x', model: 'sonnet' }
  let past = runs('claude-opus-9', { ...call, description: 'x' }).run
  const ran = [['sonnet', 'medium'], ...[1, 2].map(() => {
    past = runs('claude-opus-9', call, past).run
    return [past.model, past.effort ?? 'medium'] // none set: the effort of the session, which is medium in the picture
  })]
  assert.deepEqual(drawn, ran.map(run => run.join(', ')))
})

test('each model-router.json on the guide is taken whole', () => {
  const files = [...read('docs/GUIDE.md').matchAll(/^ *```json\n(.*?)^ *```|`(\{[^`]*\})`/gms)].map(([, block, inline]) => JSON.parse((block ?? inline)!) as Record<string, unknown>)
    .filter(file => 'agents' in file || 'levels' in file || 'unnamed' in file)
  assert.ok(files.length > 4)
  for (const file of files) {
    const { problems, held, registry } = build(shipped, file)
    assert.deepEqual([problems, held], [[], []], JSON.stringify(file))
    if ('unnamed' in file) assert.deepEqual(registry.data.unnamed, file.unnamed)
  }
})
