import { stationTime } from './station-time.js';

const LONGEST = 160;

function length(ms) {
  const seconds = Math.round(ms / 1000);
  return seconds < 60 ? `${seconds} s` : `${Math.floor(seconds / 60)} min ${seconds % 60} s`;
}

/** Makes calls of the watch's events: `{ to: [...], text }`. It remembers who was called for the silence that is going on. */
export class Calls {
  #roster;
  #called = new Set();
  #reminders = 0;

  constructor(roster) {
    this.#roster = roster;
  }

  for({ type, at, since, lasted }) {
    const { time } = stationTime(since);
    if (type === 'sound') {
      const to = [...this.#called];
      this.#called.clear();
      this.#reminders = 0;
      return { to, text: `Sound is back. It was silent from ${time} for ${length(lasted)}.`.slice(0, LONGEST) };
    }
    const to = [this.#roster.onDuty(at)];
    if (type === 'still' && ++this.#reminders > 1 && !to.includes(this.#roster.head)) to.push(this.#roster.head);
    for (const one of to) this.#called.add(one);
    const text = type === 'silence' ? `Radio Marram is silent since ${time}.` : `Still silent, since ${time}: ${length(at - since)}.`;
    return { to, text: text.slice(0, LONGEST) };
  }
}
