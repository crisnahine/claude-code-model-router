import assert from 'node:assert/strict';
import { test } from 'node:test';
import { piece, secondsOf, vault } from './helpers.js';

const [A, B, C, D] = [11, 12, 13, 14].map((seed) => piece(seed));
const PIP = piece(15, 4_000, 800);

function evening(t, ...pieces) {
  const v = vault(t);
  v.run('take', 'evening', v.file(Buffer.concat(pieces)));
  return v;
}

test('trim keeps the part', (t) => {
  const v = evening(t, A, B, C);
  assert.equal(v.run('trim', 'evening', '--from', secondsOf(A), '--to', secondsOf(Buffer.concat([A, B]))).code, 0);
  assert.deepEqual(v.sound('evening'), B);
});

test('cut takes the part out', (t) => {
  const v = evening(t, A, B, C);
  assert.equal(v.run('cut', 'evening', '--from', secondsOf(A), '--to', secondsOf(Buffer.concat([A, B]))).code, 0);
  assert.deepEqual(v.sound('evening'), Buffer.concat([A, C]));
});

test('splice puts a sound in', (t) => {
  const v = evening(t, A, B);
  assert.equal(v.run('splice', 'evening', v.file(D), '--at', secondsOf(A)).code, 0);
  assert.deepEqual(v.sound('evening'), Buffer.concat([A, D, B]));
});

test('undo goes back and forth', (t) => {
  const v = evening(t, A, B);
  v.run('cut', 'evening', '--from', '0', '--to', secondsOf(A));
  v.run('undo', 'evening');
  assert.deepEqual(v.sound('evening'), Buffer.concat([A, B]));
  v.run('undo', 'evening');
  assert.deepEqual(v.sound('evening'), B);
});

test('a recording with one version has nothing to undo', (t) => {
  assert.equal(evening(t, A).run('undo', 'evening').code, 1);
});

test('times have to be in the sound', (t) => {
  const v = evening(t, A, B);
  assert.equal(v.run('trim', 'evening', '--from', '1', '--to', '99').code, 1);
  assert.equal(v.run('trim', 'evening', '--from', '1', '--to', '1').code, 1);
  assert.equal(v.run('cut', 'evening', '--from', '0', '--to', secondsOf(Buffer.concat([A, B]))).code, 1);
  assert.equal(v.run('trim', 'evening', '--from', 'soon', '--to', '1').code, 2);
  assert.deepEqual(v.sound('evening'), Buffer.concat([A, B]));
});

test('compare lists a piece as often as it went', (t) => {
  const v = evening(t, PIP, PIP, PIP, PIP, A);
  v.run('cut', 'evening', '--from', '0', '--to', secondsOf(Buffer.concat([PIP, PIP, PIP])));
  const { lines } = v.run('compare', 'evening');
  assert.equal(lines.length, 3);
  assert.ok(lines.every((line) => /^- [0-9a-f]{12}  4,800 bytes$/.test(line) && line === lines[0]));
});
