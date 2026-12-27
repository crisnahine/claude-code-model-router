import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { emptyBook, openBook, pageOf, saveBook, take } from "./book.ts";
import { TallyError } from "./errors.ts";
import { readInbox } from "./inbox.ts";
import { listLines } from "./list.ts";
import { monthlyLines } from "./monthly.ts";
import { readPlaces } from "./places.ts";
import { showLines } from "./show.ts";
import { silentLines } from "./silent.ts";

const PLACES = join(dirname(fileURLToPath(import.meta.url)), "..", "data", "places.csv");
const USAGE = `usage: import <inbox> <book>
       list <book> [--places <file>]
       show <book> <meter>
       monthly <book> <month> [--places <file>]
       silent <book> <hours> --now <time>`;

/** Runs one command and returns the lines that it prints. */
export function run(argv: string[]): string[] {
  const { words, options } = split(argv);
  const [command, ...given] = words;
  const places = () => readPlaces(options.places ?? PLACES);
  if (command === "import" && given.length === 2) {
    const [inbox, path] = given;
    const files = readInbox(inbox);
    const book = existsSync(path) ? openBook(path) : emptyBook();
    const count = take(book, files);
    saveBook(path, book);
    return [`${files.length} files, ${count} readings, ${book.meters.length} meters in the book`];
  }
  if (command === "list" && given.length === 1) return listLines(openBook(given[0]), places());
  if (command === "show" && given.length === 2) {
    if (!/^\d+$/.test(given[1])) throw new TallyError(`${given[1]} is not a meter number`);
    return showLines(pageOf(openBook(given[0]), Number(given[1])));
  }
  if (command === "monthly" && given.length === 2) return monthlyLines(openBook(given[0]), given[1], places());
  if (command === "silent" && given.length === 2 && options.now) return silentLines(openBook(given[0]), given[1], options.now);
  throw new TallyError(USAGE);
}

function split(argv: string[]): { words: string[]; options: Record<string, string> } {
  const words: string[] = [];
  const options: Record<string, string> = {};
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === "--places" || argv[i] === "--now") {
      if (argv[i + 1] === undefined) throw new TallyError(`${argv[i]} needs a value`);
      options[argv[i].slice(2)] = argv[i + 1];
      i += 1;
    } else words.push(argv[i]);
  }
  return { words, options };
}
