import type { CatalogClient } from "./client.ts";
import { ApiError } from "./http.ts";
import type { Product, SearchPage, SearchParams } from "./types.ts";

const NEW_STARTS = 3;
const PAGE = 100;

/** Every product that matches, once, page after page (docs/client.md). */
export async function* searchAll(client: CatalogClient, params: Omit<SearchParams, "cursor" | "limit">): AsyncGenerator<Product> {
  const given = new Set<string>();
  let cursor: string | null = null;
  let newStarts = 0;
  while (true) {
    let page: SearchPage;
    try {
      page = await client.search({ ...params, limit: PAGE, cursor });
    } catch (error) {
      if (!(error instanceof ApiError) || error.code !== "cursor_expired" || newStarts === NEW_STARTS) throw error;
      newStarts += 1;
      cursor = null;
      continue;
    }
    for (const product of page.items) {
      if (given.has(product.id)) continue;
      given.add(product.id);
      yield product;
    }
    if (page.next === null || page.items.length < PAGE) return;
    cursor = page.next;
  }
}
