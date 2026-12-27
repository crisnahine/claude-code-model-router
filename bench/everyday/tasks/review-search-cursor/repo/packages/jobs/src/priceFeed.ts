/** Every night: the products of a shop as CSV, for the sites that compare prices. */
import { CatalogClient, searchAll } from "../../client/src/index.ts";
import { csvLine } from "./csv.ts";

export async function priceFeed(client: CatalogClient, shop: string, write: (line: string) => void): Promise<number> {
  write(csvLine(["id", "name", "brand", "price", "link"]));
  let count = 0;
  for await (const product of searchAll(client, { inStock: true, minPrice: 1, sort: "name" })) {
    const price = (product.price_cents! / 100).toFixed(2);
    write(csvLine([product.id, product.name, product.brand, price, `https://www.${shop}.example/p/${product.id}`]));
    count += 1;
  }
  return count;
}

if (import.meta.main) {
  const shop = process.argv[2] ?? "norrvik";
  const client = new CatalogClient({ baseUrl: process.env.API_URL ?? "http://localhost:8080", shop });
  const count = await priceFeed(client, shop, (line) => process.stdout.write(line));
  console.error(`${count} products for ${shop}`);
}
