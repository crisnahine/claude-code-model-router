/** The address of the search page: the words, the filters and the order, so that a link can be shared. */
import type { Filters, Sort } from "../../client/src/index.ts";

const SORTS: readonly string[] = ["relevance", "price", "-price", "name", "newest"];

export function toAddress(filters: Filters, sort: Sort): string {
  const params = new URLSearchParams();
  if (filters.q) params.set("q", filters.q);
  if (filters.category) params.set("category", filters.category);
  if (filters.brand) params.set("brand", filters.brand);
  if (filters.minPrice !== undefined) params.set("from", String(filters.minPrice / 100));
  if (filters.maxPrice !== undefined) params.set("to", String(filters.maxPrice / 100));
  if (filters.inStock) params.set("stock", "1");
  if (sort !== "relevance") params.set("sort", sort);
  const text = params.toString();
  return text ? `/search?${text}` : "/search";
}

function cents(text: string | null): number | undefined {
  const euros = text === null || text === "" ? Number.NaN : Number(text);
  return euros >= 0 && euros < 1_000_000 ? Math.round(euros * 100) : undefined;
}

/** Reads an address. What makes no sense in it is left out, since people change links by hand. */
export function fromAddress(address: string): { filters: Filters; sort: Sort } {
  const params = new URL(address, "https://shop").searchParams;
  const sort = params.get("sort") ?? "relevance";
  const filters: Filters = {};
  const q = params.get("q")?.trim();
  if (q) filters.q = q;
  const category = params.get("category");
  if (category) filters.category = category;
  const brand = params.get("brand");
  if (brand) filters.brand = brand;
  const minPrice = cents(params.get("from"));
  if (minPrice !== undefined) filters.minPrice = minPrice;
  const maxPrice = cents(params.get("to"));
  if (maxPrice !== undefined) filters.maxPrice = maxPrice;
  if (params.get("stock") === "1") filters.inStock = true;
  return { filters, sort: (SORTS.includes(sort) ? sort : "relevance") as Sort };
}
