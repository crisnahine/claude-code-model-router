/** What the gateway sent for one quarter hour. */
export interface Sent {
  wh: number;
  doubtful: boolean;
}

/** Everything that the gateway sent for a point, by quarter hour. */
export class Profile {
  private readonly rows: Map<number, Sent>;

  constructor(rows: Iterable<[number, Sent]> = []) {
    this.rows = new Map(rows);
  }

  /** What was sent for a quarter hour, doubtful or not. */
  sent(start: number): Sent | undefined {
    return this.rows.get(start);
  }

  /** The value of a quarter hour, or undefined if it is missing. A doubtful one is no value. */
  value(start: number): number | undefined {
    const sent = this.rows.get(start);
    return sent && !sent.doubtful ? sent.wh : undefined;
  }

  put(start: number, sent: Sent): void {
    this.rows.set(start, sent);
  }

  /** The quarter hours that have a value, from the first to the last. */
  starts(): number[] {
    return this.entries().filter(([, sent]) => !sent.doubtful).map(([start]) => start);
  }

  /** Every row, from the first to the last. */
  entries(): [number, Sent][] {
    return [...this.rows].sort(([a], [b]) => a - b);
  }
}
