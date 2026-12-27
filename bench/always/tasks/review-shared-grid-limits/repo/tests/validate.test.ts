import assert from "node:assert/strict";
import test from "node:test";
import { BadOrder } from "../src/errors.ts";
import { parseOrder } from "../src/validate.ts";
import { order } from "./helpers.ts";

test("a proper order", () => {
  assert.deepEqual(parseOrder(JSON.stringify({ ...order("A", 0, { until: null }), remark: "x" })), order("A", 0, { until: null }));
});

for (const [what, bad] of Object.entries({
  "no id": { id: "" }, "revision 0": { revision: 0 }, "101 percent": { percent: 101 }, "half a percent": { percent: 0.5 }, "no percent": { percent: null },
  "a time without a zone": { from: "2026-11-03T09:00:00" }, "an end before the beginning": { until: "2026-11-03T08:00:00Z" }, "no end": { until: undefined },
})) {
  test(`${what} is refused`, () => {
    assert.throws(() => parseOrder(JSON.stringify({ ...order("A", 50), ...bad })), BadOrder);
  });
}

test("what is no JSON is refused", () => {
  assert.throws(() => parseOrder("{"), BadOrder);
  assert.throws(() => parseOrder("null"), BadOrder);
});
