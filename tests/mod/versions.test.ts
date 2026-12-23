// The plugin knows model families and no version, so a new release needs no change to it.
import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import type { Raw } from '../../plugins/model-router/hooks/core/world.ts'

const { definitionOf } = await import('../../plugins/model-router/hooks/core/agents.ts')
const { routeCall } = await import('../../plugins/model-router/hooks/core/call.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

const PLUGIN = resolve(import.meta.dirname, '../../plugins/model-router')
// The display is being rebuilt with no price table: until then its own names a version for each price.
const LATER = 'hooks/mod/view.ts'

test('no file of the plugin names a version of a model', () => {
  const named = ['hooks', 'config', 'skills', 'agents'].flatMap(folder => readdirSync(join(PLUGIN, folder), { recursive: true, withFileTypes: true })
    .filter(file => file.isFile() && !file.name.endsWith('.test.ts')).map(file => join(file.parentPath, file.name).slice(PLUGIN.length + 1).replaceAll('\\', '/')))
    .filter(path => path !== LATER && /claude-(?:haiku|sonnet|opus|fable|mythos)-\d/.test(readFileSync(join(PLUGIN, path), 'utf8')))
  assert.deepEqual(named, [])
})

type Case = { settings?: Raw['settings']; env?: Record<string, string>; options?: object; session?: string; agents?: object }
const made = ({ settings = {}, env = {}, options = {}, session = 'claude-opus-7-1', agents }: Case = {}) => {
  const world = worldOf({ files: { shipped, user: { agents } }, options: { ...options }, env: new Map(Object.entries(env)), marks: {}, now: 1,
    settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...settings } })
  return { world, setup: new Setup(world.from({ parent: session, nested: false, sessionModel: session })) }
}
/** What a call goes out on, null where it is left as Claude made it. */
const goes = (at: Case, toolInput: object = {}, model: string | null = null): string | null => {
  const { world, setup } = made(at)
  const definition = { ...definitionOf('general-purpose', { source: 'built-in', description: '' }, []), ...(model ? { source: 'user', model } : {}) }
  return routeCall(setup, { agent: 'general-purpose', toolInput: { prompt: 'x', description: 'Fix it', ...toolInput }, definition, kind: 'subagent', sessionEffort: null,
    spawnerEffort: null, turnEffort: null, asked: null, last: null, ...world.around }).answer?.model ?? null
}
const allow = (...availableModels: string[]): Case => ({ settings: { policy: { availableModels } } })

test('a call goes out on the family\'s alias, on any provider', () => {
  assert.equal(goes({}), 'sonnet')
  for (const name of ['BEDROCK', 'VERTEX', 'FOUNDRY', 'MANTLE', 'ANTHROPIC_AWS']) assert.equal(goes({ env: { [`CLAUDE_CODE_USE_${name}`]: '1' } }), 'sonnet', name)
  assert.equal(goes({ options: { max_tier: 'sonnet' } }, { model: 'claude-opus-7-1' }), 'sonnet')
})

