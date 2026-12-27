import assert from 'node:assert/strict';
import { test } from 'node:test';
import { piece, vault } from './helpers.js';

const [A, B, C] = [31, 32, 33].map((seed) => piece(seed));

test('usage tells what a recording holds alone', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(Buffer.concat([A, B, A])));
  v.run('take', 'morning', v.file(Buffer.concat([B, C])));
  assert.deepEqual(v.run('usage').lines, [
    'evening  14,000 bytes  7,000 bytes alone',
    'morning  14,000 bytes  7,000 bytes alone',
    'held by nobody  0 bytes',
  ]);
  v.run('withdraw', 'evening');
  assert.deepEqual(v.run('usage').lines, ['morning  14,000 bytes  14,000 bytes alone', 'held by nobody  7,000 bytes']);
});

test('check finds nothing in a vault that is whole', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(A));
  assert.deepEqual(v.run('check'), { code: 0, lines: ['every recording is whole'], errors: [] });
});

test('a wrong command line ends with 2', (t) => {
  const v = vault(t);
  for (const argv of [['play', 'evening'], ['take', 'evening'], ['trim', 'evening', '--loud', '1'], ['export', 'No Name', 'x']]) {
    assert.equal(v.run(...argv).code, 2, argv.join(' '));
  }
});
