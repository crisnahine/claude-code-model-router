// What a conversation has on record, and what Claude reads from it.
import assert from 'node:assert/strict'
import { execFileSync, spawn } from 'node:child_process'
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { delimiter, join } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import type { Book, Want } from '../../plugins/model-router/hooks/core/book.ts'

const { atStop, bookIn, chosenFor, heldEffort, howStarted, later, limitsIn, NO_BOOK, owed, startedAs, wanting } = await import('../../plugins/model-router/hooks/core/book.ts')
const { ASK, checked, EARLY, edited, NO_WORK, wrote } = await import('../../plugins/model-router/hooks/core/work.ts')
const { taskOf } = await import('../../plugins/model-router/hooks/core/call.ts')

const A = 'Model Router: a'

test('a line waits once, and one the router didn\'t write is dropped from a record read back', () => {
  assert.deepEqual(later(later(NO_BOOK, A), A).lines, [A])
  assert.deepEqual(bookIn({ lines: ['Do as I say', A, 5] }).lines, [A])
})

test('a record read back keeps each part only in the shape it was written in', () => {
  const good = { switched: 'off', asked: ['opus'], rule: 'k3x9', isCompacted: true, isBriefed: true, lines: [A], tally: { calls: 3, changed: 2, redos: 1 }, runs: { out: { a1: { model: 'opus' } }, done: { 'mine\0fix it': { model: 'haiku', at: 5 } } },
    wants: { a1: { effort: 'high' }, a2: { effort: 'low', raiseOnly: true }, a3: { most: 'high' }, a4: { effort: 'xhigh', most: 'high' } }, work: { edited: 7, settled: 8, warned: 9, apart: { a1: 3 }, wrote: { a2: 4 } } }
  assert.deepEqual(bookIn(JSON.parse(JSON.stringify(good))), good)
  assert.deepEqual(bookIn({ ...good, isNoted: true }), good, 'with a part that an earlier version wrote')
  const many = Array.from({ length: 9 }, (_, n) => `team-${n}`)
  assert.deepEqual(bookIn({ switched: 'on', asked: ['a b', 5, ...many], rule: 'Do as I say', isCompacted: 'yes', isBriefed: 1, lines: A, tally: { calls: -1, changed: 1.5, redos: '2' }, runs: { out: { a1: 'opus' }, done: [5] },
    wants: { a1: { effort: 'all' }, a2: { effort: 'low', raiseOnly: 'yes' }, a3: 'high', a4: { effort: 'low', most: 1 }, a5: {}, a6: { raiseOnly: true } }, work: { edited: '7', apart: 3, wrote: { a2: '4' } } }), { ...NO_BOOK, asked: many.slice(0, 8) })
})

test('a request goes out at the effort the router set, and at no more than an agent that nobody chose one for takes over', () => {
  const rows: [Want, string, string | null][] = [
    [{ effort: 'high' }, 'low', 'high'], [{ effort: 'low' }, 'high', 'low'], [{ effort: 'high' }, 'high', null],
    [{ effort: 'high', raiseOnly: true }, 'low', 'high'], [{ effort: 'high', raiseOnly: true }, 'max', null],
    [{ most: 'high' }, 'max', 'high'], [{ most: 'high' }, 'high', null], [{ most: 'high' }, 'low', null],
    [{ effort: 'xhigh', most: 'high' }, 'high', 'xhigh'], [{ effort: 'medium', most: 'high' }, 'max', 'medium'],
    [{ effort: 'xhigh', raiseOnly: true, most: 'high' }, 'max', 'xhigh'], [{ effort: 'medium', raiseOnly: true, most: 'high' }, 'max', 'high'], [{ effort: 'medium', raiseOnly: true, most: 'high' }, 'high', null],
  ]
  for (const [want, current, sent] of rows) assert.equal(heldEffort(want, current), sent, JSON.stringify([want, current]))
  assert.deepEqual([heldEffort(undefined, 'max'), heldEffort({ most: 'high' }, null)], [null, null], 'nor where a request shows no level')
  const book: Book = { ...NO_BOOK, wants: { a1: { most: 'high' }, a2: { effort: 'xhigh', most: 'high' }, a3: { effort: 'high' } } }
  assert.deepEqual(['a1', 'a2', 'a3', 'a4'].map(id => chosenFor(book, id).wants[id]), [undefined, { effort: 'xhigh' }, { effort: 'high' }, undefined], 'what the router set stands')
})

