import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";
import { run } from "../src/commands.ts";
import { folder, inbox, nightly } from "./helpers.ts";

test("an import makes a book, and the next one adds to it", (t) => {
  const base = folder(t);
  const book = join(base, "book.json");
  inbox(base, {
    "1.json": nightly("RB-1", "2026-11-02", [{ meter: 20000002, wh: 700 }, { meter: 20000001, wh: 100, note: "read by hand" }]),
  });
  assert.deepEqual(run(["import", join(base, "inbox"), book]), ["1 files, 2 readings, 2 meters in the book"]);
  inbox(base, { "2.json": nightly("RB-2", "2026-11-03", [{ meter: 20000001, wh: 250 }]) });
  assert.deepEqual(run(["import", join(base, "inbox"), book]), ["2 files, 3 readings, 2 meters in the book"]);
  assert.deepEqual(JSON.parse(readFileSync(book, "utf8")), {
    version: 1,
    meters: [
      {
        meter: 20000001,
        gateway: "RB-2",
        replaces: null,
        readings: [{ at: "2026-11-02T00:00:00Z", wh: 100, note: "read by hand" }, { at: "2026-11-03T00:00:00Z", wh: 250 }],
      },
      { meter: 20000002, gateway: "RB-1", replaces: null, readings: [{ at: "2026-11-02T00:00:00Z", wh: 700 }] },
    ],
  });
});

test("a second reading for the same moment wins", (t) => {
  const base = folder(t);
  const book = join(base, "book.json");
  const files = {
    "1.json": nightly("RB-1", "2026-11-02", [{ meter: 20000001, wh: 100 }]),
    "2.json": nightly("RB-1", "2026-11-02", [{ meter: 20000001, wh: 120 }]),
  };
  run(["import", inbox(base, files), book]);
  assert.deepEqual(run(["show", book, "20000001"]), ["meter 20000001 behind RB-1", "2026-11-02T00:00:00Z         0.120 kWh"]);
});

const refused: [string, unknown, RegExp][] = [
  ["no JSON", "{", /^2\.json is not JSON$/],
  ["no gateway", { sent_at: "2026-11-02T01:00:00Z", readings: [] }, /names no gateway/],
  ["no meter", nightly("RB-1", "2026-11-02", [{ meter: 20000001, wh: 1 }, { wh: 5 }]), /entry 2: no meter number/],
  ["half a watt-hour", nightly("RB-1", "2026-11-02", [{ meter: 20000001, wh: 1.5 }]), /entry 1: no register/],
];
for (const [what, bad, message] of refused) {
  test(`a file with ${what} stops the import`, (t) => {
    const base = folder(t);
    const files = { "1.json": nightly("RB-1", "2026-11-02", [{ meter: 20000001, wh: 100 }]), "2.json": bad };
    assert.throws(() => run(["import", inbox(base, files), join(base, "book.json")]), { message });
    assert.equal(existsSync(join(base, "book.json")), false);
  });
}
