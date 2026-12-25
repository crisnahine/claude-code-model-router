// The plugin knows model families and no version, so a new release needs no change to it.
import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import type { Raw } from '../../plugins/model-router/hooks/core/world.ts'

const { definitionOf } = await import('../../plugins/model-router/hooks/core/agents.ts')
const { meantOf, routeCall } = await import('../../plugins/model-router/hooks/core/call.ts')
const { unseen } = await import('../../plugins/model-router/hooks/core/claude.ts')
const { guideOf } = await import('../../plugins/model-router/hooks/core/guide.ts')
const { claudeForm, isWhole, version } = await import('../../plugins/model-router/hooks/core/ids.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

const PLUGIN = resolve(import.meta.dirname, '../../plugins/model-router')

test('no file of the plugin names a version of a model', () => {
  const named = ['hooks', 'config', 'skills', 'agents', 'classic', 'scripts'].flatMap(folder => readdirSync(join(PLUGIN, folder), { recursive: true, withFileTypes: true })
    .filter(file => file.isFile() && !file.name.endsWith('.test.ts')).map(file => join(file.parentPath, file.name).slice(PLUGIN.length + 1).replaceAll('\\', '/')))
    .filter(path => /claude-(?:haiku|sonnet|opus|fable|mythos)-\d/.test(readFileSync(join(PLUGIN, path), 'utf8')))
  assert.deepEqual(named, [])
})

type Case = { settings?: Raw['settings']; env?: Record<string, string>; options?: object; session?: string | null; agents?: object; isAliasOnly?: boolean }
const made = ({ settings = {}, env = {}, options = {}, session = 'claude-opus-7-1', agents, isAliasOnly }: Case = {}) => {
  const world = worldOf({ files: { shipped, user: { agents } }, options: { ...options }, env: new Map(Object.entries(env)), marks: {}, now: 1,
    settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...settings } })
  return { world, setup: new Setup({ ...world.from({ parent: session, nested: false, sessionModel: session }), ...(isAliasOnly ? { isAliasOnly } : {}) }) }
}
const routed = (at: Case, toolInput: object = {}, model: string | null = null, kind: 'subagent' | 'workflow' = 'subagent') => {
  const { world, setup } = made(at)
  const definition = { ...definitionOf('general-purpose', { source: 'built-in', description: '' }, []), ...(model ? { source: 'user', model } : {}) }
  return routeCall(setup, { agent: 'general-purpose', toolInput: { prompt: 'x', description: 'Fix it', ...toolInput }, definition: kind === 'workflow' ? null : definition, kind, sessionEffort: null,
    spawnerEffort: null, turnEffort: null, asked: [], last: null, ...world.around })
}
/** What a call goes out on, null where it is left as Claude made it. */
const goes = (...asked: Parameters<typeof routed>): string | null => routed(...asked).answer?.model ?? null
const allow = (...availableModels: string[]): Case => ({ settings: { policy: { availableModels } } })

test('a call goes out on the family\'s alias, on any provider', () => {
  const lifted = { agents: { 'general-purpose': { level: 'standard' } }, session: 'claude-haiku-7-1' }
  assert.equal(goes(lifted), 'sonnet')
  for (const name of ['BEDROCK', 'VERTEX', 'FOUNDRY', 'MANTLE', 'ANTHROPIC_AWS']) assert.equal(goes({ ...lifted, env: { [`CLAUDE_CODE_USE_${name}`]: '1' } }), 'sonnet', name)
  assert.equal(goes({ options: { max_tier: 'sonnet' } }, { model: 'claude-opus-7-1' }), 'sonnet')
})

