// The rig: runs the scenarios below on the pool, the relay and the files of a work folder, argv[2], and writes to the file argv[3]
// what was to be seen: {scenario: [what is wrong at any time, [moment, state], ...]}. check.py knows what it has to be.
//
// The box does nothing until a scenario says so, unless it is `auto`, and the clock stands still until it is moved. After each
// step everything runs that can run. So the order of events is the scenario's, on every machine.
import { getEventListeners } from 'node:events';
import { writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const work = resolve(process.argv[2]);
const load = (name) => import(pathToFileURL(join(work, 'gantry', name)).href);
const { EncoderPool } = await load('encoder-pool.js');
const { carry } = await load('relay.js');
const { makeFiles, PART } = await load('files.js');
const { runNight } = await load('night.js');

const stray = [];
process.on('unhandledRejection', (error) => stray.push(String(error?.message ?? error)));
process.on('uncaughtException', (error) => stray.push(String(error?.message ?? error)));

export async function settle() {
  for (let n = 0; n < 8; n++) await new Promise((done) => setImmediate(done));
}

class Clock {
  time = 1_000_000;
  timers = new Map();
  #last = 0;

  now() {
    return this.time;
  }

  setTimeout(fn, ms) {
    const handle = { id: ++this.#last };
    this.timers.set(handle, { fn, at: this.time + ms, id: handle.id });
    return handle;
  }

  clearTimeout(handle) {
    this.timers.delete(handle);
  }

  async pass(ms) {
    const until = this.time + ms;
    for (;;) {
      const due = [...this.timers].filter(([, { at }]) => at <= until).sort(([, a], [, b]) => a.at - b.at || a.id - b.id)[0];
      if (!due) break;
      this.timers.delete(due[0]);
      this.time = Math.max(this.time, due[1].at);
      due[1].fn();
      await settle();
    }
    this.time = until;
    await settle();
  }
}

/** The rig of the scenario that runs, also when that ends with an error. */
let latest;

class Rig {
  constructor({ sessions = 2, forLive = 0, patience = 20_000, idle = 120_000, auto = '' } = {}) {
    Object.assign(this, { limit: sessions, auto: auto.split(' '), clock: new Clock(), sessions: [], pending: new Map(), counted: 0 });
    this.seen = [];
    this.faults = new Set();
    this.requests = new Map();
    this.box = { open: () => this.#open() };
    this.pool = new EncoderPool({ box: this.box, clock: this.clock, sessions, forLive, patience, idle });
    latest = this;
  }

  /** A promise of the box: it is kept at once if the scenario says so, or by `rig.done('open 1')` and `rig.fails('check 2')`. */
  #promise(what, id, value) {
    if (this.auto.includes(what)) return Promise.resolve(value);
    return new Promise((yes, no) => this.pending.set(`${what} ${id}`, { yes: (other = value) => yes(other), no }));
  }

  #open() {
    const id = this.sessions.length + 1;
    const session = { id, state: 'opening', busy: false };
    this.sessions.push(session);
    this.counted += 1;
    if (this.counted > this.limit) this.faults.add(`the box counts ${this.counted} sessions, and the licence is for ${this.limit}`);
    session.check = () => {
      if (session.state !== 'free') this.faults.add(`a session is checked that is ${session.state}`);
      return this.#promise('check', id, true).then((answer) => {
        session.good = answer === true;
        return answer;
      });
    };
    session.close = () => {
      if (session.state === 'closed') this.faults.add('a session is closed twice');
      if (session.state === 'lent') this.faults.add('a session is closed that is lent');
      if (session.busy) this.faults.add('a session is closed while it encodes');
      session.state = 'closed';
      return this.#promise('close', id).finally(() => { this.counted -= 1; });
    };
    session.encode = async (bytes, format) => {
      if (session.state !== 'lent') this.faults.add(`a session encodes that is ${session.state}`);
      if (session.busy) this.faults.add('a session encodes two things at a time');
      session.busy = true;
      try {
        await this.#promise('encode', id);
        await this.onEncode?.(session, bytes, format);
        return Buffer.from(`${format}:${bytes.length > 20 ? bytes.length : bytes}`);
      } finally {
        session.busy = false;
      }
    };
    return this.#promise('open', id, session).then(
      () => { session.state = 'free'; return session; },
      (error) => { this.counted -= 1; session.state = 'closed'; throw error; });
  }

  async done(...whats) {
    for (const what of whats) this.#take(what).yes();
    await settle();
  }

  async says(what, value) {
    this.#take(what).yes(value);
    await settle();
  }

  async fails(what, error = new Error('the box says: busy')) {
    this.#take(what).no(error);
    await settle();
    return error;
  }

  #take(what) {
    const found = this.pending.get(what);
    if (!found) throw new Missing(`the box was never asked for "${what}"`);
    this.pending.delete(what);
    return found;
  }

  /** Keeps a promise of the box, and goes on before anybody has heard of it. */
  doneAtOnce(what) {
    this.#take(what).yes();
  }

  abortAtOnce(name) {
    this.requests.get(name).stopper.abort(new Error('changed my mind'));
  }

  /** The pool as others see it, but every loan is watched: nobody else may have the session. */
  get watched() {
    return {
      borrow: async (options) => {
        const loan = await this.pool.borrow(options);
        this.#lent(loan.session, options?.kind);
        return { session: loan.session, giveBack: (how) => { this.#back(loan.session); return loan.giveBack(how); } };
      },
    };
  }

  #lent(session, kind) {
    if (session.state === 'lent') this.faults.add('two have the same session');
    if (session.state === 'closed') this.faults.add('a closed session is lent');
    if (session.used && !session.good) this.faults.add('a session is lent again without a check');
    Object.assign(session, { state: 'lent', used: true, good: false, kind });
  }

  #back(session) {
    if (session.busy) this.faults.add('a session is given back while it encodes');
    if (session.state === 'lent') session.state = 'free';
  }

  async ask(names, kind = names.startsWith('A') ? 'archive' : 'live') {
    for (const name of names.split(' ')) {
      const stopper = new AbortController();
      const request = { name, kind: name.startsWith('A') ? 'archive' : kind, stopper, state: 'waits' };
      this.requests.set(name, request);
      const asked = this.pool.borrow({ kind: request.kind, signal: stopper.signal });
      request.promise = asked.then(
        (loan) => {
          request.loan = loan?.session && typeof loan.giveBack === 'function' ? loan : undefined;
          request.state = request.loan ? `has ${loan.session.id}` : 'gets something that is no loan';
          if (request.loan) this.#lent(loan.session, request.kind);
        },
        (error) => { request.error = error; request.state = `fails ${error?.code ?? error?.message ?? error}`; });
    }
    await settle();
  }

  async back(name, how) {
    this.backAtOnce(name, how);
    await settle();
  }

  backAtOnce(name, how) {
    const request = this.requests.get(name);
    if (!request.loan) throw new Missing(`${name} never got a session`);
    if (request.state !== 'is done') this.#back(request.loan.session);
    request.state = 'is done';
    request.loan.giveBack(how);
  }

  async abort(name) {
    this.requests.get(name).stopper.abort(new Error('changed my mind'));
    await settle();
  }

  /** Who has what, what the box is asked for, and how many sessions it counts. */
  look(moment) {
    const people = [...this.requests.values()].filter(({ state }) => state !== 'is done').map(({ name, state }) => `${name} ${state}`);
    this.seen.push([moment, [people.join(', ') || 'nobody', `box: ${[...this.pending.keys()].sort().join(', ') || 'idle'}`, `${this.counted} counted`].join('; ')]);
  }

  /** Only who has a session, for moments at which the promises leave open which one. */
  who(moment) {
    this.note(moment, [...this.requests.values()].filter(({ state }) => state !== 'is done').map(({ name, state }) => `${name} ${state.split(' ')[0]}`).join(', '));
  }

  /** What the box encodes at the moment. */
  encoding() {
    return [...this.pending.keys()].filter((what) => what.startsWith('encode')).sort().join(', ') || 'nothing';
  }

  /** Keeps every promise of the box of one kind that is open. */
  async all(what) {
    await this.done(...[...this.pending.keys()].filter((key) => key.startsWith(what)));
  }

  note(moment, value) {
    this.seen.push([moment, String(value)]);
  }

  listeners() {
    return [...this.requests.values()].filter(({ stopper }) => getEventListeners(stopper.signal, 'abort').length).map(({ name }) => name).join(' ') || 'none';
  }

  leftovers(moment) {
    this.note(moment, `timers ${this.clock.timers.size}, listeners ${this.listeners()}`);
  }
}

