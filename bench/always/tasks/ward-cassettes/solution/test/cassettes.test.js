import assert from "node:assert/strict";
import { join } from "node:path";
import { test } from "node:test";
import { office } from "./helpers.js";

const short = (cassette) => cassette.doses.map((d) => [d.prescription, d.due.slice(5), d.pieces.map((p) => `${p.half ? "half " : ""}${p.count} ${p.lot}`).join(", ")]);

test("the cassette of North 2", (t) => {
  const { run, read } = office(t);
  const cassette = run("cassette plan N2 2027-01-11");
  assert.equal(cassette.to, "2027-01-12T14:00");
  assert.deepEqual(short(cassette), [
    ["RX-2003", "01-11T20:00", "1 K7781, half 1 K7781"],
    ["RX-2003", "01-12T08:00", "1 K7781, half 1 K7781"],
    ["RX-2004", "01-12T08:00", "1 F0309, 1 F0214"],
    ["RX-2007", "01-12T08:00", "1 F0309"],
    ["RX-2008", "01-12T08:00", "1 DX-7, 1 DX-9"],
    ["RX-2013", "01-11T14:30", "2 PC-3"],
    ["RX-2013", "01-11T22:30", "2 PC-3"],
    ["RX-2012", "01-12T08:00", "1 PR902, 1 PR513"],
  ]);
  assert.deepEqual(cassette.handouts.map((d) => [d.prescription, d.keep]), [["RX-2011", "safe"], ["RX-2011", "safe"]]);
  assert.deepEqual(cassette.left.map((d) => [d.prescription, d.reason]), [["RX-2007", "away"], ["RX-2013", "fasting"]]);
  assert.equal(read("movements.json").length, 20);
});

test("filling books each batch once, and only once", (t) => {
  const { run, read } = office(t);
  const planned = run("cassette plan N2 2027-01-11");
  assert.deepEqual(run("cassette fill N2 2027-01-11"), planned);
  assert.deepEqual(run("cassette show N2 2027-01-11"), planned);
  const booked = read("movements.json").slice(20);
  assert.deepEqual(booked.map((m) => [m.lot, m.pieces]), [["K7781", -4], ["F0214", -1], ["F0309", -2], ["DX-9", -1], ["DX-7", -1], ["PR513", -1], ["PR902", -1], ["PC-3", -4]]);
  assert.ok(booked.every((m) => m.kind === "cassette" && m.ref === "N2 2027-01-11"));
  assert.throws(() => run("cassette fill N2 2027-01-11"), { code: "already-filled" });
  assert.throws(() => run("cassette plan N2 2027-01-11"), { code: "already-filled" });
});

test("too late, and not filled", (t) => {
  const { run } = office(t);
  assert.throws(() => run("cassette fill N2 2027-01-11", "2027-01-11T14:00"), { code: "too-late" });
  assert.throws(() => run("cassette show N2 2027-01-11"), { code: "not-filled" });
  assert.throws(() => run("cassette plan N9 2027-01-11"), { code: "unknown-ward" });
  assert.throws(() => run("cassette plan N2 2027-02-29"), { code: "bad-day" });
  run("cassette fill N2 2027-01-11", "2027-01-11T13:59");
});

test("the reserve is for critical prescriptions", (t) => {
  const { run, read, write } = office(t);
  run("count A-103 K7790 0");
  run("count A-103 K7781 23");
  const reasons = () => run("cassette plan N2 2027-01-11").left.filter((d) => d.prescription === "RX-2003").map((d) => [d.due, d.reason]);
  assert.deepEqual(reasons(), [["2027-01-12T08:00", "out-of-stock"]]);
  write("prescriptions.json", read("prescriptions.json").map((p) => (p.id === "RX-2003" ? { ...p, critical: true } : p)));
  assert.deepEqual(reasons(), []);
});

test("what comes back", (t) => {
  const { folder, run, read, write } = office(t);
  run("cassette fill N2 2027-01-11");
  run("block A-128 PR902");
  const send = (...entries) => {
    write("back.json", entries.map(([prescription, due]) => ({ prescription, due })));
    return run(`cassette return N2 2027-01-11 ${join(folder, "back.json")}`, "2027-01-12T15:10");
  };
  assert.deepEqual(send(["RX-2012", "2027-01-12T08:00"], ["RX-2003", "2027-01-11T20:00"]), {
    back: [{ article: "A-103", lot: "K7781", count: 1 }, { article: "A-127", lot: "PR513", count: 1 }],
    destroyed: [{ article: "A-103", lot: "K7781", count: 1 }, { article: "A-128", lot: "PR902", count: 1 }],
  });
  assert.equal(read("movements.json").length, 30);
  assert.deepEqual(run("cassette show N2 2027-01-11").doses.filter((d) => d.returned).map((d) => d.returned), ["2027-01-12T15:10", "2027-01-12T15:10"]);
  assert.throws(() => send(["RX-2004", "2027-01-12T08:00"], ["RX-2012", "2027-01-12T08:00"]), { code: "already-returned" });
  assert.throws(() => send(["RX-2004", "2027-01-12T09:00"]), { code: "unknown-dose" });
  assert.equal(read("movements.json").length, 30);
});
