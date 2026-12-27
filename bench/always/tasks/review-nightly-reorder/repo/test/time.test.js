import assert from "node:assert/strict";
import test from "node:test";
import { addDays, isDay, localDay, weekday } from "../src/time.js";

test("a day is that of the bakeries", () => {
  assert.equal(localDay(new Date("2026-12-31T23:30:00Z")), "2027-01-01");
  assert.equal(localDay(new Date("2026-07-01T21:59:00Z")), "2026-07-01");
});

test("days carry over the end of a month and of a year", () => {
  assert.equal(addDays("2026-12-31", 1), "2027-01-01");
  assert.equal(addDays("2027-03-01", -1), "2027-02-28");
  assert.ok(!isDay("2026-02-30"));
});

test("Monday is 1 and Sunday is 7", () => {
  assert.deepEqual(["2026-12-07", "2026-12-12", "2026-12-13"].map(weekday), [1, 6, 7]);
});
