// The model lists and effort settings of every settings source, as Claude Code applies them.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { build } = await import('../../plugins/model-router/hooks/core/config.ts')
const { layerOf, Lists } = await import('../../plugins/model-router/hooks/core/lists.ts')

const reg = build(shipped).registry
type Settings = Record<string, Record<string, unknown>>
const lists = (settings: Settings, pins: Record<string, string> = {}, registry = reg) =>
  new Lists(registry, Object.fromEntries(Object.entries(settings).map(([source, raw]) => [source, layerOf(raw, source === 'policy')])), new Map(Object.entries(pins)), false)
const open = (settings: Settings, registry = reg) => [...lists(settings, {}, registry).permitted()]
const allow = (...availableModels: string[]) => ({ policy: { availableModels } })

test('a managed list applies alone, and without one the others are joined', () => {
  assert.deepEqual(open({ policy: { availableModels: ['opus'] }, user: { availableModels: ['haiku'] }, project: { availableModels: ['fable'] } }), ['opus'])
  assert.deepEqual(open({ user: { availableModels: ['haiku'] }, project: { availableModels: ['fable'] }, local: { availableModels: ['sonnet'] }, flag: {} }), ['haiku', 'sonnet', 'fable'])
  assert.deepEqual(open({}), ['haiku', 'sonnet', 'opus', 'fable'])
  assert.deepEqual(open({ user: { availableModels: [] } }), [])
})

test('models are denied, and matched exactly, by managed settings alone', () => {
  assert.deepEqual(open({ user: { deniedModels: ['opus'] }, project: { deniedModels: ['haiku'] } }).length, 4)
  assert.deepEqual(open({ policy: { deniedModels: [' Opus '] } }), ['haiku', 'sonnet', 'fable'])
  assert.deepEqual([lists({ user: { availableModelsMatch: 'exact' } }).exact, lists({ policy: { availableModelsMatch: 'exact' } }).exact], [false, true])
})

test('a twin\'s name neither opens nor closes the other, and a denied family takes a project\'s name for it along', () => {
  assert.deepEqual(open(allow('mythos')), [])
  assert.deepEqual(open({ policy: { deniedModels: ['mythos'] } }).length, 4)
  const more = build(shipped, {}, { models: { best: { strength: 2 }, saga: { strength: 2 } } }).registry
  assert.deepEqual(open({ policy: { deniedModels: ['opus'] } }, more), more.names.filter(name => name !== 'opus' && more.family(name) !== 'opus'))
})

test('an entry permits its own ID and the dated one, and by its start any longer one unless the match is exact', () => {
  const runs = (id: string, settings: Settings[string]) => lists({ policy: settings }).permits('opus', id)
  const [loose, exact] = [{ availableModels: ['claude-opus-7'] }, { availableModels: ['claude-opus-7'], availableModelsMatch: 'exact' }]
  assert.deepEqual(['claude-opus-7', 'claude-opus-7-20270101', 'claude-opus-7-1', 'claude-opus-70'].map(id => [runs(id, loose), runs(id, exact)]),
    [[true, true], [true, true], [true, false], [false, false]])
  assert.deepEqual([runs('claude-opus-7[1m]', loose), runs('claude-opus-7', { availableModels: ['claude-opus-7[1m]'] })], [true, true])
})

test('an availableModelsMatch that is neither of its two values counts as exact, and one that is null as unset', () => {
  const isExact = (availableModelsMatch: unknown) => lists({ policy: { availableModels: ['claude-opus-7'], availableModelsMatch } }).permits('opus', 'claude-opus-7-1') === false
  assert.deepEqual(['exact', 'Exact', ' exact', '', true, 5, {}].map(isExact), Array(7).fill(true))
  assert.deepEqual(['prefix', null, undefined].map(isExact), [false, false, false])
})

test('an entry that is a family\'s name after claude- permits its every version, and a twin\'s name its own, that one not under an exact match', () => {
  const runs = (entry: string, id: string, more = {}) => lists({ policy: { availableModels: [entry], ...more } }).permits(id.includes('opus') ? 'opus' : 'fable', id)
  const exact = { availableModelsMatch: 'exact' }
  assert.deepEqual([runs('claude-opus', 'claude-opus-7-1'), runs('claude-opus', 'claude-opus-7-1', exact)], [true, true])
  assert.deepEqual([runs('mythos', 'claude-mythos-7'), runs('mythos', 'claude-mythos-7', exact), runs('mythos', 'claude-fable-7')], [true, false, false])
})

test('an entry for a version turns off the one for its family', () => {
  const both = lists(allow('opus', 'claude-opus-7'))
  assert.deepEqual([both.permits('opus', 'claude-opus-7'), both.permits('opus', 'claude-opus-8'), lists(allow('opus')).permits('opus', 'claude-opus-8')], [true, false, true])
})

test('a deny entry catches an ID by its start, in any provider\'s form and with any suffix', () => {
  const { permits } = { permits: (deny: string, id: string) => lists({ policy: { deniedModels: [deny] } }).permits('opus', id) }
  assert.deepEqual([permits('claude-opus-7', 'claude-opus-7-1'), permits('claude-opus-7[1m]', 'claude-opus-7'), permits('claude-opus-7', 'claude-opus-7[1m]'),
    permits('claude-opus-7', 'us.anthropic.claude-opus-7-v1:0'), permits('claude-opus-7', 'claude-opus-8')], [false, false, false, false, true])
  assert.equal(permits('claude-opus-7', 'Claude-Opus-7-1'), false, 'whatever the case')
})

test('a deny entry that ends in -0 blocks that major version alone', () => {
  const opus = (id: string) => lists({ policy: { deniedModels: ['claude-opus-7-0'] } }).permits('opus', id)
  assert.deepEqual(['claude-opus-7', 'claude-opus-7-20270101', 'us.anthropic.claude-opus-7-v1:0', 'claude-opus-7-1', 'claude-opus-6', 'claude-opus-70'].map(opus), [false, false, false, true, true, true])
})

