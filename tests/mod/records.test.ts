// What runs leave on record: the model health table and the runs a marked redo climbs from.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'

const { ended, failed, healthOf, isModelError, lastRun, NO_RUNS, ran, reported, requested, settled, started, switched, whyOut } =
  await import('../../plugins/model-router/hooks/core/records.ts')

const [NOW, MINUTE, DAY] = [1_790_000_000_000, 60_000, 86_400_000]
const run = (more: object = {}) => ({ task: 'general-purpose\0fix it', level: 'standard', model: 'sonnet', effort: 'medium', ...more })

test('a model is routed around on its second model error, for a day', () => {
  const once = failed({}, 'opus', 'API Error: 404 not_found_error: model: secret-name', NOW)
  assert.equal(healthOf(once, NOW).healthy('opus'), true)
  const twice = failed(once, 'opus', 'not_found_error', NOW + MINUTE)
  assert.equal(healthOf(twice, NOW + MINUTE).healthy('opus'), false)
  assert.equal(whyOut(twice, 'opus', NOW + MINUTE), 'not_found_error') // the rest of the error is never kept
  assert.equal(healthOf(twice, NOW + MINUTE + DAY).healthy('opus'), true)
  assert.equal(healthOf(ran(twice, { asked: 'opus', version: null, was: null }, 'claude-opus-5-6', 'opus', NOW + MINUTE), NOW + MINUTE).healthy('opus'), true)
  assert.equal(JSON.stringify(twice).includes('secret-name'), false)
})

test('an outage written while the clock was ahead is over once the clock is right', () => {
  const marks = { opus: { fails: 2, until: NOW + 30 * DAY }, haiku: { until: 5 }, sonnet: { until: NOW + DAY } }
  assert.deepEqual(settled(marks, NOW), { ...marks, opus: { fails: 2, until: 0 } })
  assert.equal(healthOf(settled(failed(settled(marks, NOW), 'opus', 'not_found_error', NOW), NOW), NOW).healthy('opus'), false, 'one more failure opens a new one')
})

test('a health record in another shape counts as empty', () => {
  assert.deepEqual(settled({ opus: null, sonnet: 'x', haiku: { fails: 1 } } as never, NOW), { haiku: { fails: 1 } })
})

test('a model the account has no access to on Amazon Bedrock is routed around like one that isn\'t there', () => {
  const refused = '403 You don\'t have access to the model with the specified model ID. (error type authentication_failed)'
  const twice = failed(failed({}, 'sonnet', refused, NOW), 'sonnet', refused, NOW)
  assert.equal(healthOf(twice, NOW).healthy('sonnet'), false)
  assert.equal(whyOut(twice, 'sonnet', NOW), 'this account has no access to it')
})

test('only an error that points at the model counts', () => {
  for (const [error, isModel] of [['API Error: 404 not_found_error: model: claude-fable-9', true], ['API Error: 400 Claude Code 2.1.219 does not support this model; version 2.1.255 or newer is required. (claude_code_version_too_old)', true],
    ["Agent terminated early due to an API error: There's an issue with the selected model (claude-fable-9). It may not exist or you may not have access to it. (error type model_not_found, HTTP 404, request id req_1, model sent to the API: claude-fable-9)", true],
    ['API Error: 403 permission_error: model: claude-fable-9', false], ['API Error: Rate limit reached', false], ["The user doesn't want to proceed with this tool use", false], ['model User is invalid', false],
    ["Agent type '404 not_found_error' not found. Available agents: general-purpose, Explore, model_not_found", false], ['404 not_found_error', true], ['claude_code_version_too_old', true], ['529 overloaded_error', false],
    ["Agent type 'model_not_found' not found. Available agents: a, b", false], ['AWS authentication failed: token expired', false],
    ["AWS authentication failed · enable this model for your account and region in the Amazon Bedrock console · 403 You don't have access to the model with the specified model ID. (error type authentication_failed, HTTP 403)", true],
    ['AWS authentication failed · 403 The security token included in the request is expired (error type authentication_failed, HTTP 403)', false]] as const) {
    assert.equal(isModelError(error), isModel, error)
  }
})

test('a background agent\'s report says how it ended in its own head alone', () => {
  const report = (status: string, summary: string, rest = '') => `<task-notification>\n<task-id>a1</task-id>\n<tool-use-id>toolu_1</tool-use-id>\n<output-file>/t/a1.output</output-file>\n<status>${status}</status>\n<summary>${summary}</summary>\n${rest}</task-notification>`
  const [bad, other] = [report('failed', 'Agent "x" failed: (error type model_not_found, HTTP 404)'), report('failed', 'Agent "model_not_found" failed: (error type server_error, HTTP 500)')]
  assert.deepEqual(reported(bad), { agentId: 'a1', call: 'toolu_1', isDone: false, error: ' failed: (error type model_not_found, HTTP 404)' })
  assert.equal(isModelError(reported(other)!.error!), false, 'a task may be named after an error')
  assert.deepEqual(reported(report('completed', 'Agent "x" finished', `<result>${bad}</result>`)), { agentId: 'a1', call: 'toolu_1', isDone: true, error: null })
  assert.deepEqual([reported(report('killed', 'Agent "x" was stopped'))!.error, reported(`Here: ${bad}`), reported('<task-notification>')], [null, null, null])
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
  for (let i = 0; i < 69; i++) runs = ended(started(runs, `a${i}`, run({ task: `t${i === 68 ? 10 : i}` })), `a${i}`, NOW + i, true)
  const kept = Object.keys(runs.done)
  assert.deepEqual([kept.length, kept.at(-1), kept.includes('t3'), kept.includes('t5')], [64, 't10', false, true])
  runs = ended(started(runs, 'b1', run({ task: 'later' })), 'b1', NOW + 50 + 30 * MINUTE, true)
  assert.deepEqual([Object.keys(runs.done).length, runs.done.t50, runs.done.t51?.at], [19, undefined, NOW + 51], 'one too old for a redo goes')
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

test('one more failure of a model that is routed around makes that no longer', () => {
  const twice = failed(failed({}, 'opus', 'not_found_error', NOW), 'opus', 'not_found_error', NOW)
  assert.equal(healthOf(failed(twice, 'opus', 'not_found_error', NOW + DAY / 2), NOW + DAY).healthy('opus'), true)
})
