// What agents change in the project and what checks it: the files a tool or an agent's shell wrote, and the check commands that ran.
import type { EngineInterface } from 'claude-code'
import { backgroundOf, hasPassed, isOpen, neverRan, runsCheck } from '../core/checks'
import { byShell, checked, edited, EDITS, isCode, isMemory, isNamed, isWork, LOOKS, SHELLS, unsettled, wrote } from '../core/work'
import type { Changed } from '../core/work'
import { slashed } from '../core/world'
import { edit, loopOf, remember, switches } from './live'
import type { Doing, Live, Loop } from './live'
import { homes } from './machine'
import type { Answered } from './results'

const MOST = 200 // changed files looked at after one shell call
const GIT_MS = 4000
const COMMITS = /\bcommit\b/

type Done = Answered & { isReadOnly?: true }
type Ran = { tool: string; agentId?: string; command?: unknown; path?: unknown }

/** Runs one tool call, known as under way until what it changed is on record. */
export async function whileUnderWay<T>(live: Live, ran: Ran, run: (ran: Ran) => Promise<T>): Promise<T> {
  const { tool, agentId, path, command } = ran
  const doing: Doing = { agentId, ...(EDITS.includes(tool) && typeof path === 'string' ? { path } : {}), ...(SHELLS.includes(tool) && typeof command === 'string' ? { command } : {}) }
  live.underWay.add(doing)
  try {
    return await run(ran)
  } finally {
    live.underWay.delete(doing)
  }
}

async function realOf($: EngineInterface, path: string): Promise<string> {
  return $.fs.stat(path, { resolve: true }).then(({ realPath }) => slashed(realPath ?? path), () => slashed(path))
}

/** The working copy that holds `path` and its repository's main one, with links followed. */
async function copyAt($: EngineInterface, path: string): Promise<{ root: string; main: string | null } | null> {
  const copy = await $.vcs.detect({ path }).catch(() => null)
  return copy && { root: await realOf($, copy.root), main: copy.mainRoot && await realOf($, copy.mainRoot) }
}

/** Where a call works. `root` is the project's: its working copy's, else the folder the session started in. `own` is the copy the call
 *  changes, another one for an agent in a worktree of its own. A worktree outside the project is that agent's project. */
type Place = { root: string; own: string; isCopy: boolean; isApart: boolean }
async function placeOf($: EngineInterface, agentId: string | undefined): Promise<Place> {
  const start = await $.session.root()
  const cwd = agentId === undefined ? start : await $.session.cwd()
  const copy = await copyAt($, start)
  const other = cwd === start ? null : await copyAt($, cwd)
  const root = copy?.root ?? await realOf($, start)
  const own = other?.main && other.main === copy?.main ? other.root : root
  return { root: own.startsWith(`${root}/`) ? root : own, own, isCopy: !!copy, isApart: own !== root }
}

async function afterEdit($: EngineInterface, live: Live, path: string, agentId: string | undefined): Promise<void> {
  const now = Date.now()
  const [{ root, own, isApart }, full, { mtimeMs }] = await Promise.all([placeOf($, agentId), realOf($, path), $.fs.stat(path)])
  if (!full.startsWith(`${root}/`) || isMemory(full.slice(root.length))) return
  const file = full.slice(root.length + 1)
  const copy = isApart && isCode(file) ? own : undefined
  if (agentId !== undefined) Object.assign(loopOf(live, agentId), { hasChanged: true, ...(copy ? { apart: copy } : {}) })
  await edit($, live, book => {
    const work = wrote(book.work, file, mtimeMs, now, agentId !== undefined && !isApart)
    return { ...book, work: copy ? edited(work, now, copy) : work }
  })
}

/** The files that commits since `since` hold: a command that commits what it wrote leaves Git nothing to list as changed. */
async function committedIn($: EngineInterface, own: string, since: number): Promise<string[]> {
  const argv = ['git', '-C', own, 'log', `--max-age=${Math.floor(since / 1000)}`, '--no-show-signature', '--name-only', '--format=', '-z']
  return (await $.process.run(argv, { timeoutMs: GIT_MS })).stdout.split('\0').filter(Boolean)
}

/** The files of the working copy `own` that a command run since `since` can have changed, up to `MOST`, by their paths under `root`. Git
 *  gives a folder it tracks nothing of as one entry, so its files are looked up. */
