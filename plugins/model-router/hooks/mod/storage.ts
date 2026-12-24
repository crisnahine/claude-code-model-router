// What outlives a session, in the plugin's own store: the model health record and each day's usage. Sessions write at the same time.
import type { EngineInterface } from 'claude-code'
import { isDict } from '../core/text'
import { NO_AGENT, NO_DAY } from '../core/usage'
import type { Day } from '../core/usage'
import { markedAt } from '../core/records'
import type { Marks, Servers } from '../core/records'

const TRIES = 8
const PAUSE = 25 // ms at most before the second try, and as much more before each later one
const DAYS = 180 // how long a day's usage is kept
const HEALTH = 'health'
const USAGE = 'usage:'

/** The person's own date at `at`, or `back` days before it, as in 2026-03-29. */
export function dayOf(at: number, back = 0): string {
  const date = new Date(at)
  date.setDate(date.getDate() - back) // a day can have 23 or 25 hours
  return [date.getFullYear(), date.getMonth() + 1, date.getDate()].map(part => String(part).padStart(2, '0')).join('-')
}

const isLike = (value: unknown, one: unknown): boolean => value !== null && typeof value === typeof one && Array.isArray(value) === Array.isArray(one)
/** What a key holds, with what `none` has for each part that is missing or damaged. */
const kept = <T extends object>(value: unknown, none: T): T =>
  (isDict(value) ? { ...value, ...Object.fromEntries(Object.entries(none).map(([key, one]) => [key, isLike(value[key], one) ? value[key] : one])) } as T : none)

/** A day whose rows of agents are whole: a damaged one, as an edit by hand can leave, loses what is wrong in it, or goes. */
const whole = (day: Day): Day => ({ ...day, agents: Object.fromEntries(Object.entries(day.agents).flatMap(([name, row]) => (isDict(row) ? [[name, kept(row, NO_AGENT)]] : []))) })

type Batch = { edits: ((was: any) => any)[]; run: () => Promise<void>; done: Promise<void> }
// This session's writes, one at a time. The changes to one key that come while another write runs go out as one.
let writing: Promise<void> = Promise.resolve()
const waiting = new Map<string, Batch>()

function change<T extends object>($: EngineInterface, key: string, none: T, edit: (was: T) => T): Promise<void> {
  const last = waiting.get(key)
  const edits = last?.edits ?? []
  edits.push(edit)
  const run = () => write($, key, none, was => edits.reduce((now, one) => one(now), was))
  if (last) {
    last.run = run // with the latest event's time, of which most is left
    return last.done
  }
  const batch: Batch = { edits, run, done: writing.then(() => {
    waiting.delete(key)
    return batch.run()
  }) }
  waiting.set(key, batch)
  return writing = batch.done
}

/** Changes what stands under `key`, again from what another session wrote meanwhile. A write that fails loses the change: nothing a
 *  call waits on hangs on it. Never throws. */
async function write<T extends object>($: EngineInterface, key: string, none: T, edit: (was: T) => T): Promise<void> {
  for (let tries = 1; tries <= TRIES; tries++) {
    try {
      const { value, version } = await $.store.get(key, { isVersioned: true })
      const was = kept(value, none)
      const now = edit(was)
      if (now === was || (await $.store.set(key, now, { ifVersion: version })).isSet) return
    } catch {} // another session can hold the store's lock too long
    // Sessions that wait equally long would meet again.
    if (tries < TRIES) await $.clock.sleep(Math.random() * PAUSE * tries).catch(() => {})
  }
}

/** Resolves once what waits to be written is written. */
export async function written(): Promise<void> {
  for (let last; last !== writing;) await (last = writing)
}

async function read<T extends object>($: EngineInterface, key: string, none: T): Promise<T> {
  return kept(await $.store.get(key).catch(() => undefined), none)
}

/** What runs showed of the models, on each server. */
export async function marksIn($: EngineInterface): Promise<Servers> {
  return read<Servers>($, HEALTH, {})
}

export async function mark($: EngineInterface, server: string, edit: (marks: Marks) => Marks): Promise<void> {
  return change<Servers>($, HEALTH, {}, all => markedAt(all, server, edit))
}

export async function clearMarks($: EngineInterface): Promise<void> {
  return change<Servers>($, HEALTH, {}, () => ({}))
}

export async function count($: EngineInterface, now: number, edit: (day: Day) => Day): Promise<void> {
  return change($, USAGE + dayOf(now), NO_DAY, day => edit(whole(day)))
}

/** The usage of the last `days` days, by day, oldest first. */
export async function usageOf($: EngineInterface, now: number, days: number): Promise<[string, Day][]> {
  const since = dayOf(now, days - 1)
  const keys = (await $.store.keys().catch(() => [])).filter(key => key.startsWith(USAGE) && key.slice(USAGE.length) >= since).sort()
  return Promise.all(keys.map(async key => [key.slice(USAGE.length), whole(await read($, key, NO_DAY))] as [string, Day]))
}

/** Drops the days past what is kept. */
export async function sweep($: EngineInterface, now: number): Promise<void> {
  const oldest = USAGE + dayOf(now, DAYS)
  for (const key of await $.store.keys().catch(() => [])) if (key.startsWith(USAGE) && key < oldest) await $.store.delete(key).catch(() => {})
}
