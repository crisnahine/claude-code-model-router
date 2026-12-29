// What agents change in the project and what checks it: the files a tool or an agent's shell wrote, and the check commands that ran.
import type { EngineInterface, ProcessRunResult, VcsChange } from 'claude-code'
import { sawPass, settles, verdictOn } from '../core/checks'
import { byShell, checked, edited, EDITS, isCode, isMemory, isWork, LOOKS, namedIn, noPrograms, SHELLS, unsettled, wrote } from '../core/work'
import type { Changed } from '../core/work'
import { isSame, joined, pathIn, slashed, under } from '../core/world'
import { edit, loopOf, remember, switches } from './live'
import type { Doing, Listed, Live, Loop } from './live'
import { homes, landed, noteFailure } from './machine'
import type { Answered } from './results'

const MOST = 200 // changed files looked at after one shell call
const GIT_MS = 4000
/** Git, or one of its commands that can put code back to a commit or move the working copy to another one. */
const MOVES = /\b(?:(git)|am|checkout|cherry-pick|commit|merge|pull|rebase|reset|restore|revert|stash|switch)\b/g

type Done = Answered & { isReadOnly?: true }
type Ran = { tool: string; agentId?: string; command?: unknown; path?: unknown; skill?: unknown }

/** Runs one tool call, known as under way until what it changed is on record. */
export async function whileUnderWay<T>(live: Live, ran: Ran, run: (ran: Ran) => Promise<T>): Promise<T> {
  const { tool, agentId, path, command, skill } = ran
  const doing: Doing = { agentId, ...(EDITS.includes(tool) && typeof path === 'string' ? { path } : {}), ...(SHELLS.includes(tool) && typeof command === 'string' ? { command } : {}), ...(tool === 'Skill' ? { skill: String(skill) } : {}) }
  live.underWay.add(doing)
  try {
    return await run(ran)
  } finally {
    live.underWay.delete(doing)
  }
}

/** The file a tool call names, with links followed. */
async function fileAt($: EngineInterface, path: string): Promise<string> {
  return landed($, pathIn(slashed(await $.session.root()), path))
}

/** The working copy that holds `path` and its repository's main one, with links followed. */
async function copyAt($: EngineInterface, path: string): Promise<{ root: string; main: string | null } | null> {
  const copy = await $.vcs.detect({ path }).catch(() => null)
  return copy && { root: await landed($, copy.root), main: copy.mainRoot && await landed($, copy.mainRoot) }
}

/** Where a call works. `root` is the project's: its working copy's, else the folder the session started in. `own` is the copy the call
 *  changes, another one for an agent in a worktree of its own. A worktree outside the project is that agent's project. */
type Place = { root: string; own: string; isCopy: boolean; isApart: boolean }
async function placeOf($: EngineInterface, agentId: string | undefined): Promise<Place> {
  const start = await $.session.root()
  const cwd = agentId === undefined ? start : await $.session.cwd()
  const copy = await copyAt($, start)
  const other = cwd === start ? null : await copyAt($, cwd)
  const root = copy?.root ?? await landed($, start)
  const isApart = !!other?.main && !!copy?.main && isSame(other.main, copy.main) && !isSame(other.root, root)
  const own = isApart ? other.root : root
  return { root: under(own, root) === null ? own : root, own, isCopy: !!copy, isApart }
}

/** Keeps when an agent changed code with its run as well: the record stays behind where the conversation is cleared before that run ends. */
function changedCode(loop: Loop, at: number, copy: string | undefined): void {
  // A long command can end after a later edit of its agent.
  if (copy === undefined) loop.codeAt = Math.max(loop.codeAt ?? 0, at)
  else loop.apart = { copy, at: Math.max(loop.apart?.copy === copy ? loop.apart.at : 0, at) }
}