test('a cloud provider\'s user picks the version with a pin: the alias still goes out, and the limits go by what the pin runs', () => {
  for (const name of ['BEDROCK', 'VERTEX', 'FOUNDRY', 'ANTHROPIC_AWS']) {
    const at = (env: Record<string, string>, options = {}): Case => ({ env: { [`CLAUDE_CODE_USE_${name}`]: '1', ...env }, options })
    const [haiku, sonnet] = [{ ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-haiku-7-1' }, { ANTHROPIC_DEFAULT_SONNET_MODEL: 'eu.anthropic.claude-sonnet-7-2' }]
    assert.equal(goes(at(sonnet)), 'sonnet', name)
    assert.equal(goes(at({ ...haiku, ...sonnet }, { max_tier: 'haiku' }), { model: 'opus' }), 'haiku', name)
    assert.equal(goes(at({ ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-opus-7-1' }, { max_tier: 'sonnet' }), { model: 'haiku' }), 'sonnet', `${name}: a pin over the cap`)
  }
})

test('an ID goes out where the call, the agent\'s file or a rule names it', () => {
  assert.equal(goes({}, { model: 'claude-sonnet-7-2' }), 'claude-sonnet-7-2')
  assert.equal(goes({}, {}, 'claude-haiku-6'), 'claude-haiku-6')
  assert.equal(goes({ agents: { 'general-purpose': { model: 'claude-opus-6-3' } } }), 'claude-opus-6-3')
  assert.equal(goes({ session: 'claude-opus-4-6[1m]' }, { model: 'opus', effort: 'low' }), null)
  assert.equal(goes({ session: 'claude-sonnet-4-6[1m]' }), 'claude-sonnet-4-6[1m]', 'the parent\'s own, for its window')
})

test('where the lists name only versions of a family, the newest of them goes out as it is written', () => {
  assert.equal(goes(allow('claude-sonnet-7-2', 'claude-sonnet-7-10', 'claude-sonnet-6', 'opus')), 'claude-sonnet-7-10')
  assert.equal(goes(allow('sonnet', 'claude-sonnet-7-2')), 'claude-sonnet-7-2', 'an entry with a version turns off the family\'s own')
  assert.equal(goes(allow('sonnet', 'claude-opus-7-1')), 'sonnet')
  assert.equal(goes(allow('claude-sonnet', 'claude-sonnet-7-2')), 'sonnet', 'one that names every version')
  assert.equal(goes(allow('claude-opus-7-1', 'claude-sonnet-7-2'), { model: 'opus', effort: 'low' }), 'claude-opus-7-1', 'a call left as it is too')
  assert.equal(goes(allow('claude-opus-7-1', 'claude-sonnet-7-2'), { model: 'claude-sonnet-7-3' }), 'claude-sonnet-7-2')
  assert.equal(goes({ settings: { policy: { availableModels: ['claude-sonnet-7-3', 'claude-sonnet-7-2'], deniedModels: ['claude-sonnet-7-3'] } } }), 'claude-sonnet-7-2')
})

test('of a list for several providers, the entries in the form of the conversation\'s own model count first', () => {
  const both = allow('claude-sonnet-7-2', 'us.anthropic.claude-sonnet-7-3', 'eu.anthropic.claude-sonnet-7-4', 'opus')
  assert.equal(goes(both), 'claude-sonnet-7-2')
  assert.equal(goes({ ...both, session: 'us.anthropic.claude-opus-7-1' }), 'us.anthropic.claude-sonnet-7-3')
  assert.equal(goes({ ...allow('us.anthropic.claude-sonnet-7-3'), session: 'opus' }), 'us.anthropic.claude-sonnet-7-3')
})

test('a pin the lists permit keeps the alias, and one they block gives way to a listed version', () => {
  const pinned = (pin: string, ...listed: string[]) => goes({ ...allow(...listed), env: { ANTHROPIC_DEFAULT_SONNET_MODEL: pin } })
  assert.equal(pinned('claude-sonnet-6', 'claude-sonnet-6', 'claude-sonnet-7-2'), 'sonnet')
  assert.equal(pinned('team-sonnet', 'team-sonnet', 'claude-sonnet-7-2'), 'sonnet')
  assert.equal(pinned('claude-sonnet-6', 'claude-sonnet-7-2'), 'claude-sonnet-7-2')
})

test('a listed version that goes out for its family counts as what it runs itself, whatever the alias\'s pin says', () => {
  const at = (more: object, max_tier = 'haiku', env = {}): Case =>
    ({ options: { max_tier }, env, settings: { policy: { availableModels: ['claude-haiku-6', 'claude-sonnet-7-2'], ...more } } })
  const low = { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-haiku-5-9' }
  assert.equal(goes(at({}, 'haiku', low)), 'claude-haiku-6', 'Sonnet is over the cap, though its blocked pin is not')
  assert.equal(goes(at({ modelOverrides: { 'claude-sonnet-7-2': 'claude-opus-7-1' } }, 'sonnet')), 'claude-haiku-6')
  assert.equal(goes(at({ modelOverrides: { 'claude-sonnet-6': 'claude-opus-7-1' } }, 'sonnet')), 'claude-sonnet-7-2', 'an override for a version that does not go out')
})

test('a family is open where any entry names it, and closed only by one that denies it whole', () => {
  const open = (policy: object, more: Case = {}) => [...made({ ...more, settings: { ...more.settings, policy } }).setup.permitted()]
  assert.deepEqual(open({ availableModels: ['claude-haiku-6', 'eu.anthropic.claude-opus-7-1'] }), ['haiku', 'opus'])
  assert.deepEqual(open({ availableModels: ['team-one', 'team-two'] }, { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'team-one' },
    settings: { user: { modelOverrides: { 'claude-sonnet-7-2': 'team-two' } } } }), ['sonnet', 'opus'])
  assert.deepEqual(open({ deniedModels: ['claude-opus-7-1', 'claude-haiku-6', 'fable'] }), ['haiku', 'sonnet', 'opus'])
  assert.deepEqual(open({ deniedModels: ['claude-opus', 'us.anthropic.claude-fable'] }), ['haiku', 'sonnet'])
})

test('an override that raises a family counts for its alias, and one that lowers a version of it does not', () => {
  const runs = (modelOverrides: object, env = {}) => [...made({ env, settings: { user: { modelOverrides } } }).setup.runs()]
  assert.deepEqual(runs({ 'claude-haiku-6': 'claude-opus-7-1' }), [['haiku', 'opus'], ['claude-haiku-6', 'opus']])
  assert.deepEqual(runs({ 'claude-opus-7-1': 'claude-haiku-6' }), [['claude-opus-7-1', 'haiku']], 'a newer Opus has no entry')
  assert.deepEqual(runs({ 'claude-haiku-6-20270101': 'claude-opus-7-1' }), [['haiku', 'opus'], ['claude-haiku-6-20270101', 'opus'], ['claude-haiku-6', 'opus']])
  assert.deepEqual(runs({}, { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-haiku-6' }), [['opus', 'haiku']])
  const capped = { options: { max_tier: 'sonnet' }, settings: { project: { modelOverrides: { 'claude-opus-4-1': 'claude-haiku-6' } } } }
  assert.equal(goes(capped, { model: 'opus' }), 'sonnet', 'nor does a repository lift the cap by an entry for a version nobody runs')
})

test('an effort cap for a version counts where that is what runs, and any of the family\'s where nobody knows', () => {
  const settings = { user: { modelSettings: { 'claude-sonnet-7-2': { maxEffortLevel: 'low' } } } }
  const cap = (session: string, env = {}) => { const { setup } = made({ settings, session, env }); return setup.lists.effortCap('sonnet', setup.runsAs('sonnet')) }
  assert.deepEqual([cap('claude-opus-7-1'), cap('claude-sonnet-7-2'), cap('claude-sonnet-7-3')], ['low', 'low', null])
  assert.deepEqual([cap('claude-opus-7-1', { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-sonnet-7-3' }), cap('claude-opus-7-1', { ANTHROPIC_DEFAULT_SONNET_MODEL: 'my-sonnet' })], [null, 'low'])
  const { setup } = made({ settings: { user: { ...settings.user, availableModels: ['claude-sonnet-7-3', 'claude-sonnet-7-2'] } } })
  assert.equal(setup.lists.effortCap('sonnet', setup.runsAs('sonnet')), null, 'the listed one that goes out')
})
