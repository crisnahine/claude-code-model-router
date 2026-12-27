import { csvLine } from "./format.ts";
import { bounds } from "./moments.ts";
import type { Places } from "./places.ts";
import type { Book, MeterPage } from "./types.ts";

/** What each meter counted in a month, see docs/commands.md. */
export function monthlyLines(book: Book, month: string, places: Places): string[] {
  const [start, end] = bounds(month);
  const pages = new Map(book.meters.map((page) => [page.meter, page]));
  const replaced = new Set(book.meters.map((page) => page.replaces));
  const lines = ["meter;place;wh"];
  for (const page of book.meters) {
    if (replaced.has(page.meter)) continue;
    let total: number | null = null;
    for (const each of chain(page, pages)) {
      const wh = counted(each, start, end);
      if (wh !== null) total = (total ?? 0) + wh;
    }
    if (total !== null) lines.push(csvLine([String(page.meter), places.get(page.meter) ?? "", String(total)]));
  }
  return lines;
}

/** A meter, the one it replaces, the one before that, and so on. */
function chain(page: MeterPage, pages: Map<number, MeterPage>): MeterPage[] {
  const found = [page];
  for (let next = page.replaces; next !== null; ) {
    const before = pages.get(next);
    if (!before || found.includes(before)) break;
    found.push(before);
    next = before.replaces;
  }
  return found;
}

function counted(page: MeterPage, start: string, end: string): number | null {
  const until = page.readings.filter((reading) => reading.at <= end);
  const first = until.findLast((reading) => reading.at <= start) ?? until[0];
  const last = until.at(-1);
  if (!first || !last || first === last) return null;
  return last.wh - first.wh;
}