/** A check that started at `startedAt` settles what it covers: all of the project, or what was changed in `copy`, a worktree of an agent's own. */
function settle($: EngineInterface, live: Live, startedAt: number, copy: string | undefined): Promise<void> {
  for (const loop of live.loops.values()) if (copy !== undefined && loop.apart?.copy === copy && loop.apart.at <= startedAt) loop.apart = undefined
  return edit($, live, book => ({ ...book, work: checked(book.work, startedAt, copy) }))
}

async function afterEdit($: EngineInterface, live: Live, path: string, agentId: string | undefined): Promise<void> {
  const now = Date.now()
  const [{ root, own, isApart }, full] = await Promise.all([placeOf($, agentId), fileAt($, path)])
  const [file, { mtimeMs }] = [under(full, root), await $.fs.stat(full)]
  if (!file || isMemory(file)) return
  const copy = isApart && isCode(file) ? own : undefined
  if (agentId !== undefined) {
    const loop = loopOf(live, agentId)
    loop.hasChanged = true
    if (isCode(file)) changedCode(loop, now, copy)
  }
  const listed = await live.listed.get(own)
  const ownPath = under(full, own)
  if (listed && ownPath) listed.changes.set(ownPath, { isGone: false, by: makerOf(listed, ownPath, agentId) })
  await edit($, live, book => {
    const work = wrote(book.work, file, mtimeMs, now, agentId !== undefined && !isApart)
    return { ...book, work: copy ? edited(work, now, copy) : work }
  })
}

/** Runs Git in the working copy `own`. It fetches no object that a partial clone lacks, since the repository's settings can name what does that. */
function gitIn($: EngineInterface, own: string, args: readonly string[]): Promise<ProcessRunResult> {
  return $.process.run(['git', '-C', own, ...args], { env: { GIT_OPTIONAL_LOCKS: '0', GIT_NO_LAZY_FETCH: '1', GIT_ALLOW_PROTOCOL: '', NOTHING: '' }, timeoutMs: GIT_MS })
}
const namesIn = ({ stdout }: ProcessRunResult): string[] => stdout.split('\0').slice(0, -1)

/** How many calls of Git that can do so a line may hold: each such command after a `git` of its own. It reads the line once, however long that is. */
export function movesIn(line: string): number {
  let [count, isGit] = [0, false]
  for (const [, git] of line.matchAll(MOVES)) {
    if (!git && isGit) count++
    isGit = !!git
  }
  return count
}

type Told = { changes?: readonly VcsChange[] | undefined; revision?: string | undefined; branch?: string | null | undefined }
/** The commit and the branch as Git tells them. Claude Code tells neither on a branch whose name has a sign beyond ASCII's letters, digits and `./_@+-`,
 *  such as `fix#12`. */
async function headIn($: EngineInterface, own: string): Promise<Pick<Told, 'revision' | 'branch'>> {
  const { stdout } = await gitIn($, own, ['log', '-1', '--no-show-signature', '--format=%H %D'])
  const [, revision, branch = null] = /^(\w+)(?: HEAD -> (.+?)(?:, |$))?/.exec(stdout.trim()) ?? []
  return { revision, branch }
}

/** What Git says of the working copy `own`. Claude Code can't read one with a repository inside that `.gitmodules` doesn't name, as where somebody
 *  committed a clone. There Git is asked itself, with each filter and file monitor of the repository's settings set to nothing and the one inside left
 *  out, so that it starts no program they name. `GIT_CONFIG` hides them from their list alone, and a mod can take no variable away. */
