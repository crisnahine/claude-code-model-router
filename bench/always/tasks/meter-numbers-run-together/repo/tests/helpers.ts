import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import type { TestContext } from "node:test";

/** A folder of its own for a test, gone after it. */
export function folder(t: TestContext): string {
  const path = mkdtempSync(join(tmpdir(), "tallybook-"));
  t.after(() => rmSync(path, { recursive: true, force: true }));
  return path;
}

/** Puts files into `<base>/inbox` and returns that folder. */
export function inbox(base: string, files: Record<string, unknown>): string {
  const path = join(base, "inbox");
  mkdirSync(path, { recursive: true });
  for (const [name, data] of Object.entries(files)) {
    writeFileSync(join(path, name), typeof data === "string" ? data : JSON.stringify(data));
  }
  return path;
}

export function nightly(gateway: string, day: string, readings: object[]): object {
  return { gateway, sent_at: `${day}T01:00:00Z`, readings: readings.map((each) => ({ at: `${day}T00:00:00Z`, ...each })) };
}
