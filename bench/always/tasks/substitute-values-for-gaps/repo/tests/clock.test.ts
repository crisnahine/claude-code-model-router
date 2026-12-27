import assert from "node:assert/strict";
import test from "node:test";
import { addDays, clockTime, dayOf, dayStart, formatMoment, parseMoment, quartersOfDay, quartersOfMonth, weekday } from "../src/clock.ts";

test("a day begins at midnight in the grid area", () => {
  assert.equal(formatMoment(dayStart("2026-10-07")), "2026-10-06T22:00:00Z");
  assert.equal(formatMoment(dayStart("2026-12-07")), "2026-12-06T23:00:00Z");
  assert.equal(formatMoment(dayStart("2026-10-25")), "2026-10-24T22:00:00Z");
  assert.equal(formatMoment(dayStart("2026-10-26")), "2026-10-25T23:00:00Z");
  assert.equal(formatMoment(dayStart("2026-03-29")), "2026-03-28T23:00:00Z");
  assert.equal(formatMoment(dayStart("2026-03-30")), "2026-03-29T22:00:00Z");
});

test("days have 92, 96 or 100 quarter hours", () => {
  assert.equal(quartersOfDay("2026-10-07").length, 96);
  assert.equal(quartersOfDay("2026-03-29").length, 92);
  const autumn = quartersOfDay("2026-10-25").map(clockTime);
  assert.equal(autumn.length, 100);
  assert.deepEqual(autumn.slice(8, 17), ["02:00", "02:15", "02:30", "02:45", "02:00", "02:15", "02:30", "02:45", "03:00"]);
});

test("months", () => {
  assert.equal(quartersOfMonth("2026-10").length, 31 * 96 + 4);
  assert.equal(quartersOfMonth("2027-02").length, 28 * 96);
  assert.throws(() => quartersOfMonth("2026-13"), { message: "2026-13 is not a month such as 2026-10" });
});

test("the day of a moment is that of the grid area", () => {
  assert.equal(dayOf(parseMoment("2026-10-06T21:45:00Z")), "2026-10-06");
  assert.equal(dayOf(parseMoment("2026-10-06T22:00:00Z")), "2026-10-07");
  assert.equal(addDays("2026-12-31", 1), "2027-01-01");
  assert.equal(weekday("2026-10-25"), 0);
  assert.throws(() => parseMoment("2026-10-06T21:50:00Z"));
});
