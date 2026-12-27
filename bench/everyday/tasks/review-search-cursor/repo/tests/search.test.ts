import assert from "node:assert/strict";
import { test } from "node:test";
import type { CursorPage, NumberedPage } from "../packages/api/src/search/page.ts";
import { codeOf, names, world } from "./support.ts";

const after = (path: string, cursor: string): string => `${path}&cursor=${encodeURIComponent(cursor)}`;

test("a search by name goes from A to Z, page after page", () => {
  const { get } = world();
  const path = "/v1/search?shop=norrvik&sort=name&limit=3";
  const first = get(path);
  assert.deepEqual(names(first), ["Anchor line", "Bilge pump", "Cleat"]);
  const second = get(after(path, (first.body as CursorPage).next!));
  assert.deepEqual(names(second), ["Dock line", "Éclair lamp", "Fender"]);
  const third = get(after(path, (second.body as CursorPage).next!));
  assert.deepEqual(names(third), ["Halyard"]);
  assert.equal((third.body as CursorPage).next, null);
});

test("filters narrow a search", () => {
  const { get } = world();
  assert.deepEqual(names(get("/v1/search?shop=norrvik&sort=price&category=electric")), ["Éclair lamp", "Bilge pump"]);
  assert.deepEqual(names(get("/v1/search?shop=norrvik&sort=name&min_price=2000&max_price=3900")), ["Anchor line", "Bilge pump", "Éclair lamp"]);
  assert.deepEqual(names(get("/v1/search?shop=norrvik&sort=name&brand=N%C3%A4slund&in_stock=1")), ["Cleat"]);
});

test("the best match comes first", () => {
  const { get } = world();
  assert.deepEqual(names(get("/v1/search?shop=norrvik&q=anchor+LINE")), ["Anchor line"]);
  assert.deepEqual(names(get("/v1/search?shop=norrvik&q=eclair")), ["Éclair lamp"]);
  assert.deepEqual(names(get("/v1/search?shop=norrvik&q=N%C3%A4slund&in_stock=1")), ["Cleat"]);
});

test("a price on request comes last", () => {
  const { get } = world();
  assert.equal(names(get("/v1/search?shop=norrvik&sort=price")).at(-1), "Fender");
  assert.equal(names(get("/v1/search?shop=norrvik&sort=-price")).at(-1), "Fender");
});

test("a page is short when the shop may not show a product", () => {
  const w = world();
  w.agreements = { closedBrands: { dunmarrow: ["Lumenvik"] }, embargoes: { "P-103": "2026-12-14T12:00:00Z" } };
  const answer = w.get("/v1/search?shop=dunmarrow&sort=name&limit=3");
  assert.deepEqual(names(answer), ["Anchor line"]);
  assert.notEqual((answer.body as CursorPage).next, null);
});

test("a page number still works", () => {
  const { get } = world();
  const answer = get("/v1/search?shop=norrvik&sort=name&limit=3&page=2");
  assert.deepEqual(names(answer), ["Dock line", "Éclair lamp", "Fender"]);
  const { total, page, pages } = answer.body as NumberedPage;
  assert.deepEqual({ total, page, pages }, { total: 7, page: 2, pages: 3 });
});

test("what makes no sense is refused", () => {
  const { get } = world();
  for (const bad of ["shop=nowhere", "shop=norrvik&sort=best", "shop=norrvik&limit=0", "shop=norrvik&page=0",
    "shop=norrvik&min_price=1.5", "shop=norrvik&added_since=2026-02-30", "shop=norrvik&page=1&cursor=x"]) {
    const answer = get(`/v1/search?${bad}`);
    assert.equal(answer.status, 400, bad);
    assert.equal(codeOf(answer), "bad_request", bad);
  }
});

test("facets count the matches", () => {
  const { get } = world();
  assert.deepEqual(get("/v1/facets?shop=norrvik&max_price=3000").body,
    { categories: { deck: 1, electric: 2, rope: 1 }, brands: { Lumenvik: 2, "Näslund": 1, Tarnholm: 1 } });
});

test("one product", () => {
  const w = world();
  assert.equal(w.get("/v1/products/P-104?shop=norrvik").status, 200);
  assert.equal(w.get("/v1/products/P-999?shop=norrvik").status, 404);
  w.agreements = { closedBrands: { norrvik: ["Tarnholm"] }, embargoes: {} };
  assert.equal(w.get("/v1/products/P-104?shop=norrvik").status, 404);
});

test("too many requests have to wait", () => {
  const w = world(undefined, { requestsAMinute: 2 });
  w.get("/v1/facets?shop=norrvik");
  w.get("/v1/facets?shop=norrvik");
  const answer = w.get("/v1/facets?shop=norrvik");
  assert.equal(answer.status, 429);
  assert.equal(answer.headers["retry-after"], "60");
  assert.equal(w.get("/v1/facets?shop=dunmarrow").status, 200);
});
