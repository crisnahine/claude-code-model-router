// What agents change in the project and what checks it: the files a tool or an agent's shell wrote, and the check commands that ran.
import type { EngineInterface } from 'claude-code'
import { backgroundOf, checkIn, hasPassed, isCheckAnyway, isOpen, neverRan } from '../core/checks'
import { byShell, checked, edited, EDITS, isCode, isMemory, isNamed, isWork, LOOKS, SHELLS, unsettled, wrote } from '../core/work'
import type { Changed } from '../core/work'
import { isSame, joined, pathIn, slashed, under } from '../core/world'
import { edit, loopOf, remember, switches } from './live'
import type { Doing, Live, Loop } from './live'
import { homes, landed } from './machine'
import type { Answered } from './results'

const MOST = 200 // changed files looked at after one shell call
const GIT_MS = 4000

type Done = Answered & { isReadOnly?: true }
type Ran = { tool: string; agentId?: string; command?: unknown; path?: unknown }

/** Runs one tool call, known as under way until what it changed is on record. */
export async function whileUnderWay<T>(live: Live, ran: Ran, run: (ran: Ran) => Promise<T>): Promise<T> {
  const { tool, agentId, path, command } = ran
  const doing: Doing = { agentId, ...(EDITS.includes(tool) && typeof path === 'string' ? { path } : {}), ...(SHELLS.includes(tool) && typeof command === 'string' ? { command } : {}), ...(tool === 'Skill' ? { isSkill: true } : {}) }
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
const changedCode = (loop: Loop, at: number, copy: string | undefined): Loop => Object.assign(loop, copy === undefined ? { codeAt: at } : { apart: { copy, at } })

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
  await edit($, live, book => {
    const work = wrote(book.work, file, mtimeMs, now, agentId !== undefined && !isApart)
    return { ...book, work: copy ? edited(work, now, copy) : work }
  })
}

/** The files that commits since `since` hold: a command that commits what it wrote, as a script or a cherry-pick can too, leaves Git nothing to
 *  list as changed. */
async function committedIn($: EngineInterface, own: string, since: number): Promise<string[]> {
  const argv = ['git', '-C', own, 'log', `--max-age=${Math.floor(since / 1000)}`, '--no-show-signature', '--name-only', '--format=', '-z']
  return (await $.process.run(argv, { timeoutMs: GIT_MS })).stdout.split('\0').filter(Boolean)
}

/** The files of the working copy `own` that a command run since `since` can have changed, up to `MOST` with code first, by their paths under
 *  `root`. Git gives a folder it tracks nothing of as one entry, so its files are looked up. */
async function changedIn($: EngineInterface, { root, own }: Place, since: number): Promise<Changed[]> {
  const [{ changes = [] }, commits] = await Promise.all([$.vcs.status({ path: own }), committedIn($, own, since).catch(() => [])])
  let left = MOST
  type Found = Changed & { isNew: boolean }
  const filesIn = async (folder: string): Promise<Found[]> => {
    const entries = left > 0 && isWork(folder, true) ? await $.fs.list(joined(own, folder)).catch(() => []) : []
    left -= entries.length
    return (await Promise.all(entries.map(({ name, kind, isLink, mtimeMs }) => (kind === 'dir' && !isLink ? filesIn(`${folder}/${name}`) : [{ path: `${folder}/${name}`, mtime: mtimeMs, isNew: true }])))).flat()
  }
  const listed = [...changes.filter(({ state }) => state !== 'deleted'), ...commits.map(path => ({ path, state: 'modified' }))].filter(({ path, state }) => isWork(path, state === 'untracked'))
  const isLast = ({ path }: { path: string }): number => Number(!isCode(path) && !path.endsWith('/'))
  const found = await Promise.all(listed.sort((a, b) => isLast(a) - isLast(b)).slice(0, MOST).map(async ({ path, state }) =>
    (path.endsWith('/') ? filesIn(path.slice(0, -1)) : [{ path, mtime: await $.fs.stat(joined(own, path)).then(({ mtimeMs }) => mtimeMs, () => 0), isNew: state === 'untracked' }])))
  return found.flat().filter(({ path, isNew }) => isWork(path, isNew)).map(({ path, mtime }) => ({ path: under(joined(own, path), root)!, mtime }))
}

