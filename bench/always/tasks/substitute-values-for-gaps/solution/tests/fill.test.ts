import assert from "node:assert/strict";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";
import { run } from "../src/commands.ts";
import { dataFolder, point, profile } from "./helpers.ts";

test("a short gap is filled along a line, a doubtful value is replaced, and everybody shows it", (t) => {
  const folder = dataFolder(t, { "points.json": [point("A")], "profiles/A.csv": profile("2026-11-01T23:00:00Z", [100, null, "?9", null, 200]) });
  const told = ["A;2026-11-01T23:15:00Z;3;line", "1 gaps, 1 filled, 0 open"];
  assert.deepEqual(run(["fill", folder, "2026-11", "--dry-run"]), told);
  assert.equal(existsSync(join(folder, "substitutes/A.csv")), false);
  assert.deepEqual(run(["fill", folder, "2026-11"]), told);
  assert.deepEqual(run(["day", folder, "A", "2026-11-02"]).slice(0, 6), ["00:00;100;", "00:15;125;s", "00:30;150;s", "00:45;175;s", "01:00;200;", "01:15;;-"]);
  assert.deepEqual(run(["month", folder, "2026-11"])[1], "A;0.750;2875;3;0.1");
  assert.equal(run(["export", folder, "A", "2026-11"])[1 + 98], "2026-11-01T23:30:00Z;150;E");
});

test("with a register the sum is right to the watt-hour", (t) => {
  const folder = dataFolder(t, {
    "points.json": [point("A")], "profiles/A.csv": profile("2026-11-01T23:00:00Z", [100, null, null, null, 100]),
    "registers/A.csv": "at;wh\n2026-11-01T23:00:00Z;1000\n2026-11-02T00:15:00Z;1700\n",
  });
  run(["fill", folder, "2026-11"]);
  assert.equal(readFileSync(join(folder, "substitutes/A.csv"), "utf8"), `start;wh;method
2026-11-01T23:15:00Z;167;line+register
2026-11-01T23:30:00Z;167;line+register
2026-11-01T23:45:00Z;166;line+register
`);
});

test("a value that comes later takes the place of its substitute alone", (t) => {
  const folder = dataFolder(t, { "points.json": [point("A")], "profiles/A.csv": profile("2026-11-01T23:00:00Z", [100, null, null, null, 200]) });
  run(["fill", folder, "2026-11"]);
  writeFileSync(join(folder, "late.csv"), "point;start;wh;flag\nA;2026-11-01T23:30:00Z;0;\nA;2026-11-01T23:45:00Z;3;doubtful\n");
  run(["take", folder, join(folder, "late.csv")]);
  assert.deepEqual(run(["day", folder, "A", "2026-11-02"]).slice(0, 5), ["00:00;100;", "00:15;125;s", "00:30;0;", "00:45;175;s", "01:00;200;"]);
  run(["fill", folder, "2026-11"]);
  assert.deepEqual(run(["day", folder, "A", "2026-11-02"]).slice(0, 5), ["00:00;100;", "00:15;50;s", "00:30;0;", "00:45;100;s", "01:00;200;"]);
});

test("longer gaps take the days before", (t) => {
  const week = Array.from({ length: 15 * 96 }, (_, n) => (n % 96) * 10 + Math.floor(n / 96));
  const values = [...week.map((value, n) => (n >= 14 * 96 + 20 && n < 14 * 96 + 32 ? null : value))];
  const folder = dataFolder(t, { "points.json": [point("A")], "profiles/A.csv": profile("2026-11-01T23:00:00Z", values) });
  assert.equal(run(["fill", folder, "2026-11"])[0], "A;2026-11-16T04:00:00Z;12;days");
  assert.equal(run(["day", folder, "A", "2026-11-16"])[20], "05:00;210;s"); // the 13th, 12th, 11th and 10th of November: 9.5 on average
});
