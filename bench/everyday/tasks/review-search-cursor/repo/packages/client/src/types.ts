/** What goes to the API and what comes back (docs/search-api.md). */
export type Sort = "relevance" | "price" | "-price" | "name" | "newest";

export interface Filters {
  q?: string;
  category?: string;
  brand?: string;
  /** In euro cents. */
  minPrice?: number;
  maxPrice?: number;
  inStock?: boolean;
  /** A date such as 2026-11-23. */
  addedSince?: string;
}

export interface SearchParams extends Filters {
  sort?: Sort;
  limit?: number;
  /** The `next` of the answer before. Null or left out for the first page. */
  cursor?: string | null;
}

export interface Product {
  id: string;
  name: string;
  brand: string;
  category: string;
  price_cents: number | null;
  in_stock: boolean;
  added_on: string;
}

export interface SearchPage {
  items: Product[];
  next: string | null;
}

export interface Facets {
  categories: Record<string, number>;
  brands: Record<string, number>;
}
