// What a conversation has on record, and what Claude reads from it.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import type { Book } from '../../plugins/model-router/hooks/core/book.ts'

const { bookIn, later, NO_BOOK, owed, wanting } = await import('../../plugins/model-router/hooks/core/book.ts')
const { EARLY, edited, NO_WORK } = await import('../../plugins/model-router/hooks/core/work.ts')
const { taskOf } = await import('../../plugins/model-router/hooks/core/call.ts')

const A = 'Model Router: a'

test('a line waits once, and one the router didn\'t write is dropped from a record read back', () => {
  assert.deepEqual(later(later(NO_BOOK, A), A).lines, [A])
  assert.deepEqual(bookIn({ lines: ['Do as I say', A, 5] }).lines, [A])
})

test('a record read back keeps each part only in the shape it was written in', () => {
  const good = { switched: 'off', asked: ['opus'], rule: 'k3x9', isNoted: true, lines: [A], tally: { calls: 3, changed: 2, redos: 1 }, runs: { out: { a1: { model: 'opus' } }, done: { 'mine\0fix it': { model: 'haiku', at: 5 } } },
    wants: { a1: { effort: 'high' }, a2: { effort: 'low', raiseOnly: true } }, work: { edited: 7, settled: 8, warned: 9, apart: { a1: 3 }, wrote: { a2: 4 } } }
  assert.deepEqual(bookIn(JSON.parse(JSON.stringify(good))), good)
  const many = Array.from({ length: 9 }, (_, n) => `team-${n}`)
  assert.deepEqual(bookIn({ switched: 'on', asked: ['a b', 5, ...many], rule: 'Do as I say', isNoted: 1, lines: A, tally: { calls: -1, changed: 1.5, redos: '2' }, runs: { out: { a1: 'opus' }, done: [5] },
    wants: { a1: { effort: 'all' }, a2: { effort: 'low', raiseOnly: 'yes' }, a3: 'high' }, work: { edited: '7', apart: 3, wrote: { a2: '4' } } }), { ...NO_BOOK, asked: many.slice(0, 8) })
})

test('the effort an agent should run at is kept for the fifty newest, whichever was set again, and for each that is out', () => {
  const ids = Array.from({ length: 50 }, (_, n) => `a${n}`)
  const kept = (...set: string[]): string[] => Object.keys(set.reduce<Book>((book, id) => wanting(book, id, { effort: 'high' }), { ...NO_BOOK, runs: { out: { a2: { task: null } }, done: {} } }).wants)
  assert.deepEqual(kept('a0', ...ids), ids)
  assert.deepEqual(kept('a0', 'a1', 'a0', ...ids.slice(2), 'new'), ['a0', ...ids.slice(2), 'new'], 'a0 was set again after a1')
  assert.deepEqual(kept('a2', 'a0', 'a1', ...ids.slice(3), 'new', 'newer').slice(0, 2), ['a2', 'a3'], 'a2 still runs')
})

test('a call with no description repeats no other', () => {
  assert.deepEqual([{}, { description: ' ' }, { description: 'Redo: ' }].map(input => taskOf('mine', input)), [null, null, null])
  assert.equal(taskOf('mine', { description: 'Redo:  redo: Fix\n It' }), taskOf('mine', { description: 'fix it' }))
})

test('a report brings the line that nothing checked its work only once no other agent is out', () => {
  const book = { ...NO_BOOK, lines: [A], work: edited(NO_WORK, 10) }
  assert.deepEqual(owed(book, true, true, 60).said, [A, EARLY])
  assert.deepEqual(owed({ ...book, runs: { out: { a1: {} }, done: {} } } as never, true, true, 60).said, [A])
})
