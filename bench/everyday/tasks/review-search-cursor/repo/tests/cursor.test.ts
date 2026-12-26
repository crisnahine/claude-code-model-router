import assert from "node:assert/strict";
import { test } from "node:test";
import { HttpError } from "../packages/api/src/errors.ts";
import { readCursor, writeCursor } from "../packages/api/src/search/cursor.ts";
import { readQuery, type SearchQuery } from "../packages/api/src/search/query.ts";

const NOW = new Date("2026-12-14T09:00:00Z");
const later = (hours: number): Date => new Date(NOW.getTime() + hours * 3_600_000);
const query = (text: string): SearchQuery => readQuery(new URLSearchParams(`shop=norrvik&${text}`));
const fails = (code: string) => (error: unknown): boolean => error instanceof HttpError && error.code === code;

test("a cursor brings back the position", () => {
  for (const position of [{ value: 2450, id: "P-10418" }, { value: "eclair lamp", id: "P-105" }, { value: null, id: "P-9" }]) {
    const cursor = writeCursor(query("sort=price"), position, "secret", NOW);
    assert.deepEqual(readCursor(cursor, query("sort=price"), "secret", later(23)), position);
  }
});

test("another limit is fine, another search is not", () => {
  const cursor = writeCursor(query("q=line&sort=price&limit=24"), { value: 1450, id: "P-104" }, "secret", NOW);
  readCursor(cursor, query("q=line&sort=price&limit=48"), "secret", NOW);
  for (const other of ["q=lines&sort=price", "q=line&sort=-price", "q=line&sort=price&category=rope"]) {
    assert.throws(() => readCursor(cursor, query(other), "secret", NOW), fails("cursor_mismatch"), other);
  }
});

test("a cursor lives for a day", () => {
  const cursor = writeCursor(query("sort=name"), { value: "cleat", id: "P-103" }, "secret", NOW);
  assert.throws(() => readCursor(cursor, query("sort=name"), "secret", later(24.1)), fails("cursor_expired"));
});

test("a cursor that was changed is refused", () => {
  const cursor = writeCursor(query("sort=name"), { value: "cleat", id: "P-103" }, "secret", NOW);
  for (const bad of ["", "x", ".", `x${cursor}`, `${cursor}x`, `${cursor}.x`, writeCursor(query("sort=name"), { value: "a", id: "b" }, "other", NOW)]) {
    assert.throws(() => readCursor(bad, query("sort=name"), "secret", NOW), fails("bad_cursor"), bad);
  }
});
