import { quartersOfMonth } from "./clock.ts";
import { formatCsv } from "./csv.ts";
import type { DataFolder } from "./folder.ts";
import { kwh, percent } from "./format.ts";

export function monthLines(folder: DataFolder, month: string): string[] {
  const quarters = quartersOfMonth(month);
  const rows = folder.points().map((point) => {
    const profile = folder.profile(point.id);
    const substitutes = folder.substitutes(point.id);
    let sum = 0;
    let missing = 0;
    let filled = 0;
    for (const start of quarters) {
      const value = profile.value(start);
      const substitute = substitutes.get(start);
      if (value !== undefined) sum += value;
      else if (substitute) {
        sum += substitute.wh;
        filled += 1;
      } else missing += 1;
    }
    return [point.id, kwh(sum), missing, filled, percent(filled, quarters.length)];
  });
  return formatCsv(["point", "kwh", "missing", "substitutes", "share"], rows).trimEnd().split("\n");
}
