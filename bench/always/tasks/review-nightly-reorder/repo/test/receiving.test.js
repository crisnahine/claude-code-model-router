import assert from "node:assert/strict";
import test from "node:test";
import { receive } from "../src/receiving.js";
import { storeWith } from "./helpers.js";

const order = {
  id: "O-1",
  bakery: "harbour",
  supplier: "mill",
  status: "sent",
  deliveryDay: "2026-12-10",
  lines: [
    { item: "rye", kg: 50, received: 0, centsPerKg: 90 },
    { item: "wheat", kg: 25, received: 0, centsPerKg: 70 },
  ],
};

test("goods go into the stock, and the order is delivered with the last of them", async () => {
  const store = storeWith({ orders: [order], stock: [{ id: "harbour/rye", kg: 4 }] });
  assert.equal((await receive(store, "O-1", { item: "rye", kg: 50 })).status, "part-delivered");
  assert.equal((await receive(store, "O-1", { item: "wheat", kg: 30 })).status, "delivered");
  assert.equal((await store.get("stock", "harbour/rye")).kg, 54);
  assert.equal((await store.get("stock", "harbour/wheat")).kg, 30);
});

test("goods that weren't ordered are refused", async () => {
  const store = storeWith({ orders: [order] });
  await assert.rejects(receive(store, "O-1", { item: "butter", kg: 5 }), { status: 400 });
  await assert.rejects(receive(store, "O-1", { item: "rye", kg: 0 }), { status: 400 });
});
