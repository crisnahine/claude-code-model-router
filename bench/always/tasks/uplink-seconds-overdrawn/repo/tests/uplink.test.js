import assert from 'node:assert/strict';
import { cpSync, mkdtempSync, readdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { main } from '../lib/cli.js';

const EXAMPLE = fileURLToPath(new URL('../examples/book', import.meta.url));
let folder;
let book;

beforeEach(() => {
  folder = mkdtempSync(join(tmpdir(), 'uplink-'));
  book = join(folder, 'book');
});

afterEach(() => rmSync(folder, { recursive: true, force: true }));

/** Runs a command, and returns the exit code and all lines. */
async function uplink(...words) {
  const lines = [];
  const add = (line) => lines.push(line);
  return [await main(['--book', book, ...words.map(String)], { out: add, err: add }), ...lines];
}

test('a booking from the beginning to the end', async () => {
  assert.deepEqual(await uplink('ask', 'tern', '2026-12-03', 120), [0, '1']);
  assert.deepEqual(await uplink('ask', 'petrel', '2026-12-03', 60), [0, '2']);
  assert.deepEqual(await uplink('ask', 'osprey', '2026-12-04', 600), [0, '3']);
  assert.deepEqual(await uplink('sent', 1, 95), [0, '1 sent, 95 s']);
  assert.deepEqual(await uplink('day', '2026-12-03'), [0, '1 tern 95 s sent', '2 petrel 60 s asked', '155 s of 600 s']);
  assert.deepEqual(await uplink('cancel', 2), [0, '2 cancelled']);
  assert.deepEqual(await uplink('day', '2026-12-03'), [0, '1 tern 95 s sent', '95 s of 600 s']);
});

test('a day has 600 seconds', async () => {
  await uplink('ask', 'tern', '2026-12-03', 560);
  assert.deepEqual(await uplink('ask', 'tern', '2026-12-03', 41), [3, 'uplink: no room, 40 s are left on 2026-12-03']);
  assert.deepEqual(await uplink('ask', 'tern', '2026-12-03', 40), [0, '2']);
});

test('the same ref is the same booking', async () => {
  assert.deepEqual(await uplink('ask', 'tern', '2026-12-03', 100, '--ref', 'a'), [0, '1']);
  assert.deepEqual(await uplink('ask', 'tern', '2026-12-03', 100, '--ref', 'b'), [0, '2']);
  assert.deepEqual(await uplink('ask', 'tern', '2026-12-03', 100, '--ref', 'a'), [0, '1']);
  await uplink('cancel', 1);
  assert.deepEqual(await uplink('ask', 'tern', '2026-12-03', 100, '--ref', 'a'), [0, '1']);
});

test('sent and cancel can be given again, but not changed', async () => {
  await uplink('ask', 'tern', '2026-12-03', 100);
  await uplink('ask', 'tern', '2026-12-03', 100);
  await uplink('sent', 1, 80);
  await uplink('cancel', 2);
  assert.deepEqual(await uplink('sent', 1, 80), [0, '1 sent, 80 s']);
  assert.deepEqual(await uplink('sent', 1, 81), [4, 'uplink: 1 is sent, 80 s']);
  assert.deepEqual(await uplink('cancel', 1), [4, 'uplink: 1 is sent, 80 s']);
  assert.deepEqual(await uplink('cancel', 2), [0, '2 cancelled']);
  assert.deepEqual(await uplink('sent', 2, 5), [4, 'uplink: 2 is cancelled']);
  assert.deepEqual(await uplink('sent', 1, 101), [2, 'uplink: only 100 s are booked for 1']);
  assert.deepEqual(await uplink('cancel', 3), [2, 'uplink: there is no booking 3']);
});

test('what makes no sense', async () => {
  for (const words of [[], ['book'], ['ask', 'tern'], ['ask', 'Tern', '2026-12-03', 5], ['ask', 'tern', '2026-02-30', 5], ['ask', 'tern', '2026-12-03', 0], ['day', 'today'], ['sent', 1, '5s']]) {
    assert.equal((await uplink(...words))[0], 2, words.join(' '));
  }
});

test('tidy changes no answer', async () => {
  cpSync(EXAMPLE, book, { recursive: true });
  const look = async () => [await uplink('day', '2026-12-02'), await uplink('day', '2026-12-03')];
  const before = await look();
  assert.deepEqual(before[1], [0, '3 tern 120 s asked', '4 osprey 200 s sent', '6 petrel 90 s asked', '410 s of 600 s']);
  assert.deepEqual(await uplink('tidy'), [0, 'tidy']);
  assert.ok(readdirSync(book, { recursive: true }).length <= 10);
  assert.deepEqual(await look(), before);
  assert.deepEqual(await uplink('ask', 'tern', '2026-12-04', 5, '--ref', 'osprey-77'), [0, '4']);
  assert.deepEqual(await uplink('ask', 'tern', '2026-12-04', 5), [0, '7']);
});
