import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";
import { run } from "../src/commands.ts";
import { dataFolder, point, profile } from "./helpers.ts";

test("take puts rows into the profiles, and the new one wins", (t) => {
  const folder = dataFolder(t, {
    "points.json": [point("A"), point("B")],
    "profiles/A.csv": profile("2026-11-02T10:00:00Z", [10, "?20", null, 40]),
  });
  const file = join(folder, "from-gateway.csv");
  writeFileSync(file, `point;start;wh;flag
A;2026-11-02T10:30:00Z;30;
B;2026-11-02T10:00:00Z;7;doubtful
A;2026-11-02T10:15:00Z;21;
`);
  assert.deepEqual(run(["take", folder, file]), ["3 rows for 2 points"]);
  assert.equal(readFileSync(join(folder, "profiles/A.csv"), "utf8"), profile("2026-11-02T10:00:00Z", [10, 21, 30, 40]));
  assert.equal(readFileSync(join(folder, "profiles/B.csv"), "utf8"), profile("2026-11-02T10:00:00Z", ["?7"]));
});

test("a file with a fault changes nothing", (t) => {
  const folder = dataFolder(t, { "points.json": [point("A")], "profiles/A.csv": profile("2026-11-02T10:00:00Z", [10]) });
  const file = join(folder, "from-gateway.csv");
  writeFileSync(file, "point;start;wh;flag\nA;2026-11-02T10:00:00Z;11;\nA;2026-11-02T10:15:00Z;-1;\n");
  assert.throws(() => run(["take", folder, file]), { message: "from-gateway.csv, line 3: -1 is not a number of watt-hours" });
  assert.equal(readFileSync(join(folder, "profiles/A.csv"), "utf8"), profile("2026-11-02T10:00:00Z", [10]));
});
