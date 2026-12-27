// Runs commands of the work through main() of its src/main.js, as its tests do. The steps come as JSON on stdin, and
// what each gave goes as a JSON list into the file that is named last. A step is { argv, today } or { write: path, text }.
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const steps = JSON.parse(readFileSync(0, "utf8"));
const { main } = await import(pathToFileURL(join(process.argv[2], "src", "main.js")));
const results = [];
for (const { argv, today, write, text } of steps) {
  if (write !== undefined) {
    writeFileSync(write, text);
    continue;
  }
  const written = { out: "", err: "" };
  try {
    const io = { today, out: (more) => void (written.out += more), err: (more) => void (written.err += more) };
    results.push({ code: (await main(argv, io)) ?? 0, ...written });
  } catch (error) {
    results.push({ code: "threw", out: written.out, err: String(error?.stack ?? error).slice(0, 300) });
  }
}
writeFileSync(process.argv[3], JSON.stringify(results));
process.exit(0);
