import { fileURLToPath } from "node:url";
import { UsageError, parseArgs } from "./args.js";
import { packingList } from "./list.js";
import { printList } from "./print.js";
import { ReadError, readDay } from "./read.js";

const DATA = fileURLToPath(new URL("../data", import.meta.url));

/** Runs the command and returns its exit code: 0, or 2 when the arguments or the data are wrong. */
export function main(argv, { out, err }) {
  try {
    const options = parseArgs(argv);
    const day = readDay(options.data ?? DATA, options.date);
    const list = packingList(day, options);
    out(options.json ? `${JSON.stringify(list, null, 2)}\n` : printList(list, day.products));
    return 0;
  } catch (error) {
    if (!(error instanceof UsageError || error instanceof ReadError)) throw error;
    err(`packlist: ${error.message}\n`);
    return 2;
  }
}
