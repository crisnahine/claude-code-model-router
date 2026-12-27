import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = fileURLToPath(new URL("..", import.meta.url));

/** The rows of a CSV file as objects. A cell with a comma in it is in double quotes. */
export function readRows(...path) {
  const [head, ...lines] = readFileSync(join(ROOT, ...path), "utf8").trimEnd().split("\n").map(cells);
  return lines.map((line) => Object.fromEntries(head.map((name, index) => [name, line[index]])));
}

function cells(line) {
  return [...line.matchAll(/(?:^|,)(?:"([^"]*)"|([^,]*))/g)].map((match) => match[1] ?? match[2]);
}

/** Every line of every list in deliveries/, as it was typed. */
export function deliveryLines() {
  const months = readdirSync(join(ROOT, "deliveries"), { withFileTypes: true }).filter((entry) => entry.isDirectory());
  return months.flatMap(({ name: month }) =>
    readdirSync(join(ROOT, "deliveries", month)).flatMap((file) =>
      readRows("deliveries", month, file).map((row) => ({ ...row, bakery: file.replace(".csv", "") })),
    ),
  );
}
