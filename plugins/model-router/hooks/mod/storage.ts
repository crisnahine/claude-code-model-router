// What outlives a session, in the plugin's own store: the model health record, each day's usage and which sessions have open work. Sessions write
// at the same time.
import type { EngineInterface } from 'claude-code'
import { isDict } from '../core/text'
import { NO_AGENT, NO_DAY } from '../core/usage'
import type { Day } from '../core/usage'
import { markedAt, newest } from '../core/records'
import type { Marks, Servers } from '../core/records'
import { stayIn } from '../core/conversation'
import type { Stay } from '../core/conversation'

const TRIES = 8
const PAUSE = 25 // ms at most before the second try, and as much more before each later one
export const KEPT_DAYS = 180 // how long a day's usage and a session's open work are kept
const SESSIONS = 50 // with open work, and as many whose conversation was moved
const HEALTH = 'health'
const USAGE = 'usage:'
const OPEN = 'open'
const MOVED = 'moved'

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

/** `row` with nothing but numbers in its tables of counts. */
const counted = <T extends object>(row: T, ...tables: (keyof T)[]): T =>
  ({ ...row, ...Object.fromEntries(tables.map(name => [name, Object.fromEntries(Object.entries(row[name] as object).filter(([, count]) => typeof count === 'number'))])) })
/** What a row lacks. One from before a sum said which part was worked out at another model's rates counts as all of that, where a part was. */
const guessedOf = ({ usd }: Partial<typeof NO_AGENT>, isUnpriced: boolean): typeof NO_AGENT => ({ ...NO_AGENT, guessed: isUnpriced && typeof usd === 'number' ? usd : 0 })
/** A day whose rows of agents are whole: a damaged one, as an edit by hand can leave, loses what is wrong in it, or goes. */
const whole = (day: Day): Day => counted({ ...day, agents: Object.fromEntries(Object.entries(day.agents).flatMap(([name, row]) =>
  (isDict(row) ? [[name, counted(kept(row, guessedOf(row, day.noPrice.includes(name))), 'levels', 'efforts', 'ranOn')]] : []))) }, 'runs', 'tokens', 'redos', 'main', 'mainTokens', 'sorts', 'sortTokens')

let underWay = 0 // writes, before which Claude Code answers no read of the store
let refused: string | null = null // why the last write failed, where that wasn't since other sessions were writing

const BUSY = 'the store is already being held by other sessions'
/** Whether a write failed for other sessions' writes alone: Claude Code gives up on the store's lock after about 0.7 seconds. */
const isBusy = (error: unknown): boolean => /already being held/.test(String(error))

/** Runs what writes to the store, and says whether it is kept there. A store that can't be written takes most of a second to say so. Never throws. */
export async function saves(run: () => Promise<unknown>): Promise<boolean> {
  underWay++
  const failure = await run().then(() => null, (error: unknown) => ({ error }))
  underWay--
  refused = failure && !isBusy(failure.error) ? wordsOf(failure.error) : null
  return !failure
}

type Batch = { edits: ((was: any) => any)[]; run: () => Promise<boolean>; done: Promise<boolean> }
// This session's writes, one at a time. The changes to one key that come while another write runs go out as one.
let writing: Promise<unknown> = Promise.resolve()
const waiting = new Map<string, Batch>()

/** Changes what stands under `key`, and says whether that is kept. */
function change<T extends object>($: EngineInterface, key: string, none: T, edit: (was: T) => T): Promise<boolean> {
  const last = waiting.get(key)
  const edits = last?.edits ?? []
  edits.push(edit)
  const run = () => saves(() => write($, key, none, was => edits.reduce((now, one) => one(now), was)))
  if (last) {
    last.run = run // with the latest event's time, of which most is left
    return last.done
  }
  const batch: Batch = { edits, run, done: writing.then(() => {
    waiting.delete(key)
    return batch.run()
  }) }
  waiting.set(key, batch)
  writing = batch.done
  return batch.done
}

/** Writes a change, again on what another session wrote meanwhile or once it lets go of the store's lock. After any other error it isn't tried again. */
async function write<T extends object>($: EngineInterface, key: string, none: T, edit: (was: T) => T): Promise<void> {
  for (let tries = 1; tries <= TRIES; tries++) {
    try {
      const { value, version } = await $.store.get(key, { isVersioned: true })
      const was = kept(value, none)
      const now = edit(was)
      if (now === was || (await $.store.set(key, now, { ifVersion: version })).isSet) return
    } catch (error) {
      if (!isBusy(error)) throw error
    }
    await $.clock.sleep(Math.random() * PAUSE * tries) // sessions that wait equally long would meet again
  }
  throw new Error(BUSY)
}

