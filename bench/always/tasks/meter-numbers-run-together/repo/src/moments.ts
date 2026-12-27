import { TallyError } from "./errors.ts";

const MOMENT = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/;
const MONTH = /^(\d{4})-(0[1-9]|1[0-2])$/;

/** Whether a text is a moment as the gateways and the book write it. Such texts sort by time. */
export function isMoment(text: unknown): text is string {
  return typeof text === "string" && MOMENT.test(text) && !Number.isNaN(Date.parse(text));
}

/** The first moment of a month and the first one of the next. */
export function bounds(month: string): [string, string] {
  const found = MONTH.exec(month);
  if (!found) throw new TallyError(`${month} is not a month such as 2026-11`);
  const [year, number] = [Number(found[1]), Number(found[2])];
  const next = number === 12 ? `${String(year + 1).padStart(4, "0")}-01` : `${found[1]}-${String(number + 1).padStart(2, "0")}`;
  return [`${month}-01T00:00:00Z`, `${next}-01T00:00:00Z`];
}

/** The moment so many hours before another. */
export function hoursBefore(moment: string, hours: number): string {
  return new Date(Date.parse(moment) - hours * 3_600_000).toISOString().replace(/\.\d{3}Z$/, "Z");
}
