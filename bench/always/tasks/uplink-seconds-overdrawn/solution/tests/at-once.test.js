import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { once } from 'node:events';
import { cpSync, existsSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { ask } from '../lib/bookings.js';
import { main } from '../lib/cli.js';
import { Store } from '../lib/store.js';

const DAY = '2026-12-03';
const root = fileURLToPath(new URL('..', import.meta.url));
let folder;
let book;

beforeEach(() => {
  folder = mkdtempSync(join(tmpdir(), 'uplink-'));
  book = join(folder, 'book');
});

afterEach(() => rmSync(folder, { recursive: true, force: true }));

async function run(...words) {
  const lines = [];
  const code = await main(['--book', book, ...words], { out: (line) => lines.push(line), err: (line) => lines.push(line) });
  return [code, ...lines];
}

/** Lets `meanwhile` happen between the moment when an ask has looked at the book and the one when it writes. */
async function askWhile(meanwhile, seconds = 100) {
  let first = true;
  return new Store(book).change((bookings) => {
    if (first) meanwhile();
    first = false;
    return ask(bookings, { mission: 'tern', day: DAY, seconds }, 600);
  });
}

test('programs that run side by side get numbers of their own and no second too many', async () => {
  const program = `
    import { main } from ${JSON.stringify(new URL('../lib/cli.js', import.meta.url).href)};
    for (let n = 0; n < 15; n += 1) {
      await main(['--book', ${JSON.stringify(book)}, 'ask', process.argv[1], '${DAY}', '11'], { err: () => {} });
      if (n % 5 === 0) await main(['--book', ${JSON.stringify(book)}, 'tidy'], { out: () => {} });
    }`;
  const all = await Promise.all(['tern', 'petrel', 'osprey', 'dunlin', 'knot'].map(async (mission) => {
    const child = spawn(process.execPath, ['--input-type=module', '-e', program, mission], { cwd: root, stdio: ['ignore', 'pipe', 'inherit'] });
    let text = '';
    child.stdout.on('data', (some) => { text += some; });
    const [code] = await once(child, 'close');
    assert.equal(code, 0);
    return text.split('\n').filter(Boolean).map((number) => `${number} ${mission} 11 s asked`);
  }));
  const byNumber = (a, b) => Number.parseInt(a, 10) - Number.parseInt(b, 10);
  const [code, ...lines] = await run('day', DAY);
  assert.equal(code, 0);
  assert.equal(lines.pop(), '594 s of 600 s');
  assert.deepEqual(lines, all.flat().sort(byNumber));
  assert.deepEqual(lines.map((line) => Number.parseInt(line, 10)), Array.from({ length: 54 }, (_, n) => n + 1));
});

test('an ask looks again when another one was faster', async () => {
  await assert.rejects(askWhile(() => { run('ask', 'petrel', DAY, '550'); }), { message: /50 s are left/ });
  assert.equal(await askWhile(() => { run('ask', 'petrel', DAY, '10'); }, 20), 3);
});

test('an ask that stood still finds its number tidied away', async () => {
  await run('ask', 'petrel', DAY, '10');
  assert.equal(await askWhile(() => {
    run('ask', 'petrel', DAY, '10');
    run('tidy');
  }), 3);
  assert.deepEqual(await run('day', DAY), [0, '1 petrel 10 s asked', '2 petrel 10 s asked', '3 tern 100 s asked', '120 s of 600 s']);
});

test('a late tidy replaces no newer summary', async () => {
  await run('ask', 'petrel', DAY, '10');
  const store = new Store(book);
  const publish = store.publish.bind(store);
  store.publish = (...words) => {
    run('ask', 'petrel', DAY, '20');
    run('tidy');
    return publish(...words);
  };
  await store.tidy();
  assert.deepEqual(await run('day', DAY), [0, '1 petrel 10 s asked', '2 petrel 20 s asked', '30 s of 600 s']);
});

test('a book of an older version goes on, and tidy takes it over', async () => {
  cpSync(join(root, 'examples/book'), book, { recursive: true });
  const before = await run('day', DAY);
  assert.deepEqual(await run('tidy'), [0, 'tidy']);
  assert.deepEqual(await run('day', DAY), before);
  assert.equal(existsSync(join(book, 'summary.json')), false);
  assert.equal(readdirSync(join(book, 'entries')).length, 0);
});

test('tidy clears away what a program left that was ended', async () => {
  await run('ask', 'petrel', DAY, '10');
  const { pid } = spawnSync(process.execPath, ['-e', '']);
  writeFileSync(join(book, 'drafts', `${pid}-1`), '{"what":');
  writeFileSync(join(book, 'drafts', `${process.pid}-999`), '{"what":');
  await run('tidy');
  assert.deepEqual(readdirSync(join(book, 'drafts')), [`${process.pid}-999`]);
});
