import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { inForce } from "./dates.js";
import { LarderError } from "./errors.js";

/**
 * Everything in a data folder, as docs/data.md describes it. Recipes and ingredients are Maps by their codes, and
 * `specs` is a list in which each has its `supplier`.
 */
export function loadBook(folder) {
  const products = readJson(folder, "products.json");
  const ingredients = byCode(readJson(folder, "ingredients.json"));
  const recipes = byCode(readFolder(folder, "recipes"));
  const files = readFolder(folder, "specs");
  const specs = files.flatMap((file) => file.specs.map((spec) => ({ ...spec, supplier: file.code })));
  const book = { products, ingredients, recipes, specs };
  for (const recipe of recipes.values()) refuseLoops(book, recipe, []);
  return book;
}

export function productOf(book, code, date) {
  const product = book.products.find((one) => one.code === code);
  if (product === undefined) throw new LarderError(`no such product: ${code}`);
  if (!isBaked(product, date)) throw new LarderError(`${code} isn't baked on ${date}`);
  return product;
}

/** Whether a product is in the range on a date: `from` and `until` are its first and its last day. */
export function isBaked(product, date) {
  return product.from <= date && (product.until === undefined || date <= product.until);
}

/** The version of a recipe that holds on a date, with the recipe's code, kind and label. */
export function recipeOn(book, code, date) {
  const recipe = book.recipes.get(code);
  if (recipe === undefined) throw new LarderError(`no such recipe: ${code}`);
  const version = inForce(recipe.versions, date);
  if (version === undefined) throw new LarderError(`the recipe ${code} has no version on ${date}`);
  return { code, kind: recipe.kind, label: recipe.label, ...version };
}

export function gramsOf(parts) {
  return parts.reduce((sum, part) => sum + part.grams, 0);
}

function readJson(folder, name) {
  const path = join(folder, name);
  if (!existsSync(path)) throw new LarderError(`no such file: ${path}`);
  try {
    return JSON.parse(readFileSync(path, "utf8"));
  } catch (error) {
    throw new LarderError(`${path}: ${error.message}`);
  }
}

function readFolder(folder, name) {
  const path = join(folder, name);
  if (!existsSync(path)) throw new LarderError(`no such folder: ${path}`);
  const files = readdirSync(path).filter((file) => file.endsWith(".json"));
  return files.sort().map((file) => readJson(path, file));
}

function byCode(list) {
  const found = new Map();
  for (const one of list) {
    if (found.has(one.code)) throw new LarderError(`${one.code} is there twice`);
    found.set(one.code, one);
  }
  return found;
}

function refuseLoops(book, recipe, above) {
  if (above.includes(recipe.code)) throw new LarderError(`${recipe.code} is a part of itself`);
  for (const part of recipe.versions.flatMap((version) => version.parts)) {
    const inner = book.recipes.get(part.recipe);
    if (inner !== undefined) refuseLoops(book, inner, [...above, recipe.code]);
  }
}
