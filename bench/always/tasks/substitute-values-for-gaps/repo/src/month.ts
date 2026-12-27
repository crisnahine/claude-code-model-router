import { quartersOfMonth } from "./clock.ts";
import { formatCsv } from "./csv.ts";
import type { DataFolder } from "./folder.ts";
import { kwh } from "./format.ts";

export function monthLines(folder: DataFolder, month: string): string[] {
  const quarters = quartersOfMonth(month);
  const rows = folder.points().map((point) => {
    const profile = folder.profile(point.id);
    let sum = 0;
    let missing = 0;
    for (const start of quarters) {
      const value = profile.value(start);
      if (value === undefined) missing += 1;
      else sum += value;
    }
    return [point.id, kwh(sum), missing];
  });
  return formatCsv(["point", "kwh", "missing"], rows).trimEnd().split("\n");
}
