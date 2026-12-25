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
  assert.deepEqual(open({ user: { availableModels: ['haiku'] }, flag: { availableModels: ['sonnet'] } }), ['haiku', 'sonnet'], 'one given with --settings too')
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

test('so does any other in which a hyphen or nothing follows where the family\'s name first stands, such as a deployment\'s', () => {
  const isOpen = (entry: string, more = {}) => open({ policy: { availableModels: ['haiku', 'opus', 'sonnet', entry], ...more } }).includes('sonnet')
  for (const entry of ['my-sonnet', 'My-Sonnet[1m]', 'sonnet-prod', 'mysonnet', 'gw/sonnet', 'my_sonnet', 'sonnet-opus-x', 'claude-sonnet-7-0']) {
    assert.deepEqual([isOpen(entry), isOpen(entry, { availableModelsMatch: 'exact' })], [false, false], entry)
  }
  assert.deepEqual(open({ user: { availableModels: ['haiku', 'opus', 'sonnet'] }, project: { availableModels: ['sonnet-opus-x'] } }), ['haiku'], 'a project\'s, and for each family in it')
  for (const entry of ['sonnet', 'sonnet[1m]', 'claude-sonnet', 'claude-sonnet-7-1', 'sonnet5', 'sonnet_prod', 'sonnet/prod', 'sonnet:1', 'sonnetprod my-sonnet', 'opusplan']) assert.equal(isOpen(entry), true, entry)
  assert.ok(open(allow('haiku', 'opusplan', 'my-sonnet')).includes('sonnet'), 'a mode opens it all the same')
})

test('a deny entry catches an ID by its start, in any provider\'s form and with any suffix', () => {
  const { permits } = { permits: (deny: string, id: string) => lists({ policy: { deniedModels: [deny] } }).permits('opus', id) }
  assert.deepEqual([permits('claude-opus-7', 'claude-opus-7-1'), permits('claude-opus-7[1m]', 'claude-opus-7'), permits('claude-opus-7', 'claude-opus-7[1m]'),
    permits('claude-opus-7', 'us.anthropic.claude-opus-7-v1:0'), permits('claude-opus-7', 'claude-opus-8')], [false, false, false, false, true])
  assert.equal(permits('claude-opus-7', 'Claude-Opus-7-1'), false, 'whatever the case')
  for (const entry of ['us.anthropic.claude-opus-7-1', 'us.anthropic.claude-opus-7-1-v1:0']) assert.equal(permits(entry, 'claude-opus-7-1'), false, `${entry} against the plain ID`)
  assert.equal(permits('claude-opus', 'claude-opus-7-1'), true, 'one with no version starts none')
})

test('an ID that modelOverrides gives counts as that entry\'s own, so a list that closes the one closes the other, unless it names the ID whole or managed settings hold it', () => {
  const [large, plain] = ['claude-sonnet-7-1', ['haiku', 'sonnet']]
  const runs = (availableModels: string[], key: string, to = large, more: Settings = {}) => lists({ project: { availableModels, modelOverrides: { [key]: to } }, ...more }).permits('sonnet', large)
  for (const key of ['claude-fable-7-1', 'Claude-Fable-7-1', 'gpt-5']) assert.equal(runs(plain, key), false, key)
  assert.deepEqual([runs(plain, 'claude-haiku-7-1'), runs(plain, 'claude-sonnet-6-1'), runs([...plain, large], 'claude-fable-7-1'), runs(plain, 'claude-fable-7-1', 'claude-sonnet-7-2')], [true, true, true, true])
  assert.equal(runs([], 'claude-fable-7-1', large, { policy: { availableModels: plain } }), true)
  assert.equal(lists({ policy: { availableModels: plain, modelOverrides: { 'claude-fable-7-1': large } } }).permits('sonnet', large), false)
  assert.equal(lists({ policy: { deniedModels: ['fable'] }, user: { modelOverrides: { 'claude-fable-7-1': large } } }).permits('sonnet', large), true, 'a deny entry for the one leaves the other open')
})

test('a deny entry that ends in -0 blocks that major version alone', () => {
  const opus = (id: string) => lists({ policy: { deniedModels: ['claude-opus-7-0'] } }).permits('opus', id)
  assert.deepEqual(['claude-opus-7', 'claude-opus-7-20270101', 'us.anthropic.claude-opus-7-v1:0', 'claude-opus-7-1', 'claude-opus-6', 'claude-opus-70'].map(opus), [false, false, false, true, true, true])
})

