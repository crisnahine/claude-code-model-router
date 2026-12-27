import { run } from "./commands.ts";
import { TallyError } from "./errors.ts";

try {
  const lines = run(process.argv.slice(2));
  if (lines.length) console.log(lines.join("\n"));
} catch (error) {
  if (!(error instanceof TallyError)) throw error;
  console.error(`tallybook: ${error.message}`);
  process.exitCode = 1;
}
