// The files that ship say what the router does: the agents, the skill, the options, the eval cases and the diagrams of the levels.
import assert from 'node:assert/strict'
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import manifest from '../../plugins/model-router/.claude-plugin/plugin.json' with { type: 'json' }

const { definitionOf } = await import('../../plugins/model-router/hooks/core/agents.ts')
const { routeCall, runOf } = await import('../../plugins/model-router/hooks/core/call.ts')
const { LEVELS } = await import('../../plugins/model-router/hooks/core/levels.ts')
const { HANDOFF } = await import('../../plugins/model-router/hooks/core/notes.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

const ROOT = resolve(import.meta.dirname, '../..')
const read = (...path: string[]) => readFileSync(join(ROOT, ...path), 'utf8').replaceAll('\r\n', '\n')
const plugin = (...path: string[]) => read('plugins/model-router', ...path)
/** The model and effort each level runs on, as config/models.json has it. */
const at = Object.fromEntries(Object.entries(shipped.levels).map(([level, { needs, effort }]) => [level, [Object.entries(shipped.models).find(([, { strength }]) => strength >= needs)![0], effort]]))
const world = (options: Record<string, unknown> = {}) => worldOf({ files: { shipped }, options, env: new Map(), settings: { policy: {}, user: {}, project: {}, local: {}, flag: {} }, marks: {}, now: 1 })
type Last = Parameters<typeof routeCall>[1]['last']
/** What a call from a session on `session` goes out with, and the run a redo of it would climb from. */
const runs = (session: string, toolInput: Record<string, string>, last: Last = null) => {
  const { from, around } = world()
  const setup = new Setup(from({ parent: session, nested: false, sessionModel: session }))
  const agent = toolInput.subagent_type || 'general-purpose'
  const call = routeCall(setup, { agent, toolInput, definition: definitionOf(agent, { source: 'built-in', description: '' }, []), kind: 'subagent', sessionEffort: 'medium', spawnerEffort: null, turnEffort: null, asked: null, last, ...around })
  const { decision } = call
  return { model: decision.model ?? decision.was, effort: call.answer?.effort ?? toolInput.effort, run: runOf(setup, call) }
}

test('each role agent carries the model and effort of its level, which holds with the router off', () => {
  const levels = { scout: 'lookup', verifier: 'lookup', implementer: 'standard', architect: 'complex', reviewer: 'complex' }
  assert.deepEqual(readdirSync(join(ROOT, 'plugins/model-router/agents')).filter(name => name.endsWith('.md')).map(name => name.slice(0, -3)).sort(), Object.keys(levels).sort())
  for (const [name, level] of Object.entries(levels)) {
    const text = plugin('agents', `${name}.md`)
    const { model, effort } = definitionOf(`model-router:${name}`, { source: 'plugin', description: null }, [{ path: `${name}.md`, text }])
    assert.deepEqual([model, effort], at[level], name)
    assert.doesNotMatch(/^description: (.*)$/m.exec(text)![1]!, /\b(?:every|any) (?:diff|code change|change)\b/i, `${name} asks to run on every change`)
  }
})

test('the skill\'s table and the architect\'s step name each level\'s model and effort', () => {
  const three = [at.lookup, at.standard, at.complex]
  assert.deepEqual([...plugin('skills/route/SKILL.md').matchAll(/\| `(haiku|sonnet|opus|fable)` \| `(\w+)` \|/g)].map(([, ...pair]) => pair), three)
  assert.deepEqual([...plugin('agents/architect.md').matchAll(/`(haiku|sonnet|opus|fable)` at `(\w+)`/g)].map(([, ...pair]) => pair), three)
})

test('each option\'s default and choices are those the router takes', () => {
  const fields: Record<string, { type: string; default: unknown; options?: string[] }> = manifest.userConfig
  const defaults = Object.fromEntries(Object.entries(fields).map(([name, field]) => [name, field.default]))
  const [none, set] = [world().options, world(defaults).options]
  assert.deepEqual(set, none, 'what /config shows as the default is what an unset option does')
  const models = Object.keys(shipped.models)
  const choices = { routing_mode: ['auto', 'off'], max_tier: ['none', ...models], min_tier: ['none', ...models.slice(1)], session_check: ['ask', 'off'], delegation: ['strict', 'on', 'off'], session_family: ['none', ...models] }
  assert.deepEqual(Object.keys(fields).sort(), [...Object.keys(choices), 'verify_gate'].sort())
  for (const [name, options] of Object.entries(choices)) {
    assert.deepEqual(fields[name]!.options, options, name)
    // Each choice but the default changes what the router reads.
    for (const value of options) assert.equal(JSON.stringify(world({ [name]: value }).options) !== JSON.stringify(none), value !== fields[name]!.default, `${name}: ${value}`)
  }
})

test('the delegation option and the site name the numbers in force', () => {
  const numbers = (text: string) => text.match(/\d{1,3}(?:,\d{3})+/g)
  const [after, acted, each] = [HANDOFF.after, HANDOFF.acted, HANDOFF.each].map(n => n.toLocaleString('en-US'))
  assert.deepEqual(numbers(manifest.userConfig.delegation.description), [after, acted, each])
  assert.deepEqual(numbers(/<tr><td><code>delegation<\/code><\/td>.*?<\/tr>/.exec(read('site/index.html'))![0]), [after, acted])
})

test('each routing eval case runs its call on the model and effort it expects, and grades both', () => {
  const folder = join(ROOT, 'plugins/model-router/evals')
  const cases = readdirSync(folder).filter(name => existsSync(join(folder, name, 'prompt.md')))
    .map(name => ({ name, text: plugin('evals', name, 'prompt.md') })).filter(({ text }) => /^tags: \[.*\brouting\b/m.test(text))
  assert.ok(cases.length >= 5)
  for (const { name, text } of cases) {
    const want = /^expected_outcome: "model (\w+), effort (\w+)"$/m.exec(text)?.slice(1)
    assert.ok(want, `${name}: expected_outcome must read 'model M, effort E'`)
    const [, session] = /^model: (\w+)$/m.exec(text)!
    const body = text.slice(text.indexOf('\n---\n') + 5)
    const pinned = /description "([^"]+)"(?:, model "(\w+)")?(?:, effort "(\w+)")?/.exec(body)
    assert.ok(pinned, `${name}: the prompt must pin the Agent call's description, model and effort`)
    const [, description, model, effort] = pinned
    const agent = /subagent_type ([\w:-]+)/.exec(body)?.[1]
    const graders = readdirSync(join(folder, name, 'graders')).map(file => plugin('evals', name, 'graders', file)).join('\n')
    assert.ok(graders.includes(`claude-${want[0]}-`), `${name}: no grader checks the model the subagent ran on`)
    for (const [key, value, form] of [['model', model, `(?:claude-)?${model}`], ['effort', effort, `${effort}"`]] as const) {
      assert.ok(graders.includes(value ? String.raw`"${key}"\s*:\s*"${form}` : `'"${key}"\\s*:'\nmin: 0\nmax: 0`), `${name}: no grader checks the ${key} the call names`)
    }
    const got = runs(`claude-${session}-9`, { description: description!, prompt: 'the case\'s brief', ...(agent ? { subagent_type: agent } : {}), ...(model ? { model } : {}), ...(effort ? { effort } : {}) })
    assert.deepEqual([got.model, got.effort], want, name)
  }
})

