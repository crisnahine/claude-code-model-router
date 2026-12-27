// Reads the plan files of the folder argv[3] with the reader of the repository argv[2], as the recorders do, and prints, for each file, its jobs or
// what is wrong with it, as one line of JSON.
import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const { readPlan, recordings } = await import(pathToFileURL(join(resolve(process.argv[2]), 'reelroom/plan.js')).href);
const files = {};
for (const recorder of ['north', 'west', 'south']) {
  try {
    const text = readFileSync(join(process.argv[3], `${recorder}.plan`), 'utf8');
    files[recorder] = recordings(readPlan(text)).map(({ job: { name, line, format, keep, copies }, from, to }) => ({ name, line, from, to, format, keep, copies }));
  } catch (error) {
    files[recorder] = error.message;
  }
}
console.log(JSON.stringify(files));
