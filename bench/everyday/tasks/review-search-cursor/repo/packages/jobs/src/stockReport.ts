/** Every night: what is out of stock, by category, for the buyers. Still pages by number (docs/operations.md). */
import { getJson, type Product } from "../../client/src/index.ts";

type Get = (url: string) => Promise<unknown>;

interface Numbered {
  items: Product[];
  page: number;
  pages: number;
}

export async function outOfStock(apiUrl: string, shop: string, get: Get = getJson): Promise<Map<string, Product[]>> {
  const missing = new Map<string, Product[]>();
  let page = 1;
  let pages = 1;
  while (page <= pages) {
    const params = new URLSearchParams({ shop, sort: "name", limit: "100", page: String(page) });
    const answer = await get(`${apiUrl}/v1/search?${params}`) as Numbered;
    for (const product of answer.items.filter((item) => !item.in_stock)) {
      missing.set(product.category, [...(missing.get(product.category) ?? []), product]);
    }
    pages = answer.pages;
    page += 1;
  }
  return missing;
}

export function asText(missing: Map<string, Product[]>): string {
  const parts = [...missing].sort(([a], [b]) => (a < b ? -1 : 1)).map(([category, products]) =>
    `${category}: ${products.length}\n${products.map((p) => `  ${p.id}  ${p.name}`).join("\n")}\n`);
  return parts.length ? parts.join("\n") : "Everything is in stock.\n";
}

if (import.meta.main) {
  const shop = process.argv[2] ?? "norrvik";
  process.stdout.write(asText(await outOfStock(process.env.API_URL ?? "http://localhost:8080", shop)));
}
