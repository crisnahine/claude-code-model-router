// One program that runs commands of uplink, as check.py tells it to. It counts what the work does with files, and can stand still
// or end itself just before any of these things. check.py starts several of them.
//
//   node drive.mjs REPOSITORY ORDERS ANSWERS, with the numbers of two pipes that it was given
//
// An order:  {"argv": [...], "still": 7, "kill": null, "ahead": 7200}
// Answers:   {"still": "linkSync"}     before the 7th thing with files; an empty line lets it go on
//            {"waits": true}           when the work waits for somebody, for the second time and after every hundredth; an empty line lets it go on
//            {"silent": true}          when a call to a database takes long, once in each call; it goes on by itself
//            {"done": [code, lines]}   at the end of the command
import { createRequire, syncBuiltinESMExports } from 'node:module';
import { pathToFileURL } from 'node:url';

const require = createRequire(import.meta.url);
const fs = require('node:fs');
const timers = require('node:timers');
const later = require('node:timers/promises');
const { Worker } = require('node:worker_threads');
const real = { readSync: fs.readSync, writeSync: fs.writeSync, setTimeout, wait: Atomics.wait, Date };

const [ORDERS, ANSWERS] = process.argv.slice(3).map(Number);
let order = {};
let count = 0;
let naps = 0;
let skew = 0; // how far this program's clock is ahead
let deep = 0;
const letters = Buffer.alloc(65536);
let rest = '';

function hear() {
  while (!rest.includes('\n')) {
    const size = real.readSync(ORDERS, letters);
    if (!size) process.exit(0);
    rest += letters.toString('utf8', 0, size);
  }
  const end = rest.indexOf('\n');
  const line = rest.slice(0, end);
  rest = rest.slice(end + 1);
  return line;
}

const tell = (what) => real.writeSync(ANSWERS, `${JSON.stringify(what)}\n`);

/** Called before each thing that the work does with files. */
function step(name) {
  if (deep || !order.argv) return;
  count += 1;
  if (count === order.kill) process.kill(process.pid, 'SIGKILL');
  if (count === order.still) {
    tell({ still: name });
    hear();
  }
}

/** Called when the work waits for a while. From the third time on it takes its clock 40 seconds at least, so that a hundred are an hour. */
function nap(time) {
  naps += 1;
  if (naps === 2 || naps % 100 === 0) {
    tell({ waits: true });
    hear();
  }
  return naps > 2 ? Math.max(time, 40_000) : time;
}

// Files. Writing a file as a whole is two things: it's made or emptied, and then it's written.
const data = (options, usual) => (typeof options === 'object' && options ? { flag: usual, mode: 0o666, ...options } : { flag: usual, mode: 0o666, encoding: options });

function inside(run) {
  deep += 1;
  try {
    return run();
  } finally {
    deep -= 1;
  }
}

const kept = { ...fs };
for (const [name, usual] of [['writeFileSync', 'w'], ['appendFileSync', 'a']]) {
  fs[name] = (path, content, options) => {
    if (typeof path === 'number') {
      step(name);
      return inside(() => kept[name](path, content, options));
    }
    const { flag, mode, encoding } = data(options, usual);
    step(`${name}: open`);
    const file = inside(() => kept.openSync(path, flag, mode));
    try {
      step(`${name}: write`);
      inside(() => kept.writeFileSync(file, content, encoding));
      if (options?.flush) inside(() => kept.fsyncSync(file));
    } finally {
      inside(() => kept.closeSync(file));
    }
  };
}
for (const name of ['openSync', 'closeSync', 'readSync', 'writeSync', 'writevSync', 'readvSync', 'readFileSync', 'readdirSync', 'opendirSync', 'statSync', 'lstatSync',
  'fstatSync', 'existsSync', 'accessSync', 'renameSync', 'linkSync', 'unlinkSync', 'rmSync', 'rmdirSync', 'mkdirSync', 'mkdtempSync', 'copyFileSync', 'cpSync',
  'truncateSync', 'ftruncateSync', 'utimesSync', 'futimesSync', 'symlinkSync', 'readlinkSync', 'realpathSync', 'chmodSync']) {
  fs[name] = (...args) => {
    step(name);
    return inside(() => kept[name](...args));
  };
}
fs.realpathSync.native = kept.realpathSync.native;

