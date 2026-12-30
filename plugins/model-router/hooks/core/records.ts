// What earlier runs showed: which models failed or ran as another, and the runs a redo climbs from. Nothing here writes: each
// function gives the record as it stands after.
import type { Meant } from './claude'
import { isSame, version } from './ids'
import { isEffort, parseLevel } from './levels'
import type { Health } from './setup'
import { isDict, isPlain, plain } from './text'
import type { Earlier } from './types'

const DAY = 86_400_000 // an outage
const REDO = 30 * 60_000 // a marked redo climbs from a run no older than this
const KEPT = 64 // runs kept for a redo within that time: as many as Claude Code runs at once
const SERVERS = 16 // servers a mark is kept for, those that changed last
const OUT = 200 // agents followed at once, of which Claude Code runs 64 unless the person allows more
// Text the API or Claude Code puts in an error that points at the model itself.
const MODEL_ERROR = /\b(?:not_found_error|model_not_found|claude_code_version_too_old)\b/
// What Amazon Bedrock says of a model that isn't enabled. Claude Code gives it the type of an expired login, which says nothing of the model.
const NO_ACCESS = /access to the model with the specified model id/i
const UNKNOWN_AGENT = 'not found. Available agents:'

/** What runs showed about one model, by its family's name. */
type Mark = {
  fails?: number
  until?: number // routed around until then
  why?: string
  ranAs?: string | null
  substituted?: number
  refusesEffort?: boolean // its server refused an effort in a message for it
}
export type Marks = Readonly<Record<string, Mark>>
/** The marks of each server, by the name `serverOf` gives it: a model that one server lacks can answer on another. */
export type Servers = Readonly<Record<string, Marks>>

export const marksAt = (all: Servers, server: string): Marks => (isDict(all[server]) ? all[server] : {})

/** The record with one server's marks changed, or `all` itself where nothing changes. An older release kept its marks by the model alone.
 *  Nobody can tell their server any more, so they go. */
export function markedAt(all: Servers, server: string, edit: (marks: Marks) => Marks): Servers {
  const was = marksAt(all, server)
  const now = edit(was)
  return now === was ? all : newest(Object.fromEntries(Object.entries(all).filter(([name]) => name.includes(':'))), server, now, SERVERS)
}

const outAt = (mark: Mark | undefined, now: number): boolean => (mark?.until ?? 0) > now

export const healthOf = (marks: Marks, now: number): Health => ({ healthy: name => !outAt(marks[name], now), ranAs: name => marks[name]?.ranAs ?? null })

/** The record as it counts now, without what isn't a mark. An outage lasts a day, so one that ends later than that was written while the clock
 *  was ahead, and counts as over: cut to a day at each read, it would move along with the clock. */
export const settled = (marks: Marks, now: number): Marks => Object.fromEntries(Object.entries(marks).filter(([, mark]) => isDict(mark))
  .map(([name, mark]) => [name, (mark.until ?? 0) > now + DAY ? { ...mark, until: 0 } : mark]))

/** What each kind of error in `MODEL_ERROR` means. */
const NOT_THERE = "it doesn't exist, or your account can't use it"
const MEANS: Readonly<Record<string, string>> = { not_found_error: NOT_THERE, model_not_found: NOT_THERE, claude_code_version_too_old: 'it needs a newer Claude Code' }

const inWords = (why: string): string => (Object.hasOwn(MEANS, why) ? `${MEANS[why]} (${why})` : why)
export const whyOut = (marks: Marks, name: string, now: number): string | null =>
  (outAt(marks[name], now) ? inWords(marks[name]!.why ?? 'calls failed with a model error') : null)

/** Parallel failures of one outage must not stretch it or change its cause. */
const around = (mark: Mark, why: string, now: number): Mark => (outAt(mark, now) ? mark : { ...mark, until: now + DAY, why })

export const isModelError = (error: string): boolean => !error.includes(UNKNOWN_AGENT) && (MODEL_ERROR.test(error) || NO_ACCESS.test(error))

// Claude Code's own words open it. The agent's report comes after them. It names no call where an agent of its own woke the agent.
const REPORT = /^\s*<task-notification>\s*<task-id>([^<]*)<\/task-id>(?:\s*<tool-use-id>([^<]*)<\/tool-use-id>)?(?:\s*<output-file>[^<]*<\/output-file>)?\s*<status>(\w+)<\/status>\s*<summary>([\s\S]*?)<\/summary>/

// In auto mode a report comes as a message of the agent's. What its review said stands above these words, and only there are lines indented.
const HANDED = /^\s*<agent-message from="([^"<>]+)">\n(?:[ \t].*\n)*\[Subagent hand-back\]/

/** `agent` is the agent's id, or in auto mode the name its call gave it. `call` is null where the report names none. */
type Report = { agent: string; call: string | null; isDone: boolean; error: string | null }
/** Whether a prompt is a report that an agent handed back in auto mode, not a word it sent on the way. */
export const isHandBack = (text: string): boolean => HANDED.test(text)

/** How a background agent ended, by the prompt that brings its report: whether it answered, and the error it failed on. The call itself
 *  answered as the agent started, before any request of it could show whether its model works. */
export function reported(text: string): Report | null {
  const [, handed] = HANDED.exec(text) ?? []
  if (handed) return { agent: handed, call: null, isDone: true, error: null }
  const [, agent, call = null, status, summary] = REPORT.exec(text) ?? []
  if (!agent || summary === undefined) return null
  // The task's description, which Claude wrote, stands before the error.
  return { agent, call, isDone: status === 'completed', error: status === 'failed' ? summary.slice(summary.lastIndexOf('" failed: ') + 1) : null }
}

