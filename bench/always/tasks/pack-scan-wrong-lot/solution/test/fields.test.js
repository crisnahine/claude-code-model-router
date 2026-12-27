import assert from "node:assert/strict";
import { test } from "node:test";
import { UnreadableCode } from "../src/errors.js";
import { readPackCode } from "../src/packcode.js";
import { unwrap } from "../src/scanner.js";

const read = (raw) => readPackCode(unwrap(raw));

test("a lot keeps what looks like an identifier", () => {
  const pack = read("\x02]d201040188300000121727093010H7215003\x1d2190014711\x03");
  assert.equal(pack.lot, "H7215003");
  assert.equal(pack.serial, "90014711");
});

test("any order, with separators that mean nothing", () => {
  const pack = read("]d2\x1d10EX17290410\x1d0104018830001118\x1d17270630\x1d3012\r\n");
  assert.deepEqual([pack.lot, pack.article, pack.useBy, pack.pieces], ["EX17290410", "04018830001118", "2027-06-30", 12]);
});

test("codes that can't be read", () => {
  for (const code of ["22A\x1d10B1", "10\x1d01040188300011181727063021X", "010401883000111", "10B+1", "30A2", "2"]) {
    assert.throws(() => readPackCode(code), UnreadableCode, code);
  }
});
