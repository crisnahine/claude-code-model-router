import { run } from "./commands.ts";
import { LoadbookError } from "./errors.ts";

try {
  const lines = run(process.argv.slice(2));
  if (lines.length) console.log(lines.join("\n"));
} catch (error) {
  if (!(error instanceof LoadbookError)) throw error;
  console.error(`loadbook: ${error.message}`);
  process.exitCode = 1;
}
