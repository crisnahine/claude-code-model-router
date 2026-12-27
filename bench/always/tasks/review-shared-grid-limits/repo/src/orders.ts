import type { Order } from "./types.ts";

/** The orders that we know, each in its latest revision. */
export class OrderBook {
  private readonly latest = new Map<string, Order>();

  /** Keeps an order, unless we have this revision or a later one (ORD-5). Says whether it was kept. */
  take(order: Order): boolean {
    const known = this.latest.get(order.id);
    if (known && known.revision >= order.revision) return false;
    this.latest.set(order.id, order);
    return true;
  }

  /** The orders that hold for a connection at a moment (ORD-3). */
  holding(connection: string, now: Date): Order[] {
    const moment = now.getTime();
    return [...this.latest.values()].filter((order) =>
      order.connection === connection && Date.parse(order.from) <= moment && (order.until === null || moment < Date.parse(order.until)));
  }

  /** The limit in percent that counts at a moment (ORD-4), or null if no order holds. */
  limitFor(connection: string, now: Date): number | null {
    const limits = this.holding(connection, now).map((order) => order.percent);
    return limits.length ? Math.min(...limits) : null;
  }
}
