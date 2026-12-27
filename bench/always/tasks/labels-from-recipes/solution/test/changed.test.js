import assert from "node:assert/strict";
import test from "node:test";
import { run } from "./helpers.js";

const changed = (since, date) => run("changed", "--since", since, "--date", date).out;

test("products are in it when their label or the range has changed", () => {
  // The stollen is new, and so are its almonds on the line of the plum cake.
  assert.equal(changed("2026-10-31", "2026-11-02"), "PLU45  Plum cake, 450 g\nSTO90  Almond stollen, 900 g\n");
  assert.deepEqual(changed("2026-12-01", "2026-12-07").match(/^\w+/gm), ["CRO06", "CHO08", "APP11", "CHE09"]);
});

test("a product that is gone isn't in it", () => {
  assert.deepEqual(changed("2026-12-31", "2027-01-01").match(/^\w+/gm), ["RYE75", "SEE50"]);
});

test("nothing has changed from one day to the next", () => {
  assert.equal(changed("2026-12-20", "2026-12-21"), "No label has changed.\n");
});

test("it needs the day since when", () => {
  const { code, out, err } = run("changed");
  assert.deepEqual([code, out], [2, ""]);
  assert.match(err, /--since/);
});
