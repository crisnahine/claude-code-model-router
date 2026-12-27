import assert from "node:assert/strict";
import test from "node:test";
import { at, connection, order, park, plant } from "./helpers.ts";

test("a limit is shared out, and the parks get a release when it is over", async () => {
  const site = connection("C", park("a"), park("b", { rank: 2 }));
  const { orders, dispatcher, sent } = plant(site);
  orders.take(order("A", 60));
  assert.deepEqual(await dispatcher.round(site, at("08:00:00")), []);
  assert.deepEqual(await dispatcher.round(site, at("09:00:00")), [{ park: "a", taken: true }, { park: "b", taken: true }]);
  assert.deepEqual(sent.splice(0), [["a", 1000], ["b", 200]]);
  await dispatcher.round(site, at("12:00:00"));
  assert.deepEqual(sent.splice(0), [["a", null], ["b", null]]);
  assert.deepEqual(await dispatcher.round(site, at("12:05:00")), []);
  assert.deepEqual(sent, []);
});

test("a silent park raises an alarm and gets the release later", async () => {
  const site = connection("C", park("a"), park("b"));
  const { orders, dispatcher, sent, silent, alarms } = plant(site);
  orders.take(order("A", 50));
  silent.add("b");
  assert.deepEqual(await dispatcher.round(site, at("09:00:00")), [{ park: "a", taken: true }, { park: "b", taken: false }]);
  assert.deepEqual(alarms, ["ALARM b at C is silent"]);
  silent.clear();
  await dispatcher.round(site, at("09:05:00"));
  silent.add("b");
  await dispatcher.round(site, at("12:00:00"));
  silent.clear();
  await dispatcher.round(site, at("12:05:00"));
  assert.deepEqual(sent.filter(([id]) => id === "b"), [["b", 500], ["b", null]]);
});

test("rounds for one connection wait for each other", async () => {
  const site = connection("C", park("a"));
  const { orders, dispatcher, sent } = plant(site);
  orders.take(order("A", 50));
  const first = dispatcher.round(site, at("09:00:00"));
  orders.take(order("B", 20));
  const second = dispatcher.round(site, at("09:00:01"));
  await Promise.all([first, second]);
  assert.deepEqual(sent.at(-1), ["a", 200]);
});

test("an error at one connection leaves the others alone", async () => {
  const [one, two] = [connection("C", park("a")), connection("D", park("b"))];
  const { orders, dispatcher, sent, alarms } = plant(one, two);
  orders.take(order("A", 50));
  orders.take(order("B", 50, { connection: "D" }));
  one.parks = undefined as never;
  await dispatcher.all(at("10:00:00"));
  assert.deepEqual(sent, [["b", 500]]);
  assert.match(alarms.join(), /^ALARM round for C failed/);
});
