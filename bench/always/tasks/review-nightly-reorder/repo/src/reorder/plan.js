import { DataError } from "../errors.js";
import { stillToCome } from "../orders.js";
import { centsPerKg } from "../prices.js";
import { SETTINGS } from "../settings.js";
import { addDays, weekday } from "../time.js";
import { expectedUse } from "../usage.js";

/** The first day from `day` on on which a supplier with these terms delivers. */
function deliveryFrom(day, { deliversOn }) {
  let found = day;
  while (!deliversOn.includes(weekday(found))) found = addDays(found, 1);
  return found;
}

/** The day on which an order of today arrives, and the day of the delivery after it. */
export function deliveriesAfter(today, terms) {
  const first = deliveryFrom(addDays(today, terms.leadDays), terms);
  return { first, second: deliveryFrom(addDays(first, 1), terms) };
}

/** The kilos of an item that a bakery has to order today, in whole packs. 0 if there is enough. */
export async function kilosToOrder(store, bakery, item, today, terms) {
  if (!(item.packKg > 0)) throw new DataError(`${item.id} has no packKg`);
  const { second } = deliveriesAfter(today, terms);
  let need = (item.safetyKg ?? 0) * (SETTINGS.safetyFactor[bakery] ?? 1);
  // The second delivery comes after the baking of its day, so that day has to be covered too.
  for (let day = today; day <= second; day = addDays(day, 1)) {
    need += await expectedUse(store, bakery, item.id, day, today);
  }
  const stock = (await store.get("stock", `${bakery}/${item.id}`))?.kg ?? 0;
  const missing = need - stock - (await stillToCome(store, bakery, item.id));
  if (missing <= 0) return 0;
  // Sums of kilos end in ...0001 now and then. That is no reason for another pack.
  return Math.ceil(missing / item.packKg - 1e-6) * item.packKg;
}

/** The lines of the order from a supplier for a bakery today. */
export async function linesFor(store, bakery, items, today, terms) {
  const lines = [];
  for (const item of items) {
    const kg = await kilosToOrder(store, bakery, item, today, terms);
    if (kg > 0) lines.push({ item: item.id, kg, centsPerKg: centsPerKg(item, kg) });
  }
  return lines;
}