test('the redo case climbs from Haiku at medium to Haiku at high, then to Sonnet', () => {
  const calls = [...plugin('evals/route-redo-escalates/prompt.md').matchAll(/description "([^"]+)", model "(\w+)", effort "(\w+)"/g)]
  let last: Last = null
  const ran = calls.map(([, description, model, effort]) => {
    const got = runs('claude-opus-9', { subagent_type: 'general-purpose', description: description!, model: model!, effort: effort!, prompt: 'x' }, last)
    last = got.run
    return [got.model, got.effort]
  })
  assert.deepEqual(ran, [['haiku', 'medium'], ['haiku', 'high'], ['sonnet', 'medium']])
})

test('the diagrams of the levels and of a redo show what the router does', () => {
  const words = (name: string) => [...read('docs/assets', name).matchAll(/<text[^>]*>([^<]*)/g)].map(([, text]) => text!.trim()).join(' ').toLowerCase()
  const ladder = words('ladder.svg')
  for (const level of LEVELS) assert.ok(ladder.includes([level, ...at[level]!].join(' ')), level)
  assert.ok(ladder.includes('the pick moves to the strongest usable model under it, else the next one up'))
  const redo = words('redo-escalation.svg')
  const first = runs('claude-opus-9', { description: 'x', prompt: 'x', model: 'haiku', effort: 'medium' }).run
  const second = runs('claude-opus-9', { description: 'Redo: x', prompt: 'x', model: 'haiku', effort: 'medium' }, first).run
  const third = runs('claude-opus-9', { description: 'Redo: x', prompt: 'x', model: 'haiku', effort: 'medium' }, second).run
  assert.ok(redo.includes(`lookup, ${at.lookup!.join(', ')}`))
  assert.ok(redo.includes(`${second.model}, ${second.effort}`))
  assert.ok(redo.includes(`${third.level}, ${third.model}, ${third.effort}`), JSON.stringify(third))
})
