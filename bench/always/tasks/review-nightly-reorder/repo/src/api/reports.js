import { differences } from "../invoices.js";
import { requireBakery, requirePurchasing } from "./rights.js";

/** POST /invoices: compares an invoice with what arrived. */
export async function checkInvoice({ store }, { user, body }) {
  requirePurchasing(user);
  return { differences: await differences(store, body) };
}

/** GET /stock/:bakery */
export async function stockOf({ store }, { user, id: bakery }) {
  requireBakery(user, bakery);
  const stock = await store.all("stock");
  return stock
    .filter((record) => record.id.startsWith(`${bakery}/`))
    .map((record) => ({ item: record.id.slice(bakery.length + 1), kg: record.kg }));
}
