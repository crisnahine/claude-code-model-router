import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import type { TestContext } from "node:test";
import { QUARTER, formatMoment, parseMoment } from "../src/clock.ts";

/** A data folder of its own for a test, gone after it. `files` are texts, or data for a JSON file. */
export function dataFolder(t: TestContext, files: Record<string, unknown>): string {
  const base = mkdtempSync(join(tmpdir(), "loadbook-"));
  t.after(() => rmSync(base, { recursive: true, force: true }));
  for (const [name, data] of Object.entries({ "holidays.json": [], ...files })) {
    mkdirSync(dirname(join(base, name)), { recursive: true });
    writeFileSync(join(base, name), typeof data === "string" ? data : JSON.stringify(data));
  }
  return base;
}

export function point(id: string, more: object = {}): object {
  return { id, name: id, kind: "load", check: null, ...more };
}

/** A profile from some moment on: a number is a value, "?" and a number a doubtful one, and null a missing one. */
export function profile(from: string, values: (number | string | null)[]): string {
  const lines = ["start;wh;flag"];
  values.forEach((value, n) => {
    if (value === null) return;
    const doubtful = typeof value === "string";
    lines.push(`${formatMoment(parseMoment(from) + n * QUARTER)};${doubtful ? value.slice(1) : value};${doubtful ? "doubtful" : ""}`);
  });
  return `${lines.join("\n")}\n`;
}
