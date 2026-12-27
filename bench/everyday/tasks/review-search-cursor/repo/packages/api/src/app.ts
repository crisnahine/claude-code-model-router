/** The API without the network: a request goes in, an answer comes out. */
import type { DatabaseSync } from "node:sqlite";
import type { ProductRow } from "./catalog.ts";
import { HttpError } from "./errors.ts";
import { RateLimit } from "./rateLimit.ts";
import { AnswerCache, cacheKey } from "./search/cache.ts";
import { facets } from "./search/facets.ts";
import { type CursorPage, type NumberedPage, searchByCursor, searchByNumber, toItem, type Tools } from "./search/page.ts";
import { readFilters, readQuery } from "./search/query.ts";
import type { Visibility } from "./visibility.ts";

export interface Request {
  method: string;
  /** Path and query, such as /v1/search?shop=norrvik */
  url: string;
  address: string;
}

export interface Answer {
  status: number;
  headers: Record<string, string>;
  body: unknown;
}

export interface AppOptions {
  db: DatabaseSync;
  visibility: Visibility;
  cursorSecret: string;
  cacheSeconds: number;
  requestsAMinute: number;
  now?: () => Date;
}

export function createApp(options: AppOptions): (request: Request) => Answer {
  const tools: Tools = options;
  const clock = options.now ?? (() => new Date());
  const cache = new AnswerCache<CursorPage | NumberedPage>(options.cacheSeconds);
  const rateLimit = new RateLimit(options.requestsAMinute);

  function search(params: URLSearchParams, now: Date): CursorPage | NumberedPage {
    const query = readQuery(params);
    const key = cacheKey(query);
    const kept = cache.get(key, now);
    if (kept !== undefined) return kept;
    const answer = query.page === null
      ? searchByCursor(tools, query, now)
      : searchByNumber(tools, query, query.page, now);
    cache.put(key, answer, now);
    return answer;
  }

  function product(id: string, params: URLSearchParams, now: Date): unknown {
    const { shop } = readFilters(params);
    const row = tools.db.prepare("SELECT * FROM products WHERE id = ?").get(id) as unknown as ProductRow | undefined;
    if (row === undefined || !tools.visibility.forShop(shop, now)(row)) {
      throw new HttpError(404, "not_found", "There is no such product.");
    }
    return toItem(row);
  }

  function route(request: Request, now: Date): unknown {
    const url = new URL(request.url, "http://api");
    const wait = rateLimit.check(`${url.searchParams.get("shop")} ${request.address}`, now);
    if (wait > 0) {
      throw new HttpError(429, "slow_down", "Too many requests.", { "retry-after": String(wait) });
    }
    if (request.method === "GET") {
      if (url.pathname === "/v1/search") return search(url.searchParams, now);
      if (url.pathname === "/v1/facets") return facets(tools, readFilters(url.searchParams));
      const id = /^\/v1\/products\/([\w-]+)$/.exec(url.pathname)?.[1];
      if (id !== undefined) return product(id, url.searchParams, now);
    }
    throw new HttpError(404, "not_found", "There is nothing here.");
  }

  return (request) => {
    try {
      return { status: 200, headers: {}, body: route(request, clock()) };
    } catch (error) {
      if (!(error instanceof HttpError)) throw error;
      return { status: error.status, headers: error.headers, body: { error: { code: error.code, message: error.message } } };
    }
  };
}
