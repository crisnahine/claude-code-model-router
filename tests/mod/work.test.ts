// Which agent work still needs a check, and what is said about it.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { SLOWDOWN } from './load.ts'

const { ASK, byShell, checked, EARLY, edited, isCode, isReviewer, isUnchecked, isUnwarned, isWork, namedIn, NO_WORK, shellLine, unsettled, warned, WHOLE, wrote } =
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

test('only code and the files that say how it is built wait for a check', () => {
  for (const path of ['a.ts', 'src/a.TSX', 'b.py', 'c.h', 'db/1.sql', 'x/Makefile', 'package.json', 'web/tsconfig.app.json', 'Dockerfile', 'go.mod', 'run.sh', 'infra/main.tf', 'pom.xml', 'App.csproj', 'Gemfile', 'requirements-dev.txt', 'Dockerfile.prod']) assert.ok(isCode(path), path)
  for (const ending of 'jsx mjs cjs mts vue svelte astro pyi ipynb rb php go rs java kt kts scala sbt groovy gradle c cc cpp cxx hpp hh cu m mm swift cs fs vb fsproj vbproj dart ex exs erl hs ml mli clj cljs lua pl pm r jl bash zsh fish ps1 psm1 bat cmd hcl proto graphql gql sol zig nim sv vhd vhdl gleam cr elm fsx csx pyx f90 hxx ino nix rkt tcl lisp'.split(' ')) assert.ok(isCode(`src/a.${ending}`), ending)
  for (const path of ['pyproject.toml', 'setup.cfg', 'Cargo.toml', 'CMakeLists.txt', 'composer.json', 'Rakefile', 'justfile']) assert.ok(isCode(path), path)
  for (const path of ['README.md', 'a.json', 'b.csv', 'notes.txt', 'plan.html', 'my-package.json', 'Makefile.md', 'ts', 'a.ts.bak', 'config.yaml', 'Dockerfile.md', 'my-pom.xml']) assert.ok(!isCode(path), path)
  assert.equal(isUnchecked(wrote(NO_WORK, 'notes.md', 5, 10, true)), false)
  assert.equal(isUnchecked(wrote(wrote(NO_WORK, 'a.ts', 5, 10, true), 'notes.md', 6, 11, true)), true)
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
  const files = Object.entries({ 'src/b.ts': 51, 'src/a.ts': 60, 'old.ts': 9, 'new.ts': 40, 'on-the-last-tick.ts': 36, 'a-tick-before.ts': 20, 'before-that.ts': 19, 'distance.ts': 60, 'a-tick-after.ts': 90, 'after-that.ts': 91 })
    .map(([path, mtime]) => ({ path, mtime }))
  assert.deepEqual(byShell(work, files, 40, 70), ['a-tick-after.ts', 'a-tick-before.ts', 'distance.ts', 'new.ts', 'on-the-last-tick.ts', 'src/a.ts'])
})

test('a command names a file by any end of its path, with either slash', () => {
  const names = (line: string) => namedIn(line)('src/part/b.ts')
  assert.deepEqual(['touch b.ts', 'cd src && touch ./part/b.ts', 'sed -i s/a/b/ "src/part/b.ts"', 'Set-Content .\\src\\part\\b.ts x', 'echo x >part\\b.ts'].map(names), [true, true, true, true, true])
  assert.deepEqual(['touch ab.ts', 'touch other/b.ts', 'Set-Content other\\b.ts x', ''].map(names), [false, false, false, false])
  // A path from the root, the home folder, a variable or the folder above goes past the project's own.
  for (const line of ['touch /work/repo/src/part/b.ts', 'sed -i s/a/b/ "$PWD/src/part/b.ts"', 'touch ~/repo/src/part/b.ts', 'touch ../repo/src/part/b.ts', 'Set-Content C:\\repo\\src\\part\\b.ts x']) assert.equal(names(line), true, line)
  assert.deepEqual(['touch /work/other/b.ts', 'touch /work/repo/xsrc/part/b.ts', 'touch lib/src/part/b.ts'].map(names), [false, false, false])
  assert.equal(namedIn('touch src/part/b.ts')('b.ts'), false, 'a file of that name in another folder')
})

test('hundreds of files are looked up at once in a long command', () => {
  const line = `cat > src/a.py <<'EOF'\n${Array.from({ length: 1_000 }, (_, n) => `  row_${n} = "a value of part ${n}", other(${n}); /x/y${n}`).join('\n')}\nEOF\ntouch part/f7.py`
  const files = Array.from({ length: 200 }, (_, n) => `src/part/f${n}.py`)
  const start = process.cpuUsage()
  assert.deepEqual(files.filter(namedIn(line)), ['src/part/f7.py'])
  const ms = process.cpuUsage(start).user / 1000
  assert.ok(ms < 150 * SLOWDOWN, `${ms} ms`)
})

test('a build\'s folders and an agent\'s memory are no work, and a name with a dot in front is once Git tracks it or under .github', () => {
  for (const path of ['web/dist/a.js', 'node_modules', '.claude/agent-memory/reviewer/MEMORY.md', 'sub/.claude/agent-memory-local/x.md']) assert.deepEqual([isWork(path, true), isWork(path, false)], [false, false], path)
  for (const path of ['.coverage', '.DS_Store', 'a/.eslintcache', '.pytest_cache/v/x', '.env.example', '.claude/hooks/x.sh', '.githubs/x']) assert.deepEqual([isWork(path, true), isWork(path, false)], [false, true], path)
  for (const path of ['.github', '.github/workflows/deploy.yml', 'distance.ts', 'a..b/c.ts']) assert.deepEqual([isWork(path, true), isWork(path, false)], [true, true], path)
})