async function changedIn($: EngineInterface, { root, own }: Place, line: string, since: number): Promise<Changed[]> {
  const [{ changes = [] }, commits] = await Promise.all([$.vcs.status({ path: own }), COMMITS.test(line) ? committedIn($, own, since).catch(() => []) : []])
  let left = MOST
  type Found = Changed & { isNew: boolean }
  const under = async (folder: string): Promise<Found[]> => {
    const entries = left > 0 && isWork(folder, true) ? await $.fs.list(`${own}/${folder}`).catch(() => []) : []
    left -= entries.length
    return (await Promise.all(entries.map(({ name, kind, isLink, mtimeMs }) => (kind === 'dir' && !isLink ? under(`${folder}/${name}`) : [{ path: `${folder}/${name}`, mtime: mtimeMs, isNew: true }])))).flat()
  }
  const listed = [...changes.filter(({ state }) => state !== 'deleted'), ...commits.map(path => ({ path, state: 'modified' }))].slice(0, MOST)
  const found = await Promise.all(listed.map(async ({ path, state }) =>
    (path.endsWith('/') ? under(path.slice(0, -1)) : [{ path, mtime: await $.fs.stat(`${own}/${path}`).then(({ mtimeMs }) => mtimeMs, () => 0), isNew: state === 'untracked' }])))
  return found.flat().filter(({ path, isNew }) => isWork(path, isNew)).map(({ path, mtime }) => ({ path: `${own}/${path}`.slice(root.length + 1), mtime }))
}

async function afterShell($: EngineInterface, live: Live, { tool, command, agentId }: Ran, { text = '', isError, isReadOnly }: Done, startedAt: number): Promise<void> {
  const endedAt = Date.now()
  const line = typeof command === 'string' ? command : ''
  const place = await placeOf($, agentId)
  const { root, own, isCopy, isApart } = place
  const [cwd, { home }] = await Promise.all([$.session.cwd(), homes($)])
  const { work } = live.book
  const byShells = [...live.byShells].filter(([, at]) => at > (work.settled ?? 0)).map(([path]) => path)
  const early = await Promise.all([...live.early].filter(([, at]) => at > (work.settled ?? 0)).map(([path]) => realOf($, path)))
  const changed = new Set([...[...unsettled(work), ...byShells].map(path => `${root}/${path}`), ...early])
  const isCheck = runsCheck(line, { cwd: slashed(cwd), root, home, changed }, tool === 'Bash') && !neverRan(text)
  const copy = isApart ? own : undefined
  const isMain = agentId === undefined
  // One that failed or still runs for the agent whose work it checks settles nothing, since Claude has only that agent's word on it.
  if (isCheck && !isMain && loopOf(live, agentId).hasChanged && (isError || isOpen(line, text))) {
    const id = backgroundOf(text)
    if (id) loopOf(live, agentId).checks.set(id, { line, startedAt, copy })
  } else if (isCheck) await edit($, live, book => ({ ...book, work: checked(book.work, startedAt, copy) }))
  if (isReadOnly || !isCopy || (isMain && ![...live.underWay].some(one => one.agentId !== undefined && one.command !== undefined))) return
  const files = await changedIn($, place, line, startedAt)
  const others = [...live.underWay]
  const beingWritten = await Promise.all(others.flatMap(({ path }) => (path === undefined ? [] : [realOf($, path)])))
  const changedNow = byShell(live.book.work, files, startedAt, endedAt).filter(path => !beingWritten.includes(`${root}/${path}`))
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
  if (isCheck || !found.some(isCode)) return // the report or snapshot a check writes needs no check of its own, nor does a document
  Object.assign(loop, { hasChanged: true, ...(copy ? { apart: copy } : {}) })
  for (const path of found) remember(live.byShells, path, Date.now())
  await edit($, live, book => ({ ...book, work: edited(book.work, Date.now(), copy) }))
}

/** An agent looked at something: the end of the output of its own check in the background tells how that went. */
async function afterLook($: EngineInterface, live: Live, { path, command }: Ran, { text = '' }: Done, { checks }: Loop): Promise<void> {
  for (const [id, { line, startedAt, copy }] of checks) {
    if (!String(path ?? command).includes(`${id}.output`) || !hasPassed(line, text)) continue
    checks.delete(id)
    await edit($, live, book => ({ ...book, work: checked(book.work, startedAt, copy) }))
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
      loop.hasRead = true
      await afterLook($, live, e, done, loop)
    }
    if (SHELLS.includes(e.tool)) await afterShell($, live, e, done, startedAt)
    if (edits !== null) await afterEdit($, live, edits, e.agentId)
  } catch {}
}
