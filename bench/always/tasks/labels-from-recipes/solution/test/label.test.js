import assert from "node:assert/strict";
import test from "node:test";
import { dataFolder, run } from "./helpers.js";

const label = (...argv) => run("label", ...argv).out.trimEnd().split("\n");
const spec = (list, code) => list.specs.findLast((one) => one.ingredient === code);

test("a label has the product, its list and its traces", () => {
  assert.deepEqual(label("CHE09"), [
    "Cheese twist, 90 g",
    "Ingredients: WHEAT flour, cheese mix (cheese (MILK) 23%, mustard (water, MUSTARD seeds, vinegar, salt), rapeseed oil, " +
      "water), butter (MILK), sugar, salt, SESAME seeds, skimmed MILK powder, yeast.",
    "May contain CELERY, EGG, HAZELNUTS, LUPIN and SOYA.",
  ]);
});

test("specifications and recipes are those of the day", () => {
  assert.match(label("PLU45", "--date", "2026-11-30")[1], /palm fat, water, emulsifier: lecithins \(SOYA\)/);
  assert.match(label("PLU45", "--date", "2026-12-01")[1], /water, shea fat, emulsifier: lecithins\)/);
  assert.match(label("CRO06", "--date", "2026-12-06")[1], /water, EGG, sugar, salt, yeast\.$/);
});

test("water loses what goes in the oven and is left out under 5%", (t) => {
  const loss = (percent) =>
    dataFolder(t, (edit) => edit("recipes/SPELTLOAF.json", (recipe) => void (recipe.versions[0].loss = percent)));
  assert.equal(label("SPE50", "--data", loss(34))[1], "Ingredients: SPELT flour, water, salt, yeast.");
  assert.equal(label("SPE50", "--data", loss(35))[1], "Ingredients: SPELT flour, salt, yeast.");
});

test("a compound of nearly nothing shows its allergens instead of its list", (t) => {
  const folder = (grams) =>
    dataFolder(t, (edit) => edit("recipes/PLUMCAKE.json", (recipe) => void (recipe.versions[0].parts[2].grams = grams)));
  assert.match(label("PLU45", "--data", folder(30))[1], /vanilla crumble \(WHEAT flour, butter \(MILK\), sugar/);
  assert.match(label("PLU45", "--data", folder(12))[1], /, salt, vanilla crumble \(contains MILK, WHEAT\)\.$/);
});

test("additives of one class stand together, and carried ones only with an allergen", (t) => {
  const folder = dataFolder(t, (edit) => {
    edit("specs/MARL.json", (list) => void (spec(list, "APAST").parts[3].name = "sorbitols ([celery])"));
    edit("recipes/PLUMCAKE.json", (recipe) => void recipe.versions[0].parts.push({ ingredient: "BAKPO", grams: 60 }));
  });
  assert.match(label("PLU45", "--data", folder)[1], /\(raising agents: diphosphates, sodium carbonates, maize starch\)/);
  assert.match(label("STO90", "--data", folder)[1], /sugar, water, humectant: sorbitols \(CELERY\)\)/);
  assert.match(label("STO90")[1], /almond paste 13% \(ALMONDS, sugar, water\)/);
});

test("a percentage counts all of a name and stands at its first place", () => {
  assert.equal(label("HAZ60")[1].match(/HAZELNUTS 18%/g).length, 1);
  assert.match(label("HAZ60")[1], /hazelnut paste \(HAZELNUTS 18%, .* EGG, HAZELNUTS, /);
});

test("traces come from all suppliers and from the line on that day", () => {
  assert.equal(label("SPE50", "--date", "2026-12-13")[2], "May contain BARLEY, RYE, SESAME and WHEAT.");
  assert.equal(label("SPE50", "--date", "2026-12-14")[2], "May contain BARLEY, RYE and WHEAT.");
  assert.equal(label("RYE75", "--date", "2027-01-01")[2], "May contain LUPIN.");
});

test("a label without traces has two lines", (t) => {
  const folder = dataFolder(t, (edit) => {
    edit("products.json", (list) => list.filter((one) => one.code === "RYE75"));
    edit("ingredients.json", (list) => list.map((one) => ({ ...one, suppliers: one.suppliers.slice(0, 1) })));
  });
  assert.equal(label("RYE75", "--data", folder).length, 2);
});

test("without a specification of the main supplier there's no label", (t) => {
  const folder = dataFolder(t, (edit) => edit("specs/OAKS.json", (list) => void list.specs.splice(0, 2)));
  const { code, out, err } = run("label", "PLU45", "--data", folder);
  assert.deepEqual([code, out], [2, ""]);
  assert.match(err, /MARG/);
});