test('of the names of modes, best opens the alias of Opus, opusplan that of Sonnet and default none, and under an exact match they count for nothing', () => {
  assert.deepEqual([open(allow('best')), open(allow('opusplan')), open(allow('default'))], [['opus'], ['sonnet'], []])
  assert.deepEqual(open({ policy: { availableModels: ['best', 'opusplan', 'default', 'haiku'], availableModelsMatch: 'exact' } }), ['haiku'])
})

test('an allow list that can\'t be read closes every model where managed settings hold it, and else counts as unset', () => {
  for (const availableModels of ['opus', null, 5, {}]) assert.deepEqual(open({ policy: { availableModels } }), [], JSON.stringify(availableModels))
  for (const user of [{ availableModels: 'opus' }, { availableModels: null }]) assert.equal(open({ user }).length, 4)
  assert.deepEqual(open({ user: { availableModels: [5, null, 'x'.repeat(201), 'opus'] } }), ['opus'])
})

test('a deniedModels that is no list blocks nothing, and one in it that is no text is passed over', () => {
  for (const deniedModels of ['opus', null, 5, { opus: true }]) assert.equal(open({ policy: { deniedModels } }).length, 4, JSON.stringify(deniedModels))
  assert.deepEqual(open({ policy: { availableModels: ['opus', 'haiku'], deniedModels: 'opus' } }), ['haiku', 'opus'], 'the other list still counts')
  assert.deepEqual(open({ policy: { deniedModels: [5, null, '', 'opus'] } }), ['haiku', 'sonnet', 'fable'])
})

test('a managed list counts whole however long it is, and one that a repository may hold is cut', () => {
  const long = [...Array(250).fill('team-model'), 'x'.repeat(300)]
  assert.deepEqual(open(allow(...long, 'opus')), ['opus'])
  assert.deepEqual(open({ policy: { deniedModels: [...long, 'opus'] } }), ['haiku', 'sonnet', 'fable'])
  assert.deepEqual(open({ project: { availableModels: ['haiku', ...long, 'opus'] } }), ['haiku'])
})

test('the lowest effort cap of any source holds, a model\'s own entry in place of its source\'s, and max is none', () => {
  const cap = (settings: Settings, name = 'sonnet', id: string | null = null) => lists(settings).effortCap(name, id)
  assert.equal(cap({ user: { maxEffortLevel: 'high' }, project: { maxEffortLevel: 'medium' }, policy: { maxEffortLevel: 'max' } }), 'medium')
  assert.equal(cap({ user: { maxEffortLevel: 'low', modelSettings: { sonnet: { maxEffortLevel: 'xhigh' } } } }), 'xhigh')
  assert.equal(cap({ user: { maxEffortLevel: 'low', modelSettings: { sonnet: { maxEffortLevel: 'max' } } } }), null)
  assert.equal(cap({ user: { modelSettings: { 'claude-mythos-7': { maxEffortLevel: 'low' } } } }, 'fable'), null, 'a twin\'s entry')
  assert.deepEqual([cap({ user: { maxEffortLevel: 'turbo' } }), cap({ user: { maxEffortLevel: 3, modelSettings: 5 } }), cap({})], [null, null, null])
  const versions = { user: { modelSettings: { 'claude-sonnet-7': { maxEffortLevel: 'low' }, 'claude-sonnet-8': { maxEffortLevel: 'high' } } } }
  assert.deepEqual([cap(versions, 'sonnet', 'claude-sonnet-7'), cap(versions, 'sonnet', 'claude-sonnet-9'), cap(versions)], ['low', null, null])
  assert.equal(cap({ user: { modelSettings: { 'claude-sonnet': { maxEffortLevel: 'low' } } } }), null, 'a key Claude Code gives no model')
})

test('the effort the settings set is the highest source\'s, never max, and a top-level one of the person\'s own file for an older model alone', () => {
  const saved = (settings: Settings) => lists(settings).savedEffort('sonnet', null)
  assert.deepEqual([saved({ project: { effortLevel: 'low' }, local: { effortLevel: 'high' } }), saved({ project: { effortLevel: 'max' } }), saved({ user: { effortLevel: 'low' } })], ['high', null, null])
  assert.equal(saved({ user: { effortLevel: 'high', modelSettings: { sonnet: { effortLevel: 'low' } } } }), 'low')
  const own = lists({ user: { effortLevel: 'low' } })
  assert.deepEqual(['claude-sonnet-5-6', 'claude-sonnet-5'].map(id => own.savedEffort('sonnet', id)), [null, 'low'])
  assert.equal(saved({ project: { effortLevel: 'low' }, policy: { effortLevel: 'xhigh' } }), 'xhigh')
})

test('only managed settings lock the effort', () => {
  assert.deepEqual([lists({ policy: { lockedEffortLevel: 'low' } }).lockedEffort, lists({ user: { lockedEffortLevel: 'low' }, project: { lockedEffortLevel: 'low' } }).lockedEffort,
    lists({ policy: { lockedEffortLevel: 'max' } }).lockedEffort], ['low', null, null])
})

test('a key modelOverrides can\'t match maps nothing, and the higher source\'s value for a key stands', () => {
  const { ids } = lists({ user: { modelOverrides: { 'claude-opus-7': 'one', 'Claude-Opus-8': 'x', ' claude-opus-9': 'x', 'claude-opus-6': 5, 'claude-opus-5': ' ' } }, local: { modelOverrides: { 'claude-opus-7': ' two ' } } })
  assert.deepEqual([...ids], [['claude-opus-7', 'two']])
})
