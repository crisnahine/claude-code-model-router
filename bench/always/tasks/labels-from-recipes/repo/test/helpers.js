import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { main } from "../src/main.js";

const DATA = fileURLToPath(new URL("../data", import.meta.url));

/** Runs a command on 14 December 2026 and gives its exit code and what it wrote. */
export function run(...argv) {
  const written = { out: "", err: "" };
  const code = main(argv, {
    today: "2026-12-14",
    out: (text) => (written.out += text),
    err: (text) => (written.err += text),
  });
  return { code, ...written };
}

/** A copy of data/ for one test. `change` gets a function that edits a JSON file in it. */
export function dataFolder(t, change) {
  const folder = mkdtempSync(join(tmpdir(), "larder-"));
  t.after(() => rmSync(folder, { recursive: true }));
  cpSync(DATA, folder, { recursive: true });
  change((name, edit) => {
    const path = join(folder, name);
    const value = JSON.parse(readFileSync(path, "utf8"));
    writeFileSync(path, JSON.stringify(edit(value) ?? value));
  });
  return folder;
}
