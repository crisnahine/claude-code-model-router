import { setImmediate } from 'node:timers/promises';

/** Waits until all has happened that can happen without time going by. */
export async function settle() {
  for (let turn = 0; turn < 20; turn += 1) await setImmediate();
}

/** A clock that stands still until a test lets time go by. */
export class TestClock {
  #now = 0;
  #timers = new Map();
  #last = 0;

  now() {
    return this.#now;
  }

  setTimeout(run, ms) {
    this.#last += 1;
    this.#timers.set(this.#last, { at: this.#now + Math.max(0, ms), run });
    return this.#last;
  }

  clearTimeout(timer) {
    this.#timers.delete(timer);
  }

  /** How many timers are set. */
  get timers() {
    return this.#timers.size;
  }

  /** Lets time go by. Each timer runs when it's due, and all that follows from it comes before the next one. */
  async advance(ms) {
    const end = this.#now + ms;
    await settle();
    for (;;) {
      const [next] = [...this.#timers].filter(([, { at }]) => at <= end).sort(([a, one], [b, other]) => one.at - other.at || a - b);
      if (!next) break;
      const [timer, { at, run }] = next;
      this.#timers.delete(timer);
      this.#now = Math.max(this.#now, at);
      run();
      await settle();
    }
    this.#now = end;
  }
}

/** Stands in for the weather office. Each request stays open until the test answers it. */
export class TestOffice {
  /** All requests so far: `{ batch, accept(receipt), refuse(error) }`. `batch` is as it was when it was sent. */
  requests = [];

  send = (batch) => new Promise((accept, refuse) => {
    this.requests.push({ batch: structuredClone(batch), accept, refuse });
  });

  get last() {
    return this.requests.at(-1);
  }
}
