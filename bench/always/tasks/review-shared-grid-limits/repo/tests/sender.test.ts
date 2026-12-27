import assert from "node:assert/strict";
import test from "node:test";
import { ControllerSilent } from "../src/errors.ts";
import { at, connection, park, plant } from "./helpers.ts";

test("a set point goes to the journal and to the park", async () => {
  const site = connection("C", park("a"));
  const { sender, sent, entries } = plant(site);
  await sender.send(site, site.parks[0], 400, at("09:00:00"));
  assert.deepEqual(sent, [["a", 400]]);
  assert.deepEqual(entries, [{ at: "2026-11-03T09:00:00.000Z", connection: "C", park: "a", kw: 400 }]);
  assert.equal(sender.lastTaken(site.parks[0]), 400);
});

test("a set point that didn't change isn't sent again", async () => {
  const site = connection("C", park("a"));
  const { sender, sent } = plant(site);
  for (const kw of [400, 400, 0, 0, null]) await sender.send(site, site.parks[0], kw, at("09:00:00"));
  assert.deepEqual(sent, [["a", 400], ["a", 0], ["a", null]]);
});

test("a silent park keeps what it took before", async () => {
  const site = connection("C", park("a"));
  const { sender, silent } = plant(site);
  await sender.send(site, site.parks[0], 400, at("09:00:00"));
  silent.add("a");
  await assert.rejects(sender.send(site, site.parks[0], 300, at("09:05:00")), ControllerSilent);
  assert.equal(sender.lastTaken(site.parks[0]), 400);
});
