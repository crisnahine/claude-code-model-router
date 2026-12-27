import assert from "node:assert/strict";
import { test } from "node:test";
import { sortPacks } from "../src/goodsin.js";

const CATALOGUE = new Map([
  ["04018830000036", { article: "04018830000036", name: "Saline", pieces: 20 }],
  ["05390611000170", { article: "05390611000170", name: "Metoprolol", pieces: 100 }],
]);
const scan = (raw, delivery = "D-1") => ({ delivery, scanner: "gate", at: "2026-12-01T07:00:00", raw });

test("packs of one lot make one line", () => {
  const { lines, aside } = sortPacks(
    [
      scan("\x02]d201040188300000361728113010NS4408\x03"),
      scan("]d201053906110001701729033110MT-88/2\r"),
      scan("\x02]d201040188300000361728113010NS4408\x03"),
    ],
    CATALOGUE,
  );
  assert.deepEqual(aside, []);
  assert.deepEqual(
    lines.map((l) => [l.name, l.lot, l.useBy, l.packs, l.pieces, l.serials]),
    [
      ["Saline", "NS4408", "2028-11-30", 2, 40, []],
      ["Metoprolol", "MT-88/2", "2029-03-31", 1, 100, []],
    ],
  );
});

test("two deliveries make two lines", () => {
  const raw = "]d201040188300000361728113010NS4408\r";
  assert.equal(sortPacks([scan(raw), scan(raw, "D-2")], CATALOGUE).lines.length, 2);
});

test("packs that are put aside", () => {
  const { lines, aside } = sortPacks(
    [
      scan("]d201040188300000361728133110NS4408\r"),
      scan("]d2010401883000003617281130\r"),
      scan("]d201099999999999991728113010NS4408\r"),
    ],
    CATALOGUE,
  );
  assert.deepEqual(lines, []);
  assert.deepEqual(aside, [
    { scan: 1, reason: "unreadable" },
    { scan: 2, reason: "incomplete" },
    { scan: 3, reason: "unknown article" },
  ]);
});
