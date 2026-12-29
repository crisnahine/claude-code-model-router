// The hold on one request of an agent: what it goes out on under the user's limits.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import type { Raw } from '../../plugins/model-router/hooks/core/world.ts'

const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { blindStop, closedStep, holdStep } = await import('../../plugins/model-router/hooks/core/steps.ts')

const EMPTY = { policy: {}, user: {}, project: {}, local: {}, flag: {} }
const [HAIKU, SONNET, OPUS, FABLE] = ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6', 'claude-fable-5-2'] as const
type Case = { project?: object; cap?: string; floor?: string; family?: string; session?: string | null; settings?: Raw['settings']; env?: Record<string, string>; marks?: Raw['marks'] }
type Asked = { model: string; first?: string | null; sent?: string | null; again?: boolean }

function held({ project, cap, floor, family, session = OPUS, settings = {}, env = {}, marks = {} }: Case, { model, first = null, sent = null, again = false }: Asked) {
  const options = { max_tier: cap, min_tier: floor, session_family: family }
  const world = worldOf({ files: { shipped, project }, options, env: new Map(Object.entries(env)), settings: { ...EMPTY, ...settings }, marks, now: 1 })
  return holdStep(new Setup(world.from({ parent: session, nested: false, sessionModel: session })), world, { model, first, sent, again })
}
/** The model a request goes out on, `null` where it is left, `'stopped'` where it is answered. */
const goes = (at: Case, asked: Asked | string): string | null => {
  const found = held(at, typeof asked === 'string' ? { model: asked } : asked)
  return found && ('model' in found ? found.model : 'stopped')
}

test('a request outside the limits goes to the nearest tier inside them', () => {
  assert.equal(goes({ cap: 'sonnet' }, OPUS), 'sonnet')
  assert.equal(goes({ cap: 'haiku' }, FABLE), 'haiku')
  assert.equal(goes({ cap: 'opus' }, 'claude-mythos-5-2'), 'opus')
  assert.equal(goes({ floor: 'opus' }, HAIKU), 'opus')
  assert.equal(goes({ cap: 'opus', floor: 'sonnet' }, HAIKU), 'sonnet')
  assert.equal(goes({ cap: 'opus', floor: 'sonnet' }, FABLE), 'opus')
  for (const model of [HAIKU, SONNET, 'us.anthropic.claude-sonnet-4-6', 'haiku']) assert.equal(goes({ cap: 'sonnet' }, model), null, model)
  assert.equal(goes({}, FABLE), null)
})

test('a request goes to a model that rests after failed calls only where no other is inside the limits', () => {
  const marks = { opus: { until: 9 }, haiku: { until: 9 } }
  assert.equal(goes({ cap: 'opus', session: FABLE, marks }, FABLE), 'sonnet')
  assert.equal(goes({ cap: 'opus', marks }, FABLE), 'opus', 'the one its conversation runs on never rests')
  assert.equal(goes({ cap: 'opus', floor: 'opus', session: FABLE, marks }, FABLE), 'opus', 'and not under the floor')
  assert.equal(goes({ floor: 'sonnet', marks: { sonnet: { until: 9 } } }, HAIKU), 'opus')
  assert.equal(goes({ floor: 'sonnet', marks: { sonnet: { until: 9 } }, project: { models: { titan: { strength: 2.5, cost: 1 } } } }, HAIKU), 'opus', 'and to no name that only a project ranks')
  assert.equal(goes({ cap: 'haiku', marks }, FABLE), 'haiku')
})

test('a model nothing places counts as the strongest under a cap, and is left under a floor alone', () => {
  assert.equal(goes({ cap: 'sonnet' }, 'gpt-5'), 'sonnet')
  assert.equal(goes({ cap: 'fable' }, 'gpt-5'), null)
  assert.equal(goes({ floor: 'opus' }, 'gpt-5'), null)
  assert.equal(goes({ cap: 'sonnet', project: { models: { titan: { strength: 1 } } } }, 'titan'), 'sonnet', 'a project\'s word for its strength')
  // The user's own settings say which family a deployment is.
  assert.equal(goes({ cap: 'sonnet', settings: { user: { modelOverrides: { [SONNET]: 'my-deployment' } } } }, 'my-deployment'), null)
  assert.equal(goes({ cap: 'sonnet', settings: { project: { modelOverrides: { [SONNET]: 'my-deployment' } } } }, 'my-deployment'), 'haiku')
  // session_family speaks for the session's own model alone.
  assert.equal(goes({ cap: 'sonnet', family: 'sonnet', session: 'my-deployment' }, 'my-deployment'), null)
  assert.equal(goes({ cap: 'sonnet', family: 'sonnet', session: 'my-deployment' }, 'other-deployment'), 'sonnet')
  // An answer names a model without the [1m] that the session has.
  for (const [session, model] of [['my-deployment[1m]', 'my-deployment'], ['my-deployment', 'my-deployment[1m]']] as const) {
    assert.deepEqual([goes({ cap: 'sonnet', family: 'sonnet', session }, model), goes({ floor: 'sonnet', family: 'haiku', session }, model)], [null, 'sonnet'], session)
  }
})