async function statusOf($: EngineInterface, live: Live, own: string): Promise<Told> {
  const [status, copy] = await Promise.all([$.vcs.status({ path: own }), $.vcs.detect({ path: own }).catch(() => null)])
  const told = { ...status, branch: copy?.branch, ...(status.changes && !status.revision ? await headIn($, own).catch(() => ({})) : {}) }
  if (told.changes || live.slow.has(own) || await $.env.get('GIT_CONFIG')) return told
  try {
    const settings = await gitIn($, own, ['config', '--list', '--name-only', '-z'])
    if (settings.exitCode || settings.isStdoutTruncated) return told
    const rows = await gitIn($, own, [...noPrograms(namesIn(settings)), 'status', '--porcelain', '-z', '--no-renames', '--untracked-files=normal', '--ignore-submodules=all'])
    if (rows.exitCode) return told
    const changes = namesIn(rows).map((row): VcsChange => ({ path: row.slice(3), state: row.startsWith('??') ? 'untracked' : row.slice(0, 2).includes('D') ? 'deleted' : 'modified' }))
    return { changes, ...(copy?.revision ? { revision: copy.revision, branch: copy.branch } : await headIn($, own)) }
  } catch {
    live.slow.add(own)
    return told
  }
}

/** Whose a file is once `agentId` changed it. */
const makerOf = (was: Listed | null, path: string, agentId: string | undefined): string | null => {
  const one = was?.changes.get(path)
  return one && one.by !== agentId ? null : agentId ?? null
}

/** What Git lists now. A file that `was` listed too keeps whose it is. `moved` is for a command since then that can have moved the commit. Without one,
 *  somebody else did. */
const listedIn = ({ changes, revision, branch }: Told, was: Listed | null, moved?: Listed['moved']): Listed | null => changes ? {
  revision,
  branch,
  moved: revision === was?.revision ? was?.moved : moved,
  changes: new Map(changes.filter(({ state }) => state !== 'untracked').map(({ path, state }) => [path, { isGone: state === 'deleted', by: was?.changes.get(path)?.by ?? null }])),
} : null

/** Where an agent's next command works, and what was changed or gone there already, so that only what goes or is put back later counts as that
 *  command's. */
type Before = { place: Place; listed: Listed | null }

/** What holds before an agent's next command, or null outside Git. Git takes 0.2 s to say what is changed in a repository of 50,000 files. So it is
 *  asked as an agent starts, while nothing waits, and from then on the look after each command tells the next one. Before one that `movesIn` counts
 *  it is asked again, since the person may have changed or committed some code meanwhile. Never throws. */
export async function beforeShell($: EngineInterface, live: Live, agentId: string, command?: unknown): Promise<Before | null> {
  const { mode, verifyGate } = switches(live)
  if (mode !== 'auto' || !verifyGate) return null
  try {
    const place = await placeOf($, agentId)
    if (!place.isCopy) return null
    const { own } = place
    const was = await live.listed.get(own) ?? null
    if (!live.listed.has(own) || movesIn(String(command))) live.listed.set(own, statusOf($, live, own).then(now => listedIn(now, was), () => null))
    return { place, listed: await live.listed.get(own)! }
  } catch {
    return null
  }
}

/** When something last went from the folder of a file that is gone or came to it, or to the nearest folder above that is left. */
async function deletedAt($: EngineInterface, own: string, path: string): Promise<number> {
  const folder = path.slice(0, Math.max(path.lastIndexOf('/'), 0))
  return $.fs.stat(folder ? joined(own, folder) : own).then(({ mtimeMs }) => mtimeMs, () => (folder ? deletedAt($, own, folder) : 0))
}

/** The files that commits since `since` hold: a command that commits what it wrote, as a script or a cherry-pick can too, leaves Git nothing to
 *  list as changed. */
async function committedIn($: EngineInterface, own: string, since: number): Promise<string[]> {
  return namesIn(await gitIn($, own, ['log', `--max-age=${Math.floor(since / 1000)}`, '--no-show-signature', '--name-only', '--no-renames', '--format=', '-z'])).filter(Boolean)
}

type Passed = { commit: string; end: string }
/** The commits that a command run since `since` switched to, the last one first and without its own, each with where it left that branch, as in
 *  `git switch feature && git reset --hard HEAD~1`. The reflog tells. */
