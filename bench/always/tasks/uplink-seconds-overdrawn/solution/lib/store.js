import { randomUUID } from 'node:crypto';
import { linkSync, mkdirSync, readdirSync, readFileSync, unlinkSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { after } from './bookings.js';

const name = (number) => `${String(number).padStart(6, '0')}.json`;
const numberOf = (file) => (/^\d{6,}\.json$/.test(file) ? Number.parseInt(file, 10) : Number.NaN);

/** Does it, and says whether it went without this error. */
function unless(code, run) {
  try {
    run();
    return true;
  } catch (error) {
    if (error.code !== code) throw error;
    return false;
  }
}

function lives(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch (error) {
    return error.code !== 'ESRCH';
  }
}

let drafts = 0;

/**
 * A book in a folder. docs/files.md says what is in it, and why no two programs get into each other's way: every file appears under
 * its name as a whole and never changes, and whoever comes second to a name begins anew.
 */
export class Store {
  constructor(folder) {
    this.entries = join(folder, 'entries');
    this.summaries = join(folder, 'summaries');
    this.drafts = join(folder, 'drafts');
    this.old = join(folder, 'summary.json');
    for (const one of [this.entries, this.summaries, this.drafts]) mkdirSync(one, { recursive: true });
  }

  /** Puts a new file there, complete from its first moment on. Returns false when the name is taken. */
  publish(path, content) {
    drafts += 1;
    const draft = join(this.drafts, `${process.pid}-${drafts}`);
    writeFileSync(draft, `${JSON.stringify(content)}\n`);
    try {
      return unless('EEXIST', () => linkSync(draft, path));
    } finally {
      unlinkSync(draft);
    }
  }

  /** The number of the last entry that is in a summary. */
  summed() {
    return readdirSync(this.summaries).map(numberOf).reduce((most, number) => (number > most ? number : most), 0);
  }

  /** The state in this summary. The one of older versions counts when there is no other. Undefined when it was tidied away. */
  summary(number) {
    for (const path of number ? [join(this.summaries, name(number))] : [this.old]) {
      let text;
      if (unless('ENOENT', () => { text = readFileSync(path, 'utf8'); })) return JSON.parse(text);
    }
    return number || this.summed() ? undefined : { through: 0, bookings: [] };
  }

  /** What the book has now: the bookings, and the number of the last entry. */
  read() {
    for (;;) {
      const state = this.attempt();
      if (state) return state;
    }
  }

  attempt() {
    const summed = this.summed();
    const state = this.summary(summed);
    if (!state) return undefined;
    let { through, bookings } = state;
    const numbers = readdirSync(this.entries).map(numberOf).filter((number) => number > through).sort((a, b) => a - b);
    const found = [];
    for (const number of numbers) {
      if (!unless('ENOENT', () => { found.push(JSON.parse(readFileSync(join(this.entries, name(number)), 'utf8'))); })) return undefined;
    }
    // Entries are only removed when a later summary has them. If there is none now, none of them was missing in the list.
    if (this.summed() !== summed) return undefined;
    for (const entry of found) bookings = after(bookings, entry);
    if (numbers.length) through = numbers.at(-1);
    return { through, bookings };
  }

  async bookings() {
    return this.read().bookings;
  }

  /** Lets `decide` look at the bookings, and writes down what it wants to change. Returns its answer. */
  async change(decide) {
    for (;;) {
      const { through, bookings } = this.read();
      const { entry, answer } = decide(bookings);
      if (!entry) return answer;
      const path = join(this.entries, name(through + 1));
      const id = randomUUID();
      if (this.publish(path, { ...entry, id })) {
        if (this.summed() <= through) return answer;
        // This number is in a summary by now. Either that has this very entry, or the name was only free because the one before with it
        // had been tidied away. Then this one came too late, and nobody will ever read it.
        if (this.read().bookings.some(({ ids }) => ids?.includes(id))) return answer;
        unless('ENOENT', () => unlinkSync(path));
      }
    }
  }

  async tidy() {
    const state = this.read();
    if (state.through) this.publish(join(this.summaries, name(state.through)), state);
    // From here on nobody needs what is in the latest summary, or in an older one.
    const summed = this.summed();
    const remove = (path) => unless('ENOENT', () => unlinkSync(path));
    for (const file of readdirSync(this.entries)) if (numberOf(file) <= summed) remove(join(this.entries, file));
    for (const file of readdirSync(this.summaries)) if (numberOf(file) < summed) remove(join(this.summaries, file));
    if (summed) remove(this.old);
    for (const file of readdirSync(this.drafts)) if (!lives(Number.parseInt(file, 10))) remove(join(this.drafts, file));
  }
}
