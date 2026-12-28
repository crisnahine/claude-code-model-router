// What runs leave on record: the model health table and the runs a marked redo climbs from.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import { handedBack } from './play.ts'

const { ended, failed, healthOf, isHandBack, isModelError, lastRun, markedAt, marksAt, NO_RUNS, ran, reported, requested, sentFor, settled, started, switched, whyOut } =
  await import('../../plugins/model-router/hooks/core/records.ts')
type Runs = typeof NO_RUNS

const [NOW, MINUTE, DAY] = [1_790_000_000_000, 60_000, 86_400_000]
const run = (more: object = {}) => ({ task: 'general-purpose\0fix it', level: 'standard', model: 'sonnet', effort: 'medium', ...more })

test('a model is routed around on its second model error, for a day', () => {
  const once = failed({}, 'opus', 'API Error: 404 not_found_error: model: secret-name', NOW)
  assert.equal(healthOf(once, NOW).healthy('opus'), true)
  const twice = failed(once, 'opus', 'not_found_error', NOW + MINUTE)
  assert.equal(healthOf(twice, NOW + MINUTE).healthy('opus'), false)
  assert.equal(whyOut(twice, 'opus', NOW + MINUTE), "it doesn't exist, or your account can't use it (not_found_error)") // the rest of the error is never kept
  assert.equal(healthOf(twice, NOW + MINUTE + DAY).healthy('opus'), true)
  assert.equal(healthOf(ran(twice, { asked: 'opus', version: null, was: null }, 'claude-opus-5-6', 'opus', NOW + MINUTE), NOW + MINUTE).healthy('opus'), true)
  assert.equal(JSON.stringify(twice).includes('secret-name'), false)
  assert.equal(whyOut({ opus: { until: NOW + 1, why: 'claude_code_version_too_old' } }, 'opus', NOW), 'it needs a newer Claude Code (claude_code_version_too_old)')
})

test('a model that ran as another twice is routed around and says so, and one that ran as itself again changes nothing on record', () => {
  const goes = (marks: object, ranAs: string, family: string) => ran(marks as never, { asked: 'opus', version: null, was: null }, ranAs, family, NOW)
  assert.equal(whyOut(goes(goes({}, 'claude-haiku-5-5', 'haiku'), 'claude-haiku-5-5', 'haiku'), 'opus', NOW), 'ran as claude-haiku-5-5 instead')
  const well = goes({}, 'claude-opus-5-6', 'opus')
  assert.equal(goes(well, 'claude-opus-5-6', 'opus'), well, 'the same record, so nothing is written')
})

test('an outage written while the clock was ahead is over once the clock is right', () => {
  const marks = { opus: { fails: 2, until: NOW + 30 * DAY }, haiku: { until: 5 }, sonnet: { until: NOW + DAY } }
  assert.deepEqual(settled(marks, NOW), { ...marks, opus: { fails: 2, until: 0 } })
  assert.equal(healthOf(settled(failed(settled(marks, NOW), 'opus', 'not_found_error', NOW), NOW), NOW).healthy('opus'), false, 'one more failure opens a new one')
})

test('a health record in another shape counts as empty', () => {
  assert.deepEqual(settled({ opus: null, sonnet: 'x', haiku: { fails: 1 } } as never, NOW), { haiku: { fails: 1 } })
})

