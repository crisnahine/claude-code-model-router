import { existsSync, mkdirSync, readdirSync, readFileSync, unlinkSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { after } from './bookings.js';

const name = (number) => `${String(number).padStart(6, '0')}.json`;

/** A book in a folder. docs/files.md says what is in it. */
export class Store {
  constructor(folder) {
    this.entries = join(folder, 'entries');
    this.summary = join(folder, 'summary.json');
  }

  /** What the book has now: the bookings, and the number of the last entry. */
  read() {
    mkdirSync(this.entries, { recursive: true });
    let { through, bookings } = existsSync(this.summary) ? JSON.parse(readFileSync(this.summary, 'utf8')) : { through: 0, bookings: [] };
    const numbers = readdirSync(this.entries).map((file) => Number.parseInt(file, 10)).filter((number) => number > through).sort((a, b) => a - b);
    for (const number of numbers) {
      bookings = after(bookings, JSON.parse(readFileSync(join(this.entries, name(number)), 'utf8')));
      through = number;
    }
    return { through, bookings };
  }

  async bookings() {
    return this.read().bookings;
  }

  /** Lets `decide` look at the bookings, and writes down what it wants to change. Returns its answer. */
  async change(decide) {
    const { through, bookings } = this.read();
    const { entry, answer } = decide(bookings);
    if (entry) writeFileSync(join(this.entries, name(through + 1)), `${JSON.stringify(entry)}\n`);
    return answer;
  }

  async tidy() {
    const state = this.read();
    writeFileSync(this.summary, `${JSON.stringify(state, null, 2)}\n`);
    for (const file of readdirSync(this.entries)) {
      if (Number.parseInt(file, 10) <= state.through) unlinkSync(join(this.entries, file));
    }
  }
}
