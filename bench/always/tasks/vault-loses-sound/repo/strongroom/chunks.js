import { existsSync, readFileSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { writeWhole } from './files.js';

/** The files with the sound itself: chunks/3f/3f9a….raw. A chunk is named after what is in it, so it never changes. */
export class ChunkStore {
  constructor(folder) {
    this.folder = join(folder, 'chunks');
  }

  path(name) {
    return join(this.folder, name.slice(0, 2), `${name}.raw`);
  }

  has(name) {
    return existsSync(this.path(name));
  }

  read(name) {
    return readFileSync(this.path(name));
  }

  write(name, bytes) {
    writeWhole(this.path(name), bytes);
  }

  remove(name) {
    rmSync(this.path(name), { force: true });
  }
}
