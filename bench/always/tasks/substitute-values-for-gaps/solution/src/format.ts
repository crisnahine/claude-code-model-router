/** Watt-hours as kilowatt-hours with three decimals. */
export function kwh(wh: number): string {
  return `${Math.floor(wh / 1000)}.${String(wh % 1000).padStart(3, "0")}`;
}

/** How many percent of a whole a part is, with one decimal, a half going up. */
export function percent(part: number, whole: number): string {
  const tenths = Math.floor((2000 * part + whole) / (2 * whole));
  return `${Math.floor(tenths / 10)}.${tenths % 10}`;
}
