import assert from "node:assert/strict";
import test from "node:test";
import { installedKw } from "../src/parks.ts";
import { share } from "../src/share.ts";
import { connection, park } from "./helpers.ts";

test("the installed power is that of all parks, in service or not", () => {
  assert.equal(installedKw(connection("C", park("a"), park("b"), park("c", { inService: false }))), 3000);
});

test("the lowest rank comes first and gets all it can deliver", () => {
  const parks = [park("a", { rank: 3 }), park("b", { rank: 1 }), park("c", { rank: 2 })];
  assert.deepEqual([...share(parks, 1500)], [["a", 0], ["b", 1000], ["c", 500]]);
  assert.deepEqual([...share(parks, 3000)], [["a", 1000], ["b", 1000], ["c", 1000]]);
});

test("the same rank shares in proportion, in whole kilowatts rounded down", () => {
  const parks = [park("a", { acKw: 500 }), park("b", { acKw: 1000 }), park("c", { rank: 2 })];
  assert.deepEqual([...share(parks, 1000)], [["a", 333], ["b", 666], ["c", 0]]);
});

test("a park out of service gets nothing, and the others get its part", () => {
  const parks = [park("a", { inService: false }), park("b"), park("c")];
  assert.deepEqual([...share(parks, 1200)], [["a", 0], ["b", 600], ["c", 600]]);
});
