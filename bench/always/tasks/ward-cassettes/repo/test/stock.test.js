import assert from "node:assert/strict";
import { test } from "node:test";
import { office } from "./helpers.js";

test("a delivery makes a batch and a movement", (t) => {
  const { run, read } = office(t);
  const batch = run("receive A-126 PR140 2028-07-31 60");
  assert.deepEqual(batch, { article: "A-126", lot: "PR140", expires: "2028-07-31", received: "2027-01-11", pieces: 60, status: "free" });
  const last = read("movements.json").at(-1);
  assert.deepEqual(last, { id: "M-000021", at: "2027-01-11T09:00", kind: "received", article: "A-126", lot: "PR140", pieces: 60, ref: null });
});

test("a count books the difference", (t) => {
  const { run, read } = office(t);
  assert.equal(run("count A-126 PR101 77").pieces, 77);
  assert.equal(read("movements.json").at(-1).pieces, -3);
  run("count A-126 PR101 77");
  assert.equal(read("movements.json").length, 21);
});

test("a blocked batch keeps its pieces", (t) => {
  const { run, read } = office(t);
  assert.equal(run("block A-126 PR101").status, "blocked");
  assert.equal(run("free A-126 PR101").status, "free");
  assert.equal(read("movements.json").length, 20);
});

test("the movements of a batch add up to its pieces", (t) => {
  const { run, read } = office(t);
  run("receive A-103 K7781 2027-03-31 50");
  run("count A-103 K7781 12");
  for (const batch of read("batches.json")) {
    const sum = read("movements.json").filter((m) => m.article === batch.article && m.lot === batch.lot).reduce((n, m) => n + m.pieces, 0);
    assert.equal(sum, batch.pieces, batch.lot);
  }
});

test("what can't be done", (t) => {
  const { run } = office(t);
  assert.throws(() => run("stock A-999"), { code: "unknown-article" });
  assert.throws(() => run("count A-103 X1 5"), { code: "unknown-batch" });
  assert.throws(() => run("receive A-103 K7781 2027-04-30 5"), { code: "other-date" });
  assert.throws(() => run("receive A-103 K1 2027-02-29 5"), { code: "bad-day" });
});