async function afterShell($: EngineInterface, live: Live, { tool, command, agentId }: Ran, { text = '', isError, isReadOnly }: Done, startedAt: number): Promise<void> {
  const endedAt = Date.now()
  const line = typeof command === 'string' ? command : ''
  const place = await placeOf($, agentId)
  const { root, own, isCopy, isApart } = place
  const [cwd, { home }] = await Promise.all([$.session.cwd(), homes($)])
  const { work } = live.book
  const byShells = [...live.byShells].filter(([, at]) => at > (work.settled ?? 0)).map(([path]) => path)
  const early = await Promise.all([...live.early].filter(([, at]) => at > (work.settled ?? 0)).map(([path]) => fileAt($, path)))
  const changed = new Set([...[...unsettled(work), ...byShells].map(path => joined(root, path)), ...early])
  const where = { cwd: slashed(cwd), root, home, changed }
  const check = checkIn(line, where, tool === 'Bash')
  const isCheck = check !== null && !neverRan(check, text, isError)
  const copy = isApart ? own : undefined
  const isMain = agentId === undefined
  // One that failed for the agent whose work it checks settles nothing, since Claude has only that agent's word on it. Nor does one that an
  // agent leaves running, until it reads that it passed.
  const [isUnpassed, id] = isCheck ? [isError || isOpen(check, text), backgroundOf(text)] : [false, null]
  if (id && !isMain) loopOf(live, agentId).checks.set(id, { check: check!, startedAt, copy })
  else if (isCheck && (isMain || !isUnpassed || !loopOf(live, agentId).hasChanged)) await settle($, live, startedAt, copy)
  if (isReadOnly || !isCopy || (isMain && ![...live.underWay].some(one => one.agentId !== undefined && one.command !== undefined))) return
  const files = await changedIn($, place, startedAt)
  const others = [...live.underWay]
  const beingWritten = await Promise.all(others.flatMap(({ path }) => (path === undefined ? [] : [fileAt($, path)])))
  const changedNow = byShell(live.book.work, files, startedAt, endedAt).filter(path => !beingWritten.some(one => isSame(one, joined(root, path))))
  if (isMain) {
    // What the main conversation's own command names is no work of the agent whose command runs beside it.
    for (const { path, mtime } of files) if (changedNow.includes(path) && isNamed(line, path)) await edit($, live, book => ({ ...book, work: wrote(book.work, path, mtime, Date.now(), false) }))
    return
  }
  // A command of the main conversation's runs in the project's copy, so there alone it can be what changed a file.
  const found = isApart ? changedNow : changedNow.filter(path => !others.some(one => one.agentId === undefined && one.command !== undefined && isNamed(one.command, path)))
  if (!found.length) return
  const loop = loopOf(live, agentId)
  for (const path of found) loop.wrote.add(path)
  // The report or snapshot a check writes needs no check of its own, nor does a document. But code that the line of an unpassed one names was
  // changed there first.
  const isOwn = check !== null && isCheck && isCheckAnyway(line, where, tool === 'Bash')
  const named = files.filter(({ path }) => found.includes(path) && isCode(path) && isUnpassed && isNamed(line, path))
  if (isOwn ? !named.length : !found.some(isCode)) return
  // The check began once they were written. It can go on for long before this, and covers nothing that others change by then. On Linux the time
  // of a file can lie before that of the command that wrote it.
  const at = isOwn ? Math.max(startedAt + 1, ...named.map(({ mtime }) => mtime)) : Date.now()
  if (isOwn && id) loop.checks.set(id, { check, startedAt: at, copy })
  loop.hasChanged = true
  changedCode(loop, at, copy)
  for (const path of found) remember(live.byShells, path, at)
  await edit($, live, book => ({ ...book, work: edited(book.work, at, copy) }))
}

/** An agent looked at something: the end of the output of its own check in the background tells how that went. */
async function afterLook($: EngineInterface, live: Live, { path, command }: Ran, { text = '' }: Done, { checks }: Loop): Promise<void> {
  for (const [id, { check, startedAt, copy }] of checks) {
    if (!String(path ?? command).includes(`${id}.output`) || !hasPassed(check, text)) continue
    checks.delete(id)
    await settle($, live, startedAt, copy)
  }
}

/** Whether an agent has worked in this conversation: in this load of the mod, or by the record of an earlier one. */
const hasAgents = ({ loops, book: { runs, work } }: Live): boolean => loops.size > 0 || work.edited !== undefined || work.apart !== undefined || Object.keys(runs.out).length > 0

/** One tool call that ran. What it changed is found before its result goes on, so the next call or the report sees it. Never throws. */
export async function afterTool($: EngineInterface, live: Live, e: Ran, done: Done, startedAt: number): Promise<void> {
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
      if (!done.isError) loop.hasRead = true
      await afterLook($, live, e, done, loop)
    }
    if (SHELLS.includes(e.tool)) await afterShell($, live, e, done, startedAt)
    if (edits !== null) await afterEdit($, live, edits, e.agentId)
  } catch {}
}
