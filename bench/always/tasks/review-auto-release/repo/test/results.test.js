import assert from "node:assert/strict";
import { test } from "node:test";
import { laboratory, MINUTE } from "./helpers.js";

test("a ward sees a result when a person has released it", async () => {
  const lab = laboratory();
  await lab.bring("P1", "surgery", "K 4.1", "NA 140");
  lab.now += 30 * MINUTE;
  assert.deepEqual((await lab.call("t-ward", "GET", "/wards/surgery/results")).body, []);
  assert.equal((await lab.call("t-lab", "POST", "/results/1/release")).status, 200);
  const [seen, ...more] = (await lab.call("t-ward", "GET", "/wards/surgery/results")).body;
  assert.deepEqual(more, []);
  assert.deepEqual([seen.test, seen.value, seen.corrected, seen.releasedAt], ["K", "4.1", false, lab.now]);
  assert.equal((await lab.store.notices()).length, 1);
});

test("a correction keeps the old value", async () => {
  const lab = laboratory();
  await lab.bring("P1", "surgery", "K 4.1");
  assert.equal((await lab.call("t-lab", "POST", "/results/1/correct", { value: "4.4" })).status, 409);
  await lab.call("t-lab", "POST", "/results/1/release");
  const { body } = await lab.call("t-lab", "POST", "/results/1/correct", { value: "4.4" });
  assert.deepEqual([body.status, body.value, body.history], ["corrected", "4.4", [{ value: "4.1", by: "Ivo", at: lab.now }]]);
  assert.equal((await lab.call("t-ward", "GET", "/wards/surgery/results")).body[0].corrected, true);
});

test("critical results are on the phone list at once", async () => {
  const lab = laboratory();
  await lab.bring("P1", "surgery", "K 6.2", "GLU <2.0", "HB 71", "CREA 599");
  assert.deepEqual((await lab.call("t-lab", "GET", "/calls")).body.map((call) => call.test), ["K", "GLU"]);
});

test("who may do what", async () => {
  const lab = laboratory();
  await lab.bring("P1", "surgery", "K 4.1");
  assert.equal((await lab.call("nobody", "GET", "/worklist")).status, 401);
  assert.equal((await lab.call("t-ward", "POST", "/results/1/release")).status, 403);
  assert.equal((await lab.call("t-ward", "GET", "/wards/dialysis/results")).status, 403);
  assert.equal((await lab.call("t-lead", "POST", "/results/1/release")).status, 200);
});