/** The call that a report answers, of those whose agents went on in the background: `agentId` is there once a call said so. */
export function sentFor({ agent, call }: Report, sent: Iterable<readonly [string, { agentId?: string | undefined; name?: unknown }]>): string | null {
  return call ?? [...sent].find(([, { agentId, name }]) => agentId !== undefined && (agentId === agent || name === agent))?.[0] ?? null
}

/** A call failed in a way that points at the model itself: the second time it is routed around, and after an outage one more is enough. */
export function failed(marks: Marks, name: string, error: string, now: number): Marks {
  // The rest of an error is display text, which can quote a model ID a repository's settings chose.
  const cause = MODEL_ERROR.exec(error)?.[0] ?? 'this account has no access to it'
  const fails = (marks[name]?.fails ?? 0) + 1
  const mark = { ...marks[name], fails }
  return { ...marks, [name]: fails >= 2 ? around(mark, cause, now) : mark }
}

/** A call ran on `family`'s `ranAs`. `was` is the model it would have run on had the pick never arrived. */
export function ran(marks: Marks, { asked: name, version, isUnsure, was }: Meant & { was: string | null }, ranAs: string, family: string, now: number): Marks {
  if (!name || version) return marks // one exact version tells nothing of what the alias runs
  const shown = plain(ranAs)
  const mark = marks[name]
  if (family === name) {
    return mark?.ranAs === shown && !mark.fails && !mark.substituted && !mark.until ? marks : { ...marks, [name]: { ...mark, ranAs: shown, fails: 0, substituted: 0, until: 0 } }
  }
  if (family === was || isUnsure) return marks
  const substituted = (mark?.substituted ?? 0) + 1
  return { ...marks, [name]: substituted >= 2 ? around({ ...mark, substituted }, `ran as ${shown} instead`, now) : { ...mark, substituted } }
}

/** One agent the router sent out, from its start until it reports. */
type Run = Earlier & { task: string | null } // what a marked redo finds it by
export type Runs = { readonly out: Readonly<Record<string, Run>>; readonly done: Readonly<Record<string, Earlier & { at: number }>> }
export const NO_RUNS: Runs = { out: {}, done: {} }

/** The table with one more entry, its newest `most` alone. */
export const newest = <T>(table: Readonly<Record<string, T>>, key: string, value: T, most: number): Record<string, T> =>
  Object.fromEntries([...Object.entries(table).filter(([other]) => other !== key), [key, value] as const].slice(-most))

export const started = (runs: Runs, agentId: string, run: Run): Runs => ({ ...runs, out: newest(runs.out, agentId, run, OUT) })

/** The runs under way without `calls`, which started none. */
export const without = (runs: Runs, calls: readonly string[]): Runs => ({ ...runs, out: Object.fromEntries(Object.entries(runs.out).filter(([id]) => !calls.includes(id))) })

/** What the agent's last request carried, which is what its run ran at whatever was set on the call. */
export function requested(runs: Runs, agentId: string, at: Pick<Earlier, 'level' | 'model' | 'effort' | 'isMoved'>): Runs {
  const run = runs.out[agentId]
  // No effort sent: the model takes none, so only a stronger model is a step up from it.
  if (!run) return runs
  const { as = run.model, isMoved: _, ...rest } = run
  return { ...runs, out: { ...runs.out, [agentId]: { ...rest, ...at, noEffort: !isEffort(at.effort), ...(typeof as === 'string' && as !== at.model ? { as } : {}) } } }
}

/** The agent stopped. A run that answered, on one model all through, is what a redo of its task climbs from. Past `KEPT` the oldest goes, and one
 *  that was a redo itself only after every other: nothing but the record tells how far it had climbed. */
export function ended(runs: Runs, agentId: string, now: number, answered: boolean): Runs {
  const { [agentId]: run, ...out } = runs.out
  if (!run || !answered || !run.task || !parseLevel(run.level)) return { ...runs, out }
  const { level, model, as, isMoved, effort, noEffort, isRedo } = run
  const recent = Object.fromEntries(Object.entries(runs.done).filter(([, { at }]) => now - at < REDO))
  const done = Object.entries(newest(recent, run.task, { level, model, effort, ...(as === undefined ? {} : { as }), ...(isMoved ? { isMoved } : {}), ...(noEffort ? { noEffort } : {}), ...(isRedo ? { isRedo } : {}), at: now }, Infinity))
  const gone = done.slice(0, -1).sort(([, a], [, b]) => Number(!!a.isRedo) - Number(!!b.isRedo)).slice(0, Math.max(0, done.length - KEPT))
  return { out, done: Object.fromEntries(done.filter(entry => !gone.includes(entry))) }
}

export function lastRun(runs: Runs, task: string | null, now: number): Earlier | null {
  const run = task === null ? undefined : runs.done[task]
  return run && now - run.at >= 0 && now - run.at < REDO ? run : null
}

/** The models a run switched between, in order, each said once; none for a run that stayed on one. One model can have several names there: the
 *  provider's own, the plain one that answered to it, and an alias, which names no version. `family` tells whose a name is. */
export function switched(models: readonly unknown[], family: (model: string) => string | null): string[] {
  const seen: string[] = []
  for (const name of models.filter(isPlain)) {
    const at = seen.findIndex(was => isSame(was, name, family))
    if (at < 0) seen.push(name)
    else if (!version(seen[at], family(name) ?? '').length) seen[at] = name
  }
  return seen.length > 1 ? seen : []
}
