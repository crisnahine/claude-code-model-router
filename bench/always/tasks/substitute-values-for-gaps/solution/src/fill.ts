import { QUARTER, addDays, clockTime, dayOf, formatMoment, quartersOfDay, quartersOfMonth, weekday } from "./clock.ts";
import type { DataFolder, Point, Reading } from "./folder.ts";
import { type Gap, gapsOfMonth } from "./gaps.ts";
import type { Profile } from "./profile.ts";

const LONGEST_LINE = 8;
const LONGEST_BY_DAYS = 7 * 96;
const DAYS_BACK = 28;
const FEWEST_DAYS = 2;
const MOST_DAYS = { load: 4, solar: 5 };
/** Every mean of two, three, four or five whole numbers is a whole number of sixtieths. */
const SIXTIETHS = 60;

/** What became of a gap: its substitutes in whole watt-hours, or none if it stays open. */
interface Outcome {
  method: string;
  values: number[] | null;
}

/** Substitutes before they are rounded: whole numbers of parts, `parts` of which make a watt-hour. */
interface Exact {
  method: string;
  shares: number[];
  parts: number;
}

/** Works out the substitutes for the gaps that begin in a month. See docs/substitute-values.md. */
export function fillLines(folder: DataFolder, month: string, dryRun: boolean): string[] {
  quartersOfMonth(month); // refuses what is no month
  const holidays = new Set(folder.holidays());
  const lines: string[] = [];
  let filled = 0;
  for (const point of folder.points()) {
    const profile = folder.profile(point.id);
    const check = point.check === null ? null : folder.profile(point.check);
    const register = folder.register(point.id);
    const substitutes = folder.substitutes(point.id);
    for (const start of [...substitutes.keys()]) if (profile.value(start) !== undefined) substitutes.delete(start);
    for (const gap of gapsOfMonth(profile, month)) {
      const quarters = quartersOf(gap);
      const { method, values } = outcome(point, profile, check, register, holidays, gap);
      quarters.forEach((start, n) => (values ? substitutes.set(start, { wh: values[n], method }) : substitutes.delete(start)));
      if (values) filled += 1;
      lines.push(`${point.id};${formatMoment(gap.start)};${gap.count};${method}`);
    }
    if (!dryRun) folder.saveSubstitutes(point.id, substitutes);
  }
  return [...lines, `${lines.length} gaps, ${filled} filled, ${lines.length - filled} open`];
}

function outcome(point: Point, profile: Profile, check: Profile | null, register: Reading[], holidays: Set<string>, gap: Gap): Outcome {
  const checked = quartersOf(gap).map((start) => check?.value(start));
  if (checked.every((value) => value !== undefined)) return { method: "check", values: checked };
  if (gap.count > LONGEST_BY_DAYS) return { method: "open: too long", values: null };
  const exact = gap.count <= LONGEST_LINE ? line(profile, gap) : days(point, profile, holidays, gap);
  if (!exact) return { method: "open: no comparison days", values: null };
  const energy = energyOf(profile, register, gap);
  if (energy === null) return { method: exact.method, values: exact.shares.map((share) => Math.floor((2 * share + exact.parts) / (2 * exact.parts))) };
  if (energy < 0) return { method: "open: register conflict", values: null };
  return { method: `${exact.method}+register`, values: share(energy, exact.shares) };
}

function quartersOf(gap: Gap): number[] {
  return Array.from({ length: gap.count }, (_, n) => gap.start + n * QUARTER);
}

function line(profile: Profile, gap: Gap): Exact {
  const before = profile.value(gap.start - QUARTER)!;
  const after = profile.value(gap.start + gap.count * QUARTER)!;
  const parts = gap.count + 1;
  return { method: "line", parts, shares: quartersOf(gap).map((_, n) => before * (parts - n - 1) + after * (n + 1)) };
}

function days(point: Point, profile: Profile, holidays: Set<string>, gap: Gap): Exact | null {
  const kind = (day: string) => {
    if (point.kind === "solar") return "any";
    if (holidays.has(day) || weekday(day) === 0) return "sunday";
    return weekday(day) === 6 ? "saturday" : "workday";
  };
  const first = dayOf(gap.start);
  const earlier = Array.from({ length: DAYS_BACK }, (_, n) => addDays(first, -1 - n)).map((day) => {
    const values = new Map<string, number | undefined>();
    for (const start of quartersOfDay(day)) if (!values.has(clockTime(start))) values.set(clockTime(start), profile.value(start));
    return { kind: kind(day), values };
  });
  const shares: number[] = [];
  for (const start of quartersOf(gap)) {
    const [like, time] = [kind(dayOf(start)), clockTime(start)];
    const values = earlier.filter((day) => day.kind === like).map((day) => day.values.get(time)).filter((value) => value !== undefined).slice(0, MOST_DAYS[point.kind]);
    if (values.length < FEWEST_DAYS) return null;
    shares.push((values.reduce((sum, value) => sum + value, 0) * SIXTIETHS) / values.length);
  }
  return { method: "days", parts: SIXTIETHS, shares };
}

/** What flowed during a gap by the register, or null if the register can't tell. */
function energyOf(profile: Profile, register: Reading[], gap: Gap): number | null {
  const end = gap.start + gap.count * QUARTER;
  const before = register.findLast((reading) => reading.at <= gap.start);
  const after = register.find((reading) => reading.at >= end);
  if (!before || !after) return null;
  let energy = after.wh - before.wh;
  for (let start = before.at; start < after.at; start += QUARTER) {
    if (start >= gap.start && start < end) continue;
    const value = profile.value(start);
    if (value === undefined) return null;
    energy -= value;
  }
  return energy;
}

/** Shares out an energy in whole watt-hours. In whole numbers throughout, as two may lose exactly the same by the rounding. */
function share(energy: number, shares: number[]): number[] {
  const weights = shares.some((each) => each > 0) ? shares.map(BigInt) : shares.map(() => 1n);
  const all = weights.reduce((sum, weight) => sum + weight, 0n);
  const values = weights.map((weight) => Number((weight * BigInt(energy)) / all));
  const lost = weights.map((weight) => (weight * BigInt(energy)) % all);
  const order = values.map((_, n) => n).sort((a, b) => (lost[a] === lost[b] ? a - b : lost[a] > lost[b] ? -1 : 1));
  const left = energy - values.reduce((sum, value) => sum + value, 0);
  for (const n of order.slice(0, left)) values[n] += 1;
  return values;
}
