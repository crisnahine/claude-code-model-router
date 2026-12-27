import assert from "node:assert/strict";
import test from "node:test";
import { OrderBook } from "../src/orders.ts";
import { at, order } from "./helpers.ts";

test("an order holds from its first moment up to its last, which isn't part of it", () => {
  const book = new OrderBook();
  book.take(order("A", 40));
  assert.equal(book.limitFor("C", at("08:59:59")), null);
  assert.equal(book.limitFor("C", at("09:00:00")), 40);
  assert.equal(book.limitFor("C", at("11:59:59")), 40);
  assert.equal(book.limitFor("C", at("12:00:00")), null);
  assert.equal(book.limitFor("D", at("10:00:00")), null);
});

test("the lowest limit counts, also if it is 0", () => {
  const book = new OrderBook();
  book.take(order("A", 40, { until: null }));
  book.take(order("B", 0, { until: "2026-11-03T10:00:00Z" }));
  assert.equal(book.limitFor("C", at("09:30:00")), 0);
  assert.equal(book.limitFor("C", at("10:00:00")), 40);
});

test("only a higher revision takes the place of an order", () => {
  const book = new OrderBook();
  assert.equal(book.take(order("A", 40, { revision: 2 })), true);
  assert.equal(book.take(order("A", 70, { revision: 2 })), false);
  assert.equal(book.take(order("A", 70, { revision: 1 })), false);
  assert.equal(book.limitFor("C", at("10:00:00")), 40);
  assert.equal(book.take(order("A", 70, { revision: 3 })), true);
  assert.equal(book.limitFor("C", at("10:00:00")), 70);
});
