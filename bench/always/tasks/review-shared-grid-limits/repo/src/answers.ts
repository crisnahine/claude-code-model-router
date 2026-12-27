import type { OrderBook } from "./orders.ts";
import type { Registry } from "./parks.ts";
import type { Sender } from "./sender.ts";
import type { Order, Outcome } from "./types.ts";

export interface Answer {
  id: string;
  revision: number;
  state: "accepted" | "partly" | "failed";
  silent: string[];
}

/** The answer to an order after its round (ANS-1, ANS-2). */
export function answerTo(order: Order, outcomes: Outcome[]): Answer {
  const silent = outcomes.filter((outcome) => !outcome.taken).map((outcome) => outcome.park);
  const state = silent.length === 0 ? "accepted" : silent.length < outcomes.length ? "partly" : "failed";
  return { id: order.id, revision: order.revision, state, silent };
}

/** What the status page shows (ANS-4). */
export function status(registry: Registry, orders: OrderBook, sender: Sender, now: Date): object[] {
  return registry.connections.map((connection) => ({
    connection: connection.id,
    limit: orders.limitFor(connection.id, now),
    parks: connection.parks.map((park) => ({ park: park.id, kw: sender.lastTaken(park) })),
  }));
}
