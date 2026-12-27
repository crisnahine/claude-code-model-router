import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import test, { type TestContext } from "node:test";
import { createGridhandServer } from "../src/server.ts";
import { at, connection, order, park, plant } from "./helpers.ts";

async function office(t: TestContext) {
  const parts = plant(connection("C", park("a"), park("b"), park("c")));
  const server = createGridhandServer({ ...parts, now: () => at("10:00:00") });
  await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
  t.after(() => server.close());
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const post = async (body: unknown) => {
    const answer = await fetch(`${base}/orders`, { method: "POST", body: JSON.stringify(body), headers: { connection: "close" } });
    return [answer.status, await answer.json()] as [number, any];
  };
  const status = async () => (await fetch(`${base}/status`, { headers: { connection: "close" } })).json();
  return { ...parts, post, status };
}

test("an order is answered when its set points are out", async (t) => {
  const { post, status, silent } = await office(t);
  assert.deepEqual(await post(order("A", 50)), [200, { id: "A", revision: 1, state: "accepted", silent: [] }]);
  assert.deepEqual(await status(), [{ connection: "C", limit: 50, parks: [{ park: "a", kw: 500 }, { park: "b", kw: 500 }, { park: "c", kw: 500 }] }]);
  silent.add("c");
  assert.deepEqual(await post(order("A", 40, { revision: 2 })), [200, { id: "A", revision: 2, state: "partly", silent: ["c"] }]);
  assert.deepEqual(await post(order("A", 30, { revision: 2 })), [200, { id: "A", revision: 2, state: "accepted", silent: [] }]);
  assert.deepEqual(await post(order("B", 10, { from: "2026-11-03T11:00:00Z" })), [200, { id: "B", revision: 1, state: "partly", silent: ["c"] }]);
});

test("what isn't an order for us is refused", async (t) => {
  const { post } = await office(t);
  assert.equal((await post({ ...order("A", 50), percent: 120 }))[0], 400);
  assert.equal((await post(order("A", 50, { connection: "Z" })))[0], 404);
});
