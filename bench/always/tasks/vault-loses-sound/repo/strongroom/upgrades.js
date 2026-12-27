import { existsSync, mkdirSync, readdirSync, renameSync } from 'node:fs';
import { join } from 'node:path';
import { Refusal } from './errors.js';
import { readJson, writeJson } from './files.js';

/** The format that this version of Strongroom reads and writes. docs/vault.md has the list of all of them. */
export const FORMAT = 3;

/** What makes a vault of format n one of format n + 1. A step that was cut short is run again from its beginning. */
const STEPS = {
  1: keepVersions,
  2: shareOutChunks,
};

export function upgrade(folder, day) {
  const path = join(folder, 'vault.json');
  const about = readJson(path);
  if (about.format > FORMAT) throw new Refusal(`the vault has format ${about.format}, which needs a newer Strongroom`);
  while (about.format < FORMAT) {
    STEPS[about.format](folder, day);
    about.format += 1;
    writeJson(path, about);
  }
}

/** Until format 1 a recording had its chunks right in it, and no version before the current one. */
function keepVersions(folder) {
  const recordings = join(folder, 'recordings');
  if (!existsSync(recordings)) return;
  for (const file of readdirSync(recordings).filter((name) => name.endsWith('.json'))) {
    const { made, chunks, ...rest } = readJson(join(recordings, file));
    if (chunks) writeJson(join(recordings, file), { ...rest, current: { made, chunks }, previous: null });
  }
}

/** Until format 2 all chunks were in one folder. */
function shareOutChunks(folder) {
  const chunks = join(folder, 'chunks');
  if (!existsSync(chunks)) return;
  for (const file of readdirSync(chunks).filter((name) => name.endsWith('.raw'))) {
    mkdirSync(join(chunks, file.slice(0, 2)), { recursive: true });
    renameSync(join(chunks, file), join(chunks, file.slice(0, 2), file));
  }
}