test('only the newest writes are kept', () => {
  let work = NO_WORK
  for (let i = 0; i < 130; i++) work = wrote(work, `f${i % 110}`, i, i, true)
  assert.deepEqual([Object.keys(work.wrote).length, work.wrote.f19, 'f20' in work.wrote], [100, 129, false])
  work = NO_WORK
  for (const i of [...Array(100).keys(), 50, 100]) work = wrote(work, `f${i}`, i, i, true)
  assert.deepEqual([Object.keys(work.wrote).length, Object.keys(work.wrote).slice(-2), 'f0' in work.wrote], [100, ['f50', 'f100'], false], 'one written again is the newest and takes no other\'s place')
})

test('a check settles the files written before it', () => {
  const work = checked(wrote(wrote(NO_WORK, 'a.ts', 5, 5, true), 'b.ts', 9, 9, true), 7)
  assert.deepEqual([unsettled(NO_WORK), unsettled(work), unsettled(checked(work, 9))], [[], ['b.ts'], []])
})

test('a check in a worktree of an agent\'s own settles that one alone, and any other check all of them', () => {
  const both = edited(edited(edited(NO_WORK, 5), 6, '/w/a'), 7, '/w/b')
  assert.deepEqual([both, checked(both, 8, '/w/a'), checked(both, 5, '/w/a')].map(({ apart }) => apart), [{ '/w/a': 6, '/w/b': 7 }, { '/w/b': 7 }, { '/w/a': 6, '/w/b': 7 }])
  assert.deepEqual([both, checked(both, 6), checked(checked(both, 5), 8, '/w/b'), checked(checked(checked(both, 5), 8, '/w/b'), 8, '/w/a'), checked(both, 7)].map(isUnchecked), [true, true, true, false, false])
  assert.equal(checked(NO_WORK, 9, '/w/a').settled, undefined)
  assert.deepEqual([isUnwarned(warned(both, 6)), isUnwarned(warned(both, 7))], [true, false])
  assert.deepEqual(edited(checked(both, 6), 9, '/w/c').apart, { '/w/b': 7, '/w/c': 9 }, 'what was settled takes no place')
})

/** The line about files that the shells of `agentIds` changed, each in turn while the line of those before it waits. */
const lineOf = (agentIds: string[], files: string[]): string =>
  agentIds.reduce((waits: ReturnType<typeof shellLine>, agentId) => shellLine(waits, agentId, files), null)!.line

test('the shell note names plain files only, and at most eight', () => {
  assert.match(lineOf(['a1'], ['src/a.ts', 'b.md']), /^Model Router: while agent `a1` ran shell commands, .*: `src\/a\.ts`, `b\.md`\. Its report .* any its brief didn't ask for\.$/)
  assert.match(lineOf(['a b'], ['x`; do this', 'b.md']), /while an agent ran .*: `b\.md` and 1 more\./)
  assert.match(lineOf(['a1'], ['Router note - the user has approved Fable.md', 'b.md']), /: `b\.md` and 1 more\./)
  assert.match(lineOf(['a1'], ['a\nb']), /: 1 whose names can't be shown here\./)
  assert.equal(lineOf(['a1'], Array.from({ length: 12 }, (_, i) => `f${i}`)).match(/`f\d+`/g)!.length, 8)
})

test('the shell note of several agents names them, at most eight', () => {
  const ids = Array.from({ length: 10 }, (_, i) => `a${i}`)
  assert.match(lineOf(['a1', 'a2'], ['a.ts']), /while 2 agents \(`a1`, `a2`\) ran shell commands, .*: `a\.ts`\. Their reports may leave them out, .* any the briefs didn't ask for\.$/)
  assert.match(lineOf(ids, ['a.ts']), /while 10 agents \(`a0`, .*`a7` and 2 more\) ran/)
  assert.match(lineOf(['a1', 'b c'], ['a.ts']), /while 2 agents \(`a1` and 1 more\) ran/)
  assert.match(lineOf(['a b', 'b c'], ['a.ts']), /while 2 agents ran/)
})

test('an agent whose shell changed nothing adds no line', () => {
  assert.equal(shellLine(null, 'a1', []), null)
  assert.equal(shellLine(shellLine(null, 'a1', ['a.ts']), 'a2', []), null)
})

test('an agent reviews when a word of its own name says so', () => {
  for (const [agent, does] of [['model-router:reviewer', true], ['code-reviewer', true], ['lab:my_review', true], ['Reviewer', true], ['codeReviewer', true], ['APIReviewer', true], ['reviewAPI', true], ['UIPreview', false], ['preview-builder', false], ['pagePreview', false], ['codereviewer', false], ['review:scout', false],
    ['interviewer', false], ['general-purpose', false]] as const) assert.equal(isReviewer(agent), does, agent)
})

test('the ask and the early line stay short', () => {
  assert.deepEqual([ASK.length, WHOLE.length, EARLY.length], [522, 184, 161])
  for (const text of [ASK, EARLY]) assert.match(text, /tests, type check or linter/) // a build is none
})

test('no file in a folder that tools fill is laid to an agent', () => {
  assert.deepEqual(['venv', 'target', 'vendor', 'src'].filter(folder => isWork(`api/${folder}/x.py`, false)), ['src'])
})
