// The snapshot: all that the program knew when the shop was closed, and the last event that is part of it.
import { existsSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { pack, unpack } from './pack.js';

const VERSION = 2;

const pathIn = (folder) => join(folder, 'snapshot.json');

// The state and the number of its last event, or null when there is no snapshot of this version.
export function readSnapshot(folder) {
  if (!existsSync(pathIn(folder))) return null;
  const { version, last, state } = JSON.parse(readFileSync(pathIn(folder), 'utf8'));
  return version === VERSION ? { last, state: unpack(state) } : null;
}

export function writeSnapshot(folder, { state, last, at }) {
  const text = JSON.stringify({ version: VERSION, last, at: at.toISOString(), state: pack(state) });
  const next = `${pathIn(folder)}.next`;
  writeFileSync(next, `${text}\n`);
  renameSync(next, pathIn(folder));
}