/** Resolves once what waits to be written is written, or the store fails. */
export async function written(): Promise<void> {
  for (let last; last !== writing && refused === null;) await (last = writing)
}

async function read<T extends object>($: EngineInterface, key: string, none: T): Promise<T> {
  return kept(await $.store.get(key).catch(() => undefined), none)
}

let stored: Servers | undefined // the health record as the store last had it
let ahead: Servers | undefined // the same with changes of this session's that the store doesn't have yet
let unsaved: ((all: Servers) => Servers)[] = [] // those it refused, which go out with the next

/** What runs showed of the models, on each server. */
export async function marksIn($: EngineInterface): Promise<Servers> {
  if (!ahead && !(underWay && stored)) stored = await read<Servers>($, HEALTH, {})
  return ahead ?? stored!
}

/** Changes the marks: for this session's next call at once, and in the store in its own time. */
export async function mark($: EngineInterface, server: string, edit: (marks: Marks) => Marks): Promise<void> {
  const marked = (all: Servers): Servers => markedAt(all, server, edit)
  const now = ahead = marked(ahead ?? stored ?? {})
  const edits = [...unsaved, marked]
  unsaved = []
  if (!await change<Servers>($, HEALTH, {}, all => edits.reduce((was, one) => one(was), all))) unsaved.push(...edits)
  else if (ahead === now && !unsaved.length) [stored, ahead] = [now, undefined]
}

/** Clears the marks, and says whether they are gone. */
export async function clearMarks($: EngineInterface): Promise<boolean> {
  const isKept = await change<Servers>($, HEALTH, {}, all => (Object.keys(all).length ? {} : all))
  if (isKept) [stored, ahead, unsaved] = [{}, undefined, []]
  return isKept
}

export async function count($: EngineInterface, now: number, edit: (day: Day) => Day): Promise<void> {
  await change($, USAGE + dayOf(now), NO_DAY, day => edit(whole(day)))
}

/** The usage of the last `days` days, by day, oldest first. Throws where the store can't be read. */
export async function usageOf($: EngineInterface, now: number, days: number): Promise<[string, Day][]> {
  const since = dayOf(now, days - 1)
  const keys = (await $.store.keys()).filter(key => key.startsWith(USAGE) && key.slice(USAGE.length) >= since).sort()
  return Promise.all(keys.map(async key => [key.slice(USAGE.length), whole(kept(await $.store.get(key), NO_DAY))] as [string, Day]))
}

/** An error in its own words. */
export const wordsOf = (error: unknown): string => String(error instanceof Error ? error.message : error)
/** Why nothing can be read from the store, as Claude Code says it, or null where it can. */
export async function whyUnread($: EngineInterface): Promise<string | null> {
  return $.store.get(HEALTH).then(() => null, wordsOf)
}

type Open = Readonly<Record<string, number>>
/** When an agent of the session changed code that waited for a check as the session was last heard of, else null. */
export async function openIn($: EngineInterface, id: string): Promise<number | null> {
  const at = (await read<Open>($, OPEN, {}))[id]
  return Number.isFinite(at) ? at! : null
}

/** Keeps that, or null once nothing waits. Claude Code stores the session's own record only as a turn ends, so a session killed before has it here
 *  alone. */
export async function keepOpen($: EngineInterface, id: string, at: number | null): Promise<void> {
  await change<Open>($, OPEN, {}, ({ [id]: _, ...others }) => (at === null ? others : newest(others, id, at, SESSIONS)))
}

/** Where the session's conversation was moved first, for one that was killed in that turn. */
export async function movedIn($: EngineInterface, id: string): Promise<Stay | undefined> {
  return stayIn((await read<Record<string, unknown>>($, MOVED, {}))[id]).stay
}

export async function keepMoved($: EngineInterface, id: string, stay: Stay): Promise<void> {
  await change<Readonly<Record<string, Stay>>>($, MOVED, {}, all => newest(all, id, stay, SESSIONS))
}

/** Why the store keeps nothing, as Claude Code says it, or null where it does. A write that changes nothing tells, since this session may have made none. */
export async function whyUnkept($: EngineInterface): Promise<string | null> {
  await change<Open>($, OPEN, {}, all => ({ ...all }))
  return refused
}

/** Drops the days past what is kept, and the sessions that had open work before those. */
export async function sweep($: EngineInterface, now: number): Promise<void> {
  await change<Open>($, OPEN, {}, all => {
    const left = Object.entries(all).filter(([, at]) => at >= now - KEPT_DAYS * 86_400_000)
    return left.length === Object.keys(all).length ? all : Object.fromEntries(left)
  })
  const oldest = USAGE + dayOf(now, KEPT_DAYS)
  for (const key of await $.store.keys().catch(() => [])) if (key.startsWith(USAGE) && key < oldest && !await saves(() => $.store.delete(key))) return
}
