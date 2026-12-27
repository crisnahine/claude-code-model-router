import assert from "node:assert/strict";
import test from "node:test";
import { run } from "../src/commands.ts";
import { dataFolder, point, profile } from "./helpers.ts";

const files = {
  "points.json": [point("A", { check: "B" }), point("B"), point("C", { kind: "solar" })],
  "profiles/A.csv": profile("2026-11-01T22:45:00Z", [90, 100, "?70", null, 250, 250]),
  "profiles/B.csv": profile("2026-11-01T22:45:00Z", [91, 101, 71, 5, 251]),
};

test("day", (t) => {
  const lines = run(["day", dataFolder(t, files), "A", "2026-11-02"]);
  assert.equal(lines.length, 96);
  assert.deepEqual(lines.slice(0, 6), ["00:00;100;", "00:15;70;?", "00:30;;-", "00:45;250;", "01:00;250;", "01:15;;-"]);
});

test("export", (t) => {
  const lines = run(["export", dataFolder(t, files), "A", "2026-11"]);
  assert.equal(lines.length, 1 + 30 * 96);
  assert.equal(lines[0], "start;wh;status");
  assert.deepEqual(lines.slice(1 + 95, 1 + 99), [
    "2026-11-01T22:45:00Z;90;W", "2026-11-01T23:00:00Z;100;W", "2026-11-01T23:15:00Z;;F", "2026-11-01T23:30:00Z;;F",
  ]);
});

test("peak and compare", (t) => {
  const folder = dataFolder(t, files);
  assert.deepEqual(run(["peak", folder, "2026-11"]), ["A;250;2026-11-01T23:45:00Z", "B;251;2026-11-01T23:45:00Z"]);
  assert.deepEqual(run(["peak", folder, "2026-10"]), []);
  assert.deepEqual(run(["compare", folder, "2026-11"]), ["A;B;3;440;443"]);
});

test("what isn't there is refused", (t) => {
  const folder = dataFolder(t, files);
  assert.throws(() => run(["day", folder, "D", "2026-11-02"]), { message: "there is no point D" });
  assert.throws(() => run(["day", folder, "A", "2026-11-31x"]), { message: "2026-11-31x is not a date" });
  assert.throws(() => run(["month", `${folder}/profiles`, "2026-11"]), { message: /is not a data folder$/ });
  assert.throws(() => run(["moon", folder, "2026-11"]), { message: /^usage: day <folder>/ });
});
