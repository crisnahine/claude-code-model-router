import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { run } from "../src/cli.js";

/** A copy of data/ that goes away after the test, with the commands on it. */
export function office(t) {
  const folder = mkdtempSync(join(tmpdir(), "dispensary-"));
  t.after(() => rmSync(folder, { recursive: true }));
  cpSync(fileURLToPath(new URL("../data", import.meta.url)), folder, { recursive: true });
  return {
    folder,
    run: (line, now = "2027-01-11T09:00") => run([...line.split(" "), "--data", folder, "--now", now]),
    read: (name) => JSON.parse(readFileSync(join(folder, name), "utf8")),
    write: (name, value) => writeFileSync(join(folder, name), JSON.stringify(value)),
  };
}
