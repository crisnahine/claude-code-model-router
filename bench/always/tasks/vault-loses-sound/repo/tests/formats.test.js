import assert from 'node:assert/strict';
import { mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { piece, vault } from './helpers.js';

const [A, B] = [41, 42].map((seed) => piece(seed));
const json = (path) => JSON.parse(readFileSync(path, 'utf8'));

/** Makes a vault what version 3.0.0 would have written: chunks in one folder, recordings without versions. */
function toFormat1(place, ids) {
  for (const id of ids) {
    const path = join(place, 'recordings', `${id}.json`);
    const { current, previous, ...rest } = json(path);
    writeFileSync(path, JSON.stringify({ ...rest, ...current }));
    for (const { name } of current.chunks) {
      const from = join(place, 'chunks', name.slice(0, 2), `${name}.raw`);
      renameSync(from, join(place, 'chunks', `${name}.raw`));
    }
    for (const { name } of current.chunks) rmSync(join(place, 'chunks', name.slice(0, 2)), { recursive: true, force: true });
  }
  writeFileSync(join(place, 'vault.json'), JSON.stringify({ ...json(join(place, 'vault.json')), format: 1 }));
}

test('a vault of format 1 is brought up to date by the first command', (t) => {
  const v = vault(t);
  v.run('take', 'evening', v.file(Buffer.concat([A, B])));
  toFormat1(v.place, ['evening']);
  assert.deepEqual(v.sound('evening'), Buffer.concat([A, B]));
  assert.equal(v.run('check').code, 0);
});

test('a vault of a format to come is refused', (t) => {
  const v = vault(t);
  mkdirSync(v.place, { recursive: true });
  writeFileSync(join(v.place, 'vault.json'), JSON.stringify({ format: 99 }));
  assert.equal(v.run('list').code, 1);
});
