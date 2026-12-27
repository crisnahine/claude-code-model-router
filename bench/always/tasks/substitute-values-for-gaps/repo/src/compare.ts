import { quartersOfMonth } from "./clock.ts";
import type { DataFolder } from "./folder.ts";

/** Main meters beside their check meters, over the quarter hours that have a value on both. */
export function compareLines(folder: DataFolder, month: string): string[] {
  const quarters = quartersOfMonth(month);
  return folder.points().filter((point) => point.check !== null).map((point) => {
    const [main, check] = [folder.profile(point.id), folder.profile(point.check!)];
    const both = quarters.filter((start) => main.value(start) !== undefined && check.value(start) !== undefined);
    const sum = (of: typeof main) => both.reduce((total, start) => total + of.value(start)!, 0);
    return [point.id, point.check, both.length, sum(main), sum(check)].join(";");
  });
}
