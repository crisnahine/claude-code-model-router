import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Registry } from "./parks.ts";
import type { JournalEntry } from "./types.ts";

/** How long a controller keeps a set point (SND-2). */
const KEPT = 15 * 60 * 1000;

/** What each park could have delivered in the quarter hours of a month, in kilowatts, by park and moment (REP-2). */
export type Available = Map<string, Map<number, number>>;

export function readAvailable(folder: string, month: string): Available {
  const found: Available = new Map();
  const lines = readFileSync(join(folder, "available", `${month}.csv`), "utf8").trimEnd().split("\n").slice(1);
  for (const line of lines) {
    const [at, park, kw] = line.split(";");
    if (!found.has(park)) found.set(park, new Map());
    found.get(park)!.set(Date.parse(at), Number(kw));
  }
  return found;
}

/** One line for each connection: its id and the kilowatt-hours that it lost by orders. See docs/lost-energy.md. */
export function reportLines(registry: Registry, journal: JournalEntry[], available: Available): string[] {
  return registry.connections.map((connection) => {
    const park = connection.parks[0];
    const sent = journal.filter((entry) => entry.park === park.id).map((entry) => ({ at: Date.parse(entry.at), kw: entry.kw })).sort((a, b) => a.at - b.at);
    let lostKwh = 0;
    let next = 0;
    let setPoint: { at: number; kw: number | null } | null = null;
    for (const [at, kw] of [...(available.get(park.id) ?? [])].sort(([a], [b]) => a - b)) {
      while (next < sent.length && sent[next].at <= at) setPoint = sent[next++];
      if (!setPoint || setPoint.kw === null || at - setPoint.at >= KEPT) continue;
      lostKwh += Math.max(0, kw - setPoint.kw) / 4;
    }
    return `${connection.id};${Math.round(lostKwh)}`;
  });
}