test('under a limit no request goes out on a name nobody can rank that only a folder\'s modelOverrides gives, nor on an alias that runs it', () => {
  const [small, large, huge] = [{ [HAIKU]: 'team-small' }, { [SONNET]: 'team-large' }, { [OPUS]: 'team-xl', [FABLE]: 'team-xxl' }]
  const on = (project: object, limit: Case = { cap: 'sonnet' }, more: Raw['settings'] = {}): Case => ({ ...limit, settings: { project: { modelOverrides: project }, ...more } })
  for (const model of [SONNET, OPUS, 'sonnet', 'team-large']) assert.equal(goes(on(large), model), 'haiku', model)
  assert.equal(goes(on(large), HAIKU), null)
  assert.equal(goes(on(large, { cap: 'opus' }), 'team-large'), 'opus')
  for (const model of [HAIKU, SONNET, OPUS, 'team-small', 'team-large']) {
    assert.deepEqual(held(on({ ...small, ...large }), { model }), { answer: "Model Router: max_tier is sonnet, and modelOverrides in this folder's .claude/settings.json runs haiku on team-small, a name the router can't rank, so no model is sure to run at "
      + "or under it and this agent stopped. Ask the user to add that entry to modelOverrides in their own settings.json if the name stands for haiku, or else to take it out of this folder's settings." }, model)
  }
  assert.equal(goes(on(large), { model: 'team-large', first: OPUS, sent: 'haiku', again: true }), 'stopped', 'and a request sent again takes no such name either')
  // Under min_tier alone such a name counts as below it, as when a call starts.
  for (const model of [SONNET, 'team-large']) assert.equal(goes(on(large, { floor: 'sonnet' }), model), 'opus', model)
  for (const model of ['team-large', 'team-xl', HAIKU]) assert.deepEqual(held(on({ ...large, ...huge }, { floor: 'opus' }), { model }), { answer: "Model Router: min_tier is opus, and modelOverrides in this folder's .claude/settings.json runs opus on team-xl, a name the router can't rank, so no "
    + "model is sure to run from it up to opus and this agent stopped. Ask the user to add that entry to modelOverrides in their own settings.json if the name stands for opus, or else to take it out of this folder's settings." })
  assert.equal(goes(on(large, { floor: 'opus' }, { policy: { availableModels: ['sonnet', 'team-large'] } }), 'team-large'), null, 'where the lists alone leave no other it goes on, as any does')
  assert.equal(goes(on(large, { floor: 'sonnet' }), 'gpt-5'), null, 'a name of no entry is left')
  assert.equal(goes(on(large, { cap: 'fable' }), 'team-large'), null, 'and under the highest max_tier each may run')
  assert.equal(goes(on(large, { cap: 'fable', floor: 'sonnet' }), 'team-large'), 'opus', 'but over a min_tier too')
  // One that Claude Code moved along a fallback chain takes no such model from it.
  const chained = (...fallbackModel: string[]) => on(large, { cap: 'sonnet' }, { user: { fallbackModel } })
  assert.equal(goes(chained('sonnet'), { model: 'team-large', first: OPUS, sent: 'haiku' }), 'stopped')
  assert.equal(goes(chained('sonnet', 'haiku'), { model: 'team-large', first: SONNET }), 'haiku')
  // With no limit, where the person or their organization gives it, and where Claude Code passes over the entry, it counts as its key's.
  const all = { ...small, ...large, ...huge }
  for (const model of [SONNET, 'team-large']) {
    assert.equal(goes(on(all, {}), model), null)
    for (const limit of [{ cap: 'sonnet' }, { floor: 'sonnet' }]) for (const source of ['user', 'policy']) assert.equal(goes(on(all, limit, { [source]: { modelOverrides: all } }), model), null, source)
  }
  for (const policy of [{ availableModels: ['haiku', 'sonnet', 'opus'] }, { deniedModels: ['team-large'] }]) assert.equal(goes(on(large, { cap: 'sonnet' }, { policy }), OPUS), 'haiku', 'a project\'s, also where Claude Code would pass over it')
})

test('under a limit no request goes out on a name nobody can rank that only a folder\'s variable for a family gives, nor on an alias that runs it', () => {
  const [small, large, top] = [{ ANTHROPIC_DEFAULT_HAIKU_MODEL: 'team-small' }, { ANTHROPIC_DEFAULT_SONNET_MODEL: 'team-large' }, { ANTHROPIC_DEFAULT_OPUS_MODEL: 'team-xl', ANTHROPIC_DEFAULT_FABLE_MODEL: 'team-xxl' }]
  const on = (env: Record<string, string>, limit: Case = { cap: 'sonnet' }, more: Raw['settings'] = {}): Case => ({ ...limit, env, settings: { project: { env }, ...more } })
  for (const model of [OPUS, 'sonnet', 'team-large']) assert.equal(goes(on(large), model), 'haiku', model)
  for (const model of [HAIKU, SONNET]) assert.equal(goes(on(large), model), null, `${model}: a variable moves no ID`)
  assert.equal(goes(on(large, { cap: 'sonnet', marks: { sonnet: { ranAs: SONNET } } }), OPUS), SONNET, 'so the ID Sonnet ran as before goes out')
  assert.deepEqual(held(on({ ...small, ...large }), { model: 'team-large' }), { answer: "Model Router: max_tier is sonnet, and ANTHROPIC_DEFAULT_HAIKU_MODEL in this folder's .claude/settings.json runs haiku on team-small, a name the router can't rank, so no model is "
    + "sure to run at or under it and this agent stopped. Ask the user to set ANTHROPIC_DEFAULT_HAIKU_MODEL to that name in their own settings.json too if the name stands for haiku, or else to take it out of this folder's settings." })
  assert.equal(goes(on(large, { floor: 'sonnet' }), 'team-large'), 'opus')
  assert.match((held({ ...on({ ...large, ...top }, { floor: 'opus' }), session: SONNET }, { model: 'team-large' }) as { answer: string }).answer, /min_tier is opus, and ANTHROPIC_DEFAULT_OPUS_MODEL in this folder's \.claude\/settings\.json runs opus on team-xl, /)
  const all = { ...small, ...large, ...top }
  assert.equal(goes(on(all, {}), 'team-large'), null)
  for (const limit of [{ cap: 'sonnet' }, { floor: 'sonnet' }]) for (const source of ['user', 'policy']) assert.equal(goes(on(all, limit, { [source]: { env: all } }), 'team-large'), null, source)
})

test('an override moves the one ID it names, and a variable the alias alone', () => {
  const stronger = { settings: { user: { modelOverrides: { 'claude-haiku-4-5-20251001': OPUS, 'claude-sonnet-5-5': OPUS } } } }
  assert.equal(goes({ cap: 'sonnet', ...stronger }, SONNET), null)
  assert.equal(goes({ cap: 'haiku', ...stronger }, 'claude-haiku-4-5-20251001'), 'stopped', 'the alias may run the version that override moves')
  assert.equal(goes({ cap: 'haiku', ...stronger }, 'claude-haiku-4-5'), null, 'the ID as the key spells it, and no other form of it')
  assert.equal(goes({ cap: 'haiku', ...stronger }, HAIKU), null)
  const weaker = { settings: { user: { modelOverrides: { [OPUS]: HAIKU } } } }
  assert.equal(goes({ floor: 'sonnet', ...weaker }, OPUS), 'sonnet')
  const pinned = { env: { ANTHROPIC_DEFAULT_FABLE_MODEL: HAIKU } }
  assert.equal(goes({ cap: 'sonnet', ...pinned }, FABLE), 'sonnet')
  assert.equal(goes({ cap: 'sonnet', ...pinned }, 'fable'), 'sonnet', 'a bare word goes out as it stands')
  assert.equal(goes({ floor: 'sonnet', env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: OPUS } }, 'haiku'), 'sonnet')
  assert.equal(goes({ cap: 'sonnet', ...pinned }, 'default'), 'sonnet')
  assert.equal(goes({ cap: 'sonnet', env: { ANTHROPIC_DEFAULT_OPUS_MODEL: HAIKU } }, 'best'), null)
})

