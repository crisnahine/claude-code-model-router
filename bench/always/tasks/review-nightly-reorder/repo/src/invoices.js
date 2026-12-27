import { RequestError } from "./errors.js";
import { orderOf } from "./orders.js";

/** A cent for each line may differ, since suppliers round in their own way. */
const TOLERANCE_CENTS = 1;

/**
 * Compares the lines of an invoice, each with an item and its cents, with what arrived for the order. Returns the items
 * for which we were charged something else, with both amounts.
 */
export async function differences(store, { order: id, lines }) {
  if (!Array.isArray(lines)) throw new RequestError(400, "an invoice has lines");
  const order = await orderOf(store, id);
  const charged = new Map();
  for (const line of lines) {
    if (!Number.isFinite(line?.cents)) throw new RequestError(400, `not an amount: ${line?.cents}`);
    charged.set(line.item, (charged.get(line.item) ?? 0) + line.cents);
  }
  for (const item of charged.keys()) {
    if (!order.lines.some((line) => line.item === item)) throw new RequestError(400, `${id} has no ${item}`);
  }
  return order.lines
    .map((line) => ({
      item: line.item,
      expected: Math.round(line.received * line.centsPerKg),
      charged: charged.get(line.item) ?? 0,
    }))
    .filter(({ expected, charged: cents }) => Math.abs(expected - cents) > TOLERANCE_CENTS);
}
