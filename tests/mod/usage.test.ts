// What the agents did, added up by day, and the table a person reads of it.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import type { Day } from '../../plugins/model-router/hooks/core/usage.ts'

const { called, failedOnce, finished, NO_DAY, runFailed, spent, together, usageData, usageText } = await import('../../plugins/model-router/hooks/core/usage.ts')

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
  assert.match(usageText(1, null, two), /^\*\*Agents today\*\*\n\n\*\*At least \$5\.00 in all\*\*[^]*\| a \| 0 \| 0 \| - \| \$5\.00 \|/)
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
  const day = together([runFailed(one), two, runFailed(runFailed(failedOnce(NO_DAY)))])
  assert.deepEqual(day.agents, { a: { calls: 2, changed: 1, levels: { standard: 1 }, efforts: { high: 1, unset: 1 }, ranOn: { m: 1, 'not reported': 1 }, priced: 2, usd: 3, guessed: 2 } })
  assert.deepEqual([day.tokens, day.redos, day.errors, day.failed, day.held, day.noPrice, day.plan], [{ m: 12 }, { lookup: 1 }, 2, 3, { a: 'why' }, ['a'], true])
  assert.deepEqual(together([unpriced('b'), one, unpriced('c')]).noEstimate, ['c', 'b'], 'the latest first')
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
  const alike = ['zeta', 'alpha', 'beta'].reduce((sum, model) => finished(sum, 'busy', model, null), calls('busy'))
  assert.deepEqual(Object.keys(usageData(1, null, alike).agents[0]!.ran_on), ['alpha', 'beta', 'zeta'], 'models by their names')
  assert.deepEqual([spend.rows.map(({ agent }) => agent), spend.total_usd, spend.unknown_price, spend.no_estimate], [['quiet', 'busy'], 6, ['busy', 'quiet'], ['another', 'never', 'unlisted']])
})

