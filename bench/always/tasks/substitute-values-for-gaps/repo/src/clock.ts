import { LoadbookError } from "./errors.ts";

/** A quarter hour, in milliseconds. Every quarter hour is named by the moment at which it begins. */
export const QUARTER = 15 * 60 * 1000;
const HOUR = 4 * QUARTER;
const ZONE = "Europe/Berlin";

const MOMENT = /^\d{4}-\d{2}-\d{2}T\d{2}:(00|15|30|45):00Z$/;
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/;

const inZone = new Intl.DateTimeFormat("en-GB", {
  timeZone: ZONE, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
});
const offsets = new Map<number, number>();

/** How far the clock in the grid area is ahead of UTC at a moment. */
function offset(moment: number): number {
  const hour = Math.floor(moment / HOUR) * HOUR;
  let found = offsets.get(hour);
  if (found === undefined) {
    const parts = Object.fromEntries(inZone.formatToParts(hour).map((part) => [part.type, part.value]));
    found = Date.UTC(+parts.year, +parts.month - 1, +parts.day, +parts.hour, +parts.minute) - hour;
    offsets.set(hour, found);
  }
  return found;
}

/** The moment that a text such as 2026-10-06T22:15:00Z names. */
export function parseMoment(text: string): number {
  const moment = MOMENT.test(text) ? Date.parse(text) : NaN;
  if (Number.isNaN(moment)) throw new LoadbookError(`${text} is not the beginning of a quarter hour`);
  return moment;
}

export function formatMoment(moment: number): string {
  return `${new Date(moment).toISOString().slice(0, 19)}Z`;
}

/** The day of a moment by the clock in the grid area, as 2026-10-07. */
export function dayOf(moment: number): string {
  return new Date(moment + offset(moment)).toISOString().slice(0, 10);
}

/** The clock time of a moment in the grid area, as 00:15. */
export function clockTime(moment: number): string {
  return new Date(moment + offset(moment)).toISOString().slice(11, 16);
}

/** The day so many days after another one, or before it. */
export function addDays(day: string, count: number): string {
  return new Date(Date.parse(`${day}T00:00:00Z`) + count * 24 * HOUR).toISOString().slice(0, 10);
}

/** 0 for a Sunday, 1 for a Monday, up to 6 for a Saturday. */
export function weekday(day: string): number {
  return new Date(`${day}T00:00:00Z`).getUTCDay();
}

/** The moment at which a day begins in the grid area. */
export function dayStart(day: string): number {
  const midnight = Date.parse(`${day}T00:00:00Z`);
  return midnight - offset(midnight - offset(midnight));
}

/** Every quarter hour of a day: 96 of them, or 92, or 100. */
export function quartersOfDay(day: string): number[] {
  if (!DATE.test(day) || Number.isNaN(Date.parse(`${day}T00:00:00Z`))) throw new LoadbookError(`${day} is not a date`);
  return range(dayStart(day), dayStart(addDays(day, 1)));
}

/** Every quarter hour of a month. */
export function quartersOfMonth(month: string): number[] {
  if (!MONTH.test(month)) throw new LoadbookError(`${month} is not a month such as 2026-10`);
  const first = `${month}-01`;
  const next = `${addDays(first, 31).slice(0, 7)}-01`;
  return range(dayStart(first), dayStart(next));
}

function range(from: number, to: number): number[] {
  return Array.from({ length: (to - from) / QUARTER }, (_, n) => from + n * QUARTER);
}
