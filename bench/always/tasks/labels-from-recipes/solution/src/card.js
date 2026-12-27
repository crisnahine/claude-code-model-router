import { productOf } from "./book.js";
import { labelLines } from "./label/label.js";
import { columns, euros } from "./text.js";

/** The card that stands in front of a product on the shelf, with the text of its label. */
export function cardCommand(book, { product: code, date }) {
  const product = productOf(book, code, date);
  const head = columns([[product.name.toUpperCase(), `${product.grams} g`]]);
  const [, ...label] = labelLines(book, code, date);
  return [...head, euros(product.price), ...label].join("\n");
}
