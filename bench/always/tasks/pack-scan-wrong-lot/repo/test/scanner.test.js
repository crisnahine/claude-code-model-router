import assert from "node:assert/strict";
import { test } from "node:test";
import { unwrap } from "../src/scanner.js";

test("the Tallis puts characters around the code", () => {
  assert.equal(unwrap("\x02]d2010401883000003617281130\x03"), "010401883000003617281130");
});

test("the Pictor sends a line end", () => {
  assert.equal(unwrap("]C1010401883000003617281130\r"), "010401883000003617281130");
  assert.equal(unwrap("]d2010401883000003617281130\r\n"), "010401883000003617281130");
});