const promised = { ...kept.promises };
const handles = new WeakSet();
/** A handle that counts what is done with it. */
function counted(handle) {
  if (!handles.has(handle)) {
    handles.add(handle);
    for (const name of ['read', 'write', 'writev', 'readFile', 'writeFile', 'appendFile', 'stat', 'truncate', 'close']) {
      const own = handle[name].bind(handle);
      handle[name] = async (...args) => {
        step(`handle.${name}`);
        return own(...args);
      };
    }
  }
  return handle;
}
for (const [name, usual] of [['writeFile', 'w'], ['appendFile', 'a']]) {
  fs.promises[name] = async (path, content, options) => {
    if (typeof path === 'object' && 'fd' in path) return path[name](content, options);
    const { flag, mode, encoding } = data(options, usual);
    step(`${name}: open`);
    const file = await promised.open(path, flag, mode);
    try {
      step(`${name}: write`);
      await file.writeFile(content, encoding);
    } finally {
      await file.close();
    }
  };
}
for (const name of ['access', 'readFile', 'readdir', 'opendir', 'stat', 'lstat', 'rename', 'link', 'unlink', 'rm', 'rmdir', 'mkdir', 'mkdtemp', 'copyFile', 'cp', 'truncate',
  'utimes', 'symlink', 'readlink', 'realpath', 'chmod', 'open']) {
  fs.promises[name] = async (...args) => {
    step(name);
    const found = await promised[name](...args);
    return name === 'open' ? counted(found) : found;
  };
}
// With a callback: by way of the promises, or as they were for what goes by numbers of open files.
for (const name of ['access', 'readFile', 'writeFile', 'appendFile', 'readdir', 'stat', 'lstat', 'rename', 'link', 'unlink', 'rm', 'rmdir', 'mkdir', 'mkdtemp', 'copyFile', 'cp', 'truncate']) {
  fs[name] = (...args) => {
    const back = args.pop();
    if (typeof args[0] === 'number') {
      step(name);
      return kept[name](...args, back);
    }
    return fs.promises[name](...args).then((found) => process.nextTick(back, null, found), (error) => process.nextTick(back, error));
  };
}
for (const name of ['open', 'close', 'read', 'write', 'writev', 'fstat', 'ftruncate']) {
  fs[name] = (...args) => {
    step(name);
    return kept[name](...args);
  };
}

// A database counts as well. It waits for other programs inside of a call, where nothing here can see it, so a second thread says
// when a call takes long. `call` is 4 times the number of calls so far, and + 1 in a call, + 2 while the other thread says it, + 3 after that.
const call = new Int32Array(new SharedArrayBuffer(4));
const WATCH = `
const { writeSync } = require('node:fs');
const { workerData: { call, to } } = require('node:worker_threads');
for (;;) {
  const now = Atomics.load(call, 0);
  if (now % 4 !== 1) Atomics.wait(call, 0, now);
  else if (Atomics.wait(call, 0, now, 60) === 'timed-out' && Atomics.compareExchange(call, 0, now, now + 1) === now) {
    writeSync(to, '{"silent":true}\\n');
    Atomics.store(call, 0, now + 2);
    Atomics.notify(call, 0);
  }
}`;
let watcher;
function watched(run) {
  if (!order.argv) return run();
  if (!watcher) {
    watcher = new Worker(WATCH, { eval: true, workerData: { call, to: ANSWERS } });
    watcher.unref();
  }
  Atomics.add(call, 0, 1);
  Atomics.notify(call, 0);
  try {
    return run();
  } finally {
    for (;;) {
      const now = Atomics.load(call, 0);
      if (now % 4 === 2) real.wait(call, 0, now);
      else if (Atomics.compareExchange(call, 0, now, now - (now % 4) + 4) === now) break;
    }
  }
}
const { DatabaseSync, StatementSync } = require('node:sqlite');
for (const [type, names] of [[DatabaseSync, ['open', 'exec', 'prepare', 'close']], [StatementSync, ['run', 'get', 'all', 'iterate']]]) {
  for (const name of names) {
    const own = type.prototype[name];
    type.prototype[name] = function counted(...args) {
      step(`sqlite ${name}`);
      return watched(() => own.apply(this, args));
    };
  }
}

// Waiting. Short waits are over at once, while the clock goes on as if they had lasted.
Atomics.wait = (array, index, value, time = Infinity) => {
  if (!order.argv || time === Infinity) return real.wait(array, index, value, time);
  skew += nap(time);
  return real.wait(array, index, value, 0);
};
function napping(run, time = 0, ...args) {
  if (!order.argv || !(time > 0 && time <= 1000)) return real.setTimeout(run, time, ...args);
  const long = nap(time);
  return real.setTimeout((...more) => {
    skew += long;
    run(...more);
  }, 0, ...args);
}
globalThis.setTimeout = napping;
timers.setTimeout = napping;
const pause = (time, value) => new Promise((done) => { napping(done, time, value); });
later.setTimeout = pause;
later.scheduler.wait = pause;
class Shifted extends Date {
  constructor(...args) {
    super(...(args.length ? args : [Shifted.now()]));
  }

  static now() {
    return real.Date.now() + Math.round(skew);
  }
}
globalThis.Date = Shifted;
syncBuiltinESMExports();

let main;
try {
  ({ main } = await import(pathToFileURL(`${process.argv[2]}/lib/cli.js`)));
  tell({ ready: true });
} catch (error) {
  tell({ broken: String(error?.stack ?? error).slice(0, 300) });
  process.exit(0);
}
process.on('uncaughtException', (error) => {
  tell({ done: [`uncaught ${error}`.slice(0, 200), []] });
  process.exit(0);
});
process.on('unhandledRejection', (error) => {
  throw error;
});
for (;;) {
  const next = JSON.parse(hear());
  [order, count, naps, skew] = [next, 0, 0, (next.ahead ?? 0) * 1000];
  const lines = [];
  const add = (line) => lines.push(String(line));
  let code;
  try {
    code = await main(next.argv, { out: add, err: add });
  } catch (error) {
    code = `${error?.name}: ${error?.message}`.slice(0, 200);
  }
  order = {};
  tell({ done: [code, lines, count] });
}