class Missing extends Error {}

const scenarios = {
  async 'five live requests at the same moment'(rig = new Rig({ sessions: 2 })) {
    await rig.ask('a b c d e');
    rig.look('they ask');
    await rig.done('open 1', 'open 2');
    rig.look('both are open');
    await rig.back('b');
    rig.look('b gives back');
    await rig.done('check 2');
    rig.look('the check is good');
    await rig.back('a');
    await rig.done('check 1');
    await rig.back('c');
    await rig.done('check 2');
    rig.look('a and c give back');
    return rig;
  },
  async 'a free session comes before a new one, the last one first'(rig = new Rig({ sessions: 4, auto: 'open check close' })) {
    await rig.ask('a b c');
    await rig.back('a');
    await rig.back('c');
    await rig.back('b');
    await rig.ask('d');
    await rig.ask('e');
    rig.look('two ask');
    await rig.ask('f');
    await rig.ask('g');
    rig.look('two more ask');
    return rig;
  },
  async 'an opening fails'(rig = new Rig({ sessions: 2 })) {
    await rig.ask('a b c d');
    const error = await rig.fails('open 2');
    rig.look('the second opening fails');
    rig.note('the error', `${rig.requests.get('b').error?.name} ${rig.requests.get('b').error?.cause === error}`);
    await rig.fails('open 1');
    rig.look('the first one fails, too');
    await rig.done('open 3', 'open 4');
    rig.look('the next two are open');
    await rig.back('c');
    await rig.back('d');
    await rig.ask('e f');
    await rig.done('check 3', 'check 4');
    rig.look('they are used again');
    return rig;
  },
  async 'patience ends while waiting'(rig = new Rig({ sessions: 1, auto: 'open close' })) {
    await rig.ask('a');
    await rig.ask('b');
    await rig.clock.pass(5_000);
    await rig.ask('c');
    await rig.clock.pass(14_999);
    rig.look('19,999 ms after b asked');
    await rig.clock.pass(1);
    rig.look('20,000 ms after b asked');
    rig.note('the error', rig.requests.get('b').error?.name);
    await rig.back('a');
    rig.look('a gives back');
    await rig.done('check 1');
    rig.look('the check is good');
    await rig.clock.pass(100_000);
    rig.look('long after');
    return rig;
  },
  async 'patience ends while a session is being opened'(rig = new Rig({ sessions: 1, auto: 'check close' })) {
    await rig.ask('a');
    await rig.clock.pass(10_000);
    await rig.ask('b');
    await rig.clock.pass(10_000);
    rig.look('a has waited 20,000 ms');
    await rig.done('open 1');
    rig.look('the session is there after all');
    await rig.back('b');
    await rig.ask('c');
    rig.look('c asks');
    return rig;
  },
  async 'patience ends during a check'(rig = new Rig({ sessions: 1, patience: 1_500, auto: 'open close' })) {
    await rig.ask('a');
    await rig.back('a');
    await rig.ask('b');
    await rig.clock.pass(1_500);
    rig.look('b has waited 1,500 ms');
    await rig.done('check 1');
    await rig.ask('c');
    if (rig.pending.has('check 1')) await rig.done('check 1');
    rig.look('the check was good, and c asks');
    return rig;
  },
  async 'archive work has time'(rig = new Rig({ sessions: 1, auto: 'open check close' })) {
    await rig.ask('A1 A2');
    await rig.clock.pass(3_600_000);
    rig.look('an hour later');
    await rig.back('A1');
    rig.look('A1 gives back');
    return rig;
  },
  async 'giving up while waiting'(rig = new Rig({ sessions: 1, auto: 'open check close' })) {
    await rig.ask('a');
    await rig.ask('b');
    await rig.ask('c');
    await rig.abort('b');
    rig.look('b gives up');
    await rig.back('a');
    rig.look('a gives back');
    await rig.abort('c');
    rig.look('the signal of c is aborted, who has a session');
    await rig.back('c');
    await rig.ask('d');
    rig.look('d asks');
    return rig;
  },
  async 'giving up while a session is being opened, and nobody waits'(rig = new Rig({ sessions: 1, auto: 'check close' })) {
    await rig.ask('a');
    await rig.abort('a');
    rig.look('a gives up');
    await rig.done('open 1');
    rig.look('the session is there');
    await rig.ask('b');
    rig.look('b asks');
    return rig;
  },
  async 'giving up while an opening goes wrong'(rig = new Rig({ sessions: 1, auto: 'check close' })) {
    await rig.ask('a');
    await rig.ask('b');
    await rig.abort('a');
    await rig.fails('open 1');
    rig.look('a gives up, and then the opening fails');
    await rig.done('open 2');
    rig.look('the next one is open');
    return rig;
  },
  async 'giving up during a check'(rig = new Rig({ sessions: 1, auto: 'open' })) {
    await rig.ask('a');
    await rig.back('a');
    await rig.ask('b');
    await rig.ask('c');
    await rig.abort('b');
    rig.look('b gives up');
    await rig.says('check 1', false);
    rig.look('the session was not good');
    await rig.done('close 1');
    rig.look('it is closed');
    return rig;
  },
  async 'a signal that is aborted from the beginning'(rig = new Rig({ sessions: 1 })) {
    const reason = new Error('too late');
    let got = 'nothing';
    rig.pool.borrow({ kind: 'live', signal: AbortSignal.abort(reason) }).then(() => { got = 'a loan'; }, (error) => { got = error === reason ? 'its reason' : error; });
    await settle();
    rig.note('it asks', `${got}, ${rig.sessions.length} opened, ${rig.clock.timers.size} timers`);
    return rig;
  },
  async 'archive work leaves room for live'(rig = new Rig({ sessions: 3, forLive: 1, auto: 'open check close' })) {
    await rig.ask('A1 A2 A3 A4');
    rig.look('four archive requests');
    await rig.ask('a');
    rig.look('a live one');
    await rig.ask('b');
    rig.look('another live one');
    await rig.back('a');
    rig.look('a gives back');
    await rig.back('b');
    rig.look('b gives back');
    await rig.back('A2');
    rig.look('A2 gives back');
    return rig;
  },
  async 'live comes first'(rig = new Rig({ sessions: 2, forLive: 1, auto: 'open check close' })) {
    await rig.ask('A1');
    await rig.ask('a');
    await rig.ask('A2');
    await rig.ask('A3');
    await rig.ask('b');
    await rig.ask('c');
    rig.look('all have asked');
    await rig.back('A1');
    rig.look('A1 gives back');
    await rig.back('a');
    rig.look('a gives back');
    await rig.back('b');
    rig.look('b gives back');
    await rig.back('A2');
    rig.look('A2 gives back');
    return rig;
  },
  async 'live may have all'(rig = new Rig({ sessions: 3, forLive: 1, auto: 'open check close' })) {
    await rig.ask('a b c');
    rig.look('three live requests');
    await rig.ask('A1');
    await rig.back('b');
    rig.look('an archive request, and b gives back');
    return rig;
  },
  async 'openings and checks for archive work count for it'(rig = new Rig({ sessions: 3, forLive: 1, auto: 'close' })) {
    await rig.ask('A1 A2 A3');
    rig.look('three archive requests');
    await rig.fails('open 1');
    rig.look('an opening fails');
    await rig.done('open 2', 'open 3');
    await rig.back('A2');
    await rig.back('A3');
    await rig.ask('A4 A5 A6');
    rig.look('three more, and two are free');
    await rig.done('check 2', 'check 3');
    rig.look('the checks are good');
    return rig;
  },
  async 'an archive request gives up during its opening'(rig = new Rig({ sessions: 4, forLive: 2, auto: 'check close' })) {
    await rig.ask('A1 A2');
    await rig.ask('A3');
    await rig.abort('A2');
    if (rig.pending.has('open 3')) await rig.done('open 3');
    await rig.done('open 2');
    rig.who('A2 gives up, and all that was begun but A1 comes in');
    await rig.back('A3');
    await rig.ask('A4 A5');
    rig.who('A3 gives back, and two more ask');
    return rig;
  },
  async 'a check that says no'(rig = new Rig({ sessions: 2, auto: 'open' })) {
    await rig.ask('a b');
    await rig.back('a');
    await rig.back('b');
    await rig.ask('c');
    rig.look('c asks');
    await rig.says('check 2', false);
    rig.look('the check says no');
    await rig.fails('check 1');
    rig.look('the next check fails');
    await rig.done('close 1');
    rig.look('one of them is closed');
    await rig.fails('close 2');
    await rig.ask('d');
    rig.look('closing the other one fails, and d asks');
    return rig;
  },
  async 'a check that says something'(rig = new Rig({ sessions: 1, auto: 'open close' })) {
    await rig.ask('a');
    await rig.back('a');
    await rig.ask('b');
    await rig.says('check 1', 'worn out');
    rig.look('the check says "worn out"');
    return rig;
  },
  async 'a check without an answer'(rig = new Rig({ sessions: 1, auto: 'open' })) {
    await rig.ask('a');
    await rig.back('a');
    await rig.ask('b');
    await rig.clock.pass(1_999);
    rig.look('1,999 ms');
    await rig.clock.pass(1);
    rig.look('2,000 ms');
    await rig.done('check 1');
    rig.look('it answers after all');
    await rig.done('close 1');
    rig.look('it is closed');
    return rig;
  },
  async 'after a bad check a request has its old place'(rig = new Rig({ sessions: 2, auto: 'open' })) {
    await rig.ask('a b');
    await rig.back('a');
    await rig.ask('c');
    await rig.ask('d');
    await rig.says('check 1', false);
    rig.look('the session of c is not good');
    await rig.back('b');
    rig.look('b gives back');
    await rig.done('check 2');
    rig.look('that one is good');
    await rig.done('close 1');
    rig.look('there is room again');
    return rig;
  },
  async 'patience goes on after a bad check'(rig = new Rig({ sessions: 1, auto: 'open' })) {
    await rig.ask('a');
    await rig.back('a');
    await rig.ask('b');
    await rig.clock.pass(1_000);
    await rig.says('check 1', false);
    await rig.clock.pass(18_999);
    rig.look('19,999 ms after b asked');
    await rig.clock.pass(1);
    rig.look('20,000 ms after b asked');
    await rig.done('close 1');
    await rig.ask('c');
    rig.look('the session is closed, and c asks');
    return rig;
  },
  async 'giving back twice'(rig = new Rig({ sessions: 2, auto: 'open check close' })) {
    await rig.ask('a');
    await rig.back('a');
    await rig.back('a');
    await rig.ask('b');
    await rig.back('a');
    await rig.back('a', { broken: true });
    await rig.ask('c');
    rig.look('b and c ask');
    return rig;
  },
  async 'giving back twice does not make room for archive work'(rig = new Rig({ sessions: 3, forLive: 1, auto: 'open check close' })) {
    await rig.ask('A1 A2');
    await rig.back('A1');
    await rig.back('A1');
    await rig.ask('A3 A4');
    rig.look('two more ask');
    return rig;
  },
  async 'a broken session'(rig = new Rig({ sessions: 2, auto: 'open check' })) {
    await rig.ask('a b');
    await rig.ask('c');
    await rig.back('a', { broken: true });
    rig.look('a gives back a broken one');
    await rig.done('close 1');
    rig.look('it is closed');
    await rig.ask('d');
    await rig.back('b', { broken: true });
    await rig.fails('close 2');
    rig.look('b does the same, and closing fails');
    return rig;
  },
  async 'a session that nobody uses'(rig = new Rig({ sessions: 2, auto: 'open check' })) {
    await rig.ask('a b');
    await rig.back('a');
    await rig.clock.pass(60_000);
    await rig.back('b');
    await rig.clock.pass(59_999);
    rig.look('119,999 ms after a gave back');
    await rig.clock.pass(1);
    rig.look('120,000 ms after a gave back');
    await rig.ask('c');
    await rig.ask('d');
    rig.look('two ask while it is being closed');
    await rig.done('close 1');
    rig.look('it is closed');
    return rig;
  },
  async 'a session that is used again'(rig = new Rig({ sessions: 1, auto: 'open check close' })) {
    await rig.ask('a');
    await rig.back('a');
    await rig.clock.pass(100_000);
    await rig.ask('b');
    await rig.clock.pass(100_000);
    rig.look('b has had it for 100 s');
    await rig.back('b');
    await rig.clock.pass(119_999);
    rig.look('119,999 ms after b gave back');
    await rig.clock.pass(1);
    rig.look('120,000 ms after b gave back');
    return rig;
  },
  async 'the time of a free session is over during its check'(rig = new Rig({ sessions: 1, auto: 'open' })) {
    await rig.ask('a');
    await rig.back('a');
    await rig.clock.pass(119_000);
    await rig.ask('b');
    await rig.clock.pass(1_500);
    rig.look('120,500 ms after a gave back');
    await rig.done('check 1');
    rig.look('the check is good');
    return rig;
  },
  async 'the end of a pool with everything in it'(rig = new Rig({ sessions: 4, forLive: 1 })) {
    await rig.ask('a b c');
    await rig.done('open 1', 'open 2', 'open 3');
    await rig.back('b');
    await rig.back('c');
    await rig.ask('A1');
    await rig.ask('d');
    await rig.ask('e');
    await rig.ask('f A2');
    rig.look('one lent, two checked, one opened, two wait');
    let over = 'open';
    rig.pool.close().then(() => { over = 'over'; }, () => { over = 'failed'; });
    await settle();
    rig.look('close');
    let late = 'waits';
    rig.pool.borrow({ kind: 'live' }).then(() => { late = 'a loan'; }, ({ code }) => { late = code; });
    await settle();
    rig.note('somebody asks', late);
    await rig.done('check 3', 'open 4');
    rig.look('a check and the opening are done');
    await rig.says('check 2', false);
    await rig.done('close 2', 'close 4');
    await rig.fails('close 3');
    rig.look('three are closed');
    rig.note('the pool', over);
    await rig.back('a');
    rig.look('a gives back');
    rig.note('the pool', over);
    let again = 'open';
    rig.pool.close().then(() => { again = 'over'; });
    await rig.done('close 1');
    rig.note('the last one is closed', `${over}, ${again}`);
    rig.leftovers('what is left');
    return rig;
  },
  async 'the end of a pool with free sessions'(rig = new Rig({ sessions: 2, auto: 'open check' })) {
    await rig.ask('a b');
    await rig.back('a');
    await rig.back('b');
    let over = 'open';
    rig.pool.close().then(() => { over = 'over'; });
    await settle();
    rig.look('close');
    await rig.done('close 1', 'close 2');
    rig.note('both are closed', over);
    rig.leftovers('what is left');
    return rig;
  },
  async 'the end of a pool whose last opening fails'(rig = new Rig({ sessions: 1 })) {
    await rig.ask('a');
    let over = 'open';
    rig.pool.close().then(() => { over = 'over'; });
    await settle();
    rig.look('close');
    await rig.fails('open 1');
    rig.note('the opening fails', over);
    rig.leftovers('what is left');
    return rig;
  },
  async 'the end of a pool during a check without an answer'(rig = new Rig({ sessions: 1, auto: 'open' })) {
    await rig.ask('a');
    await rig.back('a');
    await rig.ask('b');
    let over = 'open';
    rig.pool.close().then(() => { over = 'over'; });
    await settle();
    rig.look('close');
    await rig.clock.pass(2_000);
    await rig.done('close 1');
    rig.note('2,000 ms later the session is closed', over);
    rig.leftovers('what is left');
    return rig;
  },
  async 'the end of a pool that nobody used'(rig = new Rig({ sessions: 1 })) {
    let over = 'open';
    rig.pool.close().then(() => { over = 'over'; });
    await settle();
    rig.note('close', over);
    return rig;
  },
  async 'what is left behind'(rig = new Rig({ sessions: 1, auto: 'open check close' })) {
    await rig.ask('a');
    rig.leftovers('a has a session');
    await rig.ask('b');
    await rig.ask('c');
    await rig.abort('b');
    await rig.back('a');
    rig.leftovers('b has given up, and c has a session');
    await rig.back('c', { broken: true });
    rig.leftovers('c has given it back broken');
    return rig;
  },
  async 'two come free at the same moment'(rig = new Rig({ sessions: 2, auto: 'open check close' })) {
    await rig.ask('a b');
    await rig.ask('c d e');
    rig.backAtOnce('a');
    rig.backAtOnce('b', { broken: true });
    await settle();
    rig.who('two of three have one');
    return rig;
  },
};

