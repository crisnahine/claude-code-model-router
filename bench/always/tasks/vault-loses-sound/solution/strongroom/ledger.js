import { join } from 'node:path';
import { readJson, writeJson } from './files.js';

/**
 * Who needs which chunk, as numbers: `{ size, holders, free_since }` for each chunk of the vault. `holders` is the number
 * of recordings that hold it, and `free_since` the day on which the last of them let go, or null while there is one.
 */
export class Ledger {
  constructor(path, entries) {
    this.path = path;
    this.entries = new Map(Object.entries(entries));
  }

  static of(folder) {
    const path = join(folder, 'ledger.json');
    return new Ledger(path, readJson(path, {}));
  }

  holders(name) {
    return this.entries.get(name)?.holders ?? 0;
  }

  hold(chunks) {
    for (const { name, size } of chunks) {
      const entry = this.entries.get(name) ?? { size, holders: 0 };
      this.entries.set(name, { ...entry, holders: entry.holders + 1, free_since: null });
    }
  }

  letGo(chunks, day) {
    for (const { name } of chunks) {
      const entry = this.entries.get(name);
      if (!entry?.holders) continue;
      const holders = entry.holders - 1;
      this.entries.set(name, { ...entry, holders, free_since: holders ? null : day });
    }
  }

  /** The chunks that nobody holds, as `[name, entry]`. */
  free() {
    return [...this.entries].filter(([, entry]) => entry.holders === 0);
  }

  /** Sets the holders right: `counts` has `{ size, holders }` for each chunk that somebody holds or that has a file. */
  recount(counts, day) {
    for (const [name, { size, holders }] of counts) {
      const since = this.entries.get(name)?.free_since ?? day;
      this.entries.set(name, { size, holders, free_since: holders ? null : since });
    }
  }

  forget(name) {
    this.entries.delete(name);
  }

  save() {
    writeJson(this.path, Object.fromEntries([...this.entries].sort(([a], [b]) => (a < b ? -1 : 1))));
  }
}
