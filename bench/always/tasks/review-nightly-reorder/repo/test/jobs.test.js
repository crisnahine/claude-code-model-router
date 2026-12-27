import assert from "node:assert/strict";
import test from "node:test";
import { lowStock } from "../src/jobs/low-stock.js";
import { monthlySpend } from "../src/jobs/monthly-spend.js";
import { runJob } from "../src/jobs/runner.js";
import { clockAt, mailbox, storeWith } from "./helpers.js";

test("low-stock names what is below half of its safety stock", async () => {
  const ids = ["harbour/butter", "harbour/wheat", "weirside/butter", "weirside/rye", "weirside/wheat"];
  const store = storeWith({ stock: [...ids.map((id) => ({ id, kg: 100 })), { id: "harbour/rye", kg: 24 }] });
  const mailer = mailbox();
  assert.deepEqual(await lowStock({ store, mailer }), ["harbour: rye, 24 kg"]);
  assert.equal(mailer.mails[0].text, "harbour: rye, 24 kg");
});

test("monthly-spend adds up what arrived in the month before", async () => {
  const orders = [
    { supplier: "mill", deliveryDay: "2026-11-30", item: "rye", kg: 50, received: 50, centsPerKg: 90 },
    { supplier: "dairy", deliveryDay: "2026-11-03", item: "butter", kg: 20, received: 10, centsPerKg: 900 },
    { supplier: "mill", deliveryDay: "2026-12-01", item: "rye", kg: 50, received: 50, centsPerKg: 90 },
  ];
  const mailer = mailbox();
  const services = { store: { all: async () => orders }, mailer, clock: clockAt("2026-12-01T00:15:00Z") };
  assert.deepEqual(await monthlySpend(services), { dairy: 9000, mill: 4500 });
  assert.equal(mailer.mails[0].text, "dairy  € 90.00\nmill  € 45.00");
});

test("a job has to be there", async () => {
  await assert.rejects(runJob("bake", {}), /no such job: bake/);
});