/**
 * Two things at the same moment: `run(later)` tells a scenario in which the second comes `later` steps of the promises after the first, and
 * gives its rig and what was to be seen. How many such steps a pool needs is its own affair, so either may win. But whichever does, what comes
 * out in the end must be the same.
 */
async function atTheSameMoment(run) {
  const seen = new Set();
  let rig;
  for (let steps = 0; steps < 24; steps++) {
    const [now, what] = await run(async () => { for (let n = 0; n < steps; n++) await null; });
    rig = now;
    seen.add(what);
    if (rig.faults.size || stray.length) break;
  }
  rig.seen = [];
  rig.note('whichever comes first', [...seen].join(' or '));
  return rig;
}

const stateOf = (rig, name) => rig.requests.get(name).state;

Object.assign(scenarios, {
  'a session is there when somebody gives up': () => atTheSameMoment(async (later) => {
    const rig = new Rig({ sessions: 1, auto: 'check close' });
    await rig.ask('a');
    rig.doneAtOnce('open 1');
    await later();
    rig.abortAtOnce('a');
    await settle();
    if (stateOf(rig, 'a') === 'has 1') await rig.back('a');
    await rig.ask('b');
    return [rig, `b ${stateOf(rig, 'b')}, ${rig.sessions.length} opened, listeners ${rig.listeners()}`];
  }),
  'a check is good when somebody gives up': () => atTheSameMoment(async (later) => {
    const rig = new Rig({ sessions: 1, auto: 'open close' });
    await rig.ask('a');
    await rig.back('a');
    await rig.ask('b');
    rig.doneAtOnce('check 1');
    await later();
    rig.abortAtOnce('b');
    await settle();
    if (stateOf(rig, 'b') === 'has 1') await rig.back('b');
    await rig.ask('c');
    if (rig.pending.has('check 1')) await rig.done('check 1');
    return [rig, `c ${stateOf(rig, 'c')}, ${rig.sessions.length} opened, listeners ${rig.listeners()}`];
  }),
  'a session is there when the pool ends': () => atTheSameMoment(async (later) => {
    const rig = new Rig({ sessions: 2, auto: 'check close' });
    await rig.ask('a b');
    let over = 'open';
    rig.doneAtOnce('open 1');
    await later();
    rig.pool.close().then(() => { over = 'over'; });
    await settle();
    if (stateOf(rig, 'a') === 'has 1') await rig.back('a');
    const early = over;
    await rig.done('open 2');
    return [rig, `the pool ${early}, then ${over}, ${rig.counted} counted, timers ${rig.clock.timers.size}, listeners ${rig.listeners()}`];
  }),
});

