// Plays runs on a book and writes down what it answers.  node drive.mjs <root of the program>  with JSON on stdin:
// [{ folder, from, steps }]. Each run gets a new `folder`, a copy of `from` if that's given. The answer is a list for each
// run, with an entry for each "do" and "ask". It stops where something breaks, also the promise that the journal is only
// added to.
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const { openShop } = await import(pathToFileURL(join(resolve(process.argv[2]), 'src/shop.js')).href);

function play({ folder, from, steps }) {
  rmSync(folder, { recursive: true, force: true });
  if (from) cpSync(from, folder, { recursive: true });
  else mkdirSync(folder, { recursive: true });
  let time = new Date(0);
  let shop = null;
  const now = () => new Date(time);
  const came = [];
  const dir = join(folder, 'journal');
  const journal = new Map(); // by month: what was in the file when it was last looked at
  const look = () => {
    for (const [file, had] of journal) {
      if (!existsSync(join(dir, file))) throw new Error(`journal/${file} is gone`);
      if (!readFileSync(join(dir, file), 'utf8').startsWith(had)) throw new Error(`journal/${file} was changed, and events are only added`);
    }
    if (!existsSync(dir)) return;
    for (const file of readdirSync(dir)) if (/^\d{4}-\d{2}\.ndjson$/.test(file)) journal.set(file, readFileSync(join(dir, file), 'utf8'));
  };
  look();
  for (const [n, [what, name, args]] of steps.entries()) {
    try {
      if (what === 'at') time = new Date(name);
      else if (what === 'open') {
        shop = openShop(folder, { now });
        look();
      } else if (what === 'close') {
        shop.close();
        look();
      } else if (what === 'cut') shop = null;
      else if (what === 'months away') {
        for (const file of readdirSync(dir)) {
          if (!/^\d{4}-\d{2}/.test(file) || file.slice(0, 7) >= name) continue;
          rmSync(join(dir, file));
          journal.delete(file);
        }
      } else {
        try {
          const value = shop[name](...structuredClone(args));
          came.push(value === undefined ? { nothing: true } : { value });
        } catch (error) {
          if (error?.name !== 'Refused') throw error;
          came.push({ refused: error.message });
        }
      }
    } catch (error) {
      return { came, broke: { step: n, text: String(error?.message ?? error).slice(0, 160) } };
    }
  }
  return { came };
}

const runs = JSON.parse(readFileSync(0, 'utf8'));
process.stdout.write(`\n${JSON.stringify(runs.map(play))}\n`, () => process.exit(0));