async function passedIn($: EngineInterface, own: string, since: number): Promise<Passed[]> {
  const at = Math.floor(since / 1000)
  const rows = namesIn(await gitIn($, own, ['log', '-g', `--max-age=${at}`, '--no-show-signature', '--format=%ct %H %gs', '-z'])).map(row => row.split(' '))
  const passed: Passed[] = []
  let end = rows[0]?.[1]
  for (const [i, [made, commit, how]] of rows.entries()) {
    if (how !== 'checkout:') continue
    if (Number(made) < at) passed.push({ commit: commit!, end: end! })
    end = rows[i + 1]?.[1]
  }
  return passed
}

/** The files of the commits that led to `from` and that neither `now` nor a branch holds any more. An agent that only leaves a branch again loses none. */
async function lostIn($: EngineInterface, own: string, now: string, from: readonly string[]): Promise<string[]> {
  const left = [...new Set(from)].filter(commit => commit !== now)
  return left.length ? namesIn(await gitIn($, own, ['log', '--no-show-signature', '--name-only', '--no-renames', '--format=', '-z', ...left, '--not', now, '--branches'])).filter(Boolean) : []
}

/** The files of the commits that a branch held at `commit` and no longer does at `end`, as after `git reset --hard` to an earlier one, whatever other
 *  branch holds them. */
async function droppedIn($: EngineInterface, own: string, passed: readonly Passed[]): Promise<string[]> {
  const pairs = new Set(passed.filter(({ commit, end }) => commit !== end).map(({ commit, end }) => `${end}...${commit}`))
  return (await Promise.all([...pairs].map(pair => gitIn($, own, ['diff', '--name-only', '--no-renames', '-z', pair])))).flatMap(namesIn)
}

/** The files of the working copy `own` that a command run since `since` can have changed, up to `MOST` with code first, by their paths under
 *  `root`. Git gives a folder it tracks nothing of as one entry, so its files are looked up. `was` is what it listed before the command. What Git
 *  no longer lists, the command can have put back, and the times tell: to commit a file leaves its own. An agent that undoes its own change or commit
 *  leaves the code as it found it. */
async function changedIn($: EngineInterface, live: Live, { root, own, isApart }: Place, since: number, was: Listed | null, agentId: string | undefined, line: string): Promise<Changed[]> {
  const cameTo = was?.moved && was.moved.by === agentId ? was.moved.from : was?.revision
  const [status, commits, switched] = await Promise.all([statusOf($, live, own), committedIn($, own, since).catch(() => []), !isApart && movesIn(line) > 1 ? passedIn($, own, since).catch(() => []) : []])
  const { revision, branch } = status
  // A branch made at the agent's own commit began at that one, but what counts is the last commit that isn't its own.
  const passed = switched.map(({ commit, end }) => ({ commit: cameTo && commit === was?.revision ? cameTo : commit, end }))
  const stays = !!branch && branch === was?.branch
  const start = passed.find(({ end }) => end === revision)?.commit ?? (commits.length ? undefined : revision)
  const from = stays || !start ? cameTo : start
  const now = listedIn(status, was, agentId !== undefined && from && movesIn(line) ? { by: agentId, from } : undefined)
  live.listed.set(own, Promise.resolve(now))
  const undone = now && was ? [...was.changes].filter(([path, { by }]) => by !== agentId && !now.changes.has(path)).map(([path]) => path) : []
  // A worktree of the agent's own holds nobody else's work, and many a task starts there with a reset to another branch.
  const gone = isApart || !cameTo || revision === was?.revision ? [] : [cameTo]
  const isSwitch = !!branch && !stays
  const dropped = !revision ? [] : (await Promise.all([
    droppedIn($, own, [...isSwitch ? [] : gone.map(commit => ({ commit, end: revision })), ...passed]).catch(() => []),
    lostIn($, own, revision, [...isSwitch ? gone : [], ...passed.map(({ commit }) => commit)]).catch(() => []),
  ])).flat()
  let left = MOST
  type Found = Changed & { isNew: boolean }
  const filesIn = async (folder: string): Promise<Found[]> => {
    const entries = left > 0 && isWork(folder, true) ? await $.fs.list(joined(own, folder)).catch(() => []) : []
    left -= entries.length
    return (await Promise.all(entries.map(({ name, kind, isLink, mtimeMs }) => (kind === 'dir' && !isLink ? filesIn(`${folder}/${name}`) : [{ path: `${folder}/${name}`, mtime: mtimeMs, isNew: true }])))).flat()
  }
  // One that is only listed as changed and can't be read is a temporary file that went meanwhile.
  const isGoneSince = (path: string, state: string): boolean => (state === 'deleted' || state === 'clean') && was !== null && !was.changes.get(path)?.isGone
  const listed = [...status.changes ?? [], ...[...commits, ...undone, ...dropped].map(path => ({ path, state: 'clean' }))].filter(({ path, state }) => isWork(path, state === 'untracked') && (state !== 'deleted' || isGoneSince(path, state)))
  const isLast = ({ path }: { path: string }): number => Number(!isCode(path) && !path.endsWith('/'))
  const found = await Promise.all(listed.sort((a, b) => isLast(a) - isLast(b)).slice(0, MOST).map(async ({ path, state }) =>
    (path.endsWith('/') ? filesIn(path.slice(0, -1)) : [{ path, mtime: await $.fs.stat(joined(own, path)).then(({ mtimeMs }) => mtimeMs, () => (isGoneSince(path, state) ? deletedAt($, own, path) : 0)), isNew: state === 'untracked' }])))
  return found.flat().filter(({ path, isNew }) => isWork(path, isNew)).map(({ path, mtime }) => ({ path: under(joined(own, path), root)!, mtime }))
}

