import { readFile, rename, writeFile } from "node:fs/promises";
import { migrate } from "./migrations.js";

/**
 * All records, by collection and id, in one JSON file. What comes out is a copy, so a change counts from `put` on. The
 * methods are async because a database is to take over one day.
 */
export class Store {
  #data;
  #path;

  constructor(data = {}, path = null) {
    this.#data = migrate(data);
    this.#path = path;
  }

  static async open(path) {
    return new Store(JSON.parse(await readFile(path, "utf8")), path);
  }

  async get(collection, id) {
    return structuredClone(this.#data[collection]?.[id]);
  }

  async all(collection) {
    return Object.values(structuredClone(this.#data[collection] ?? {}));
  }

  async put(collection, record) {
    this.#data[collection] ??= {};
    this.#data[collection][record.id] = structuredClone(record);
    await this.#save();
  }

  /** The next free number for a record, such as "O-1042". Numbers aren't used twice. */
  async nextId(prefix) {
    this.#data.counters ??= {};
    const number = (this.#data.counters[prefix] ?? 1000) + 1;
    this.#data.counters[prefix] = number;
    await this.#save();
    return `${prefix}-${number}`;
  }

  async #save() {
    if (this.#path === null) return;
    await writeFile(`${this.#path}.new`, JSON.stringify(this.#data));
    await rename(`${this.#path}.new`, this.#path);
  }
}
