// The session over time: how many agents of each model worked at each moment, in as many columns as a drawing has. Nothing here draws.
import { clock } from '../marks'
import type { Run, Scene } from './scene'

/** `counts` go as the scene's models do, at the moment of the column when the most agents worked. Null stands for a pause that is folded away. */
export type Column = { counts: number[]; mark?: 'failed' | 'stopped'; isSeen?: true } | null
/** `most`: the most agents at once. `missing`: how many have no place in it, since when they ran isn't on record or is too long ago. `isLive`: the last column is
 *  now, and else the last end. `pauses` have the column that stands for each, and `works` those at work now. */
export type Tide = { columns: Column[]; from: number; to: number; most: number; missing: number; isLive: boolean; pauses: { at: number; ms: number }[]; works: number[] }

type Span = { at: number; from: number; to: number }
type Stretch = { from: number; to: number }

const [MINUTE, HOUR, DAY] = [60_000, 3_600_000, 86_400_000]
const [SHORTEST, LONGEST] = [5 * MINUTE, 3 * HOUR] // no pause below the first is folded, and each past the second
const PART = 4 // between them one is that takes more than this part of the time in which agents worked
const [FINEST, GROWTH] = [100, 1.08] // the time that a column stands for goes up in steps, so that the curve stays as it is while time goes on

/** The stretches in which a run worked: without what it was idle, and up to now where it still works. */
function spansOf({ at, state, started, ended, rests = [] }: Run, now: number): Span[] {
  if (ended === undefined && state !== 'working') return [] // nobody knows when it ended
  const end = Math.max(started + 1, ended ?? now)
  const starts = [started, ...rests.map(([, to]) => to)]
  return starts.map((from, n) => ({ at, from, to: Math.max(from + 1, rests[n]?.[0] ?? end) }))
}

/** The time in which agents worked, parted where nothing ran for so long that it would take the room of the rest. */
function stretchesOf(spans: readonly Span[]): Stretch[] {
  const busy: Stretch[] = []
  for (const { from, to } of [...spans].sort((a, b) => a.from - b.from)) {
    const last = busy.at(-1)
    if (last && from <= last.to) last.to = Math.max(last.to, to)
    else busy.push({ from, to })
  }
  const worked = busy.reduce((sum, { from, to }) => sum + to - from, 0)
  return busy.reduce<Stretch[]>((all, one) => {
    const last = all.at(-1)
    const pause = last ? one.from - last.to : 0
    if (!last || pause > LONGEST || (pause > SHORTEST && pause > worked / PART)) all.push({ ...one })
    else last.to = one.to
    return all
  }, [])
}

/** Which column a moment has. Each column begins at a whole number of steps, so a moment keeps its place in the curve. */
function placed(stretches: readonly Stretch[], step: number): { size: number; firsts: number[] } {
  const firsts: number[] = []
  let size = 0
  for (const { from, to } of stretches) {
    if (firsts.length) size++
    firsts.push(size)
    size += Math.floor((to - 1) / step) - Math.floor(from / step) + 1
  }
  return { size, firsts }
}

export function tideOf({ models, runs, now }: Pick<Scene, 'models' | 'runs' | 'now'>, width: number): Tide {
  const isLive = runs.some(({ state, ended }) => state === 'working' && ended === undefined)
  const room = Math.max(1, width - (isLive ? 1 : 0))
  let stretches = stretchesOf(runs.flatMap(run => spansOf(run, now)))
  while (stretches.length > 1 && stretches.length * 2 > room) stretches = stretches.slice(1)
  const none = (): number[] => models.map(() => 0)
  const works = none()
  for (const { at, state, ended } of runs) if (state === 'working' && ended === undefined) works[at]!++
  const all = models.reduce((sum, { count }) => sum + count, 0)
  if (!stretches.length) return { columns: [], from: 0, to: 0, most: 0, missing: all, isLive, pauses: [], works }
  const [from, to] = [stretches[0]!.from, stretches.at(-1)!.to]
  const drawn = runs.map(run => ({ run, spans: spansOf(run, now).filter(span => span.to > from) })).filter(({ spans }) => spans.length)

  const time = stretches.reduce((sum, one) => sum + one.to - one.from, 0)
  let power = Math.max(0, Math.floor(Math.log(time / room / FINEST) / Math.log(GROWTH)) - 1)
  while (placed(stretches, Math.round(FINEST * GROWTH ** power)).size > room) power++
  const step = Math.round(FINEST * GROWTH ** power)
  const { size, firsts } = placed(stretches, step)
  const columnAt = (moment: number): number => {
    const n = Math.max(0, stretches.filter(one => one.from <= moment).length - 1)
    return firsts[n]! + Math.floor(Math.min(moment, stretches[n]!.to - 1) / step) - Math.floor(stretches[n]!.from / step)
  }
  const columns = Array.from({ length: size }, (): Column => ({ counts: none() }))
  for (const first of firsts.slice(1)) columns[first - 1] = null

  const turns = drawn.flatMap(({ spans }) => spans.flatMap(span => [{ when: Math.max(from, span.from), at: span.at, by: 1 }, { when: span.to, at: span.at, by: -1 }])).sort((a, b) => a.when - b.when)
  const [counts, tops] = [none(), columns.map(() => 0)]
  let sum = 0
  for (const [n, { when, at, by }] of turns.entries()) {
    counts[at]! += by
    sum += by
    const next = turns[n + 1]?.when ?? when
    if (next === when || !sum) continue
    for (let column = columnAt(when); column <= columnAt(next - 1); column++) {
      const one = columns[column]
      if (one && sum > tops[column]!) [one.counts, tops[column]] = [[...counts], sum]
    }
  }
  for (const { run: { state, ended, isSeen } } of drawn) {
    if (ended === undefined || (state !== 'failed' && state !== 'stopped')) continue
    const place = columnAt(ended - 1)
    const one = columns[place]
    const weight = (mark?: string, seen?: true): number => (mark ? (seen ? 0 : 2) + (mark === 'failed' ? 2 : 1) : 0)
    if (one && weight(state, isSeen) > weight(one.mark, one.isSeen)) columns[place] = { counts: one.counts, mark: state, ...(isSeen ? { isSeen } : {}) }
  }
  if (isLive) columns.push({ counts: [...works] })
  const pauses = firsts.slice(1).map((first, n) => ({ at: first - 1, ms: stretches[n + 1]!.from - stretches[n]!.to }))
  return { columns, from, to, most: Math.max(...tops, works.reduce((all, one) => all + one, 0)), missing: Math.max(0, all - drawn.length), isLive, pauses, works }
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const isSameDay = (a: number, b: number): boolean => new Date(a).toDateString() === new Date(b).toDateString()
const dated = (at: number): string => `${new Date(at).getDate()} ${MONTHS[new Date(at).getMonth()]} ${clock(at)}`

/** Where the curve begins and ends, on the person's own clock. A time stays right in a pane that isn't drawn again. */
export function endsOf({ from, to, isLive }: Tide): [first: string, last: string] {
  const isOneDay = isSameDay(from, to)
  return [isOneDay ? clock(from) : dated(from), isLive ? 'now' : isOneDay ? clock(to) : dated(to)]
}

/** A length of time in one or two short words. */
export function longOf(ms: number): string {
  if (ms < 2 * MINUTE) return `${Math.max(1, Math.round(ms / 1000))}s`
  if (ms < 2 * HOUR) return `${Math.round(ms / MINUTE)}m`
  if (ms < 2 * DAY) return `${Math.round(ms / HOUR)}h`
  return `${Math.round(ms / DAY)} days`
}
