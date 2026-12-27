import assert from "node:assert/strict";
import { test } from "node:test";
import type { Product, SearchPage, SearchParams } from "../packages/client/src/index.ts";
import { fromAddress, toAddress } from "../packages/storefront/src/address.ts";
import { SearchController } from "../packages/storefront/src/controller.ts";
import { emptySearch, reduce } from "../packages/storefront/src/searchState.ts";
import { price, results } from "../packages/storefront/src/view.ts";

const item = (id: string): Product =>
  ({ id, name: `Product <${id}>`, brand: "Tarnholm", category: "rope", price_cents: 1450, in_stock: true, added_on: "2026-06-01" });

function shop(...answers: SearchPage[]) {
  const asked: SearchParams[] = [];
  const controller = new SearchController({ search: async (params) => { asked.push(params); return answers.shift()!; } }, () => {});
  return { asked, controller };
}

test("show more adds the next products", async () => {
  const { asked, controller } = shop({ items: [item("P-1")], next: "abc" }, { items: [item("P-2")], next: null });
  await controller.dispatch({ type: "wordsChanged", q: "line" });
  await controller.dispatch({ type: "moreWanted" });
  assert.deepEqual(controller.state.items.map(({ id }) => id), ["P-1", "P-2"]);
  assert.deepEqual(asked.map(({ q, cursor }) => [q, cursor]), [["line", null], ["line", "abc"]]);
});

test("another order starts at the top", async () => {
  const { asked, controller } = shop({ items: [item("P-1")], next: "abc" }, { items: [item("P-2")], next: null });
  await controller.dispatch({ type: "wordsChanged", q: "line" });
  await controller.dispatch({ type: "sortChanged", sort: "price" });
  assert.deepEqual(controller.state.items.map(({ id }) => id), ["P-2"]);
  assert.equal(asked[1]!.cursor, null);
});

test("a page with nothing to show is followed by the next one", async () => {
  const { asked, controller } = shop({ items: [], next: "abc" }, { items: [item("P-2")], next: null });
  await controller.dispatch({ type: "wordsChanged", q: "line" });
  assert.equal(asked.length, 2);
  assert.equal(controller.state.status, "ready");
});

test("an answer to an old question is thrown away", () => {
  const state = reduce(emptySearch(), { type: "wordsChanged", q: "line" });
  assert.equal(reduce(state, { type: "pageCame", request: state.request - 1, page: { items: [item("P-1")], next: null } }), state);
});

test("the address keeps the search", () => {
  const search = { filters: { q: "dock line", brand: "Näslund", minPrice: 1050, inStock: true }, sort: "-price" as const };
  assert.deepEqual(fromAddress(toAddress(search.filters, search.sort)), search);
  assert.deepEqual(fromAddress("/search?q=line&page=3&sort=best"), { filters: { q: "line" }, sort: "relevance" });
});

test("the page in HTML", () => {
  assert.equal(price(123450), "€ 1.234,50");
  assert.equal(price(null), "Price on request");
  const html = results({ ...emptySearch(), items: [item("P-1")], next: "abc", status: "ready" });
  assert.match(html, /Product &lt;P-1&gt;/);
  assert.match(html, /Show more/);
});
