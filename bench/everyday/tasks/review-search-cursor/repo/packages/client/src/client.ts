import { type Fetch, getJson, type Sleep } from "./http.ts";
import type { Facets, Filters, Product, SearchPage, SearchParams } from "./types.ts";
import { facetsUrl, productUrl, searchUrl } from "./url.ts";

export interface ClientOptions {
  baseUrl: string;
  shop: string;
  /** For tests. */
  fetch?: Fetch;
  sleep?: Sleep;
}

export class CatalogClient {
  readonly #options: ClientOptions;

  constructor(options: ClientOptions) {
    this.#options = { ...options, baseUrl: options.baseUrl.replace(/\/+$/, "") };
  }

  search(params: SearchParams): Promise<SearchPage> {
    return this.#get(searchUrl(this.#options.baseUrl, this.#options.shop, params));
  }

  facets(filters: Filters): Promise<Facets> {
    return this.#get(facetsUrl(this.#options.baseUrl, this.#options.shop, filters));
  }

  product(id: string): Promise<Product> {
    return this.#get(productUrl(this.#options.baseUrl, this.#options.shop, id));
  }

  #get<T>(url: string): Promise<T> {
    return getJson<T>(url, this.#options.fetch, this.#options.sleep);
  }
}
