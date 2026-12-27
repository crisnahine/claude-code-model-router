import { BadOrder } from "./errors.ts";
import type { Order } from "./types.ts";

const MOMENT = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/;

/** The order in a message, or BadOrder if it isn't as docs/orders.md says. */
export function parseOrder(text: string): Order {
  let data: any;
  try {
    data = JSON.parse(text);
  } catch {
    throw new BadOrder("the message is not JSON");
  }
  if (data === null || typeof data !== "object") throw new BadOrder("the message is no object");
  const { id, revision, connection, percent, from, until } = data;
  if (typeof id !== "string" || !id) throw new BadOrder("id is missing");
  if (!Number.isInteger(revision) || revision < 1) throw new BadOrder("revision is not a whole number from 1");
  if (typeof connection !== "string" || !connection) throw new BadOrder("connection is missing");
  if (!Number.isInteger(percent) || percent < 0 || percent > 100) throw new BadOrder("percent is not a whole number from 0 to 100");
  if (!isMoment(from)) throw new BadOrder("from is not a time in UTC");
  if (until !== null && !isMoment(until)) throw new BadOrder("until is neither a time in UTC nor null");
  if (until !== null && until <= from) throw new BadOrder("until is not after from");
  return { id, revision, connection, percent, from, until };
}

function isMoment(value: unknown): value is string {
  return typeof value === "string" && MOMENT.test(value) && !Number.isNaN(Date.parse(value));
}