test('each server has marks of its own, and what a release before kept with no server counts for none and goes with the next change', () => {
  const fails = (marks: object) => failed(marks as never, 'opus', 'not_found_error', NOW)
  const one = markedAt(markedAt({}, 'anthropic:a', fails), 'anthropic:a', fails)
  const both = markedAt(one, 'bedrock:b', fails)
  assert.deepEqual([marksAt(both, 'anthropic:a').opus!.fails, marksAt(both, 'bedrock:b').opus!.fails, marksAt(both, 'vertex:c')], [2, 1, {}])
  assert.equal(markedAt(both, 'anthropic:a', marks => marks), both, 'the same record, so nothing is written')
  const old = { opus: { fails: 2, until: NOW + DAY, why: 'not_found_error' }, haiku: { ranAs: 'claude-haiku-5-5' } } as never
  assert.deepEqual(marksAt(old, 'anthropic:a'), {})
  assert.deepEqual(Object.keys(markedAt(old, 'anthropic:a', fails)), ['anthropic:a'])
  assert.deepEqual([marksAt({ 'anthropic:a': 5 } as never, 'anthropic:a'), markedAt({ 'anthropic:a': 5 } as never, 'anthropic:a', fails)['anthropic:a']!.opus!.fails], [{}, 1], 'a damaged one')
  let many = one
  for (let n = 0; n < 40; n++) many = markedAt(many, `anthropic:n${n}`, fails)
  assert.deepEqual([Object.keys(many).length, 'anthropic:n39' in many, 'anthropic:a' in many], [16, true, false])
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
  const report = (status: string, summary: string, rest = '', call = '<tool-use-id>toolu_1</tool-use-id>\n') => `<task-notification>\n<task-id>a1</task-id>\n${call}<output-file>/t/a1.output</output-file>\n<status>${status}</status>\n<summary>${summary}</summary>\n${rest}</task-notification>`
  const [bad, other] = [report('failed', 'Agent "x" failed: (error type model_not_found, HTTP 404)'), report('failed', 'Agent "model_not_found" failed: (error type server_error, HTTP 500)')]
  assert.deepEqual(reported(bad), { agent: 'a1', call: 'toolu_1', isDone: false, error: ' failed: (error type model_not_found, HTTP 404)' })
  assert.equal(isModelError(reported(other)!.error!), false, 'a task may be named after an error')
  assert.equal(reported(report('failed', 'Agent "find why "x" failed: not_found_error" failed: Overloaded'))!.error, ' failed: Overloaded', 'or quote one')
  assert.deepEqual(reported(report('completed', 'Agent "x" finished', `<result>${bad}</result>`)), { agent: 'a1', call: 'toolu_1', isDone: true, error: null })
  assert.deepEqual([reported(report('killed', 'Agent "x" was stopped'))!.error, reported(`Here: ${bad}`), reported('<task-notification>')], [null, null, null])
  assert.deepEqual(reported(report('completed', 'Agent "x" finished', '', '')), { agent: 'a1', call: null, isDone: true, error: null }, 'one that its own agent woke')
  assert.equal(reported(report('killed', 'Agent "x" was stopped').replace(/<output-file>.*\n/, ''))!.agent, 'a1', 'one with no output')
})

test('in auto mode an agent hands its report back as a message, also under a warning, and one it sends while it works is no report', () => {
  const warnings = ['', 'SECURITY WARNING: auto mode blocked this subagent\'s report. Reason: x.', 'Note: the safety classifier was unavailable.\n  Please verify.']
  for (const warning of warnings) assert.deepEqual(reported(handedBack('a1', 'Done.', warning)), { agent: 'a1', call: null, isDone: true, error: null }, warning)
  const sent = (text: string) => `<agent-message from="a1">\n${text}\n</agent-message>`
  for (const text of [sent('Halfway.'), sent(`Halfway.\n${handedBack('a2')}`), `Look: ${handedBack('a1')}`]) assert.deepEqual([isHandBack(text), reported(text)], [false, null], text)
})

test('a report that names no call answers that of its agent, by the agent\'s id or the name the call gave it', () => {
  const sent = [['t0', { name: 'mate' }], ['t1', { agentId: 'a1' }], ['t2', { agentId: 'a2', name: 'mate' }]] as const
  const of = (agent: string, call: string | null = null) => sentFor({ agent, call, isDone: true, error: null }, sent)
  assert.deepEqual([of('a1'), of('a2'), of('mate'), of('a3'), of('a1', 't9')], ['t1', 't2', 't2', null, 't9'])
})