test('of the names of modes, best opens the alias of Opus, opusplan that of Sonnet and default none, and under an exact match they count for nothing', () => {
  assert.deepEqual([open(allow('best')), open(allow('opusplan')), open(allow('default'))], [['opus'], ['sonnet'], []])
  assert.deepEqual(open({ policy: { availableModels: ['best', 'opusplan', 'default', 'haiku'], availableModelsMatch: 'exact' } }), ['haiku'])
})

test('a deny entry that is the name of a mode closes neither `best` nor `opusplan`, and one for a version of their family closes both', () => {
  const [best, plan] = [['opus', 'best'], ['sonnet', 'opusplan']].map(([family, name]) => (entry: string) => lists({ policy: { deniedModels: [entry] } }).permits(family!, name!))
  assert.deepEqual([best!('best'), best!('opusplan'), plan!('best'), plan!('opusplan'), best!('claude-opus-7-1'), plan!('claude-sonnet-7-1'), plan!('claude-opus-7-1')], [true, true, true, true, false, false, true])
})

test('a family\'s alias opens by the pin where the lists take that, by a mode that runs on it, and where a blocked pin stays blocked by nothing else', () => {
  const opens = (name: string, settings: Settings, pins = {}, staysBlocked = false) =>
    new Lists(reg, { policy: layerOf(settings.policy ?? {}, true) }, new Map(Object.entries(pins)), staysBlocked, () => false).opensAlias(name)
  const [listed, pin] = [allow('claude-opus-7-1'), { opus: 'claude-opus-7-1' }]
  assert.deepEqual([opens('opus', listed), opens('opus', listed, pin), opens('opus', listed, { opus: 'claude-opus-7-2' })], [false, true, false])
  const denied = { policy: { deniedModels: ['claude-opus-7-1'] } }
  assert.deepEqual([opens('opus', denied, pin), opens('opus', denied, pin, true)], [true, false])
  assert.deepEqual(['sonnet', 'opus'].map(name => opens(name, allow('opusplan'))), [true, false])
})

