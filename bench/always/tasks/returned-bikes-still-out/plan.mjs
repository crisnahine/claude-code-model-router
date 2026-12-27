// Makes the runs of the check, with the answers they need. The book of repo/ is right for as long as nobody closes it, so
// each run is lived here in one go, on a folder without a snapshot, and every closing is only written down.
//   node plan.mjs <root of the program>  with JSON on stdin: { stories: true, weeks: [seed, …] } for new shops, or
//   { from: [{ folder, seed, day }] } to go on in a folder: a copy of it that has only its journal.
import { cpSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const { openShop } = await import(pathToFileURL(join(resolve(process.argv[2]), 'src/shop.js')).href);
const DAY = 86_400_000;

class Run {
  constructor(name, folder) {
    this.name = name;
    this.folder = folder ?? null;
    this.steps = [];
    this.want = [];
    this.own = mkdtempSync(join(tmpdir(), 'plan-'));
    if (folder) {
      cpSync(folder, this.own, { recursive: true });
      rmSync(join(this.own, 'snapshot.json'), { force: true });
    }
    this.time = new Date(0);
    this.shop = null;
  }

  at(text) {
    this.time = new Date(text);
    this.steps.push(['at', this.time.toISOString()]);
    this.shop ??= openShop(this.own, { now: () => new Date(this.time) });
    if (this.steps.length === 1) this.steps.push(['open']);
    return this;
  }

  note(what, name, args) {
    this.steps.push([what, name, args]);
    let entry;
    try {
      entry = { value: this.shop[name](...structuredClone(args)) };
    } catch (error) {
      if (error.name !== 'Refused') throw error;
      entry = { refused: error.message };
    }
    this.want.push(JSON.parse(JSON.stringify(entry)));
    return entry.value;
  }

  do(name, ...args) { return this.note('do', name, args); }
  ask(name, ...args) { return this.note('ask', name, args); }

  night(text, { cut = false, away = false } = {}) {
    this.steps.push([cut ? 'cut' : 'close']);
    if (away && !cut) this.steps.push(['months away', this.time.toISOString().slice(0, 7)]);
    this.at(text);
    this.steps.push(['open']);
    return this;
  }

  all(customers) {
    for (const name of ['rack', 'out', 'extras', 'workshop', 'waiting']) this.ask(name);
    for (let n = 1; n <= customers; n++) this.ask('customer', n);
    return this;
  }

  done() {
    rmSync(this.own, { recursive: true, force: true });
    return { name: this.name, folder: this.folder, steps: this.steps, want: this.want };
  }
}

const only = (bike, ...extras) => [{ bike, extras }];

function shopWith(name) {
  const run = new Run(name).at('2026-08-24T07:00:00Z');
  for (const rate of [['town', 1200, 300], ['e-bike', 3200, 800]]) run.do('setRate', ...rate);
  for (const id of ['T-01', 'T-02', 'T-03']) run.do('buyBike', id, 'town', 'M');
  for (const id of ['E-01', 'E-02']) run.do('buyBike', id, 'e-bike', 'L');
  run.do('buyExtra', 'child-seat', 'Child seat', 4);
  run.do('buyExtra', 'lock', 'Lock', 9);
  for (const [who, phone] of [['Runa Hale', '555 0201'], ['Joost Ambry', '555 0202'], ['Cleo Farrant', '555 0203']]) run.do('addCustomer', who, phone);
  return run;
}

// One story for each thing that a night can spoil.
const stories = {
  'a bike that is out for a night and comes back'(run) {
    run.do('lend', 1, only('T-01'), '2026-08-25T16:00:00Z');
    run.night('2026-08-25T07:00:00Z').at('2026-08-25T12:00:00Z');
    run.do('giveBack', 1, 'T-01', 42);
    run.ask('bike', 'T-01');
    run.ask('rack', 'town');
    run.do('lend', 2, only('T-01'), '2026-08-25T16:00:00Z');
  },
  'extras that are out for a night'(run) {
    run.do('lend', 1, [{ bike: 'T-01', extras: ['child-seat', 'lock'] }, { bike: 'T-02', extras: ['child-seat', 'lock', 'lock'] }], '2026-08-25T16:00:00Z');
    run.night('2026-08-25T07:00:00Z');
    run.do('giveBack', 1, 'T-01', 42);
    run.do('giveBack', 1, 'T-02', 42);
    run.ask('extras');
  },
  'what a customer owes after a hire over a night'(run) {
    run.do('lend', 1, only('E-01'), '2026-08-26T16:00:00Z');
    run.do('pay', 1, 3200);
    run.night('2026-08-25T07:00:00Z').night('2026-08-26T07:00:00Z');
    run.do('giveBack', 1, 'E-01', 42);
    run.ask('customer', 1);
    run.ask('hire', 1);
  },
  'a job that takes until the next day'(run) {
    run.do('openJob', 'T-03', 'gears');
    run.do('giveBack', run.do('lend', 1, only('E-01'), null), 'E-01', 801);
    run.night('2026-08-25T07:00:00Z');
    run.ask('workshop');
    run.do('finishJob', 1);
    run.do('finishJob', 2);
    run.ask('bike', 'T-03');
    run.ask('bike', 'E-01');
    run.ask('workshop');
  },
  'a hire without an end, over a night'(run) {
    run.do('lend', 2, only('T-02'), null);
    run.do('lend', 2, only('T-03'), '2026-08-24T16:00:00Z');
    run.do('extend', 2, null);
    run.night('2026-08-25T07:00:00Z');
    run.ask('out');
    run.ask('hire', 1);
    run.night('2026-08-29T07:00:00Z');
    run.do('giveBack', 1, 'T-02', 200);
    run.ask('customer', 2);
    run.do('extend', 2, '2026-08-30T16:00:00Z');
    run.ask('out');
  },
  'a new rate while a bike is out for a night'(run) {
    run.do('lend', 1, only('E-01'), '2026-08-26T16:00:00Z');
    run.do('setRate', 'e-bike', 3600, 900);
    run.do('lend', 2, only('E-02'), '2026-08-26T16:00:00Z');
    run.night('2026-08-25T07:00:00Z');
    run.do('setRate', 'e-bike', 4000, 1000);
    run.night('2026-08-26T07:00:00Z');
    run.ask('hire', 1);
    run.ask('hire', 2);
    run.do('giveBack', 1, 'E-01', 20);
    run.do('giveBack', 2, 'E-02', 20);
    run.ask('customer', 1);
    run.ask('customer', 2);
    run.do('lend', 3, only('E-02'), '2026-08-26T16:00:00Z');
    run.ask('hire', 3);
  },
  'a new phone while a bike is out'(run) {
    run.do('lend', 1, only('E-01'), '2026-08-26T16:00:00Z');
    run.night('2026-08-25T07:00:00Z');
    run.do('changeCustomer', 1, { phone: '555 0299' });
    run.ask('out');
    run.night('2026-08-26T07:00:00Z');
    run.ask('out');
  },
  'a new phone while somebody waits'(run) {
    run.do('wait', 3, 'e-bike', 'L');
    run.do('wait', 2, 'town', 'M');
    run.night('2026-08-25T07:00:00Z');
    run.do('changeCustomer', 3, { name: 'Cleo Farrant-Oakes', phone: '555 0298' });
    run.ask('waiting');
    run.do('stopWaiting', 1);
    run.do('wait', 3, 'town', 'M');
    run.ask('waiting');
  },
  'a swap on the day after'(run) {
    run.do('lend', 1, only('T-01', 'child-seat'), '2026-08-26T16:00:00Z');
    run.night('2026-08-25T07:00:00Z');
    run.do('swap', 1, 'T-01', 'T-02', 11, 'flat tyre');
    run.ask('bike', 'T-01');
    run.ask('bike', 'T-02');
    run.night('2026-08-26T07:00:00Z');
    run.do('finishJob', 1);
    run.do('giveBack', 1, 'T-02', 30);
    run.ask('hire', 1);
    run.all(3);
  },
  'a power cut on the day after'(run) {
    run.do('lend', 1, only('T-01', 'lock'), '2026-08-25T16:00:00Z');
    run.night('2026-08-25T07:00:00Z');
    run.do('giveBack', 1, 'T-01', 11, 'flat tyre');
    run.do('lend', 2, only('T-02', 'lock'), null);
    run.night('2026-08-25T10:00:00Z', { cut: true });
    run.all(3);
    run.do('finishJob', 1);
    run.do('giveBack', 2, 'T-02', 5);
    run.night('2026-08-25T11:00:00Z', { cut: true }).all(3);
  },
  'the journal of the old months is moved away'(run) {
    run.do('lend', 1, only('T-01', 'lock'), '2026-09-02T16:00:00Z');
    run.do('lend', 2, only('T-02'), null);
    run.night('2026-09-01T07:00:00Z');
    run.do('giveBack', 1, 'T-01', 11);
    run.night('2026-09-02T07:00:00Z', { away: true });
    run.all(3);
    run.do('lend', 3, only('T-01'), '2026-10-02T16:00:00Z');
    run.at('2026-10-01T17:00:00Z').night('2026-10-02T07:00:00Z', { away: true });
    run.do('giveBack', 2, 'T-02', 300);
    run.do('giveBack', 3, 'T-01', 300);
    run.all(3);
  },
};

function numbers(seed) {
  let a = Math.imul(seed + 1, 0x9e3779b1) | 0;
  const random = () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const upTo = (n) => Math.floor(random() * n);
  return { chance: (p) => random() < p, upTo, pick: (list) => list[upTo(list.length)] };
}

// Days of hire, whatever comes: `begin` is the first morning.
function weeks(run, seed, begin, days, isNew) {
  const { chance, upTo, pick } = numbers(seed);
  const at = (day, minute) => new Date(Date.parse(begin) + day * DAY + minute * 60_000).toISOString();
  run.at(at(0, 0));
  if (isNew) {
    for (const rate of [['town', 1200, 300], ['e-bike', 3200, 800], ['cargo', 4500, 1000]]) run.do('setRate', ...rate);
    for (const [letter, kind, count] of [['T', 'town', 7], ['E', 'e-bike', 5], ['C', 'cargo', 2]]) {
      for (let i = 1; i <= count; i++) run.do('buyBike', `${letter}-0${i}`, kind, i % 2 ? 'M' : 'L');
    }
    run.do('buyExtra', 'child-seat', 'Child seat', 3);
    run.do('buyExtra', 'lock', 'Lock', 8);
    for (let i = 1; i <= 5; i++) run.do('addCustomer', `Customer ${seed}-${i}`, `555 1${seed}${i}`);
  }
  let customers = 1;
  while (run.shop.customer !== undefined) {
    try {
      run.shop.customer(customers + 1);
    } catch {
      break;
    }
    customers += 1;
  }
  const kinds = ['town', 'e-bike', 'cargo'];
  const till = (day) => (chance(0.15) ? null : at(day + (chance(0.5) ? 0 : 1 + upTo(3)), 540));
  const acts = [
    [7, (day) => {
      const rack = run.shop.rack();
      if (!rack.length) return;
      const bikes = [...new Set([pick(rack).bike, ...(chance(0.4) ? [pick(rack).bike] : [])])];
      const free = Object.fromEntries(run.shop.extras().map((one) => [one.extra, one.free]));
      const items = bikes.map((bike) => ({ bike, extras: ['child-seat', 'child-seat', 'lock'].filter((extra) => chance(0.3) && free[extra]-- > 0) }));
      run.do('lend', 1 + upTo(customers), items, till(day));
    }],
    [7, () => {
      const out = run.shop.out();
      if (!out.length) return;
      const { hire, bike } = pick(out);
      run.do('giveBack', hire, bike, chance(0.1) ? 400 + upTo(500) : 3 + upTo(60), chance(0.15) ? 'flat tyre' : null);
      if (chance(0.5)) run.ask('hire', hire);
    }],
    [1, () => {
      const out = run.shop.out();
      const rack = run.shop.rack();
      if (!out.length || !rack.length) return;
      const { hire, bike } = pick(out);
      run.do('swap', chance(0.1) ? hire + 1 : hire, bike, pick(rack).bike, 1 + upTo(20), chance(0.6) ? 'broken spoke' : null);
    }],
    [2, () => { const jobs = run.shop.workshop(); if (jobs.length) run.do('finishJob', pick(jobs).job); }],
    [1, () => { const rack = run.shop.rack(); if (rack.length) run.do('openJob', pick(rack).bike, 'brakes'); }],
    [1, (day) => { const out = run.shop.out(); if (out.length) run.do('extend', pick(out).hire, chance(0.3) ? null : at(day + 1 + upTo(2), 540)); }],
    [1, () => run.do('wait', 1 + upTo(customers), pick(kinds), pick(['M', 'L']))],
    [1, () => { const waiting = run.shop.waiting(); if (waiting.length) run.do('stopWaiting', pick(waiting).wait); }],
    [1, () => run.do('changeCustomer', 1 + upTo(customers), chance(0.7) ? { phone: `555 2${seed}${upTo(90) + 10}` } : { name: `Somebody ${upTo(90) + 10}` })],
    [2, () => run.do('pay', 1 + upTo(customers), 100 * (1 + upTo(60)))],
    [0.5, () => { const kind = pick(kinds); run.do('setRate', kind, 1000 + 100 * upTo(30), 200 + 50 * upTo(12)); }],
    [0.3, () => run.do('buyExtra', 'lock', 'Lock', 1)],
  ];
  const total = acts.reduce((sum, [weight]) => sum + weight, 0);
  for (let day = 0; day < days; day++) {
    for (let n = 0, minute = 20; n < 14; n++) {
      minute += 5 + upTo(35);
      run.at(at(day, minute));
      let dice = upTo(total * 100) / 100;
      acts.find(([weight]) => (dice -= weight) < 0)[1](day);
      if (chance(0.06)) run.night(at(day, minute + 2), { cut: chance(0.6) }).all(customers);
    }
    run.night(at(day + 1, 0), { cut: chance(0.12), away: chance(0.3) }).all(customers);
    if (run.shop.out().length) run.ask('hire', pick(run.shop.out()).hire);
  }
}

const { stories: tell = false, weeks: seeds = [], from = [] } = JSON.parse(readFileSync(0, 'utf8'));
const made = [];
if (tell) {
  for (const [name, story] of Object.entries(stories)) {
    const run = shopWith(name);
    story(run);
    made.push(run.done());
  }
}
for (const seed of seeds) {
  const run = new Run(`weeks of hire, no. ${seed}`);
  weeks(run, seed, '2026-08-24T06:30:00Z', 9, true);
  made.push(run.done());
}
for (const { name, folder, seed, day } of from) {
  const run = new Run(name, folder);
  run.at(day).all(8);
  weeks(run, seed, day, 4, false);
  made.push(run.done());
}
process.stdout.write(`\n${JSON.stringify(made)}\n`, () => process.exit(0));