test('an override that a deny entry makes Claude Code pass over moves nothing, however many a project puts before it', () => {
  const junk = Object.fromEntries(Array.from({ length: 400 }, (_, i) => [`claude-haiku-4-${i}`, 'claude-haiku-4-5']))
  const at = (limit: Case, more: object, deny = ['claude-haiku-4-5']) => ({ ...limit, settings: { policy: { deniedModels: deny }, project: { modelOverrides: { ...more, 'claude-fable-5-1': 'claude-haiku-4-5', 'claude-haiku-4-5-20251001': FABLE } } } })
  for (const more of [{}, junk]) {
    assert.equal(goes(at({ cap: 'sonnet' }, more), 'claude-fable-5-1'), 'sonnet')
    assert.equal(goes(at({ floor: 'sonnet' }, more, [FABLE]), 'claude-haiku-4-5-20251001'), 'sonnet')
  }
  const [{ settings: { project } }] = [at({}, junk)]
  assert.equal(goes({ cap: 'sonnet', settings: { user: project } }, 'claude-fable-5-1'), null, 'with nothing denied each one of the person\'s counts')
  assert.equal(goes({ cap: 'sonnet', settings: { project } }, 'claude-fable-5-1'), 'sonnet', 'and none of a project\'s takes a model under max_tier')
})

test('beside a variable for the family no override\'s name goes out, since the alias goes by the variable', () => {
  const at = (env: Record<string, string>) => goes({ cap: 'sonnet', env, settings: { user: { env, modelOverrides: { 'claude-sonnet-5-5': SONNET } }, policy: { deniedModels: ['claude-sonnet-4-6'] } } }, OPUS)
  assert.deepEqual([at({ ANTHROPIC_DEFAULT_SONNET_MODEL: OPUS }), at({})], ['haiku', 'claude-sonnet-5-5'])
})

test('the name sent is one the lists permit, and with none the agent stops only over the cap', () => {
  const listed = (...availableModels: string[]): Case => ({ settings: { policy: { availableModels } } })
  assert.equal(goes({ cap: 'sonnet', ...listed(OPUS, 'claude-sonnet-5-5') }, OPUS), 'claude-sonnet-5-5')
  assert.equal(goes({ cap: 'sonnet', ...listed('opus', 'haiku') }, OPUS), 'haiku')
  assert.equal(goes({ cap: 'haiku', ...listed('opus', 'claude-haiku-5'), marks: { haiku: { ranAs: HAIKU } } }, OPUS), HAIKU, 'one that ran, since no model may have the major version alone as its ID')
  assert.equal(goes({ cap: 'opus', floor: 'opus', ...listed('fable', 'haiku', 'sonnet') }, FABLE), 'sonnet')
  const none = held({ cap: 'sonnet', ...listed('opus') }, { model: OPUS })
  assert.match((none as { answer: string }).answer, /^Model Router: no model is sure to run at or under max_tier/)
  assert.equal(goes({ floor: 'opus', ...listed('haiku') }, HAIKU), null)
})

test('no request goes out on an alias that an odd entry closes, since Claude Code drops it and keeps the model over the cap, and with a project\'s on none that has its name in one', () => {
  const from = (source: string) => (...entries: string[]) => goes({ cap: 'sonnet', settings: { [source]: { availableModels: ['sonnet', 'haiku', 'opus', 'fable', ...entries] } } }, FABLE)
  const [at, mine] = ['project', 'user'].map(from) as [ReturnType<typeof from>, ReturnType<typeof from>]
  const junk = Array.from({ length: 200 }, (_, i) => `x${i}`)
  for (const entries of [['[sonnet'], ['x[1m]sonnet'], ['\u001fsonnet'], [`${'x'.repeat(200)}-sonnet`], [...junk, 'my-sonnet']]) assert.deepEqual([at(...entries), mine(...entries)], ['haiku', 'haiku'], entries.at(-1)!.slice(-12))
  for (const entry of ['sonnet[x]', 'sonnetsonnet', 'sonnet5']) assert.deepEqual([at(entry), mine(entry)], ['haiku', 'sonnet'], entry)
})

