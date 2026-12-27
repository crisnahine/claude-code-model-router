import { parseArgs } from 'node:util';
import { ask, cancel, dayOf, sent } from './bookings.js';
import { UplinkError } from './errors.js';
import { Store } from './store.js';

const LIMIT = 600;

function count(text, least) {
  if (!/^\d+$/.test(text) || Number(text) < least) throw new UplinkError(`${text} is no number from ${least} up`);
  return Number(text);
}

function day(text) {
  const date = new Date(`${text}T00:00:00Z`);
  if (!/^\d{4}-\d\d-\d\d$/.test(text) || Number.isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== text) {
    throw new UplinkError(`${text} is no day, it has to look like 2026-12-03`);
  }
  return text;
}

const COMMANDS = {
  ask: [3, async (store, [mission, on, seconds], { ref }) => {
    if (!/^[a-z][a-z0-9-]*$/.test(mission)) throw new UplinkError(`${mission} is no name of a mission`);
    const asked = { mission, day: day(on), seconds: count(seconds, 1), ...(ref !== undefined && { ref }) };
    return [String(await store.change((bookings) => ask(bookings, asked, LIMIT)))];
  }],
  sent: [2, async (store, [number, seconds]) => {
    const [booking, lasted] = [count(number, 1), count(seconds, 0)];
    await store.change((bookings) => sent(bookings, booking, lasted));
    return [`${booking} sent, ${lasted} s`];
  }],
  cancel: [1, async (store, [number]) => {
    const booking = count(number, 1);
    await store.change((bookings) => cancel(bookings, booking));
    return [`${booking} cancelled`];
  }],
  day: [1, async (store, [on]) => {
    const { bookings, sum } = dayOf(await store.bookings(), day(on));
    return [...bookings.map(({ number, mission, seconds, state }) => `${number} ${mission} ${seconds} s ${state}`), `${sum} s of ${LIMIT} s`];
  }],
  tidy: [0, async (store) => {
    await store.tidy();
    return ['tidy'];
  }],
};

/** Runs one command. `out` and `err` get the lines. The exit code comes back. */
export async function main(argv, { out = (line) => console.log(line), err = (line) => console.error(line) } = {}) {
  try {
    let read;
    try {
      read = parseArgs({ args: argv, allowPositionals: true, options: { book: { type: 'string', default: 'book' }, ref: { type: 'string' } } });
    } catch (error) {
      throw new UplinkError(error.message);
    }
    const [name, ...words] = read.positionals;
    if (!Object.hasOwn(COMMANDS, name ?? '')) throw new UplinkError(`the commands are ${Object.keys(COMMANDS).join(', ')}`);
    const [takes, run] = COMMANDS[name];
    if (words.length !== takes) throw new UplinkError(`${name} takes ${takes} words, not ${words.length}`);
    for (const line of await run(new Store(read.values.book), words, read.values)) out(line);
    return 0;
  } catch (error) {
    if (!(error instanceof UplinkError)) throw error;
    err(`uplink: ${error.message}`);
    return error.code;
  }
}
