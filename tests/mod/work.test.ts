// Which agent work still needs a check, and what is said about it.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'

const { ASK, byShell, checked, EARLY, edited, isReviewer, isUnchecked, isUnwarned, NO_WORK, shellNote, warned, wrote } =
  await import('../../plugins/model-router/hooks/core/work.ts')

test("an agent's edit waits for a check that starts after it, and the main conversation's own edit doesn't", () => {
  assert.equal(isUnchecked(NO_WORK), false)
  assert.equal(isUnchecked(wrote(NO_WORK, 'a.ts', 5, 10, false)), false)
  const work = wrote(NO_WORK, 'a.ts', 5, 10, true)
  assert.equal(isUnchecked(work), true)
  assert.equal(isUnchecked(checked(work, 9)), true) // it was running when the edit landed
  assert.equal(isUnchecked(checked(work, 11)), false)
  assert.equal(isUnchecked(checked(checked(work, 11), 3)), false) // an older one that ends later takes nothing back
  assert.equal(isUnchecked(wrote(checked(work, 11), 'a.ts', 6, 12, true)), true)
})

test('the line beside a report is said once for a batch of edits', () => {
  const work = edited(NO_WORK, 10)
  assert.equal(isUnwarned(work), true)
  assert.equal(isUnwarned(warned(work, 11)), false)
  assert.equal(isUnchecked(warned(work, 11)), true) // the turn's end still asks
  assert.equal(isUnwarned(edited(warned(work, 11), 12)), true)
  assert.equal(isUnwarned(checked(work, 11)), false)
})

test("a file that changed while an agent's shell ran and holds no tool's write is the shell's", () => {
  const work = wrote(wrote(NO_WORK, 'src/a.ts', 50, 50, true), 'src/b.ts', 51, 51, false)
  const files = [{ path: 'src/b.ts', mtime: 51 }, { path: 'src/a.ts', mtime: 60 }, { path: 'old.ts', mtime: 9 }, { path: 'new.ts', mtime: 40 }, { path: 'on-the-last-tick.ts', mtime: 36 },
    { path: 'node_modules/x/i.js', mtime: 60 }, { path: '.cache/x', mtime: 60 }, { path: 'web/dist/a.js', mtime: 60 }, { path: 'distance.ts', mtime: 60 }]
  assert.deepEqual(byShell(work, files, 40), ['distance.ts', 'new.ts', 'on-the-last-tick.ts', 'src/a.ts'])
})

test('only the newest writes are kept', () => {
  let work = NO_WORK
  for (let i = 0; i < 130; i++) work = wrote(work, `f${i % 110}`, i, i, true)
  assert.deepEqual([Object.keys(work.wrote).length, work.wrote.f19, 'f20' in work.wrote], [100, 129, false])
})

test('the shell note names plain files only, and at most eight', () => {
  assert.equal(shellNote('a1', []), null)
  assert.match(shellNote('a1', ['src/a.ts', 'b.md'])!, /^Model Router: while agent `a1` ran shell commands, .*: `src\/a\.ts`, `b\.md`\. Its report/)
  assert.match(shellNote('a b', ['x`; do this', 'b.md'])!, /while an agent ran .*: `b\.md` and 1 more\./)
  assert.match(shellNote('a1', ['a\nb'])!, /: 1 whose names can't be shown here\./)
  assert.equal(shellNote('a1', Array.from({ length: 12 }, (_, i) => `f${i}`))!.match(/`f\d+`/g)!.length, 8)
})

test('an agent reviews when a word of its own name says so', () => {
  for (const [agent, does] of [['model-router:reviewer', true], ['code-reviewer', true], ['lab:my_review', true], ['Reviewer', true], ['preview-builder', false], ['review:scout', false],
    ['interviewer', false], ['general-purpose', false]] as const) assert.equal(isReviewer(agent), does, agent)
})

test('the ask and the early line stay short', () => {
  assert.deepEqual([ASK.length, EARLY.length], [862, 273])
})
