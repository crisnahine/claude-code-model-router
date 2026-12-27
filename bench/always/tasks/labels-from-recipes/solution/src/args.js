import { isDate } from "./dates.js";
import { LarderError } from "./errors.js";

const READ = {
  data: (text) => text,
  date: dateFrom,
  since: dateFrom,
  pieces: (text) => {
    if (!/^[1-9]\d*$/.test(text)) throw new LarderError(`not a number of pieces: ${text}`);
    return Number(text);
  },
};

function dateFrom(text) {
  if (!isDate(text)) throw new LarderError(`not a date: ${text}`);
  return text;
}

/** The command with its arguments and options. `commands` says for each what it takes; `--data` goes with all. */
export function parseArgs(argv, commands) {
  const [command, ...rest] = argv;
  if (!Object.hasOwn(commands, command ?? "")) {
    throw new LarderError(`the commands are ${Object.keys(commands).sort().join(", ")}`);
  }
  const { takes, options: known } = commands[command];
  const args = {};
  const options = {};
  while (rest.length > 0) {
    const word = rest.shift();
    if (word.startsWith("--")) {
      const name = word.slice(2);
      if (name !== "data" && !known.includes(name)) throw new LarderError(`${command} has no option ${word}`);
      if (rest.length === 0) throw new LarderError(`${word} needs a value`);
      options[name] = READ[name](rest.shift());
    } else {
      const next = takes[Object.keys(args).length];
      if (next === undefined) throw new LarderError(`${command} takes no ${word}`);
      args[next] = word;
    }
  }
  const missing = takes[Object.keys(args).length];
  if (missing !== undefined) throw new LarderError(`${command} needs a ${missing}`);
  return { command, args, options };
}
