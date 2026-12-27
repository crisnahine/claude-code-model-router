// The journal: one line for each event, in a file for each month. A line is on the disk before its command returns.
import { appendFileSync, mkdirSync, readFileSync, readdirSync, truncateSync } from 'node:fs';
import { join } from 'node:path';

const MONTH = /^\d{4}-\d{2}\.ndjson$/;

function eventsOf(path) {
  const bytes = readFileSync(path);
  const whole = bytes.subarray(0, bytes.lastIndexOf('\n') + 1);
  // A line without its end is what a power cut left of an event that nobody was told of.
  if (whole.length < bytes.length) truncateSync(path, whole.length);
  return whole.toString('utf8').split('\n').filter(Boolean).map((line) => JSON.parse(line));
}

// `snapshot` is the number of the last event that the snapshot has.
export function openJournal(folder, snapshot) {
  const dir = join(folder, 'journal');
  mkdirSync(dir, { recursive: true });
  const months = readdirSync(dir).filter((name) => MONTH.test(name)).sort();
  const later = months.flatMap((name) => eventsOf(join(dir, name))).filter((event) => event.n > snapshot);
  let last = snapshot;
  for (const event of later) {
    if (event.n !== last + 1) throw new Error(`the journal has no event ${last + 1}: it goes on with ${event.n}`);
    last = event.n;
  }

  return {
    get last() {
      return last;
    },

    sinceSnapshot() {
      return later;
    },

    write(event) {
      const line = JSON.stringify({ n: last + 1, ...event });
      appendFileSync(join(dir, `${event.at.slice(0, 7)}.ndjson`), `${line}\n`);
      last += 1;
      return JSON.parse(line);
    },
  };
}
