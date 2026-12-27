import assert from "node:assert/strict";
import test from "node:test";
import { dataFolder, run } from "./helpers.js";

test("the ingredients of one piece beside its price", () => {
  assert.equal(run("cost", "PLU45").out, "Plum cake: ingredients € 1.04, price € 6.80, 15%\n");
});

test("a dearer ingredient inside a filling counts", (t) => {
  const folder = dataFolder(t, (edit) =>
    edit("ingredients.json", (list) => list.map((one) => (one.code === "PLUM" ? { ...one, centsPerKilo: 900 } : one))),
  );
  assert.equal(run("cost", "PLU45", "--data", folder).out, "Plum cake: ingredients € 1.87, price € 6.80, 27%\n");
});
