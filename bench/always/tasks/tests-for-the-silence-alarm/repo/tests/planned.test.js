import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readPlanned } from '../lookout/planned.js';

test('times become milliseconds', () => {
  assert.deepEqual(readPlanned([{ from: '1970-01-01T00:00:01Z', to: '1970-01-01T00:01:00Z', why: 'a test' }]), [{ from: 1_000, to: 60_000 }]);
});

test('one that ends before it begins is a mistake', () => {
  assert.throws(() => readPlanned([{ from: '1970-01-01T00:01:00Z', to: '1970-01-01T00:00:01Z', why: 'a test' }]), RangeError);
});
