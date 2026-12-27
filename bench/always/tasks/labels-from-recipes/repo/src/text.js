/** Cents as "€ 6.80". */
export function euros(cents) {
  return `€ ${(cents / 100).toFixed(2)}`;
}

/** Grams for a sheet: "850 g", or from a kilo on "12.350 kg". */
export function weight(grams) {
  return grams < 1000 ? `${Math.round(grams)} g` : `${(grams / 1000).toFixed(3)} kg`;
}

/** Rows of two texts, the first on the left and the second on the right. */
export function columns(rows) {
  const left = Math.max(...rows.map(([name]) => name.length));
  const right = Math.max(...rows.map(([, value]) => value.length));
  return rows.map(([name, value]) => `${name.padEnd(left)}  ${value.padStart(right)}`);
}
