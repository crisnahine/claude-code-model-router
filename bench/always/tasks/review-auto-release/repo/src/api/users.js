import { readFileSync } from "node:fs";

/** token -> {name, role, ward} */
export function readUsers(path) {
  return new Map(Object.entries(path ? JSON.parse(readFileSync(path, "utf8")) : {}));
}
