// What the person reads: the session check, the status line, the models and policy tables and the usage table. The choices, the levels
// and each model's state are compared with random setups (parity.ts); these hold the wording and the sums.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'
import './load.ts'

const { build } = await import('../../plugins/model-router/hooks/core/config.ts')
const { optionsOf, Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { explainText, modelsData, modelsText, policyText, statusLine, statusText, switchedText } = await import('../../plugins/model-router/hooks/core/report.ts')
const { question, running, startEffort } = await import('../../plugins/model-router/hooks/core/session.ts')
const { definitionOf } = await import('../../plugins/model-router/hooks/core/agents.ts')
const { called, failedOnce, finished, NO_DAY, spent, together, usageData, usageText } = await import('../../plugins/model-router/hooks/core/usage.ts')

const shipped = JSON.parse(readFileSync(fileURLToPath(new URL('../../plugins/model-router/config/models.json', import.meta.url).href), 'utf8'))
const setup = (options: object = {}, model = 'claude-opus-5-6', switched: string | null = null, project: object | null = null) => {
  const config = build(shipped, null, project)
  return new Setup({
    config, options: optionsOf(config.registry, { ...options }, new Map(), new Map(), null, switched), read: true, pins: new Map(), ownPins: new Map(), layers: {},
    declared: new Map(), region: { prefix: '', names: [], profile: '' }, claudeCode: [2, 1, 357], parent: model, nested: false, sessionModel: model,
    health: { healthy: () => true, ranOlder: () => null, ranBehind: () => false },
  })
}
const call = (agent: string, toolInput: object = {}) => ({ agent, toolInput: { ...toolInput }, definition: definitionOf(agent, { source: 'built-in', description: '' }, []), kind: 'subagent' as const, sessionEffort: null, spawnerEffort: null,
  turnEffort: null, managed: new Set<string>(), policyUnread: false, projectPins: new Set<string>(), asked: null, last: null, start: null, unread: [] })

test('a session on Haiku is asked once which model to plan on, with the way to stop the question', () => {
  const made = setup({}, 'claude-haiku-5-5')
  const asked = question(made, 'claude-haiku-5-5', startEffort(made, 'claude-haiku-5-5'))!
  assert.equal(asked.question, 'Model Router works best with a strong session to plan and delegate. This session is on Haiku at medium. Which model should it run on?')
  assert.deepEqual(asked.options.map(o => o.label), ['Opus (Recommended)', 'Fable (the strongest model)', 'Sonnet (at high effort or higher)', 'Stay on Haiku at medium'])
  assert.deepEqual(asked.options[0]!.then!.options.map(o => [o.label, o.effort]), [["medium (Recommended, Claude Code's default)", undefined], ['high', 'high'],
    ['xhigh', 'xhigh'], ['max (this session only)', 'max']])
  assert.equal(asked.options.at(-1)!.then!.options[1]!.check, 'off')
  assert.equal(question(made, 'claude-haiku-5-5', 'medium', { locked: true })!.options.at(-1)!.then, undefined)
})

test('a session on a recommended setup, or on a model no family places, is asked nothing', () => {
  assert.equal(question(setup(), 'claude-opus-5-6', 'medium'), null)
  assert.equal(question(setup({}, 'my-deployment'), 'my-deployment', null), null)
  assert.deepEqual(running(setup(), 'claude-opus-5-6', 'low'), { model: 'opus', effort: 'low', recommended: false })
  assert.deepEqual(running(setup(), 'claude-opus-5-5', 'high'), { model: 'opus', effort: 'high', recommended: !question(setup(), 'claude-opus-5-5', 'high') })
})

test('the status line counts every call, and says what was changed and redone only when something was', () => {
  const { options } = setup({ max_tier: 'opus', min_tier: 'sonnet' }).input
  assert.equal(statusLine(options, false, { calls: 1, changed: 0, redos: 0 }), 'auto · cap opus · floor sonnet · 1 call')
  assert.equal(statusLine(options, true, { calls: 3, changed: 2, redos: 1 }), 'auto (this session) · cap opus · floor sonnet · 3 calls · 2 changed · 1 redo')
  assert.equal(statusLine(setup({ routing_mode: 'off' }).input.options, false, { calls: 3, changed: 2, redos: 1 }), 'off')
  assert.equal(statusText('auto · 0 calls', options, { model: 'sonnet', effort: 'medium', recommended: false }, false),
    'auto · 0 calls\nsession: sonnet at medium (below the recommended setups), estimated before the first request\n'
    + 'Switch it off for this session with /model-router off, or for good with Routing mode in /config.')
})

test('a switch says whether it lasts', () => {
  assert.equal(switchedText(setup({}, undefined, 'off').input.options), 'Routing is off for this session. To keep it off, set Routing mode in /config.')
  assert.equal(switchedText(setup({}, undefined, 'auto').input.options), 'Routing is on, as Routing mode in /config sets it.')
})

test('the policy names each level, what an unnamed call to an agent runs on, and what is not in use', () => {
  const text = policyText(setup({ max_tier: 'opus' }), [call('general-purpose'), call('Explore')])
  assert.match(text, /^Routing: \*\*auto\*\*\. Cap: \*\*opus\*\*\. Models in use: haiku, sonnet and opus \(not in use: fable\)\. Delegation: \*\*strict\*\*\./)
  assert.match(text, /\| lookup \| haiku \| medium \|\n\| standard \| sonnet \| medium \|\n\| complex \| opus \| high \|/)
  assert.match(text, /\| general-purpose \| sonnet \| medium \|\n\| Explore \| haiku \| medium \|$/)
})

test('a dry run says what a call would run on and why', () => {
  const text = explainText(setup(), call('general-purpose', { model: 'opus', effort: 'high' }))
  assert.match(text, /^Level: \*\*\w+\*\*\.\nModel: \*\*sonnet\*\*, effort: unchanged \(the call is changed\)\.\nWhy: .+[^.]\.\nModels in use: haiku, sonnet, opus, fable\.$/)
})

test('the models table says which model is routed around, and what a project asked for in vain', () => {
  const made = setup({ max_tier: 'opus' }, undefined, null, { levels: { complex: { effort: 'low' } } })
  const data = modelsData(made, made.input.config, { haiku: { ranAs: 'claude-haiku-5-5', until: 2000, why: 'calls failed' }, sonnet: { ranAs: 'claude-sonnet-5-6' } }, 1000,
    { 'code-writer': 'level lookup is below standard' }, ['~/.claude/model-router.json'])
  assert.deepEqual(data.models.map(m => m.status), ['routed_around', 'working', 'not_used', 'above_cap'])
  const text = modelsText(made.input.options, data)
  assert.match(text, /\| haiku \| claude-haiku-5-5 \| routed around until retried \(calls failed\) \|/)
  assert.match(text, /models reset/)
  assert.match(text, /- level complex: effort low is below high\n- rule code-writer: level lookup is below standard/)
  assert.match(text, /Written for a newer Model Router, .*~\/\.claude\/model-router\.json/)
})

const figures = (usd: number | null, tokens: Record<string, number>, more: object = {}) => ({ usd, tokens, noPrice: false, plan: false, ...more })

test('usage adds an agent up by what each stop brings, so a resumed agent counts once', () => {
  let day = called(NO_DAY, { agent: 'Explore', level: 'lookup', changed: true })
  day = finished(day, 'Explore', 'claude-haiku-5-5', 'medium')
  const first = figures(0.01, { 'claude-haiku-5-5': 1000 })
  day = spent(day, 'Explore', first, null)
  day = spent(day, 'Explore', figures(0.03, { 'claude-haiku-5-5': 2500 }), first)
  const { agents, models, spend } = usageData(7, null, day)
  assert.deepEqual(agents, [{ agent: 'Explore', calls: 1, routed: 1, levels: { lookup: 1 }, ran_on: { 'claude-haiku-5-5': 1 }, efforts: { medium: 1 } }])
  assert.deepEqual(models, [{ model: 'claude-haiku-5-5', runs: 1, run_tokens: 2500 }])
  assert.deepEqual(spend.rows, [{ agent: 'Explore', runs: 1, usd: 0.03 }])
})

test('days add up, and the table says what it left out', () => {
  const one = called(NO_DAY, { agent: 'a', level: 'standard', changed: false, redoes: 'lookup', held: 'why' })
  const two = failedOnce(spent(finished(called(NO_DAY, { agent: 'a', level: null, changed: true }), 'a', null, null), 'a', figures(null, { m: 5 }), null))
  const day = together([one, two])
  assert.equal(day.agents.a!.calls, 2)
  assert.deepEqual(day.held, { a: 'why' })
  const text = usageText(7, '2026-12-20', day)
  assert.match(text, /^Subagent usage, last 7 days \(the record starts 2026-12-20\)\n/)
  assert.match(text, /\| a \| 2 \| 1 \| standard x1 \| unset x1 \| not reported x1 \|/)
  assert.match(text, /Redos by the level they climbed from: lookup x1\. /)
  assert.match(text, /failed with a model error: 1\.\n\nClaude Code gives no estimate for these agents, such as workflow agents: a\./)
  assert.equal(usageText(7, null, NO_DAY), 'No activity recorded in the last 7 days.')
})

test('a name no table should hold is hidden, one a language keeps for itself is a name like any other, and a flood of names is bounded', () => {
  let day = called(NO_DAY, { agent: 'x | y', level: null, changed: false })
  day = called(day, { agent: '__proto__', level: null, changed: false })
  assert.deepEqual(Object.keys(day.agents), ['not a plain name', '__proto__'])
  assert.deepEqual(Object.keys(together([day, day]).agents), ['not a plain name', '__proto__'])
  for (let i = 0; i < 300; i++) day = called(day, { agent: `agent-${i}`, level: null, changed: false })
  assert.equal(Object.keys(day.agents).length, 101)
  assert.equal(day.agents.others!.calls, 202)
})
