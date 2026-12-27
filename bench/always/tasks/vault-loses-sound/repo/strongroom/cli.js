import { existsSync, readFileSync } from 'node:fs';
import { readDay, thisDay } from './days.js';
import { Refusal, Usage } from './errors.js';
import { writeWhole } from './files.js';
import { note } from './journal.js';
import { read } from './options.js';
import * as recordings from './recordings.js';
import { compare, damaged, list, numbered, usage } from './reports.js';
import { samples } from './sound.js';
import { sweep } from './sweep.js';
import { bytesOf } from './lists.js';
import { Vault } from './vault.js';

function load(path) {
  if (!existsSync(path)) throw new Refusal(`there is no file ${path}`);
  return readFileSync(path);
}

function need(options, name) {
  if (options[name] === undefined) throw new Usage(`--${name} is missing`);
  return samples(options[name]);
}

/** For each command: how many words it takes, its own options, whether it changes the vault, and what it does. */
const COMMANDS = {
  take: { words: 2, options: ['title'], changes: true, run: (vault, [id, file], { title }) => { recordings.take(vault, id, load(file), title); } },
  trim: { words: 1, options: ['from', 'to'], changes: true, run: (vault, [id], o) => { recordings.trim(vault, id, need(o, 'from'), need(o, 'to')); } },
  cut: { words: 1, options: ['from', 'to'], changes: true, run: (vault, [id], o) => { recordings.cut(vault, id, need(o, 'from'), need(o, 'to')); } },
  splice: { words: 2, options: ['at'], changes: true, run: (vault, [id, file], o) => { recordings.splice(vault, id, load(file), need(o, 'at')); } },
  undo: { words: 1, options: [], changes: true, run: (vault, [id]) => { recordings.undo(vault, id); } },
  copy: { words: 2, options: [], changes: true, run: (vault, [id, other]) => { recordings.copy(vault, id, other); } },
  withdraw: { words: 1, options: [], changes: true, run: (vault, [id]) => { recordings.withdraw(vault, id); } },
  sweep: {
    words: 0, options: [], changes: true,
    run: (vault) => {
      const gone = sweep(vault);
      return [`swept ${numbered(gone.length, 'chunk')}, ${numbered(bytesOf(gone), 'byte')}`];
    },
  },
  export: { words: 2, options: [], run: (vault, [id, file]) => { writeWhole(file, vault.fetch(vault.catalogue.get(id).current.chunks)); } },
  compare: { words: 1, options: [], run: (vault, [id]) => compare(vault, id) },
  list: { words: 0, options: [], run: (vault) => list(vault) },
  usage: { words: 0, options: [], run: (vault) => usage(vault) },
  check: {
    words: 0, options: [],
    run: (vault) => {
      const lines = damaged(vault);
      if (lines.length) throw new Refusal(lines.join('\n'));
      return ['every recording is whole'];
    },
  },
};

function run(argv, out) {
  const name = argv[0];
  if (name !== 'init' && !Object.hasOwn(COMMANDS, name ?? '')) {
    throw new Usage(`usage: strongroom ${['init', ...Object.keys(COMMANDS)].join('|')} ... --vault FOLDER [--today DAY]`);
  }
  const command = COMMANDS[name] ?? { words: 0, options: [] };
  const { words, options } = read(argv.slice(1), ['vault', 'today', ...command.options]);
  if (words.length !== command.words) throw new Usage(`${name} takes ${numbered(command.words, 'word')}, see docs/commands.md`);
  if (!options.vault) throw new Usage('--vault is missing');
  const day = options.today === undefined ? thisDay() : readDay(options.today);
  if (name === 'init') {
    note(Vault.create(options.vault, day), ['init']);
    return;
  }
  const vault = Vault.open(options.vault, day);
  for (const line of command.run(vault, words, options) ?? []) out(line);
  if (command.changes) {
    const own = command.options.filter((key) => options[key] !== undefined).flatMap((key) => [`--${key}`, options[key]]);
    note(vault, [name, ...words, ...own]);
  }
}

/** Runs one command line and gives its exit code. docs/commands.md has what each prints and when it ends with what. */
export function main(argv, { out, err }) {
  try {
    run(argv, out);
    return 0;
  } catch (error) {
    if (error instanceof Usage || error instanceof Refusal) {
      err(error.message);
      return error instanceof Usage ? 2 : 1;
    }
    throw error;
  }
}
