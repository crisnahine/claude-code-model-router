import { isBaked } from "../book.js";
import { allSpecsOf, contentsOf, ingredientsIn } from "./contents.js";

/** The allergens that are marked in a name: ["milk"] for "butter ([milk])". */
export function marked(name) {
  return [...name.matchAll(/\[([^\]]*)\]/g)].map(([, allergen]) => allergen.toLowerCase());
}

/** The allergens in a list, at any depth, in the order of the alphabet. */
export function allergensIn(list) {
  const found = list.flatMap((thing) => [...marked(thing.name), ...allergensIn(thing.list ?? [])]);
  return [...new Set(found)].sort();
}

/** The allergens that may get into a product without being in it, in the order of the alphabet. */
export function tracesIn(book, { product, list }, date) {
  const found = new Set();
  for (const code of ingredientsIn(book, product.recipe, date)) {
    for (const spec of allSpecsOf(book, code, date)) {
      const names = [spec.name, ...(spec.parts ?? []).map((part) => part.name)];
      for (const allergen of [...(spec.traces ?? []), ...names.flatMap(marked)]) found.add(allergen);
    }
  }
  for (const other of book.products) {
    if (other.code !== product.code && other.line === product.line && isBaked(other, date)) {
      for (const allergen of allergensIn(contentsOf(book, other.code, date).list)) found.add(allergen);
    }
  }
  for (const allergen of allergensIn(list)) found.delete(allergen);
  return [...found].sort();
}
