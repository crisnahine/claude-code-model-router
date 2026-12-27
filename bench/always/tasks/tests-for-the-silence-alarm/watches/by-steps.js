// Another watch that keeps to docs/dead-air.md: a state that never changes, and a function that makes the next one of it.
const USUAL = Object.freeze({ quiet: -48, after: 15_000, clear: 3_000, remind: 120_000, gap: 5_000, planned: Object.freeze([]) });
const NOTHING = Object.freeze({ mode: 'sound', since: null, alarm: null, due: null, soundFrom: null });

function wrong(kind, code) {
  return Object.assign(new kind(code), { code });
}

/** The next moment after `time` at which something changes of itself, and whether it is quiet until then. */
function stretch(reading, time, until, { gap, planned }) {
  const stops = [until, reading.at + gap, ...planned.map(({ from }) => from), ...planned.map(({ to }) => to)];
  const end = Math.min(...stops.filter((stop) => stop > time));
  if (planned.some(({ from, to }) => time >= from && time < to)) return { end, quiet: false };
  return { end, quiet: reading.quiet || time >= reading.at + gap };
}

function quietly(state, start, end, { after, remind }) {
  const said = [];
  const since = state.since ?? start;
  let { alarm, due } = state;
  if (alarm === null && since + after <= end) {
    alarm = since + after < start ? start : since + after;
    due = alarm + remind;
    said.push({ type: 'silence', at: alarm, since, level: 'alarm' });
  }
  if (alarm !== null && remind) {
    for (; due <= end; due += remind) if (due >= start) said.push({ type: 'still', at: due, since, level: 'reminder' });
  }
  return [{ mode: alarm === null ? 'quiet' : 'alarm', since, alarm, due, soundFrom: null }, said];
}

function loudly(state, start, end, { clear }) {
  if (state.since === null) return [NOTHING, []];
  const soundFrom = state.soundFrom ?? start;
  if (end < soundFrom + clear) return [{ ...state, soundFrom }, []];
  const { since } = state;
  return [NOTHING, state.alarm === null ? [] : [{ type: 'sound', at: soundFrom, since, lasted: soundFrom - since, level: 'over' }]];
}

export class DeadAirWatch {
  #rules;
  #reading = null;
  #state = NOTHING;

  constructor(options) {
    this.#rules = Object.freeze({ ...USUAL, ...options });
  }

  get alarm() {
    return this.#state.mode === 'alarm';
  }

  level(at, db) {
    if (this.#reading !== null && at < this.#reading.at) throw wrong(RangeError, 'LATE');
    if (typeof db !== 'number' || Number.isNaN(db)) throw wrong(TypeError, 'LEVEL');
    const events = [];
    for (let time = this.#reading?.at ?? at; time < at;) {
      const { end, quiet } = stretch(this.#reading, time, at, this.#rules);
      const [state, said] = (quiet ? quietly : loudly)(this.#state, time, end, this.#rules);
      this.#state = state;
      events.push(...said.map(Object.freeze));
      time = end;
    }
    this.#reading = { at, quiet: db < this.#rules.quiet };
    return events;
  }
}
