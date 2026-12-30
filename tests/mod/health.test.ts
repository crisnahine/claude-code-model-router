// What a run shows of the models. Where every model works, no run may count against one, whatever the machine is set to.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { cases } from './cases.ts'
import './load.ts'
import { play } from './play.ts'
import type { Call } from '../../plugins/model-router/hooks/core/call.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { meantOf, routeCall } = await import('../../plugins/model-router/hooks/core/call.ts')
const { ran } = await import('../../plugins/model-router/hooks/core/records.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

const NOW = 1_000_000
const COUNT = Number(process.env.SWEEP ?? 8000)
const OWN: Record<string, string> = { 'web-fetch': 'haiku', 'claude-code-guide': 'haiku', 'statusline-setup': 'sonnet' }
const HIDDEN = ['haiku', 'sonnet', 'opus', 'fable', 'claude-opus-4-5-20251101', 'gpt-5', null]

test('no run counts against a model where each one works, also where a file here names a model that nobody could read', () => {
  const seen = { cleared: 0, elsewhere: 0, hidden: 0, several: 0 }
  for (const [n, { user, project, options, env, sources, parent, nested, sessionModel, switched, call }] of cases(COUNT, 31).entries()) {
    const kind = (['subagent', 'subagent', 'subagent', 'teammate', 'workflow'] as const)[n % 5]!
    const { agent, toolInput } = call
    const isHidden = kind === 'subagent' && !!call.definition && n % 7 === 0
    const definition = kind === 'subagent' ? isHidden ? { source: ['user', 'project', 'plugin'][n % 3], name: agent, unread: true } : call.definition : null
    const world = worldOf({ files: { shipped, user, project }, options, env: new Map(env), settings: sources, switched, now: NOW, marks: {} })
    const setup = new Setup(world.from({ parent, nested, sessionModel }))
    const { reg, input: { options: { subagentModel, workflowModel, force, mode } } } = setup
    const routed = routeCall(setup, { ...call, definition, kind, ...world.around } as Call)
    const { facts, decision, answer } = routed
    if (mode !== 'auto' || answer?.deny !== undefined || agent === 'fork') continue

    // What Claude Code runs the call on, by its docs (sub-agents.md, Choose a model), with what stands in the file that nobody here could read.
    const goes = answer?.dropModel ? undefined : answer?.model ?? toolInput.model
    const isOpen = (name: string): boolean => {
      const family = reg.family(name)
      return reg.has(name.toLowerCase()) ? setup.permitted().has(name.toLowerCase()) : family ? setup.lists.permits(family, name) : !facts.blocked.has(name.trim())
    }
    const variable = subagentModel && subagentModel.toLowerCase() !== 'inherit' ? subagentModel : null
    const file = definition?.unread || definition?.modelUnread ? HIDDEN[Math.floor(n / 7) % HIDDEN.length] : definition?.inherits ? 'session' : definition?.model
    const own = definition?.source !== 'builtin' || agent === 'general-purpose' ? file || variable : OWN[agent]
    const chosen = force ? variable : (kind === 'workflow' && workflowModel) || goes || own
    const name = !chosen || chosen === 'session' ? null : isOpen(chosen) ? chosen : variable && isOpen(variable) ? variable : null
    const isExplore = agent === 'Explore' && definition?.source === 'builtin' && !goes && facts.parent === 'fable' // which can run on Opus there
    const byVariable = name !== goes && name !== own
    const moves = byVariable || (name && !reg.has(name.toLowerCase())) ? facts.byVariable.runs : facts.runs
    // To an agent `best` is `opus` and `opusplan` is `sonnet`, `default` is what the account has, a settings file that can't be read may close
    // or move any of them, and modelOverrides may move the version that an alias runs.
    const bare = name?.trim().toLowerCase().split('[')[0]
    const stands = bare === 'best' ? 'opus' : bare === 'opusplan' ? 'sonnet' : null
    const any = facts.unread.length || facts.policyUnread || bare === 'default' ? reg.names : stands ? [facts.byVariable.runs.get(stands) ?? stands] : null
    const targets = reg.has(bare ?? '') || stands ? setup.lists.idsOf(any?.[0] ?? bare!).map(([, to]) => reg.family(to)).filter(to => to !== null) : []
    const family = targets.length ? targets[n % targets.length]! : any ? any[n % any.length]! : name ? moves.get(name.toLowerCase().split('[')[0]!) ?? reg.family(name) : isExplore ? 'opus' : facts.parent
    if (!family || !reg.has(family)) continue

    const alias = goes === toolInput.model || goes === decision.version ? goes : decision.model
    const meant = meantOf(setup, routed, alias)
    seen.hidden += Number(isHidden && !goes)
    seen.several += Number(!!any || !!targets.length)
    if (!meant.asked || setup.isTheirs(meant.asked)) continue // what a project's settings have a say in is never counted
    const before = Object.fromEntries(reg.names.map(one => [one, { fails: 1, substituted: 1 }]))
    const after = ran(before, { ...meant, was: decision.was }, family, family, NOW)
    for (const one of reg.names) assert.ok(!after[one]!.until && after[one]!.substituted! < 2, `${n}: ran on ${family}, and counts against ${one}: ${decision.reason}`)
    seen.cleared += Number(after !== before)
    seen.elsewhere += Number(family !== (decision.model ?? decision.was))
  }
  console.log(`# ${JSON.stringify(seen)}`)
  assert.ok(seen.cleared > COUNT / 4 && seen.elsewhere > COUNT / 100 && seen.hidden > COUNT / 200 && seen.several > COUNT / 200, JSON.stringify(seen))
})

const FORCE = { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }
const variable = (model: string, env = {}) => ({ env: { CLAUDE_CODE_SUBAGENT_MODEL: model, ...env } })
const helper = (model: string) => ({ files: { 'home/.claude/agents/helper.md': `---\nname: helper\ndescription: x\nmodel: ${model}\n---\nWork.\n` } })
const RULE = { 'home/.claude/model-router.json': { agents: { 'general-purpose': { model: 'opus' } } } }
const HELPER = { subagent_type: 'helper' }
const theirs = (source: string) => ({ kind: { offer: { source, provider: { plugin: 'x' } } } })

test('two runs on another family rest a model only where Claude Code would surely have run it', async () => {
  for (const [ranAs, rests, machine, input = {}, how = {}] of [
    ['claude-sonnet-5-6', 'opus', {}, { model: 'opus' }], ['claude-sonnet-5-6', 'opus', variable('opus')], ['claude-sonnet-5-6', 'opus', variable('opus', FORCE), { model: 'haiku' }],
    ['claude-sonnet-5-6', 'opus', variable('best', FORCE)], // the same as opus to Claude Code
    ['claude-sonnet-5-6', 'opus', helper('opus'), HELPER, theirs('userSettings')],
    ['claude-haiku-5-5', 'opus', variable('opus', FORCE), { subagent_type: 'kit:helper' }, theirs('plugin')],
    // The conversation's own ID, which the router sends to keep its 1M window, stands for the family; one that the call names doesn't.
    ['claude-sonnet-5-6', 'opus', { model: 'claude-opus-5-6[1m]', files: RULE }, { model: 'haiku' }], ['claude-haiku-5-5', null, {}, { model: 'claude-opus-5-6' }],
    ['claude-sonnet-5-6', null, { model: 'claude-sonnet-5-6', files: RULE }], // as it would have run had the rule never reached the call
    // The router sends `opus` in place of `default`, but where a variable forces that.
    ['claude-sonnet-5-6', 'opus', variable('default')], ['claude-sonnet-5-6', 'opus', helper('default'), HELPER, theirs('userSettings')], ['claude-sonnet-5-6', null, variable('default', FORCE)],
    ...['opusplan', 'opusplan[1m]', 'claude-opus-4-5-20251101'].flatMap(model => [
      ['claude-sonnet-5-6', null, variable(model)], ['claude-sonnet-5-6', null, variable(model, FORCE)], ['claude-sonnet-5-6', null, helper(model), HELPER, theirs('userSettings')],
    ]),
    // A variable of the person's runs the name on another family, which is what the call was meant for.
    ['claude-haiku-5-5', null, { env: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-haiku-5-5' } }, { model: 'sonnet' }],
    ['claude-haiku-5-5', null, { settings: { user: { modelOverrides: { 'claude-sonnet-5-6': 'claude-haiku-5-5' } } } }, { model: 'sonnet' }],
    // An entry of the project's closes the alias to Claude Code, or may.
    ...['[sonnet', 'claude-sonnet-9-9', `${'x'.repeat(200)}-sonnet`].map(entry => ['claude-opus-5-6', null, { settings: { project: { availableModels: ['sonnet', 'haiku', 'opus', 'fable', entry] } } }, { model: 'sonnet' }] as [string, null, object, object]),
    // The list opens Mythos alone, and the rule's level sends `fable`.
    ['claude-opus-5-6', null, { settings: { user: { availableModels: ['opus', 'claude-mythos-5-2'] } }, files: { ...helper('claude-mythos-5-2').files, 'home/.claude/model-router.json': { agents: { helper: { model: 'claude-mythos-5-2', level: 'frontier' } } } } }, HELPER, theirs('userSettings')],
    ['claude-opus-5-6', null, { model: 'claude-fable-5-2', files: { 'home/.claude/model-router.json': { agents: { Explore: { route: false } } } } }, { subagent_type: 'Explore' }], // by how the person connects
    ['claude-haiku-5-5', null, variable('opus'), { subagent_type: 'kit:helper' }, theirs('plugin')], // its file, which nobody found, may say so
    ['claude-haiku-5-5', null, {}, {}], // on its conversation's model, which works
  ] as [string, string | null, any, any?, any?][]) {
    const { agent, store } = await play(machine)
    for (let n = 0; n < 2; n++) await agent(input, { ...how, runs: () => ranAs })
    const [health = {}] = Object.values(await store.get('health') ?? {}) as Record<string, { until?: number }>[]
    assert.deepEqual(Object.keys(health).filter(name => health[name]!.until), rests ? [rests] : [], JSON.stringify([ranAs, machine, input]))
  }
})

test('a run on an exact version clears nothing that was held against the alias', async () => {
  const s = await play({ model: 'claude-fable-5-2' })
  const fails = "There's an issue with the selected model (claude-opus-5-6). (error type model_not_found, HTTP 404)"
  const until = async () => Object.values(await s.store.get('health') as Record<string, Record<string, { until?: number }>>)[0]!.opus?.until ?? 0
  await s.agent({ model: 'opus', description: 'one' }, { fails })
  await s.agent({ model: 'claude-opus-5-5', description: 'exact' })
  await s.agent({ model: 'opus', description: 'two' }, { fails })
  assert.ok(await until() > 0, 'the second failure of the alias rests it')
  await s.agent({ model: 'claude-opus-5-5', description: 'exact again' })
  assert.ok(await until() > 0, 'and it goes on resting')
})