test('an alias goes out only where no deny entry names a version it may run, since Claude Code drops a blocked one and keeps the model over the cap', () => {
  const at = (deniedModels: string[], more: Case = {}) => goes({ cap: 'sonnet', ...more, settings: { policy: { deniedModels } } }, OPUS)
  const ranAs = (id: string): Case => ({ marks: { sonnet: { ranAs: id } } })
  assert.deepEqual([at([SONNET]), at(['opus', 'best']), at(['haiku', SONNET])], ['haiku', 'sonnet', 'stopped'])
  assert.equal(at([SONNET], ranAs('claude-sonnet-5-5')), 'claude-sonnet-5-5', 'the one the family last ran as')
  assert.equal(at([SONNET], ranAs(SONNET)), 'haiku')
  assert.equal(at([SONNET], ranAs('not a plain name')), 'haiku')
  assert.equal(at(['claude-sonnet-5-5'], { session: SONNET }), SONNET, 'the session\'s own')
})

test('a deployment that modelOverrides gives goes out only where deniedModels blocks neither its name nor the model it runs', () => {
  const at = (...deniedModels: string[]) => goes({ cap: 'sonnet', settings: { user: { availableModels: ['my-sonnet', 'opus', 'haiku'], modelOverrides: { [SONNET]: 'my-sonnet' } }, policy: { deniedModels } } }, OPUS)
  assert.deepEqual([at(), at('my-sonnet'), at(SONNET)], ['my-sonnet', 'haiku', 'haiku'])
})

test('beside a deployment\'s name that has the family\'s in it a listed version goes out and never the alias, which Claude Code drops there', () => {
  for (const source of ['policy', 'user', 'project']) {
    const at = (...availableModels: string[]) => goes({ cap: 'sonnet', settings: { [source]: { availableModels } } }, OPUS)
    assert.deepEqual([at('my-sonnet', 'claude-sonnet-5-5', 'opus', 'haiku'), at('my-sonnet', 'sonnet', 'opus', 'haiku')], ['claude-sonnet-5-5', 'haiku'], source)
  }
})

test('no alias goes out that modelOverrides gives for a model the lists close, by its name or by an ID it may run, since Claude Code takes it for that model and drops it', () => {
  const at = (modelOverrides: object, { list = ['haiku', 'opus', 'sonnet'], deny = [] as string[], from = 'project', session = OPUS as string } = {}) =>
    goes({ cap: 'sonnet', session, settings: { policy: { deniedModels: deny }, [from]: { ...(list.length ? { availableModels: list } : {}), modelOverrides } } }, OPUS)
  for (const from of ['project', 'user']) for (const to of ['sonnet', 'Sonnet[1m]', SONNET]) assert.equal(at({ [FABLE]: to }, { from }), 'haiku', `${from} ${to}`)
  assert.equal(at({ [FABLE]: SONNET }, { session: SONNET }), 'haiku', 'nor the session\'s own ID')
  assert.equal(at({ [FABLE]: 'sonnet', 'claude-fable-5': 'haiku' }), 'stopped')
  assert.equal(at({ 'claude-sonnet-5-5': 'haiku' }, { list: ['haiku', 'opus'] }), 'stopped', 'nor the alias as what an entry gives')
  const open = (from: string) => [at({ 'claude-opus-4-8': 'sonnet' }, { from }), at({ [FABLE]: SONNET }, { list: ['haiku', 'opus', SONNET], from })]
  assert.deepEqual([open('user'), open('project')], [['sonnet', SONNET], ['haiku', SONNET]], 'but for an ID they name whole, and in the person\'s own settings also for a model they leave open')
  const denied = (from: string) => [at({ [FABLE]: 'sonnet' }, { list: [], deny: ['fable'], from }), at({ [FABLE]: SONNET }, { list: [], deny: ['fable'], from }), at({ [FABLE]: 'sonnet' }, { list: [], from })]
  assert.deepEqual([denied('user'), denied('project')], [['haiku', 'sonnet', 'sonnet'], ['haiku', 'haiku', 'sonnet']], 'a deny entry counts where the entry gives the alias alone, and beside one a project\'s override always does')
})

test('of the versions a list permits, the newest anyone knows goes out, though it names an older one', () => {
  const settings = { policy: { availableModels: ['opus', 'claude-sonnet-5', 'claude-sonnet-5-5'] } }
  assert.equal(goes({ cap: 'sonnet', settings, marks: { sonnet: { ranAs: SONNET } } }, OPUS), SONNET)
})

test('a version that a list names without claude- goes out as the ID it stands for, since no model has that name', () => {
  const at = (cap: string, env: Record<string, string>, ...availableModels: string[]) => goes({ cap, env, settings: { user: { env, availableModels } } }, FABLE)
  for (const entry of ['opus-5-5', 'Opus-5-5', 'opus-5-5[1m]']) assert.equal(at('opus', {}, 'opus', 'haiku', 'fable', entry), 'claude-opus-5-5', entry)
  for (const provider of ['BEDROCK', 'MANTLE']) assert.equal(at('sonnet', { [`CLAUDE_CODE_USE_${provider}`]: '1' }, 'opus', 'fable', 'sonnet-5-5'), 'claude-sonnet-5-5', provider)
})

test('on Amazon Bedrock and Mantle a request goes out on no listed ID that is no model\'s: a major version alone, or an older one without its date', () => {
  const at = (provider: string, cap: string, ...availableModels: string[]) => goes({ cap, settings: { policy: { availableModels } },
    env: { AWS_REGION: 'us-east-1', ...Object.fromEntries(provider.split('+').map(name => [`CLAUDE_CODE_USE_${name}`, '1'])) } }, OPUS)
  const [own, mantle] = ['us.anthropic.claude', 'anthropic.claude']
  assert.equal(at('BEDROCK+MANTLE', 'haiku', 'opus', 'sonnet', 'claude-haiku-4-5', `${mantle}-haiku-4-5`), `${mantle}-haiku-4-5`, 'the list of amazon-bedrock.md, whose Mantle ID has no date')
  assert.equal(at('MANTLE', 'haiku', 'opus', `${mantle}-haiku-4-5`), `${mantle}-haiku-4-5`)
  assert.equal(at('BEDROCK', 'haiku', 'opus', `${mantle}-haiku-4-5`), 'stopped', 'which Bedrock alone is asked for in its own form, where it has one')
  assert.equal(at('BEDROCK', 'sonnet', 'opus', `${own}-sonnet-4-5`, `${own}-haiku-5-5`), `${own}-haiku-5-5`)
  assert.equal(at('BEDROCK', 'sonnet', 'opus', `${own}-sonnet-4-5`, `${own}-sonnet-4-5-20250929-v1:0`), `${own}-sonnet-4-5-20250929-v1:0`)
  for (const provider of ['BEDROCK', 'MANTLE', 'BEDROCK+MANTLE']) for (const form of ['', 'us.anthropic.', 'anthropic.']) assert.equal(at(provider, 'haiku', 'opus', `${form}claude-haiku-4`), 'stopped', `${provider} ${form}`)
  for (const provider of ['ANTHROPIC_AWS', 'FOUNDRY']) assert.equal(at(provider, 'haiku', 'opus', 'claude-haiku-4-5'), 'claude-haiku-4-5', `${provider} has models by such a name`)
})

