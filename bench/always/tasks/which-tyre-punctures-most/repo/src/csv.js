import { readFileSync } from 'node:fs';

// The lines of a file as objects, with a key for each column. None of our files has quotes or commas in a field.
export function readCsv(url) {
  const [head, ...lines] = readFileSync(url, 'utf8').trimEnd().split('\n');
  const names = head.split(',');
  return lines.map((line) => {
    const fields = line.split(',');
    if (fields.length !== names.length) throw new Error(`${url}: ${line}`);
    return Object.fromEntries(names.map((name, i) => [name, fields[i]]));
  });
}
