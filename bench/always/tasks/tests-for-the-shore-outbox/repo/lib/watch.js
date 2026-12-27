/**
 * Follows one buoy: takes its readings as they come, puts them into the outbox and says when the office has missed one. There is
 * one watch for each buoy, and all of them share the outbox.
 */
export class Watch {
  constructor({ buoy, outbox, silence = 45 * 60_000, clock, tell }) {
    Object.assign(this, { buoy, outbox, silence, clock, tell, handed: 0, lost: 0, timer: null });
  }

  start() {
    this.#listen();
  }

  async heard(values) {
    this.#listen();
    try {
      await this.outbox.add({ buoy: this.buoy, ...values });
      this.handed += 1;
    } catch (error) {
      this.lost += 1;
      this.tell(`${this.buoy}: the reading of ${values.time} is lost: ${error.message}`);
    }
  }

  stop() {
    this.clock.clearTimeout(this.timer);
  }

  #listen() {
    this.clock.clearTimeout(this.timer);
    this.timer = this.clock.setTimeout(() => this.tell(`${this.buoy} has been silent for ${this.silence / 60_000} minutes`), this.silence);
  }
}
