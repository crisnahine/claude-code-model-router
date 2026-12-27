/** Each step brings the data from the version of its index to the next one. The steps before the first are long gone. */
const STEPS = [
  /** 0 to 1: usage in kilos and not in bags. */
  (data) => {
    for (const record of Object.values(data.usage ?? {})) {
      if (record.bags === undefined) continue;
      record.kg = record.bags * record.bagKg;
      delete record.bags;
      delete record.bagKg;
    }
  },
  /** 1 to 2: an order has lines, and an item has a price for each quantity. What there was becomes the only one. An order
   * that was "new" hadn't gone to its supplier yet, which is "approved" now. */
  (data) => {
    for (const order of Object.values(data.orders ?? {})) {
      const { item, kg, received, centsPerKg } = order;
      order.lines = [{ item, kg, received, centsPerKg }];
      if (order.status === "new") order.status = "approved";
      delete order.item;
      delete order.kg;
      delete order.received;
      delete order.centsPerKg;
    }
    for (const item of Object.values(data.items ?? {})) {
      item.tiers = { 0: item.centsPerKg };
      delete item.centsPerKg;
    }
  },
];

export const VERSION = STEPS.length;

/** The data in the form of this version. Data without a version is new: it has the form of today. */
export function migrate(data) {
  const from = data.version ?? (Object.keys(data).length === 0 ? VERSION : 0);
  if (from > VERSION) throw new Error(`the data has version ${from}, and this program knows ${VERSION}`);
  const migrated = structuredClone(data);
  for (const step of STEPS.slice(from)) step(migrated);
  return { ...migrated, version: VERSION };
}
