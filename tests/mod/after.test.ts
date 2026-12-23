// What Claude reads after a call failed on its model, or after an agent was moved outside the user's limits.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import './load.ts'

const { idRefused, movedOutside, offerAfter } = await import('../../plugins/model-router/hooks/core/after.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { failed } = await import('../../plugins/model-router/hooks/core/records.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

const shipped = JSON.parse(readFileSync(new URL('../../plugins/model-router/config/models.json', import.meta.url), 'utf8'))
const NOW = 1_790_000_000_000
const made = (options: object = {}, env: Record<string, string> = {}, marks = {}) => {
  const world = worldOf({ files: { shipped }, options: { ...options }, env: new Map(Object.entries(env)), settings: { policy: {}, user: {}, project: {}, local: {}, flag: {} },
    version: '2.1.357', folder: '/work', marks, now: NOW })
  return { world, setup: new Setup(world.from({ parent: 'claude-opus-5-6', nested: false, sessionModel: 'claude-opus-5-6' })) }
}
const offered = (asked: string, options: object = {}, env: Record<string, string> = {}, isAround = false) => {
  const { world, setup } = made(options, env, failed({}, asked, 'not_found_error', NOW))
  return offerAfter(setup, { agent: 'general-purpose', toolInput: { model: asked, prompt: 'Fix it.', description: 'Fix it' }, definition: null, kind: 'subagent',
    sessionEffort: 'high', spawnerEffort: null, turnEffort: null, asked: null, last: null, ...world.around }, asked, isAround)
}

test('a failed model is answered with the strongest weaker one, then with a stronger one', () => {
  assert.match(offered('sonnet')!, /^The 'sonnet' model looks unavailable here\. This agent call re-issued with model: "haiku" runs on a usable model\.$/)
  assert.match(offered('sonnet', {}, {}, true)!, /runs on a usable model\. Model Router will route around it for up to a day\.$/)
  assert.match(offered('haiku')!, /model: "sonnet"/)
})

test('nothing is offered where the limits or a variable leave no other model', () => {
  assert.equal(offered('haiku', { max_tier: 'haiku' }), null)
  assert.equal(offered('sonnet', {}, { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }), null)
})

test('a refused full ID names the alias that runs from now on', () => {
  assert.match(idRefused('claude-sonnet-5-6', 'sonnet'), /^claude-sonnet-5-6 isn't available here\. The 'sonnet' alias runs from now on/)
})

test('an agent moved outside the limits is named once, on the last such model', () => {
  const { setup } = made({ max_tier: 'sonnet' })
  assert.match(movedOutside(setup, 'model-router:implementer', ['claude-sonnet-5-6', 'claude-opus-5-6'])!,
    /^Model Router: agent `model-router:implementer` switched from sonnet to opus mid-run, above the user's max_tier \(sonnet\)\./)
  assert.match(movedOutside(made({ min_tier: 'sonnet' }).setup, 'a b', ['claude-sonnet-5-6', 'claude-haiku-5-5'])!, /^Model Router: an agent switched .* below the user's min_tier \(sonnet\)/)
  assert.equal(movedOutside(setup, 'x', ['claude-sonnet-5-6', 'claude-sonnet-5-5', 'claude-haiku-5-5']), null)
  assert.equal(movedOutside(setup, 'x', []), null)
})
