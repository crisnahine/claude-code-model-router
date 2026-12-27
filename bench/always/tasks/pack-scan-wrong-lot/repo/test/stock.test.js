import assert from "node:assert/strict";
import { test } from "node:test";
import { addLines, findLot } from "../src/stock.js";

const STOCK = [
  { article: "04018830000036", lot: "NS4408", useBy: "2028-11-30", pieces: 40 },
  { article: "05390611000170", lot: "MT-88/2", useBy: "2029-03-31", pieces: 0 },
];

test("a line is added to what is there", () => {
  const next = addLines(STOCK, [
    { article: "04018830000036", lot: "NS4408", useBy: "2028-11-30", pieces: 20 },
    { article: "04018830000036", lot: "NS4390", useBy: "2028-06-30", pieces: 20 },
  ]);
  assert.deepEqual(
    next.map((row) => [row.lot, row.pieces]),
    [["NS4390", 20], ["NS4408", 60], ["MT-88/2", 0]],
  );
  assert.equal(STOCK[0].pieces, 40);
});

test("a lot that is used up isn't found", () => {
  assert.equal(findLot(STOCK, "NS4408").length, 1);
  assert.equal(findLot(STOCK, "MT-88/2").length, 0);
});
