import assert from "node:assert/strict";
import test from "node:test";
import { dataFolder, run } from "./helpers.js";

test("products are those in the range on the day", () => {
  const codes = (date) => run("products", "--date", date).out.match(/^\w+/gm);
  assert.ok(codes("2026-12-24").includes("STO90"));
  assert.ok(!codes("2026-12-25").includes("STO90"));
  assert.ok(!codes("2027-01-01").includes("SPE50"));
  assert.equal(run("products").out.split("\n")[3], "PLU45  Plum cake, 450 g");
});

test("mistakes end with 2, a message and nothing on stdout", () => {
  for (const argv of [
    [],
    ["bake"],
    ["cost"],
    ["cost", "XYZ"],
    ["cost", "PLU45", "--date", "2026-02-30"],
    ["cost", "PLU45", "--pieces", "3"],
    ["weigh", "PLU45", "--pieces", "none"],
    ["products", "--data", "/no/such/folder"],
  ]) {
    const { code, out, err } = run(...argv);
    assert.equal(code, 2, argv.join(" "));
    assert.equal(out, "");
    assert.match(err, /^larder: \S/);
  }
});

test("check names what is missing", (t) => {
  assert.equal(run("check").out, "10 products, nothing missing.\n");
  const folder = dataFolder(t, (edit) => edit("ingredients.json", (list) => list.filter((one) => one.code !== "CINN")));
  assert.match(run("check", "--data", folder).out, /PLUMFILL: no such ingredient: CINN/);
});

test("a recipe can't be a part of itself", (t) => {
  const folder = dataFolder(t, (edit) =>
    edit("recipes/SPONGE.json", (recipe) => void recipe.versions[0].parts.push({ recipe: "LAMDOUGH", grams: 10 })),
  );
  const { code, err } = run("check", "--data", folder);
  assert.equal(code, 2);
  assert.match(err, /is a part of itself/);
});
