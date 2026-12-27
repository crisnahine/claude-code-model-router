import { gramsOf, productOf, recipeOn } from "./book.js";
import { LarderError } from "./errors.js";
import { columns, weight } from "./text.js";

/** The sheet for the scales: what goes into a number of pieces, with a part of its own for each recipe inside. */
export function weighCommand(book, { product: code, date, pieces = 1 }) {
  const product = productOf(book, code, date);
  const recipe = recipeOn(book, product.recipe, date);
  // A piece loses weight in the oven, so there has to be more in the bowl than comes out.
  const bowl = (pieces * product.grams) / (1 - (recipe.loss ?? 0) / 100);
  const lines = [`${product.name}, ${pieces} x ${product.grams} g, on ${date}`];
  sheet(book, recipe, bowl, date, lines);
  return lines.join("\n");
}

function sheet(book, recipe, grams, date, lines) {
  const share = grams / gramsOf(recipe.parts);
  const rows = recipe.parts.map((part) => [part.recipe ?? nameOf(book, part.ingredient), weight(part.grams * share)]);
  lines.push("", `${recipe.code}  ${weight(grams)}`, ...columns(rows).map((row) => `  ${row}`));
  for (const part of recipe.parts) {
    if (part.recipe !== undefined) {
      sheet(book, recipeOn(book, part.recipe, date), part.grams * share, date, lines);
    }
  }
}

function nameOf(book, code) {
  const ingredient = book.ingredients.get(code);
  if (ingredient === undefined) throw new LarderError(`no such ingredient: ${code}`);
  return ingredient.name;
}
