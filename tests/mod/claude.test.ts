// What Claude Code runs a call on, where that is sure.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { routeCall } = await import('../../plugins/model-router/hooks/core/call.ts')
const { surely } = await import('../../plugins/model-router/hooks/core/claude.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

test('of an agent whose file nobody can read, only a call\'s own model, a force or a workflow\'s variable tells what it surely runs on', () => {
  const runs = (env: Record<string, string>, { model = null, kind = 'subagent' }: { model?: string | null; kind?: 'subagent' | 'workflow' } = {}): string | null => {
    const world = worldOf({ files: { shipped }, options: {}, env: new Map(Object.entries(env)), marks: {}, now: 1, settings: { policy: {}, user: {}, project: {}, local: {}, flag: {} } })
    const setup = new Setup(world.from({ parent: 'claude-opus-7-1', nested: false, sessionModel: 'claude-opus-7-1' }))
    const { facts } = routeCall(setup, { agent: 'mine', definition: { source: 'user', name: 'mine', unread: true }, kind, toolInput: { prompt: 'x', ...(model ? { model } : {}) }, sessionEffort: null,
      spawnerEffort: null, turnEffort: null, asked: [], last: null, ...world.around })
    return surely(setup.reg, facts, setup.settings(), model)
  }
  const [set, stages] = [{ CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' }, { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'sonnet' }]
  assert.deepEqual([runs({}), runs(set), runs(stages), runs({}, { kind: 'workflow' })], [null, null, null, null])
  assert.deepEqual([runs(set, { model: 'sonnet' }), runs({ ...set, CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }), runs(stages, { kind: 'workflow' })], ['sonnet', 'haiku', 'sonnet'])
})
