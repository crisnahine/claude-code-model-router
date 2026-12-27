import { gramsOf, productOf, recipeOn } from "./book.js";
import { LarderError } from "./errors.js";
import { euros } from "./text.js";

/** What the ingredients of one piece cost, beside its price. */
export function costCommand(book, { product: code, date }) {
  const product = productOf(book, code, date);
  const recipe = recipeOn(book, product.recipe, date);
  const bowl = product.grams / (1 - (recipe.loss ?? 0) / 100);
  const cents = costOf(book, recipe, bowl, date);
  const share = Math.round((100 * cents) / product.price);
  return `${product.name}: ingredients ${euros(cents)}, price ${euros(product.price)}, ${share}%`;
}

function costOf(book, recipe, grams, date) {
  const share = grams / gramsOf(recipe.parts);
  let cents = 0;
  for (const part of recipe.parts) {
    if (part.recipe !== undefined) {
      cents += costOf(book, recipeOn(book, part.recipe, date), part.grams * share, date);
    } else {
      const ingredient = book.ingredients.get(part.ingredient);
      if (ingredient === undefined) throw new LarderError(`no such ingredient: ${part.ingredient}`);
      cents += (ingredient.centsPerKilo * part.grams * share) / 1000;
    }
  }
  return cents;
}
