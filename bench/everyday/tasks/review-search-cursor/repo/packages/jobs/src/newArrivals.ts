/** Mondays: tells each shop what came in during the last seven days (docs/operations.md, "The jobs"). */
import { getJson, type Product } from "../../client/src/index.ts";

const DAY = 24 * 60 * 60 * 1000;
const SHOWN = 8;

export interface Mail {
  to: string;
  subject: string;
  text: string;
}

type Get = (url: string) => Promise<unknown>;

/** The mail for a shop, or null when nothing came in. */
export async function newArrivals(apiUrl: string, shop: string, now: Date, get: Get = getJson): Promise<Mail | null> {
  const since = new Date(now.getTime() - 7 * DAY).toISOString().slice(0, 10);
  const params = new URLSearchParams({ shop, added_since: since, sort: "newest", limit: String(SHOWN) });
  const found = await get(`${apiUrl}/v1/search?${params}`) as { total: number; items: Product[] };
  if (found.total === 0) return null;
  const lines = found.items.map((product) => `- ${product.name} (${product.brand}), ${product.id}`);
  if (found.total > lines.length) lines.push(`and ${found.total - lines.length} more`);
  return {
    to: `buyers@${shop}.example`,
    subject: `${found.total} new ${found.total === 1 ? "product" : "products"} since ${since}`,
    text: `${lines.join("\n")}\n`,
  };
}

if (import.meta.main) {
  for (const shop of ["norrvik", "port-selwyn", "dunmarrow"]) {
    const mail = await newArrivals(process.env.API_URL ?? "http://localhost:8080", shop, new Date());
    if (mail) console.log(JSON.stringify(mail)); // the mailer reads this
  }
}