test('a request can be moved to an alias only where the lists open the family by its name and block no version of it', () => {
  const steps = (settings: Settings, pins = {}) => lists(settings, pins).permitsStep('opus')
  assert.deepEqual([steps({}), steps(allow('opus')), steps(allow('claude-opus-7-1')), steps(allow('haiku'))], [true, true, false, false])
  assert.deepEqual(['claude-opus-7-1', 'opus', 'claude-sonnet-7-1', 'best'].map(entry => steps({ policy: { deniedModels: [entry] } })), [false, false, true, true])
  assert.equal(steps(allow('claude-opus-7-1'), { opus: 'claude-opus-7-1' }), true, 'by its pin')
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

test('a list counts whole, however long it or an entry is, since any entry can turn off another one', () => {
  const long = [...Array(250).fill('team-model'), 'x'.repeat(300)]
  assert.deepEqual(open(allow(...long, 'opus')), ['opus'])
  assert.deepEqual(open({ policy: { deniedModels: [...long, 'opus'] } }), ['haiku', 'sonnet', 'fable'])
  assert.deepEqual(open({ project: { availableModels: ['haiku', ...long, 'opus'] } }), ['haiku', 'opus'])
  for (const last of [`${'x'.repeat(200)}-sonnet`, 'my-sonnet']) assert.deepEqual(open({ user: { availableModels: ['haiku', 'sonnet'] }, project: { availableModels: [...long, last] } }), ['haiku'], last.slice(-9))
})

test('an entry opens and turns off what Claude Code makes it, however it is spelled', () => {
  // Measured on 2.1.358 by tools/facts.py, case odd-lists.
  const isOpen = (...availableModels: string[]) => open({ project: { availableModels: ['haiku', ...availableModels] } }).includes('sonnet')
  const off = ['[sonnet', '[1m]sonnet', 'x[1m]sonnet', '\u001fsonnet', 'sonnet-', 'sonnet--5', 'sonnet-[x]', '-sonnet', '!sonnet', 'claude_sonnet', 'sonnet-sonnet']
  for (const entry of off) assert.deepEqual([isOpen('sonnet', entry), isOpen(entry)], [false, false], JSON.stringify(entry))
  const nothing = ['sonnet[x]', 'sonnet[', 'sonnet[1m', 'sonnet[x]-5-5', 'sonnet[1m]-5-5', 'claude-sonnet[x]', 'x[sonnet]', 'sonnetsonnet', 'sonnetx-sonnet', 'sonnet5', 'sonnet.5', 'sonnet\u001f', 'sonnet\u200b', 'sonnet [1m]', 'son[1m]net']
  for (const entry of nothing) assert.deepEqual([isOpen('sonnet', entry), isOpen(entry)], [true, false], JSON.stringify(entry))
  for (const entry of ['sonnet[1m]', 'SONNET[1M]', ' sonnet\t', '\u00a0sonnet', '\ufeffsonnet', 'claude-sonnet[1m]']) assert.equal(isOpen(entry), true, JSON.stringify(entry))
  assert.equal(lists({ project: { availableModels: ['sonnet-5-5'] } }).permits('sonnet', 'claude-sonnet-5-5'), true, 'one without claude- permits the version it names')
  assert.equal(lists({ project: { availableModels: ['sonnetx-5'] } }).permits('sonnet', 'claude-sonnet-5-5'), false)
})

test('a deny entry blocks the version it names, whichever way round it is written, and wherever a [1m] stands in it', () => {
  const blocks = (deny: string, id = 'claude-sonnet-5-5') => !lists({ policy: { deniedModels: [deny] } }).permits('sonnet', id)
  for (const entry of ['sonnet-5-5', 'sonnet-5', '5-sonnet', 'claude-5-sonnet', 'claude-5-5-sonnet', 'sonnet-05-05', 'claude-05-05-sonnet', 'sonnet-5-5 [1m]', 'claude-sonnet[1m]-5-5', 'claude-sonnet-5-5[1m][1m]', '[1m]sonnet', 'son[1m]net']) assert.ok(blocks(entry), entry)
  for (const entry of ['sonnet-4-6', 'sonnet-5-55', 'sonnet-5.5', 'sonnet5', 'claude-sonnet-005-6', 'sonnet[x]', 'sonnet-latest', 'claude-sonnet']) assert.ok(!blocks(entry), entry)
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

test('an entry under a family\'s name is for the version the alias runs, so an older one keeps its own effort, except on Amazon Bedrock and Foundry', () => {
  const user = { modelSettings: { sonnet: { maxEffortLevel: 'low', effortLevel: 'high' } } }
  const at = (id: string | null, pins = {}, staysBlocked = false) => {
    const made = new Lists(reg, { user: layerOf(user, false) }, new Map(Object.entries(pins)), staysBlocked)
    return [made.effortCap('sonnet', id), made.savedEffort('sonnet', id)]
  }
  const [older, newer, applies, passed] = ['claude-sonnet-4-8', 'claude-sonnet-5-6', ['low', 'high'], [null, null]]
  assert.deepEqual([at(older), at(newer), at(null)], [passed, applies, applies])
  assert.deepEqual([at(older, { sonnet: older }), at(newer, { sonnet: older })], [applies, passed], 'the version a pin names')
  assert.deepEqual(at(older, {}, true), applies)
})

test('the effort the settings set is the highest source\'s, never max, and a top-level one of the person\'s own file for an older model alone', () => {
  const saved = (settings: Settings) => lists(settings).savedEffort('sonnet', null)
  assert.deepEqual([saved({ project: { effortLevel: 'low' }, local: { effortLevel: 'high' } }), saved({ project: { effortLevel: 'max' } }), saved({ user: { effortLevel: 'low' } })], ['high', null, null])
  assert.equal(saved({ user: { effortLevel: 'high', modelSettings: { sonnet: { effortLevel: 'low' } } } }), 'low')
  const own = lists({ user: { effortLevel: 'low' } })
  assert.deepEqual(['claude-sonnet-5-6', 'claude-sonnet-5'].map(id => own.savedEffort('sonnet', id)), [null, 'low'])
  assert.equal(saved({ project: { effortLevel: 'low' }, policy: { effortLevel: 'xhigh' } }), 'xhigh')
  // Where nothing tells the version, a level for one of them may not count: then the next source's does, or the default.
  const [low, high] = [{ 'claude-sonnet-5': { effortLevel: 'low' } }, { sonnet: { effortLevel: 'high' } }]
  assert.deepEqual([saved({ project: { modelSettings: low }, user: { modelSettings: high } }), saved({ project: { modelSettings: high }, user: { effortLevel: 'xhigh' } }), saved({ user: { modelSettings: low } })], ['high', 'high', 'medium'])
})

test('of a source\'s levels for one model, its own version\'s stands before its alias\'s, then the first one written, and the lowest cap holds', () => {
  const [low, high] = [{ effortLevel: 'low', maxEffortLevel: 'low' }, { effortLevel: 'high', maxEffortLevel: 'high' }]
  const at = (modelSettings: object, name = 'opus', id: string | null = 'claude-opus-5-6') => {
    const made = lists({ user: { modelSettings } })
    return [made.savedEffort(name, id), made.effortCap(name, id)]
  }
  assert.deepEqual([at({ opus: high, 'claude-opus-5-6': low }), at({ opus: low, 'claude-opus-5-6': high })], [['low', 'low'], ['high', 'low']])
  assert.deepEqual([at({ best: low }), at({ best: low }, 'opus', 'claude-opus-5-5'), at({ best: low }, 'fable', 'claude-fable-5-2')], [['low', 'low'], ['low', 'low'], [null, null]])
  assert.deepEqual([at({ best: low, opus: high }), at({ opus: high, best: low }), at({ best: low, 'claude-opus-5-6': high })], [['low', 'low'], ['high', 'low'], ['high', 'low']])
  assert.deepEqual([at({ opusplan: low }, 'sonnet', 'claude-sonnet-5-6'), at({ opusplan: low }), at({ default: low })], [['low', 'low'], [null, null], [null, null]])
  assert.deepEqual([at({ opus: low, 'claude-opus-5-6': high }, 'opus', null), at({ opus: high, best: low }, 'opus', null), at({ 'claude-opus-5-5': low, opus: high }, 'opus', null)],
    [['high', 'high'], ['high', 'low'], ['high', 'high']], 'with no version known')
})

test('only managed settings lock the effort', () => {
  assert.deepEqual([lists({ policy: { lockedEffortLevel: 'low' } }).lockedEffort, lists({ user: { lockedEffortLevel: 'low' }, project: { lockedEffortLevel: 'low' } }).lockedEffort,
    lists({ policy: { lockedEffortLevel: 'max' } }).lockedEffort], ['low', null, null])
})

test('a key modelOverrides can\'t match maps nothing, and the higher source\'s value for a key stands', () => {
  const { ids } = lists({ user: { modelOverrides: { 'claude-opus-7': 'one', 'Claude-Opus-8': 'x', ' claude-opus-9': 'x', 'claude-opus-6': 5, 'claude-opus-5': ' ' } }, local: { modelOverrides: { 'claude-opus-7': ' two ' } } })
  assert.deepEqual([...ids], [['claude-opus-7', 'two']])
})

test('an entry in the Claude API\'s form opens an alias on every provider once an override moves an ID it begins', () => {
  // Each pair was measured with real sessions of 2.1.358 on Bedrock and Mantle.
  const at = (entry: string, modelOverrides: Record<string, string>, form: string, more: Settings = {}) =>
    new Lists(reg, { user: layerOf({ availableModels: ['haiku', entry], modelOverrides }, false), ...Object.fromEntries(Object.entries(more).map(([source, raw]) => [source, layerOf(raw, source === 'policy')])) }, new Map(), false,
      (id: string) => id.startsWith(form)).opensAlias('opus')
  for (const form of ['us.anthropic.', 'anthropic.']) {
    for (const entry of ['claude', 'claude-opus', 'claude-opus-5', 'claude-opus-5-6']) {
      assert.deepEqual([at(entry, { 'claude-opus-5-6': 'team-large' }, form), at(entry, {}, form), at(entry, { 'claude-sonnet-5-6': 'team-large' }, form)], [true, false, false], `${form} ${entry}`)
      assert.equal(at(entry, { 'claude-opus-5-6': 'team-large' }, form, { policy: { availableModels: [entry] } }), false, 'beside a managed list the person\'s override opens none')
    }
    for (const entry of [`${form}claude`, `${form}claude-opus`]) assert.equal(at(entry, {}, form), true, entry)
  }
  // Under an exact match the family's name after claude- still opens its alias on the Claude API, and `claude` alone opens none.
  const exact = (entry: string, form = '') => at('haiku', {}, form, { policy: { availableModels: [entry], availableModelsMatch: 'exact' } })
  assert.deepEqual([exact('claude-opus'), exact('claude'), exact('claude-opus', 'us.anthropic.')], [true, false, false])
})
