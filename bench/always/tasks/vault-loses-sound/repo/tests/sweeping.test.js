import assert from 'node:assert/strict';
import { test } from 'node:test';
import { piece, secondsOf, vault } from './helpers.js';

const [A, B, C] = [21, 22, 23].map((seed) => piece(seed));

test('what was withdrawn goes after 14 days', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(Buffer.concat([A, B])));
  v.on('2026-03-01').run('withdraw', 'evening');
  assert.deepEqual(v.on('2026-03-14').run('sweep').lines, ['swept 0 chunks, 0 bytes']);
  assert.equal(v.chunkFiles(), 2);
  assert.deepEqual(v.on('2026-03-15').run('sweep').lines, ['swept 2 chunks, 14,000 bytes']);
  assert.equal(v.chunkFiles(), 0);
});

test('what another recording holds stays', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(Buffer.concat([A, B])));
  v.run('take', 'morning', v.file(Buffer.concat([B, C])));
  v.run('withdraw', 'evening');
  v.on('2026-04-01').run('sweep');
  assert.deepEqual(v.sound('morning'), Buffer.concat([B, C]));
  assert.equal(v.chunkFiles(), 2);
});

test('a chunk that is taken up again has 14 new days', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(A));
  v.run('withdraw', 'evening');
  v.on('2026-01-10').run('take', 'morning', v.file(A));
  v.on('2026-01-12').run('withdraw', 'morning');
  assert.deepEqual(v.on('2026-01-25').run('sweep').lines, ['swept 0 chunks, 0 bytes']);
  assert.deepEqual(v.on('2026-01-26').run('sweep').lines, ['swept 1 chunk, 7,000 bytes']);
});

test('the version before stays for undo, and the one before that goes', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(Buffer.concat([A, B, C])));
  v.run('cut', 'evening', '--from', '0', '--to', secondsOf(A));
  v.on('2026-02-01').run('sweep');
  assert.equal(v.chunkFiles(), 3);
  v.run('cut', 'evening', '--from', '0', '--to', secondsOf(B));
  v.on('2026-02-15').run('sweep');
  assert.equal(v.chunkFiles(), 2);
  v.run('undo', 'evening');
  assert.deepEqual(v.sound('evening'), Buffer.concat([B, C]));
});
