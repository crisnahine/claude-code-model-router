// Plays scenarios on the dispatcher of a program and writes down what can be seen after each step.
//   node drive.mjs <root of the program>  with JSON on stdin: [{ lines, steps }]
// The link answers only when a step says so, and time passes only when a step says so.
import { getEventListeners } from 'node:events';
import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const root = resolve(process.argv[2]);
const { createDispatcher } = await import(pathToFileURL(join(root, 'src/dispatcher.js')).href);

const turn = setImmediate;
async function quiet() {
  for (let i = 0; i < 6; i++) await new Promise((done) => turn(done));
}

let stray = [];
process.on('unhandledRejection', (error) => stray.push(`nobody handles the error ${String(error?.message ?? error)}`));
process.on('uncaughtException', (error) => stray.push(`it throws ${String(error?.message ?? error)}`));

class Clock {
  time = 0;
  timers = new Set();

  // Like the clock in src/, it can be called without its object.
  after = (ms, fn) => {
    const timer = { at: this.time + ms, fn };
    this.timers.add(timer);
    return () => this.timers.delete(timer);
  };

  async pass(ms) {
    const end = this.time + ms;
    for (;;) {
      let next = null;
      for (const one of this.timers) if (one.at <= end && (next === null || one.at < next.at)) next = one;
      if (next === null) break;
      this.timers.delete(next);
      this.time = next.at;
      next.fn();
      await quiet();
    }
    this.time = end;
  }
}

function error(code, text) {
  return Object.assign(new Error(text), { code });
}

async function play({ lines, steps }) {
  stray = [];
  const clock = new Clock();
  const line = new Set(); // what is on the line
  const count = new Map(); // how many commands each station has had
  const soon = new Map(); // stations whose next command settles by itself
  const givers = new Map();
  let news = null;

  const link = {
    send(station, command, { signal } = {}) {
      const nth = (count.get(station) ?? 0) + 1;
      count.set(station, nth);
      const tag = `${station}#${nth}`;
      news.sent.push(`${station} ${JSON.stringify(command)}`);
      if ([...line].some((one) => one.station === station)) news.fault ??= `station ${station} gets ${JSON.stringify(command)} while another command is on the line`;
      if (line.size >= lines) news.fault ??= `${line.size + 1} commands are on the line at once, and there are ${lines} lines`;
      const how = soon.get(station);
      soon.delete(station);
      if (how === 'throw') throw error('STATION', tag);
      if (how === 'throw busy') throw error('BUSY', tag);
      const one = { station, tag, signal };
      line.add(one);
      return new Promise((res, rej) => {
        one.settle = (kind) => {
          line.delete(one);
          if (kind === 'ok') res({ answer: tag });
          else rej(error(kind === 'busy' ? 'BUSY' : 'STATION', tag));
        };
        if (how) one.settle(how);
      });
    },
  };
  const docks = createDispatcher({ link, clock, lines });
  const giver = (name) => {
    if (!givers.has(name)) givers.set(name, new AbortController());
    return givers.get(name);
  };

  async function act([what, ...rest]) {
    if (what === 'ask') {
      const [id, station, command, name] = rest;
      const signal = name === null ? undefined : giver(name).signal;
      const settled = (text) => { news.settled[id] = id in news.settled ? 'more than one thing' : text; };
      let asked;
      try {
        asked = docks.ask(station, command, signal ? { signal } : undefined);
      } catch (thrown) {
        asked = Promise.reject(thrown);
      }
      Promise.resolve(asked).then(
        (value) => settled(`ok ${value?.answer}`),
        (thrown) => {
          if (signal?.aborted && thrown === signal.reason) settled('gave up');
          else if (thrown?.name === 'DockTimeout' || thrown?.name === 'DispatcherClosed') settled(thrown.name);
          else settled(`${thrown?.code ?? 'error'} ${thrown?.message ?? thrown}`);
        },
      );
    } else if (what === 'settle') {
      const one = [...line].find((held) => held.station === rest[0]);
      if (one) one.settle(rest[1]);
      else news.fault ??= `nothing is on the line for station ${rest[0]}`;
    } else if (what === 'soon') {
      soon.set(rest[0], rest[1]);
    } else if (what === 'abort') {
      giver(rest[0]).abort(new Error(`${rest[0]} gives up`));
    } else if (what === 'wait') {
      await clock.pass(rest[0]);
    } else if (what === 'close') {
      const here = news;
      const nth = (here.closing = (here.closing ?? 0) + 1);
      Promise.resolve(docks.close()).then(() => { closed.add(`${here.step}.${nth}`); }, () => { news.fault ??= 'close() rejects'; });
      asks.push(`${here.step}.${nth}`);
    }
  }

  const closed = new Set();
  const asks = [];
  const seen = [];
  for (const [n, step] of steps.entries()) {
    news = { step: n, sent: [], settled: {} };
    // What happens "together" happens before anything else can run.
    if (step[0] === 'together') await Promise.all(step[1].map(act));
    else await act(step);
    await quiet();
    if (stray.length) news.fault ??= stray[0];
    seen.push({
      ...news,
      sent: news.sent.sort(),
      stopped: [...line].filter((one) => one.signal?.aborted).map((one) => one.station).sort((a, b) => a - b),
      listeners: Object.fromEntries([...givers].map(([name, one]) => [name, getEventListeners(one.signal, 'abort').length])),
      timers: clock.timers.size,
      open: asks.length - closed.size,
    });
    if (news.fault) break;
  }
  return seen;
}

const played = [];
for (const scenario of JSON.parse(readFileSync(0, 'utf8'))) {
  try {
    played.push(await play(scenario));
  } catch (thrown) {
    played.push([{ fault: `it breaks: ${String(thrown?.message ?? thrown)}` }]);
  }
}
process.stdout.write(`\n${JSON.stringify(played)}\n`, () => process.exit(0));
