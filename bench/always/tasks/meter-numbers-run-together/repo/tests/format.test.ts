import assert from "node:assert/strict";
import test from "node:test";
import { columns, csvLine, kwh } from "../src/format.ts";
import { bounds, hoursBefore, isMoment } from "../src/moments.ts";

test("kilowatt-hours have three decimals", () => {
  assert.equal(kwh(18_250_114), "18250.114 kWh");
  assert.equal(kwh(7), "0.007 kWh");
});

test("columns stand one under the other", () => {
  assert.deepEqual(columns([["1", "a", "x"], ["22", "bbb", "yy"]], [0]), [" 1  a    x", "22  bbb  yy"]);
});

test("a cell with a semicolon or a quote is quoted", () => {
  assert.equal(csvLine(["1", "a;b", 'c"d', "e, f"]), '1;"a;b";"c""d";e, f');
});

test("moments and months", () => {
  assert.equal(isMoment("2026-11-03T00:00:00Z"), true);
  assert.equal(isMoment("2026-11-03 00:00"), false);
  assert.deepEqual(bounds("2026-12"), ["2026-12-01T00:00:00Z", "2027-01-01T00:00:00Z"]);
  assert.equal(hoursBefore("2026-11-03T06:00:00Z", 30), "2026-11-02T00:00:00Z");
});
