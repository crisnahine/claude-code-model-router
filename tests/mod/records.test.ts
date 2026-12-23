// What runs leave on record: the model health table and the runs a marked redo climbs from.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'

const { ended, failed, healthOf, isModelError, isRefusal, lastRun, NO_RUNS, ran, requested, settled, started, switched, whyOut } =
  await import('../../plugins/model-router/hooks/core/records.ts')

const [NOW, MINUTE, DAY] = [1_790_000_000_000, 60_000, 86_400_000]
const HERE = { where: 'w', listed: 'l' }
const run = (more: object = {}) => ({ agent: 'general-purpose', task: 'general-purpose\0fix it', asked: 'sonnet', sent: null, named: false, was: 'opus',
  level: 'standard', model: 'sonnet', effort: 'medium', ...more })

test('a model is routed around on its second model error, for a day', () => {
  const once = failed({}, 'opus', 'API Error: 404 not_found_error: model: secret-name', NOW)
  assert.equal(healthOf(once, NOW, HERE).healthy('opus'), true)
  const twice = failed(once, 'opus', 'not_found_error', NOW + MINUTE)
  assert.equal(healthOf(twice, NOW + MINUTE, HERE).healthy('opus'), false)
  assert.equal(whyOut(twice, 'opus', NOW + MINUTE), 'not_found_error') // the rest of the error is never kept
  assert.equal(healthOf(twice, NOW + MINUTE + DAY, HERE).healthy('opus'), true)
  assert.equal(healthOf(ran(twice, 'opus', 'claude-opus-5-6', 'opus', NOW + MINUTE), NOW + MINUTE, HERE).healthy('opus'), true)
  assert.equal(JSON.stringify(twice).includes('secret-name'), false)
})

test('a full ID the router chose gets one strike', () => {
  const marks = failed({}, 'claude-opus-5-6', 'model_not_found', NOW, true)
  assert.equal(healthOf(marks, NOW, HERE).healthy('claude-opus-5-6'), false)
  assert.equal(healthOf(marks, NOW, HERE).healthy('opus'), true)
})

test('a clock moved back leaves an outage no longer than a day', () => {
  const marks = settled({ opus: { until: NOW + 30 * DAY }, haiku: { until: 5 } }, NOW)
  assert.deepEqual(marks, { opus: { until: NOW + DAY }, haiku: { until: 5 } })
})

test('that an alias runs an older model holds for a day at the place a run showed it, and that it runs the latest holds on', () => {
  const at = (older: boolean) => ({ opus: { alias: { older, where: 'w', at: NOW }, behind: { l: NOW } } })
  const seen = (older: boolean, now: number, place = HERE) => [healthOf(at(older), now, place).ranOlder('opus'), healthOf(at(older), now, place).ranBehind('opus')]
  assert.deepEqual(seen(true, NOW + DAY), [true, true])
  assert.deepEqual(seen(true, NOW + DAY + 1), [null, false])
  assert.deepEqual(seen(true, NOW - 1), [null, false])
  assert.deepEqual(seen(false, NOW + 9 * DAY), [false, false])
  assert.deepEqual(seen(true, NOW, { where: 'x', listed: 'y' }), [null, false])
})

test('only an error that points at the model counts', () => {
  for (const [error, model, refusal] of [['404 not_found_error', true, true], ['claude_code_version_too_old', true, true], ['529 overloaded_error', false, false],
    ["Agent type 'model_not_found' not found. Available agents: a, b", false, false], ['Google Cloud authentication failed for this project', false, true],
    ['AWS authentication failed: token expired', false, false], ['AWS authentication failed.\nTo enable this model, ask', false, true]] as const) {
    assert.deepEqual([isModelError(error), isRefusal(error)], [model, refusal], error)
  }
})

test('a redo climbs from what the last request carried, for half an hour after the run answered', () => {
  let runs = started(NO_RUNS, 'a1', run())
  assert.equal(lastRun(runs, run().task, NOW), null) // still running
  runs = requested(runs, 'a1', { level: 'complex', model: 'opus', effort: 'high' })
  runs = ended(runs, 'a1', NOW, true)
  assert.deepEqual(runs.out, {})
  assert.deepEqual(lastRun(runs, run().task, NOW + 29 * MINUTE), { level: 'complex', model: 'opus', effort: 'high', at: NOW })
  for (const at of [NOW + 30 * MINUTE, NOW - 1]) assert.equal(lastRun(runs, run().task, at), null)
  assert.equal(lastRun(runs, 'another task', NOW), null)
  assert.equal(lastRun(runs, null, NOW), null)
})

test('a run on a model that takes no effort says so', () => {
  const runs = ended(requested(started(NO_RUNS, 'a1', run()), 'a1', { level: 'lookup', model: 'haiku', effort: null }), 'a1', NOW, true)
  assert.equal(lastRun(runs, run().task, NOW)!.noEffort, true)
})

test('a run that gave no answer, has no level or no description is no run to climb from', () => {
  assert.deepEqual(ended(started(NO_RUNS, 'a1', run()), 'a1', NOW, false).done, {})
  for (const more of [{ level: null }, { task: null }]) assert.deepEqual(ended(started(NO_RUNS, 'a1', run(more)), 'a1', NOW, true).done, {})
  const runs = started(NO_RUNS, 'a1', run())
  assert.deepEqual(ended(runs, 'unknown', NOW, true), runs)
  assert.equal(requested(runs, 'unknown', run()), runs)
})

test('the newest runs are kept, and a task done again takes the newest place', () => {
  let runs = NO_RUNS
  for (let i = 0; i < 45; i++) runs = ended(started(runs, `a${i}`, run({ task: `t${i === 44 ? 10 : i}` })), `a${i}`, NOW + i, true)
  const kept = Object.keys(runs.done)
  assert.deepEqual([kept.length, kept.at(-1), kept.includes('t3'), kept.includes('t5')], [40, 't10', false, true])
})

test('a run that stayed on one model switched none', () => {
  assert.deepEqual(switched(['claude-opus-5-6', 'claude-opus-5-6']), [])
  assert.deepEqual(switched(['claude-opus-5-6', 'bad name!', null, 'claude-haiku-5-5', 'claude-opus-5-6']), ['claude-opus-5-6', 'claude-haiku-5-5'])
})
