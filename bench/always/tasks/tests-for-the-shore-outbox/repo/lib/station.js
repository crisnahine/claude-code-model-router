import { computerClock } from './clock.js';
import { office } from './office.js';
import { Outbox } from './outbox.js';
import { readLine } from './readings.js';
import { Watch } from './watch.js';

/** All that runs in the station: a watch for each buoy, and the one outbox that they share. */
export class Station {
  constructor({ url, key, buoys, outbox = {}, clock = computerClock, fetch, tell = console.error }) {
    this.outbox = new Outbox({ send: office({ url, key, fetch }), clock, ...outbox });
    this.watches = new Map(buoys.map((buoy) => [buoy, new Watch({ buoy, outbox: this.outbox, clock, tell })]));
    this.tell = tell;
  }

  start() {
    for (const watch of this.watches.values()) watch.start();
  }

  line(text) {
    const reading = readLine(text);
    const watch = reading && this.watches.get(reading.buoy);
    if (!watch) return this.tell(`nobody knows what this is: ${text}`);
    const { buoy, ...values } = reading;
    return watch.heard(values);
  }

  async stop() {
    for (const watch of this.watches.values()) watch.stop();
    await this.outbox.close();
  }
}
