// One run of an agent: the note it starts with, and once it stops, what its transcript shows it did.
import { execFile } from 'node:child_process'
import { readdir, realpath, stat } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { movedOutside } from '../hooks/core/after'
import { later } from '../hooks/core/book'
import type { Book } from '../hooks/core/book'
import { neverRan, runsCheck } from '../hooks/core/checks'
import { startNote } from '../hooks/core/notes'
import { ended, requested } from '../hooks/core/records'
import { checked, edited, isReviewer, isWork, shellNote, unsettled, wrote } from '../hooks/core/work'
import type { Work } from '../hooks/core/work'
import { slashed } from '../hooks/core/world'
import { logOf, TAIL } from './log'
import type { Log, Step } from './log'
import { look } from './scene'
import type { Answer, Hook } from './scene'
import { kept } from './store'
import type { End } from './store'

const EDITS = ['Edit', 'Write', 'NotebookEdit']
const SHELLS = ['Bash', 'PowerShell']
const LOOKS = ['Read', 'Grep', 'Glob', 'NotebookRead', ...SHELLS]
const READS = /^\s*(?:cat|head|tail|ls|pwd|wc|grep|rg|git\s+(?:status|diff|log|show))\b[^>;&|`$]*$/ // a command that surely changes nothing
const MOST = 200 // changed files looked at after one run
const SIBLINGS = 20 // other agents' transcripts looked at
const SLACK = 20 // ms a file's time and a transcript's may lie apart

export async function agentStarts(hook: Hook): Promise<Answer> {
  const { options: { mode, verifyGate } } = (await look(hook)).world
  const note = mode === 'auto' && hook.input.agent_type !== 'fork' ? startNote(String(hook.input.agent_type ?? ''), verifyGate) : null
  return note ? { said: [note] } : null
}

const fileOf = ({ input }: Step): string | null => {
  const path = input.file_path ?? input.notebook_path
  return typeof path === 'string' ? path : null
}
const editsIn = ({ steps }: Log): Step[] => steps.filter(step => EDITS.includes(step.tool) && !step.isError && fileOf(step))

type Change = { path: string; at: number } // a project file, by its path under the root
type Within = (path: string) => Promise<string | null>
const real = async (path: string): Promise<string> => slashed(await realpath(path).catch(() => path))

/** The project's root with links followed, and the path of a file in it, null for one outside. */
async function project({ place }: Hook): Promise<{ root: string; within: Within }> {
  const root = await real(place.near.at(-1)!)
  return { root, within: async path => {
    const full = await real(path)
    return full.startsWith(`${root}/`) ? full.slice(root.length + 1) : null
  } }
}

/** The project files the log's file tools wrote. */
async function writesIn(log: Log, within: Within): Promise<Change[]> {
  const found = await Promise.all(editsIn(log).map(async step => ({ path: await within(fileOf(step)!), at: step.end })))
  return found.filter((one): one is Change => one.path !== null)
}

/** When each check command in the log started. To run a file that a tool wrote since the last check, in this log (`writes`) or before it,
 *  is that file's check. */
async function checksIn({ host, input }: Hook, { steps }: Log, root: string, writes: readonly Change[], work: Work): Promise<number[]> {
  const before = unsettled(work)
  const found = await Promise.all(steps.map(async ({ tool, input: { command }, cwd, output, at }) => {
    if (!SHELLS.includes(tool) || typeof command !== 'string') return []
    const changed = new Set([...before, ...writes.filter(one => one.at <= at).map(({ path }) => path)].map(path => `${root}/${path}`))
    const where = { cwd: await real(cwd || String(input.cwd ?? root)), root, home: slashed(host.home), changed }
    return runsCheck(command, where, tool === 'Bash') && !neverRan(output) ? [at] : []
  }))
  return found.flat()
}

/** Git's list of the changed files under `root`, without those a build or an install made; none where that is no working copy. */
const changedIn = (root: string): Promise<string[]> => new Promise(done => {
  const args = ['-c', 'core.fsmonitor=false', '-C', root, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--no-renames']
  execFile('git', args, { timeout: 4_000, maxBuffer: 16 * 1024 * 1024, windowsHide: true, env: { ...process.env, GIT_OPTIONAL_LOCKS: '0' } }, (error, out) =>
    done(error ? [] : out.split('\0').filter(row => row && !row.slice(0, 2).includes('D')).map(row => row.slice(3)).filter(isWork).slice(0, MOST)))
})

/** The files the main conversation's and other agents' file tools wrote since `since`. */
async function writtenByOthers({ input }: Hook, since: number): Promise<string[]> {
  const own = String(input.agent_transcript_path)
  const folder = dirname(own)
  const names = (await readdir(folder).catch(() => [])).filter(name => name.endsWith('.jsonl') && join(folder, name) !== own)
  const live = await Promise.all(names.map(async name => ({ path: join(folder, name), at: await stat(join(folder, name)).then(({ mtimeMs }) => mtimeMs, () => 0) })))
  const paths = live.filter(({ at }) => at >= since).sort((a, b) => b.at - a.at).slice(0, SIBLINGS).map(({ path }) => path)
  const logs = await Promise.all([input.transcript_path, ...paths].map(path => logOf(path, since, TAIL)))
  return logs.flatMap(log => editsIn(log).map(step => fileOf(step)!))
}

/** The project files the agent's shell changed: those whose time lies inside one of its commands and that no file tool wrote. */
async function byItsShell(hook: Hook, log: Log, root: string, within: Within): Promise<Change[]> {
  const ran = log.steps.filter(({ tool, input: { command } }) => SHELLS.includes(tool) && !READS.test(String(command)))
  if (!ran.length) return []
  const files = await Promise.all((await changedIn(root)).map(async path => ({ path, at: await stat(join(root, path)).then(({ mtimeMs }) => mtimeMs, () => 0) })))
  const inside = files.filter(({ at }) => ran.some(step => at >= step.at - SLACK && at <= step.end + SLACK))
  if (!inside.length) return []
  const tools = [...editsIn(log).map(step => fileOf(step)!), ...await writtenByOthers(hook, log.startedAt)]
  const written = new Set(await Promise.all(tools.map(within)))
  return inside.filter(({ path }) => !written.has(path))
}

/** An agent stopped. Its report reaches the conversation after this. */
export async function agentStops(hook: Hook): Promise<Answer> {
  const { input, store, now, agentId, model, effort } = hook
  if (!agentId) return null
  const { setup, world: { options }, session } = await look(hook)
  const { reg } = setup
  const log = await logOf(input.agent_transcript_path, session.ends[agentId]?.at ?? 0)
  const isAuto = options.mode === 'auto'
  const watches = isAuto && options.verifyGate
  const name = typeof input.agent_type === 'string' ? input.agent_type : null
  const answered = typeof input.last_assistant_message === 'string' && !!input.last_assistant_message.trim()
  const { root, within } = await project(hook)

  const edits = watches ? await writesIn(log, within) : []
  const shell = watches ? await byItsShell(hook, log, root, within) : []
  const reviewed = answered && !!name && isReviewer(name) && log.steps.some(({ tool }) => LOOKS.includes(tool))
  const checks = watches ? [...await checksIn(hook, log, root, edits, session.book.work), ...(reviewed ? [log.startedAt] : [])] : []
  const lines = isAuto ? [options.cap || options.floor ? movedOutside(setup, name, log.models) : null, watches ? shellNote(agentId, shell.map(({ path }) => path).sort()) : null] : []

  const family = reg.family(model ?? log.models.at(-1))
  const at = log.effort ?? effort
  const isOneModel = new Set(log.models.map(one => reg.family(one) ?? one)).size <= 1
  const end: End = { at: now, ran: family ? { model: family, effort: at, level: reg.rung(family, at) } : null, answered: answered && isOneModel }
  await store.edit(was => {
    let work: Work = was.book.work
    for (const { path, at } of edits) work = wrote(work, path, at, at, false)
    for (const { at } of [...edits, ...shell]) work = edited(work, at)
    for (const started of checks) work = checked(work, started)
    const runs = end.ran ? requested(was.book.runs, agentId, end.ran) : was.book.runs
    const book: Book = { ...was.book, runs: ended(runs, agentId, now, end.answered), work }
    return { ...was, ends: kept(was.ends, agentId, end), book: lines.reduce(later, book) }
  })
  return null
}

/** What the main conversation itself checked since the last change an agent made. */
export async function ownChecks(hook: Hook, book: Book): Promise<number[]> {
  const { root, within } = await project(hook)
  const log = await logOf(hook.input.transcript_path, (book.work.edited ?? 0) - 1, TAIL)
  return checksIn(hook, log, root, await writesIn(log, within), book.work)
}
