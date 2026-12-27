import assert from "node:assert/strict";
import test from "node:test";
import { run } from "../src/commands.ts";
import { dataFolder, point, profile } from "./helpers.ts";

test("month adds up the values and counts what is missing", (t) => {
  const folder = dataFolder(t, {
    "points.json": [point("A"), point("B", { kind: "solar" })],
    "profiles/A.csv": profile("2026-10-31T22:45:00Z", [5000, 1200, "?900", null, 34]),
  });
  assert.deepEqual(run(["month", folder, "2026-11"]), ["point;kwh;missing;substitutes;share", "A;1.234;2878;0;0.0", "B;0.000;2880;0;0.0"]);
});
