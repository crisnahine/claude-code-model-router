// The conversation's record between hooks that run at the same moment.
import assert from 'node:assert/strict'
import { readdirSync } from 'node:fs'
import { resolve } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import { table } from './host.ts'
import type { Start } from '../../plugins/model-router/hooks/mod/live.ts'
import { firstText, play } from './play.ts'

const { begin, edit, forgetSession, keepSession, load, takeSession, tell } = await import('../../plugins/model-router/hooks/mod/live.ts')
const { firstRun } = await import('../../plugins/model-router/hooks/mod/spawns.ts')
const { later } = await import('../../plugins/model-router/hooks/core/book.ts')
const { ROLE_AGENTS } = await import('../../plugins/model-router/hooks/core/notes.ts')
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

test('a change runs once as it comes and once as it is written, however many wait with it', async () => {
  const { $, live, lines, write } = conversation()
  const runs = async (many: number): Promise<number> => {
    let count = 0
    const all = Array.from({ length: many }, (_, n) => edit($, live, book => { count++; return n ? book : later(book, ONE) }))
    await write([TWO]) // by an older load of the mod, before any of these is written
    await Promise.all(all)
    return count
  }
  assert.deepEqual([await runs(10), await runs(200)], [20, 400])
  assert.deepEqual([live.book.lines, await lines()], [[TWO, ONE], [TWO, ONE]])
})

