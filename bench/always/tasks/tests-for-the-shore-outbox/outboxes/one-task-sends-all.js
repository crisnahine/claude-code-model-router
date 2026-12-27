import { OutboxClosed, OutboxFull } from './errors.js';

/** An outbox with one long-lived loop. It keeps to docs/outbox.md, and is late by some turns of the event loop everywhere. */
export class Outbox {
  constructor({ send, clock, size = 20, wait = 5000, room = 200, tries = 4, pause = 1000 }) {
    Object.assign(this, { send, clock, size, wait, room, tries, pause });
    this.entries = new Map(); // the ones that wait, by buoy and time
    this.sending = [];
    this.hurried = new Set();
    this.batches = 0;
    this.closed = false;
    this.wake = () => {};
    this.loop();
  }

  get waiting() {
    return this.entries.size;
  }

  async add(reading) {
    if (this.closed) throw new OutboxClosed('closed');
    const key = JSON.stringify([reading.buoy, reading.time]);
    let entry = this.entries.get(key);
    if (entry) {
      entry.reading = structuredClone(reading);
    } else {
      if (this.entries.size >= this.room) throw new OutboxFull('full');
      entry = { reading: structuredClone(reading), due: this.clock.now() + this.wait, ...Promise.withResolvers() };
      entry.promise.catch(() => {}); // whoever added it hears of the error by the promise of `add`
      this.entries.set(key, entry);
    }
    this.wake();
    return entry.promise;
  }

  async flush() {
    const all = [...this.sending, ...this.entries.values()];
    for (const entry of this.entries.values()) this.hurried.add(entry);
    this.wake();
    await Promise.allSettled(all.map(({ promise }) => promise));
  }

  close() {
    this.closed = true;
    return this.flush();
  }

  ready() {
    const [first] = this.entries.values();
    if (!first) return false;
    return this.entries.size >= this.size || this.clock.now() >= first.due || [...this.entries.values()].some((entry) => this.hurried.has(entry));
  }

  async loop() {
    for (;;) {
      while (!this.ready()) {
        const [first] = this.entries.values();
        const woken = Promise.withResolvers();
        this.wake = woken.resolve;
        const timer = first && this.clock.setTimeout(woken.resolve, first.due - this.clock.now());
        await woken.promise;
        if (first) this.clock.clearTimeout(timer);
      }
      await null;
      this.sending = [...this.entries].slice(0, this.size).map(([key, entry]) => {
        this.entries.delete(key);
        this.hurried.delete(entry);
        return entry;
      });
      this.batches += 1;
      const { ok, value } = await this.deliver({ id: this.batches, sentBy: 'loop', readings: this.sending.map(({ reading }) => reading) });
      for (const entry of [...this.sending].reverse()) entry[ok ? 'resolve' : 'reject'](value);
      this.sending = [];
    }
  }

  async deliver(batch) {
    let next = this.pause;
    for (let left = this.tries - 1; ; left -= 1) {
      try {
        return { ok: true, value: await this.send(batch) };
      } catch (error) {
        if (!left || error?.final) return { ok: false, value: error };
        await new Promise((resolve) => { this.clock.setTimeout(resolve, error?.retryAfter ?? next); });
        next *= 2;
      }
    }
  }
}
