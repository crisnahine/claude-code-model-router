const NUMBER = /^([<>]?)(\d+(?:\.\d+)?)$/;

/**
 * Read the value of a result (docs/analysers.md).
 * @returns {?{sign: string, number: number}} `sign` is "<", ">" or empty. Null when the value is a word.
 */
export function readValue(text) {
  const found = NUMBER.exec(text);
  return found ? { sign: found[1], number: Number(found[2]) } : null;
}
