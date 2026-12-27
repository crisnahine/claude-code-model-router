import { readFileSync } from "node:fs";
import { basename } from "node:path";
import { parseMoment } from "./clock.ts";
import { parseCsv, parseWh } from "./csv.ts";
import { LoadbookError } from "./errors.ts";
import type { DataFolder } from "./folder.ts";
import type { Profile } from "./profile.ts";

/** Puts a file from a gateway into the profiles, and drops the substitutes of quarter hours that have a value now. A file with a fault in it changes nothing. */
export function takeLines(folder: DataFolder, path: string): string[] {
  const name = basename(path);
  let text: string;
  try {
    text = readFileSync(path, "utf8");
  } catch {
    throw new LoadbookError(`can't read ${path}`);
  }
  const profiles = new Map<string, Profile>();
  const rows = parseCsv(name, text, ["point", "start", "wh", "flag"]);
  rows.forEach(([id, start, wh, flag], n) => {
    if (flag !== "" && flag !== "doubtful") throw new LoadbookError(`${name}, line ${n + 2}: there is no flag ${flag}`);
    if (!profiles.has(id)) profiles.set(id, folder.profile(folder.point(id).id));
    profiles.get(id)!.put(parseMoment(start), { wh: parseWh(name, n + 2, wh), doubtful: flag === "doubtful" });
  });
  for (const [id, profile] of profiles) {
    folder.saveProfile(id, profile);
    const substitutes = folder.substitutes(id);
    for (const start of [...substitutes.keys()]) if (profile.value(start) !== undefined) substitutes.delete(start);
    folder.saveSubstitutes(id, substitutes);
  }
  return [`${rows.length} rows for ${profiles.size} points`];
}
