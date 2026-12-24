// What the agents did, added up by day, and the table a person reads of it.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'

const { called, failedOnce, finished, NO_DAY, spent, together, usageData, usageText } = await import('../../plugins/model-router/hooks/core/usage.ts')

const figures = (usd: number | null, tokens: Record<string, number> = {}, more: object = {}) => ({ usd, tokens, noPrice: false, plan: false, ...more })
const calls = (...agents: string[]) => agents.reduce((day, agent) => called(day, { agent, level: 'standard', changed: false }), NO_DAY)

test('an agent adds up by what each stop brings, so a resumed one counts once', () => {
  let day = finished(called(NO_DAY, { agent: 'Explore', level: 'lookup', changed: true }), 'Explore', 'claude-haiku-5-5', 'medium')
  const first = figures(0.01, { 'claude-haiku-5-5': 1000 })
  day = spent(day, 'Explore', first, null)
  assert.deepEqual(usageData(7, null, day).spend.rows, [{ agent: 'Explore', runs: 1, usd: 0.01 }])
  day = spent(day, 'Explore', figures(0.03, { 'claude-haiku-5-5': 2500, 'claude-sonnet-5-6': 40 }), first)
  const { agents, models, spend } = usageData(7, null, day)
  assert.deepEqual(agents, [{ agent: 'Explore', calls: 1, routed: 1, levels: { lookup: 1 }, ran_on: { 'claude-haiku-5-5': 1 }, efforts: { medium: 1 } }])
  assert.deepEqual(models, [{ model: 'claude-haiku-5-5', runs: 1, run_tokens: 2500 }, { model: 'claude-sonnet-5-6', runs: 0, run_tokens: 40 }])
  assert.deepEqual(spend.rows, [{ agent: 'Explore', runs: 1, usd: 0.03 }])
})

test('an agent priced only from a later stop counts from there, and a figure that falls takes nothing back', () => {
  const day = spent(spent(calls('a'), 'a', figures(null, { m: 10 }), null), 'a', figures(0.5, { m: 10 }), figures(null, { m: 10 }))
  assert.deepEqual(usageData(7, null, day).spend.rows, [{ agent: 'a', runs: 1, usd: 0.5 }])
  const less = spent(day, 'a', figures(0.2, { m: 4 }), figures(0.5, { m: 10 }))
  assert.deepEqual([less.agents.a!.usd, less.tokens.m], [0.5, 10])
})

test('what an agent spends on a later day than its first count is in that day\'s report, and a model it didn\'t use then isn\'t', () => {
  const first = figures(1, { m: 10, once: 5 })
  const one = spent(finished(called(NO_DAY, { agent: 'a', level: null, changed: false }), 'a', 'm', null), 'a', first, null)
  const two = spent(spent(NO_DAY, 'a', figures(6, { m: 30, once: 5 }), first), 'b', figures(null), null)
  const { spend, models } = usageData(1, null, two)
  assert.deepEqual([spend.total_usd, spend.rows, spend.no_estimate, models], [5, [{ agent: 'a', runs: 0, usd: 5 }], ['b'], [{ model: 'm', runs: 0, run_tokens: 20 }]])
  assert.match(usageText(1, null, two), /\| a \| 0 \| 0 \| - \| \$5\.00 \|\n[^]*\*\*\$5\.00 in all\*\*/)
  assert.deepEqual(usageData(2, null, together([one, spent(two, 'a', figures(null), null)])).spend.rows, [{ agent: 'a', runs: 1, usd: 6 }])
})

test('a later agent takes back nothing that an earlier one of the same day left on record', () => {
  const day = [figures(1, {}, { noPrice: true, plan: true }), figures(2)].reduce((all, now, n) => spent(called(all, { agent: `a${n}`, level: null, changed: false, held: `why ${n}` }), `a${n}`, now, null), NO_DAY)
  assert.deepEqual([day.noPrice, day.plan, day.held], [['a0'], true, { a0: 'why 0', a1: 'why 1' }])
})

test('days add up in every figure', () => {
  const one = spent(finished(called(NO_DAY, { agent: 'a', level: 'standard', changed: false, redoes: 'lookup', held: 'why' }), 'a', 'm', 'high'), 'a', figures(1, { m: 5 }), null)
  const unpriced = (agent: string) => spent(NO_DAY, agent, figures(null), null)
  const two = failedOnce(spent(finished(called(NO_DAY, { agent: 'a', level: null, changed: true }), 'a', null, null), 'a', figures(2, { m: 7 }, { noPrice: true, plan: true }), null))
  const day = together([one, two, failedOnce(NO_DAY)])
  assert.deepEqual(day.agents, { a: { calls: 2, changed: 1, levels: { standard: 1 }, efforts: { high: 1, unset: 1 }, ranOn: { m: 1, 'not reported': 1 }, priced: 2, usd: 3 } })
  assert.deepEqual([day.tokens, day.redos, day.errors, day.held, day.noPrice, day.plan], [{ m: 12 }, { lookup: 1 }, 2, { a: 'why' }, ['a'], true])
  assert.deepEqual(together([unpriced('b'), one, unpriced('c')]).noEstimate, ['b', 'c'])
  assert.deepEqual([usageData(7, null, together([two, one])).spend.subscription, usageData(7, null, one).spend.subscription], [true, false])
})

