// Runs command lines against vaults, all in this process, through main() of the cli.js that it is given. Reads
// {cli, vaults: [{place, steps: [argv, ...]}]} from the file argv[2] and writes, to argv[3], for each vault what each step gave:
// {code, lines, errors, files, read}: `files` has the names of the chunks that have a file afterwards, `read` is how often the step
// opened the file of a recording.
import fs, { existsSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { syncBuiltinESMExports } from 'node:module';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const { cli, vaults } = JSON.parse(readFileSync(process.argv[2], 'utf8'));

let read = 0;
for (const [owner, names] of [[fs, ['readFileSync', 'openSync', 'readFile', 'open', 'createReadStream']], [fs.promises, ['readFile', 'open']]]) {
  for (const name of names) {
    const real = owner[name];
    owner[name] = function counted(path, ...rest) {
      if (/[\\/]recordings[\\/][^\\/]+\.json$/.test(String(path))) read += 1;
      return Reflect.apply(real, this, [path, ...rest]);
    };
  }
}
syncBuiltinESMExports();
const { main } = await import(pathToFileURL(cli).href);

function files(place) {
  const folder = join(place, 'chunks');
  if (!existsSync(folder)) return [];
  return readdirSync(folder, { recursive: true }).filter((name) => name.endsWith('.raw')).map((name) => name.slice(name.lastIndexOf('/') + 1, -4));
}

const results = [];
for (const { place, steps } of vaults) {
  const got = [];
  results.push(got);
  for (const argv of steps) {
    const step = { lines: [], errors: [] };
    read = 0;
    try {
      step.code = await main([...argv, '--vault', place], { out: (l) => step.lines.push(String(l)), err: (l) => step.errors.push(String(l)) });
    } catch (error) {
      step.crash = `${error?.name}: ${error?.message}`.slice(0, 200);
    }
    step.read = read;
    step.files = files(place);
    got.push(step);
  }
}
writeFileSync(process.argv[3], JSON.stringify(results));
