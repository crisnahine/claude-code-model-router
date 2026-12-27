import assert from "node:assert/strict";
import test from "node:test";
import { createApp } from "../src/api/app.js";
import { clockAt, HARBOUR, mailbox, PURCHASING, storeWith } from "./helpers.js";

const order = (id, bakery, status, kg = 50) => ({
  id,
  bakery,
  supplier: "mill",
  status,
  created: "2026-12-07",
  deliveryDay: "2026-12-10",
  lines: [{ item: "rye", kg, received: 0, centsPerKg: 90 }],
});

function appWith(...orders) {
  const services = { store: storeWith({ orders }), mailer: mailbox(), clock: clockAt("2026-12-07T09:00:00Z") };
  return { ...services, handle: createApp(services) };
}

test("head bakers see the orders of their bakery, purchasing sees all", async () => {
  const { handle } = appWith(order("O-1", "harbour", "sent"), order("O-2", "weirside", "waiting"));
  const ids = async (user, query) => {
    const { body } = await handle({ method: "GET", path: "/orders", user, query });
    return body.map((one) => one.id);
  };
  assert.deepEqual(await ids(HARBOUR), ["O-1"]);
  assert.deepEqual(await ids(PURCHASING), ["O-1", "O-2"]);
  assert.deepEqual(await ids(PURCHASING, { status: "waiting" }), ["O-2"]);
});

test("an order by hand goes out at once", async () => {
  const { handle, mailer } = appWith();
  const body = { bakery: "harbour", item: "rye", kg: 600, deliveryDay: "2026-12-10" };
  const answer = await handle({ method: "POST", path: "/orders", user: HARBOUR, body });
  assert.equal(answer.body.status, "sent");
  assert.deepEqual(answer.body.lines, [{ item: "rye", kg: 600, centsPerKg: 80, received: 0 }]);
  assert.equal(mailer.mails[0].to, "orders@mill.example");
  const elsewhere = { ...body, bakery: "weirside" };
  assert.equal((await handle({ method: "POST", path: "/orders", user: HARBOUR, body: elsewhere })).status, 403);
});

test("only purchasing approves, and only what waits", async () => {
  const { handle, store } = appWith(order("O-1", "harbour", "waiting"), order("O-2", "harbour", "sent"));
  const approve = (id, user) => handle({ method: "POST", path: `/orders/${id}/approve`, user });
  assert.equal((await approve("O-1", HARBOUR)).status, 403);
  assert.equal((await approve("O-1", PURCHASING)).body.approvedBy, "Ylva");
  assert.equal((await approve("O-2", PURCHASING)).status, 409);
  assert.equal((await approve("O-3", PURCHASING)).status, 404);
  assert.equal((await store.get("orders", "O-1")).status, "approved");
});

test("a waiting order can be changed, with the price of its tier", async () => {
  const { handle } = appWith(order("O-1", "harbour", "waiting"), order("O-2", "harbour", "approved"));
  const change = (id, body) => handle({ method: "POST", path: `/orders/${id}/change`, user: HARBOUR, body });
  const { body } = await change("O-1", { item: "rye", kg: 700 });
  assert.deepEqual(body.lines, [{ item: "rye", kg: 700, received: 0, centsPerKg: 80 }]);
  assert.equal((await change("O-1", { item: "rye", kg: 0 })).body.status, "cancelled");
  assert.equal((await change("O-2", { item: "rye", kg: 75 })).status, 409);
  assert.equal((await change("O-2", { item: "rye", kg: -1 })).status, 400);
});

test("an order that hasn't gone out can be cancelled", async () => {
  const { handle } = appWith(order("O-1", "harbour", "approved"), order("O-2", "harbour", "sent"));
  const cancel = (id) => handle({ method: "POST", path: `/orders/${id}/cancel`, user: HARBOUR });
  assert.equal((await cancel("O-1")).body.status, "cancelled");
  assert.equal((await cancel("O-2")).status, 409);
});
