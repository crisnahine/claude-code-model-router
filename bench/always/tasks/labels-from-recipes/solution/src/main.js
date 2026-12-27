import { fileURLToPath } from "node:url";
import { parseArgs } from "./args.js";
import { loadBook } from "./book.js";
import { cardCommand } from "./card.js";
import { changedCommand } from "./changed.js";
import { checkCommand } from "./check.js";
import { costCommand } from "./cost.js";
import { LarderError } from "./errors.js";
import { labelCommand } from "./label.js";
import { productsCommand } from "./products.js";
import { weighCommand } from "./weigh.js";

const DATA = fileURLToPath(new URL("../data", import.meta.url));

const COMMANDS = {
  card: { run: cardCommand, takes: ["product"], options: ["date"] },
  changed: { run: changedCommand, takes: [], options: ["date", "since"] },
  check: { run: checkCommand, takes: [], options: [] },
  cost: { run: costCommand, takes: ["product"], options: ["date"] },
  label: { run: labelCommand, takes: ["product"], options: ["date"] },
  products: { run: productsCommand, takes: [], options: ["date"] },
  weigh: { run: weighCommand, takes: ["product"], options: ["date", "pieces"] },
};

/**
 * Runs one command. `io` has the functions `out` and `err`, which take text, and `today` as "2026-12-14". Returns the
 * exit code: 0, or 2 after a mistake in the arguments or the data, which is on `err` then, with nothing on `out`.
 */
export function main(argv, io) {
  try {
    const { command, args, options } = parseArgs(argv, COMMANDS);
    const book = loadBook(options.data ?? DATA);
    const text = COMMANDS[command].run(book, { ...args, date: io.today, ...options });
    io.out(`${text}\n`);
    return 0;
  } catch (error) {
    if (!(error instanceof LarderError)) throw error;
    io.err(`larder: ${error.message}\n`);
    return 2;
  }
}