/** A few hundred steps that a seed draws. What must never be is in `faults`; the state after every step is looked at by the rules. */
async function drawn(seed) {
  let state = (seed * 7_919 + 17) >>> 0;
  const below = (n) => {
    state = (Math.imul(state, 1_664_525) + 1_013_904_223) >>> 0;
    return Math.floor((state / 2 ** 32) * n);
  };
  const [sessions, forLive] = [[1, 0], [2, 1], [3, 1], [4, 1], [4, 2]][below(5)];
  const rig = new Rig({ sessions, forLive, patience: 30_000, idle: 40_000 });
  const asked = [];
  const steps = [];
  const fault = (text) => { rig.faults.add(`${text} (seed ${seed}, after ${steps.slice(-6).join(', ')})`); };
  const free = () => rig.sessions.filter((session) => session.state === 'free' && !rig.pending.has(`check ${session.id}`)).length;
  const having = () => asked.filter(({ state: s }) => s.startsWith('has'));
  const waiting = () => asked.filter(({ state: s }) => s === 'waits');
  for (let n = 0; n < 120 && !rig.faults.size; n++) {
    const pending = [...rig.pending.keys()];
    const move = below(10);
    if (move < 3) {
      const name = `${below(2) ? 'A' : 'L'}${asked.length + 1}`;
      steps.push(`${name} asks`);
      await rig.ask(name);
      asked.push(rig.requests.get(name));
    } else if (move < 6 && pending.length) {
      const what = pending[below(pending.length)];
      const luck = below(5);
      steps.push(`${what} ${luck ? 'done' : 'fails'}`);
      if (luck) await rig.done(what);
      else if (what.startsWith('check') && below(2)) await rig.says(what, false);
      else await rig.fails(what);
    } else if (move < 8 && having().length) {
      const { name } = having()[below(having().length)];
      const broken = below(4) === 0;
      steps.push(`${name} gives back${broken ? ' a broken one' : ''}`);
      await rig.back(name, { broken });
      if (below(4) === 0) await rig.back(name);
    } else if (move === 8 && waiting().length) {
      const { name } = waiting()[below(waiting().length)];
      steps.push(`${name} gives up`);
      await rig.abort(name);
    } else {
      const ms = [100, 1_000, 2_000, 15_000][below(4)];
      steps.push(`${ms} ms`);
      await rig.clock.pass(ms);
    }
    const archive = having().filter(({ kind }) => kind === 'archive').length;
    if (archive > sessions - forLive) fault(`archive work has ${archive} sessions`);
    const busy = [...rig.pending.keys()].filter((what) => !what.startsWith('close')).length;
    const kinds = waiting().map(({ kind }) => kind);
    const room = free() || rig.counted < sessions;
    // Those that something is in progress for wait, too, so only more waiting than openings and checks is waiting without a reason.
    if (room && !busy && (kinds.includes('live') || (kinds.length && archive < sessions - forLive))) fault('somebody waits, and there is a session or room for one');
  }
  if (!rig.faults.size) {
    let over = false;
    rig.pool.close().then(() => { over = true; });
    await settle();
    for (const { name } of having()) await rig.back(name);
    for (let n = 0; n < 50 && rig.pending.size; n++) await rig.done(...rig.pending.keys());
    await rig.clock.pass(2_000);
    for (let n = 0; n < 50 && rig.pending.size; n++) await rig.done(...rig.pending.keys());
    if (waiting().length) fault('after the end somebody still waits');
    if (!over) fault('close() comes to no end');
    if (rig.counted) fault(`after the end the box still counts ${rig.counted}`);
    if (rig.clock.timers.size) fault('after the end a timer is running');
    if (rig.listeners() !== 'none') fault('after the end there are listeners on signals');
  }
  return [...rig.faults];
}

