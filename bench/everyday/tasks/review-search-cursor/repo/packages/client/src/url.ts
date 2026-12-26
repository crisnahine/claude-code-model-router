/** The addresses of the API. */
import type { Filters, SearchParams } from "./types.ts";

function filterParams(shop: string, filters: Filters): URLSearchParams {
  const params = new URLSearchParams({ shop });
  if (filters.q) params.set("q", filters.q);
  if (filters.category) params.set("category", filters.category);
  if (filters.brand) params.set("brand", filters.brand);
  if (filters.minPrice !== undefined) params.set("min_price", String(filters.minPrice));
  if (filters.maxPrice !== undefined) params.set("max_price", String(filters.maxPrice));
  if (filters.inStock) params.set("in_stock", "1");
  if (filters.addedSince) params.set("added_since", filters.addedSince);
  return params;
}

export function searchUrl(baseUrl: string, shop: string, search: SearchParams): string {
  const params = filterParams(shop, search);
  if (search.sort) params.set("sort", search.sort);
  if (search.limit !== undefined) params.set("limit", String(search.limit));
  const url = `${baseUrl}/v1/search?${params}`;
  // A cursor is safe in a URL as it is.
  return search.cursor ? `${url}&cursor=${search.cursor}` : url;
}

export function facetsUrl(baseUrl: string, shop: string, filters: Filters): string {
  return `${baseUrl}/v1/facets?${filterParams(shop, filters)}`;
}

export function productUrl(baseUrl: string, shop: string, id: string): string {
  return `${baseUrl}/v1/products/${encodeURIComponent(id)}?${filterParams(shop, {})}`;
}
