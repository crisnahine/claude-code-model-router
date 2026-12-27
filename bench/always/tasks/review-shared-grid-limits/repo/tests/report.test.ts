import assert from "node:assert/strict";
import test from "node:test";
import { Registry } from "../src/parks.ts";
import { type Available, reportLines } from "../src/report.ts";
import { at, connection, park } from "./helpers.ts";

test("what the sun would have given above the set point is lost, for as long as the controller kept it", () => {
  const registry = new Registry([connection("C", park("a")), connection("D", park("b"))]);
  const entry = (time: string, kw: number | null) => ({ at: at(time).toISOString(), connection: "C", park: "a", kw });
  const quarters = ["09:00:00", "09:15:00", "09:30:00", "09:45:00", "10:00:00"].map((time): [number, number] => [at(time).getTime(), 800]);
  const available: Available = new Map([["a", new Map(quarters)], ["b", new Map(quarters)]]);
  const journal = [entry("09:01:00", 400), entry("09:06:00", 400), entry("09:11:00", 400), entry("09:16:00", 600), entry("09:44:00", 200), entry("09:49:00", null)];
  assert.deepEqual(reportLines(registry, journal, available), ["C;300", "D;0"]);
});
