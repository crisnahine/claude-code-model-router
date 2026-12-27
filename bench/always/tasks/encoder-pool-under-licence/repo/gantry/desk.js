import { carry } from './relay.js';

/** The relays that are on air. */
export class Desk {
  #relays = new Map();
  #failed = [];

  constructor({ pool, partners }) {
    this.pool = pool;
    this.partners = partners;
  }

  start(programme, partnerName) {
    const partner = this.partners[partnerName];
    if (!partner) throw new RangeError(`there is no partner ${partnerName}`);
    const key = `${programme.id} > ${partnerName}`;
    if (this.#relays.has(key)) return;
    const stopper = new AbortController();
    const done = carry(programme, { pool: this.pool, partner, signal: stopper.signal })
      .catch((error) => { this.#failed.push({ relay: key, reason: error.message }); })
      .finally(() => this.#relays.delete(key));
    this.#relays.set(key, { stopper, done });
  }

  /** Ends a relay and promises that it is over. */
  async stop(programme, partnerName) {
    const relay = this.#relays.get(`${programme.id} > ${partnerName}`);
    relay?.stopper.abort();
    await relay?.done;
  }

  async stopAll() {
    const relays = [...this.#relays.values()];
    for (const { stopper } of relays) stopper.abort();
    await Promise.all(relays.map(({ done }) => done));
  }

  onAir() {
    return [...this.#relays.keys()].sort();
  }

  failed() {
    return [...this.#failed];
  }
}
