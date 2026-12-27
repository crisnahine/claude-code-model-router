import { gramsOf, productOf, recipeOn } from "../book.js";
import { LarderError } from "../errors.js";
import { inForce } from "../dates.js";

const WATER = "water";
const WATER_SHOWN_FROM = 0.05;

/**
 * What is in a product on a day: `finished`, its weight in grams, and `list`, its own list. Each thing in a list has a
 * `name` as the specification has it, its `grams`, the `class` of an additive and, for a compound, a `list` of its own.
 */
export function contentsOf(book, code, date) {
  const product = productOf(book, code, date);
  const recipe = recipeOn(book, product.recipe, date);
  const bowl = gramsOf(recipe.parts);
  const loss = (bowl * (recipe.loss ?? 0)) / 100;
  const list = addedUp(listOf(book, recipe, bowl, date));
  return { product, finished: bowl - loss, list: afterOven(list, loss, bowl - loss) };
}

/** The specification of an ingredient's main supplier on a day. */
export function mainSpecOf(book, code, date) {
  const [main] = ingredientOf(book, code).suppliers;
  const spec = specOf(book, main, code, date);
  if (spec === undefined) throw new LarderError(`no specification of ${code} from ${main} holds on ${date}`);
  return spec;
}

/** The specifications of all suppliers of an ingredient that hold on a day. */
export function allSpecsOf(book, code, date) {
  return ingredientOf(book, code)
    .suppliers.map((supplier) => specOf(book, supplier, code, date))
    .filter((spec) => spec !== undefined);
}

/** The codes of all ingredients in a recipe on a day, at any depth. */
export function ingredientsIn(book, recipeCode, date) {
  const codes = recipeOn(book, recipeCode, date).parts.flatMap((part) =>
    part.recipe === undefined ? [part.ingredient] : [...ingredientsIn(book, part.recipe, date)],
  );
  return new Set(codes);
}

function ingredientOf(book, code) {
  const ingredient = book.ingredients.get(code);
  if (ingredient === undefined) throw new LarderError(`no such ingredient: ${code}`);
  return ingredient;
}

function specOf(book, supplier, code, date) {
  return inForce(book.specs.filter((spec) => spec.supplier === supplier && spec.ingredient === code), date);
}

/** The list of `grams` of a recipe. A base gives its own parts to the list, everything else is one thing in it. */
function listOf(book, recipe, grams, date) {
  const share = grams / gramsOf(recipe.parts);
  return recipe.parts.flatMap((part) => {
    if (part.recipe === undefined) return [bought(mainSpecOf(book, part.ingredient, date), part.grams * share)];
    const inner = recipeOn(book, part.recipe, date);
    const list = listOf(book, inner, part.grams * share, date);
    return inner.kind === "named" ? [{ name: inner.label, grams: part.grams * share, list: addedUp(list) }] : list;
  });
}

function bought(spec, grams) {
  if (spec.parts === undefined) return { name: spec.name, class: spec.class, grams };
  const parts = spec.parts.filter((part) => !part.carried || part.name.includes("["));
  const list = parts.map((part) => ({ name: part.name, class: part.class, grams: (grams * part.percent) / 100 }));
  return { name: spec.name, grams, list: addedUp(list) };
}

/** One thing for each name, with the weights added up, also in the lists of compounds. */
function addedUp(things) {
  const found = new Map();
  for (const thing of things) {
    const same = found.get(thing.name);
    if (same === undefined) {
      found.set(thing.name, thing);
    } else {
      const list = thing.list && addedUp([...same.list, ...thing.list]);
      found.set(thing.name, { ...same, grams: same.grams + thing.grams, ...(list && { list }) });
    }
  }
  return [...found.values()];
}

/** The product's own list with the water that the oven leaves. */
function afterOven(list, loss, finished) {
  return list
    .map((thing) => (thing.name === WATER ? { ...thing, grams: Math.max(0, thing.grams - loss) } : thing))
    .filter((thing) => thing.name !== WATER || thing.grams / finished >= WATER_SHOWN_FROM);
}
