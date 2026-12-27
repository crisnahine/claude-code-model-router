import assert from "node:assert/strict";
import test from "node:test";
import { run } from "./helpers.js";

test("the sheet has a part for each recipe, scaled to the pieces and the loss", () => {
  const { code, out } = run("weigh", "SPE50", "--pieces", "30");
  assert.equal(code, 0);
  assert.deepEqual(out.split("\n"), [
    "Spelt loaf, 30 x 500 g, on 2026-12-14",
    "",
    "SPELTLOAF  17.045 kg",
    "  Spelt flour   10.158 kg",
    "  Water          6.501 kg",
    "  Salt              203 g",
    "  Yeast, fresh      183 g",
    "",
  ]);
});

test("recipes inside recipes get their own parts", () => {
  const { out } = run("weigh", "CHO08");
  assert.deepEqual(out.match(/^[A-Z]+ /gm), ["CHOCCROISSANT ", "LAMDOUGH ", "SPONGE ", "CHOCFILL "]);
});

test("the recipe is the one of the day", () => {
  assert.match(run("weigh", "CRO06", "--date", "2026-12-06").out, /Egg/);
  assert.match(run("weigh", "CRO06", "--date", "2026-12-07").out, /Milk powder/);
});
