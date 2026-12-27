import assert from 'node:assert/strict';
import { getEventListeners } from 'node:events';
import { test } from 'node:test';
import { EncoderPool } from '../gantry/encoder-pool.js';
import { FakeClock, settled } from './helpers.js';

/** A box that keeps a promise only when the test says so: `box.asked` has what it was asked for, by its name. */
class SlowBox {
  asked = new Map();
  opened = 0;

  #promise(what, value) {
    return new Promise((yes, no) => this.asked.set(what, { yes: (other = value) => yes(other), no }));
  }

  open() {
    const id = ++this.opened;
    return this.#promise(`open ${id}`, {
      id,
      check: () => this.#promise(`check ${id}`, true),
      close: () => this.#promise(`close ${id}`),
    });
  }

  async yes(what, value) {
    this.asked.get(what).yes(value);
    this.asked.delete(what);
    await settled();
  }

  async no(what, error = new Error('busy')) {
    this.asked.get(what).no(error);
    this.asked.delete(what);
    await settled();
  }

  get doing() {
    return [...this.asked.keys()].join(', ');
  }
}

function rig(options) {
  const box = new SlowBox();
  const clock = new FakeClock();
  const pool = new EncoderPool({ box, clock, sessions: 2, forLive: 0, patience: 20_000, idle: 120_000, ...options });
  const people = {};
  const ask = async (name, kind = 'live') => {
    const stopper = new AbortController();
    const person = { stopper, state: 'waits' };
    people[name] = person;
    pool.borrow({ kind, signal: stopper.signal }).then(
      (loan) => Object.assign(person, { loan, state: `has ${loan.session.id}` }),
      (error) => Object.assign(person, { error, state: error.code ?? error.message }));
    await settled();
  };
  const back = async (name, how) => {
    people[name].loan.giveBack(how);
    await settled();
  };
  const states = () => Object.fromEntries(Object.entries(people).map(([name, { state }]) => [name, state]));
  return { box, clock, pool, people, ask, back, states };
}

test('there are never more sessions than the licence allows, and one that is closing counts', async () => {
  const { box, ask, back, states } = rig();
  for (const name of ['a', 'b', 'c']) await ask(name);
  assert.equal(box.doing, 'open 1, open 2');
  await box.yes('open 1');
  await back('a', { broken: true });
  assert.equal(box.doing, 'open 2, close 1');
  await box.no('close 1');
  assert.equal(box.doing, 'open 2, open 3');
  assert.deepEqual(states(), { a: 'has 1', b: 'waits', c: 'waits' });
});

test('archive work leaves room, and live comes first', async () => {
  const { box, ask, back, states } = rig({ forLive: 1 });
  for (const name of ['A1', 'A2']) await ask(name, 'archive');
  assert.equal(box.doing, 'open 1');
  for (const name of ['a', 'b']) await ask(name);
  await box.yes('open 1');
  await box.yes('open 2');
  await back('A1');
  await box.yes('check 1');
  assert.deepEqual(states(), { A1: 'has 1', A2: 'waits', a: 'has 2', b: 'has 1' });
});

test('after a bad check a request keeps its place', async () => {
  const { box, clock, ask, back, states } = rig();
  for (const name of ['a', 'b']) await ask(name);
  await box.yes('open 1');
  await box.yes('open 2');
  await back('a');
  for (const name of ['c', 'd']) await ask(name);
  await clock.pass(2_000);
  assert.equal(box.doing, 'check 1, close 1');
  await back('b');
  await box.yes('check 2');
  assert.deepEqual(states(), { a: 'has 1', b: 'has 2', c: 'has 2', d: 'waits' });
});

test('only the request that it was for hears of a failed opening', async () => {
  const { box, people, ask, states } = rig({ sessions: 1 });
  for (const name of ['a', 'b']) await ask(name);
  const busy = new Error('busy');
  await box.no('open 1', busy);
  assert.equal(people.a.error.cause, busy);
  await box.yes('open 2');
  assert.deepEqual(states(), { a: 'OPEN', b: 'has 2' });
});

test('a session that comes too late goes to the next one', async () => {
  const { box, clock, people, ask, states } = rig({ sessions: 1 });
  await ask('a');
  await clock.pass(10_000);
  for (const name of ['b', 'c']) await ask(name);
  await clock.pass(10_000);
  people.b.stopper.abort(new Error('changed my mind'));
  await box.yes('open 1');
  await box.yes('check 1');
  assert.deepEqual(states(), { a: 'PATIENCE', b: 'changed my mind', c: 'has 1' });
  assert.equal(clock.timers.size, 0);
  assert.equal(getEventListeners(people.c.stopper.signal, 'abort').length, 0);
});

test('archive work has no end to its patience', async () => {
  const { clock, ask, states } = rig({ sessions: 1 });
  for (const name of ['A1', 'A2']) await ask(name, 'archive');
  await clock.pass(3_600_000);
  assert.deepEqual(states(), { A1: 'waits', A2: 'waits' });
});

test('giving back twice frees one session', async () => {
  const { box, ask, back } = rig();
  await ask('a');
  await box.yes('open 1');
  await back('a');
  await back('a');
  await ask('b');
  await ask('c');
  assert.equal(box.doing, 'check 1, open 2');
});

test('a free session is closed after a while, but not during a check', async () => {
  const { box, clock, ask, back, states } = rig();
  await ask('a');
  await box.yes('open 1');
  await back('a');
  await clock.pass(119_999);
  await ask('b');
  await clock.pass(1);
  await box.yes('check 1');
  assert.equal(states().b, 'has 1');
  await back('b');
  await clock.pass(120_000);
  assert.equal(box.doing, 'close 1');
});

test('the end waits for the last session', async () => {
  const { box, clock, pool, ask, back, states } = rig();
  for (const name of ['a', 'b', 'c']) await ask(name);
  await box.yes('open 1');
  let over = false;
  pool.close().then(() => { over = true; });
  await settled();
  assert.deepEqual(states(), { a: 'has 1', b: 'CLOSED', c: 'CLOSED' });
  await box.yes('open 2');
  await back('a');
  await box.no('close 2');
  assert.equal(over, false);
  await box.yes('close 1');
  assert.equal(over, true);
  assert.equal(clock.timers.size, 0);
  await assert.rejects(pool.borrow({ kind: 'live' }), { code: 'CLOSED' });
});
