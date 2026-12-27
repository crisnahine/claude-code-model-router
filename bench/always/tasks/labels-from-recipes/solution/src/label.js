import { labelLines } from "./label/label.js";

/** The label of a product on a day, by the rules in docs/labels.md. */
export function labelCommand(book, { product, date }) {
  return labelLines(book, product, date).join("\n");
}
