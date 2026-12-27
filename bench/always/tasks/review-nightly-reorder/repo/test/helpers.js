import { Store } from "../src/store.js";
import { VERSION } from "../src/migrations.js";

const byId = (records) => Object.fromEntries(records.map((record) => [record.id, record]));

/** A store with two bakeries, two suppliers and three items. `more` has further records by collection, as lists. */
export function storeWith(more = {}) {
  const data = {
    bakeries: [{ id: "harbour", name: "Harbour" }, { id: "weirside", name: "Weirside" }],
    suppliers: [
      { id: "dairy", name: "Dairy", email: "orders@dairy.example", terms: { deliversOn: [2, 5], leadDays: 1 } },
      { id: "mill", name: "Mill", email: "orders@mill.example", terms: { deliversOn: [1, 4], leadDays: 2 } },
    ],
    items: [
      { id: "butter", name: "Butter", supplier: "dairy", packKg: 5, safetyKg: 10, tiers: { 0: 900, 50: 850 } },
      { id: "rye", name: "Rye flour", supplier: "mill", packKg: 25, safetyKg: 50, tiers: { 0: 90, 500: 80 } },
      { id: "wheat", name: "Wheat flour", supplier: "mill", packKg: 25, safetyKg: 50, tiers: { 0: 70, 500: 60 } },
    ],
  };
  for (const [collection, records] of Object.entries(more)) data[collection] = [...(data[collection] ?? []), ...records];
  const collections = Object.entries(data).map(([name, records]) => [name, byId(records)]);
  return new Store({ version: VERSION, ...Object.fromEntries(collections) });
}

/** A mailer that keeps what it is given. */
export function mailbox() {
  const mails = [];
  return { mails, send: async (mail) => void mails.push(mail) };
}

export const clockAt = (instant) => ({ now: () => new Date(instant) });

export const PURCHASING = { name: "Ylva", role: "purchasing" };
export const HARBOUR = { name: "Joost", role: "head-baker", bakery: "harbour" };
