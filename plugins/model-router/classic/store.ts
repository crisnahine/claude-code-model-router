// What outlives one hook: a file for each session and one that all sessions share, in the plugin's data folder. The hooks of one
// message run side by side, so each change is made on the file as it stands, one at a time.
import { closeSync, openSync, statSync, unlinkSync } from 'node:fs'
import type { Stats } from 'node:fs'
import { mkdir, open, readdir, readFile, rename, stat, unlink, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { setTimeout as sleep } from 'node:timers/promises'
import { bookIn } from '../hooks/core/book'
import type { Book } from '../hooks/core/book'
import type { Check } from '../hooks/core/checks'
import type { Meant } from '../hooks/core/claude'
import { newest } from '../hooks/core/records'
import type { Servers } from '../hooks/core/records'
import { dicts, isDict, isPlain } from '../hooks/core/text'
import type { ShellLine } from '../hooks/core/work'

const WAIT = 1_500 // how long a hook waits for its turn before it goes on without one
const STALE = 1_000 // a lock is held for milliseconds, so one this old was left by a hook that was stopped; less than WAIT, or no hook sees its age
const PAUSE = 8
const HELD = 500 // how long a file that Windows holds is asked for again; with it, all that is done under a lock still takes less than STALE
const KEPT = 100 // calls and agents kept for one session
const NEWEST = 20 // records of other sessions looked at
const DAYS = 14 // how long a session's file is kept
const DAY = 86_400_000

/** An Agent call the router let start, as its result is judged. */
export type Sent = Meant & {
  was: string | null
  given: { subagent_type?: unknown; name?: unknown; model?: unknown; effort?: unknown; description?: string } // as Claude made the call, with the agent's own name, and of its description a redo's mark alone
  cap?: string // the max_tier it went out under
  note?: string // what Claude reads beside the result
  isTold?: true // its brief has the principle
  takenBy?: string // the agent that has started and can be of this call
  agentId?: string // of a call in the background
  ranAs?: string // what that one said it would run on
}
/** Checks an agent left running in the background, by the id that names the output file, each with when it started. */
export type Away = Readonly<Record<string, { check: Check; at: number }>>
/** How an agent's last run ended. */
export type End = {
  at: number
  ran: { model: string; effort: string | null; level: string | null; isMoved?: true } | null
  answered: boolean
  isEmpty?: true // with no word of its own, which proves nothing of its model
  hasChanged?: true // that run or one before it changed the project's files
  isToldMoved?: true // Claude is told that it moved outside the limits
  stopped?: string // what Claude reads where the router stopped it for that
  names?: readonly string[] // the models its runs were on, that of the last one behind the others
  strayed?: string // what Claude reads where it ran outside them to its end
  by?: string // the one model, by its version, that every answer of that run came from
  sent?: Pick<Sent, 'asked' | 'cap'> // what its call went out with, where that was outside them
  away?: Away
}
/** A teammate, by the type it was started as. Claude Code lists it as running also while it waits for work. */
type Mate = { type: string; isWorking: boolean }
/** `other` where only a session's start has named the model: in plan mode `opusplan` and `haiku` run another than it says (measured on 2.1.358). */
export const OPUSPLAN = 'opusplan'
export type Session = {
  book: Book
  isOpen: boolean // the person was told what a session's start says
  isHookTold: boolean // the person was told of a hook of type `agent` that ran above max_tier
  model: string | null // the session's own, which the next prompt runs on
  other: string | null // another it may be on: that of a turn that hasn't ended, the one before a turn that nothing explains, or OPUSPLAN
  effort: string | null
  isResumed: boolean // it goes on in another Claude Code, where `model` may be another: nothing has named it there yet
  turn: { prompt: string; effort: string | null } | null // the prompt whose turn a skill or the person's word gave an effort, or may have: null where nothing tells which
  forks: boolean // a skill that runs in an agent of its own was called, and that agent hasn't started yet
  sent: Readonly<Record<string, Sent>> // by tool_use_id
  ends: Readonly<Record<string, End>> // by agent
  mates: Readonly<Record<string, Mate>> // by agent
  shell: ShellLine | null // the last line about files that agents' shells changed
  stood: { at: string; rule?: string | null } | null // the message the conversation ended with at the last prompt, and the mark of the guide that stood above it
  process: string | null // the Claude Code it runs in
  brought: readonly string[] // what Claude was told with that prompt, beside a guide
}
type Shared = { marks: Servers; told: number } // `told`: when a person was last told that the mod isn't running

const text = (value: unknown): string | null => (typeof value === 'string' && value ? value : null)

function sessionIn(raw: unknown): Session {
  const found = isDict(raw) ? raw : {}
  const turn = isDict(found.turn) && isPlain(found.turn.prompt) ? { prompt: found.turn.prompt, effort: text(found.turn.effort) } : null
  const { line, by, files } = isDict(found.shell) ? found.shell : {}
  const shell = typeof line === 'string' && [by, files].every(all => Array.isArray(all) && all.every(one => typeof one === 'string')) ? { line, by: by as string[], files: files as string[] } : null
  const { at, rule } = isDict(found.stood) ? found.stood : {}
  const stood = isPlain(at) ? { at, ...(rule === null || isPlain(rule) ? { rule } : {}) } : null
  const brought = (Array.isArray(found.brought) ? found.brought : []).filter((one): one is string => typeof one === 'string')
  return { book: bookIn(found.book), isOpen: found.isOpen === true, isHookTold: found.isHookTold === true, model: text(found.model), other: text(found.other), effort: text(found.effort), isResumed: found.isResumed === true, turn, forks: found.forks === true, sent: dicts(found.sent), ends: dicts(found.ends), mates: dicts(found.mates), shell, stood, process: text(found.process), brought }
}
const sharedIn = (raw: unknown): Shared =>
  ({ marks: dicts(isDict(raw) ? raw.marks : null), told: isDict(raw) && Number.isFinite(raw.told) ? raw.told as number : 0 })

export const kept = <T>(table: Readonly<Record<string, T>>, key: string, value: T): Record<string, T> => newest(table, key, value, KEPT)

const codeOf = (error: unknown): unknown => (error as { code?: unknown }).code
/** Whether Windows keeps a file from this hook for the moment, as it does while another hook reads the file that this one is to replace, a virus
 *  scanner looks at it, or a removed one is still being closed. Elsewhere EACCES says that a folder takes no file. */
const isHeld = (error: unknown): boolean => ['EPERM', 'EBUSY', ...(process.platform === 'win32' ? ['EACCES'] : [])].includes(String(codeOf(error)))

/** Runs `task` again until `until` while Windows holds its file. */
async function patiently<T>(task: () => Promise<T>, until = Date.now() + HELD): Promise<T> {
  for (;;) {
    try {
      return await task()
    } catch (error) {
      if (!isHeld(error) || Date.now() >= until) throw error
    }
    await sleep(PAUSE)
  }
}

/** What a file holds, undefined for one that is missing or broken. Throws for one that Windows keeps holding, whose text would be lost with a
 *  write over it. */
async function read(path: string, until?: number): Promise<unknown> {
  try {
    return JSON.parse(await patiently(() => readFile(path, 'utf8'), until))
  } catch (error) {
    if (isHeld(error)) throw error
    return undefined
  }
}
const readOr = (path: string): Promise<unknown> => read(path).catch(() => undefined)

function statOf(path: string): Stats | undefined {
  try {
    return statSync(path, { throwIfNoEntry: false })
  } catch {
    return undefined // a removed one that Windows hasn't closed
  }
}
function remove(path: string): void {
  try {
    unlinkSync(path)
  } catch {}
}

/** Whether a stopped hook left the lock at `path`. */
function isLeft(path: string): boolean {
  const found = statOf(path)
  return !!found && Math.abs(Date.now() - found.mtimeMs) > STALE
}

/** Takes a left lock away. One hook at a time looks and removes, or a second one would remove the lock the first has made since. */
function free(lock: string): void {
  const turn = `${lock}.old`
  try {
    closeSync(openSync(turn, 'wx'))
  } catch {
    if (isLeft(turn)) remove(turn)
    return
  }
  if (isLeft(lock)) remove(lock)
  remove(turn)
}

/** Makes the lock, or null where the wait for it is over or the folder takes no file. */
async function taken(lock: string): Promise<Stats | null> {
  const until = Date.now() + WAIT
  let refused = Infinity // since when Windows has given the name to nobody, as it does with each name in a folder that takes no file
  while (Date.now() < until) {
    const made = await open(lock, 'wx').then(async file => file.stat().finally(() => file.close()), (error: unknown) => ({ error }))
    if (!('error' in made)) return made
    const isThere = codeOf(made.error) === 'EEXIST'
    refused = isThere ? Infinity : Math.min(refused, Date.now())
    if (!isThere && (!isHeld(made.error) || Date.now() - refused >= HELD)) return null
    if (isThere && isLeft(lock)) free(lock)
    await sleep(PAUSE)
  }
  return null
}

/** Runs `task` while no other hook runs one for `path`. A folder that can't be written to is no reason to wait. */
async function alone<T>(path: string, task: () => Promise<T>): Promise<T> {
  const lock = `${path}.lock`
  const own = await taken(lock)
  try {
    return await task()
  } finally {
    await patiently(async () => {
      // One that took too long may have lost its lock to another.
      const now = statSync(lock, { throwIfNoEntry: false })
      if (own && now?.ino === own.ino && now.mtimeMs === own.mtimeMs) unlinkSync(lock)
    }).catch(() => {})
  }
}

/** Changes the file at `path` from what stands there now, and says whether it could. A write that fails loses the change alone. Only two answers hang
 *  on it: the Stop check then doesn't ask, and a session's first prompt tells the person that nothing is kept. */
async function update<T>(path: string, shape: (raw: unknown) => T, change: (was: T) => T): Promise<{ now: T; isKept: boolean }> {
  await mkdir(dirname(path), { recursive: true, mode: 0o700 }).catch(() => {})
  return alone(path, async () => {
    const until = Date.now() + HELD
    const { raw, isRead } = await read(path, until).then(raw => ({ raw, isRead: true }), () => ({ raw: undefined, isRead: false }))
    const was = shape(raw)
    const now = change(was)
    if (now === was || !isRead) return { now, isKept: isRead }
    const part = `${path}.${process.pid}.tmp`
    const isKept = await writeFile(part, JSON.stringify(now), { mode: 0o600 }).then(() => patiently(() => rename(part, path), until)).then(() => true, () => unlink(part).then(() => false, () => false))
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
  private readonly last = new Map<string, Promise<unknown>>() // a hook's changes of a file go one after another: hundreds at once would wait for its lock too long

  constructor(data: string, sessionId: unknown) {
    this.folder = join(data, 'sessions')
    this.session = typeof sessionId === 'string' && /^[\w-]{1,100}$/.test(sessionId) ? join(this.folder, `${sessionId}.json`) : null
    this.shared = join(data, 'health.json')
  }

  async load(): Promise<Session> {
    return sessionIn(this.session ? await readOr(this.session) : null)
  }
  async loadShared(): Promise<Shared> {
    return sharedIn(await readOr(this.shared))
  }
  async edit(change: (was: Session) => Session): Promise<Session> {
    return this.session ? this.change(this.session, sessionIn, change) : change(sessionIn(null))
  }
  async editShared(change: (was: Shared) => Shared): Promise<Shared> {
    return this.change(this.shared, sharedIn, change)
  }
  private async change<T>(path: string, shape: (raw: unknown) => T, change: (was: T) => T): Promise<T> {
    const turn = (this.last.get(path) ?? Promise.resolve()).then(() => update(path, shape, change))
    this.last.set(path, turn.catch(() => {}))
    const { now, isKept } = await turn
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
    return (await Promise.all(paths.map(async path => sessionIn(await readOr(path))))).find(one => one.process === process) ?? null
  }
}
