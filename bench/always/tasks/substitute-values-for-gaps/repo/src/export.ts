import { formatMoment, quartersOfMonth } from "./clock.ts";
import { formatCsv } from "./csv.ts";
import type { DataFolder } from "./folder.ts";

/** The file for the grid operator. */
export function exportLines(folder: DataFolder, id: string, month: string): string[] {
  const profile = folder.profile(folder.point(id).id);
  const rows = quartersOfMonth(month).map((start) => {
    const value = profile.value(start);
    return value === undefined ? [formatMoment(start), "", "F"] : [formatMoment(start), value, "W"];
  });
  return formatCsv(["start", "wh", "status"], rows).trimEnd().split("\n");
}
