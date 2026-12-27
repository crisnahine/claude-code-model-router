/** An amount in mg as whole micrograms, which can be added and compared. */
export function micrograms(mg) {
  return Math.round(mg * 1000);
}
