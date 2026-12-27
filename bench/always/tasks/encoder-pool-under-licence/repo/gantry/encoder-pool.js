/** A stopgap. docs/encoder-pool.md has what this has to become. */
export class EncoderPool {
  #box;
  #free = [];

  constructor({ box }) {
    this.#box = box;
  }

  /** Promises a session, one that was given back or a new one. */
  async borrow() {
    return this.#free.pop() ?? this.#box.open();
  }

  giveBack(session) {
    this.#free.push(session);
  }

  /** For a session that has failed. */
  drop(session) {
    session.close().catch(() => {});
  }

  async close() {
    await Promise.allSettled(this.#free.splice(0).map((session) => session.close()));
  }
}
