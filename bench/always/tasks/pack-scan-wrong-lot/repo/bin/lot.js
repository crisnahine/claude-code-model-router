#!/usr/bin/env node
import { fileURLToPath } from "node:url";
import { loadCatalogue } from "../src/catalogue.js";
import { findLot, loadStock } from "../src/stock.js";

const data = (name) => fileURLToPath(new URL(`../data/${name}`, import.meta.url));
const [lot] = process.argv.slice(2);
if (!lot) {
  process.stderr.write("usage: lot <lot>\n");
  process.exitCode = 2;
} else {
  const catalogue = loadCatalogue(data("catalogue.json"));
  const rows = findLot(loadStock(data("stock.json")), lot);
  for (const row of rows) {
    process.stdout.write(`${row.article}  ${catalogue.get(row.article)?.name ?? "?"}  use by ${row.useBy}  ${row.pieces} pieces\n`);
  }
  if (!rows.length) process.stdout.write(`lot ${lot} is not in the stock\n`);
}
