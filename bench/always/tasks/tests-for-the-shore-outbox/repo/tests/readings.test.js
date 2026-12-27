import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readLine } from '../lib/readings.js';

test('a reading', () => {
  assert.deepEqual(readLine(' KB4 2026-12-03T04:10:00Z wave=2.4 gust=17.9\n'), { buoy: 'KB4', time: '2026-12-03T04:10:00Z', wave: 2.4, gust: 17.9 });
});

test('what is no reading', () => {
  for (const line of ['', 'KB4', 'KB4 2026-12-03T04:10:00Z', 'KB4 04:10 wave=2', 'KB4 2026-12-03T04:10:00Z wave=x', 'KB4 2026-12-03T04:10:00Z wave=1 wave=2']) {
    assert.equal(readLine(line), null, line);
  }
});
