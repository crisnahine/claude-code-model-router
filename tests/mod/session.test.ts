// What the main conversation runs on before its first request shows it, and the question a session below the recommended setups gets.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import type { Raw } from '../../plugins/model-router/hooks/core/world.ts'

const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { isOld, question, running, startEffort } = await import('../../plugins/model-router/hooks/core/session.ts')

type Made = { env?: Record<string, string>; settings?: Raw['settings']; version?: string; marks?: Raw['marks']; model?: string }
const made = ({ env = {}, settings = {}, version = '2.1.357', marks = {}, model = 'claude-haiku-5-5' }: Made = {}) =>
  new Setup(worldOf({ files: { shipped }, options: {}, env: new Map(Object.entries(env)), settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...settings },
    version, folder: '/work', marks, now: 1_790_000_000_000 }).from({ parent: model, nested: false, sessionModel: model }))
const LEVEL = 'CLAUDE_CODE_EFFORT_LEVEL'

test('a model with no effort set runs at Claude Code\'s own default for its version', () => {
  const at = (model: string) => startEffort(made(), model)
  assert.deepEqual(['claude-opus-5-6', 'claude-sonnet-5-5', 'claude-haiku-5-5', 'claude-fable-5-2'].map(at), ['medium', 'medium', 'medium', 'medium'])
  assert.deepEqual(['claude-opus-5', 'claude-opus-4-8', 'claude-opus-4-7', 'claude-opus-4-6', 'claude-sonnet-4-6', 'claude-fable-5-1'].map(at), ['high', 'high', 'xhigh', 'high', 'high', 'high'])
  assert.deepEqual(['claude-opus-4-5', 'claude-sonnet-4-5', 'claude-haiku-4-5', 'my-deployment'].map(at), [null, null, null, null], 'takes no effort')
  assert.equal(startEffort(made(), 'claude-opus-4-5', 'high'), null, 'nor one the flag names')
})

test('auto and unset send no effort, so the API\'s default runs, or under a cap Claude Code\'s own', () => {
  const at = (model: string, value = 'auto', settings = {}) => startEffort(made({ env: { [LEVEL]: value }, settings }), model)
  assert.deepEqual(['claude-opus-5-5', 'claude-sonnet-5-5', 'claude-sonnet-5-6', 'claude-haiku-5-5', 'claude-fable-5-2', 'claude-opus-4-7'].map(model => at(model)),
    ['medium', 'high', 'medium', 'medium', 'high', 'high'])
  assert.equal(at('claude-sonnet-5-5', 'unset'), 'high')
  assert.equal(at('claude-sonnet-5-5', 'auto', { user: { maxEffortLevel: 'high' } }), 'medium')
  assert.equal(at('claude-opus-4-7', 'auto', { user: { maxEffortLevel: 'medium' } }), 'medium')
  assert.equal(at('claude-sonnet-5-5', 'turbo'), 'medium', 'no level at all')
})

test('a managed level beats the variable, which beats the flag, the settings and the default, and a cap holds each', () => {
  const at = (settings: Raw['settings'], env = {}, flag: string | null = null) => startEffort(made({ env, settings }), 'claude-opus-5-6', flag)
  const saved = { project: { effortLevel: 'low' } }
  assert.equal(at(saved), 'low')
  assert.equal(at(saved, {}, 'high'), 'high')
  assert.equal(at(saved, { [LEVEL]: 'XHIGH' }, 'high'), 'xhigh')
  assert.equal(at({ ...saved, policy: { lockedEffortLevel: 'medium' } }, { [LEVEL]: 'xhigh' }, 'high'), 'medium')
  assert.equal(at({ user: { maxEffortLevel: 'medium' } }, { [LEVEL]: 'xhigh' }), 'medium')
  assert.equal(at({}, {}, 'fast'), 'medium', 'a flag that is no level')
})

test('a Claude Code from before a model runs it at high', () => {
  const at = (version: string, model: string, env = {}, settings = {}) => startEffort(made({ version, env, settings }), model)
  assert.deepEqual([at('2.1.353', 'claude-opus-5-6'), at('2.1.353', 'claude-opus-5-7'), at('2.1.353', 'claude-opus-5-5'), at('2.1.354', 'claude-opus-5-6'), at('', 'claude-opus-5-6')],
    ['high', 'high', 'medium', 'medium', 'medium'])
  assert.equal(at('2.1.353', 'claude-opus-5-6', { [LEVEL]: 'auto' }), 'medium', "the API's default")
  assert.equal(at('2.1.353', 'claude-opus-5-6', { [LEVEL]: 'auto' }, { user: { maxEffortLevel: 'high' } }), 'high')
})

test('an alias the provider keeps on an older model runs that one in the conversation, and the newest where its ID is sent', () => {
  const setup = made({ env: { CLAUDE_CODE_USE_VERTEX: '1' } })
  assert.deepEqual([startEffort(setup, 'haiku'), startEffort(setup, 'haiku', null, false)], ['medium', null])
})

