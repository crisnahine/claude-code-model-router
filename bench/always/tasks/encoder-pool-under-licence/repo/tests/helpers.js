/** A box, a clock and the rest for the tests. They do at once whatever they are asked, unless a test tells them otherwise. */

export class FakeSession {
  constructor(box, id) {
    Object.assign(this, { box, id, closed: false, encoded: 0 });
  }

  async encode(bytes, format) {
    this.encoded += 1;
    await this.box.onEncode?.(this, bytes, format);
    return Buffer.from(`${format}:${bytes}`);
  }

  async check() {
    return !this.closed;
  }

  async close() {
    this.closed = true;
  }
}

export class FakeBox {
  sessions = [];

  async open() {
    const session = new FakeSession(this, this.sessions.length + 1);
    this.sessions.push(session);
    return session;
  }

  /** Those that nobody has closed. */
  get left() {
    return this.sessions.filter(({ closed }) => !closed);
  }
}

/** A clock that stands still until `pass` is called. */
export class FakeClock {
  time = 0;
  timers = new Set();

  now() {
    return this.time;
  }

  setTimeout(fn, ms) {
    const timer = { fn, at: this.time + ms };
    this.timers.add(timer);
    return timer;
  }

  clearTimeout(timer) {
    this.timers.delete(timer);
  }

  async pass(ms) {
    const until = this.time + ms;
    for (;;) {
      const [next] = [...this.timers].filter(({ at }) => at <= until).sort((a, b) => a.at - b.at);
      if (!next) break;
      this.timers.delete(next);
      this.time = Math.max(this.time, next.at);
      next.fn();
      await settled();
    }
    this.time = until;
    await settled();
  }
}

/** Lets everything run that can run by now. */
export async function settled() {
  for (let n = 0; n < 5; n++) await new Promise((done) => setImmediate(done));
}

export class FakeStore {
  files = new Map();

  constructor(sounds) {
    this.sounds = sounds;
  }

  async recordings(day) {
    return Object.keys(this.sounds).filter((id) => id.startsWith(day)).sort();
  }

  async sound(id) {
    if (!(id in this.sounds)) throw new Error(`there is no recording ${id}`);
    return Buffer.from(this.sounds[id]);
  }

  async write(name, bytes) {
    this.files.set(name, String(bytes));
  }
}

/** A programme whose blocks the test hands in with `play`, and `end` ends it. */
export class FakeProgramme {
  #blocks = [];
  #wake = () => {};
  #over = false;

  constructor(id) {
    this.id = id;
  }

  play(...blocks) {
    this.#blocks.push(...blocks);
    this.#wake();
  }

  end() {
    this.#over = true;
    this.#wake();
  }

  stop() {
    this.end();
  }

  async *blocks() {
    for (;;) {
      if (this.#blocks.length) yield Buffer.from(this.#blocks.shift());
      else if (this.#over) return;
      else await new Promise((wake) => { this.#wake = wake; });
    }
  }
}

export class FakePartner {
  got = [];

  constructor(format) {
    this.format = format;
  }

  async send(bytes) {
    if (this.gone) throw new Error('the partner has gone');
    this.got.push(String(bytes));
  }
}
