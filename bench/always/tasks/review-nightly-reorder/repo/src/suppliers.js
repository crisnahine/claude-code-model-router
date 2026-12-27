import { DataError } from "./errors.js";

/** What holds for a supplier whose `terms` don't say anything else (docs/suppliers.md). */
const DEFAULT_TERMS = {
  leadDays: 1,
  deliversOn: [1, 2, 3, 4, 5, 6],
  minOrderCents: 0,
  approvalCents: 50000,
};

export async function supplierOf(store, id) {
  const supplier = await store.get("suppliers", id);
  if (supplier === undefined) throw new DataError(`no such supplier: ${id}`);
  return supplier;
}

/** The terms of a supplier, complete. */
export function termsOf(supplier) {
  return Object.assign(DEFAULT_TERMS, supplier.terms);
}
