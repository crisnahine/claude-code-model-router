import { recordings } from './plan.js';
import { DAY, DAYS, writeTime } from './week.js';

/** One text for each recording of the week, in the order in which they begin. */
export function week(jobs) {
  return recordings(jobs).map(({ job, from, to }) => [
    `${DAYS[Math.floor(from / DAY)]} ${writeTime(from)}-${writeTime(to)}`,
    job.line,
    job.name.padEnd(20),
    `${job.format}, ${job.keep === 'always' ? 'kept for ever' : `kept ${job.keep.slice(0, -1)} days`}, ${job.copies === '1' ? '1 copy' : `${job.copies} copies`}`,
  ].join('  '));
}