test('a model is old below its family\'s newest, and an alias where it is known to lag', () => {
  const old = (model: string, more: Made = {}) => isOld(made(more), model)
  assert.deepEqual(['claude-opus-5', 'claude-opus-4-8', 'claude-opus-5-5', 'claude-opus-5-6', 'claude-opus', 'my-deployment'].map(model => old(model)), [true, true, false, false, false, false])
  const vertex = { env: { CLAUDE_CODE_USE_VERTEX: '1' } }
  assert.deepEqual([old('haiku', vertex), old('Haiku[1m]', vertex), old('opus', vertex), old('haiku')], [true, true, false, false])
  assert.equal(old('haiku', { env: { CLAUDE_CODE_USE_MANTLE: '1' } }), false, 'only aliases are sent there')
  const bedrock = { env: { CLAUDE_CODE_USE_BEDROCK: '1' } }
  assert.equal(old('sonnet', bedrock), false, 'no run has told yet')
  const place = worldOf({ files: { shipped }, options: {}, env: new Map(Object.entries(bedrock.env)), settings: {}, version: '2.1.357', folder: '/work', marks: {}, now: 0 }).place
  assert.equal(old('sonnet', { ...bedrock, marks: { sonnet: { alias: { older: true, where: place.where, at: 1_790_000_000_000 } } } }), true)
})

test('a setup is recommended from its family\'s lowest effort up, on a current model', () => {
  const at = (model: string, effort: string | null) => running(made(), model, effort)?.recommended
  assert.deepEqual([at('claude-opus-5-6', 'medium'), at('claude-opus-5-6', 'low'), at('claude-sonnet-5-6', 'medium'), at('claude-sonnet-5-6', 'high')], [true, false, false, true])
  assert.deepEqual([at('claude-opus-5', 'high'), at('claude-haiku-5-5', 'max'), at('claude-opus-5-6', null), at('my-deployment', 'high')], [false, false, false, undefined])
  assert.equal(running(made(), 'claude-opus-5-6', 'turbo')!.effort, null)
})

const asked = (more: Made, model = 'claude-haiku-5-5', effort: string | null = 'medium') => question(made({ model, ...more }), model, effort)
const labels = (more: Made, model?: string, effort?: string) => asked(more, model, effort)?.options.map(option => option.label)

test('a session on a strong model at a low effort is offered that model with no switch of it', () => {
  const [first] = asked({ settings: { project: { effortLevel: 'low' } } }, 'claude-opus-5-6', 'low')!.options
  assert.deepEqual([first!.label, first!.family, first!.model], ['Opus (Recommended)', 'opus', undefined])
  assert.equal(first!.then!.question, 'Which effort for Opus? Claude Code keeps this model and effort as your default for new sessions.')
  assert.deepEqual(first!.then!.options[0], { label: "medium (Recommended, Claude Code's default)", done: 'This session is now on Opus at medium.', effort: 'medium' })
  assert.equal(asked({}, 'claude-opus-5', 'low')!.options[0]!.model, 'opus', 'an older model of the family is switched')
})

test('one effort left goes with the model, and none leaves the model out', () => {
  const capped = (level: string) => asked({ settings: { user: { maxEffortLevel: level } } })!.options
  assert.deepEqual(capped('medium').map(option => option.label), ['Opus (Recommended)', 'Fable (the strongest model)', 'Stay on Haiku at medium'])
  assert.deepEqual(capped('medium')[0], { family: 'opus', model: 'opus', done: 'This session is now on Opus at medium.', label: 'Opus (Recommended)' })
  assert.equal(capped('high')[2]!.label, 'Sonnet (at high effort)')
  assert.deepEqual([capped('high')[2]!.effort, capped('high')[2]!.then], ['high', undefined])
  assert.equal(capped('xhigh')[2]!.label, 'Sonnet (at high effort or higher)')
})

test('a level managed settings lock is the one effort offered, as their cap holds it', () => {
  const locked = (policy: object) => asked({ settings: { policy } })!.options[0]!
  assert.deepEqual([locked({ lockedEffortLevel: 'high' }).done, locked({ lockedEffortLevel: 'high' }).effort], ['This session is now on Opus at high.', undefined])
  assert.equal(locked({ lockedEffortLevel: 'xhigh', maxEffortLevel: 'high' }).done, 'This session is now on Opus at high.')
  assert.equal(asked({ env: { [LEVEL]: 'xhigh' } })!.options[0]!.done, 'This session is now on Opus at xhigh.')
})

test('a model is offered only where naming it runs its newest version', () => {
  const STAY = 'Stay on Haiku at medium'
  assert.deepEqual(labels({ settings: { user: { availableModels: ['opus', 'haiku'] } } }), ['Opus (Recommended)', STAY])
  assert.equal(asked({ settings: { user: { availableModels: ['haiku'] } } }), null)
  assert.deepEqual(labels({ settings: { user: { availableModels: ['claude-opus-4-1', 'fable', 'haiku'] } } }), ['Fable (Recommended)', STAY], 'the alias runs nothing on the list')
  assert.deepEqual(labels({ env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-opus-4-6' } }), ['Fable (Recommended)', 'Sonnet (at high effort or higher)', STAY], 'pinned to an older one')
  assert.equal(labels({ env: { CLAUDE_CODE_USE_MANTLE: '1' } })!.some(label => label.startsWith('Sonnet')), false, 'its alias lags there and no ID can be sent')
  assert.equal(labels({ env: { CLAUDE_CODE_USE_BEDROCK: '1' } })!.some(label => label.startsWith('Sonnet')), false, 'no run has told which one it runs')
  const aws = asked({ env: { CLAUDE_CODE_USE_ANTHROPIC_AWS: '1' }, version: '2.1.353' })!.options.find(option => option.family === 'sonnet')
  assert.equal(aws!.model, 'claude-sonnet-5-5', 'the newest ID in place of an alias that lags')
})
