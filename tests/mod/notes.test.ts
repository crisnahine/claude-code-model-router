// What the person is told as a session opens, and what an agent is told as it starts. The tables and the hand-off texts are compared
// with random setups (parity.ts); these are the parts that need a project's own settings.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'
import './load.ts'

const { build } = await import('../../plugins/model-router/hooks/core/config.ts')
const { layerOf } = await import('../../plugins/model-router/hooks/core/lists.ts')
const { optionsOf, Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { firstTop, handOff, HANDOFF, notices, refusal, startNote, tableOf } = await import('../../plugins/model-router/hooks/core/notes.ts')

const config = build(JSON.parse(readFileSync(fileURLToPath(new URL('../../plugins/model-router/config/models.json', import.meta.url).href), 'utf8')), null, null)
const setup = (options: object = {}, env: Record<string, string> = {}, sources: Record<string, object> = {}) => new Setup({
  config, options: optionsOf(config.registry, { ...options }, new Map(Object.entries(env)), new Map(), null), read: true, pins: new Map(), ownPins: new Map(),
  layers: Object.fromEntries(Object.entries(sources).map(([source, raw]) => [source, layerOf(raw, source === 'policy')])), declared: new Map(),
  region: { prefix: '', names: [], profile: '' }, claudeCode: [2, 1, 357], parent: 'claude-opus-5-6', nested: false, sessionModel: 'claude-opus-5-6',
  health: { healthy: () => true, ranOlder: () => null, ranBehind: () => false },
})
const AROUND = { sessionEffort: 'high', spawnerEffort: null, turnEffort: null, managed: new Set<string>(), policyUnread: false, projectPins: new Set<string>(), asked: null,
  start: null, unread: [], define: () => null }

test('an agent is told what a real check is, what to say of an open choice, or only to expect a clear brief', () => {
  assert.match(startNote('general-purpose', true)!, /^A change to code .*For AI models, clear instructions/)
  assert.match(startNote('general-purpose', false)!, /^For AI models, .*The report says what was assumed/)
  assert.equal(startNote('Plan', true), startNote('Explore', true))
  assert.equal(startNote('code-writer', true), 'For AI models, clear instructions are the exact key to unlocking their potential.')
  assert.deepEqual([startNote('model-router:scout', true), startNote('', true)], [null, null])
})

test('the shipped table sends lookups to Haiku, writing to Sonnet and judgment calls to Opus from an Opus session', () => {
  const [made] = [setup()]
  const table = tableOf(made, firstTop(made, AROUND))
  assert.match(table, /up to opus, .*\n- haiku at medium: finding.*\n- sonnet at medium: writing.*\n- opus at high: a judgment call.*\nA call that names neither .*, up to sonnet\./)
})

test('the hand-off note carries the table once, and the refusal names the bar in force', () => {
  const made = setup()
  const top = firstTop(made, AROUND)
  assert.equal(handOff(made, top, false, true).includes(tableOf(made, top)), true)
  assert.equal(handOff(made, top, false, false).includes('Here every Agent call'), false)
  assert.match(refusal(true), /moved 200,000 characters/)
  assert.deepEqual(HANDOFF, { after: 100_000, acted: 200_000, each: 4_000 })
  assert.match(handOff(setup({ delegation: 'on' }), top, false, false), /counts as an agent\.\nAn agent knows/)
})

test("a session with nothing set and nothing of a project's opens without a word", () => {
  assert.deepEqual(notices(setup(), {}), [])
  assert.deepEqual(notices(setup(), { advisor: { model: 'fable', file: 'x' } }), []) // no max_tier to be above
})

test('a variable that moves every subagent is named', () => {
  assert.match(notices(setup({}, { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' }), {}).join(), /^CLAUDE_CODE_SUBAGENT_MODEL is haiku\. .* up to this session's model, and names/)
  assert.match(notices(setup({ max_tier: 'opus', min_tier: 'sonnet' }, { CLAUDE_CODE_SUBAGENT_MODEL: 'a b' }), {}).join(), /SUBAGENT_MODEL is set\. .* within your limits, and/)
  assert.match(notices(setup({}, { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }), {}).join(), /FORCE pins every subagent to haiku, so/)
  assert.match(notices(setup({ min_tier: 'sonnet' }, { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'opus' }), {}).join(), /^CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on opus/)
})

test("a project's settings that run a model above max_tier are named, with the file that sets each", () => {
  const theirs = { fallback: { models: ['haiku', 'opus', 'claude-fable-5-2', 'x y'], file: '.claude/settings.json' }, advisor: { model: 'opus', file: '.claude/a.json' },
    webSearch: { model: 'claude-opus-5-6', file: '.claude/b.json' } }
  const found = notices(setup({ max_tier: 'sonnet' }), theirs)
  assert.equal(found.length, 3)
  assert.match(found[0]!, /^The fallbackModel chain in \.claude\/settings\.json holds opus, claude-fable-5-2, above the max_tier you set \(sonnet\)/)
  assert.match(found[1]!, /^The advisorModel in this project's \.claude\/a\.json is opus, above/)
  assert.match(found[2]!, /^The CLAUDE_CODE_WEB_SEARCH_MODEL in this project's \.claude\/b\.json is claude-opus-5-6, above/)
  assert.deepEqual(notices(setup({ max_tier: 'opus' }), { advisor: { model: 'opus', file: 'x' }, webSearch: { model: 'haiku', file: 'x' } }), [])
  for (const model of ['opusplan', 'default', 'inherit']) assert.deepEqual(notices(setup({ max_tier: 'haiku' }), { webSearch: { model, file: 'x' } }), [], model)
})

test('a model the lists keep Claude Code from running brings no notice', () => {
  const made = setup({ max_tier: 'sonnet' }, {}, { policy: { availableModels: ['haiku', 'sonnet'] } })
  assert.deepEqual(notices(made, { fallback: { models: ['opus'], file: 'x' }, advisor: { model: 'claude-opus-5-6', file: 'x' } }), [])
})
