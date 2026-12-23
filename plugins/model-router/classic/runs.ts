// One run of an agent: the note it starts with, and once it stops, what its transcript shows it did.
import { execFile } from 'node:child_process'
import { readdir, realpath, stat } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { movedOutside } from '../hooks/core/after'
import { later } from '../hooks/core/book'
import type { Book } from '../hooks/core/book'
import { backgroundOf, hasPassed, isOpen, neverRan, runsCheck } from '../hooks/core/checks'
import { startNote } from '../hooks/core/notes'
import { ended, requested } from '../hooks/core/records'
import { checked, edited, EDITS, isCode, isMemory, isNamed, isReviewer, isWork, LOOKS, shellLine, SHELLS, unsettled, wrote } from '../hooks/core/work'
import type { Work } from '../hooks/core/work'
import { slashed } from '../hooks/core/world'
import { agentOf } from './calls'
import { logOf, TAIL } from './log'
import type { Log, Step } from './log'
import { projectOf } from './machine'
import type { Place } from './machine'
import { look } from './scene'
import type { Answer, Hook } from './scene'
import { kept } from './store'
import type { End, Session } from './store'

const READS = /^\s*(?:cat|head|tail|ls|pwd|wc|grep|rg|git\s+(?:status|diff|log|show))\b[^>;&|`$]*$/ // a command that surely changes nothing
const MOST = 200 // changed files looked at after one run
const SIBLINGS = 20 // other agents' transcripts looked at
const SLACK = 20 // ms a file's time and a transcript's may lie apart

/** The type a teammate was started as, null for any other agent. Its hooks carry its name, which Claude Code numbers where that is taken
 *  (`mate-2`), and the first of them may run before the call's own hook has the agent's id. */
function mateType({ mates, sent }: Session, agentId: string | null, name: string): string | null {
  if (!agentId?.startsWith(`a${name}-`)) return null
  const call = Object.values(sent).reverse().find(({ given }) => given.name === name || name.replace(/-\d+$/, '') === given.name)
  return mates[agentId]?.type ?? (call ? agentOf(call.given) : null)
}
/** The record with a teammate at its turn or done with it. */
const atWork = (was: Session, agentId: string, type: string | null, isWorking: boolean): Session =>
  (type === null ? was : { ...was, mates: kept(was.mates, agentId, { type, isWorking }) })

export async function agentStarts(hook: Hook): Promise<Answer> {
  const { store, agentId } = hook
  const { world: { options: { mode, verifyGate } }, session } = await look(hook)
  const name = String(hook.input.agent_type ?? '')
  const type = mateType(session, agentId, name)
  if (agentId && type !== null) await store.edit(was => atWork(was, agentId, type, true))
  const note = mode === 'auto' && name !== 'fork' ? startNote(type ?? name, verifyGate) : null
  return note ? { said: [note] } : null
}

const fileOf = ({ input }: Step): string | null => {
  const path = input.file_path ?? input.notebook_path
  return typeof path === 'string' ? path : null
}
const editsIn = (steps: readonly Step[]): Step[] => steps.filter(step => EDITS.includes(step.tool) && !step.isError && fileOf(step))

type Change = { path: string; at: number } // a project file, by its path under the root
type Within = (path: string) => Promise<string | null>
const real = async (path: string): Promise<string> => slashed(await realpath(path).catch(() => path))

/** Where the conversation or the agent a hook comes from works, with links followed. `root` is the project's: its working copy's, else the
 *  folder the session started in. `own` is the copy the agent changes, another one for an agent in a worktree of its own. A worktree outside
 *  the project is that agent's project. `within` gives the path of a file under `root`, null for one outside. */
type Project = { root: string; own: string; isApart: boolean; within: Within }
async function project({ host, input, place, agentId }: Hook): Promise<Project> {
  const copyOf = async ({ near, main }: Pick<Place, 'near' | 'main'>): Promise<string[]> => Promise.all([near.at(-1)!, main ?? near.at(-1)!].map(real))
  const [top, main] = await copyOf(place) as [string, string]
  const [other, otherMain] = agentId && typeof input.cwd === 'string' ? await copyOf(await projectOf(host, input.cwd)) as [string, string] : [top, main]
  const own = otherMain === main ? other : top
  const root = own.startsWith(`${top}/`) ? top : own
  return { root, own, isApart: own !== top, within: async path => {
    const full = await real(path)
    return full.startsWith(`${root}/`) ? full.slice(root.length + 1) : null
  } }
}

/** The project files the log's file tools wrote. */
async function writesIn(log: Log, within: Within): Promise<Change[]> {
  const found = await Promise.all(editsIn(log.steps).map(async step => ({ path: await within(fileOf(step)!), at: step.end })))
  return found.filter((one): one is Change => one.path !== null && !isMemory(one.path))
}

/** The check commands in the log. To run a file that was written since the last check, in this log (`writes`) or before it, is that file's
 *  check, and one in the background is open until the end of its output was read. */
async function checksIn({ host, input }: Hook, { steps }: Log, root: string, writes: readonly Change[], work: Work): Promise<Step[]> {
  const [found, changed, folders]: [Step[], Set<string>, Map<string, string>] = [[], new Set(unsettled(work).map(path => `${root}/${path}`)), new Map()]
  const away = new Map<string, Step>() // by the id that names the output file
  // In the order things ran, so one set grows with the files: a run can hold thousands of commands.
  const inOrder = [...writes].sort((a, b) => a.at - b.at)
  let next = 0
  for (const step of [...steps].sort((a, b) => a.at - b.at)) {
    const { tool, input: { command }, cwd, output, at } = step
    for (const [id, check] of away) {
      if (LOOKS.includes(tool) && String(fileOf(step) ?? command).includes(`${id}.output`) && hasPassed(String(check.input.command), output)) check.isError = false
    }
    if (!SHELLS.includes(tool) || typeof command !== 'string') continue
    for (; next < inOrder.length && inOrder[next]!.at <= at; next++) changed.add(`${root}/${inOrder[next]!.path}`)
    const folder = cwd || String(input.cwd ?? root)
    if (!folders.has(folder)) folders.set(folder, await real(folder))
    const where = { cwd: folders.get(folder)!, root, home: slashed(host.home), changed }
    if (!runsCheck(command, where, tool === 'Bash') || neverRan(output)) continue
    const check = { ...step, isError: step.isError || isOpen(command, output) }
    found.push(check)
    const id = backgroundOf(output)
    if (id) away.set(id, check)
    if (!check.isError) changed.clear()
  }
  return found
}

/** What Git lists in the folder `at`; nothing where that is no working copy. */
const listed = (at: string, ...args: string[]): Promise<string[]> => new Promise(done =>
  execFile('git', ['-c', 'core.fsmonitor=false', '-C', at, ...args, '-z'], { timeout: 4_000, maxBuffer: 16 * 1024 * 1024, windowsHide: true, env: { ...process.env, GIT_OPTIONAL_LOCKS: '0', GIT_NO_LAZY_FETCH: '1' } },
    (error, out) => done(error ? [] : out.split('\0').filter(Boolean))))

/** The changed files of the working copy `own`, with those that commits since `since` hold, without those a build or an install made. */
async function changedIn(own: string, since: number): Promise<string[]> {
  const [rows, commits] = await Promise.all([listed(own, 'status', '--porcelain=v1', '--untracked-files=all', '--no-renames'),
    listed(own, 'log', `--max-age=${Math.floor(since / 1000)}`, '--no-show-signature', '--name-only', '--no-renames', '--format=')])
  const open = rows.filter(row => !row.slice(0, 2).includes('D') && isWork(row.slice(3), row.startsWith('??'))).map(row => row.slice(3))
  return [...new Set([...open, ...commits.filter(path => isWork(path, false))])].slice(0, MOST)
}

/** What went on beside an agent since `since`: the files that the file tools of the main conversation and of other agents wrote or still
 *  write, and the main conversation's shell commands. */
async function besides({ input }: Hook, since: number): Promise<{ written: string[]; commands: Step[] }> {
  const own = String(input.agent_transcript_path)
  const folder = dirname(own)
  const names = (await readdir(folder).catch(() => [])).filter(name => name.endsWith('.jsonl') && join(folder, name) !== own)
  const live = await Promise.all(names.map(async name => ({ path: join(folder, name), at: await stat(join(folder, name)).then(({ mtimeMs }) => mtimeMs, () => 0) })))
  const paths = live.filter(({ at }) => at >= since).sort((a, b) => b.at - a.at).slice(0, SIBLINGS).map(({ path }) => path)
  const calls = (await Promise.all([input.transcript_path, ...paths].map(path => logOf(path, since, TAIL)))).map(({ steps, underWay }) => [...steps, ...underWay])
  return { written: calls.flatMap(steps => editsIn(steps).map(step => fileOf(step)!)), commands: changers(calls[0]!) }
}

/** The shell commands that may have changed a file. */
const changers = (steps: readonly Step[]): Step[] => steps.filter(({ tool, input: { command } }) => SHELLS.includes(tool) && !READS.test(String(command)))
const isDuring = ({ at }: Change, step: Step): boolean => at >= step.at - SLACK && at <= step.end + SLACK

/** The project files the agent's shell changed: those whose time lies inside one of its commands, that no file tool wrote and that no
 *  command of the main conversation's names, run at that time. Such a command runs in the project's copy, so it changed no file in another. */
async function byItsShell(hook: Hook, log: Log, { root, own, isApart, within }: Project): Promise<Change[]> {
  const ran = changers(log.steps)
  if (!ran.length) return []
  const files = await Promise.all((await changedIn(own, log.startedAt)).map(async path =>
    ({ path: `${own}/${path}`.slice(root.length + 1), at: await stat(join(own, path)).then(({ mtimeMs }) => mtimeMs, () => 0) })))
  const inside = files.filter(file => ran.some(step => isDuring(file, step)))
  if (!inside.length) return []
  const { written, commands } = await besides(hook, log.startedAt)
  const byTools = new Set(await Promise.all([...editsIn(log.steps).map(step => fileOf(step)!), ...written].map(within)))
  return inside.filter(file => !byTools.has(file.path) && (isApart || !commands.some(step => isDuring(file, step) && isNamed(String(step.input.command), file.path))))
}

/** An agent stopped. Its report reaches the conversation after this. */
export async function agentStops(hook: Hook): Promise<Answer> {
  const { input, store, now, agentId, model, effort } = hook
  // Claude Code's own side runs, such as the one that suggests a prompt, stop with no type. In a session started with --agent they stop with
  // that agent's, and then leave an entry in `ends` that nothing reads.
  if (!agentId || !input.agent_type) return null
  const { setup, world: { options }, session } = await look(hook)
  const { reg } = setup
  const log = await logOf(input.agent_transcript_path, session.ends[agentId]?.at ?? 0)
  const isAuto = options.mode === 'auto'
  const watches = isAuto && options.verifyGate
  const called = String(input.agent_type)
  const type = mateType(session, agentId, called)
  const name = type ?? called
  const answered = typeof input.last_assistant_message === 'string' && !!input.last_assistant_message.trim()
  const where = await project(hook)
  const { root, own, isApart, within } = where

  const edits = watches ? await writesIn(log, within) : []
  const changed = watches ? await byItsShell(hook, log, where) : []
  const checks = watches ? await checksIn(hook, log, root, [...edits, ...changed], session.book.work) : []
  // What a check writes itself, such as a report or a snapshot, needs none.
  const others = changers(log.steps).filter(step => !checks.some(({ at }) => at === step.at))
  const shell = changed.filter(file => others.some(step => isDuring(file, step)))
  // One that failed or still runs on the agent's own work settles nothing, since Claude has only that agent's word on it.
  const settled = checks.filter(({ isError, at }) => !isError || ![...edits, ...shell].some(one => one.at <= at)).map(({ at }) => at)
  const reviewed = answered && isReviewer(name) && log.steps.some(({ tool }) => LOOKS.includes(tool))
  // Its work in a worktree of its own reaches the project after its report, so no check that ran elsewhere before now covers that.
  const [copy, last] = [isApart ? own : undefined, Math.max(0, ...settled)]
  const code = [...edits, ...shell].filter(({ path }) => isCode(path)).map(({ at }) => (isApart && at > last ? now : at))
  const outside = isAuto && (options.cap || options.floor) ? movedOutside(setup, name, log.models) : null

  const family = reg.family(model ?? log.models.at(-1))
  const at = log.effort ?? effort
  const isOneModel = new Set(log.models.map(one => reg.family(one) ?? one)).size <= 1
  const end: End = { at: now, ran: family ? { model: family, effort: at, level: reg.rung(family, at) } : null, answered: answered && isOneModel }
  await store.edit(was => {
    let work: Work = was.book.work
    for (const { path, at } of [...edits, ...changed]) work = wrote(work, path, at, at, false)
    for (const at of code) work = edited(work, at, copy)
    for (const started of settled) work = checked(work, started, copy)
    if (watches && reviewed) work = checked(work, log.startedAt)
    const runs = end.ran ? requested(was.book.runs, agentId, end.ran) : was.book.runs
    const waits = was.shell && was.book.lines.includes(was.shell.line) ? was.shell : null
    const told = shellLine(waits, agentId, changed.map(({ path }) => path).sort())
    const lines = told ? was.book.lines.filter(line => line !== waits?.line) : was.book.lines
    const book: Book = [outside, told?.line ?? null].reduce(later, { ...was.book, lines, runs: ended(runs, agentId, now, end.answered), work })
    return { ...atWork(was, agentId, type, false), ends: kept(was.ends, agentId, end), book, shell: told ?? was.shell }
  })
  return null
}

/** When the main conversation itself ran a check since the last one on record. A script it wrote before the agent worked can be one. */
export async function ownChecks(hook: Hook, book: Book): Promise<number[]> {
  const { root, within } = await project(hook)
  const log = await logOf(hook.input.transcript_path, book.work.settled, TAIL)
  return (await checksIn(hook, log, root, await writesIn(log, within), book.work)).map(({ at }) => at)
}
