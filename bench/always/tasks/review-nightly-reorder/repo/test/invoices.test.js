import assert from "node:assert/strict";
import test from "node:test";
import { differences } from "../src/invoices.js";
import { storeWith } from "./helpers.js";

const order = {
  id: "O-1",
  bakery: "harbour",
  supplier: "mill",
  status: "part-delivered",
  deliveryDay: "2026-12-10",
  lines: [
    { item: "rye", kg: 50, received: 50, centsPerKg: 90 },
    { item: "wheat", kg: 50, received: 25, centsPerKg: 70 },
  ],
};

test("an invoice is compared with what arrived", async () => {
  const store = storeWith({ orders: [order] });
  const lines = [{ item: "rye", cents: 4501 }, { item: "wheat", cents: 3500 }];
  assert.deepEqual(await differences(store, { order: "O-1", lines }), [{ item: "wheat", expected: 1750, charged: 3500 }]);
});

test("an item that isn't in the order is refused", async () => {
  const store = storeWith({ orders: [order] });
  const lines = [{ item: "butter", cents: 100 }];
  await assert.rejects(differences(store, { order: "O-1", lines }), { status: 400 });
});
