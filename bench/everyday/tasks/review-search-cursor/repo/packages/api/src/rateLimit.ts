/** Counts the requests of the running minute, for each shop and address. */
export class RateLimit {
  readonly #most: number;
  #minute = -1;
  #counts = new Map<string, number>();

  constructor(most: number) {
    this.#most = most;
  }

  /** The seconds to wait, or 0 when the request may go on. */
  check(who: string, now: Date): number {
    const seconds = Math.floor(now.getTime() / 1000);
    const minute = Math.floor(seconds / 60);
    if (minute !== this.#minute) {
      this.#minute = minute;
      this.#counts.clear();
    }
    const count = (this.#counts.get(who) ?? 0) + 1;
    this.#counts.set(who, count);
    return count > this.#most ? 60 - (seconds % 60) : 0;
  }
}
