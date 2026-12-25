// What the main conversation runs on before its first request shows it, and the question a session below the recommended setups gets.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import type { Raw } from '../../plugins/model-router/hooks/core/world.ts'

const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { question, running, startEffort, sureEffort } = await import('../../plugins/model-router/hooks/core/session.ts')

type Made = { env?: Record<string, string>; settings?: Raw['settings']; model?: string }
const made = ({ env = {}, settings = {}, model = 'claude-haiku-5-5' }: Made = {}) =>
  new Setup(worldOf({ files: { shipped }, options: {}, env: new Map(Object.entries(env)), settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...settings },
    marks: {}, now: 1_790_000_000_000 }).from({ parent: model, nested: false, sessionModel: model }))
const LEVEL = 'CLAUDE_CODE_EFFORT_LEVEL'

test('a model with no effort set runs at Claude Code\'s own default, which isn\'t known for an older version', () => {
  const at = (model: string, effortLevel?: string) => startEffort(made({ settings: { user: { effortLevel } } }), model)
  assert.deepEqual(['claude-opus-5-6', 'us.anthropic.claude-sonnet-5-5', 'haiku', 'claude-fable-5-2', 'claude-fable-9-1', 'claude-mythos-5-2'].map(id => at(id)), Array(6).fill('medium'))
  const older = ['claude-opus-4-7', 'claude-opus-5', 'claude-sonnet-4-6', 'claude-sonnet-5', 'claude-haiku-4-5-20251001', 'claude-fable-5-1']
  assert.deepEqual(older.map(id => at(id)), Array(6).fill(null))
  assert.deepEqual(older.map(id => at(id, 'low')), Array(6).fill('low'), 'one the person\'s own file sets counts there')
  assert.equal(startEffort(made(), 'claude-sonnet-5', 'high'), 'high')
  assert.equal(at('my-deployment'), null)
  assert.equal(startEffort(made({ settings: { user: { effortLevel: 'high' } } }), 'claude-opus-5-6'), 'medium', 'Claude Code passes over the user file\'s own level')
})

test('under auto and unset no effort is known, but for Claude Code\'s default where a cap has it send one', () => {
  const at = (value: string, settings = {}, model = 'claude-sonnet-5-6') => startEffort(made({ env: { [LEVEL]: value }, settings }), model, 'high')
  assert.deepEqual([at('auto'), at('UNSET'), at('turbo')], [null, null, 'high'])
  const cap = (maxEffortLevel: string) => ({ user: { maxEffortLevel } })
  assert.deepEqual([at('auto', cap('low')), at('auto', cap('xhigh')), at('unset', cap('high'), 'claude-sonnet-5')], ['low', 'medium', null])
  assert.equal(at('auto', { policy: { lockedEffortLevel: 'high' } }), 'high')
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
  assert.deepEqual([at('claude-opus-5', 'high'), at('claude-haiku-5-5', 'max'), at('claude-opus-5-6', null), at('claude-haiku-5-5', null), at('my-deployment', 'high')], [true, false, true, false, undefined],
    'at an effort not known it may be')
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

test('nothing is asked where the session may be on a recommended setup at an effort that isn\'t known', () => {
  const at = (model: string, more: Made = {}) => asked(more, model, startEffort(made({ model, ...more }), model))
  assert.deepEqual(['claude-sonnet-5', 'claude-opus-4-8', 'claude-fable-5-1'].map(model => at(model)), [null, null, null])
  assert.match(at('claude-sonnet-5-6')!.question, /This session is on Sonnet at medium,/)
  assert.match(at('claude-haiku-4-5')!.question, /This session is on Haiku,/, 'Haiku is recommended at no effort')
  const auto = { env: { [LEVEL]: 'auto' } }
  assert.deepEqual(['claude-sonnet-5-6', 'claude-opus-5-6', 'claude-haiku-5-5'].map(model => at(model, auto)), [null, null, null])
  const [first] = at('claude-haiku-5-5', { ...auto, settings: { user: { maxEffortLevel: 'high' } } })!.options
  assert.deepEqual([first!.done, first!.effort], ['This session is now on Opus at medium.', undefined], 'the one effort the variable leaves')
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

test('the effort the main conversation surely runs at is what a managed level, the variable or the session itself shows, and never a guess', () => {
  const at = (set: string | null, more: Made = {}, model = 'claude-opus-5-6') => sureEffort(made({ model, ...more }), model, set)
  assert.deepEqual([at(null), at('xhigh'), at('xhigh', { settings: { user: { maxEffortLevel: 'high' } } })], [null, 'xhigh', 'high'])
  assert.equal(at(null, { settings: { user: { modelSettings: { opus: { effortLevel: 'xhigh' } } } } }), null, 'a flag may stand over it')
  assert.deepEqual([at('low', { settings: { policy: { lockedEffortLevel: 'xhigh' } } }), at(null, { settings: { policy: { lockedEffortLevel: 'xhigh' } } })], ['xhigh', 'xhigh'])
  assert.deepEqual([at('low', { env: { [LEVEL]: 'max' } }), at(null, { env: { [LEVEL]: 'max' } }), at('low', { env: { [LEVEL]: 'auto' } })], ['max', 'max', null])
  assert.deepEqual([at('xhigh', {}, 'claude-opus-4-8'), at('xhigh', {}, 'my-gateway')], [null, null], 'an older version may not have it')
})
