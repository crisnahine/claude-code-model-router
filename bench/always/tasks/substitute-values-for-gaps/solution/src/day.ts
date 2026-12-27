import { clockTime, quartersOfDay } from "./clock.ts";
import type { DataFolder } from "./folder.ts";

export function dayLines(folder: DataFolder, id: string, day: string): string[] {
  const profile = folder.profile(folder.point(id).id);
  const substitutes = folder.substitutes(id);
  return quartersOfDay(day).map((start) => {
    const sent = profile.sent(start);
    const substitute = substitutes.get(start);
    if (substitute && profile.value(start) === undefined) return `${clockTime(start)};${substitute.wh};s`;
    if (!sent) return `${clockTime(start)};;-`;
    return `${clockTime(start)};${sent.wh};${sent.doubtful ? "?" : ""}`;
  });
}
