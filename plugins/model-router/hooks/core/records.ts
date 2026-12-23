// What earlier runs showed: which models failed, what an alias really ran, and the runs a redo climbs from. Nothing here writes: each
// function gives the record as it stands after.
import { older, version } from './ids'
import { isEffort, parseLevel } from './levels'
import type { Health, Setup } from './setup'
import { isPlain, plain } from './text'
import type { Earlier } from './types'

const DAY = 86_400_000 // an outage, and how long a sign that an alias lags holds
const REDO = 30 * 60_000 // a marked redo climbs from a run no older than this
const KEPT = 40 // runs kept for a redo, and agents followed at once
// Text the API or Claude Code puts in an error that points at the model itself.
const MODEL_ERROR = /\b(?:not_found_error|model_not_found|claude_code_version_too_old)\b/
// A provider refusing a model ID the account hasn't enabled. An expired AWS token shows the same first words, so AWS counts only with
// Bedrock's model access answer.
const REFUSED = /\b(?:Google Cloud authentication failed\b|AWS authentication failed\b(?=[^]*?(?:enable th(?:is|e) model|specified model ID)))/
const UNKNOWN_AGENT = 'not found. Available agents:'

/** What runs showed about one model, by its name or its full ID. */
export type Mark = {
  fails?: number
  error?: string
  until?: number // routed around until then
  why?: string
  ranAs?: string | null
  substituted?: number
  alias?: { older: boolean; where: string; at: number } // whether its alias last ran an older model than it can
  behind?: Readonly<Record<string, number>> // where a run on its alias was on a version older than the newest, and when
}
export type Marks = Readonly<Record<string, Mark>>
/** What decides the model an alias runs, `where`, and that with the folder whose settings can hold a list, `listed`. */
export type Place = { where: string; listed: string }

const recent = (at: number | undefined, now: number, span = DAY): boolean => at !== undefined && now - at >= 0 && now - at <= span
const outAt = (mark: Mark | undefined, now: number): boolean => (mark?.until ?? 0) > now
const put = (marks: Marks, name: string, change: Partial<Mark>): Marks => ({ ...marks, [name]: { ...marks[name], ...change } })

export function healthOf(marks: Marks, now: number, { where, listed }: Place): Health {
  return {
    // A clock moved back would stretch the outage: it lasts at most a day from now.
    healthy: name => !outAt(marks[name], now),
    // That it runs an older one holds for a day, since the account can get the later one.
    ranOlder: name => {
      const seen = marks[name]?.alias
      return seen?.where === where && (!seen.older || recent(seen.at, now)) ? seen.older : null
    },
    ranBehind: name => recent(marks[name]?.behind?.[listed], now),
  }
}

/** The record with each outage at most a day long, which a clock moved back would stretch. */
export const settled = (marks: Marks, now: number): Marks => Object.fromEntries(Object.entries(marks).map(([name, mark]) =>
  [name, (mark.until ?? 0) > now + DAY ? { ...mark, until: now + DAY } : mark]))

export const whyOut = (marks: Marks, name: string, now: number): string | null =>
  (outAt(marks[name], now) ? marks[name]!.why ?? 'calls failed with a model error' : null)

/** Parallel failures of one outage must not stretch it or change its cause. */
const around = (mark: Mark, why: string, now: number): Mark => (outAt(mark, now) ? mark : { ...mark, until: now + DAY, why })

export const isModelError = (error: string): boolean => !error.includes(UNKNOWN_AGENT) && MODEL_ERROR.test(error)
/** A model error, or the provider refusing the request, as a full ID sent in place of an alias can be refused. */
export const isRefusal = (error: string): boolean => isModelError(error) || (!error.includes(UNKNOWN_AGENT) && REFUSED.test(error))

/** A call failed in a way that points at the model itself: the second time it is routed around; a full ID gets one strike, and
 *  after an outage one more is enough. */
