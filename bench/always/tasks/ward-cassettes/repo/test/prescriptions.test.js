import assert from "node:assert/strict";
import { test } from "node:test";
import { office } from "./helpers.js";

test("the list of a ward", (t) => {
  const { run } = office(t);
  assert.deepEqual(run("prescriptions G4"), [
    { bed: "01", text: "RX-2021: digoxin, tablet, 0.125 mg, mon, wed, fri at 08:00" },
    { bed: "01", text: "RX-2022: metoprolol, tablet, 5 mg, every day at 08:00, 20:00" },
  ]);
});

test("steps, intervals and what is critical", (t) => {
  const texts = office(t).run("prescriptions N2").map((row) => row.text);
  assert.ok(texts.includes("RX-2012: prednisolone, tablet, 40 mg for 3 days, then 25 mg for 3 days, then 12.5 mg for 4 days, every day at 08:00, critical"));
  assert.ok(texts.includes("RX-2013: paracetamol, tablet, 1000 mg, every 8 hours from 2027-01-10T22:30"));
});

test("a ward that isn't there", (t) => {
  assert.throws(() => office(t).run("prescriptions X9"), { code: "unknown-ward" });
});
