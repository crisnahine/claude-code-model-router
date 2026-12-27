import { formatMoment, quartersOfMonth } from "./clock.ts";
import { formatCsv } from "./csv.ts";
import type { DataFolder } from "./folder.ts";

/** The file for the grid operator. */
export function exportLines(folder: DataFolder, id: string, month: string): string[] {
  const profile = folder.profile(folder.point(id).id);
  const substitutes = folder.substitutes(id);
  const rows = quartersOfMonth(month).map((start) => {
    const value = profile.value(start);
    if (value !== undefined) return [formatMoment(start), value, "W"];
    const substitute = substitutes.get(start);
    return substitute ? [formatMoment(start), substitute.wh, "E"] : [formatMoment(start), "", "F"];
  });
  return formatCsv(["start", "wh", "status"], rows).trimEnd().split("\n");
}
