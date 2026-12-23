// What outlives one hook: a file for each session and one that all sessions share, in the plugin's data folder. The hooks of one
// message run side by side, so each change is made on the file as it stands, one at a time.
import { closeSync, openSync, rmSync, statSync } from 'node:fs'
import type { Stats } from 'node:fs'
import { mkdir, open, readdir, readFile, rename, stat, unlink, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { setTimeout as sleep } from 'node:timers/promises'
import { bookIn } from '../hooks/core/book'
import type { Book } from '../hooks/core/book'
import type { Meant } from '../hooks/core/claude'
import { newest } from '../hooks/core/records'
import type { Marks } from '../hooks/core/records'
import { dicts, isDict, isPlain } from '../hooks/core/text'
import type { ShellLine } from '../hooks/core/work'

const WAIT = 1_500 // how long a hook waits for its turn before it goes on without one
const STALE = 1_000 // a lock is held for milliseconds, so one this old was left by a hook that was stopped; less than WAIT, or no hook sees its age
const PAUSE = 8
const KEPT = 100 // calls and agents kept for one session
const NEWEST = 20 // records of other sessions looked at
const DAYS = 14 // how long a session's file is kept
const DAY = 86_400_000

/** An Agent call the router let start, as its result is judged. */
export type Sent = Meant & {
  was: string | null
  given: { subagent_type?: unknown; name?: unknown; model?: unknown; effort?: unknown } // as Claude made the call, with the agent's own name
  ranAs?: string // what a call in the background said it would run on
}
/** How an agent's last run ended. */
export type End = { at: number; ran: { model: string; effort: string | null; level: string | null } | null; answered: boolean }
/** A teammate, by the type it was started as. Claude Code lists it as running also while it waits for work. */
type Mate = { type: string; isWorking: boolean }
export type Session = {
  book: Book
  isOpen: boolean // the person was told what a session's start says
  model: string | null // the main conversation's, from the last hook that named it
  effort: string | null
  isResumed: boolean // it goes on in another Claude Code, where `model` may be another: nothing has named it there yet
  turn: { prompt: string; effort: string } | null // the level a skill set, for the prompt it came with
  sent: Readonly<Record<string, Sent>> // by tool_use_id
  ends: Readonly<Record<string, End>> // by agent
  mates: Readonly<Record<string, Mate>> // by agent
  shell: ShellLine | null // the last line about files that agents' shells changed
  stood: { at: string; rule?: string | null } | null // the message the conversation ended with at the last prompt, and the rule that stood above it
  process: string | null // the Claude Code it runs in
  brought: readonly string[] // what Claude was told with that prompt, beside a rule
}
type Shared = { marks: Marks; told: number } // `told`: when a person was last told that the mod isn't running

const text = (value: unknown): string | null => (typeof value === 'string' && value ? value : null)

function sessionIn(raw: unknown): Session {
  const found = isDict(raw) ? raw : {}
  const turn = isDict(found.turn) && isPlain(found.turn.prompt) && isPlain(found.turn.effort) ? { prompt: found.turn.prompt, effort: found.turn.effort } : null
  const { line, by, files } = isDict(found.shell) ? found.shell : {}
  const shell = typeof line === 'string' && [by, files].every(all => Array.isArray(all) && all.every(one => typeof one === 'string')) ? { line, by: by as string[], files: files as string[] } : null
  const { at, rule } = isDict(found.stood) ? found.stood : {}
  const stood = isPlain(at) ? { at, ...(rule === null || isPlain(rule) ? { rule } : {}) } : null
  const brought = (Array.isArray(found.brought) ? found.brought : []).filter((one): one is string => typeof one === 'string')
  return { book: bookIn(found.book), isOpen: found.isOpen === true, model: text(found.model), effort: text(found.effort), isResumed: found.isResumed === true, turn, sent: dicts(found.sent), ends: dicts(found.ends), mates: dicts(found.mates), shell, stood, process: text(found.process), brought }
}
const sharedIn = (raw: unknown): Shared =>
  ({ marks: dicts(isDict(raw) ? raw.marks : null), told: isDict(raw) && Number.isFinite(raw.told) ? raw.told as number : 0 })

export const kept = <T>(table: Readonly<Record<string, T>>, key: string, value: T): Record<string, T> => newest(table, key, value, KEPT)

async function read(path: string): Promise<unknown> {
  try {
    return JSON.parse(await readFile(path, 'utf8'))
  } catch {
    return undefined
  }
}

/** Whether a stopped hook left the lock at `path`. */
function isLeft(path: string): boolean {
  const found = statSync(path, { throwIfNoEntry: false })
  return !!found && Math.abs(Date.now() - found.mtimeMs) > STALE
}

/** Takes a left lock away. One hook at a time looks and removes, or a second one would remove the lock the first has made since. */
function free(lock: string): void {
  const turn = `${lock}.old`
  try {
    closeSync(openSync(turn, 'wx'))
  } catch {
    if (isLeft(turn)) rmSync(turn, { force: true })
    return
  }
  if (isLeft(lock)) rmSync(lock, { force: true })
  rmSync(turn, { force: true })
}

/** Runs `task` while no other hook runs one for `path`. A folder that can't be written to is no reason to wait. */
async function alone<T>(path: string, task: () => Promise<T>): Promise<T> {
  const lock = `${path}.lock`
  const until = Date.now() + WAIT
  let own: Stats | null = null
  while (Date.now() < until) {
    const made = await open(lock, 'wx').then(async file => file.stat().finally(() => file.close()), error => String(error.code))
    if (typeof made !== 'string') own = made
    if (made !== 'EEXIST') break
    if (isLeft(lock)) free(lock)
    else await sleep(PAUSE)
  }
  try {
    return await task()
  } finally {
    // One that took too long may have lost its lock to another.
    const now = statSync(lock, { throwIfNoEntry: false })
    if (own && now?.ino === own.ino && now.mtimeMs === own.mtimeMs) rmSync(lock, { force: true })
  }
}

/** Changes the file at `path` from what stands there now, and says whether it could. A write that fails loses the change alone: no answer
 *  hangs on it. */
async function update<T>(path: string, shape: (raw: unknown) => T, change: (was: T) => T): Promise<{ now: T; isKept: boolean }> {
  await mkdir(dirname(path), { recursive: true, mode: 0o700 }).catch(() => {})
  return alone(path, async () => {
    const was = shape(await read(path))
    const now = change(was)
    if (now === was) return { now, isKept: true }
    const part = `${path}.${process.pid}.tmp`
    const isKept = await writeFile(part, JSON.stringify(now), { mode: 0o600 }).then(() => rename(part, path)).then(() => true, () => unlink(part).then(() => false, () => false))
    return { now, isKept }
  })
}

/** What lies in a folder, each with the time it was written. */
async function filesIn(folder: string): Promise<{ path: string; at: number }[]> {
  const names: string[] = await readdir(folder).catch(() => [])
  const all = await Promise.all(names.map(name => join(folder, name)).map(async path => ({ path, at: await stat(path).then(({ mtimeMs }) => mtimeMs, () => NaN) })))
  return all.filter(({ at }) => !Number.isNaN(at))
}

/** The files of one session. */
export class Store {
  private readonly folder: string
  private readonly session: string | null
  private readonly shared: string
  isKept = true // whether every change so far could be written

  constructor(data: string, sessionId: unknown) {
    this.folder = join(data, 'sessions')
    this.session = typeof sessionId === 'string' && /^[\w-]{1,100}$/.test(sessionId) ? join(this.folder, `${sessionId}.json`) : null
    this.shared = join(data, 'health.json')
  }

  async load(): Promise<Session> {
    return sessionIn(this.session ? await read(this.session) : null)
  }
  async loadShared(): Promise<Shared> {
    return sharedIn(await read(this.shared))
  }
  async edit(change: (was: Session) => Session): Promise<Session> {
    return this.session ? this.change(this.session, sessionIn, change) : change(sessionIn(null))
  }
  async editShared(change: (was: Shared) => Shared): Promise<Shared> {
    return this.change(this.shared, sharedIn, change)
  }
  private async change<T>(path: string, shape: (raw: unknown) => T, change: (was: T) => T): Promise<T> {
    const { now, isKept } = await update(path, shape, change)
    this.isKept &&= isKept
    return now
  }

  /** Drops the files of sessions long over, and what a stopped hook left. */
  async sweep(now: number): Promise<void> {
    const beside = (await filesIn(dirname(this.shared))).filter(({ path }) => path.startsWith(`${this.shared}.`))
    await Promise.all([...await filesIn(this.folder), ...beside].map(async ({ path, at }) => {
      if (now - at > (path.endsWith('.json') ? DAYS * DAY : DAY)) await unlink(path).catch(() => {})
    }))
  }

  /** The record of the session that ran last in the Claude Code this one starts in. */
  async before(process: string): Promise<Session | null> {
    const paths = (await filesIn(this.folder)).filter(({ path }) => path.endsWith('.json') && path !== this.session).sort((a, b) => b.at - a.at).slice(0, NEWEST).map(({ path }) => path)
    return (await Promise.all(paths.map(async path => sessionIn(await read(path))))).find(one => one.process === process) ?? null
  }
}
