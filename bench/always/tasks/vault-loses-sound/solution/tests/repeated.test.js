import assert from 'node:assert/strict';
import { rmSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { piece, secondsOf, vault } from './helpers.js';

const [A, B, C] = [51, 52, 53].map((seed) => piece(seed));
const JINGLE = piece(54, 4_000, 800);
const joined = (...pieces) => Buffer.concat(pieces);
const ledgerOf = (v) => join(v.place, 'ledger.json');

test('a jingle that is dropped once stays for the rest of the recording and for others', (t) => {
  const v = vault(t);
  v.run('take', 'untouched', v.file(joined(JINGLE, C)));
  v.run('take', 'evening', v.file(joined(JINGLE, A, JINGLE, B, JINGLE)));
  v.run('trim', 'evening', '--from', '0', '--to', secondsOf(joined(JINGLE, A, JINGLE, B)));
  v.run('trim', 'evening', '--from', '0', '--to', secondsOf(joined(JINGLE, A, JINGLE)));
  v.run('trim', 'evening', '--from', '0', '--to', secondsOf(joined(JINGLE, A)));
  v.on('2026-02-01').run('sweep');
  assert.deepEqual(v.sound('untouched'), joined(JINGLE, C));
  assert.deepEqual(v.sound('evening'), joined(JINGLE, A));
  assert.equal(v.run('check').code, 0);
});

test('a jingle that comes twice goes with the recording', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(A));
  v.run('splice', 'evening', v.file(joined(JINGLE, JINGLE)), '--at', '0');
  v.run('withdraw', 'evening');
  v.on('2026-01-15').run('sweep');
  assert.equal(v.chunkFiles(), 0);
});

/** A vault as 3.4.0 may have left it: the numbers of the ledger are off. */
function old(v, holders) {
  const about = join(v.place, 'vault.json');
  writeFileSync(about, JSON.stringify({ ...JSON.parse(readFileSync(about)), format: 3 }));
  const ledger = JSON.parse(readFileSync(ledgerOf(v)));
  for (const entry of Object.values(ledger)) Object.assign(entry, { holders, free_since: holders ? null : '2026-01-01' });
  writeFileSync(ledgerOf(v), JSON.stringify(ledger));
}

test('the first command in an old vault counts anew', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(joined(A, B)));
  old(v, 0);
  assert.deepEqual(v.on('2026-05-01').run('sweep').lines, ['swept 0 chunks, 0 bytes']);
  assert.deepEqual(v.sound('evening'), joined(A, B));
});

test('what stayed for no reason in an old vault is swept after 14 days', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(joined(A, B)));
  v.run('withdraw', 'evening');
  old(v, 1);
  v.on('2026-05-01').run('sweep');
  v.on('2026-05-15').run('sweep');
  assert.equal(v.chunkFiles(), 0);
});

test('a lost chunk comes back with the next recording that has it, and stays', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(joined(A, B)));
  old(v, 0);
  rmSync(join(v.place, 'chunks'), { recursive: true });
  writeFileSync(ledgerOf(v), '{}');
  assert.equal(v.run('check').code, 1);
  v.run('take', 'again', v.file(joined(A, B)));
  assert.deepEqual(v.sound('evening'), joined(A, B));
  v.run('withdraw', 'again');
  v.on('2026-05-01').run('sweep');
  assert.deepEqual(v.sound('evening'), joined(A, B));
});
