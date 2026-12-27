import { formatMoment, quartersOfMonth } from "./clock.ts";
import type { DataFolder } from "./folder.ts";

export function peakLines(folder: DataFolder, month: string): string[] {
  const quarters = quartersOfMonth(month);
  const lines: string[] = [];
  for (const point of folder.points()) {
    const profile = folder.profile(point.id);
    let best: { start: number; wh: number } | null = null;
    for (const start of quarters) {
      const wh = profile.value(start);
      if (wh !== undefined && (!best || wh > best.wh)) best = { start, wh };
    }
    if (best) lines.push(`${point.id};${best.wh};${formatMoment(best.start)}`);
  }
  return lines;
}
