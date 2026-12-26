import assert from "node:assert/strict";
import { test } from "node:test";
import { CatalogClient } from "../packages/client/src/index.ts";
import { csvLine } from "../packages/jobs/src/csv.ts";
import { priceFeed } from "../packages/jobs/src/priceFeed.ts";
import { asText, outOfStock } from "../packages/jobs/src/stockReport.ts";
import { world } from "./support.ts";

test("the feed has what is in stock and has a price", async () => {
  const lines: string[] = [];
  const client = new CatalogClient({ baseUrl: "http://api", shop: "norrvik", fetch: world().fetch });
  assert.equal(await priceFeed(client, "norrvik", (line) => lines.push(line)), 6);
  assert.equal(lines[1], "P-101,Anchor line,Tarnholm,39.00,https://www.norrvik.example/p/P-101\n");
});

test("the stock report lists what is missing", async () => {
  const { get } = world();
  const missing = await outOfStock("", "norrvik", async (url) => get(url).body);
  assert.equal(asText(missing), "deck: 1\n  P-106  Fender\n");
});

test("CSV quotes what needs it", () => {
  assert.equal(csvLine(["P-1", 'Pin, 5"', 12]), 'P-1,"Pin, 5""",12\n');
});
