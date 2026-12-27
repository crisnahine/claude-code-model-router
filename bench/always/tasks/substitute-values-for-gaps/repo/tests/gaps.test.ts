import assert from "node:assert/strict";
import test from "node:test";
import { run } from "../src/commands.ts";
import { dataFolder, point, profile } from "./helpers.ts";

test("gaps lie between values and belong to the month in which they begin", (t) => {
  const folder = dataFolder(t, {
    "points.json": [point("A"), point("B"), point("C")],
    "profiles/A.csv": profile("2026-10-31T22:00:00Z", ["?1", 5, null, "?6", null, null, 7, null, 8, null, "?3"]),
    "profiles/B.csv": profile("2026-10-31T23:00:00Z", [5, null, null, 6]),
  });
  assert.deepEqual(run(["gaps", folder, "2026-10"]), ["A;2026-10-31T22:30:00Z;4"]);
  assert.deepEqual(run(["gaps", folder, "2026-11"]), ["A;2026-10-31T23:45:00Z;1", "B;2026-10-31T23:15:00Z;2"]);
});
