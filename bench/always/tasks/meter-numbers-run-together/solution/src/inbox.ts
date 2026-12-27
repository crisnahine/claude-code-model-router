import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { TallyError } from "./errors.ts";
import { parseExact } from "./json.ts";
import { isMoment } from "./moments.ts";
import type { Entry, GatewayFile } from "./types.ts";

const MOST_WH = 999_999_999_999;

/** Every gateway file of a folder, in the order of the names. */
export function readInbox(folder: string): GatewayFile[] {
  let names: string[];
  try {
    names = readdirSync(folder).filter((name) => name.endsWith(".json")).sort();
  } catch {
    throw new TallyError(`can't read the folder ${folder}`);
  }
  return names.map((name) => parseGatewayFile(name, readFileSync(join(folder, name), "utf8")));
}

/** The text of one gateway file, checked against docs/gateway-files.md. */
export function parseGatewayFile(name: string, text: string): GatewayFile {
  let data: any;
  try {
    data = parseExact(text);
  } catch {
    throw new TallyError(`${name} is not JSON`);
  }
  if (typeof data?.gateway !== "string" || !data.gateway) throw new TallyError(`${name} names no gateway`);
  if (!isMoment(data.sent_at)) throw new TallyError(`${name} has no sent_at`);
  if (!Array.isArray(data.readings)) throw new TallyError(`${name} has no readings`);
  const readings = data.readings.map((raw: any, n: number): Entry => {
    const fail = (what: string) => new TallyError(`${name}, entry ${n + 1}: ${what}`);
    if (!isMeter(raw?.meter)) throw fail("no meter number");
    if (!isMoment(raw.at)) throw fail("no time");
    if (!Number.isInteger(raw.wh) || raw.wh < 0 || raw.wh > MOST_WH) throw fail("no register in whole watt-hours");
    const entry: Entry = { meter: raw.meter, at: raw.at, wh: raw.wh };
    if (raw.replaces !== undefined) {
      if (!isMeter(raw.replaces)) throw fail("replaces is no meter number");
      entry.replaces = raw.replaces;
    }
    if (raw.note !== undefined) {
      if (typeof raw.note !== "string") throw fail("the note is no text");
      if (raw.note) entry.note = raw.note;
    }
    return entry;
  });
  return { gateway: data.gateway, sent_at: data.sent_at, readings };
}

function isMeter(value: unknown): value is bigint {
  return typeof value === "bigint" && value > 0n;
}
