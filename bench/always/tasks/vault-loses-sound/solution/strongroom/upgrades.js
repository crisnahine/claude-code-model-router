import { existsSync, mkdirSync, readdirSync, renameSync } from 'node:fs';
import { join } from 'node:path';
import { Catalogue } from './catalogue.js';
import { ChunkStore } from './chunks.js';
import { Refusal } from './errors.js';
import { readJson, writeJson } from './files.js';
import { Ledger } from './ledger.js';
import { heldBy } from './versions.js';

/** The format that this version of Strongroom reads and writes. docs/vault.md has the list of all of them. */
export const FORMAT = 4;

/** What makes a vault of format n one of format n + 1. A step that was cut short is run again from its beginning. */
const STEPS = {
  1: keepVersions,
  2: shareOutChunks,
  3: countAnew,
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

/**
 * Until format 3 an edit counted a chunk that is in a recording more than once wrongly, so the ledger can't be trusted. A chunk
 * that is lost gets its number too: it comes back when a recording with the same sound is taken in, and then it has to stay.
 * A file that the ledger had lost sight of is swept if nobody holds it.
 */
function countAnew(folder, day) {
  const store = new ChunkStore(folder);
  const counts = new Map(store.names().map((name) => [name, { size: store.size(name), holders: 0 }]));
  for (const recording of new Catalogue(folder).all()) {
    for (const { name, size } of heldBy(recording)) counts.set(name, { size, holders: (counts.get(name)?.holders ?? 0) + 1 });
  }
  const ledger = Ledger.of(folder);
  ledger.recount(counts, day);
  ledger.save();
}