async function afterShell($: EngineInterface, live: Live, { tool, command, agentId }: Ran, { text = '', isError, isReadOnly }: Done, startedAt: number, before: Before | null): Promise<void> {
  const endedAt = Date.now()
  const line = typeof command === 'string' ? command : ''
  const place = before?.place ?? await placeOf($, agentId)
  const { root, own, isCopy, isApart } = place
  // The folder that the command began in, though it is done and may hold a `cd` that lasts.
  const [cwd, { home }] = await Promise.all([$.session.cwd(), homes($)])
  const { work } = live.book
  const byShells = [...live.byShells].filter(([, at]) => at > (work.settled ?? 0)).map(([path]) => path)
  const early = await Promise.all([...live.early].filter(([, at]) => at > (work.settled ?? 0)).map(([path]) => fileAt($, path)))
  const isMain = agentId === undefined
  // A failed check shows nothing of a changed script, so for its agent a run of that one stays a check, until another check settles the work.
  const failed = isMain ? undefined : loopOf(live, agentId).run.failed
  const changed = new Set([...[...unsettled(work), ...byShells].map(path => joined(root, path)), ...early, ...(failed && failed.at === work.settled ? failed.changed : [])])
  const where = { cwd: slashed(cwd), root, home, changed }
  const verdict = verdictOn(line, { tool, output: text, isError }, where)
  const copy = isApart ? own : undefined
  if (verdict?.away && !isMain) loopOf(live, agentId).checks.set(verdict.away, { check: verdict.check, startedAt, copy })
  if (verdict && (isMain || settles(verdict, loopOf(live, agentId).hasChanged))) {
    await settle($, live, startedAt, copy)
    if (!isMain && !verdict.isPassed) loopOf(live, agentId).run.failed = { at: startedAt, changed }
  }
  const was = isMain ? await live.listed.get(own) ?? { revision: undefined, branch: undefined, moved: undefined, changes: new Map() } : before?.listed ?? null
  if (isMain && !isReadOnly) live.listed.clear()
  if (isReadOnly || !isCopy || (isMain && ![...live.underWay].some(one => one.agentId !== undefined && one.command !== undefined))) return
  const files = await changedIn($, live, place, startedAt, was, agentId, line)
  const others = [...live.underWay]
  const beingWritten = await Promise.all(others.flatMap(({ path }) => (path === undefined ? [] : [fileAt($, path)])))
  const isNamed = namedIn(line)
  const changedNow = byShell(live.book.work, files, startedAt, endedAt).filter(path => !beingWritten.some(one => isSame(one, joined(root, path))))
  if (isMain) {
    // What the main conversation's own command names is no work of the agent whose command runs beside it.
    for (const { path, mtime } of files) if (changedNow.includes(path) && isNamed(path)) await edit($, live, book => ({ ...book, work: wrote(book.work, path, mtime, Date.now(), false) }))
    return
  }
  // A command of the main conversation's runs in the project's copy, so there alone it can be what changed a file.
  const beside = others.flatMap(({ agentId: by, command }) => (by === undefined && command !== undefined ? [namedIn(command)] : []))
  const found = isApart ? changedNow : changedNow.filter(path => !beside.some(names => names(path)))
  if (!found.length) return
  const loop = loopOf(live, agentId)
  const listed = await live.listed.get(own)
  for (const path of found) {
    loop.wrote.add(path)
    const ownPath = under(joined(root, path), own)!
    const one = listed?.changes.get(ownPath)
    if (one) one.by = makerOf(was, ownPath, agentId)
  }
  // The report or snapshot a check writes is no work of the agent's own. But what the line of an unpassed one names was changed there first.
  const anyway = verdict?.isAnyway ? verdict : null
  const did = files.filter(({ path }) => found.includes(path) && (!anyway || (!anyway.isPassed && isNamed(path))))
  if (did.length) loop.hasChanged = true
  const code = did.filter(({ path }) => isCode(path))
  if (!code.length) return
  // A check covers what was written before it began, also one that began while this command went on. On Linux the time of a file can lie before that
  // of the command that wrote it.
  const at = Math.max(startedAt + 1, ...code.map(({ mtime }) => mtime))
  if (anyway?.away) loop.checks.set(anyway.away, { check: anyway.check, startedAt: at, copy })
  changedCode(loop, at, copy)
  for (const path of found) remember(live.byShells, path, at)
  await edit($, live, book => ({ ...book, work: edited(book.work, at, copy) }))
}