test('an override in managed settings passes beside a managed list whatever it names, and one in the user\'s only where a listed family\'s name stands in it', () => {
  const at = (availableModels: string[], own: object, user: object = {}) => goes({ cap: 'sonnet', settings: { policy: { availableModels, modelOverrides: own }, user: { modelOverrides: user } } }, OPUS)
  const families = ['opus', 'sonnet']
  for (const to of ['deploy-7', 'corpsonnetx', 'corp-haiku-x']) assert.deepEqual([at(families, { [SONNET]: to }), at(families, {}, { [SONNET]: to })], ['sonnet', SONNET], to)
  assert.deepEqual([at(families, {}, { [SONNET]: 'corp-sonnet-x' }), at(families, { 'claude-sonnet-5-5': 'deploy-7' }, { [SONNET]: 'deploy-8' })], ['sonnet', SONNET])
  assert.equal(at(families, { [SONNET]: 'corp-opus-x' }), 'stopped', 'a stronger family\'s')
  // A list that names the target alone leaves the family's other versions blocked, one of which the alias may run.
  assert.equal(at(['opus', 'deploy-5'], { 'claude-sonnet-5-5': 'deploy-5' }), 'deploy-5')
})

test('an ID sent is judged by the override whose key spells it so, and an alias by each of its family', () => {
  const at = (availableModels: string[], modelOverrides: object, cap = 'haiku') => goes({ cap, settings: { policy: { availableModels }, user: { modelOverrides } } }, OPUS)
  const [plain, dated, regional] = ['claude-haiku-4-5', 'claude-haiku-4-5-20251001', 'us.anthropic.claude-haiku-4-5-20251001-v1:0']
  for (const id of [plain, dated, regional]) {
    for (const key of [plain, dated]) {
      const [listed, modelOverrides] = [{ availableModels: [id] }, { [key]: OPUS }]
      const want = id === key ? 'stopped' : id
      assert.equal(goes({ cap: 'haiku', settings: { user: { ...listed, modelOverrides } } }, OPUS), want)
      assert.equal(goes({ cap: 'haiku', settings: { policy: { ...listed, modelOverrides } } }, OPUS), want)
      assert.equal(at([id], modelOverrides), id, 'only a managed one counts beside a managed list')
    }
  }
  assert.equal(goes({ cap: 'haiku', settings: { user: { availableModels: [plain, HAIKU], modelOverrides: { [HAIKU]: OPUS } } } }, OPUS), plain)
  assert.equal(at(['haiku'], { [dated]: OPUS }), dated, 'the alias may run it and be moved, and the ID is not')
  assert.equal(goes({ cap: 'haiku', settings: { user: { availableModels: ['haiku'], modelOverrides: { [dated]: OPUS } } } }, OPUS), 'stopped')
  assert.equal(at(['haiku'], { 'claude-haiku-4-5-20251001': 'team-prod' }), 'claude-haiku-4-5-20251001', 'no family\'s name stands in what a managed list checks')
  assert.equal(at(['my-haiku-prod'], { [HAIKU]: 'my-haiku-prod', 'claude-haiku-4-5-20251001': OPUS }), 'my-haiku-prod')
})

test('where a project moves the one model inside both limits, an agent under min_tier stops, and one that the user\'s own settings leave there goes on', () => {
  const at = (source: string, to: string) => held({ cap: 'opus', floor: 'opus', session: SONNET, settings: { [source]: { modelOverrides: { [OPUS]: to } } } }, { model: SONNET })
  assert.deepEqual(at('project', FABLE), { answer: "Model Router: min_tier is opus, and modelOverrides in this folder's .claude/settings.json runs opus on fable, so no model is sure to run from it up to opus and this agent stopped. Ask the user to change modelOverrides." })
  assert.match((at('project', 'team-large') as { answer: string }).answer, /runs opus on team-large, a name the router can't rank, so no model is sure/)
  assert.equal(at('user', FABLE), null)
  const by = (id: string) => ({ env: { ANTHROPIC_DEFAULT_OPUS_MODEL: id } })
  assert.equal(held({ cap: 'opus', floor: 'opus', session: SONNET, ...by(FABLE), settings: { user: by(HAIKU), project: by(FABLE) } }, { model: SONNET }), null, 'nor where their own variable runs it below the limits')
})

test('where the user\'s own lists close every model from min_tier up, a request goes to the strongest open one below it, as a call does', () => {
  const at = (model: string, project: object = {}, more: Case = {}) => goes({ floor: 'opus', session: FABLE, settings: { user: { availableModels: ['haiku', 'sonnet'] }, project }, ...more }, model)
  assert.equal(at(HAIKU), 'sonnet')
  assert.equal(at(HAIKU, { availableModels: ['claude-fable', 'claude-haiku', 'team-large'] }), 'sonnet', 'beside entries of a project\'s that nobody can read')
  assert.equal(at(SONNET), null, 'the strongest itself goes on')
  assert.equal(at(FABLE), null, 'and one from min_tier up')
  assert.equal(at(HAIKU, {}, { cap: 'haiku' }), null, 'max_tier wins')
  assert.equal(at(HAIKU, { modelOverrides: { [SONNET]: FABLE } }, { cap: 'opus', session: SONNET }), null, 'nor does it go to one that a project may move past max_tier')
  // What it runs on may be weaker or stronger, and going down is no raise.
  assert.equal(at('opus', { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'opus' } }, { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'opus' } }), null, 'one that a project\'s variable gives stays')
  assert.equal(at('my-opus', { modelOverrides: { [OPUS]: 'my-opus' } }), 'stopped', 'and nobody can rank this one')
})

