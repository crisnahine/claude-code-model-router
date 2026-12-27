import { OutboxClosed, OutboxFull } from './errors.js';

const DEFAULTS = { size: 20, wait: 5_000, room: 200, tries: 4, pause: 1_000 };

/** Sends the readings of all tasks in batches. docs/outbox.md has what it promises. */
export class Outbox {
  #send;
  #clock;
  #options;
  #line = []; // what waits
  #batch = null; // what is on its way
  #timer = null;
  #hurry = 0; // so many of the first in the line don't wait for their time
  #closed = false;
  #id = 0;

  constructor({ send, clock, ...options }) {
    this.#send = send;
    this.#clock = clock;
    this.#options = { ...DEFAULTS, ...options };
  }

  get waiting() {
    return this.#line.length;
  }

  add(reading) {
    const caller = Promise.withResolvers();
    if (this.#closed) {
      caller.reject(new OutboxClosed('the outbox takes nothing any more'));
      return caller.promise;
    }
    const same = this.#line.find((one) => one.reading.buoy === reading.buoy && one.reading.time === reading.time);
    if (same) {
      same.reading = reading;
      same.callers.push(caller);
      return caller.promise;
    }
    if (this.#line.length >= this.#options.room) {
      caller.reject(new OutboxFull(`${this.#line.length} readings wait already`));
      return caller.promise;
    }
    this.#line.push({ reading, since: this.#clock.now(), callers: [caller], over: Promise.withResolvers() });
    this.#look();
    return caller.promise;
  }

  async flush() {
    const mine = [...(this.#batch ?? []), ...this.#line];
    this.#hurry = this.#line.length;
    this.#look();
    await Promise.all(mine.map((one) => one.over.promise));
  }

  async close() {
    this.#closed = true;
    await this.flush();
  }

  /** Sends the next batch if it's time, or sets the timer. */
  #look() {
    if (this.#batch) return;
    this.#clock.clearTimeout(this.#timer);
    this.#timer = null;
    if (!this.#line.length) return;
    const rest = this.#line[0].since + this.#options.wait - this.#clock.now();
    if (this.#line.length >= this.#options.size || this.#hurry > 0 || rest <= 0) {
      this.#batch = this.#line.splice(0, this.#options.size);
      this.#hurry = Math.max(0, this.#hurry - this.#batch.length);
      this.#id += 1;
      this.#deliver({ id: this.#id, readings: this.#batch.map((one) => one.reading) });
    } else {
      this.#timer = this.#clock.setTimeout(() => this.#look(), rest);
    }
  }

  async #deliver(batch) {
    const { tries, pause } = this.#options;
    let settle;
    for (let sent = 1; !settle; sent += 1) {
      try {
        const receipt = await this.#send(batch);
        settle = (caller) => caller.resolve(receipt);
      } catch (error) {
        if (error?.final || sent >= tries) settle = (caller) => caller.reject(error);
        else await this.#sleep(error?.retryAfter ?? pause * 2 ** (sent - 1));
      }
    }
    const over = this.#batch;
    this.#batch = null;
    for (const one of over) {
      one.callers.forEach(settle);
      one.over.resolve();
    }
    this.#look();
  }

  #sleep(ms) {
    return new Promise((resolve) => {
      this.#clock.setTimeout(resolve, ms);
    });
  }
}
