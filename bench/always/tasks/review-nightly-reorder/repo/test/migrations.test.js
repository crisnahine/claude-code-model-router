import assert from "node:assert/strict";
import test from "node:test";
import { migrate, VERSION } from "../src/migrations.js";

test("usage in bags becomes kilos", () => {
  const { usage, version } = migrate({ usage: { a: { id: "a", bags: 3, bagKg: 25 }, b: { id: "b", kg: 7 } } });
  assert.deepEqual(usage, { a: { id: "a", kg: 75 }, b: { id: "b", kg: 7 } });
  assert.equal(version, VERSION);
});

test("an order gets lines and an item gets tiers", () => {
  const order = { id: "O-1", supplier: "mill", item: "rye", kg: 50, received: 25, centsPerKg: 90 };
  const orders = { "O-1": { ...order, status: "part-delivered" }, "O-2": { ...order, id: "O-2", status: "new" } };
  const migrated = migrate({ version: 1, orders, items: { rye: { id: "rye", centsPerKg: 90 } } });
  assert.deepEqual(migrated.orders["O-1"], {
    id: "O-1",
    supplier: "mill",
    status: "part-delivered",
    lines: [{ item: "rye", kg: 50, received: 25, centsPerKg: 90 }],
  });
  assert.equal(migrated.orders["O-2"].status, "approved");
  assert.deepEqual(migrated.items.rye, { id: "rye", tiers: { 0: 90 } });
});

test("data of a later version is refused, and new data has this one", () => {
  assert.throws(() => migrate({ version: VERSION + 1 }), /has version/);
  assert.deepEqual(migrate({}), { version: VERSION });
});
