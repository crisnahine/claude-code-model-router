import { stationTime } from './station-time.js';

/** Who is on duty. docs/duty.md has the rules, `data/duty.json` the names. */
export class Roster {
  constructor({ week, exceptions = {}, head }) {
    this.week = week;
    this.exceptions = exceptions;
    this.head = head;
  }

  onDuty(at) {
    const { date, day, time } = stationTime(at);
    const byDay = time >= '06:00:00' && time < '22:00:00';
    const turn = this.exceptions[date] ?? this.week[day];
    return byDay ? turn.day : turn.night;
  }
}
