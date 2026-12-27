import { LoadbookError } from "./errors.ts";

/** The rows of a file split by semicolons, each with as many cells as the first line has names. */
export function parseCsv(name: string, text: string, columns: string[]): string[][] {
  const lines = text.split(/\r?\n/);
  if (lines.at(-1) === "") lines.pop();
  if (lines[0] !== columns.join(";")) throw new LoadbookError(`${name} doesn't begin with ${columns.join(";")}`);
  return lines.slice(1).map((line, n) => {
    const cells = line.split(";");
    if (cells.length !== columns.length) throw new LoadbookError(`${name}, line ${n + 2}: ${cells.length} cells, not ${columns.length}`);
    return cells;
  });
}

export function formatCsv(columns: string[], rows: (string | number)[][]): string {
  return [columns, ...rows].map((row) => row.join(";") + "\n").join("");
}

/** Watt-hours, or a register in watt-hours: a whole number that isn't below zero. */
export function parseWh(name: string, line: number, cell: string): number {
  if (!/^\d{1,15}$/.test(cell)) throw new LoadbookError(`${name}, line ${line}: ${cell || "nothing"} is not a number of watt-hours`);
  return Number(cell);
}
