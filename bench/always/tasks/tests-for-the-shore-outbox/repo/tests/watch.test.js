import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { Watch } from '../lib/watch.js';
import { settle, TestClock } from './helpers.js';

let clock;
let told;
let answers;
let watch;

beforeEach(() => {
  clock = new TestClock();
  told = [];
  answers = [];
  const outbox = { add: (reading) => new Promise((resolve, reject) => { answers.push({ reading, resolve, reject }); }) };
  watch = new Watch({ buoy: 'KB4', outbox, clock, tell: (line) => told.push(line) });
});

test('it counts what the office has and what is lost', async () => {
  watch.start();
  watch.heard({ time: '2026-12-03T04:10:00Z', wave: 2.4 });
  watch.heard({ time: '2026-12-03T04:20:00Z', wave: 2.5 });
  assert.deepEqual(answers[0].reading, { buoy: 'KB4', time: '2026-12-03T04:10:00Z', wave: 2.4 });
  answers[0].resolve('r-1');
  answers[1].reject(new Error('422'));
  await settle();
  assert.deepEqual([watch.handed, watch.lost, told], [1, 1, ['KB4: the reading of 2026-12-03T04:20:00Z is lost: 422']]);
});

test('it tells when a buoy is silent', async () => {
  watch.start();
  await clock.advance(44 * 60_000);
  watch.heard({ time: '2026-12-03T04:10:00Z', wave: 2.4 });
  await clock.advance(44 * 60_000);
  assert.deepEqual(told, []);
  await clock.advance(60_000);
  assert.deepEqual(told, ['KB4 has been silent for 45 minutes']);
  watch.stop();
  assert.equal(clock.timers, 0);
});
