// What Claude reads after a call failed on its model, or after an agent was moved outside the user's limits.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { movedOutside, offerAfter, swapped, toldOutside } = await import('../../plugins/model-router/hooks/core/after.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { failed } = await import('../../plugins/model-router/hooks/core/records.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

const NOW = 1_790_000_000_000
const made = (options: object = {}, env: Record<string, string> = {}, marks = {}, user: object = {}, model = 'claude-opus-5-6') => {
  const world = worldOf({ files: { shipped, user }, options: { ...options }, env: new Map(Object.entries(env)), settings: { policy: {}, user: {}, project: {}, local: {}, flag: {} }, marks, now: NOW })
  return { world, setup: new Setup(world.from({ parent: model, nested: false, sessionModel: model })) }
}
const offered = (asked: string, options: object = {}, env: Record<string, string> = {}, isAround = false, user: object = {}, kind: 'subagent' | 'workflow' = 'subagent', model?: string) => {
  const once = failed({}, asked, 'not_found_error', NOW)
  const { world, setup } = made(options, env, isAround ? failed(once, asked, 'not_found_error', NOW) : once, user, model)
  return offerAfter(setup, { agent: 'general-purpose', toolInput: { model: asked, prompt: 'Fix it.', description: 'Fix it' }, definition: null, kind,
    sessionEffort: 'high', spawnerEffort: null, turnEffort: null, asked: [], last: null, ...world.around }, asked)
}

test('a failed model is answered with the next one up as far as the conversation\'s own, then with a weaker one, then with one above it', () => {
  assert.match(offered('sonnet')!, /^The 'sonnet' model looks unavailable here\. This agent call re-issued with model: "opus" runs on a usable model\.$/)
  assert.match(offered('sonnet', {}, {}, true)!, /runs on a usable model\. Model Router will route around it for up to a day\.$/)
  assert.match(offered('haiku')!, /model: "sonnet"/)
  assert.match(offered('sonnet', { max_tier: 'sonnet' })!, /model: "haiku"/)
  for (const isAround of [false, true]) assert.match(offered('opus', {}, {}, isAround)!, /model: "sonnet" runs on a usable model\.$/, 'the conversation\'s own, which nothing is routed around')
  assert.match(offered('opus', { min_tier: 'opus' })!, /model: "fable"/)
  assert.match(offered('sonnet', {}, {}, false, { agents: { 'general-purpose': { route: false } } })!, /model: "opus"/, 'an agent the user keeps out of routing')
  assert.match(offered('sonnet', { session_family: 'opus' }, {}, false, {}, 'subagent', 'corp-llm')!, /model: "opus"/, 'on a name of a gateway, by the family it counts as')
})

test('nothing is offered where the limits or a variable leave no other model', () => {
  assert.equal(offered('haiku', { max_tier: 'haiku' }), null)
  assert.equal(offered('sonnet', {}, { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }), null)
  assert.equal(offered('opus', {}, { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }), null, 'a named model moves nothing')
  assert.equal(offered('opus', {}, {}, false, { agents: { 'general-purpose': { model: 'opus' } } }), null, 'nor past the user\'s rule')
  const stage = (model: string, options = {}) => offered('sonnet', options, { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: model }, false, {}, 'workflow')
  assert.deepEqual([stage('sonnet'), stage('opus', { max_tier: 'sonnet' })], [null, null], 'a workflow stage goes by its variable')
})

