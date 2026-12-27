export class UsageError extends Error {}

const USAGE = "usage: packlist <date> [--tour <number>] [--json] [--data <folder>]";

export function parseArgs(argv) {
  const options = { date: null, tour: null, json: false, data: null };
  const rest = [...argv];
  while (rest.length > 0) {
    const arg = rest.shift();
    if (arg === "--json") options.json = true;
    else if (arg === "--tour") options.tour = tourNumber(rest.shift());
    else if (arg === "--data") options.data = value(arg, rest.shift());
    else if (arg.startsWith("--") || options.date !== null) throw new UsageError(USAGE);
    else options.date = arg;
  }
  if (!/^\d{4}-\d\d-\d\d$/.test(options.date ?? "")) throw new UsageError(USAGE);
  return options;
}

function value(name, given) {
  if (given === undefined) throw new UsageError(`${name} needs a value`);
  return given;
}

function tourNumber(given) {
  const text = value("--tour", given);
  if (!/^[1-9]\d?$/.test(text)) throw new UsageError(`no such tour: ${text}`);
  return Number(text);
}
