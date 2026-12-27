import { kwh } from "./format.ts";
import type { MeterPage } from "./types.ts";

export function showLines(page: MeterPage): string[] {
  const swap = page.replaces === null ? "" : `, replaces ${page.replaces}`;
  return [
    `meter ${page.meter} behind ${page.gateway}${swap}`,
    ...page.readings.map((reading) => `${reading.at}  ${kwh(reading.wh).padStart(16)}${reading.note ? `  ${reading.note}` : ""}`),
  ];
}
