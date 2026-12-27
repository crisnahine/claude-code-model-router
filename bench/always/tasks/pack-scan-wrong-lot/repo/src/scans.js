import { readFileSync } from "node:fs";
import { UsageError } from "./errors.js";

/** The scans of a file, one JSON object a line. */
export function loadScans(path) {
  let text;
  try {
    text = readFileSync(path, "utf8");
  } catch {
    throw new UsageError(`can't read ${path}`);
  }
  return text
    .split("\n")
    .filter((line) => line.trim())
    .map((line, index) => {
      const scan = JSON.parse(line);
      if (typeof scan.raw !== "string" || typeof scan.delivery !== "string") {
        throw new UsageError(`${path}: line ${index + 1} is no scan`);
      }
      return scan;
    });
}
