// What earlier runs showed: which models failed or ran as another, and the runs a redo climbs from. Nothing here writes: each
// function gives the record as it stands after.
import { isEffort, parseLevel } from './levels'
import type { Health } from './setup'
import { isPlain, plain } from './text'
import type { Earlier } from './types'

const DAY = 86_400_000 // an outage
const REDO = 30 * 60_000 // a marked redo climbs from a run no older than this
const KEPT = 40 // runs kept for a redo
const OUT = 200 // agents followed at once, of which Claude Code runs 64 unless the person allows more
// Text the API or Claude Code puts in an error that points at the model itself.
const MODEL_ERROR = /\b(?:not_found_error|model_not_found|claude_code_version_too_old)\b/
const UNKNOWN_AGENT = 'not found. Available agents:'

/** What runs showed about one model, by its family's name. */
export type Mark = {
  fails?: number
  error?: string
  until?: number // routed around until then
  why?: string
  ranAs?: string | null
  substituted?: number
}
export type Marks = Readonly<Record<string, Mark>>

const outAt = (mark: Mark | undefined, now: number): boolean => (mark?.until ?? 0) > now

export const healthOf = (marks: Marks, now: number): Health => ({ healthy: name => !outAt(marks[name], now), ranAs: name => marks[name]?.ranAs ?? null })

/** The record with each outage at most a day long, which a clock moved back would stretch. */
export const settled = (marks: Marks, now: number): Marks => Object.fromEntries(Object.entries(marks).map(([name, mark]) =>
  [name, (mark.until ?? 0) > now + DAY ? { ...mark, until: now + DAY } : mark]))

export const whyOut = (marks: Marks, name: string, now: number): string | null =>
  (outAt(marks[name], now) ? marks[name]!.why ?? 'calls failed with a model error' : null)

/** Parallel failures of one outage must not stretch it or change its cause. */
const around = (mark: Mark, why: string, now: number): Mark => (outAt(mark, now) ? mark : { ...mark, until: now + DAY, why })

export const isModelError = (error: string): boolean => !error.includes(UNKNOWN_AGENT) && MODEL_ERROR.test(error)

/** A call failed in a way that points at the model itself: the second time it is routed around, and after an outage one more is enough. */
export function failed(marks: Marks, name: string, error: string, now: number): Marks {
  // The rest of an error is display text, which can quote a model ID a repository's settings chose.
  const cause = MODEL_ERROR.exec(error)?.[0] ?? 'a model error'
  const fails = (marks[name]?.fails ?? 0) + 1
  const mark = { ...marks[name], fails, error: cause }
  return { ...marks, [name]: fails >= 2 ? around(mark, cause, now) : mark }
}

/** A call meant for `name` ran on `family`'s `ranAs`. `was` is the model it would have run on had the pick never arrived. */
export function ran(marks: Marks, name: string, ranAs: string, family: string, now: number, was: string | null = null): Marks {
  const shown = plain(ranAs)
  const mark = marks[name]
  if (family === name) {
    return mark?.ranAs === shown && !mark.fails && !mark.substituted && !mark.until ? marks : { ...marks, [name]: { ...mark, ranAs: shown, fails: 0, substituted: 0, until: 0 } }
  }
  if (family === was) return marks
  const substituted = (mark?.substituted ?? 0) + 1
  return { ...marks, [name]: substituted >= 2 ? around({ ...mark, substituted }, `ran as ${shown} instead`, now) : { ...mark, substituted } }
}

/** One agent the router sent out, from its start until it reports. */
export type Run = Earlier & { task: string | null } // what a marked redo finds it by
export type Runs = { readonly out: Readonly<Record<string, Run>>; readonly done: Readonly<Record<string, Earlier & { at: number }>> }
export const NO_RUNS: Runs = { out: {}, done: {} }

const newest = <T>(table: Readonly<Record<string, T>>, key: string, value: T, most: number): Record<string, T> =>
  Object.fromEntries([...Object.entries(table).filter(([other]) => other !== key), [key, value] as const].slice(-most))

export const started = (runs: Runs, agentId: string, run: Run): Runs => ({ ...runs, out: newest(runs.out, agentId, run, OUT) })

/** What the agent's last request carried, which is what its run ran at whatever was set on the call. */
export function requested(runs: Runs, agentId: string, at: Pick<Earlier, 'level' | 'model' | 'effort'>): Runs {
  const run = runs.out[agentId]
  // No effort sent: the model takes none, so only a stronger model is a step up from it.
  return run ? { ...runs, out: { ...runs.out, [agentId]: { ...run, ...at, noEffort: !isEffort(at.effort) } } } : runs
}

/** The agent stopped. A run that answered, on one model all through, is what a redo of its task climbs from. */
export function ended(runs: Runs, agentId: string, now: number, answered: boolean): Runs {
  const { [agentId]: run, ...out } = runs.out
  if (!run || !answered || !run.task || !parseLevel(run.level)) return { ...runs, out }
  const { level, model, effort, noEffort } = run
  return { out, done: newest(runs.done, run.task, { level, model, effort, ...(noEffort ? { noEffort } : {}), at: now }, KEPT) }
}

export function lastRun(runs: Runs, task: string | null, now: number): Earlier | null {
  const run = task === null ? undefined : runs.done[task]
  return run && now - run.at >= 0 && now - run.at < REDO ? run : null
}

/** The models a run switched between, in order, each said once; none for a run that stayed on one. */
export function switched(models: readonly unknown[]): string[] {
  const seen = [...new Set(models.filter(isPlain))]
  return seen.length > 1 ? seen : []
}
