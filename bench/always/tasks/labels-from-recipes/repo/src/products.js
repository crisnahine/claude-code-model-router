import { isBaked } from "./book.js";

/** The products that are baked on a date, one on each line. */
export function productsCommand(book, { date }) {
  const baked = book.products.filter((product) => isBaked(product, date));
  if (baked.length === 0) return `Nothing is baked on ${date}.`;
  return baked.map((product) => `${product.code}  ${product.name}, ${product.grams} g`).join("\n");
}
