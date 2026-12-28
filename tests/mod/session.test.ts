// What the main conversation runs on before its first request shows it, and whether that is a recommended setup.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import type { Raw } from '../../plugins/model-router/hooks/core/world.ts'

const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { running, startEffort, sureEffort } = await import('../../plugins/model-router/hooks/core/session.ts')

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

test('the effort the main conversation surely runs at is what a managed level, the variable or the session itself shows, and never a guess', () => {
  const at = (set: string | null, more: Made = {}, model = 'claude-opus-5-6') => sureEffort(made({ model, ...more }), model, set)
  assert.deepEqual([at(null), at('xhigh'), at('xhigh', { settings: { user: { maxEffortLevel: 'high' } } })], [null, 'xhigh', 'high'])
  assert.equal(at(null, { settings: { user: { modelSettings: { opus: { effortLevel: 'xhigh' } } } } }), null, 'a flag may stand over it')
  assert.deepEqual([at('low', { settings: { policy: { lockedEffortLevel: 'xhigh' } } }), at(null, { settings: { policy: { lockedEffortLevel: 'xhigh' } } })], ['xhigh', 'xhigh'])
  assert.deepEqual([at('low', { env: { [LEVEL]: 'max' } }), at(null, { env: { [LEVEL]: 'max' } }), at('low', { env: { [LEVEL]: 'auto' } })], ['max', 'max', null])
  assert.deepEqual([at('xhigh', {}, 'claude-opus-4-8'), at('xhigh', {}, 'my-gateway')], [null, null], 'an older version may not have it')
})
