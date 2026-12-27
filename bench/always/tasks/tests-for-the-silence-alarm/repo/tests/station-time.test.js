import assert from 'node:assert/strict';
import { test } from 'node:test';
import { stationTime } from '../lookout/station-time.js';

test('winter and summer', () => {
  assert.deepEqual(stationTime(Date.parse('2026-12-07T10:00:05Z')), { date: '2026-12-07', day: 1, time: '11:00:05' });
  assert.deepEqual(stationTime(Date.parse('2026-07-05T22:30:00Z')), { date: '2026-07-06', day: 1, time: '00:30:00' });
});

test('the clocks change at one in the morning, UTC', () => {
  assert.equal(stationTime(Date.parse('2026-03-29T00:59:59Z')).time, '01:59:59');
  assert.equal(stationTime(Date.parse('2026-03-29T01:00:00Z')).time, '03:00:00');
  assert.equal(stationTime(Date.parse('2026-10-25T00:59:59Z')).time, '02:59:59');
  assert.equal(stationTime(Date.parse('2026-10-25T01:00:00Z')).time, '02:00:00');
});
