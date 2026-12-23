// What the main conversation runs on before its first request shows it, and the question a session below the recommended setups gets.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import type { Raw } from '../../plugins/model-router/hooks/core/world.ts'

const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { question, running, startEffort } = await import('../../plugins/model-router/hooks/core/session.ts')

type Made = { env?: Record<string, string>; settings?: Raw['settings']; model?: string }
const made = ({ env = {}, settings = {}, model = 'claude-haiku-5-5' }: Made = {}) =>
  new Setup(worldOf({ files: { shipped }, options: {}, env: new Map(Object.entries(env)), settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...settings },
    marks: {}, now: 1_790_000_000_000 }).from({ parent: model, nested: false, sessionModel: model }))
const LEVEL = 'CLAUDE_CODE_EFFORT_LEVEL'

test('a model with no effort set runs at Claude Code\'s own default, whatever its version', () => {
  const at = (model: string) => startEffort(made(), model)
  assert.deepEqual(['claude-opus-5-6', 'claude-sonnet-5', 'haiku', 'claude-fable-9-1', 'claude-mythos-5-2'].map(at), ['medium', 'medium', 'medium', 'medium', 'medium'])
  assert.equal(at('my-deployment'), null)
  assert.equal(startEffort(made({ settings: { user: { effortLevel: 'high' } } }), 'claude-opus-5-6'), 'medium', 'Claude Code passes over the user file\'s own level')
})

test('auto and unset leave Claude Code\'s default, which a cap holds', () => {
  const at = (value: string, settings = {}) => startEffort(made({ env: { [LEVEL]: value }, settings }), 'claude-sonnet-5-6', 'high')
  assert.deepEqual([at('auto'), at('UNSET'), at('auto', { user: { maxEffortLevel: 'low' } }), at('turbo')], ['medium', 'medium', 'low', 'high'])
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

test('a setup is recommended from its family\'s lowest effort up, on any version', () => {
  const at = (model: string, effort: string | null) => running(made(), model, effort)?.recommended
  assert.deepEqual([at('claude-opus-5-6', 'medium'), at('claude-opus-5-6', 'low'), at('claude-sonnet-5-6', 'medium'), at('claude-sonnet-5-6', 'high')], [true, false, false, true])
  assert.deepEqual([at('claude-opus-5', 'high'), at('claude-haiku-5-5', 'max'), at('claude-opus-5-6', null), at('my-deployment', 'high')], [true, false, false, undefined])
  assert.equal(running(made(), 'claude-opus-5-6', 'turbo')!.effort, null)
})

const asked = (more: Made, model = 'claude-haiku-5-5', effort: string | null = 'medium') => question(made({ model, ...more }), model, effort)
const labels = (more: Made, model?: string, effort?: string) => asked(more, model, effort)?.options.map(option => option.label)

test('a session on a strong model at a low effort is offered that model with no switch of it', () => {
  const [first] = asked({ settings: { project: { effortLevel: 'low' } } }, 'claude-opus-5-6', 'low')!.options
  assert.deepEqual([first!.label, first!.family, first!.model], ['Opus (Recommended)', 'opus', undefined])
  assert.equal(first!.then!.question, 'Which effort for Opus? Claude Code keeps this model and effort as your default for new sessions.')
  assert.deepEqual(first!.then!.options[0], { label: "medium (Recommended, Claude Code's default)", done: 'This session is now on Opus at medium.', effort: 'medium' })
  assert.equal(asked({}, 'claude-opus-5', 'low')!.options[0]!.model, undefined, 'on any version of the family')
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

test('each family the lists leave open is offered by its alias, on any provider and past any pin', () => {
  const STAY = 'Stay on Haiku at medium'
  const ALL = ['Opus (Recommended)', 'Fable (the strongest model)', 'Sonnet (at high effort or higher)', STAY]
  assert.deepEqual(labels({ settings: { user: { availableModels: ['opus', 'haiku'] } } }), ['Opus (Recommended)', STAY])
  assert.equal(asked({ settings: { user: { availableModels: ['haiku'] } } }), null)
  assert.deepEqual(asked({ settings: { user: { availableModels: ['claude-opus-4-1', 'haiku'] } } })!.options.map(option => option.model), ['opus', undefined])
  assert.deepEqual(labels({ env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-opus-4-6' } }), ALL)
  for (const name of ['BEDROCK', 'MANTLE', 'ANTHROPIC_AWS']) assert.deepEqual(labels({ env: { [`CLAUDE_CODE_USE_${name}`]: '1' } }), ALL, name)
})