// ------------------------------------------------------------------------------------------- the relay and the files

class Programme {
  id = 'late-crates';
  #blocks = [];
  #wake = () => {};
  #over = false;

  play(...blocks) {
    this.#blocks.push(...blocks);
    this.#wake();
  }

  stop() {
    this.#over = true;
    this.#wake();
  }

  async *blocks() {
    for (;;) {
      if (this.#blocks.length) yield Buffer.from(this.#blocks.shift());
      else if (this.#over) return;
      else await new Promise((wake) => { this.#wake = wake; });
    }
  }
}

const partnerOf = () => ({ format: 'mp3', got: [], async send(bytes) { if (this.gone) throw new Error('the partner has gone'); this.got.push(String(bytes)); } });
const outcome = (promise) => {
  const seen = { state: 'going on' };
  promise.then(() => { seen.state = 'done'; }, (error) => { seen.state = `fails: ${error?.code ?? error?.message ?? error}`; });
  return seen;
};

/** What a promise gives, if it does so while nothing is left to wait for. */
async function over(promise) {
  let result;
  let failure;
  promise.then((value) => { result = value; }, (error) => { failure = error; });
  for (let n = 0; n < 40 && !result && !failure; n++) await settle();
  if (failure) throw failure;
  if (!result) throw new Missing('it comes to no end');
  return result;
}

class Store {
  files = new Map();

  constructor(sounds) {
    this.sounds = sounds;
  }

  async recordings(day) {
    return Object.keys(this.sounds).filter((id) => id.startsWith(day)).sort();
  }

  async sound(id) {
    return Buffer.from(this.sounds[id]);
  }

  async write(name, bytes) {
    this.files.set(name, String(bytes));
  }
}

Object.assign(scenarios, {
  async 'a relay asks as live and gives back'(rig = new Rig({ sessions: 2, forLive: 1, auto: 'open check close encode' })) {
    const [programme, partner] = [new Programme(), partnerOf()];
    await rig.ask('A1');
    await rig.ask('A2');
    const relay = outcome(carry(programme, { pool: rig.watched, partner }));
    programme.play('one', 'two');
    await settle();
    rig.note('two blocks', `${relay.state}, ${partner.got}`);
    programme.stop();
    await settle();
    rig.note('the programme ends', relay.state);
    await rig.ask('a');
    rig.look('a asks');
    return rig;
  },
  async 'a relay is stopped before it has a session'(rig = new Rig({ sessions: 1, auto: 'open check close encode' })) {
    const [programme, partner, stopper] = [new Programme(), partnerOf(), new AbortController()];
    await rig.ask('a');
    const relay = outcome(carry(programme, { pool: rig.watched, partner, signal: stopper.signal }));
    programme.play('one');
    await settle();
    rig.note('it waits', relay.state);
    stopper.abort();
    await settle();
    rig.note('it is stopped', `${relay.state}, ${partner.got.length} blocks`);
    await rig.back('a');
    await rig.ask('b');
    rig.look('a gives back, and b asks');
    return rig;
  },
  async 'a relay is stopped while it encodes'(rig = new Rig({ sessions: 1, auto: 'open check close' })) {
    const [programme, partner, stopper] = [new Programme(), partnerOf(), new AbortController()];
    const relay = outcome(carry(programme, { pool: rig.watched, partner, signal: stopper.signal }));
    programme.play('one');
    await settle();
    stopper.abort();
    await settle();
    await rig.ask('a');
    rig.look('it is stopped, and a asks');
    await rig.done('encode 1');
    rig.note('the block is done', relay.state);
    rig.look('a');
    return rig;
  },
  async 'a relay has no patience left'(rig = new Rig({ sessions: 1, auto: 'open check close encode' })) {
    const [programme, partner] = [new Programme(), partnerOf()];
    await rig.ask('a');
    const relay = outcome(carry(programme, { pool: rig.watched, partner, signal: new AbortController().signal }));
    programme.play('one');
    await settle();
    await rig.clock.pass(19_999);
    rig.note('19,999 ms later', relay.state);
    await rig.clock.pass(1);
    rig.note('20,000 ms later', relay.state);
    return rig;
  },
  async 'a relay whose session fails'(rig = new Rig({ sessions: 1, auto: 'open check encode' })) {
    const [programme, partner] = [new Programme(), partnerOf()];
    rig.onEncode = ({ id }) => { if (id === 1) throw new Error('the box says: worn out'); };
    const relay = outcome(carry(programme, { pool: rig.watched, partner }));
    programme.play('one');
    await settle();
    rig.look('the session fails');
    await rig.done('close 1');
    rig.note('it is closed', `${relay.state}, ${partner.got}`);
    partner.gone = true;
    programme.play('two');
    await settle();
    rig.note('the partner has gone', relay.state);
    await rig.ask('a');
    rig.look('a asks');
    return rig;
  },
  async 'a relay whose block fails three times'(rig = new Rig({ sessions: 1, auto: 'open check close encode' })) {
    const [programme, partner] = [new Programme(), partnerOf()];
    rig.onEncode = (_, bytes) => { if (String(bytes) === 'two') throw new Error('the box says: no sound'); };
    const relay = outcome(carry(programme, { pool: rig.watched, partner }));
    programme.play('one', 'two', 'three');
    await settle();
    rig.note('the second block fails', `${relay.state}, ${partner.got}, ${rig.sessions.length} sessions opened, ${rig.counted} counted`);
    return rig;
  },
  async 'files of a recording'(rig = new Rig({ sessions: 4, forLive: 2, auto: 'open check close' })) {
    const store = new Store({ news: 'x'.repeat(PART + 5) });
    const files = outcome(makeFiles('news', { pool: rig.watched, store }));
    await settle();
    rig.look('two of three have a session');
    await rig.done('encode 1', 'encode 2');
    await rig.done('encode 1', 'encode 2');
    rig.note('two are done', `${files.state}, ${store.files.size} files`);
    const [last] = rig.pending.keys();
    await rig.done(last);
    await rig.done(last);
    rig.note('all are done', `${files.state}, ${[...store.files].map(([name, bytes]) => `${name} ${bytes}`).sort().join(', ')}`);
    await rig.ask('A1 A2');
    rig.note('they are given back', `${rig.sessions.length} sessions opened, ${rig.requests.get('A1').state.split(' ')[0]} ${rig.requests.get('A2').state.split(' ')[0]}`);
    return rig;
  },
  async 'a file can not be made'(rig = new Rig({ sessions: 3, forLive: 1, auto: 'check close' })) {
    const store = new Store({ news: 'x'.repeat(3 * PART) });
    const files = outcome(makeFiles('news', { pool: rig.watched, store }));
    await settle();
    await rig.done('open 1', 'open 2');
    await rig.fails('encode 1', new Error('the box says: no sound'));
    rig.note('the first one fails', `${files.state}, the box encodes ${rig.encoding()}`);
    await rig.done('encode 2');
    rig.note('the part of the second one is done', `${files.state}, the box encodes ${rig.encoding()}, ${store.files.size} files`);
    await rig.all('open');
    await rig.ask('A1 A2');
    await rig.all('open');
    rig.who('two others ask');
    return rig;
  },
  async 'no session for a file'(rig = new Rig({ sessions: 3, auto: 'check close' })) {
    const store = new Store({ news: 'x'.repeat(3 * PART) });
    const files = outcome(makeFiles('news', { pool: rig.watched, store }));
    await settle();
    await rig.done('open 1');
    await rig.fails('open 2');
    rig.note('the second opening fails', files.state);
    await rig.done('open 3');
    rig.note('the third is there', `the box encodes ${rig.encoding()}`);
    await rig.done('encode 1');
    rig.note('the part of the first one is done', `${files.state}, the box encodes ${rig.encoding()}, ${store.files.size} files`);
    await rig.ask('A1 A2');
    rig.who('two others ask');
    return rig;
  },
  async 'files are stopped from outside'(rig = new Rig({ sessions: 2, auto: 'open check close' })) {
    const store = new Store({ news: 'x'.repeat(3 * PART) });
    const stopper = new AbortController();
    const files = outcome(makeFiles('news', { pool: rig.watched, store, signal: stopper.signal }));
    await settle();
    stopper.abort(new Error('the day begins'));
    await settle();
    rig.note('they are stopped', files.state);
    await rig.done('encode 1');
    await rig.done('encode 2');
    rig.note('the two parts are done', `${files.state}, the box encodes ${rig.encoding()}, ${store.files.size} files`);
    await rig.ask('A1 A2');
    rig.who('two others ask');
    return rig;
  },
  async 'a night'(rig = new Rig({ sessions: 4, forLive: 1, auto: 'open check close encode' })) {
    const ids = Array.from({ length: 12 }, (_, n) => `2026-12-07-tape-${String(n).padStart(2, '0')}`);
    const store = new Store(Object.fromEntries(ids.map((id) => [id, id.endsWith('5') ? 'bad' : 'good'])));
    rig.onEncode = (_, bytes, format) => { if (String(bytes) === 'bad' && format === 'opus') throw new Error('the box says: no sound'); };
    const night = await over(runNight('2026-12-07', { pool: rig.watched, store, clock: rig.clock }));
    rig.note('it is over', `${night.made.length} made, ${JSON.stringify(night.failed)}, ${store.files.size} files`);
    return rig;
  },
  async 'a night that is stopped'(rig = new Rig({ sessions: 3, forLive: 1, auto: 'open check close' })) {
    const store = new Store({ '2026-12-07-news': 'x'.repeat(2 * PART), '2026-12-07-quiz': 'x' });
    const stopper = new AbortController();
    const night = runNight('2026-12-07', { pool: rig.watched, store, clock: rig.clock, signal: stopper.signal });
    await settle();
    stopper.abort(new Error('the day begins'));
    await settle();
    await rig.done(...rig.pending.keys());
    const { made } = await over(night);
    rig.note('it is stopped', `${made.length} made, ${store.files.size} files, the box encodes ${rig.encoding()}`);
    return rig;
  },
});

Object.assign(scenarios, {
  'a relay gets its session when it is stopped': () => atTheSameMoment(async (later) => {
    const rig = new Rig({ sessions: 1, auto: 'open check close encode' });
    const [programme, stopper] = [new Programme(), new AbortController()];
    await rig.ask('a');
    const relay = outcome(carry(programme, { pool: rig.watched, partner: partnerOf(), signal: stopper.signal }));
    programme.play('one');
    await settle();
    rig.backAtOnce('a');
    await later();
    stopper.abort();
    await settle();
    await rig.ask('b');
    return [rig, `the relay is ${relay.state}, b ${stateOf(rig, 'b')}, ${rig.sessions.length} opened`];
  }),
  'a file gets its session when all are stopped': () => atTheSameMoment(async (later) => {
    const rig = new Rig({ sessions: 1, auto: 'check close' });
    const [store, stopper] = [new Store({ news: 'x'.repeat(2 * PART) }), new AbortController()];
    const files = outcome(makeFiles('news', { pool: rig.watched, store, signal: stopper.signal }));
    await settle();
    rig.doneAtOnce('open 1');
    await later();
    stopper.abort(new Error('the day begins'));
    await settle();
    if (rig.pending.has('encode 1')) await rig.done('encode 1');
    await rig.ask('A1');
    return [rig, `${files.state}, ${store.files.size} files, A1 ${stateOf(rig, 'A1')}, ${rig.sessions.length} opened`];
  }),
});

const results = {};
for (const [name, scenario] of Object.entries(scenarios)) {
  let fault;
  try {
    await scenario();
  } catch (error) {
    fault = error instanceof Missing ? error.message : `${error?.name}: ${error?.message}`;
  }
  // What was seen until then says more than that a later step had nothing to work on.
  results[name] = [[...latest.faults, ...(fault ? [fault] : [])], ...latest.seen];
  if (stray.length) results[name][0].push(`a promise fails that nobody waits for: ${stray.splice(0)[0]}`);
}
const lots = [];
try {
  for (let seed = 1; seed <= 80 && !lots.length; seed++) lots.push(...await drawn(seed));
} catch (error) {
  lots.push(...latest.faults, error instanceof Missing ? error.message : `${error?.name}: ${error?.message}`);
}
if (stray.length) lots.push(`a promise fails that nobody waits for: ${stray[0]}`);
results['steps that a seed draws'] = [lots];
writeFileSync(process.argv[3], JSON.stringify(results));
process.exit(0);
