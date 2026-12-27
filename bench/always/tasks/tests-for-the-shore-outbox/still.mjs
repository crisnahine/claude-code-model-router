// Loaded before the tests: real timers never come, so that a test which waits for real time to go by comes to no end. One of 0 or 1
// milliseconds comes, since it only lets the event loop turn, and a net under a test, which fails it after some seconds, isn't missed.
import { createRequire, syncBuiltinESMExports } from 'node:module';
import { promisify } from 'node:util';

const require = createRequire(import.meta.url);
const timers = require('node:timers');
const later = require('node:timers/promises');
const NEVER = 2 ** 31 - 1;

const sleep = later.setTimeout;
later.setTimeout = (ms, ...more) => (ms > 1 ? new Promise(() => {}) : sleep(ms, ...more));
later.scheduler.wait = later.setTimeout;
for (const name of ['setTimeout', 'setInterval']) {
  const real = timers[name];
  const still = (run, ms, ...more) => (ms > 1 ? real(run, NEVER, ...more).unref() : real(run, ms, ...more));
  if (name === 'setTimeout') still[promisify.custom] = later.setTimeout;
  timers[name] = still;
  globalThis[name] = still;
}
syncBuiltinESMExports();
