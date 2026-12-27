import assert from "node:assert/strict";
import { test } from "node:test";
import { laboratory, MINUTE } from "./helpers.js";

test("the waiting times of a day", async () => {
  const lab = laboratory();
  await lab.bring("P1", "surgery", "K 4.1");
  await lab.bring("P2", "surgery", "K 4.6");
  await lab.bring("P3", "surgery", "K 4.0", "NA 139");
  for (const [minutes, id] of [[20, 1], [10, 2], [40, 3]]) {
    lab.now += minutes * MINUTE;
    await lab.call("t-lab", "POST", `/results/${id}/release`);
  }
  const { body } = await lab.call("t-lab", "GET", "/figures/2026-12-07");
  assert.equal(body.out, 3);
  assert.deepEqual(body.minutes, { K: 30 });
  assert.equal((await lab.call("t-lab", "GET", "/figures/2026-12-08")).body.out, 0);
});
