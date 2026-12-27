import { mkdir, readFile, readdir, rename, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { FORMATS } from './files.js';

/** The studio's recordings, `2026-12-07-late-crates.wav`, and the files that we make of them. */
export class Store {
  constructor({ recordings, files }) {
    this.recordingsFolder = recordings;
    this.filesFolder = files;
  }

  /** The ids of the recordings of a day that don't have all their files. */
  async recordings(day) {
    const there = new Set(await readdir(this.filesFolder).catch(() => []));
    return (await readdir(this.recordingsFolder))
      .filter((name) => name.startsWith(`${day}-`) && name.endsWith('.wav'))
      .map((name) => name.slice(0, -'.wav'.length))
      .filter((id) => !FORMATS.every((format) => there.has(`${id}.${format}`)))
      .sort();
  }

  sound(id) {
    return readFile(join(this.recordingsFolder, `${id}.wav`));
  }

  async write(name, bytes) {
    await mkdir(this.filesFolder, { recursive: true });
    const path = join(this.filesFolder, name);
    await writeFile(`${path}.part`, bytes);
    await rename(`${path}.part`, path);
  }
}
