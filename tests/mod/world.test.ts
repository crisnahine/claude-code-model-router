// What the settings, the variables and the override files read from a machine come to, the same for the mod and the settings hooks.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import type { Raw } from '../../plugins/model-router/hooks/core/world.ts'

const { parsed, slashed, upTo, worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')

const EMPTY = { policy: {}, user: {}, project: {}, local: {}, flag: {} }
const world = ({ env = {}, settings = {}, ...more }: { env?: Record<string, string>; settings?: Raw['settings'] } & Partial<Omit<Raw, 'env' | 'settings'>> = {}) =>
  worldOf({ files: { shipped }, options: {}, env: new Map(Object.entries(env)), settings: { ...EMPTY, ...settings }, marks: {}, now: 1_790_000_000_000, ...more })
const at = { parent: 'claude-opus-5-6', nested: false, sessionModel: 'claude-opus-5-6' }
const sorted = (set: Iterable<string>) => [...set].sort()
const [MODEL, EFFORT, PIN] = ['CLAUDE_CODE_SUBAGENT_MODEL', 'CLAUDE_CODE_SUBAGENT_EFFORT', 'ANTHROPIC_DEFAULT_OPUS_MODEL']

test('a variable is managed, the project\'s or the user\'s by the highest source that sets it', () => {
  const of = (settings: Raw['settings']) => {
    const { around } = world({ env: { [MODEL]: 'haiku', [EFFORT]: 'low' }, settings })
    return [sorted(around.managed), sorted(around.projectPins)]
  }
  const sets = { env: { [MODEL]: 'haiku' } }
  assert.deepEqual(of({}), [[], []])
  assert.deepEqual(of({ project: sets }), [[], [MODEL]])
  assert.deepEqual(of({ local: sets, policy: sets }), [[MODEL], []])
  assert.deepEqual(of({ project: sets, flag: sets }), [[], []])
  assert.deepEqual(of({ user: sets }), [[], []])
})

test('a project source that was not read may set every variable, and is named', () => {
  const { around } = world({ env: { [MODEL]: 'haiku' }, settings: { local: undefined } })
  assert.deepEqual(sorted(around.projectPins), [MODEL])
  assert.deepEqual(around.unread, ['.claude/settings.local.json (not read)'])
  assert.equal(world({ settings: { policy: undefined } }).around.policyUnread, true)
})

test('the user\'s own value stands where a project replaces a variable', () => {
  const { options, from } = world({ env: { [MODEL]: 'opus', [PIN]: 'claude-haiku-5-5' },
    settings: { user: { env: { [MODEL]: 'sonnet', [PIN]: 'claude-opus-5-5' } }, project: { env: { [MODEL]: 'opus', [PIN]: 'claude-haiku-5-5' } } } })
  assert.deepEqual([...options.own], [[MODEL, 'sonnet']])
  assert.deepEqual([...from(at).pins], [['opus', 'claude-haiku-5-5']])
  assert.deepEqual([...from(at).ownPins], [['opus', 'claude-opus-5-5']])
})

test('a name the user points a family at is placed there, and one a project does is not', () => {
  const placed = (source: string, model = 'my-deployment') =>
    new Setup(world({ env: { [PIN]: 'my-deployment' }, settings: { [source]: { env: { [PIN]: 'my-deployment' } } } }).from(at)).placed(model)
  assert.equal(placed('user', 'My-Deployment[1m]'), 'opus')
  assert.equal(placed('policy'), 'opus')
  assert.equal(placed('project'), null)
  const shared = world({ settings: { user: { modelOverrides: { 'claude-opus-5-6': 'one[1m]', 'claude-sonnet-5-6': 'one' } } } })
  const setup = new Setup(shared.from(at))
  assert.deepEqual([setup.placed('one[1m]'), setup.placed('one')], ['opus', 'sonnet'])
})

test('Windows reads a variable\'s name in any case, and nothing else does', () => {
  const settings = { project: { env: { [MODEL.toLowerCase()]: 'haiku' } } }
  const pins = (anyCase: boolean) => sorted(world({ env: { [MODEL]: 'haiku' }, settings, anyCase }).around.projectPins)
  assert.deepEqual([pins(true), pins(false)], [[MODEL], []])
})

test('what a project sets counts as its own only where nothing higher sets it', () => {
  const chain = { fallbackModel: ['fable'], advisorModel: 'opus', env: { CLAUDE_CODE_WEB_SEARCH_MODEL: 'opus' } }
  const env = { CLAUDE_CODE_WEB_SEARCH_MODEL: 'opus' }
  assert.deepEqual(world({ env, settings: { local: chain } }).theirs, { fallback: { models: ['fable'], file: '.claude/settings.local.json' },
    advisor: { model: 'opus', file: '.claude/settings.local.json' }, webSearch: { model: 'opus', file: '.claude/settings.local.json' } })
  assert.deepEqual(world({ env, settings: { project: chain, policy: chain } }).theirs, {})
  assert.deepEqual(world({ settings: { project: { env: chain.env } } }).theirs, {}) // the session runs without it
})

test('an env that is no map leaves its source unread, and a value that is no text sets nothing of the user\'s', () => {
  const pins = (project: object) => sorted(world({ env: { [MODEL]: 'haiku' }, settings: { project } }).around.projectPins)
  assert.deepEqual([pins({ env: 'x' }), pins({ env: null }), pins({}), pins({ env: {} })], [[MODEL], [MODEL], [], []])
  const own = (env: Record<string, string>, value: unknown) =>
    [...world({ env, settings: { user: { env: { [MODEL]: value } }, project: { env: { [MODEL]: 'opus' } } } }).options.own]
  assert.deepEqual([own({ [MODEL]: 'opus' }, 5), own({ [MODEL]: 'opus' }, ''), own({}, 'sonnet')], [[], [], []])
})

test('a managed list that is no list closes every model, and the user\'s own is passed over', () => {
  const open = (settings: Raw['settings']) => new Setup(world({ settings }).from(at)).permitted().size
  assert.deepEqual([open({ policy: { availableModels: 'opus' } }), open({ user: { availableModels: 'opus' } })], [0, 4])
})

test('a name counts as declared once it is text, as it is written and without its suffix', () => {
  const declared = (to: unknown) => [...world({ settings: { user: { modelOverrides: { 'claude-opus-5-6': to } } } }).from(at).declared]
  assert.deepEqual([declared(' One[1m] '), declared('  '), declared(5)], [[['one[1m]', 'opus'], ['one', 'opus']], [], []])
  const { pins, ownPins } = world({ env: { [PIN]: 'claude-opus-5-5' }, settings: { project: { env: { [PIN]: 'claude-opus-5-5' } } } }).from(at)
  assert.deepEqual([pins.size, ownPins.size], [1, 0], 'only a project sets it')
})

test('a file that is missing, broken or no object reads as empty', () => {
  assert.deepEqual([parsed(null), parsed('{'), parsed('[1]'), parsed('null'), parsed('{"a":1}')], [{}, {}, {}, {}, { a: 1 }])
})

test('Windows paths read with forward slashes, and other paths keep their backslashes', () => {
  assert.deepEqual(['C:\\work\\repo\\', '\\\\host\\share', 'C:\\', '/a/b//', '/', '/odd\\name'].map(slashed), ['C:/work/repo', '//host/share', 'C:/', '/a/b', '/', '/odd\\name'])
})

test('the folders between two are listed nearest first, and none for one that is not inside', () => {
  assert.deepEqual([upTo('/a/b/c', '/a'), upTo('/a', '/a'), upTo('/a/b', '/')], [['/a/b/c', '/a/b', '/a'], ['/a'], ['/a/b', '/a', '/']])
  assert.deepEqual([upTo('/ab', '/a'), upTo('/a', '/a/b')], [null, null])
})

test('an option left as it is, blank or misspelled keeps its default, and a cap weaker than the floor wins', () => {
  const of = (options: object, switched: string | null = null) => world({ options: { ...options }, switched }).options
  const { mode, savedMode, delegation, sessionCheck, verifyGate, cap, floor, sessionFamily } = of({})
  assert.deepEqual({ mode, savedMode, delegation, sessionCheck, verifyGate, cap, floor, sessionFamily },
    { mode: 'auto', savedMode: 'auto', delegation: 'off', sessionCheck: 'off', verifyGate: true, cap: null, floor: null, sessionFamily: null })
  const odd = of({ routing_mode: 'x', delegation: '', session_check: 5, max_tier: 'none', min_tier: '${user_config.min_tier}', verify_gate: 'x' })
  assert.deepEqual([odd.mode, odd.delegation, odd.sessionCheck, odd.cap, odd.floor, odd.verifyGate], ['auto', 'off', 'off', null, null, true])
  assert.equal(of({ delegation: 'strict' }).delegation, 'off', 'gone since 0.3.0')
  const set = of({ routing_mode: ' OFF ', delegation: 'On', session_check: ' ASK ', max_tier: ' Opus ', min_tier: 'sonnet', verify_gate: false }, 'auto')
  assert.deepEqual([set.mode, set.savedMode, set.delegation, set.sessionCheck, set.cap, set.floor, set.verifyGate], ['auto', 'off', 'on', 'ask', 'opus', 'sonnet', false])
  assert.deepEqual([of({ max_tier: 'haiku', min_tier: 'opus' }), of({ min_tier: 'haiku' })].map(({ floor, floorIgnored }) => [floor, floorIgnored]), [[null, 'opus'], [null, null]])
  assert.equal(of({ max_tier: 'claude-opus-7' }).cap, null, 'only a name /config lists')
})
