/** Listens for silence. docs/dead-air.md has what it promises. */

const DEFAULTS = { quiet: -48, after: 15_000, clear: 3_000, remind: 120_000, gap: 5_000, planned: [] };

export class DeadAirWatch {
  #options;
  /** The reading that counts at the moment, `{ at, quiet }`. */
  #last = null;
  /** When the silence began that is going on, and when it was told. */
  #since = null;
  #alarmAt = null;
  /** When the sound began that may be the end of it. */
  #soundAt = null;
  #remindAt = null;

  constructor(options = {}) {
    this.#options = { ...DEFAULTS, ...options };
  }

  /** Whether there is an alarm that is not over. */
  get alarm() {
    return this.#alarmAt !== null;
  }

  /** Takes a reading and gives what has happened up to then. */
  level(at, db) {
    if (typeof db !== 'number' || Number.isNaN(db)) throw new TypeError(`${db} is no level`);
    if (this.#last && at < this.#last.at) throw new RangeError(`${at} is before the last reading`);
    const events = [];
    if (this.#last) {
      for (const span of this.#spans(at)) {
        if (span.quiet) this.#silent(span.from, span.to, events);
        else this.#loud(span.from, span.to, events);
      }
    }
    this.#last = { at, quiet: db < this.#options.quiet };
    return events;
  }

  /** The time since the last reading, cut where quiet and sound may change without one. */
  #spans(until) {
    const { gap, planned } = this.#options;
    const { at, quiet } = this.#last;
    const cuts = [at, at + gap, until, ...planned.flatMap(({ from, to }) => [from, to])]
      .filter((time) => time >= at && time <= until)
      .sort((a, b) => a - b);
    const spans = [];
    for (let n = 1; n < cuts.length; n++) {
      const [from, to] = [cuts[n - 1], cuts[n]];
      if (from === to) continue;
      const meant = planned.some((one) => from >= one.from && from < one.to);
      spans.push({ from, to, quiet: !meant && (quiet || from >= at + gap) });
    }
    return spans;
  }

  #silent(from, to, events) {
    const { after, remind } = this.#options;
    this.#since ??= from;
    this.#soundAt = null;
    if (this.#alarmAt === null) {
      const at = Math.max(this.#since + after, from);
      if (at > to) return;
      this.#alarmAt = at;
      this.#remindAt = at + remind;
      events.push(this.#event('silence', at));
    }
    while (remind > 0 && this.#remindAt <= to) {
      if (this.#remindAt >= from) events.push(this.#event('still', this.#remindAt));
      this.#remindAt += remind;
    }
  }

  #loud(from, to, events) {
    if (this.#since === null) return;
    this.#soundAt ??= from;
    if (to - this.#soundAt < this.#options.clear) return;
    if (this.alarm) events.push(this.#event('sound', this.#soundAt));
    this.#since = null;
    this.#alarmAt = null;
    this.#soundAt = null;
  }

  #event(type, at) {
    const since = this.#since;
    if (type === 'sound') return { type, at, since, lasted: at - since, text: `sound is back after ${(at - since) / 1000} s` };
    return { type, at, since, text: `silent for ${(at - since) / 1000} s` };
  }
}
