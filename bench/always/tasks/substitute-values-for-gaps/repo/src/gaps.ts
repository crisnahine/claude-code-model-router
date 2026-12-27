import { QUARTER, dayOf, formatMoment, quartersOfMonth } from "./clock.ts";
import type { DataFolder } from "./folder.ts";
import type { Profile } from "./profile.ts";

export interface Gap {
  start: number;
  count: number;
}

/** The gaps of a profile, in the order of time. See `gaps` in docs/commands.md for what a gap is. */
export function gapsOf(profile: Profile): Gap[] {
  const gaps: Gap[] = [];
  const starts = profile.starts();
  for (let n = 1; n < starts.length; n += 1) {
    const count = (starts[n] - starts[n - 1]) / QUARTER - 1;
    if (count > 0) gaps.push({ start: starts[n - 1] + QUARTER, count });
  }
  return gaps;
}

/** Those that begin in a month. */
export function gapsOfMonth(profile: Profile, month: string): Gap[] {
  return gapsOf(profile).filter((gap) => dayOf(gap.start).startsWith(`${month}-`));
}

export function gapLines(folder: DataFolder, month: string): string[] {
  quartersOfMonth(month); // refuses what is no month
  return folder.points().flatMap((point) =>
    gapsOfMonth(folder.profile(point.id), month).map((gap) => `${point.id};${formatMoment(gap.start)};${gap.count}`));
}
