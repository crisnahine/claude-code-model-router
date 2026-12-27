import { readFileSync } from "node:fs";
import { TallyError } from "./errors.ts";

export type Places = Map<bigint, string>;

/** The list of places: a first line with the names of the columns, then `meter;place`. */
export function readPlaces(path: string): Places {
  let text: string;
  try {
    text = readFileSync(path, "utf8");
  } catch {
    throw new TallyError(`can't read the list of places ${path}`);
  }
  const places: Places = new Map();
  text.split(/\r?\n/).slice(1).forEach((line, n) => {
    if (!line.trim()) return;
    const [number, ...rest] = line.split(";");
    if (!/^\s*\d+\s*$/.test(number) || !rest.length) throw new TallyError(`${path}, line ${n + 2}: no meter and place`);
    places.set(BigInt(number.trim()), rest.join(";").trim());
  });
  return places;
}