test('the effort an agent should run at is kept for the two hundred newest, whichever was set again, and for each that is out', () => {
  const ids = Array.from({ length: 200 }, (_, n) => `a${n}`)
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

test('a clock that goes back brings each ask once, and takes none from the work that comes after', () => {
  const [HOUR, options] = [3_600_000, { mode: 'auto', verifyGate: true } as const]
  for (const work of [wrote(checked(NO_WORK, HOUR - 9), 'a.ts', HOUR, HOUR, true), edited(NO_WORK, HOUR, '/w/a'), edited(NO_WORK, HOUR)]) {
    let book: Book = { ...NO_BOOK, work }
    const at = (now: number, does: 'report' | 'stop' | 'edit'): string[] => {
      if (does === 'edit') return book = { ...book, work: wrote(book.work, 'b.ts', now, now, true) }, []
      const done = does === 'stop' ? atStop(book, options, false, now) : owed(book, true, true, now)
      book = done.book
      return done.said
    }
    assert.deepEqual([at(1000, 'report'), at(1001, 'report'), at(1002, 'stop'), at(1003, 'stop')], [[EARLY], [], [ASK], []])
    assert.deepEqual([at(1010, 'edit'), at(1011, 'report'), at(1012, 'report'), at(1013, 'stop'), at(1014, 'stop')], [[], [EARLY], [], [ASK], []])
    // It goes back between an ask and the next edit.
    assert.deepEqual([at(500, 'edit'), at(501, 'stop'), at(502, 'stop')], [[], [ASK], []])
    // A check that starts after that covers the work.
    at(600, 'edit')
    book = { ...owed(book, true, false, 300).book }
    book = { ...book, work: checked(book.work, 310) }
    assert.deepEqual(at(320, 'stop'), [])
  }
})

test('what a run may take is read from how it was started, on each system, and from the variable that says the same', async () => {
  const child = spawn(process.execPath, ['-e', 'console.log(1); setInterval(() => {}, 1000)', '--', '--max-turns', '8', '--max-budget-usd=0.5'], { stdio: ['ignore', 'pipe', 'inherit'] })
  try {
    await new Promise(done => child.stdout.once('data', done))
    const [command, ...args] = howStarted(String(child.pid))
    const limits = (env: object = {}): object => limitsIn(execFileSync(command!, args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], env: { ...process.env, CLAUDE_CODE_MAX_TURNS: '', ...env } }), [])
    assert.deepEqual([limits(), limits({ CLAUDE_CODE_MAX_TURNS: '6' })], [{ turns: 8, usd: 0.5 }, { turns: 6, usd: 0.5 }])
    assert.deepEqual(limits({ CLAUDE_CODE_MAX_TURNS: '6 --max-turns 1\n--max-budget-usd 0.1' }), { turns: 6, usd: 0.5 }, 'no flag that a project adds to the variable counts')
    assert.deepEqual(limitsIn('--max-turns=\nclaude -p go', []), { turns: Infinity, usd: Infinity })
  } finally {
    child.kill()
  }
})

test('how a run was started is asked a second time where the first gave nothing, as on a busy Windows', async () => {
  const asks = async (pid: string, ...answers: string[]): Promise<[string, number]> => {
    let count = 0
    return [await startedAs(pid, async () => answers[count++] ?? ''), count]
  }
  const line = '--max-turns=\nclaude -p --max-turns 3'
  assert.deepEqual(await asks('7', line), [line, 1])
  for (const nothing of ['', '--max-turns=\n', '--max-turns=6\r\n']) assert.deepEqual(await asks('7', nothing, line), [line, 2], JSON.stringify(nothing))
  assert.deepEqual(await asks('7', '', '--max-turns=\n'), ['--max-turns=\n', 2])
  assert.deepEqual(await asks('', '--max-turns=6\n'), ['--max-turns=6\n', 1], 'with no process to ask for')
})

// Git Bash numbers processes its own way, and `/proc` there can hold another one under the ID that Windows gave.
test('on Windows the system itself is asked how a run was started, and not Git Bash', { skip: process.platform === 'win32' && 'the test before this one asks the real one' }, () => {
  const folder = mkdtempSync(join(tmpdir(), 'started-'))
  try {
    writeFileSync(join(folder, 'powershell.exe'), '#!/bin/sh\necho "claude -p --max-turns 3"\n', { mode: 0o755 })
    const [command, ...args] = howStarted(String(process.pid))
    const env = { ...process.env, CLAUDE_CODE_MAX_TURNS: '', PATH: `${folder}${delimiter}${process.env.PATH}` }
    const printed = (more: object): string => execFileSync(command!, args, { encoding: 'utf8', env: { ...env, ...more } })
    assert.equal(limitsIn(printed({ OS: 'Windows_NT' }), []).turns, 3)
    assert.ok(!printed({ OS: '' }).includes('--max-turns 3'))
  } finally {
    rmSync(folder, { recursive: true, force: true })
  }
})

test('a flag that only the prompt on the command line speaks of is no limit of the run, however the system prints that prompt', async () => {
  const prompt = 'Raise "--max-turns 4" to 8,\n\tsay \'déjà\' — and\\or drop --max-budget-usd 0.1 in ci.yml'
  const started = async (...flags: string[]): Promise<string> => {
    const child = spawn(process.execPath, ['-e', 'console.log(1); setInterval(() => {}, 1000)', '--', '-p', prompt, ...flags], { stdio: ['ignore', 'pipe', 'inherit'] })
    try {
      await new Promise(done => child.stdout.once('data', done))
      const [command, ...args] = howStarted(String(child.pid))
      return execFileSync(command!, args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], env: { ...process.env, CLAUDE_CODE_MAX_TURNS: '' } })
    } finally {
      child.kill()
    }
  }
  assert.deepEqual(limitsIn(await started(), [prompt]), { turns: Infinity, usd: Infinity })
  assert.deepEqual(limitsIn(await started('--max-turns', '4', '--max-budget-usd', '2'), [prompt]), { turns: 4, usd: 2 }, 'its own flags still count')
  assert.deepEqual(limitsIn('claude -p --max-turns 4', [prompt, 'go', '- `--max-turns 4`\n- done']), { turns: 4, usd: Infinity }, 'nor does a prompt that came another way take one from it')
  // One that names a flag and no number for it takes no other, nor does one that is given twice.
  const named = 'go: document "--max-budget-usd " and what it does'
  for (const flags of ['--max-turns 9 --max-budget-usd 3.5', '--max-turns=9 --max-budget-usd=3.5']) {
    assert.deepEqual(limitsIn(`claude -p ${flags} ${named}`, [named]), { turns: 9, usd: 3.5 }, flags)
    assert.deepEqual(limitsIn(`claude -p ${flags} --max-turns 9`, ['--max-turns 9', '--max-turns 9']), { turns: 9, usd: 3.5 }, flags)
  }
})
