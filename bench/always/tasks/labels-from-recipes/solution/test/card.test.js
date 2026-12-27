import assert from "node:assert/strict";
import test from "node:test";
import { run } from "./helpers.js";

test("a card has the name, the weight, the price and the text of the label", () => {
  const { code, out } = run("card", "RYE75");
  assert.equal(code, 0);
  assert.equal(
    out,
    [
      "RYE LOAF  750 g",
      "€ 4.20",
      "Ingredients: RYE flour, water, WHEAT flour, malted BARLEY flour, salt, yeast.",
      "May contain LUPIN and SPELT.",
      "",
    ].join("\n"),
  );
});

test("the text is that of the day", () => {
  assert.match(run("card", "CRO06", "--date", "2026-12-06").out, /EGG, sugar/);
  assert.match(run("card", "CRO06", "--date", "2026-12-07").out, /skimmed MILK powder/);
});

test("there is no card for a product out of its season", () => {
  assert.equal(run("card", "STO90", "--date", "2027-01-10").code, 2);
});
