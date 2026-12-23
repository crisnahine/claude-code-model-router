// What outlives a session, in the plugin's own store: the model health record and each day's usage. Sessions write at the same time.
import type { EngineInterface } from 'claude-code'
import { NO_DAY } from '../core/usage'
import type { Day } from '../core/usage'
import type { Marks } from '../core/records'

const TRIES = 5
const DAYS = 180 // how long a day's usage is kept
const DAY = 86_400_000
const HEALTH = 'health'
const USAGE = 'usage:'

const dayOf = (at: number): string => new Date(at).toISOString().slice(0, 10)

// This session's writes, one at a time.
let writing: Promise<unknown> = Promise.resolve()

function change<T>($: EngineInterface, key: string, none: T, edit: (was: T) => T): Promise<T> {
  const done = writing.then(() => write($, key, none, edit))
  writing = done.catch(() => {})
  return done
}

/** Changes what stands under `key`, again from what another session wrote meanwhile. A write that fails loses the change: nothing a
 *  call waits on hangs on it. */
async function write<T>($: EngineInterface, key: string, none: T, edit: (was: T) => T): Promise<T> {
  let now = none
  for (let tries = 0; tries < TRIES; tries++) {
    try {
      const { value, version } = await $.store.get(key, { isVersioned: true })
      const was = (value ?? none) as T
      now = edit(was)
      if (now === was || (await $.store.set(key, now, { ifVersion: version })).isSet) return now
    } catch {
      return now
    }
  }
  return now
}

async function read<T>($: EngineInterface, key: string, none: T): Promise<T> {
  return ((await $.store.get(key).catch(() => undefined)) ?? none) as T
}

export async function marksIn($: EngineInterface): Promise<Marks> {
  return read<Marks>($, HEALTH, {})
}

export async function mark($: EngineInterface, edit: (marks: Marks) => Marks): Promise<Marks> {
  return change<Marks>($, HEALTH, {}, edit)
}

export async function count($: EngineInterface, now: number, edit: (day: Day) => Day): Promise<Day> {
  return change($, USAGE + dayOf(now), NO_DAY, edit)
}

/** The usage of the last `days` days, by day, oldest first. */
export async function usageOf($: EngineInterface, now: number, days: number): Promise<[string, Day][]> {
  const since = dayOf(now - (days - 1) * DAY)
  const keys = (await $.store.keys().catch(() => [])).filter(key => key.startsWith(USAGE) && key.slice(USAGE.length) >= since).sort()
  return Promise.all(keys.map(async key => [key.slice(USAGE.length), await read($, key, NO_DAY)] as [string, Day]))
}

/** Drops the days past what is kept. */
export async function sweep($: EngineInterface, now: number): Promise<void> {
  const oldest = USAGE + dayOf(now - DAYS * DAY)
  for (const key of await $.store.keys().catch(() => [])) if (key.startsWith(USAGE) && key < oldest) await $.store.delete(key).catch(() => {})
}
