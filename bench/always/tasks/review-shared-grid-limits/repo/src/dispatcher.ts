import type { Alarms } from "./alarms.ts";
import { ControllerSilent } from "./errors.ts";
import type { OrderBook } from "./orders.ts";
import { type Registry, installedKw } from "./parks.ts";
import type { Sender } from "./sender.ts";
import { share } from "./share.ts";
import { Turns } from "./turns.ts";
import type { Connection, Outcome, Park } from "./types.ts";

/** Brings the parks in line with the orders. */
export class Dispatcher {
  private readonly registry: Registry;
  private readonly orders: OrderBook;
  private readonly sender: Sender;
  private readonly alarms: Alarms;
  private readonly turns = new Turns();
  /** The connections whose parks have a set point from us and no release since. */
  private readonly throttled = new Set<string>();

  constructor(registry: Registry, orders: OrderBook, sender: Sender, alarms: Alarms) {
    this.registry = registry;
    this.orders = orders;
    this.sender = sender;
    this.alarms = alarms;
  }

  /** A round for every connection (SND-2, OPS-6). */
  async all(now: Date): Promise<void> {
    await Promise.all(this.registry.connections.map(async (connection) => {
      try {
        await this.round(connection, now);
      } catch (error) {
        this.alarms.raise(`round for ${connection.id} failed: ${(error as Error).message}`);
      }
    }));
  }

  /** A round for one connection, once those before it are through. Returns who took what they were sent. */
  round(connection: Connection, now: Date): Promise<Outcome[]> {
    return this.turns.run(connection.id, async () => {
      const limit = this.orders.limitFor(connection.id, now);
      if (!limit) return this.release(connection, now);
      const setPoints = share(connection.parks, (installedKw(connection) * limit) / 100);
      this.throttled.add(connection.id);
      return this.sendAll(connection, (park) => setPoints.get(park.id)!, now);
    });
  }

  /** Lets the parks deliver what they can, if they were throttled. Those that were silent get it again next time (SND-6). */
  private async release(connection: Connection, now: Date): Promise<Outcome[]> {
    if (!this.throttled.has(connection.id)) return [];
    const outcomes = await this.sendAll(connection, () => null, now);
    if (outcomes.every((outcome) => outcome.taken)) this.throttled.delete(connection.id);
    return outcomes;
  }

  /** Serves the parks one after the other (SND-5). */
  private async sendAll(connection: Connection, kwFor: (park: Park) => number | null, now: Date): Promise<Outcome[]> {
    const taken = new Set<string>();
    try {
      for (const park of connection.parks) {
        await this.sender.send(connection, park, kwFor(park), now);
        taken.add(park.id);
      }
    } catch (error) {
      if (!(error instanceof ControllerSilent)) throw error;
      this.alarms.raise(`${error.park} at ${connection.id} is silent`);
    }
    return connection.parks.map((park) => ({ park: park.id, taken: taken.has(park.id) }));
  }
}
