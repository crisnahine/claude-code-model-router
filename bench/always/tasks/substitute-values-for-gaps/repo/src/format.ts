/** Watt-hours as kilowatt-hours with three decimals. */
export function kwh(wh: number): string {
  return `${Math.floor(wh / 1000)}.${String(wh % 1000).padStart(3, "0")}`;
}
