import { isBaked } from "./book.js";
import { LarderError } from "./errors.js";
import { labelLines } from "./label/label.js";
import { productLine } from "./products.js";

/** The products whose labels have to be printed again, because they aren't what they were on the day `since`. */
export function changedCommand(book, { since, date }) {
  if (since === undefined) throw new LarderError("changed needs --since <day>");
  const labelOn = (product, day) => labelLines(book, product.code, day).join("\n");
  const changed = book.products
    .filter((product) => isBaked(product, date))
    .filter((product) => !isBaked(product, since) || labelOn(product, since) !== labelOn(product, date));
  return changed.length > 0 ? changed.map(productLine).join("\n") : "No label has changed.";
}
