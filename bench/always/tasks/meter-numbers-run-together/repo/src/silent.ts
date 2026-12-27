import { TallyError } from "./errors.ts";
import { hoursBefore, isMoment } from "./moments.ts";
import type { Book } from "./types.ts";

/** The numbers of the meters that haven't been heard of for more than so many hours. */
export function silentLines(book: Book, hours: string, now: string): string[] {
  if (!/^\d{1,5}$/.test(hours)) throw new TallyError(`${hours} is not a number of hours`);
  if (!isMoment(now)) throw new TallyError(`${now} is not a time such as 2026-11-03T06:00:00Z`);
  const limit = hoursBefore(now, Number(hours));
  const replaced = new Set(book.meters.map((page) => page.replaces));
  return book.meters
    .filter((page) => !replaced.has(page.meter) && page.readings.every((reading) => reading.at < limit))
    .map((page) => String(page.meter));
}
