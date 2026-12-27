import { readFileSync, renameSync, writeFileSync } from "node:fs";

/** The stock is a list of {article, lot, useBy, pieces}, in the order of the articles and then of the use-by dates. */
export function loadStock(path) {
  return JSON.parse(readFileSync(path, "utf8"));
}

export function addLines(stock, lines) {
  const next = stock.map((row) => ({ ...row }));
  for (const { article, lot, useBy, pieces } of lines) {
    const row = next.find((r) => r.article === article && r.lot === lot && r.useBy === useBy);
    if (row) row.pieces += pieces;
    else next.push({ article, lot, useBy, pieces });
  }
  const key = (row) => `${row.article} ${row.useBy} ${row.lot}`;
  return next.sort((a, b) => (key(a) < key(b) ? -1 : 1));
}

export function saveStock(path, stock) {
  writeFileSync(`${path}.new`, `${JSON.stringify(stock, null, 2)}\n`);
  renameSync(`${path}.new`, path);
}

export function findLot(stock, lot) {
  return stock.filter((row) => row.lot === lot && row.pieces > 0);
}
