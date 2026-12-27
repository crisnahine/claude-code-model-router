/** What was asked, read from the address and checked (docs/search-api.md, "Parameters"). */
import { sortName } from "../catalog.ts";
import { badRequest } from "../errors.ts";

export const SHOPS = ["norrvik", "port-selwyn", "dunmarrow"];
export const SORTS = ["relevance", "price", "-price", "name", "newest"] as const;
export type Sort = (typeof SORTS)[number];

const DEFAULT_LIMIT = 24;
const MOST = 100;

export interface Filters {
  shop: string;
  q: string;
  category: string | null;
  brand: string | null;
  minPrice: number | null;
  maxPrice: number | null;
  inStock: boolean;
  addedSince: string | null;
}

export interface SearchQuery extends Filters {
  sort: Sort;
  limit: number;
  /** The cursor as it was sent. Null for the first page, and for a request with a page number. */
  cursor: string | null;
  /** Only in a request of the old way. */
  page: number | null;
}

function wholeNumber(params: URLSearchParams, name: string, least: number): number | null {
  const text = params.get(name);
  if (text === null) return null;
  if (!/^\d{1,9}$/.test(text) || Number(text) < least) {
    throw badRequest(`${name} must be a whole number from ${least} up.`);
  }
  return Number(text);
}

function date(params: URLSearchParams, name: string): string | null {
  const text = params.get(name);
  if (text === null) return null;
  const day = new Date(`${text}T00:00:00Z`);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text) || Number.isNaN(day.getTime()) || day.toISOString().slice(0, 10) !== text) {
    throw badRequest(`${name} must be a date such as 2026-11-23.`);
  }
  return text;
}

export function readFilters(params: URLSearchParams): Filters {
  const shop = params.get("shop") ?? "";
  if (!SHOPS.includes(shop)) throw badRequest(`shop must be one of ${SHOPS.join(", ")}.`);
  const inStock = params.get("in_stock") ?? "0";
  if (inStock !== "0" && inStock !== "1") throw badRequest("in_stock must be 0 or 1.");
  return {
    shop,
    q: sortName(params.get("q") ?? "").trim().split(/\s+/).slice(0, 8).join(" "),
    category: params.get("category") || null,
    brand: params.get("brand") || null,
    minPrice: wholeNumber(params, "min_price", 0),
    maxPrice: wholeNumber(params, "max_price", 0),
    inStock: inStock === "1",
    addedSince: date(params, "added_since"),
  };
}

export function readQuery(params: URLSearchParams): SearchQuery {
  const sort = (params.get("sort") ?? "relevance") as Sort;
  if (!SORTS.includes(sort)) throw badRequest(`sort must be one of ${SORTS.join(", ")}.`);
  const page = wholeNumber(params, "page", 1);
  const cursor = params.get("cursor");
  if (page !== null && cursor !== null) throw badRequest("Send a page or a cursor, not both.");
  return {
    ...readFilters(params),
    sort,
    limit: Math.min(wholeNumber(params, "limit", 1) ?? DEFAULT_LIMIT, MOST),
    cursor,
    page,
  };
}
