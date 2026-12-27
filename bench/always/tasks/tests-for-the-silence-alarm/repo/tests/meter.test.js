import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readLine, readMeter } from '../lookout/meter.js';

test('a line has a time and a level', () => {
  assert.deepEqual(readLine('2026-12-07T10:00:00.250Z -23.5'), { at: Date.UTC(2026, 11, 7, 10, 0, 0, 250), db: -23.5 });
});

test('a dead line has the lowest level there is', () => {
  assert.equal(readLine('2026-12-07T10:00:00.250Z -inf').db, -Infinity);
});

test('lines that are cut off are skipped', () => {
  assert.equal(readMeter('2026-12-07T10:00:00.000Z -20\n2026-12-07T10:0\n\n2026-12-07T10:00:00.500Z -21\n2026-12-07T10:00:00.750Z -').length, 2);
});
