import assert from 'node:assert/strict';
import { test } from 'node:test';
import { overlap, readDays, readTime, writeTime } from '../reelroom/week.js';

test('days, spans of days and lists of both', () => {
  assert.deepEqual(readDays('wed'), [2]);
  assert.deepEqual(readDays('mon,thu-sat'), [0, 3, 4, 5]);
  assert.deepEqual(readDays('sat-mon'), [0, 5, 6]);
  assert.deepEqual(readDays('daily'), [0, 1, 2, 3, 4, 5, 6]);
  assert.equal(readDays('monday'), null);
  assert.equal(readDays('mon-'), null);
});

test('times', () => {
  assert.equal(readTime('23:30'), 1410);
  assert.equal(readTime('24:00'), null);
  assert.equal(writeTime(1440 + 65), '01:05');
});

test('Sunday night and Monday morning touch', () => {
  assert.equal(overlap({ from: 10_050, to: 10_090 }, { from: 0, to: 20 }), true);
  assert.equal(overlap({ from: 10_050, to: 10_080 }, { from: 0, to: 20 }), false);
});
