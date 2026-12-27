#!/usr/bin/env node
// Shows every line that the files of the laboratory have on one sample.
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const [sample] = process.argv.slice(2);
if (!sample) {
  console.error("usage: node tools/sample.mjs <sample>");
  process.exit(2);
}

for (const folder of ["samples", "analysers", "reports"]) {
  const files = readdirSync(join(root, folder), { recursive: true }).filter((name) => name.endsWith(".csv")).sort();
  for (const name of files) {
    const [head, ...lines] = readFileSync(join(root, folder, name), "utf8").trimEnd().split("\n");
    const hits = lines.filter((line) => line.split(",").includes(sample));
    if (hits.length) console.log([`${relative(root, join(root, folder, name))}: ${head}`, ...hits].join("\n  "));
  }
}
