// Another watch that keeps to docs/dead-air.md: it writes down when it was quiet and when there was sound, and reads the events from that each time.
export class DeadAirWatch {
  constructor({ quiet = -48, after = 15e3, clear = 3e3, remind = 12e4, gap = 5e3, planned = [] } = {}) {
    this.rules = { quiet, after, clear, remind, gap, planned };
    this.reading = null;
    this.spells = []; // `{ from, to, quiet }`, sound and quiet in turn, from the beginning on
    this.told = 0;
    this.alarm = false;
  }

  level(at, db) {
    if (this.reading && at < this.reading.at) throw new RangeError('time goes backwards');
    if (!(typeof db === 'number' && db === db)) throw new TypeError('not a level');
    if (this.reading) this.writeDown(at);
    const all = this.read();
    const news = all.slice(this.told);
    this.told = all.length;
    if (news.length) this.alarm = news.at(-1).type !== 'sound';
    this.reading = { at, db };
    return news;
  }

  writeDown(until) {
    const { quiet, gap, planned } = this.rules;
    const { at, db } = this.reading;
    const times = [at, until, at + gap, ...planned.flatMap(({ from, to }) => [from, to])];
    const cuts = [...new Set(times)].filter((time) => time >= at && time <= until).sort((a, b) => a - b);
    cuts.slice(0, -1).forEach((from, n) => {
      const meant = planned.some((one) => one.from <= from && from < one.to);
      const isQuiet = !meant && (db < quiet || from - at >= gap);
      if (this.spells.at(-1)?.quiet === isQuiet) this.spells.at(-1).to = cuts[n + 1];
      else this.spells.push({ from, to: cuts[n + 1], quiet: isQuiet });
    });
  }

  read() {
    const { after, clear, remind } = this.rules;
    const silences = [];
    let going = null;
    for (const { from, to, quiet } of this.spells) {
      if (quiet) {
        going ??= { since: from, parts: [], end: null };
        if (!going.parts.length) silences.push(going);
        going.parts.push({ from, to });
      } else if (going && to - from >= clear) {
        going.end = from;
        going = null;
      }
    }
    return silences.flatMap(({ since, parts, end }, number) => {
      const part = parts.find(({ to }) => to >= since + after);
      if (!part) return [];
      const alarm = Math.max(part.from, since + after);
      const events = [{ type: 'silence', at: alarm }];
      for (let at = alarm + remind; remind && at <= parts.at(-1).to; at += remind) {
        if (parts.some(({ from, to }) => from <= at && at <= to)) events.push({ type: 'still', at });
      }
      if (end !== null) events.push({ type: 'sound', at: end, lasted: end - since });
      return events.map((event) => ({ number, since, ...event }));
    });
  }
}
