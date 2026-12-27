import { Usage } from './errors.js';

/** Splits a command line into words and options: `--from 2 --to 9` is `{ from: '2', to: '9' }`. */
export function read(argv, known) {
  const words = [];
  const options = {};
  for (let at = 0; at < argv.length; at++) {
    const word = argv[at];
    if (!word.startsWith('--')) {
      words.push(word);
      continue;
    }
    const name = word.slice(2);
    if (!known.includes(name)) throw new Usage(`there is no option ${word}`);
    if (at + 1 === argv.length) throw new Usage(`${word} needs a value`);
    options[name] = argv[++at];
  }
  return { words, options };
}
