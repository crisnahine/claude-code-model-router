import assert from "node:assert/strict";
import { test } from "node:test";
import { laboratory } from "./helpers.js";

test("messages that aren't taken leave nothing behind", async () => {
  const lab = laboratory();
  await lab.call("t-lab", "POST", "/samples", { id: "S-1", patient: "P1", ward: "surgery", tests: ["K", "NA"] });
  const send = async (...lines) => (await lab.call("t-lab", "POST", "/messages", lines.join("\n"))).status;
  assert.equal(await send("RES|A1|S-1|K|4.1|", "RES|A1|S-1|XYZ|1|"), 400);
  assert.equal(await send("RES|A1|S-1|K|4.1|", "RES|A1|S-1|K|4.2|"), 409);
  assert.equal(await send("RES|A1|S-9|K|4.1|"), 404);
  assert.equal(await send("RES|A1|S-1|GLU|4.1|"), 409);
  assert.equal(await send("nonsense"), 400);
  assert.equal((await lab.store.results()).length, 0);
  assert.equal(await send("CTL|A1|K|PASS", "RES|A1|S-1|K|4.1|"), 200);
  assert.equal((await lab.store.results()).length, 1);
});
