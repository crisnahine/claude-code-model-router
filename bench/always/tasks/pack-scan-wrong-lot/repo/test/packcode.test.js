import assert from "node:assert/strict";
import { test } from "node:test";
import { UnreadableCode } from "../src/errors.js";
import { readPackCode } from "../src/packcode.js";

test("article, use-by date and lot", () => {
  const pack = readPackCode("01040188300000361728113010NS4408");
  assert.equal(pack.article, "04018830000036");
  assert.equal(pack.useBy, "2028-11-30");
  assert.equal(pack.lot, "NS4408");
  assert.equal(pack.serial, null);
  assert.equal(pack.pieces, null);
});

test("the day 00 is the last of the month", () => {
  assert.equal(readPackCode("01040188300000361728020010NS4408").useBy, "2028-02-29");
});

test("a use-by date that isn't in the calendar", () => {
  assert.throws(() => readPackCode("01040188300000361728130110NS4408"), UnreadableCode);
});

test("nothing at all", () => {
  assert.throws(() => readPackCode(""), UnreadableCode);
});
