// What runs leave on record: the model health table and the runs a marked redo climbs from.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'

const { ended, failed, healthOf, isModelError, lastRun, NO_RUNS, ran, requested, settled, started, switched, whyOut } =
  await import('../../plugins/model-router/hooks/core/records.ts')

const [NOW, MINUTE, DAY] = [1_790_000_000_000, 60_000, 86_400_000]
const run = (more: object = {}) => ({ agent: 'general-purpose', task: 'general-purpose\0fix it', asked: 'sonnet', sent: null, named: false, was: 'opus',
  level: 'standard', model: 'sonnet', effort: 'medium', ...more })

test('a model is routed around on its second model error, for a day', () => {
  const once = failed({}, 'opus', 'API Error: 404 not_found_error: model: secret-name', NOW)
  assert.equal(healthOf(once, NOW).healthy('opus'), true)
  const twice = failed(once, 'opus', 'not_found_error', NOW + MINUTE)
  assert.equal(healthOf(twice, NOW + MINUTE).healthy('opus'), false)
  assert.equal(whyOut(twice, 'opus', NOW + MINUTE), 'not_found_error') // the rest of the error is never kept
  assert.equal(healthOf(twice, NOW + MINUTE + DAY).healthy('opus'), true)
  assert.equal(healthOf(ran(twice, 'opus', 'claude-opus-5-6', 'opus', NOW + MINUTE), NOW + MINUTE).healthy('opus'), true)
  assert.equal(JSON.stringify(twice).includes('secret-name'), false)
})

test('a record an older release wrote still reads, and what it says of versions counts for nothing', () => {
  const old = { opus: { ranAs: 'claude-opus-5-5', alias: { older: true, where: 'w', at: NOW }, behind: { l: NOW } }, 'claude-opus-5-6': { fails: 1, until: NOW + DAY, why: 'model_not_found' } }
  const marks = settled(old, NOW)
  assert.deepEqual(['opus', 'sonnet'].map(name => [healthOf(marks, NOW).healthy(name), whyOut(marks, name, NOW)]), [[true, null], [true, null]])
  assert.equal(ran(marks, 'opus', 'claude-opus-5-6', 'opus', NOW).opus!.ranAs, 'claude-opus-5-6')
  assert.equal(failed(marks, 'opus', 'not_found_error', NOW).opus!.fails, 1)
})

test('a clock moved back leaves an outage no longer than a day', () => {
  const marks = settled({ opus: { until: NOW + 30 * DAY }, haiku: { until: 5 } }, NOW)
  assert.deepEqual(marks, { opus: { until: NOW + DAY }, haiku: { until: 5 } })
})

test('only an error that points at the model counts', () => {
  for (const [error, isModel] of [['API Error: 404 not_found_error: model: claude-fable-9', true], ['API Error: 400 Claude Code 2.1.219 does not support this model; version 2.1.255 or newer is required. (claude_code_version_too_old)', true],
    ["Agent terminated early due to an API error: There's an issue with the selected model (claude-fable-9). It may not exist or you may not have access to it. (error type model_not_found, HTTP 404, request id req_1, model sent to the API: claude-fable-9)", true],
    ['API Error: 403 permission_error: model: claude-fable-9', false], ['API Error: Rate limit reached', false], ["The user doesn't want to proceed with this tool use", false], ['model User is invalid', false],
    ["Agent type '404 not_found_error' not found. Available agents: general-purpose, Explore, model_not_found", false], ['404 not_found_error', true], ['claude_code_version_too_old', true], ['529 overloaded_error', false],
    ["Agent type 'model_not_found' not found. Available agents: a, b", false], ['AWS authentication failed: token expired', false]] as const) {
    assert.equal(isModelError(error), isModel, error)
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

test('each of as many agents as Claude Code runs at once is followed to its end', () => {
  const all = Array.from({ length: 64 }, (_, i) => i)
  const out = all.reduce((runs, i) => started(runs, `a${i}`, run({ task: `t${i}` })), NO_RUNS)
  assert.deepEqual(all.filter(i => !lastRun(ended(out, `a${i}`, NOW, true), `t${i}`, NOW)), [])
})

test('a run that stayed on one model switched none', () => {
  assert.deepEqual(switched(['claude-opus-5-6', 'claude-opus-5-6']), [])
  assert.deepEqual(switched(['claude-opus-5-6', 'bad name!', null, 'claude-haiku-5-5', 'claude-opus-5-6']), ['claude-opus-5-6', 'claude-haiku-5-5'])
})
