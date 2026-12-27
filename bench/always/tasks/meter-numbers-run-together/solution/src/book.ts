import { existsSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { TallyError } from "./errors.ts";
import { parseExact, writeExact } from "./json.ts";
import type { Book, GatewayFile, MeterPage, Reading } from "./types.ts";

export function emptyBook(): Book {
  return { version: 1, meters: [] };
}

export function openBook(path: string): Book {
  if (!existsSync(path)) throw new TallyError(`there is no book ${path}`);
  let book: any;
  try {
    book = parseExact(readFileSync(path, "utf8"));
  } catch {
    throw new TallyError(`${path} is not a book`);
  }
  if (book?.version !== 1 || !Array.isArray(book.meters)) throw new TallyError(`${path} is not a book of version 1`);
  return book;
}

/** Written beside the old one first, so that the billing office never opens half a book. */
export function saveBook(path: string, book: Book): void {
  const beside = `${path}.new`;
  writeFileSync(beside, writeExact(book) + "\n");
  renameSync(beside, path);
}

/** Puts the readings of the files into the book and returns how many there were. */
export function take(book: Book, files: GatewayFile[]): number {
  const pages = new Map<bigint, MeterPage>(book.meters.map((page) => [page.meter, page]));
  let count = 0;
  for (const file of files) {
    for (const entry of file.readings) {
      let page = pages.get(entry.meter);
      if (!page) {
        page = { meter: entry.meter, gateway: file.gateway, replaces: null, readings: [] };
        pages.set(entry.meter, page);
      }
      if (entry.replaces !== undefined) page.replaces = entry.replaces;
      const reading: Reading = { at: entry.at, wh: entry.wh };
      if (entry.note) reading.note = entry.note;
      put(page.readings, reading);
      if (page.readings.at(-1) === reading) page.gateway = file.gateway;
      count += 1;
    }
  }
  book.meters = [...pages.values()].sort((a, b) => (a.meter < b.meter ? -1 : 1));
  return count;
}

/** Keeps the readings in the order of time, with one for a moment. */
function put(readings: Reading[], reading: Reading): void {
  let at = readings.length;
  while (at > 0 && readings[at - 1].at > reading.at) at -= 1;
  const same = at > 0 && readings[at - 1].at === reading.at;
  readings.splice(same ? at - 1 : at, same ? 1 : 0, reading);
}

export function pageOf(book: Book, meter: bigint): MeterPage {
  const page = book.meters.find((each) => each.meter === meter);
  if (!page) throw new TallyError(`no meter ${meter} in the book`);
  return page;
}
