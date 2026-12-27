import { DataError } from "./errors.js";

/** The price of an item for the quantity of a line. `tiers` has the cents per kilo by the kilos from which they hold. */
export function centsPerKg(item, kg) {
  const from = Object.keys(item.tiers)
    .sort()
    .reverse()
    .find((least) => kg >= Number(least));
  if (from === undefined) throw new DataError(`${item.id} has no price for ${kg} kg`);
  return item.tiers[from];
}

/** The value of an order in whole cents, without VAT. */
export function valueOf(order) {
  return order.lines.reduce((sum, line) => sum + Math.round(line.kg * line.centsPerKg), 0);
}
