import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { COMMANDS } from "./commands.js";
import { Refused, UsageError } from "./errors.js";
import { isTime } from "./times.js";

const DATA = fileURLToPath(new URL("../data", import.meta.url));

function clock() {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

function parse(args) {
  try {
    return parseArgs({ args, allowPositionals: true, options: { data: { type: "string" }, now: { type: "string" } } });
  } catch (error) {
    throw new UsageError(error.message);
  }
}

export function run(args) {
  const { values, positionals } = parse(args);
  // The name of a command has one word or two.
  const words = Object.hasOwn(COMMANDS, positionals.slice(0, 2).join(" ")) ? 2 : 1;
  const name = positionals.slice(0, words).join(" ");
  const rest = positionals.slice(words);
  if (!Object.hasOwn(COMMANDS, name)) throw new UsageError(`commands: ${Object.keys(COMMANDS).join(", ")}`);
  const [takes, does] = COMMANDS[name];
  if (rest.length !== takes.length) throw new UsageError(`usage: ${name} ${takes.map((each) => `<${each}>`).join(" ")}`);
  const now = values.now ?? clock();
  if (!isTime(now)) throw new UsageError(`${now} is no time`);
  return does({ folder: values.data ?? DATA, now }, ...rest);
}

export function main(args) {
  try {
    process.stdout.write(`${JSON.stringify(run(args), null, 2)}\n`);
  } catch (error) {
    if (error instanceof Refused) {
      process.stderr.write(`${JSON.stringify({ error: { code: error.code, message: error.message } })}\n`);
      process.exitCode = 1;
    } else if (error instanceof UsageError) {
      process.stderr.write(`${error.message}\n`);
      process.exitCode = 2;
    } else {
      throw error;
    }
  }
}
