import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { Catalogue } from './catalogue.js';
import { ChunkStore } from './chunks.js';
import { Refusal } from './errors.js';
import { writeJson } from './files.js';
import { Ledger } from './ledger.js';
import { slice } from './slicer.js';
import { FORMAT, upgrade } from './upgrades.js';

/** A vault that is open: its folder, the day of today, and the parts that keep the sound, the numbers and the names. */
export class Vault {
  constructor(folder, day) {
    this.folder = folder;
    this.day = day;
    this.chunks = new ChunkStore(folder);
    this.catalogue = new Catalogue(folder);
    this.ledger = Ledger.of(folder);
  }

  static create(folder, day) {
    if (existsSync(join(folder, 'vault.json'))) throw new Refusal(`${folder} is a vault already`);
    writeJson(join(folder, 'vault.json'), { format: FORMAT, made: day });
    return new Vault(folder, day);
  }

  static open(folder, day) {
    if (!existsSync(join(folder, 'vault.json'))) throw new Refusal(`${folder} is no vault`);
    upgrade(folder, day);
    return new Vault(folder, day);
  }

  /** Puts a sound away and gives its chunks. What the vault has already isn't written again. It looks at the files for that,
   *  since the ledger also has the chunks that a recording lacks. */
  putAway(sound) {
    const chunks = slice(sound);
    for (const { name, bytes } of chunks) {
      if (!this.chunks.has(name)) this.chunks.write(name, bytes);
    }
    return chunks.map(({ name, size }) => ({ name, size }));
  }

  /** The sound of a list of chunks. */
  fetch(chunks) {
    const gone = chunks.find(({ name }) => !this.chunks.has(name));
    if (gone) throw new Refusal(`chunk ${gone.name.slice(0, 12)} is missing`);
    return Buffer.concat(chunks.map(({ name }) => this.chunks.read(name)));
  }
}
