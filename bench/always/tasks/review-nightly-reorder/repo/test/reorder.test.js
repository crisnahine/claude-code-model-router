import assert from "node:assert/strict";
import test from "node:test";
import { reorder } from "../src/reorder/run.js";
import { clockAt, mailbox, storeWith } from "./helpers.js";

const MONDAY = clockAt("2026-12-07T09:00:00Z");
const MONDAYS = ["2026-11-09", "2026-11-16", "2026-11-23", "2026-11-30"];

/** 40 kg of rye on each of the last four Mondays at the harbour. */
const usage = MONDAYS.map((day) => ({ id: `harbour/rye/${day}`, kg: 40 }));
const plenty = ["harbour/butter", "harbour/wheat", "weirside/butter", "weirside/rye", "weirside/wheat"];
const stock = plenty.map((id) => ({ id, kg: 900 }));

test("a bakery gets what it needs up to the second delivery, in whole packs", async () => {
  const store = storeWith({ usage, stock: [...stock, { id: "harbour/rye", kg: 20 }] });
  const mailer = mailbox();
  const report = await reorder({ store, mailer, clock: MONDAY });
  assert.equal(report.made.length, 1);
  const [order] = await store.all("orders");
  // Two Mondays of 40 kg and 50 kg for safety, less 20 kg in stock.
  assert.deepEqual(order.lines, [{ item: "rye", kg: 125, centsPerKg: 90, received: 0 }]);
  assert.equal(order.deliveryDay, "2026-12-10");
  assert.equal(order.status, "sent");
  assert.deepEqual(
    mailer.mails.map((mail) => mail.to),
    ["orders@mill.example", "purchasing@brackenloaf.example"],
  );
  assert.match(mailer.mails[0].text, /rye {2}125 kg at € 0\.90 a kilo/);
});

test("what is on its way isn't ordered again", async () => {
  const lines = [{ item: "rye", kg: 125, received: 0, centsPerKg: 90 }];
  const order = { id: "O-900", bakery: "harbour", supplier: "mill", status: "sent", deliveryDay: "2026-12-07", lines };
  const store = storeWith({ usage, orders: [order], stock: [...stock, { id: "harbour/rye", kg: 20 }] });
  const report = await reorder({ store, mailer: mailbox(), clock: MONDAY });
  assert.deepEqual(report.made, []);
});

test("Weirside keeps twice the safety stock", async () => {
  const noRye = stock.filter(({ id }) => id !== "weirside/rye");
  const store = storeWith({ stock: [...noRye, { id: "harbour/rye", kg: 900 }] });
  await reorder({ store, mailer: mailbox(), clock: MONDAY });
  const [order] = await store.all("orders");
  assert.deepEqual([order.bakery, order.lines[0].kg], ["weirside", 100]);
});

test("a supplier with a mistake in its data doesn't stop the others", async () => {
  const items = [{ id: "salt", supplier: "nobody", packKg: 25, safetyKg: 25, tiers: { 0: 30 } }];
  const store = storeWith({ items, stock: [...stock, { id: "harbour/rye", kg: 0 }] });
  const mailer = mailbox();
  const report = await reorder({ store, mailer, clock: MONDAY });
  assert.deepEqual(report.failed, [{ supplier: "nobody", reason: "no such supplier: nobody" }]);
  assert.equal(report.made.length, 1);
  assert.match(mailer.mails.at(-1).text, /Suppliers left out\n- nobody: no such supplier: nobody/);
});

test("a dear order waits, and a small one isn't made", async () => {
  const noWheat = [...stock.filter(({ id }) => id !== "harbour/wheat"), { id: "harbour/rye", kg: 900 }];
  const mill = (more) => ({ id: "mill", email: "orders@mill.example", terms: { deliversOn: [1, 4], leadDays: 2, ...more } });
  const store = storeWith({ stock: noWheat, suppliers: [mill({ approvalCents: 3000 })] });
  const { waiting, sent } = await reorder({ store, mailer: mailbox(), clock: MONDAY });
  assert.equal(waiting.length, 1);
  assert.deepEqual(sent, []);

  const other = storeWith({ stock: noWheat, suppliers: [mill({ minOrderCents: 9000 })] });
  const { made, tooSmall } = await reorder({ store: other, mailer: mailbox(), clock: MONDAY });
  assert.deepEqual(made, []);
  assert.deepEqual(tooSmall, [{ bakery: "harbour", supplier: "mill", value: 3500 }]);
});
