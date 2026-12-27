#!/usr/bin/env node
import { fileURLToPath } from "node:url";
import { loadCatalogue } from "../src/catalogue.js";
import { UsageError } from "../src/errors.js";
import { sortPacks } from "../src/goodsin.js";
import { asText } from "../src/print.js";
import { loadScans } from "../src/scans.js";
import { addLines, loadStock, saveStock } from "../src/stock.js";

const data = (name) => fileURLToPath(new URL(`../data/${name}`, import.meta.url));

function main(args) {
  const files = args.filter((arg) => !arg.startsWith("--"));
  const options = new Set(args.filter((arg) => arg.startsWith("--")));
  if (files.length !== 1 || [...options].some((option) => !["--json", "--book"].includes(option))) {
    throw new UsageError("usage: goods-in <scans file> [--json] [--book]");
  }
  const result = sortPacks(loadScans(files[0]), loadCatalogue(data("catalogue.json")));
  process.stdout.write(options.has("--json") ? `${JSON.stringify(result, null, 2)}\n` : asText(result));
  if (options.has("--book")) saveStock(data("stock.json"), addLines(loadStock(data("stock.json")), result.lines));
}

try {
  main(process.argv.slice(2));
} catch (error) {
  if (!(error instanceof UsageError)) throw error;
  process.stderr.write(`${error.message}\n`);
  process.exitCode = 2;
}
