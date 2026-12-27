import { Alarms } from "../src/alarms.ts";
import { Dispatcher } from "../src/dispatcher.ts";
import { ControllerSilent } from "../src/errors.ts";
import type { Journal } from "../src/journal.ts";
import { Metrics } from "../src/metrics.ts";
import { OrderBook } from "../src/orders.ts";
import { Registry } from "../src/parks.ts";
import { Sender } from "../src/sender.ts";
import type { Connection, JournalEntry, Order, Park } from "../src/types.ts";

export function park(id: string, more: Partial<Park> = {}): Park {
  return { id, name: id, peakKw: 1000, acKw: 1000, rank: 1, inService: true, controller: "http://127.0.0.1:1", ...more };
}

export function connection(id: string, ...parks: Park[]): Connection {
  return { id, operator: "Test Grid", parks };
}

export function order(id: string, percent: number, more: Partial<Order> = {}): Order {
  return { id, revision: 1, connection: "C", percent, from: "2026-11-03T09:00:00Z", until: "2026-11-03T12:00:00Z", ...more };
}

export const at = (time: string) => new Date(`2026-11-03T${time}Z`);

/** Everything but the server, with a link and a journal that only remember. Parks in `silent` don't answer. */
export function plant(...connections: Connection[]) {
  const sent: [string, number | null][] = [];
  const silent = new Set<string>();
  const entries: JournalEntry[] = [];
  const alarms: string[] = [];
  const link = {
    async set(to: Park, kw: number | null) {
      if (silent.has(to.id)) throw new ControllerSilent(to.id);
      sent.push([to.id, kw]);
    },
  };
  const journal = { write: async (entry: JournalEntry) => void entries.push(entry) } as unknown as Journal;
  const [registry, orders] = [new Registry(connections), new OrderBook()];
  const sender = new Sender(journal, link, new Metrics());
  const dispatcher = new Dispatcher(registry, orders, sender, new Alarms((line) => alarms.push(line)));
  return { registry, orders, sender, dispatcher, sent, silent, entries, alarms };
}