/** An agent looked at something: the end of the output of its own check in the background tells how that went. */
async function afterLook($: EngineInterface, live: Live, { path, command }: Ran, { text = '' }: Done, { checks }: Loop): Promise<void> {
  for (const [id, { check, startedAt, copy }] of checks) {
    if (!sawPass(check, id, String(path ?? command), text)) continue
    checks.delete(id)
    await settle($, live, startedAt, copy)
  }
}

/** Whether an agent has worked in this conversation: in this load of the mod, or by the record of an earlier one. */
const hasAgents = ({ loops, book: { runs, work } }: Live): boolean => loops.size > 0 || work.edited !== undefined || work.apart !== undefined || Object.keys(runs.out).length > 0

/** One tool call that ran. What it changed is found before its result goes on, so the next call or the report sees it. Never throws. */
export async function afterTool($: EngineInterface, live: Live, e: Ran, done: Done, startedAt: number, before: Before | null): Promise<void> {
  const { mode, verifyGate } = switches(live)
  if (mode !== 'auto' || !verifyGate || done.deny !== undefined) return
  const edits = EDITS.includes(e.tool) && !done.isError && typeof e.path === 'string' ? e.path : null
  if (e.agentId === undefined && !hasAgents(live)) {
    // Nothing waits for a check yet, so the disk and the record are left alone. To run this file later can still be an agent's check.
    if (edits !== null) remember(live.early, edits, Date.now())
    return
  }
  try {
    if (e.agentId !== undefined && LOOKS.includes(e.tool)) {
      const loop = loopOf(live, e.agentId)
      if (!done.isError) loop.run.hasRead = true
      await afterLook($, live, e, done, loop)
    }
    if (SHELLS.includes(e.tool)) await afterShell($, live, e, done, startedAt, before)
    if (edits !== null) await afterEdit($, live, edits, e.agentId)
  } catch (error) {
    noteFailure($, { kind: 'throw', message: String(error) })
  }
}
