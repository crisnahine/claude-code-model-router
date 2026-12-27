import { columns, kwh } from "./format.ts";
import type { Places } from "./places.ts";
import type { Book } from "./types.ts";

export function listLines(book: Book, places: Places): string[] {
  const rows = book.meters.map((page) => {
    const last = page.readings.at(-1);
    const count = page.readings.length;
    return [
      String(page.meter),
      places.get(page.meter) ?? "-",
      `${count} reading${count === 1 ? "" : "s"}`,
      last ? `last ${last.at}` : "",
      last ? kwh(last.wh) : "",
    ];
  });
  return columns(rows, [0, 2, 4]);
}