export function failed(marks: Marks, name: string, error: string, now: number, isId = false): Marks {
  // The rest of an error is display text, which can quote a model ID a repository's settings chose.
  const cause = (MODEL_ERROR.exec(error) ?? REFUSED.exec(error))?.[0] ?? 'a model error'
  const fails = (marks[name]?.fails ?? 0) + 1
  const mark = { ...marks[name], fails, error: cause }
  return { ...marks, [name]: fails >= (isId ? 1 : 2) ? around(mark, cause, now) : mark }
}

/** A call meant for `name` ran on `family`'s `ranAs`. `was` is the model it would have run on had the pick never arrived. */
export function ran(marks: Marks, name: string, ranAs: string, family: string, now: number, was: string | null = null): Marks {
  const shown = plain(ranAs)
  if (family === name) return put(marks, name, { ranAs: shown, fails: 0, substituted: 0, until: 0 })
  if (family === was) return marks
  const substituted = (marks[name]?.substituted ?? 0) + 1
  const mark = { ...marks[name], substituted }
  return { ...marks, [name]: substituted >= 2 ? around(mark, `ran as ${shown} instead`, now) : mark }
}

/** What a run of `name`'s alias on `ranAs` shows. Where no table has the alias on an older model, that is whether it ran below the
 *  newest, as under a list that couldn't be read. Else, or on an unknown version, it is whether it ran an older model than the later
 *  one it may ask for. */
export function learned(marks: Marks, setup: Setup, name: string, ranAs: string, now: number, { where, listed }: Place): Marks {
  const { config: { olderAliases, newest }, options: { provider }, claudeCode, pins } = setup.input
  const [found, tabled] = [version(ranAs, name), !!olderAliases.get(provider ?? '')?.has(name)]
  if (!found.length || setup.parents().has(name)) return marks // the parent chose the model in the alias's place
  let next = marks
  if (!tabled && !pins.get(name)) {
    const behind = Object.fromEntries(Object.entries(marks[name]?.behind ?? {}).filter(([at, when]) => at !== listed && recent(when, now)))
    const isBehind = older(found, version(newest.get(name), name))
    if (isBehind !== recent(marks[name]?.behind?.[listed], now)) next = put(next, name, { behind: isBehind ? { ...behind, [listed]: now } : behind })
  }
  const later = setup.maybeLater().get(name)
  if ((!tabled && claudeCode.length) || !later || setup.lists.mapsOther(name, '')) return next
  const isOlder = older(found, version(later, name))
  return healthOf(next, now, { where, listed }).ranOlder(name) === isOlder ? next : put(next, name, { alias: { older: isOlder, where, at: now } })
}

/** One agent the router sent out, from its start until it reports. */
export type Run = Earlier & {
  agent: string
  task: string | null // what a marked redo finds it by
  asked: string | null // the family it was meant to run on
  sent: string | null // the full ID sent in place of the family's alias
  named: boolean // the caller or the agent named an exact model
  was: string | null
}
export type Runs = { readonly out: Readonly<Record<string, Run>>; readonly done: Readonly<Record<string, Earlier & { at: number }>> }
export const NO_RUNS: Runs = { out: {}, done: {} }

const newest = <T>(table: Readonly<Record<string, T>>, key: string, value: T): Record<string, T> =>
  Object.fromEntries([...Object.entries(table).filter(([other]) => other !== key), [key, value] as const].slice(-KEPT))

export const started = (runs: Runs, agentId: string, run: Run): Runs => ({ ...runs, out: newest(runs.out, agentId, run) })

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
  return { out, done: newest(runs.done, run.task, { level, model, effort, ...(noEffort ? { noEffort } : {}), at: now }) }
}

export function lastRun(runs: Runs, task: string | null, now: number): Earlier | null {
  const run = task === null ? undefined : runs.done[task]
  return run && recent(run.at, now, REDO - 1) ? run : null
}

/** The models a run switched between, in order, each said once; none for a run that stayed on one. */
export function switched(models: readonly unknown[]): string[] {
  const seen = [...new Set(models.filter(isPlain))]
  return seen.length > 1 ? seen : []
}