test('the table says what was counted and what it left out', () => {
  const redone = called(calls('b'), { agent: 'b', level: 'complex', changed: false, redoes: 'standard' })
  let day = failedOnce(spent(finished(called(redone, { agent: 'a', level: 'standard', changed: true, redoes: 'lookup' }), 'a', null, null), 'a', figures(null, { m: 1234567 }), null))
  const text = usageText(7, '2026-12-20', day)
  assert.match(text, /\n\| Agent \| Calls \| Changed \| Ran on \| Est\. cost \|\n/)
  assert.match(text, /^\*\*Agents over the last 7 days\*\* \(the record starts 2026-12-20\)\n/)
  assert.match(text, /\| a \| 1 \| 1 \| not reported x1 \| - \|/)
  assert.match(text, /\n\nSecond tries: 2\.\n/)
  assert.match(text, /\| not reported \| 1 \| - \|\n\| m \| 0 \| 1,234,567 \|/)
  assert.match(text, /Calls for a model that isn't available to you: 1\.\n\nClaude Code gives no estimate for these agents, such as workflow agents: a\./)
  assert.doesNotMatch(text, /in all|subscription/)
  assert.deepEqual([usageText(7, null, NO_DAY), usageText(1, null, NO_DAY)], ['No activity recorded in the last 7 days.', 'No activity recorded today.'])
  day = spent(day, 'a', figures(2, {}, { noPrice: true, plan: true }), null)
  assert.match(usageText(7, null, day), /\| a \| 1 \| 1 \| not reported x1 \| no price \|\n[^]*\n\nClaude Code has no price for a model that these agents used, so no cost here counts it: a\./)
  assert.doesNotMatch(usageText(7, null, day), /in all|subscription/)
  assert.match(usageText(7, null, spent(day, 'b', figures(2), null)), /\n\*\*At least \$2\.00 in all\*\*, by Claude Code's own estimate and not the bill\.\nA session in this window was on a subscription/)
  assert.doesNotMatch(usageText(7, null, calls('a')), /Second tries|failed|isn't available|\| Model \|/)
})

test('the text leads with the total, then the models that ran most and the dearest agents, and counts the others in one row', () => {
  const names = Array.from({ length: 30 }, (_, at) => `agent-${at}`)
  const day = names.reduce((all, agent, at) => {
    const ran = Array.from({ length: at === 29 ? 3 : 1 }).reduce<Day>(some => finished(called(some, { agent, level: null, changed: at < 5 }), agent, at % 3 ? 'claude-opus-5-6' : 'claude-haiku-5-5', null), all)
    return at ? spent(ran, agent, figures(at, { m: 1 }), null) : ran
  }, finished(NO_DAY, 'agent-29', 'claude-haiku-5-5', null))
  const text = usageText(7, null, day)
  const places = ['$435.00 in all', '32 calls, 5 of them changed or refused.', '| claude-opus-5-6 | 22 |', '| claude-haiku-5-5 | 11 |', '| agent-29 | 3 | 0 | claude-opus-5-6 x3, claude-haiku-5-5 x1 | $29.00 |', '| agent-20 |', '| 20 more | 20 | 5 | claude-opus-5-6 x13, claude-haiku-5-5 x7 | $190.00 |', 'usage 7 --json'].map(part => text.indexOf(part))
  assert.ok(places.every((place, at) => place > (places[at - 1] ?? -1)), `${places}\n${text}`)
  assert.equal(text.split('\n').filter(line => line.startsWith('| agent-')).length, 10)
  assert.equal(usageData(7, null, day).agents.length, 30)
  const few = names.slice(0, 12).reduce((all, agent) => called(all, { agent, level: null, changed: false }), NO_DAY)
  assert.doesNotMatch(usageText(7, null, few), / more \||--json/)
})

test('small spend keeps the digits that show it, and none reads as none', () => {
  const total = (usd: number) => /\*\*(\S+) in all/.exec(usageText(7, null, spent(calls('a'), 'a', figures(usd), null)))![1]
  assert.deepEqual([0, 0.0009, 0.001, 0.0049, 0.6, 0.9996, 1234.5].map(total), ['$0.00', '<$0.001', '$0.001', '$0.005', '$0.600', '$1.00', '$1,234.50'])
})

test('what Claude Code worked out at another model\'s rates is in no sum a person reads, and the JSON says how much that is', () => {
  const guess = { noPrice: true }
  let day = spent(calls('a', 'a', 'b', 'c'), 'a', figures(5400), null)
  const first = figures(0.14, {}, guess)
  day = spent(spent(day, 'a', first, null), 'a', figures(0.2, {}, guess), first)
  day = spent(spent(day, 'b', figures(0.1, {}, guess), null), 'c', figures(0.6), null)
  const text = usageText(7, null, day)
  assert.match(text, /\| a \| 2 .* \| at least \$5,400\.00 \|\n\| c .* \| \$0\.600 \|\n\| b .* \| no price \|/)
  assert.match(text, /\n\*\*At least \$5,400\.60 in all\*\*, by Claude Code's own estimate and not the bill\.\n/)
  const { spend } = usageData(7, null, day)
  const round = (value: unknown): unknown => JSON.parse(JSON.stringify(value), (_, one) => (typeof one === 'number' ? Number(one.toFixed(6)) : one))
  assert.deepEqual([spend.total_usd, spend.other_rates_usd, spend.rows].map(round),
    [5400.9, 0.3, [{ agent: 'a', runs: 2, usd: 5400.2, other_rates_usd: 0.2 }, { agent: 'c', runs: 1, usd: 0.6 }, { agent: 'b', runs: 1, usd: 0.1, other_rates_usd: 0.1 }]])
  assert.equal(together([day, day]).agents.a!.guessed, 0.4)
  // Where Claude Code gave no estimate at all for some, the sum is the least it can be too.
  const some = spent(spent(calls('a', 'flow'), 'a', figures(2), null), 'flow', figures(null), null)
  assert.match(usageText(7, null, some), /\*\*At least \$2\.00 in all\*\*[^]*\| a .* \| \$2\.00 \|\n\| flow .* \| - \|\n/)
})

test('what an agent spent at known prices stays so when it goes on with a model that has none', () => {
  const first = figures(2)
  const day = calls('a')
  const more = (was: Day): Day => spent(was, 'a', figures(2.1, {}, { noPrice: true }), first)
  const [same, later] = [more(spent(day, 'a', first, null)), more(day)] // on one day, and on the next one
  for (const [one, usd] of [[same, 2.1], [later, 0.1], [together([spent(day, 'a', first, null), later]), 2.1]] as const) {
    const { total_usd, other_rates_usd } = usageData(7, null, one).spend
    assert.deepEqual([total_usd.toFixed(2), other_rates_usd!.toFixed(2)], [usd.toFixed(2), '0.10'])
  }
  // A day that was saved with more than it cost.
  const saved = { ...later, agents: { a: { ...later.agents.a!, guessed: 2.1 } } }
  assert.doesNotMatch(usageText(7, null, saved), /\$-/)
})

test('a name no table should hold is hidden wherever it is kept, and one a language keeps for itself is a name like any other', () => {
  const odd = 'x | y'
  let day = called(NO_DAY, { agent: odd, level: null, changed: false, held: 'why' })
  day = spent(finished(called(day, { agent: '__proto__', level: null, changed: false }), odd, odd, null), odd, figures(null, { [odd]: 5 }), null)
  assert.deepEqual(Object.keys(together([day, day]).agents), ['not a plain name', '__proto__'])
  assert.equal(JSON.stringify(day).includes(odd), false)
  assert.deepEqual([day.held, day.runs, day.tokens, day.noEstimate], [{ 'not a plain name': 'why' }, { 'not a plain name': 1 }, { 'not a plain name': 5 }, ['not a plain name']])
})

test('days as one name as many agents as one day does, those called most and then the latest, and say how many more there are', () => {
  const dayOf = (n: number, calls = 1): Day => Array.from({ length: 60 }, (_, i) => `agent-${n}-${i}`).reduce((day, agent, i) => {
    const seen = Array.from({ length: i ? 1 : calls }).reduce<Day>(all => called(all, { agent, level: null, changed: false, held: `why ${n}` }), day)
    return i % 2 ? seen : { ...seen, noPrice: [...seen.noPrice, agent], noEstimate: [...seen.noEstimate, agent] }
  }, NO_DAY)
  const few = together([dayOf(1)])
  assert.deepEqual([Object.keys(few.held).length, few.noPrice.length, few.noEstimate.length, few.more], [60, 30, 30, { held: 0, noPrice: 0, noEstimate: 0 }])
  assert.doesNotMatch(usageText(1, null, few), / more\./)
  const all = together([dayOf(1, 3), ...[2, 3, 4, 5].map(n => dayOf(n))])
  const from = (names: readonly string[]): string[] => [...new Set(names.map(name => name.split('-')[1]!))].sort()
  assert.deepEqual([Object.keys(all.held).length, all.noPrice.length, all.noEstimate.length, all.more], [100, 100, 100, { held: 200, noPrice: 50, noEstimate: 50 }])
  assert.deepEqual([Object.keys(all.held), all.noPrice, all.noEstimate].map(names => names[0]), Array(3).fill('agent-1-0'), 'one that was called most stays, however long ago')
  assert.deepEqual([Object.keys(all.held).slice(1), all.noPrice.slice(1)].map(from), [['4', '5'], ['2', '3', '4', '5']])
  assert.deepEqual([all.held['agent-1-0'], all.held['agent-5-3']], ['why 1', 'why 5'])
  assert.match(usageText(7, null, all), /, such as workflow agents: agent-1-0, [^.]* and 50 more\.\n/)
  assert.deepEqual(usageData(7, null, all).spend.more, { unknown_price: 50, no_estimate: 50 })
  const priced = spent(all, 'agent-1-0', figures(1), null)
  assert.match(usageText(7, null, priced), /so no cost here counts it: agent-1-0, [^.]* and 50 more\.\n/)
})

test('a flood of names is bounded, and nothing of it is lost', () => {
  let day = NO_DAY
  for (let i = 0; i < 300; i++) day = spent(called(day, { agent: `agent-${i}`, level: null, changed: false }), `agent-${i}`, figures(null), null)
  assert.deepEqual([Object.keys(day.agents).length, day.agents.others!.calls, day.noEstimate.length], [101, 200, 100])
  assert.equal(spent(day, 'agent-5', figures(null), null).noEstimate.filter(name => name === 'agent-5').length, 1)
})