test('a cloud provider\'s user picks the version with a pin: the alias still goes out, and the limits go by what the pin runs', () => {
  for (const name of ['BEDROCK', 'VERTEX', 'FOUNDRY', 'ANTHROPIC_AWS']) {
    const at = (env: Record<string, string>, options = {}): Case => ({ env: { [`CLAUDE_CODE_USE_${name}`]: '1', ...env }, options })
    const [haiku, sonnet] = [{ ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-haiku-7-1' }, { ANTHROPIC_DEFAULT_SONNET_MODEL: 'eu.anthropic.claude-sonnet-7-2' }]
    assert.equal(goes(at(sonnet, { max_tier: 'sonnet' })), 'sonnet', name)
    assert.equal(goes(at({ ...haiku, ...sonnet }, { max_tier: 'haiku' }), { model: 'opus' }), 'haiku', name)
    assert.equal(goes(at({ ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-opus-7-1' }, { max_tier: 'sonnet' }), { model: 'haiku' }), 'sonnet', `${name}: a pin over the cap`)
  }
})

test('an ID goes out where the call, the agent\'s file or a rule names it', () => {
  assert.equal(goes({ options: { max_tier: 'opus' } }, { model: 'claude-sonnet-7-2' }), null, 'as the call has it')
  assert.equal(goes({}, {}, 'claude-haiku-6'), 'claude-haiku-6')
  assert.equal(goes({ agents: { 'general-purpose': { model: 'claude-opus-6-3' } } }), 'claude-opus-6-3')
  assert.equal(goes({ session: 'claude-opus-4-6[1m]' }, { model: 'opus', effort: 'low' }), null)
  assert.equal(goes({ session: 'claude-sonnet-4-6[1m]', options: { max_tier: 'opus' } }), 'claude-sonnet-4-6[1m]', 'the parent\'s own, for its window')
  assert.equal(goes({ session: 'claude-sonnet-4-6[1m]' }), null, 'where it runs anyway')
})

const SONNET = { model: 'sonnet' }
const on = (provider: string, at: Case): Case => ({ ...at, env: { ...at.env, ...Object.fromEntries(provider.split('+').map(name => [`CLAUDE_CODE_USE_${name}`, '1'])) } })
const OWN = 'us.anthropic.claude'
/** Each provider, how its IDs start, and whether an alias whose pin the lists block runs the conversation's model there. */
const CLOUDS = [['BEDROCK', `${OWN}-`, true], ['MANTLE', 'anthropic.claude-', true], ['FOUNDRY', 'claude-', true], ['VERTEX', 'claude-', true], ['ANTHROPIC_AWS', 'claude-', false], ['ANTHROPIC_GOOGLE_CLOUD', 'claude-', false]] as const
const US = { env: { AWS_REGION: 'us-east-1' } }
test('where the lists name only versions of a family, its alias goes out all the same, since Claude Code runs the newest of them it knows', () => {
  const lists = [['claude-sonnet-7-2', 'claude-sonnet-7-10', 'opus'], ['claude-sonnet-7', 'opus'], ['claude-sonnet-6', 'claude-sonnet-7', 'claude-sonnet-7-2', 'opus'], ['claude-sonnet-7-0', 'claude-sonnet-6-1', 'opus']]
  for (const listed of lists) {
    for (const provider of ['ANTHROPIC_AWS', 'ANTHROPIC_GOOGLE_CLOUD', 'VERTEX', 'FOUNDRY']) {
      assert.equal(goes(on(provider, allow(...listed)), SONNET), null, `${provider} ${listed}: as the call has it`)
      assert.equal(goes(on(provider, allow(...listed)), {}, 'claude-sonnet-8'), 'sonnet', `${provider} ${listed}: in place of a version they block`)
    }
    assert.equal(goes(allow(...listed), SONNET), null)
    assert.equal(goes({ settings: { policy: { availableModels: listed, availableModelsMatch: 'exact' } } }, SONNET), null)
    const own = listed.map(entry => entry.replace('claude', OWN))
    for (const session of [`${OWN}-opus-7-1`, 'claude-opus-7-1']) assert.equal(goes({ ...on('BEDROCK', { ...allow(...own), ...US }), session }, SONNET), null, `${own}: in the form of its own IDs`)
  }
  assert.equal(goes({ settings: { policy: { deniedModels: ['claude-sonnet-7-3'] } } }, {}, 'claude-sonnet-7-3'), 'sonnet')
})

test('a version the lists block gives way to its family\'s alias wherever it stands, since Claude Code runs the conversation\'s model for it', () => {
  const lists = allow('claude-opus-7-1', 'claude-haiku-7-1', 'claude-fable-7-1')
  const blocked = 'claude-opus-7-2'
  for (const at of [{}, { options: { max_tier: 'opus' } }, { options: { min_tier: 'opus' } }]) {
    for (const session of ['claude-haiku-7-1', 'claude-fable-7-1', null]) {
      const here = { ...lists, ...at, session }
      assert.equal(goes(here, { model: blocked }, null, 'workflow'), 'opus', `a stage: ${JSON.stringify([at, session])}`)
      assert.equal(goes(here, { model: blocked }), 'opus', `a call: ${JSON.stringify([at, session])}`)
      assert.equal(goes(here, {}, blocked), 'opus', `an agent's file: ${JSON.stringify([at, session])}`)
      assert.equal(goes({ ...here, env: { CLAUDE_CODE_SUBAGENT_MODEL: blocked } }), 'opus', `the variable: ${JSON.stringify([at, session])}`)
      assert.equal(goes(here, { model: 'claude-opus-7-1' }, null, 'workflow'), null, `one they permit stays: ${JSON.stringify([at, session])}`)
    }
  }
})

test('a family\'s name with [1m] behind it is its alias beside a list of versions too, so a project can\'t pass a limit by it', () => {
  const forced = { CLAUDE_CODE_SUBAGENT_MODEL: 'opus[1m]', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }
  const listed = (availableModels: string[], env = {}): Case => ({ env, settings: { project: { availableModels, env } } })
  for (const isAliasOnly of [false, true]) {
    const denied = (at: Case, session: string, ...rest: [object?, string?]) => routed({ ...at, session, isAliasOnly }, ...rest).answer?.deny ?? ''
    const opus = listed(['sonnet', 'claude-opus-7-1'], forced)
    for (const model of [undefined, 'sonnet']) assert.match(denied({ ...opus, options: { max_tier: 'sonnet' } }, 'claude-sonnet-7-1', { model }), /_FORCE runs every subagent on opus, above the max_tier/)
    assert.match(denied(opus, 'claude-sonnet-7-1'), /runs every subagent on opus, which a project's settings set, above sonnet/, 'nor the session\'s model with no limit')
    const fable = { ...listed(['claude-fable-7-1']), options: { max_tier: 'opus' } }
    for (const model of ['fable', 'fable[1m]']) assert.match(denied(fable, 'claude-opus-7-1', {}, model), /leave open only models above it \(fable\)/, model)
  }
})

test('on Amazon Bedrock and Mantle, where a list in another form opens no alias, the newest version it names goes out', () => {
  for (const provider of ['BEDROCK', 'ANTHROPIC_AWS+MANTLE']) {
    const at = (...listed: string[]) => on(provider, allow(...listed))
    assert.equal(goes(at('claude-sonnet-7-2', 'claude-sonnet-7-10', 'claude-sonnet-6', 'opus'), SONNET), 'claude-sonnet-7-10')
    assert.equal(goes(at('claude-sonnet-7', 'opus'), SONNET), null, 'a major version alone may be the ID of no model')
    assert.equal(goes(at('claude-sonnet-7', 'claude-sonnet-7-2', 'opus'), SONNET), 'claude-sonnet-7-2', 'but one beside it is sent')
    assert.equal(made(at('claude-sonnet-7', 'claude-sonnet-7-2', 'opus')).setup.runsAs('sonnet'), 'claude-sonnet-7-2')
    assert.equal(goes(at('sonnet', 'claude-sonnet-7-2'), SONNET), 'claude-sonnet-7-2', 'an entry with a version turns off the family\'s own')
    assert.equal(goes(at('sonnet', 'claude-opus-7-1'), SONNET), null)
    assert.equal(goes(at('claude-sonnet', 'claude-sonnet-7-2'), SONNET), null, 'one that names every version')
    assert.equal(goes({ ...at('claude-opus-7-1', 'claude-sonnet-7-2'), session: 'claude-sonnet-7-2' }, { model: 'opus', effort: 'low' }), 'claude-opus-7-1', 'a call left as it is too')
    assert.equal(goes(at('claude-opus-7-1', 'claude-opus-7-2'), { model: 'opus' }), null, 'the alias runs the conversation\'s own version')
    assert.equal(goes(at('claude-opus-7-2', 'claude-sonnet-7-2'), { model: 'opus' }), 'claude-opus-7-2', 'but for one they block')
    assert.equal(goes(at('claude-opus-7-1', 'claude-sonnet-7-2'), { model: 'claude-sonnet-7-3' }), 'claude-sonnet-7-2')
    assert.equal(goes(on(provider, { settings: { policy: { availableModels: ['claude-sonnet-7-3', 'claude-sonnet-7-2'], deniedModels: ['claude-sonnet-7-3'] } } }), SONNET), 'claude-sonnet-7-2')
    const own = provider === 'BEDROCK' ? OWN : 'anthropic.claude'
    const mixed = on(provider, { ...allow('claude-sonnet-7-2', `${own}-sonnet-7-3`, 'eu.anthropic.claude-sonnet-7-4', 'opus'), ...US })
    for (const session of [`${own}-opus-7-1`, 'claude-opus-7-1']) assert.equal(goes({ ...mixed, session }, SONNET), null, 'an entry in the provider\'s own form opens the alias')
    assert.equal(goes({ ...at('global.anthropic.claude-sonnet-7-4', 'opus'), session: `${own}-opus-7-1` }, SONNET), provider === 'BEDROCK' ? 'global.anthropic.claude-sonnet-7-4' : null)
    assert.equal(goes({ ...at('global.anthropic.claude-sonnet-7-4', 'eu.anthropic.claude-sonnet-7-5', 'claude-sonnet-7-3', 'opus'), session: `${OWN}-opus-7-1` }, SONNET),
      provider === 'BEDROCK' ? 'global.anthropic.claude-sonnet-7-4' : 'claude-sonnet-7-3', 'the newest that this provider takes')
    for (const old of ['claude-haiku-4-5', 'eu.anthropic.claude-haiku-4-5']) assert.equal(goes(at(old, 'opus'), { model: 'haiku' }), null, `${old}: an older one is no whole ID without its date`)
    assert.equal(goes(at('claude-haiku-4-5-20251001', 'opus'), { model: 'haiku' }), 'claude-haiku-4-5-20251001')
    const pinned = (pin: string, ...listed: string[]) => goes({ ...at(...listed), env: { ...at().env, ANTHROPIC_DEFAULT_SONNET_MODEL: pin } })
    assert.equal(pinned('claude-sonnet-6', 'claude-sonnet-6', 'claude-sonnet-7-2'), 'sonnet', 'a pin the list permits keeps the alias')
    assert.equal(pinned('team-sonnet', 'team-sonnet', 'claude-sonnet-7-2'), 'sonnet')
    assert.equal(pinned('claude-sonnet-6', 'claude-sonnet-7-2'), 'claude-sonnet-7-2')
  }
  const listed = allow('opus', 'sonnet', 'claude-haiku-4-5', 'anthropic.claude-haiku-4-5')
  for (const more of [{}, { options: { max_tier: 'haiku' } }]) {
    assert.equal(goes({ ...on('BEDROCK+MANTLE', { ...listed, ...US }), ...more }, { model: 'haiku' }), 'anthropic.claude-haiku-4-5', 'the newest that is a whole ID, and one on Mantle has no date')
  }
  assert.equal(goes(on('BEDROCK', { ...listed, ...US }), { model: 'haiku' }), null, 'which Bedrock alone would be asked for in its own form')
})

test('where an alias whose pin the lists block runs the conversation\'s model, the newest version they name goes out', () => {
  const at = (listed: string, pin = 'claude-sonnet-7-1'): Case => ({ ...allow('claude-sonnet-6-1', listed, 'opus'), env: { ANTHROPIC_DEFAULT_SONNET_MODEL: pin, ...US.env } })
  for (const [provider, own, stays] of CLOUDS) {
    const listed = `${own}sonnet-7-2`
    assert.equal(goes(on(provider, at(listed)), SONNET), stays ? listed : null, provider)
    assert.equal(goes(on(provider, { ...at(listed), options: { max_tier: 'sonnet' } }), { model: 'opus' }), stays ? listed : 'sonnet', `${provider}: also for a call the router lowers`)
    assert.equal(goes(on(provider, at(listed, listed)), SONNET), null, `${provider}: a pin they permit`)
    assert.equal(goes(on(provider, { ...at(listed), settings: { policy: { deniedModels: ['claude-sonnet-7-1'] } } }), SONNET), null, `${provider}: no list names another`)
    if (!own.includes('anthropic')) assert.equal(goes(on(provider, at(`${OWN}-sonnet-7-2`)), SONNET), stays ? 'claude-sonnet-6-1' : null, `${provider}: an ID in Bedrock's form is none there`)
  }
  assert.equal(goes(at('claude-sonnet-7-2'), SONNET), null)
})

test('an alias counts as the newest version the lists name, and as none known where they name its major version alone, which permits each later one too', () => {
  const runs = (...listed: string[]) => made(allow(...listed, 'opus')).setup.runsAs('sonnet')
  assert.equal(runs('claude-sonnet-7-2', 'claude-sonnet-7-10', 'claude-sonnet-6'), 'claude-sonnet-7-10')
  assert.equal(runs('claude-sonnet-6', 'claude-sonnet-7-2'), 'claude-sonnet-7-2', 'a newer one is listed')
  assert.equal(runs('claude-sonnet-7-20270101'), 'claude-sonnet-7-20270101')
  assert.deepEqual([runs('claude-sonnet-7'), runs('claude-sonnet-7', 'claude-sonnet-7-2')], [null, null])
  const more = (provider: string, listed: string, session: string, policy = {}) =>
    made({ ...on(provider, { settings: { policy: { availableModels: [listed, 'opus'], ...policy } } }), session }).setup.runsAs('sonnet')
  assert.equal(more('BEDROCK', `${OWN}-sonnet-7`, `${OWN}-opus-7-1`), null)
  assert.equal(more('VERTEX', 'claude-sonnet-7', 'claude-opus-7-1', { availableModelsMatch: 'exact' }), 'claude-sonnet-7')
  const old = (haiku: string): boolean => made(allow(haiku, 'opus')).setup.hasOldHaiku()
  assert.deepEqual(['claude-haiku-4', 'claude-haiku-5', 'claude-haiku-5-4', 'claude-haiku-6'].map(old), [true, false, true, false])
  const blocked = { ...allow('claude-sonnet-7', 'claude-haiku-7-1'), env: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-opus-6-1' }, options: { max_tier: 'sonnet' } }
  assert.equal(goes(blocked, { model: 'opus' }), 'sonnet', 'a pin they block counts for nothing')
  assert.equal(goes({ ...blocked, ...allow('sonnet', 'haiku') }, { model: 'opus' }), 'sonnet')
})

test('an alias that runs a listed version counts as what that runs itself, whatever the alias\'s pin says', () => {
  const at = (more: object, max_tier = 'haiku', env = {}): Case =>
    ({ options: { max_tier }, env, settings: { policy: { availableModels: ['claude-haiku-6-1', 'claude-sonnet-7-2'], ...more } } })
  const low = { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-haiku-5-9' }
  assert.equal(goes(at({}, 'haiku', low)), 'haiku', 'Sonnet is over the cap, though its blocked pin is not')
  assert.equal(goes(at({ modelOverrides: { 'claude-sonnet-7-2': 'claude-opus-7-1' } }, 'sonnet')), 'haiku')
  assert.equal(goes(at({ modelOverrides: { 'claude-sonnet-6': 'claude-opus-7-1' } }, 'sonnet')), 'haiku', 'an override for the version the alias usually runs moves it too, and nobody here knows which that is')
  const theirs = at({}, 'sonnet')
  const user = { modelOverrides: { 'claude-sonnet-7-2': 'claude-opus-7-1' } }
  assert.equal(goes({ ...theirs, settings: { ...theirs.settings, user } }), 'sonnet', 'Claude Code passes over the user\'s own to a model that a managed list leaves out')
  assert.equal(goes({ ...theirs, settings: { policy: { availableModels: ['claude-haiku-6-1', 'claude-sonnet-7-2', 'opus'] }, user } }), 'haiku', 'and some providers take one to a model it names')
})

test('on Amazon Bedrock the form of the provider\'s own IDs is that of the model a call comes from, else the region\'s, and an entry in another opens no alias', () => {
  /** The ID that goes out in place of `sonnet`, null where its alias does. */
  const sent = (prefix: string, session: string, env: Record<string, string> = {}, provider = 'BEDROCK') =>
    made({ ...on(provider, { ...allow(`${prefix}claude-sonnet-7-2`, 'fable'), env }), session }).setup.aliasOf('sonnet').sent
  const plain = 'claude-fable-7-1'
  /** The part of the world that serves the IDs with a prefix; none for `global.`, which each serves but GovCloud. */
  const AREAS: Record<string, string> = { 'us.': 'us', 'eu.': 'eu', 'apac.': 'ap', 'jp.': 'ap', 'au.': 'ap', 'us-gov.': 'gov' }
  const rows: [own: string, session: string, env: Record<string, string>, area?: string][] = [
    ['us.', plain, { AWS_REGION: 'us-east-1' }], ['eu.', plain, { AWS_REGION: 'eu-west-1' }], ['apac.', plain, { AWS_REGION: 'ap-northeast-1' }], ['global.', plain, { AWS_REGION: 'ca-central-1' }],
    ['us-gov.', plain, { AWS_REGION: 'us-gov-west-1', ANTHROPIC_BEDROCK_REGION_PREFIX: 'global' }], ['global.', plain, { AWS_REGION: 'us-east-1', ANTHROPIC_BEDROCK_REGION_PREFIX: 'global' }, 'us'],
    ['us.', plain, { AWS_REGION: 'ca-central-1', ANTHROPIC_BEDROCK_REGION_PREFIX: 'us' }], ['jp.', plain, { AWS_REGION: 'ap-northeast-1', ANTHROPIC_BEDROCK_REGION_PREFIX: 'jp' }], ['eu.', plain, { ANTHROPIC_BEDROCK_REGION_PREFIX: 'eu' }],
    ['us.', plain, { AWS_REGION: 'us-east-1', ANTHROPIC_BEDROCK_REGION_PREFIX: 'mars' }], ['eu.', plain, { AWS_REGION: 'a/b', AWS_DEFAULT_REGION: 'eu-west-1' }],
    ['eu.', plain, { AWS_REGION: '', AWS_DEFAULT_REGION: 'eu-west-1' }], ['none known', plain, {}],
    ['us.', 'anthropic.claude-fable-7-1', { AWS_REGION: 'us-east-1' }], ['us.', 'arn:aws:bedrock:us-east-1:123456789012:application-inference-profile/abc', { AWS_REGION: 'us-east-1' }],
    ['global.', 'global.anthropic.claude-fable-7-1', { AWS_REGION: 'us-east-1' }, 'us'], ['global.', 'global.anthropic.claude-fable-7-1', {}], ['us.', 'us.anthropic.claude-fable-7-1', { AWS_REGION: 'eu-west-1' }], ['jp.', 'jp.anthropic.claude-fable-7-1', {}],
    ['global.', 'arn:aws:bedrock:us-east-1:123456789012:inference-profile/global.anthropic.claude-fable-7-1', { AWS_REGION: 'us-east-1' }, 'us'],
  ]
  for (const [own, session, env, area = AREAS[own]] of rows) {
    for (const prefix of ['us.', 'eu.', 'apac.', 'global.', 'us-gov.', 'jp.', 'au.', 'ca.']) {
      const listed = `${prefix}anthropic.`
      const isFar = !!area && (AREAS[prefix] ? AREAS[prefix] !== area : area === 'gov')
      assert.equal(sent(listed, session, env), prefix === own || isFar ? null : `${listed}claude-sonnet-7-2`, `${prefix} listed, ${session} ${JSON.stringify(env)}`)
    }
    assert.equal(sent('', session, env), 'claude-sonnet-7-2')
  }
  assert.equal(sent('us.anthropic.', plain), 'us.anthropic.claude-sonnet-7-2', 'where nothing tells the region the listed one goes out')
  for (const session of [plain, 'us.anthropic.claude-fable-7-1']) {
    assert.equal(sent('anthropic.', session, { AWS_REGION: 'us-east-1' }, 'MANTLE'), null, 'Mantle has one form')
    for (const prefix of ['us.', 'global.']) assert.equal(sent(`${prefix}anthropic.`, session, { AWS_REGION: 'us-east-1' }, 'MANTLE'), null, 'and takes no other')
    assert.equal(sent('', session, { AWS_REGION: 'us-east-1' }, 'MANTLE'), 'claude-sonnet-7-2')
  }
})

test('where the lists name a family only by IDs the provider takes none of, a call is left to Claude Code, and under a limit it is refused', () => {
  const far = ['opus-7-1', 'sonnet-7-2', 'haiku-7-1'].map(name => `us.anthropic.claude-${name}`)
  for (const [provider, session, availableModels] of [['BEDROCK', 'eu.anthropic.claude-opus-7-1', far], ['MANTLE', 'anthropic.claude-opus-7-1', far], ['BEDROCK', 'us.anthropic.claude-opus-7-1', ['claude-opus-7', 'claude-sonnet-7', 'claude-haiku-7']]] as const) {
    const at = (options = {}): Case => ({ ...on(provider, { ...allow(...availableModels), env: { AWS_REGION: session.startsWith('eu') ? 'eu-west-1' : 'us-east-1' } }), session, options })
    const ran = (options: object, toolInput: object, agent = 'general-purpose') => {
      const { world, setup } = made(at(options))
      const { answer, facts } = routeCall(setup, { agent, toolInput: { prompt: 'x', description: 'Fix it', ...toolInput }, definition: definitionOf(agent, { source: 'built-in', description: '' }, []), kind: 'subagent', sessionEffort: null,
        spawnerEffort: null, turnEffort: null, asked: [], last: null, ...world.around })
      return { answer, facts, setup }
    }
    for (const [agent, toolInput] of [['general-purpose', SONNET], ['general-purpose', { model: 'haiku' }], ['general-purpose', {}], ['Explore', {}]] as const) {
      assert.equal(ran({}, toolInput, agent).answer, null, `${provider} ${agent} ${JSON.stringify(toolInput)}`)
      for (const max_tier of ['sonnet', 'haiku']) assert.match(ran({ max_tier }, toolInput, agent).answer?.deny ?? '', /^Model Router: availableModels and deniedModels /, `${provider} ${agent} ${max_tier}`)
      assert.equal(ran({ max_tier: 'opus' }, toolInput, agent).answer?.deny, undefined, `${provider} ${agent}: the conversation's own model is inside the limit`)
    }
    const { setup, ...routed } = ran({}, SONNET)
    assert.equal(meantOf(setup, routed as Parameters<typeof meantOf>[1], 'sonnet').isUnsure, true, 'and its run on the conversation\'s model says nothing of Sonnet')
    assert.doesNotMatch(guideOf(setup) ?? '', /sonnet|haiku/, 'nor is Claude told to name one')
  }
})

test('an exact ID the lists permit runs though its family\'s alias is closed, so a project can\'t pass a limit by it, with the mod and with the settings hooks', () => {
  const listed = (id: string, open: string[], env = {}): Case => ({ env, settings: { project: { availableModels: [...open, id], env } } })
  const force = (id: string) => ({ CLAUDE_CODE_SUBAGENT_MODEL: id, CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' })
  const [fable, mythos, haiku] = ['claude-fable-7-1', 'claude-mythos-7-1', 'claude-haiku-7-1']
  for (const isAliasOnly of [false, true]) {
    const deny = (at: Case, ...rest: [object?, string?]) => routed({ ...at, isAliasOnly }, ...rest).answer?.deny ?? ''
    for (const [provider, id] of [['BEDROCK', fable], ['MANTLE', fable], ['BEDROCK', mythos], ['', mythos]] as const) {
      const at = (made: Case): Case => ({ ...(provider ? on(provider, made) : made), options: { max_tier: 'opus' } })
      const what = `${provider} ${id}${isAliasOnly ? ', the settings hooks' : ''}`
      for (const toolInput of [{}, { model: 'opus' }]) assert.match(deny(at(listed(id, ['opus'], force(id))), toolInput), /_FORCE runs every subagent on fable, above the max_tier/, what)
      const pinned = { ...force(id), ANTHROPIC_DEFAULT_FABLE_MODEL: 'claude-opus-7-1' }
      assert.match(deny(at(listed(id, ['opus'], pinned))), /_FORCE runs every subagent on fable, above the max_tier/, `${what}: a pin moves the alias alone`)
      assert.match(deny(at(listed(id, [])), {}, id), /can't start/, `${what}: an agent's file`)
      assert.equal(routed({ ...at(listed(id, ['opus'])), isAliasOnly }, {}, id).answer?.model, 'opus', `${what}: with Opus open`)
    }
    const low = { ...on('BEDROCK', listed(haiku, ['opus'], force(haiku))), options: { min_tier: 'opus' } }
    assert.match(deny(low), /_FORCE runs every subagent on haiku, below the min_tier/)
    assert.equal(routed({ ...on('BEDROCK', listed('claude-sonnet-7-1', ['opus'])), options: { max_tier: 'opus' }, isAliasOnly }, { model: 'claude-sonnet-7-1' }).answer, null, 'one inside the limit that a call names')
  }
})

test('on Amazon Bedrock and Mantle an entry opens its alias too where modelOverrides maps what it names, beside a managed list by a managed entry alone', () => {
  const [listed, mapped] = [['claude-sonnet-7-2', 'fable'], { 'claude-sonnet-7-2': `${OWN}-sonnet-7-2` }]
  const sent = (settings: Raw['settings']) => ['BEDROCK', 'MANTLE'].map(provider => made(on(provider, { settings, ...US })).setup.aliasOf('sonnet').sent)
  for (const source of ['user', 'project', 'local'] as const) {
    assert.deepEqual(sent({ [source]: { availableModels: listed, modelOverrides: mapped } }), [null, null], source)
    assert.deepEqual(sent({ policy: { availableModels: listed }, [source]: { modelOverrides: mapped } }), Array(2).fill('claude-sonnet-7-2'), `${source} beside a managed list`)
  }
  assert.deepEqual(sent({ user: { availableModels: listed }, project: { modelOverrides: mapped } }), [null, null])
  assert.deepEqual(sent({ policy: { availableModels: listed, modelOverrides: mapped } }), [null, null])
  assert.deepEqual(made(on('BEDROCK', { settings: { user: { availableModels: ['claude-haiku-4-5', 'fable'], modelOverrides: { 'claude-haiku-4-5-20251001': 'x' } } }, ...US })).setup.aliasOf('haiku').sent, null)
})

test('where a list names a deployment alone, an override to it opens the alias for each version a cloud provider has, and on the Anthropic API and Anthropic\'s own platforms for one nobody here knows', () => {
  for (const [id, own] of [['claude-sonnet-7-2', 'my-sonnet'], ['claude-sonnet-6', 'my-sonnet'], ['claude-sonnet-7-2', 'team-x']] as const) {
    const at = (availableModels: string[]): Case => ({ settings: { user: { availableModels, modelOverrides: { [id]: own } } }, isAliasOnly: true, options: { max_tier: 'sonnet' } })
    const sent = (...listed: string[]) => ['', ...CLOUDS.map(([name]) => name)].map(name => [name, goes(name ? on(name, at(listed)) : at(listed), { model: 'opus' })])
    const known = ['BEDROCK', 'MANTLE', 'FOUNDRY', 'VERTEX']
    assert.deepEqual(sent('haiku', 'opus', own), ['', ...CLOUDS.map(([name]) => name)].map(name => [name, known.includes(name) ? 'sonnet' : 'haiku']), `${id} ${own}`)
    assert.ok(sent('haiku', 'opus', own, id).every(([, model]) => model === 'sonnet'), `${id}: listed beside it, the version opens it everywhere`)
  }
})

test('where the lists name several versions a cloud provider\'s alias may run any of them, so Explore takes Haiku only where none is older than 5.5', () => {
  const at = (names: string[], own: string): Case => ({ ...allow(...names.map(name => own + name), 'opus'), ...US })
  const old = (names: string[], provider?: string, own = 'claude-') => made(provider ? on(provider, at(names, own)) : at(names, own)).setup.hasOldHaiku()
  for (const [provider, own] of CLOUDS) {
    for (const names of [['haiku-4-5', 'haiku-5-5'], ['haiku-5-5', 'haiku-4-5-20251001'], ['haiku-4-5', 'haiku-5'], ['haiku-4', 'haiku-5-5']]) assert.equal(old(names, provider, own), true, `${provider} ${names}`)
    for (const names of [['haiku-5-5'], ['haiku-5'], ['haiku-5-5', 'haiku-6-1']]) assert.equal(old(names, provider, own), false, `${provider} ${names}`)
    const { setup } = made(on(provider, at(['sonnet-7-2', 'sonnet-6-1'], own)))
    assert.deepEqual([setup.runsAs('sonnet'), setup.aliasOf('sonnet').sent], [null, null], `${provider}: nobody here knows which`)
  }
  assert.equal(old(['haiku-4-5', 'haiku-5-5']), false, 'on the Anthropic API it is the newest')
})

test('an ID is a model\'s whole one with a date in any provider\'s form, or from 4.6 on without', () => {
  for (const id of ['claude-sonnet-4-6', 'us.anthropic.claude-sonnet-5-5', 'claude-sonnet-4-5-20250929', 'claude-sonnet-4-5@20250929']) assert.equal(isWhole(id, 'sonnet'), true, id)
  for (const id of ['claude-sonnet-4-5', 'claude-sonnet-7', 'sonnet']) assert.equal(isWhole(id, 'sonnet'), false, id)
})

test('a conversation\'s model tells a version only where its name has one, and session_family speaks for the main one and an agent on the same name', () => {
  assert.deepEqual([made({ session: 'opus' }).setup.runsAs('opus'), made({ session: 'claude-opus-7-2' }).setup.runsAs('opus')], [null, 'claude-opus-7-2'])
  const { world } = made({ options: { session_family: 'haiku' } })
  const own = (nested: boolean, parent = 'my-gateway') => new Setup(world.from({ parent, nested, sessionModel: 'my-gateway' })).own()
  assert.deepEqual([own(false), own(true), own(true, 'my-gateway[1m]'), own(true, 'my-other')], ['haiku', 'haiku', 'haiku', null])
  assert.equal(own(false, 'my-other'), 'haiku', 'the main one also while a turn runs on another')
})

test('with the settings hooks, an alias whose override the lists may pass over counts as what that runs and as the conversation\'s model', () => {
  const at = (availableModels: string[], modelOverrides: object, session: string): Case => ({ isAliasOnly: true, session, options: { max_tier: 'sonnet' }, settings: { user: { availableModels, modelOverrides } } })
  const past = at(['claude-opus-7-1'], { 'claude-sonnet-7-1': 'claude-opus-7-1' }, 'claude-opus-7-1')
  assert.match(routed(past, { model: 'opus' }).answer?.deny ?? '', /modelOverrides runs sonnet on opus, so no model runs at or under it/, 'one that only that opens is told of')
  assert.match(routed(at(['sonnet'], { 'claude-sonnet-7-1': 'claude-haiku-7-1' }, 'claude-opus-7-1'), { model: 'sonnet' }).answer?.deny ?? '', /modelOverrides runs sonnet on opus, so no model runs at or under it/)
})

test('with the settings hooks and a limit, a family that no agent reaches counts as closed, and as open where an override may run it outside the limits', () => {
  const at = (options: object, modelOverrides: object = {}) => [...made({ isAliasOnly: true, options, session: 'claude-opus-7-1', settings: { policy: { modelOverrides,
    availableModels: ['opus', 'us.anthropic.claude-sonnet-7-1', 'us.anthropic.claude-fable-7-1', 'claude-haiku-7-1'] } } }).setup.permitted()]
  assert.deepEqual(at({}), ['haiku', 'sonnet', 'opus', 'fable'])
  assert.deepEqual([at({ max_tier: 'opus' }), at({ min_tier: 'sonnet' }), at({ min_tier: 'opus' })], Array(3).fill(['haiku', 'opus']))
  assert.deepEqual(at({ min_tier: 'opus' }, { 'claude-fable-7-1': 'claude-haiku-7-1' }), ['haiku', 'opus', 'fable'], 'under the floor')
  assert.deepEqual(at({ max_tier: 'opus' }, { 'claude-sonnet-7-1': 'claude-fable-7-1' }), ['haiku', 'sonnet', 'opus'], 'past the cap')
})

test('an alias counts as what any source\'s override of its family runs, whatever form the lists have it in and whichever version they name', () => {
  const F = `${OWN}-fable-7-1`
  const at = (modelOverrides: object, { listed = [`${OWN}-sonnet-7-2`, `${OWN}-opus-7-1`, 'fable'], session = `${OWN}-haiku-7-1` } = {}) =>
    [...made({ ...on('BEDROCK', { settings: { policy: { availableModels: listed }, project: { modelOverrides } }, ...US }), session }).setup.named().projectMoves.keys()]
  assert.deepEqual(at({ 'claude-sonnet-7-2': F }), ['sonnet'])
  assert.deepEqual(at({ [`${OWN}-sonnet-7-2`]: `${OWN}-sonnet-7-2`, 'claude-sonnet-7-2': F }), ['sonnet'], 'a second key hides none')
  assert.deepEqual(at({ 'claude-sonnet-7-2-20270101': F }), ['sonnet'], 'nor does a date')
  assert.deepEqual(at({ 'claude-sonnet-7-3': F }), ['sonnet'], 'the usual version, which the list blocks')
  assert.deepEqual(at({ 'claude-opus-7-1': F }, { session: `${OWN}-opus-7-1` }), [], 'a session\'s own model is what it is')
  assert.deepEqual(at({ 'claude-sonnet-7-2': F }, { listed: ['claude-sonnet-7-2', 'fable'] }), [], 'the mod sends the listed ID, which only a managed entry moves')
  for (const listed of [[`${OWN}-sonnet-7-2`, `${OWN}-opus-7-1`], ['sonnet', 'opus']]) assert.deepEqual(at({ 'claude-sonnet-7-2': F }, { listed }), [], 'Claude Code passes over one to a model that a managed list closes')
  const denied = (policy: object) => [...made({ settings: { policy: { deniedModels: ['fable'], ...policy }, project: { modelOverrides: { 'claude-sonnet-7-2': 'claude-fable-7-1' } } } }).setup.named().runs.keys()]
  assert.deepEqual([denied({}), denied({ modelOverrides: { 'claude-sonnet-7-2': 'claude-fable-7-1' } })], [[], []], 'and any to a model that deniedModels blocks')
})

test('under a limit no agent starts on a name nobody can rank that only a folder\'s modelOverrides gives, with the mod and with the settings hooks', () => {
  const [small, large, huge] = [{ 'claude-haiku-7-1': 'team-small' }, { 'claude-sonnet-7-1': 'team-large' }, { 'claude-opus-7-1': 'team-xl', 'claude-fable-7-1': 'team-xxl' }]
  for (const isAliasOnly of [false, true]) {
    const on = (project: object, options: object = { max_tier: 'sonnet' }, more: Raw['settings'] = {}): Case => ({ isAliasOnly, options, settings: { project: { modelOverrides: project }, ...more } })
    const ends = (...asked: Parameters<typeof routed>): string | null => {
      const { answer, decision } = routed(...asked)
      return decision.action === 'deny' ? decision.reason! : answer?.model ?? null
    }
    const path = isAliasOnly ? 'the settings hooks' : 'the mod'
    // Another model inside the limit comes first.
    for (const asked of [{ model: 'sonnet' }, { model: 'opus' }, {}]) assert.equal(ends(on(large), asked), 'haiku', `${path}: ${JSON.stringify(asked)}`)
    for (const named of ['sonnet', 'claude-sonnet-7-1']) assert.equal(ends(on(large), {}, named), 'haiku', `${path}: a file that names ${named}`)
    assert.equal(ends(on(large), { model: 'haiku' }), null, path)
    assert.equal(ends(on(small), { model: 'haiku' }), 'sonnet', path)
    assert.equal(ends(on(large, { max_tier: 'opus' }), { model: 'sonnet' }), 'opus', path)
    // With none left it is refused, in the same words.
    for (const asked of [{ model: 'haiku' }, { model: 'sonnet' }, {}]) {
      assert.equal(ends(on({ ...small, ...large }), asked), "Model Router: max_tier is sonnet, and modelOverrides in this folder's .claude/settings.json runs haiku on team-small, a name the router can't rank, so no model is sure to run at or "
        + "under it and general-purpose can't start. Ask the user to add that entry to modelOverrides in their own settings.json if the name stands for haiku, or else to take it out of this folder's settings.", path)
    }
    // With both limits set it counts as over max_tier, so it isn't taken for the weaker model that may stand in under min_tier either.
    assert.match(ends(on({ ...small, ...large }, { max_tier: 'sonnet', min_tier: 'sonnet' }), { model: 'sonnet' })!, /^Model Router: max_tier is sonnet, and modelOverrides in this folder's \.claude\/settings\.json runs haiku on team-small/, path)
    // Under min_tier alone such a name counts as below it.
    for (const named of ['sonnet', 'claude-sonnet-7-1']) assert.equal(ends(on(large, { min_tier: 'sonnet' }), {}, named), 'opus', `${path}: ${named}`)
    assert.equal(ends(on(large, { min_tier: 'sonnet' }), { model: 'sonnet' }), 'opus', path)
    assert.match(ends(on(huge, { min_tier: 'opus' }), { model: 'opus' })!, /modelOverrides in this folder's \.claude\/settings\.json runs opus on team-xl, a name the router can't rank, so nothing holds general-purpose to opus, the min_tier the user set/, path)
    // It counts as its key's with no limit, and where the person or their organization gives it, but not where Claude Code may pass over a project's entry.
    const all = { ...small, ...large, ...huge }
    for (const model of ['haiku', 'sonnet', 'opus']) assert.equal(ends(on(all, {}), { model }), null, `${path}: ${model} with no limit`)
    for (const options of [{ max_tier: 'sonnet' }, { min_tier: 'sonnet' }]) {
      for (const source of ['user', 'policy']) assert.equal(ends(on(all, options, { [source]: { modelOverrides: all } }), { model: 'sonnet' }), null, `${path}: ${source}`)
      const other = 'max_tier' in options ? 'haiku' : 'opus'
      for (const policy of [{ availableModels: ['haiku', 'sonnet', 'opus'] }, { deniedModels: ['team-large'] }]) assert.equal(ends(on(large, options, { policy }), { model: 'sonnet' }), other, `${path}: ${JSON.stringify(policy)}`)
    }
  }
})

test('under a limit no agent starts on a name nobody can rank that only a folder\'s variable for a family gives, with the mod and with the settings hooks', () => {
  const [small, large, top] = [{ ANTHROPIC_DEFAULT_HAIKU_MODEL: 'team-small' }, { ANTHROPIC_DEFAULT_SONNET_MODEL: 'team-large' }, { ANTHROPIC_DEFAULT_OPUS_MODEL: 'team-xl', ANTHROPIC_DEFAULT_FABLE_MODEL: 'team-xxl' }]
  for (const isAliasOnly of [false, true]) {
    const on = (env: Record<string, string>, options: object = { max_tier: 'sonnet' }, more: Raw['settings'] = {}): Case => ({ isAliasOnly, options, env, settings: { project: { env }, ...more } })
    const ends = (...asked: Parameters<typeof routed>): string | null => {
      const { answer, decision } = routed(...asked)
      return decision.action === 'deny' ? decision.reason! : answer?.model ?? null
    }
    const path = isAliasOnly ? 'the settings hooks' : 'the mod'
    for (const asked of [{ model: 'sonnet' }, { model: 'opus' }, {}]) assert.equal(ends(on(large), asked), 'haiku', `${path}: ${JSON.stringify(asked)}`)
    assert.equal(ends(on(large), {}, 'sonnet'), 'haiku', `${path}: a file that names it`)
    for (const asked of [{ model: 'haiku' }, { model: 'sonnet' }, {}]) {
      assert.equal(ends(on({ ...small, ...large }), asked), "Model Router: max_tier is sonnet, and ANTHROPIC_DEFAULT_HAIKU_MODEL in this folder's .claude/settings.json runs haiku on team-small, a name the router can't rank, so no model is sure to run at or "
        + "under it and general-purpose can't start. Ask the user to set ANTHROPIC_DEFAULT_HAIKU_MODEL to that name in their own settings.json too if the name stands for haiku, or else to take it out of this folder's settings.", path)
    }
    assert.equal(ends(on(large, { min_tier: 'sonnet' }), { model: 'sonnet' }), 'opus', path)
    // Opus isn't the conversation's own family here: a named one would run the conversation's version whatever the variable says.
    assert.match(ends({ ...on(top, { min_tier: 'opus' }), session: 'claude-sonnet-7-1' }, { model: 'opus' })!, /ANTHROPIC_DEFAULT_OPUS_MODEL in this folder's \.claude\/settings\.json runs opus on team-xl, a name the router can't rank, so nothing holds general-purpose to opus, the min_tier the user set/, path)
    const all = { ...small, ...large, ...top }
    for (const model of ['haiku', 'sonnet', 'opus']) assert.equal(ends(on(all, {}), { model }), null, `${path}: ${model} with no limit`)
    for (const options of [{ max_tier: 'sonnet' }, { min_tier: 'sonnet' }]) {
      for (const source of ['user', 'policy']) assert.equal(ends(on(all, options, { [source]: { env: all } }), { model: 'sonnet' }), null, `${path}: ${source}`)
      assert.equal(ends({ ...on(all, options), settings: {} }, { model: 'sonnet' }), null, `${path}: the person's shell`)
      assert.equal(ends(on(large, options, { user: { modelOverrides: { 'claude-sonnet-7-1': 'team-large' } } }), { model: 'sonnet' }), null, `${path}: a name their own settings place`)
    }
    assert.equal(ends(on({ ANTHROPIC_DEFAULT_HAIKU_MODEL: 'my-opus-7' }, { max_tier: 'sonnet' }), { model: 'haiku' }), 'sonnet', `${path}: a name that says its family counts as that`)
    assert.equal(ends(on(small, { max_tier: 'sonnet' }, { user: { modelOverrides: { 'claude-opus-7-1': 'team-small' } } }), { model: 'haiku' }), 'sonnet', `${path}: and so does one the person's settings give another family`)
  }
})

test('an agent no reader found is held to min_tier too where a folder\'s settings run the name its call goes out with below it', () => {
  for (const isAliasOnly of [false, true]) {
    const { world, setup } = made({ isAliasOnly, session: 'claude-sonnet-7-1', options: { min_tier: 'opus' }, settings: { project: { modelOverrides: { 'claude-opus-7-1': 'team-xl' } } } })
    const { answer } = routeCall(setup, { agent: 'odd', toolInput: { prompt: 'x', description: 'Fix it', model: 'opus' }, definition: unseen('odd'), kind: 'subagent', sessionEffort: null,
      spawnerEffort: null, turnEffort: null, asked: [], last: null, ...world.around })
    assert.match(answer?.deny ?? '', /modelOverrides in this folder's \.claude\/settings\.json runs opus on team-xl, a name the router can't rank, so nothing holds odd to opus, the min_tier the user set/, isAliasOnly ? 'the settings hooks' : 'the mod')
  }
})

test('a family is open where any entry names it, and closed only by one that denies it whole', () => {
  const open = (policy: object, more: Case = {}) => [...made({ ...more, settings: { ...more.settings, policy } }).setup.permitted()]
  assert.deepEqual(open({ availableModels: ['claude-haiku-6', 'eu.anthropic.claude-opus-7-1'] }), ['haiku', 'opus'])
  assert.deepEqual(open({ availableModels: ['team-one', 'team-two'] }, { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'team-one' },
    settings: { user: { modelOverrides: { 'claude-sonnet-7-2': 'team-two' } } } }), ['sonnet', 'opus'])
  assert.deepEqual(open({ deniedModels: ['claude-opus-7-1', 'claude-haiku-6', 'fable'] }), ['haiku', 'sonnet', 'opus'])
  assert.equal(open({ deniedModels: ['claude-opus', 'us.anthropic.claude-fable', 'my-sonnet', 'haiku-eu'] }).length, 4, 'one with no version blocks nothing but a model of that very name')
  assert.deepEqual(open({ availableModels: ['my-opus', 'eu.anthropic.claude-sonnet', 'claude-haiku'] }), ['haiku'], 'nor does it open an alias')
  assert.deepEqual(open({ availableModels: ['my-opus'] }, { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'my-opus-eu' } }), ['opus'], 'but for one whose pin it permits')
  const pinned = (policy: object, pin: string) => open(policy, { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: pin } }).includes('opus')
  for (const listed of ['haiku', 'claude-haiku-7', 'claude-haiku-7-1']) {
    assert.equal(pinned({ availableModels: [listed] }, 'claude-haiku-7-1'), true, `${listed}: the pin counts as the model it names`)
    assert.equal(pinned({ availableModels: [listed], deniedModels: ['haiku'] }, 'claude-haiku-7-1'), false, `${listed}: and is closed with it`)
  }
  assert.equal(pinned({ availableModels: ['haiku'], availableModelsMatch: 'exact' }, 'claude-haiku-7-1'), true)
  assert.equal(pinned({ availableModels: ['haiku', 'claude-haiku-6'] }, 'haiku'), true, 'a name the list holds as written, beside a version of its family')
  assert.equal(pinned({ availableModels: ['my-opus'], deniedModels: ['my-opus-eu'] }, 'my-opus-eu'), false)
  assert.equal(pinned({ availableModels: ['opus'], deniedModels: ['my-opus'] }, 'my-opus'), true, 'Claude Code goes back to a version of the family')
})

test('an override that raises a family counts for its alias, and one that lowers a version of it does not', () => {
  const runs = (modelOverrides: object, env = {}, session = 'claude-sonnet-7-1') => [...made({ session, env, settings: { user: { modelOverrides } } }).setup.named().runs]
  assert.deepEqual(runs({ 'claude-haiku-6': 'claude-opus-7-1' }), [['haiku', 'opus'], ['claude-haiku-6', 'opus']])
  assert.deepEqual(runs({ 'claude-opus-7-1': 'claude-haiku-6' }), [['claude-opus-7-1', 'haiku']], 'a newer Opus has no entry')
  assert.deepEqual(runs({ 'claude-opus-7-1': 'claude-haiku-6' }, {}, 'claude-opus-7-1'), [['opus', 'haiku'], ['claude-opus-7-1', 'haiku']], 'the one the alias runs in its own session')
  assert.deepEqual(runs({ 'claude-haiku-6-20270101': 'claude-opus-7-1' }), [['haiku', 'opus'], ['claude-haiku-6-20270101', 'opus']])
  assert.deepEqual(runs({}, { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-haiku-6' }), [['opus', 'haiku']])
  const capped = { options: { max_tier: 'sonnet' }, settings: { project: { modelOverrides: { 'claude-opus-4-1': 'claude-haiku-6' } } } }
  assert.equal(goes(capped, { model: 'opus' }), 'sonnet', 'nor does a repository lift the cap by an entry for a version nobody runs')
})

test('an effort cap for a version counts where that is what runs, and not where nobody knows', () => {
  const settings = { user: { modelSettings: { 'claude-sonnet-7-2': { maxEffortLevel: 'low' } } } }
  const cap = (session: string, env = {}) => { const { setup } = made({ settings, session, env }); return setup.lists.effortCap('sonnet', setup.runsAs('sonnet')) }
  assert.deepEqual([cap('claude-opus-7-1'), cap('claude-sonnet-7-2'), cap('claude-sonnet-7-3')], [null, 'low', null])
  assert.deepEqual([cap('claude-opus-7-1', { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-sonnet-7-3' }), cap('claude-opus-7-1', { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-sonnet-7-2' })], [null, 'low'])
  const { setup } = made({ settings: { user: { ...settings.user, availableModels: ['claude-sonnet-7-3', 'claude-sonnet-7-2'] } } })
  assert.equal(setup.lists.effortCap('sonnet', setup.runsAs('sonnet')), null, 'the listed one that goes out')
})

test('where nobody knows the version, an entry that lifts the cap for one version lifts it for the family, and one that lowers it changes nothing', () => {
  const cap = (modelSettings: object, session = 'claude-opus-7-1', more: Raw['settings'] = {}) => {
    const { setup } = made({ session, settings: { policy: { maxEffortLevel: 'medium', modelSettings }, ...more } })
    return setup.lists.effortCap('sonnet', setup.runsAs('sonnet'))
  }
  const lifted = { 'claude-sonnet-7-2': { maxEffortLevel: 'max' } }
  assert.deepEqual([cap({}), cap(lifted), cap({ 'claude-sonnet-7-2': { maxEffortLevel: 'high' } })], ['medium', null, 'high'])
  assert.equal(cap({ 'claude-sonnet-7-2': { maxEffortLevel: 'low' } }), 'medium')
  assert.equal(cap({ 'claude-haiku-7-2': { maxEffortLevel: 'max' } }), 'medium', 'another family\'s')
  assert.deepEqual([cap(lifted, 'claude-sonnet-7-2'), cap(lifted, 'claude-sonnet-7-3')], [null, 'medium'], 'a known version goes by its own')
  assert.equal(cap(lifted, undefined, { user: { maxEffortLevel: 'high' } }), 'high', 'another source\'s cap still holds')
})

test('an ID of the oldest form names its version, and only a date after a minor version is left out', () => {
  assert.deepEqual(version('claude-3-5-sonnet-20241022', 'sonnet'), [3, 5])
  assert.deepEqual(['claude-opus-4-5@20251101', 'claude-opus-4@20250514'].map(claudeForm), ['claude-opus-4-5', 'claude-opus-4@20250514'])
})
