import assert from "node:assert/strict";
import { test } from "node:test";
import { addDays, addHours, isDay, isTime } from "../src/times.js";

test("days and hours over the ends of months and years", () => {
  assert.equal(addDays("2027-02-28", 1), "2027-03-01");
  assert.equal(addDays("2027-01-01", -1), "2026-12-31");
  assert.equal(addHours("2026-12-31T22:30", 8), "2027-01-01T06:30");
});

test("the days on which the clocks change have 24 hours", () => {
  assert.equal(addHours("2027-03-27T22:00", 24), "2027-03-28T22:00");
  assert.equal(addHours("2027-10-30T22:00", 24), "2027-10-31T22:00");
});

test("what is no day or no time", () => {
  assert.equal(isDay("2027-02-29"), false);
  assert.equal(isDay("2028-02-29"), true);
  assert.equal(isTime("2027-02-28T24:00"), false);
  assert.equal(isTime("2027-02-28T23:59"), true);
});
