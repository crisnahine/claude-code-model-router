// What outlives one hook: a file for each session and one that all sessions share, in the plugin's data folder. The hooks of one
// message run side by side, so each change is made on the file as it stands, one at a time.
import { mkdir, open, readdir, readFile, rename, stat, unlink, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { setTimeout as sleep } from 'node:timers/promises'
import { bookIn } from '../hooks/core/book'
import type { Book } from '../hooks/core/book'
import type { Marks } from '../hooks/core/records'
import { isDict, isPlain } from '../hooks/core/text'

const WAIT = 1_500 // how long a hook waits for its turn before it goes on without one
const STALE = 2_000 // a lock this old was left by a hook that was stopped
const PAUSE = 8
const KEPT = 100 // calls and agents kept for one session
const DAYS = 14 // how long a session's file is kept
const DAY = 86_400_000

/** An Agent call the router let start, as its result is judged. */
export type Sent = {
  asked: string | null // the family it was meant to run on
  was: string | null
  version: string | null // the exact model it runs, whose failure says nothing of its family
  given: { model?: unknown; effort?: unknown } // as Claude made the call
}
/** How an agent's last run ended. */
export type End = { at: number; ran: { model: string; effort: string | null; level: string | null } | null; answered: boolean }
export type Session = {
  book: Book
  isOpen: boolean // the person was told what a session's start says
  model: string | null // the main conversation's, from the last hook that named it
  effort: string | null
  turn: { prompt: string; effort: string } | null // the level a skill set, for the prompt it came with
  sent: Readonly<Record<string, Sent>> // by tool_use_id
  ends: Readonly<Record<string, End>> // by agent
}
export type Shared = { marks: Marks; told: number } // `told`: when a person was last told that the mod isn't running

const text = (value: unknown): string | null => (typeof value === 'string' && value ? value : null)
const dicts = (value: unknown): Record<string, any> => Object.fromEntries(Object.entries(isDict(value) ? value : {}).filter(([, one]) => isDict(one)))

function sessionIn(raw: unknown): Session {
  const found = isDict(raw) ? raw : {}
  const turn = isDict(found.turn) && isPlain(found.turn.prompt) && isPlain(found.turn.effort) ? { prompt: found.turn.prompt, effort: found.turn.effort } : null
  return { book: bookIn(found.book), isOpen: found.isOpen === true, model: text(found.model), effort: text(found.effort), turn, sent: dicts(found.sent), ends: dicts(found.ends) }
}
const sharedIn = (raw: unknown): Shared =>
  ({ marks: dicts(isDict(raw) ? raw.marks : null), told: isDict(raw) && Number.isFinite(raw.told) ? raw.told as number : 0 })

/** The table with one more entry, its newest `KEPT` alone. */
export const kept = <T>(table: Readonly<Record<string, T>>, key: string, value: T): Record<string, T> =>
  Object.fromEntries([...Object.entries(table).filter(([other]) => other !== key), [key, value] as const].slice(-KEPT))

async function read(path: string): Promise<unknown> {
  try {
    return JSON.parse(await readFile(path, 'utf8'))
  } catch {
    return undefined
  }
}

/** Runs `task` while no other hook runs one for `path`. A folder that can't be written to is no reason to wait. */
async function alone<T>(path: string, task: () => Promise<T>): Promise<T> {
  const lock = `${path}.lock`
  const until = Date.now() + WAIT
  let isHeld = false
  while (Date.now() < until) {
    const failed = await open(lock, 'wx').then(file => file.close().then(() => ''), error => String(error.code))
    isHeld = !failed
    if (failed !== 'EEXIST') break
    const made = await stat(lock).then(({ mtimeMs }) => mtimeMs, () => Date.now())
    if (Date.now() - made > STALE) await unlink(lock).catch(() => {})
    else await sleep(PAUSE)
  }
  try {
    return await task()
  } finally {
    if (isHeld) await unlink(lock).catch(() => {})
  }
}

/** Changes the file at `path` from what stands there now. A write that fails loses the change alone: no answer hangs on it. */
async function update<T>(path: string, shape: (raw: unknown) => T, change: (was: T) => T): Promise<T> {
  await mkdir(dirname(path), { recursive: true, mode: 0o700 }).catch(() => {})
  return alone(path, async () => {
    const was = shape(await read(path))
    const now = change(was)
    if (now === was) return now
    const part = `${path}.${process.pid}.tmp`
    await writeFile(part, JSON.stringify(now), { mode: 0o600 }).then(() => rename(part, path)).catch(() => unlink(part).catch(() => {}))
    return now
  })
}

/** The files of one session. */
export class Store {
  private readonly folder: string
  private readonly session: string | null
  private readonly shared: string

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
    return this.session ? update(this.session, sessionIn, change) : change(sessionIn(null))
  }
  async editShared(change: (was: Shared) => Shared): Promise<Shared> {
    return update(this.shared, sharedIn, change)
  }

  /** Drops the files of sessions long over, and what a stopped hook left. */
  async sweep(now: number): Promise<void> {
    const names: string[] = await readdir(this.folder).catch(() => [])
    await Promise.all(names.map(async name => {
      const path = join(this.folder, name)
      const made = await stat(path).then(({ mtimeMs }) => mtimeMs, () => now)
      if (now - made > (name.endsWith('.json') ? DAYS * DAY : DAY)) await unlink(path).catch(() => {})
    }))
  }
}
