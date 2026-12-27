import { EncoderError } from './errors.js';

/** How long a session may take to say that it is still good. */
const CHECK = 2_000;

/**
 * Shares out the sessions of the encoder box. docs/encoder-pool.md has what it promises.
 *
 * A request is in `#waiting` until there is a session or room for it. Then something is in progress for it, a check or an opening, and at the
 * end it has a loan or has failed. Everything that may let somebody go on ends in `#serve`.
 */
export class EncoderPool {
  #box;
  #clock;
  #sessions;
  #forArchive;
  #patience;
  #idle;

  /** How many sessions the box counts: free, lent, being opened, checked or closed. */
  #counted = 0;
  /** How many sessions archive work has, or has something in progress for. */
  #archive = 0;
  /** The free ones, `{ session, timer }`, the one that was given back last at the end. */
  #free = [];
  /** Requests in the order in which they came. */
  #waiting = [];
  /** All requests without a session, also those that something is in progress for. */
  #open = new Set();
  #asked = 0;
  #end = null;

  constructor({ box, clock, sessions, forLive = 0, patience, idle }) {
    this.#box = box;
    this.#clock = clock;
    this.#sessions = sessions;
    this.#forArchive = sessions - forLive;
    this.#patience = patience;
    this.#idle = idle;
  }

  /** Promises a loan, `{ session, giveBack({ broken }) }`. `kind` is 'live' or 'archive'. */
  borrow({ kind, signal } = {}) {
    if (kind !== 'live' && kind !== 'archive') return Promise.reject(new TypeError(`there is no kind ${kind}`));
    if (signal?.aborted) return Promise.reject(signal.reason);
    if (this.#end) return Promise.reject(closed());
    const { promise, resolve, reject } = Promise.withResolvers();
    const request = { kind, number: this.#asked++, inProgress: false };
    const leave = () => {
      this.#open.delete(request);
      signal?.removeEventListener('abort', giveUp);
      if (request.timer !== undefined) this.#clock.clearTimeout(request.timer);
    };
    const giveUp = () => request.fail(signal.reason);
    request.lend = (loan) => {
      leave();
      resolve(loan);
    };
    request.fail = (error) => {
      leave();
      reject(error);
      if (request.inProgress) this.#noLongerFor(request);
      else this.#waiting.splice(this.#waiting.indexOf(request), 1);
      this.#serve();
    };
    signal?.addEventListener('abort', giveUp);
    if (kind === 'live') {
      request.timer = this.#clock.setTimeout(
        () => request.fail(new EncoderError('PATIENCE', `no encoder within ${this.#patience} ms`)), this.#patience);
    }
    this.#open.add(request);
    this.#waiting.push(request);
    this.#serve();
    return promise;
  }

  /** Ends the pool and promises that the box counts no session any more. */
  close() {
    if (!this.#end) {
      this.#end = Promise.withResolvers();
      for (const request of [...this.#open]) request.fail(closed());
      for (const { session, timer } of this.#free.splice(0)) {
        this.#clock.clearTimeout(timer);
        this.#closeSession(session);
      }
      this.#endIfOver();
    }
    return this.#end.promise;
  }

  /** Gives sessions to those who wait, for as long as there is one that somebody may have. */
  #serve() {
    while (!this.#end && (this.#free.length || this.#counted < this.#sessions)) {
      const request = this.#waiting.find(({ kind }) => kind === 'live')
        ?? (this.#archive < this.#forArchive ? this.#waiting[0] : undefined);
      if (!request) return;
      this.#waiting.splice(this.#waiting.indexOf(request), 1);
      request.inProgress = true;
      if (request.kind === 'archive') this.#archive += 1;
      const free = this.#free.pop();
      if (free) {
        this.#clock.clearTimeout(free.timer);
        this.#checkFor(request, free.session);
      } else {
        this.#openFor(request);
      }
    }
  }

  async #openFor(request) {
    this.#counted += 1;
    let session;
    try {
      session = await this.#box.open();
    } catch (error) {
      this.#uncount();
      if (this.#open.has(request)) request.fail(new EncoderError('OPEN', `the box opens no session: ${error?.message}`, { cause: error }));
      else this.#serve();
      return;
    }
    this.#ready(request, session);
  }

  async #checkFor(request, session) {
    if (await this.#isGood(session)) {
      this.#ready(request, session);
      return;
    }
    this.#closeSession(session);
    if (this.#open.has(request)) {
      this.#noLongerFor(request);
      const after = this.#waiting.findIndex(({ number }) => number > request.number);
      this.#waiting.splice(after < 0 ? this.#waiting.length : after, 0, request);
      this.#serve();
    }
  }

  #isGood(session) {
    const { promise, resolve } = Promise.withResolvers();
    const timer = this.#clock.setTimeout(() => resolve(false), CHECK);
    session.check().then((answer) => resolve(answer === true), () => resolve(false));
    return promise.finally(() => this.#clock.clearTimeout(timer));
  }

  /** The session is there. The request may have failed in the meantime. */
  #ready(request, session) {
    if (!this.#open.has(request)) {
      this.#putAside(session);
      return;
    }
    let lent = true;
    request.lend({
      session,
      giveBack: ({ broken = false } = {}) => {
        if (!lent) return;
        lent = false;
        this.#noLongerFor(request);
        if (broken) {
          this.#closeSession(session);
          this.#serve();
        } else {
          this.#putAside(session);
        }
      },
    });
  }

  #noLongerFor(request) {
    request.inProgress = false;
    if (request.kind === 'archive') this.#archive -= 1;
  }

  #putAside(session) {
    if (this.#end) {
      this.#closeSession(session);
      return;
    }
    const free = { session };
    free.timer = this.#clock.setTimeout(() => {
      this.#free.splice(this.#free.indexOf(free), 1);
      this.#closeSession(session);
    }, this.#idle);
    this.#free.push(free);
    this.#serve();
  }

  async #closeSession(session) {
    try {
      await session.close();
    } catch {
      // The box doesn't count it any more, and nobody is there who could do something about it.
    }
    this.#uncount();
    this.#serve();
  }

  #uncount() {
    this.#counted -= 1;
    this.#endIfOver();
  }

  #endIfOver() {
    if (this.#end && !this.#counted) this.#end.resolve();
  }
}

function closed() {
  return new EncoderError('CLOSED', 'the encoder pool is closed');
}
