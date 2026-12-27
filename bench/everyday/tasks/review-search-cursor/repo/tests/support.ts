/** A small catalog and an API on it, for the tests. */
import { type Answer, createApp } from "../packages/api/src/app.ts";
import { type CatalogEntry, catalogInMemory } from "../packages/api/src/catalog.ts";
import { type Agreements, Visibility } from "../packages/api/src/visibility.ts";
import type { Fetch } from "../packages/client/src/http.ts";

export type Seed = Partial<CatalogEntry> & { id: string; name: string };

export function product(seed: Seed): CatalogEntry {
  return { brand: "Tarnholm", category: "rope", tags: "mooring", price_cents: 1000, stock: 5, added_on: "2026-06-01", ...seed };
}

export const SHELF: Seed[] = [
  { id: "P-101", name: "Anchor line", price_cents: 3900, tags: "mooring anchor" },
  { id: "P-102", name: "Bilge pump", brand: "Lumenvik", category: "electric", price_cents: 2890, tags: "pump" },
  { id: "P-103", name: "Cleat", brand: "Näslund", category: "deck", price_cents: 1690 },
  { id: "P-104", name: "Dock line", price_cents: 1450 },
  { id: "P-105", name: "Éclair lamp", brand: "Lumenvik", category: "electric", price_cents: 2390, tags: "light" },
  { id: "P-106", name: "Fender", brand: "Näslund", category: "deck", price_cents: null, stock: 0 },
  { id: "P-107", name: "Halyard", price_cents: 5200, tags: "sailing" },
];

export interface World {
  /** The time that the API sees. */
  now: Date;
  agreements: Agreements;
  get(path: string): Answer;
  /** A fetch for the client that ends up at the same API. */
  fetch: Fetch;
}

export function world(seeds: Seed[] = SHELF, settings: { cacheSeconds?: number; requestsAMinute?: number } = {}): World {
  const w: World = {
    now: new Date("2026-12-14T09:00:00Z"),
    agreements: { closedBrands: {}, embargoes: {} },
    get: (path) => app({ method: "GET", url: path, address: "10.0.0.7" }),
    fetch: async (url) => {
      const answer = w.get(url.replace("http://api", ""));
      return new Response(JSON.stringify(answer.body), { status: answer.status, headers: answer.headers });
    },
  };
  const app = createApp({
    db: catalogInMemory(seeds.map(product)),
    visibility: new Visibility(() => w.agreements),
    cursorSecret: "for the tests",
    cacheSeconds: settings.cacheSeconds ?? 0,
    requestsAMinute: settings.requestsAMinute ?? 1000,
    now: () => w.now,
  });
  return w;
}

export const names = (answer: Answer): string[] => (answer.body as { items: { name: string }[] }).items.map((item) => item.name);
export const codeOf = (answer: Answer): string => (answer.body as { error: { code: string } }).error.code;