test('the busiest agent comes first, the dearest first in the spend, and levels and efforts in their own order', () => {
  let day = calls('quiet', 'busy', 'busy')
  for (const [level, effort] of [['frontier', 'xhigh'], ['lookup', null], ['complex', 'low'], ['lookup', 'low']] as const) {
    day = finished(called(day, { agent: 'busy', level, changed: false, redoes: level }), 'busy', effort ? 'b-model' : 'a-model', effort)
  }
  day = spent(spent(spent(day, 'busy', figures(1, {}, { noPrice: true }), null), 'quiet', figures(5, {}, { noPrice: true }), null), 'unlisted', figures(null), null)
  for (const agent of ['another', 'never', 'busy']) day = spent(day, agent, figures(null), null)
  const { agents, redos, models, spend } = usageData(7, null, day)
  assert.deepEqual(agents.map(({ agent }) => agent), ['busy', 'quiet'])
  assert.deepEqual([agents[0]!.levels, agents[0]!.efforts, agents[0]!.ran_on].map(Object.entries),
    [[['lookup', 2], ['standard', 2], ['complex', 1], ['frontier', 1]], [['low', 2], ['xhigh', 1], ['unset', 1]], [['a-model', 1], ['b-model', 3]]])
  assert.deepEqual(Object.keys(redos!), ['lookup', 'complex', 'frontier'])
  assert.deepEqual(models.map(({ model }) => model), ['a-model', 'b-model'])
  assert.deepEqual([spend.rows.map(({ agent }) => agent), spend.total_usd, spend.unknown_price, spend.no_estimate], [['quiet', 'busy'], 6, ['busy', 'quiet'], ['another', 'never', 'unlisted']])
})

test('the table says what was counted and what it left out', () => {
  const redone = called(calls('b'), { agent: 'b', level: 'complex', changed: false, redoes: 'standard' })
  let day = failedOnce(spent(finished(called(redone, { agent: 'a', level: 'standard', changed: true, redoes: 'lookup' }), 'a', null, null), 'a', figures(null, { m: 1234567 }), null))
  const text = usageText(7, '2026-12-20', day)
  assert.match(text, /^\*\*Agents over the last 7 days\*\* \(the record starts 2026-12-20\)\n/)
  assert.match(text, /\| a \| 1 \| 1 \| not reported x1 \| - \|/)
  assert.match(text, /\n\nSecond tries: 2\.\n/)
  assert.match(text, /\| m \| 0 \| 1,234,567 \|\n\| not reported \| 1 \| - \|/)
  assert.match(text, /failed with a model error: 1\.\n\nClaude Code gives no estimate for these agents, such as workflow agents: a\./)
  assert.doesNotMatch(text, /in all|subscription/)
  assert.deepEqual([usageText(7, null, NO_DAY), usageText(1, null, NO_DAY)], ['No activity recorded in the last 7 days.', 'No activity recorded today.'])
  day = spent(day, 'a', figures(2, {}, { noPrice: true, plan: true }), null)
  assert.match(usageText(7, null, day), /\| a \| 1 \| 1 \| not reported x1 \| \$2\.00 \|\n[^]*\n\*\*\$2\.00 in all\*\*, by Claude Code's own estimate and not the bill\.\nA session in this window was on a subscription.*\n\nClaude Code priced a model with no known price at another model's rates for: a\./)
  assert.doesNotMatch(usageText(7, null, calls('a')), /Second tries|model error|\| Model \|/)
})

test('small spend keeps the digits that show it, and none reads as none', () => {
  const total = (usd: number) => /\*\*(\S+) in all/.exec(usageText(7, null, spent(calls('a'), 'a', figures(usd), null)))![1]
  assert.deepEqual([0, 0.0009, 0.001, 0.0049, 0.005, 1234.5].map(total), ['$0.00', '<$0.001', '$0.001', '$0.005', '$0.01', '$1,234.50'])
})

test('a name no table should hold is hidden wherever it is kept, and one a language keeps for itself is a name like any other', () => {
  const odd = 'x | y'
  let day = called(NO_DAY, { agent: odd, level: null, changed: false, held: 'why' })
  day = spent(finished(called(day, { agent: '__proto__', level: null, changed: false }), odd, odd, null), odd, figures(null, { [odd]: 5 }), null)
  assert.deepEqual(Object.keys(together([day, day]).agents), ['not a plain name', '__proto__'])
  assert.equal(JSON.stringify(day).includes(odd), false)
  assert.deepEqual([day.held, day.runs, day.tokens, day.noEstimate], [{ 'not a plain name': 'why' }, { 'not a plain name': 1 }, { 'not a plain name': 5 }, ['not a plain name']])
})

test('a flood of names is bounded, and nothing of it is lost', () => {
  let day = NO_DAY
  for (let i = 0; i < 300; i++) day = spent(called(day, { agent: `agent-${i}`, level: null, changed: false }), `agent-${i}`, figures(null), null)
  assert.deepEqual([Object.keys(day.agents).length, day.agents.others!.calls, day.noEstimate.length], [101, 200, 100])
  assert.equal(spent(day, 'agent-5', figures(null), null).noEstimate.filter(name => name === 'agent-5').length, 1)
})
