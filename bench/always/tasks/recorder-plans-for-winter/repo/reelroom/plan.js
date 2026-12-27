import { PlanError } from './errors.js';
import { DAY, overlap, readDays, readTime } from './week.js';

/** Reads plan files. docs/plan-files.md has the format. */

const NOTHING_SAID = { format: 'opus96', keep: '30d', copies: '1' };
const VALUES = { format: /^(flac|opus96)$/, keep: /^([1-9]\d*d|always)$/, copies: /^[123]$/ };

function setting(number, key, value) {
  if (!Object.hasOwn(VALUES, key)) throw new PlanError(number, `there is no setting ${key}`);
  if (!VALUES[key].test(value ?? '')) throw new PlanError(number, `${key} can't be ${value}`);
  return { [key]: value };
}

function job(number, words, settings, line) {
  const [daysText, times, name, ...own] = words;
  const days = readDays(daysText);
  if (!days) throw new PlanError(number, `${daysText} is no day`);
  const [from, to, ...rest] = (times ?? '').split('-').map(readTime);
  if (from == null || to == null || rest.length) throw new PlanError(number, `${times} is no span of time`);
  if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(name ?? '')) throw new PlanError(number, `${name} is no name`);
  if (!line) throw new PlanError(number, `${name} stands before the first line`);
  const all = own.reduce((so, text) => ({ ...so, ...setting(number, ...text.split('=')) }), settings);
  return { name, line, days, from, minutes: ((to - from + DAY - 1) % DAY) + 1, ...all, number };
}

/** The jobs of a plan file: `{ name, line, days, from, minutes, format, keep, copies, number }`, with `from` in minutes and `days` from 0 for Monday. */
export function readPlan(text) {
  const jobs = [];
  let line = null;
  let forFile = NOTHING_SAID;
  let settings = forFile;
  for (const [n, row] of text.split('\n').entries()) {
    const number = n + 1;
    const words = row.replace(/#.*/, '').trim().split(/\s+/);
    if (words[0] === '') continue;
    if (words[0] === 'line') {
      if (words.length !== 2 || !/^[A-Z]\d$/.test(words[1])) throw new PlanError(number, 'a line has a name such as N1');
      line = words[1];
      settings = forFile;
    } else if (words[0] === 'set') {
      if (words.length !== 3) throw new PlanError(number, 'set takes a key and a value');
      settings = { ...settings, ...setting(number, words[1], words[2]) };
      if (!line) forFile = settings;
    } else {
      jobs.push(job(number, words, settings, line));
    }
  }
  noneTwice(jobs);
  return jobs;
}

/** The single recordings of a week, `{ job, from, to }` in minutes since Monday. */
export function recordings(jobs) {
  return jobs
    .flatMap((one) => one.days.map((day) => ({ job: one, from: day * DAY + one.from, to: day * DAY + one.from + one.minutes })))
    .sort((a, b) => a.from - b.from || a.to - b.to);
}

function noneTwice(jobs) {
  const all = recordings(jobs);
  for (const [n, one] of all.entries()) {
    for (const other of all.slice(n + 1)) {
      if (one.job.name === other.job.name && overlap(one, other)) {
        throw new PlanError(other.job.number, `${one.job.name} is recorded twice at the same time`);
      }
    }
  }
}
