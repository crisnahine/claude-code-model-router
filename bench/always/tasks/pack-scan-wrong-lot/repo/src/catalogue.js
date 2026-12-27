import { readFileSync } from "node:fs";

/** The articles that we buy, by article number. */
export function loadCatalogue(path) {
  const rows = JSON.parse(readFileSync(path, "utf8"));
  return new Map(rows.map((row) => [row.article, row]));
}