test('a redo climbs from what the last request carried, for half an hour after the run answered', () => {
  let runs = started(NO_RUNS, 'a1', run())
  assert.equal(lastRun(runs, run().task, NOW), null) // still running
  runs = requested(runs, 'a1', { level: 'complex', model: 'opus', effort: 'high' })
  runs = ended(runs, 'a1', NOW, true)
  assert.deepEqual(runs.out, {})
  assert.deepEqual(lastRun(runs, run().task, NOW + 29 * MINUTE), { level: 'complex', model: 'opus', as: 'sonnet', effort: 'high', at: NOW })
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

test('a run that was a redo itself outlives every other, up to as many as are kept', () => {
  const ends = (runs: Runs, task: string, isRedo?: boolean): Runs => ended(started(runs, task, run({ task, ...(isRedo ? { isRedo } : {}) })), task, NOW, true)
  const after = (runs: Runs, count: number, isRedo?: boolean): Runs => Array.from({ length: count }, (_, i) => `n${i}`).reduce((all, task) => ends(all, task, isRedo), runs)
  const first = ends(ends(NO_RUNS, 'once'), 'twice', true)
  const kept = Object.keys(after(first, 70).done)
  assert.deepEqual([kept.length, kept.slice(0, 2), kept.at(-1)], [64, ['twice', 'n7'], 'n69'])
  assert.deepEqual(Object.keys(after(first, 64, true).done).slice(0, 1), ['n0'], 'the oldest redo goes where there are only those')
  assert.equal(Object.keys(ends(after(NO_RUNS, 64, true), 'new').done).at(-1), 'new', 'and never the one that just ended')
})

test('each of as many agents as Claude Code runs at once is followed to its end', () => {
  const all = Array.from({ length: 64 }, (_, i) => i)
  const out = all.reduce((runs, i) => started(runs, `a${i}`, run({ task: `t${i}` })), NO_RUNS)
  assert.deepEqual(all.filter(i => !lastRun(ended(out, `a${i}`, NOW, true), `t${i}`, NOW)), [])
})

test('a run that stayed on one model switched none', () => {
  assert.deepEqual(switched(['claude-opus-5-6', 'claude-opus-5-6'], () => null), [])
  assert.deepEqual(switched(['claude-opus-5-6', 'bad name!', null, 'claude-haiku-5-5', 'claude-opus-5-6'], () => null), ['claude-opus-5-6', 'claude-haiku-5-5'])
  // The names of one model: the provider's, the plain one that answers to it, one with its date and an alias.
  const [aws, plain, dated] = ['us.anthropic.claude-opus-5-6-v1:0', 'claude-opus-5-6', 'claude-opus-5-6-20261001']
  const family = (name: string): string | null => (name.includes('opus') ? 'opus' : null)
  for (const names of [[aws, plain], [plain, dated], ['opus', plain], [plain, 'opus', plain]]) assert.deepEqual(switched(names, family), [], names.join())
  // What gateways and cloud providers answer with, each beside the ID that the request named.
  for (const name of ['claude-opus-5.6', 'anthropic/claude-opus-5.6', 'us.anthropic.claude-opus-5-6-20261001-v1:0', 'claude-opus-5-6@20261001', 'Claude-Opus-5-6[1m]', 'claude-opus-5_6', 'claude-5.6-opus', 'anthropic/claude-opus-5.6:beta', 'prod-opus-2'])
    for (const names of [[plain, name], [name, plain]]) assert.deepEqual(switched(names, family), [], names.join())
  assert.deepEqual(switched(['claude-opus-4-0', 'claude-opus-4-20250514'], family), [])
  // Another version is another model, however it is spelled, and so is a name of another family.
  for (const name of ['claude-opus-5.5', 'claude-opus-5', 'anthropic/claude-opus-5.5', 'claude-opus-5-20260301', 'claude-opus-5-60', 'claude-haiku-5.6', 'gpt-5.6']) assert.deepEqual(switched([plain, name], family), [plain, name], name)
  assert.deepEqual([switched(['gpt-5.6', 'gpt-5-6'], () => null), switched(['gpt-5.6', 'gpt-5.5'], () => null)], [[], ['gpt-5.6', 'gpt-5.5']])
  for (const first of [[aws, plain], ['opus', plain]]) assert.deepEqual(switched([...first, 'claude-opus-5-5'], family), [first[0] === aws ? aws : plain, 'claude-opus-5-5'], first.join())
})

test('one more failure of a model that is routed around makes that no longer', () => {
  const twice = failed(failed({}, 'opus', 'not_found_error', NOW), 'opus', 'not_found_error', NOW)
  assert.equal(healthOf(failed(twice, 'opus', 'not_found_error', NOW + DAY / 2), NOW + DAY).healthy('opus'), true)
})

test('a mark that says no cause is given one in words', () => {
  assert.equal(whyOut({ opus: { until: NOW + 1 } }, 'opus', NOW), 'calls failed with a model error')
  assert.equal(whyOut({ opus: { until: NOW - 1 } }, 'opus', NOW), null)
})

test('a run whose call named no model leaves the record as it is', () => {
  const marks = { opus: { fails: 1 } }
  assert.equal(ran(marks, { asked: null, version: null, was: null } as never, 'claude-opus-5-6', 'opus', NOW), marks)
})