test('an agent whose brief is its first text is found with no look at the others that start', () => {
  const { $, live } = conversation()
  let looked = 0
  live.waiting = new class extends Map<string, Start[]> {
    override * keys() { for (const key of super.keys()) { looked++; yield key } return undefined }
  }()
  const asksFor = (n: number) => ({ all: false, names: [`skill-${n}`], topics: [] })
  const briefs = Array.from({ length: 50 }, (_, n) => `do part ${n}`)
  for (const [n, brief] of briefs.entries()) live.waiting.set(brief, [{ want: null, asks: asksFor(n) }])
  for (const [n, brief] of briefs.entries()) firstRun($, live, `a${n}`, brief)
  assert.equal(looked, 0)
  assert.deepEqual(live.loops.get('a7')!.asks, asksFor(7))
  firstRun($, live, 'of a workflow', firstText('do part 49', { workflow: {} }))
  assert.deepEqual([looked, live.loops.get('of a workflow')!.asks], [50, asksFor(49)])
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

/** The facts that are set, but for three that hold a promise. */
const known = ({ saving: _, searches: _s, lookSaved: _l, ...live }: ReturnType<typeof begin>) => Object.fromEntries(Object.entries(live).filter(([, value]) => value !== undefined))

test('a reload of the mod and a /clear leave what each fact outlives, and start the rest over', async () => {
  const { $, live, state } = conversation()
  const ofSession = { resumed: { on: 'claude-sonnet-5-6', own: 'claude-opus-5-6' }, own: 'low', pick: { isTheirs: true }, logo: 'low', typed: 'high', flagged: 'high', advisor: 'claude-opus-5-6', ids: new Map([['sonnet', 'claude-sonnet-5-6']]) }
  const ofLoad = { shellLine: { line: ONE }, skills: { text: ONE, isNamed: true }, isPicking: true, isTold: true, isRaiseTold: true, mistyped: { session_routing: 'off' } as Record<string, string>, isUnnoted: true, isQuiet: true, unwritten: '-', isApps: true, isTerminal: true, pid: '7', look: { on: 'ladder', over: [] as string[] }, lookSoon: { cancel: () => {} }, logoOf: 'Opus 5.6' }
  Object.assign(live, ofSession, ofLoad, { loading: Promise.resolve(), effort: 'high', queued: { said: ONE, before: live.book, from: 1 } })
  const outlives = new Set([...Object.keys(ofSession), ...Object.keys(ofLoad), 'options', 'agentEffort', 'server', 'heard', 'seen', 'reading', 'offers', 'saving', 'lookSaved', 'underWay', 'searches', 'merged', 'isInteractive', 'runsAsAgent', 'isMarked', 'mate', 'said', 'book', 'loops', 'turn', 'loading'])
  for (const key of Object.keys(begin({}))) if (!outlives.has(key)) Object.assign(live, { [key]: 'of this conversation' })
  live.turn.isFreed = true
  keepSession($, live)
  await new Promise(setImmediate)
  const next = begin({})
  await takeSession($, next)
  assert.deepEqual(known(next), known({ ...begin({}), ...ofSession, isTerminal: true, turn: { ...begin({}).turn, isFreed: true } }))
  assert.deepEqual(await state.get('session'), { ...ofSession, ids: { sonnet: 'claude-sonnet-5-6' }, isFreed: true, isMate: false })

  const early = begin({})
  early.ids.set('sonnet', 'claude-sonnet-5-7')
  await takeSession($, early)
  assert.deepEqual([...early.ids], [['sonnet', 'claude-sonnet-5-7']], 'an answer that came before the record was read says it better')

  forgetSession(live, true, () => false)
  assert.deepEqual(known(live), known({ ...begin({}), ...ofSession, ...ofLoad, turn: { steps: 0, chosen: 'no', isOver: true } } as typeof live))
})

test('a teammate in a pane stays one after a /clear and a reload of the mod', async () => {
  const { $, live } = conversation()
  const mate = { first: 'claude-opus-5-6', sent: null, count: 1, held: undefined }
  Object.assign(live, { mate, loading: Promise.resolve() })
  forgetSession(live, true, () => false)
  assert.equal(live.mate, mate)
  live.loading = Promise.resolve()
  keepSession($, live)
  await new Promise(setImmediate)
  const next = begin({})
  await takeSession($, next)
  assert.deepEqual(next.mate, { ...mate, first: null, count: null })
})

test('an effort that the person sets before the kept one is read stands, also beside a level of the settings', async () => {
  const { $, live, state } = conversation()
  await state.set('session', { typed: 'low', own: 'low', flagged: 'medium' })
  live.typed = 'high'
  await takeSession($, live)
  assert.deepEqual([live.typed, live.own, live.flagged], ['high', undefined, 'medium'])
})

test('where the record can\'t be kept, this load of the mod still knows it', async () => {
  const { $, live } = conversation()
  $.state.get = async () => { throw new Error('no state') }
  await load($, live)
  await edit($, live, book => later(book, ONE))
  assert.deepEqual([await tell($, live, saying), await tell($, live, saying)], [[ONE], []])
})

test('the role agents that the code names are those that ship', () => {
  const shipped = readdirSync(resolve(import.meta.dirname, '../../plugins/model-router/agents')).filter(name => name.endsWith('.md')).map(name => name.slice(0, -3)).sort()
  assert.deepEqual(ROLE_AGENTS.map(name => name.replace('model-router:', '')).sort(), shipped)
})

test('whoever had turned on an option that is gone reads once what to do instead, and nobody else reads a word', async () => {
  const reads = async (options: object, how: object = {}, told?: string[]) => {
    const s = await play({ options, isInteractive: true, begin: false, ...how })
    if (told) await s.$.store.set('gone-told', told)
    await s.fire('session.start', { cwd: '/repo', surface: null, isInteractive: true, ...how })
    await s.rest()
    return [s.seen.logs.filter((line: string) => / is gone/.test(line)).map((line: string) => /\b(session_check|delegation)\b/.exec(line)![0]), await s.$.store.get('gone-told')]
  }
  assert.deepEqual(await reads({ session_check: 'ask' }), [['session_check'], ['session_check']])
  assert.deepEqual(await reads({ session_check: 'ask', delegation: 'on' }), [['session_check', 'delegation'], ['session_check', 'delegation']])
  assert.deepEqual(await reads({ session_check: 'ask', delegation: 'on' }, {}, ['session_check']), [['delegation'], ['session_check', 'delegation']])
  assert.deepEqual(await reads({ session_check: 'ask' }, {}, ['session_check']), [[], ['session_check']])
  // The default did nothing, and neither did a value that the option didn't take.
  for (const options of [{}, { session_check: 'off', delegation: 'off' }, { session_check: 'Ask', delegation: 'strict' }]) assert.deepEqual(await reads(options), [[], undefined], JSON.stringify(options))
  assert.deepEqual(await reads({ delegation: 'on' }, { isInteractive: false }), [[], undefined], 'with nobody there to read it')
})