test('an agent moved outside the limits is named once, on the last such model', () => {
  const { setup } = made({ max_tier: 'sonnet' })
  assert.match(movedOutside(setup, 'model-router:implementer', ['claude-sonnet-5-6', 'claude-opus-5-6'])!,
    /^Model Router: agent `model-router:implementer` switched from sonnet to opus mid-run, above the user's max_tier \(sonnet\)\./)
  assert.match(movedOutside(made({ min_tier: 'sonnet' }).setup, 'a b', ['claude-sonnet-5-6', 'claude-haiku-5-5'])!, /^Model Router: an agent switched .* below the user's min_tier \(sonnet\)/)
  assert.equal(movedOutside(setup, 'x', ['claude-sonnet-5-6', 'claude-sonnet-5-5', 'claude-haiku-5-5']), null)
  assert.equal(movedOutside(setup, 'x', []), null)
  assert.match(movedOutside(setup, 'x', ['my deployment', 'claude-opus-5-6'])!, /^Model Router: agent `x` was sent to a deployment and answered as opus, /, 'a name that isn\'t plain is not repeated')
})

test('only a model the agent moved to counts, by its family', () => {
  const [capped, floored] = [made({ max_tier: 'sonnet' }).setup, made({ min_tier: 'sonnet' }).setup]
  assert.equal(movedOutside(capped, 'x', ['claude-opus-5-6']), null, 'where it began')
  assert.equal(movedOutside(capped, 'x', ['claude-opus-5-6', 'claude-sonnet-5-6']), null)
  assert.equal(movedOutside(floored, 'x', ['claude-opus-5-6', 'claude-sonnet-5-6']), null)
  assert.equal(movedOutside(floored, 'x', ['claude-opus-5-6', 'my-deployment']), null, 'a model no family places')
  assert.match(movedOutside(capped, 'x', ['claude-sonnet-5-6', 'claude-opus-5-6', 'claude-fable-5-2'])!, /from sonnet to fable mid-run/)
  assert.match(movedOutside(capped, null, ['my-deployment', 'claude-opus-5-6'])!, /^Model Router: an agent was sent to `my-deployment` and answered as opus, above the user's max_tier \(sonnet\)\./)
  const served = made({ max_tier: 'sonnet' }, { ANTHROPIC_DEFAULT_SONNET_MODEL: 'my-deployment' }).setup
  assert.match(movedOutside(served, 'x', ['my-deployment', 'claude-fable-5-2'])!, /^Model Router: agent `x` was sent to `my-deployment`, which is set as sonnet here, and answered as fable, above .* Either that deployment serves fable, or /)
  const declared = made({ max_tier: 'sonnet' }, { ANTHROPIC_DEFAULT_OPUS_MODEL: 'my-deployment' }).setup
  assert.match(movedOutside(declared, 'x', ['claude-sonnet-5-6', 'my-deployment'])!, /from sonnet to opus mid-run/)
  // The answer to a request for a [1m] name leaves that out, which can be another family's name.
  const shared = { ANTHROPIC_DEFAULT_SONNET_MODEL: 'corp-llm', ANTHROPIC_DEFAULT_OPUS_MODEL: 'corp-llm[1m]' }
  assert.equal(movedOutside(made({ min_tier: 'opus' }, shared).setup, 'x', ['corp-llm[1m]', 'corp-llm']), null)
  assert.match(movedOutside(made({ max_tier: 'sonnet' }, shared).setup, 'x', ['claude-sonnet-5-6', 'corp-llm[1m]', 'corp-llm'])!, /from sonnet to opus mid-run/)
})

test('an agent that moved to or from the session\'s own model is told by the family that session_family gives it', () => {
  const on = (options: object) => made(options, {}, {}, {}, 'corp-llm').setup
  assert.match(movedOutside(on({ max_tier: 'sonnet', session_family: 'opus' }), 'x', ['claude-sonnet-5-6', 'corp-llm'])!, /switched from sonnet to opus mid-run, above/)
  assert.equal(movedOutside(on({ max_tier: 'sonnet', session_family: 'opus' }), 'x', ['corp-llm', 'claude-opus-5-6']), null, 'the model that answers to it')
  assert.match(movedOutside(on({ max_tier: 'sonnet', session_family: 'sonnet' }), 'x', ['corp-llm', 'claude-opus-5-6'])!, /was sent to `corp-llm`, which is set as sonnet here, and answered as opus/)
  assert.equal(movedOutside(on({ max_tier: 'sonnet' }), 'x', ['claude-sonnet-5-6', 'corp-llm']), null)
})

test('where a project\'s file holds too much to work through, an agent counts as outside whatever name its request asked for, but for one that managed settings pin', () => {
  const many = Object.fromEntries(Array.from({ length: 1_000 }, (_, at) => [`m${at}`, 'x']))
  const pin = { CLAUDE_CODE_SUBAGENT_MODEL: 'fable', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }
  const told = (model: string, options: Record<string, string>, policy: Record<string, string> = {}, isApart = false) => {
    const own = { modelOverrides: { ...many, 'claude-haiku-5-5': 'claude-fable-5-2' } }
    // The hooks' path hands on each of a project's files apart too, since there can be one more.
    const world = worldOf({ files: { shipped }, options, env: new Map(policy === pin ? Object.entries(pin) : []), settings: { policy: { env: policy }, user: {}, project: own, local: {}, flag: {} }, ...(isApart ? { apart: [own, {}] } : {}), marks: {}, now: NOW })
    return toldOutside(new Setup(world.from({ parent: 'claude-opus-5-6', nested: false, sessionModel: 'claude-opus-5-6' })), world, model)
  }
  const says = (limit: string) => `a model that nothing here tells, with too much in this folder's .claude/settings.json to work through, which counts as ${limit}`
  for (const isApart of [false, true]) for (const model of ['claude-haiku-5-5', 'claude-sonnet-5-6', 'team-x']) assert.equal(told(model, { max_tier: 'sonnet' }, {}, isApart), says('above the max_tier the user set (sonnet)'), model)
  assert.equal(told('claude-fable-5-2', { min_tier: 'opus' }), says('below the min_tier the user set (opus)'))
  assert.deepEqual([told('claude-fable-5-2', { max_tier: 'sonnet' }, pin), told('claude-haiku-5-5', {})], [null, null])
})

test('a run that switched models is named by its first and its last', () => {
  assert.equal(swapped(['claude-opus-5-6', 'claude-sonnet-5-6', 'claude-haiku-5-5']),
    'Model Router: this agent switched models mid-run (claude-opus-5-6 to claude-haiku-5-5), so its result needs a check before it is relied on.')
})
