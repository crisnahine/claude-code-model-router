import assert from 'node:assert/strict';
import { test } from 'node:test';
import { piece, vault } from './helpers.js';

const [A, B, C] = [1, 2, 3].map((seed) => piece(seed));

test('what was taken in comes out again', (t) => {
  const v = vault(t);
  const sound = Buffer.concat([A, B, C]);
  assert.equal(v.run('take', 'evening', v.file(sound)).code, 0);
  assert.deepEqual(v.sound('evening'), sound);
});

test('two recordings share the pieces that they have in common', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(Buffer.concat([A, B])));
  v.run('take', 'morning', v.file(Buffer.concat([A, C])));
  assert.equal(v.chunkFiles(), 3);
});

test('a second transfer is a new version', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(Buffer.concat([A, B])), '--title', 'Evening');
  v.on('2026-01-02').run('take', 'evening', v.file(Buffer.concat([A, C])));
  assert.deepEqual(v.run('list').lines, ['evening  00:00:01  2026-01-02  Evening']);
  v.run('undo', 'evening');
  assert.deepEqual(v.sound('evening'), Buffer.concat([A, B]));
});

test('a copy has a life of its own', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(Buffer.concat([A, B])));
  assert.equal(v.run('copy', 'evening', 'best-of').code, 0);
  v.run('withdraw', 'evening');
  v.on('2026-02-01').run('sweep');
  assert.deepEqual(v.sound('best-of'), Buffer.concat([A, B]));
  assert.equal(v.run('copy', 'best-of', 'best-of').code, 1);
});

test('an empty file is turned down', (t) => {
  const v = vault(t);
  assert.deepEqual(v.run('take', 'evening', v.file(Buffer.alloc(0))).errors, ['there is no sound in it']);
});
