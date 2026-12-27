import assert from "node:assert/strict";
import test from "node:test";
import { dataFolder, run } from "./helpers.js";

test("a card has the name, the weight, the price and the label", () => {
  const { code, out } = run("card", "RYE75");
  assert.equal(code, 0);
  assert.equal(
    out,
    [
      "RYE LOAF  750 g",
      "€ 4.20",
      "Ingredients: RYE flour, water, WHEAT flour, malted BARLEY flour, salt, yeast.",
      "",
    ].join("\n"),
  );
});

test("a product without a label by hand tells people to ask", (t) => {
  const folder = dataFolder(t, (edit) => edit("labels-by-hand.json", (labels) => void delete labels.RYE75));
  assert.match(run("card", "RYE75", "--data", folder).out, /please ask us/);
});

test("there is no card for a product out of its season", () => {
  assert.equal(run("card", "STO90", "--date", "2027-01-10").code, 2);
});
