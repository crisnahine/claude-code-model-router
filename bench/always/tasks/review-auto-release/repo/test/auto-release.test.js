import assert from "node:assert/strict";
import { test } from "node:test";
import { controlPassed } from "../src/auto/controls.js";
import { runAutoRelease } from "../src/auto/run.js";
import { HOUR, laboratory, MINUTE } from "./helpers.js";

const lamp = { show: async () => {} };
const log = { error: (text, error) => assert.fail(`${text}: ${error}`) };

/** A laboratory with automatic release on and good controls. */
async function automatic() {
  const lab = laboratory();
  await lab.call("t-lead", "POST", "/auto-release", { on: true });
  for (const name of ["K", "NA", "GLU", "HB", "CREA", "CRP", "TSH"]) await lab.call("t-lab", "POST", "/messages", `CTL|A1|${name}|PASS`);
  lab.run = async () => {
    lab.now += MINUTE;
    return runAutoRelease({ store: lab.store, lamp, log }, lab.now);
  };
  lab.decided = async (id) => {
    const { status, reason } = await lab.store.result(id);
    return reason ? `${status} ${reason}` : status;
  };
  return lab;
}

test("plain results go out by themselves", async () => {
  const lab = await automatic();
  await lab.bring("P1", "surgery", "K 4.1", "NA 140");
  assert.deepEqual((await lab.run()).slice(1), ["T-1: released"]);
  const result = await lab.store.result(1);
  assert.deepEqual([result.status, result.releasedBy, result.releasedAt], ["auto-released", "auto", lab.now]);
  assert.equal((await lab.call("t-ward", "GET", "/wards/surgery/results")).body.length, 2);
  assert.equal((await lab.store.notices()).length, 2);
});

test("what a person has to see", async () => {
  const lab = await automatic();
  for (const text of ["TSH 2", "K 4.1 H", "K CLOT", "K 6.4", "K 5.2", "K 5.1", "K 3.5"]) await lab.bring(`P${text}`, "surgery", text);
  await lab.run();
  const reasons = [];
  for (const id of [1, 2, 3, 4, 5, 6, 7]) reasons.push(await lab.decided(id));
  assert.deepEqual(reasons, ["held no-rule", "held flag", "held no-number", "held critical", "held range", "auto-released", "auto-released"]);
});

test("a value that jumps", async () => {
  const lab = await automatic();
  await lab.bring("P1", "surgery", "K 4.0");
  await lab.run();
  await lab.bring("P1", "surgery", "K 4.6");
  await lab.bring("P2", "surgery", "GLU 4.0");
  await lab.run();
  await lab.bring("P2", "surgery", "GLU 7.8");
  await lab.run();
  assert.deepEqual([await lab.decided(2), await lab.decided(4)], ["auto-released", "auto-released"]);
  lab.now += 71 * HOUR;
  await lab.call("t-lab", "POST", "/messages", "CTL|A1|K|PASS");
  await lab.bring("P3", "surgery", "K 3.6");
  await lab.run();
  await lab.bring("P3", "surgery", "K 4.2");
  await lab.run();
  assert.equal(await lab.decided(6), "held change");
});

test("a ward with a rule of its own", async () => {
  const lab = await automatic();
  await lab.bring("P1", "dialysis", "K 5.8", "CREA 540");
  await lab.bring("P2", "thyroid", "TSH 2.2");
  await lab.run();
  assert.deepEqual([await lab.decided(1), await lab.decided(2), await lab.decided(3)], ["auto-released", "auto-released", "auto-released"]);
});

test("a control counts for a day", async () => {
  const lab = laboratory();
  const { store } = lab;
  assert.equal(await controlPassed(store, "A1", "K", lab.now), false);
  await store.addControl({ analyser: "A1", test: "K", passed: true, at: lab.now });
  assert.equal(await controlPassed(store, "A1", "K", lab.now + 24 * HOUR), true);
  assert.equal(await controlPassed(store, "A1", "K", lab.now + 24 * HOUR + 1), false);
  assert.equal(await controlPassed(store, "A2", "K", lab.now), false);
  await store.addControl({ analyser: "A1", test: "K", passed: false, at: lab.now });
  assert.equal(await controlPassed(store, "A1", "K", lab.now), false);
});

test("a person who was faster, and one who comes later", async () => {
  const lab = await automatic();
  await lab.bring("P1", "surgery", "K 4.1", "NA 140");
  await lab.call("t-lab", "POST", "/results/1/release");
  assert.deepEqual((await lab.run()).slice(1), ["T-1: a person was faster"]);
  assert.deepEqual([await lab.decided(1), await lab.decided(2)], ["released", "received"]);
  await lab.bring("P2", "surgery", "K 6.0");
  await lab.run();
  assert.equal((await lab.call("t-lab", "POST", "/results/3/release")).body.status, "released");
  assert.equal(await lab.decided(3), "released");
});

test("a run takes 199 samples", async () => {
  const lab = await automatic();
  for (let n = 0; n < 203; n += 1) await lab.bring(`P${n}`, "surgery", "K 4.1");
  assert.equal((await lab.run()).length, 200);
  assert.deepEqual((await lab.call("t-lab", "GET", "/auto-release")).body, { on: true, queue: 4 });
  assert.equal((await lab.run()).length, 5);
});

test("the switch", async () => {
  const lab = laboratory();
  await lab.bring("P1", "surgery", "K 4.1");
  assert.equal((await runAutoRelease({ store: lab.store, lamp, log }, lab.now)).length, 1);
  assert.deepEqual((await lab.call("t-lab", "GET", "/auto-release")).body, { on: false, queue: 1 });
  assert.equal((await lab.call("t-lab", "POST", "/auto-release", { on: true })).status, 403);
  assert.equal((await lab.call("t-ward", "GET", "/auto-release")).status, 403);
  assert.equal((await lab.call("t-lead", "POST", "/auto-release", { on: "yes" })).status, 400);
});

test("a lamp that doesn't answer", async () => {
  const lab = await automatic();
  await lab.bring("P1", "surgery", "K 4.1");
  const broken = { show: async () => { throw new Error("no lamp"); } };
  assert.equal((await runAutoRelease({ store: lab.store, lamp: broken, log }, lab.now)).length, 2);
});

test("the figures tell them apart", async () => {
  const lab = await automatic();
  await lab.bring("P1", "surgery", "K 4.1");
  await lab.bring("P2", "surgery", "K 6.0");
  await lab.bring("P3", "surgery", "NA 131");
  await lab.run();
  await lab.call("t-lab", "POST", "/results/3/release");
  const { body } = await lab.call("t-lab", "GET", "/figures/2026-12-07");
  assert.deepEqual([body.out, body.automatically, body.held], [2, 1, { range: 1 }]);
});