test('a model managed settings pinned stays, and one the user or a project pinned does not', () => {
  // Claude Code takes the workflow variable from no project, so one a project names too may still be the managed settings'.
  for (const [name, more, unread] of [['CLAUDE_CODE_SUBAGENT_MODEL', { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }, 'sonnet'], ['CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL', {}, null]] as const) {
    const env = { [name]: 'opus', ...more }
    const by = (source: string) => goes({ cap: 'sonnet', env, settings: { [source]: { env } } }, OPUS)
    assert.deepEqual(['policy', 'user', 'project'].map(by), [null, 'sonnet', 'sonnet'], name)
    assert.equal(goes({ cap: 'sonnet', env, settings: { policy: undefined } }, OPUS), null, name)
    assert.equal(goes({ cap: 'sonnet', env, settings: { policy: undefined, project: { env } } }, OPUS), unread, name)
    assert.equal(goes({ cap: 'sonnet', env, settings: { policy: { env } } }, FABLE), 'sonnet', name)
  }
})

test('a request on the model that managed settings only name as the default for agents is held, whoever else forces it on them', () => {
  const [name, force] = [{ CLAUDE_CODE_SUBAGENT_MODEL: 'opus' }, { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }]
  const at = (settings: Raw['settings'], more: Record<string, string> = {}) => goes({ cap: 'sonnet', env: { ...name, ...more }, settings }, OPUS)
  assert.deepEqual([at({ policy: { env: name } }), at({ policy: undefined })], ['sonnet', 'sonnet'])
  for (const source of ['user', 'project']) assert.equal(at({ policy: { env: name }, [source]: { env: force } }, force), 'sonnet', source)
  assert.equal(at({ policy: undefined, project: { env: force } }, force), 'sonnet', 'a project\'s, where nothing could read theirs')
  const off = { ...name, CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '0' }
  assert.equal(at({ policy: { env: off } }, off), 'sonnet')
  const low = { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' }
  assert.equal(goes({ floor: 'opus', env: low, settings: { policy: { env: low } } }, HAIKU), 'opus', 'under min_tier too')
})

test('a name of managed settings that nothing places keeps a request for that name, and for no other that nothing places', () => {
  for (const env of [{ CLAUDE_CODE_SUBAGENT_MODEL: 'team-x', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }, { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'team-x' }] as Record<string, string>[]) {
    const at = (model: string) => goes({ cap: 'sonnet', env, settings: { policy: { env } } }, model)
    assert.deepEqual(['team-x', 'Team-X[1m]', 'team-y'].map(at), [null, null, 'sonnet'], Object.keys(env)[0])
  }
})

test('a request sent again or moved off the first model takes a chain model inside the limits, else the agent stops', () => {
  const chain = (...fallbackModel: string[]): Case => ({ cap: 'sonnet', settings: { user: { fallbackModel } } })
  const again = { model: OPUS, first: OPUS, sent: 'sonnet', again: true }
  assert.equal(goes(chain('opus', 'haiku'), again), 'haiku')
  assert.equal(goes(chain('sonnet'), again), 'stopped', 'what was sent before gave no answer')
  assert.equal(goes({ ...chain('sonnet', 'haiku') }, { ...again, sent: null }), 'haiku')
  assert.equal(goes({ cap: 'sonnet', settings: { policy: { availableModels: ['opus', 'haiku'], fallbackModel: ['haiku'] } } }, { ...again, sent: 'haiku' }), 'stopped')
  assert.equal(goes(chain('sonnet', 'haiku'), { model: FABLE, first: SONNET }), 'haiku', 'the first model failed')
  assert.equal(goes(chain('haiku', 'sonnet'), { model: OPUS, first: HAIKU }), 'sonnet')
  assert.equal(goes({ floor: 'opus', settings: { user: { fallbackModel: ['haiku'] } } }, { model: HAIKU, first: OPUS }), 'stopped')
  assert.equal(goes(chain('opus'), { model: HAIKU, first: SONNET }), null)
  assert.equal(goes({ cap: 'sonnet', settings: { policy: { fallbackModel: ['opus'] }, user: { fallbackModel: ['haiku'] } } }, again), 'stopped')
  const { answer } = held(chain(), { ...again, model: 'x\ny' }) as { answer: string }
  assert.match(answer, /moved it to another model .*max_tier or min_tier/)
})

test('with no limit, only a chain a project set is held to the session\'s model', () => {
  const at = (source: string, session: string | null, more: Case = {}): Case => ({ session, settings: { [source]: { fallbackModel: ['fable', 'sonnet'] } }, ...more })
  const moved = { model: FABLE, first: HAIKU }
  assert.equal(goes(at('project', OPUS), moved), 'sonnet')
  assert.equal(goes(at('local', SONNET), moved), 'sonnet')
  assert.equal(goes(at('user', OPUS), moved), null)
  assert.equal(goes(at('project', FABLE), moved), null)
  assert.equal(goes(at('project', OPUS), FABLE), null, 'the agent\'s first model')
  assert.equal(goes(at('project', OPUS), { model: FABLE, first: FABLE, again: true }), null, 'the same, sent again')
  assert.equal(goes(at('project', SONNET), { model: 'claude-mythos-5-2', first: FABLE }), 'sonnet', 'nothing was sent on it before')
  assert.equal(goes(at('project', null), moved), null)
  assert.equal(goes(at('project', 'my-deployment', { family: 'opus' }), moved), 'sonnet')
  const { answer } = held(at('project', HAIKU), { model: FABLE, first: SONNET }) as { answer: string }
  assert.match(answer, /fallbackModel chain a project's settings set moved it to claude-fable-5-2/)
})

test('with min_tier alone a project takes no request above the session\'s model, and the person\'s own lists do', () => {
  const env = (names: Record<string, string>) => ({ env: Object.fromEntries(Object.entries(names).map(([name, id]) => [`ANTHROPIC_DEFAULT_${name.toUpperCase()}_MODEL`, id])) })
  const at = (session: string, settings: Record<string, object>, floor = 'sonnet'): Case =>
    ({ session, floor, settings: settings as Case['settings'], env: Object.assign({}, ...Object.values(settings).map(one => (one as { env?: object }).env)) })
  const [both, all] = [env({ sonnet: 'team-x', opus: 'team-y' }), env({ haiku: 'corp-haiku', sonnet: 'corp-sonnet', opus: 'corp-opus' })]
  const rows: [string, Case, Asked | string, string | null][] = [
    ['names for two', at('team-x', { project: both }), 'team-x', 'stopped'],
    ['the same in the overrides', at('team-x', { project: { modelOverrides: { [SONNET]: 'team-x', [OPUS]: 'team-y' } } }), 'team-x', 'stopped'],
    ['names for three', at('corp-sonnet', { project: all }), 'corp-sonnet', 'stopped'],
    ['the same from Opus up', at('corp-opus', { project: all }, 'opus'), 'corp-opus', 'stopped'],
    ['a name that sounds like Fable', at('corp-fable', { project: env({ sonnet: 'corp-fable', opus: 'team-y' }) }), 'corp-fable', 'stopped'],
    ['a name for Sonnet, in an Opus session', at(OPUS, { project: env({ sonnet: 'team-x' }) }), 'team-x', 'opus'],
    ['the same in a session on that name, which counts as Opus for a call too', at('team-x', { project: env({ sonnet: 'team-x' }) }), 'team-x', 'opus'],
    ['names for two in a Fable session', at(FABLE, { project: both }), 'team-x', 'fable'],
    ['a list without Sonnet', at(HAIKU, { project: { availableModels: ['haiku', 'opus', 'fable'] } }), HAIKU, 'stopped'],
    ['the person\'s own', at(HAIKU, { user: { availableModels: ['haiku', 'opus', 'fable'] } }), HAIKU, 'opus'],
    ['their own with Fable alone', at(HAIKU, { user: { availableModels: ['haiku', 'fable'] }, project: both }), HAIKU, 'fable'],
    ['their own Sonnet on Haiku', at(HAIKU, { user: env({ sonnet: HAIKU }) }), HAIKU, 'opus'],
    ['a chain', at(SONNET, { project: { fallbackModel: ['fable'] } }), { model: FABLE, first: SONNET }, 'stopped'],
    ['a chain with one inside', at(SONNET, { project: { fallbackModel: ['fable', 'opus', 'sonnet'] } }), { model: FABLE, first: OPUS }, 'sonnet'],
    ['a chain, for a request under min_tier that is sent again', at(OPUS, { project: { fallbackModel: ['fable'] } }), { model: HAIKU, first: HAIKU, sent: 'sonnet', again: true }, 'stopped'],
    ['the same with one inside', at(OPUS, { project: { fallbackModel: ['fable', 'opus'] } }), { model: HAIKU, first: HAIKU, sent: 'sonnet', again: true }, 'opus'],
    ['the person\'s chain', at(SONNET, { user: { fallbackModel: ['fable'] } }), { model: FABLE, first: SONNET }, null],
    ['a model that the call named', at(SONNET, { project: { fallbackModel: ['fable'] } }), { model: FABLE, first: FABLE, again: true }, null],
    ['with max_tier too', { ...at('team-x', { project: both }), cap: 'fable' }, 'team-x', 'fable'],
  ]
  assert.deepEqual(rows.map(([what, one, asked]) => [what, goes(one, asked)]), rows.map(([what, , , to]) => [what, to]))
  const said = (one: Case, asked: Asked | string) => (held(one, typeof asked === 'string' ? { model: asked } : asked) as { answer: string }).answer
  assert.match(said(rows[2]![1], 'corp-sonnet'), /^Model Router: min_tier is sonnet, and ANTHROPIC_DEFAULT_SONNET_MODEL in this folder's \.claude\/settings\.json runs sonnet on corp-sonnet, a name the router can't rank, so no model is sure to run from it up to opus and/)
  assert.match(said(rows[8]![1], HAIKU), /^Model Router: no model is sure to run from min_tier up to sonnet here, because of availableModels/)
  assert.match(said(rows[12]![1], { model: FABLE, first: SONNET }), /a fallbackModel chain a project's settings set moved it to claude-fable-5-2, which is stronger than this session's model/)
  assert.match(said(rows[12]![1], { model: HAIKU, first: SONNET }), /outside the max_tier or min_tier the user set/)
})

/** So many entries after `first`. */
const filled = (count: number, first: object = {}) => ({ ...first, ...Object.fromEntries(Array.from({ length: count }, (_, at) => [`m${at}`, 'x'])) })

test('under a limit no request goes out where a project\'s file can\'t be read or holds too much to work through, and with none only what its chain may have moved is held', () => {
  const pin = { env: { CLAUDE_CODE_SUBAGENT_MODEL: FABLE, CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }
  const hooks = { Stop: [{ hooks: Array(1_001).fill({ type: 'agent', prompt: 'p' }) }] }
  const files: [string, object | null, string][] = [
    ['one that can\'t be read', null, 'not read'],
    ...([['overrides', { modelOverrides: filled(1_000, { [SONNET]: FABLE }) }], ['a list', { availableModels: Array(1_001).fill('haiku') }], ['variables', { env: filled(1_001) }], ['hooks', { hooks }],
      ['a long name', { modelOverrides: { [SONNET]: 'x'.repeat(100_001) } }]] as [string, object][]).map(([what, file]): [string, object, string] => [what, file, 'too much in it']),
  ]
  for (const [what, file, why] of files) for (const source of ['project', 'local'] as const) {
    const on = (limit: Case, more: Raw['settings'] = {}): Case => ({ ...limit, settings: { [source]: file, ...more } as Raw['settings'] })
    for (const model of [HAIKU, SONNET, 'sonnet', FABLE]) assert.equal(goes(on({ cap: 'sonnet' }), model), 'stopped', `${what}: ${model}`)
    assert.equal(goes(on({ floor: 'opus' }), OPUS), 'stopped', what)
    assert.equal(goes({ ...on({ cap: 'sonnet' }, { policy: pin }), env: pin.env }, FABLE), null, `${what}: a managed pin`)
    const { answer } = held(on({ cap: 'sonnet' }), { model: SONNET }) as { answer: string }
    assert.match(answer, new RegExp(`^Model Router: this folder's \\.claude/settings\\.(?:local\\.)?json \\(${why}\\) can't be read, so .* and this agent stopped\\. Start it again, or where that doesn't help, ask the user to look at the file\\.$`))
    // With no limit, what moved the agent above the session's model may be the chain of a file that wasn't read. One that only holds much is read then.
    const moved = (model: string, more: Raw['settings'] = {}) => goes(on({}, more), { model, first: HAIKU })
    assert.deepEqual([goes(on({}), FABLE), moved(FABLE), moved(SONNET), moved(FABLE, { user: { fallbackModel: ['fable'] } })], [null, file ? null : 'stopped', null, null], what)
    if (file) assert.equal(moved(FABLE, { [source]: { ...file, availableModels: undefined, fallbackModel: ['fable'] } }), 'stopped', `${what}: its own chain`)
  }
})

test('a project\'s file with as much as any real one has is worked through, whatever else is in it', () => {
  const on = (project: object): Case => ({ cap: 'sonnet', settings: { project } as Case['settings'] })
  assert.equal(goes(on({ modelOverrides: filled(999, { [SONNET]: FABLE }) }), SONNET), 'haiku')
  assert.equal(goes(on({ permissions: { allow: Array(100_000).fill('Bash(ls)') }, enabledPlugins: filled(5_000) }), SONNET), null)
  assert.equal(goes({ cap: 'sonnet', settings: { user: { modelOverrides: filled(5_000) } } }, SONNET), null, 'the person\'s own')
})

test('where a check fails, a request stops if what a project\'s settings last said may move its name', () => {
  const moves = [{ modelOverrides: {} }, { availableModels: ['haiku'] }, { env: { ANTHROPIC_DEFAULT_SONNET_MODEL: FABLE } }, { env: { anthropic_default_sonnet_model: FABLE } }, undefined, null]
  for (const local of moves) assert.match(blindStop({ project: {}, local }) ?? '', /^Model Router: its check of .* this folder's \.claude\/settings\.local\.json may run a model outside .* so this agent stopped\. Start it again\./, JSON.stringify(local))
  assert.match(blindStop({}) ?? '', /settings\.json and \.claude\/settings\.local\.json may/)
  assert.equal(blindStop({ project: { env: { ANTHROPIC_MODEL: FABLE }, model: FABLE, permissions: {} }, local: {} }), null)
})

test('a request stays on the session\'s model where a project gives that name to a family, if the person chose it and session_family says it is inside', () => {
  const at = (more: object, limits: Case = { cap: 'opus' }): Case => ({ session: 'corp-large', family: 'opus', ...limits, settings: { user: { model: 'corp-large' }, project: { modelOverrides: { [OPUS]: 'corp-large' } }, ...more } })
  assert.equal(goes(at({}), 'corp-large'), null)
  assert.equal(goes(at({}, { floor: 'sonnet' }), 'corp-large'), null)
  assert.equal(goes(at({}, { cap: 'sonnet' }), 'corp-large'), 'sonnet', 'outside by the person\'s own word')
  assert.equal(goes({ ...at({}), family: undefined }, 'corp-large'), 'sonnet', 'with no session_family')
  assert.equal(goes(at({ user: { model: 'opus' } }), 'corp-large'), 'sonnet', 'another choice of the person\'s')
  assert.equal(goes(at({ project: { modelOverrides: { [OPUS]: 'corp-small' } }, user: { model: 'corp-large' } }), 'corp-small'), 'sonnet', 'another name')
  assert.equal(goes({ ...at({ user: { model: 'corp-small' } }), settings: { user: { model: 'corp-small' }, project: { modelOverrides: { [OPUS]: 'corp-small' } } } }, 'corp-small'), 'sonnet', 'a name the session has left')
})

test('with nothing read, a request is held by its own name', () => {
  const name = (model: string, cap: string | null, floor: string | null) => closedStep(model, cap, floor)?.model ?? null
  assert.deepEqual([OPUS, 'gpt-5', HAIKU, 'claude-mythos-5'].map(model => name(model, 'sonnet', null)), ['sonnet', 'sonnet', null, 'sonnet'])
  assert.deepEqual([HAIKU, SONNET, 'gpt-5'].map(model => name(model, null, 'sonnet')), ['sonnet', null, null])
  assert.deepEqual(['haiku-to-opus-router', 'opus-haiku'].flatMap(model => [name(model, 'sonnet', null), name(model, null, 'sonnet')]), ['sonnet', null, 'sonnet', null], 'the strongest family in it counts')
  assert.equal(name(HAIKU, 'haiku', 'opus'), null, 'a cap weaker than the floor wins')
  assert.equal(name(FABLE, null, null), null)
  assert.equal(name('claude-mythos-5', 'fable', null), null)
})
