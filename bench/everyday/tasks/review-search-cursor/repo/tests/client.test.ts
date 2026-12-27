import assert from "node:assert/strict";
import { test } from "node:test";
import { ApiError, CatalogClient, searchAll } from "../packages/client/src/index.ts";
import type { Fetch } from "../packages/client/src/http.ts";
import { searchUrl } from "../packages/client/src/url.ts";
import { world } from "./support.ts";

function client(fetch: Fetch, waits: number[] = []): CatalogClient {
  return new CatalogClient({ baseUrl: "http://api/", shop: "norrvik", fetch, sleep: async (ms) => { waits.push(ms); } });
}

test("filters become parameters", () => {
  assert.equal(searchUrl("http://api", "norrvik", { q: "dock & line", minPrice: 100, inStock: true, sort: "-price", limit: 24 }),
    "http://api/v1/search?shop=norrvik&q=dock+%26+line&min_price=100&in_stock=1&sort=-price&limit=24");
});

test("searchAll gives the products in order", async () => {
  const found: string[] = [];
  for await (const product of searchAll(client(world().fetch), { category: "electric", sort: "name" })) found.push(product.name);
  assert.deepEqual(found, ["Bilge pump", "Éclair lamp"]);
});

test("a busy server is asked again after the time it names", async () => {
  const answers = [new Response("", { status: 503 }), new Response("", { status: 429, headers: { "retry-after": "7" } }),
    Response.json({ items: [], next: null })];
  const waits: number[] = [];
  assert.deepEqual(await client(async () => answers.shift()!, waits).search({}), { items: [], next: null });
  assert.deepEqual(waits, [1000, 7000]);
});

test("another error is thrown with its code", async () => {
  await assert.rejects(client(world().fetch).search({ limit: 0 }),
    (error: unknown) => error instanceof ApiError && error.status === 400 && error.code === "bad_request");
});
