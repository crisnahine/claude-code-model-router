/** Reads the lines of a meter, `2026-12-07T10:00:00.250Z -23.5`. docs/meters.md has the format. */

const LINE = /^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z) (-inf|[+-]?\d+(?:\.\d+)?)$/;

/** Gives `{ at, db }`, or null for a line that is cut off. */
export function readLine(line) {
  const found = LINE.exec(line.trim());
  if (!found) return null;
  const at = Date.parse(found[1]);
  if (Number.isNaN(at)) return null;
  return { at, db: found[2] === '-inf' ? -Infinity : Number(found[2]) };
}

export function readMeter(text) {
  return text.split('\n').map(readLine).filter((reading) => reading !== null);
}
