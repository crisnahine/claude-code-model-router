// The conversation's record between hooks that run at the same moment.
import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import { table } from './host.ts'

const { begin, edit, forgetSession, load, OWN, tell } = await import('../../plugins/model-router/hooks/mod/live.ts')
const { later } = await import('../../plugins/model-router/hooks/core/book.ts')
type Book = Parameters<Parameters<typeof edit>[2]>[0]

const [ONE, TWO] = ['Model Router: one.', 'Model Router: two.']
const saying = (book: Book) => ({ book: { ...book, lines: [] }, said: [...book.lines] })

function conversation() {
  const state = table()
  let wait = 0
  const $: any = { state: {
    get: async ({ key }: { key: string }) => { const found = await state.get(key, { isVersioned: true }); await new Promise(done => setTimeout(done, wait)); return found },
    set: async ({ key }: { key: string }, value: unknown, how: any) => state.set(key, value, how),
  } }
  return { $, live: begin({}), lag: (ms: number) => { wait = ms }, lines: async (): Promise<string[]> => ((await state.get('book')) as any)?.lines ?? [], write: (lines: string[]) => state.set('book', { lines }), state }
}

test('a line that comes while the record is read is neither lost nor said twice', async () => {
  const { $, live, lag, lines } = conversation()
  lag(10)
  const reading = load($, live)
  void edit($, live, book => later(book, ONE))
  await reading
  assert.deepEqual(live.book.lines, [ONE])
  assert.deepEqual([await tell($, live, saying), await tell($, live, saying), await lines()], [[ONE], [], []])
})

test('a line another load of the mod left is said, not dropped', async () => {
  const { $, live, write, lines } = conversation()
  await load($, live)
  await write([TWO])
  assert.deepEqual([await tell($, live, saying), await lines(), live.book.lines], [[TWO], [], []])
})

test('two at once: each line goes to one of them', async () => {
  const { $, live, lag } = conversation()
  lag(2)
  void edit($, live, book => later(book, ONE))
  const [first, second] = [tell($, live, saying), edit($, live, book => later(book, TWO)).then(() => tell($, live, saying))]
  assert.deepEqual([await first, await second], [[ONE], [TWO]])
})

test('a change still to be written when another conversation begins stays out of it', async () => {
  const { $, live, lag, lines } = conversation()
  lag(5)
  const [writing, late] = [edit($, live, book => later(book, ONE)), edit($, live, book => later(book, TWO))]
  await new Promise(setImmediate) // the first of them is reading by now
  forgetSession(live, true, () => false)
  await Promise.all([writing, late])
  assert.deepEqual([live.book.lines, await lines()], [[], [ONE]])
})

test('where the record can\'t be kept, this load of the mod still knows it', async () => {
  const { $, live } = conversation()
  $.state.get = async () => { throw new Error('no state') }
  await load($, live)
  await edit($, live, book => later(book, ONE))
  assert.deepEqual([await tell($, live, saying), await tell($, live, saying)], [[ONE], []])
})

test('the mod and the hooks without it name the same role agents, which are those that ship', () => {
  const root = resolve(import.meta.dirname, '../../plugins/model-router')
  const shipped = readdirSync(join(root, 'agents')).filter(name => name.endsWith('.md')).map(name => name.slice(0, -3)).sort()
  assert.deepEqual(OWN.map(name => name.replace('model-router:', '')).sort(), shipped)
  const [, names] = /^const AGENTS = \[.*\.\.\.\[(.*?)\]\.map/m.exec(readFileSync(join(root, 'classic/turns.ts'), 'utf8')) ?? []
  assert.deepEqual([...names!.matchAll(/'([\w-]+)'/g)].map(([, name]) => name).sort(), shipped)
})
