/** One line of a CSV file, with quotes where they are needed. */
export function csvLine(values: (string | number)[]): string {
  return values.map((value) => {
    const text = String(value);
    return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
  }).join(",") + "\n";
}
