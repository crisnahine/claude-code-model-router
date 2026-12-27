import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import test, { type TestContext } from "node:test";
import { run } from "../src/commands.ts";
import { folder, inbox, nightly } from "./helpers.ts";

/** A book with a swap in it: 20000009 took the place of 20000003 on 12 November. */
function office(t: TestContext) {
  const base = folder(t);
  const [book, places] = [join(base, "book.json"), join(base, "places.csv")];
  writeFileSync(places, "meter;place\n9000001;Old forge\n20000009;Mill; yard\n");
  const files = {
    "1.json": nightly("RB-1", "2026-10-31", [{ meter: 9000001, wh: 1_000_400 }, { meter: 20000003, wh: 500 }]),
    "2.json": nightly("RB-1", "2026-11-12", [{ meter: 20000003, wh: 900 }, { meter: 20000009, wh: 10, replaces: 20000003 }]),
    "3.json": nightly("RB-1", "2026-11-30", [{ meter: 9000001, wh: 1_204_000 }, { meter: 20000009, wh: 70 }]),
  };
  run(["import", inbox(base, files), book]);
  return { book, places };
}

test("list", (t) => {
  const { book, places } = office(t);
  assert.deepEqual(run(["list", book, "--places", places]), [
    " 9000001  Old forge   2 readings  last 2026-11-30T00:00:00Z  1204.000 kWh",
    "20000003  -           2 readings  last 2026-11-12T00:00:00Z     0.900 kWh",
    "20000009  Mill; yard  2 readings  last 2026-11-30T00:00:00Z     0.070 kWh",
  ]);
});

test("show", (t) => {
  const { book } = office(t);
  assert.deepEqual(run(["show", book, "20000009"]), [
    "meter 20000009 behind RB-1, replaces 20000003",
    "2026-11-12T00:00:00Z         0.010 kWh",
    "2026-11-30T00:00:00Z         0.070 kWh",
  ]);
  assert.throws(() => run(["show", book, "20000004"]), { message: "no meter 20000004 in the book" });
  assert.throws(() => run(["show", book, "mill"]), { message: "mill is not a meter number" });
});

test("monthly counts a swap as one", (t) => {
  const { book, places } = office(t);
  assert.deepEqual(run(["monthly", book, "2026-11", "--places", places]), [
    "meter;place;wh",
    "9000001;Old forge;203600",
    '20000009;"Mill; yard";460',
  ]);
  assert.deepEqual(run(["monthly", book, "2027-01", "--places", places]), ["meter;place;wh"]);
});

test("silent leaves out what was replaced", (t) => {
  const { book } = office(t);
  assert.deepEqual(run(["silent", book, "24", "--now", "2026-12-01T00:00:00Z"]), []);
  assert.deepEqual(run(["silent", book, "24", "--now", "2026-12-01T00:00:01Z"]), ["9000001", "20000009"]);
});

test("a command that isn't there tells how to use it", () => {
  assert.throws(() => run(["lsit", "book.json"]), { message: /^usage: import/ });
});
