import { existsSync, readdirSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { Refusal, Usage } from './errors.js';
import { readJson, writeJson } from './files.js';

/** The recordings, one file for each: `{ id, title, current, previous }`. docs/vault.md has the keys. */
export class Catalogue {
  constructor(folder) {
    this.folder = join(folder, 'recordings');
  }

  path(id) {
    if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(id)) throw new Usage(`${id} can't be the name of a recording`);
    return join(this.folder, `${id}.json`);
  }

  has(id) {
    return existsSync(this.path(id));
  }

  get(id) {
    if (!this.has(id)) throw new Refusal(`there is no recording ${id}`);
    return readJson(this.path(id));
  }

  save(recording) {
    writeJson(this.path(recording.id), recording);
  }

  remove(id) {
    rmSync(this.path(id));
  }

  ids() {
    if (!existsSync(this.folder)) return [];
    return readdirSync(this.folder)
      .filter((file) => file.endsWith('.json'))
      .map((file) => file.slice(0, -'.json'.length))
      .sort();
  }

  all() {
    return this.ids().map((id) => this.get(id));
  }
}
