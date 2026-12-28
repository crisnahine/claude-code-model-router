// What the pane lists, and in what order: those at work, those that failed or were stopped until the person has seen them, then the ones that
// ended, the latest first. What a drawing has no room for stands in a group for the hour or the day it ended in. Nothing here draws.
import { counts, total } from './facts'
import type { Shown } from './facts'
import { endOf } from './ladder'
import type { Agent, Gone, Past, Route } from './ladder'
import { clock, stateOf } from './marks'

/** What the person did in the pane: the agent and the group they opened, and the failures they put away. */
export type Opened = { id: string | null; group?: string | null; seen?: string[] }

const HOUR = 3_600_000
const HOURS = 12 // for as long an hour has a group of its own, and an older one goes into its day's

/** The start of the hour, on the person's own clock. */
export const hourOf = (at: number): number => new Date(at).setMinutes(0, 0, 0)
const dayOf = (at: number): number => new Date(at).setHours(0, 0, 0, 0)

/** What tells that the person has seen how an agent ended. One that goes on after that and fails again is new. */
export const sightOf = ({ id, ms }: Agent): string => `${id} ${ms ?? '-'}`
export const isTrouble = ({ status }: Pick<Agent, 'status'>): boolean => ['failed', 'stopped'].includes(stateOf(status))

export type Sorted = { working: Agent[]; trouble: Agent[]; ended: Agent[] }
/** `working` has those that wait for a message too, after the ones at work. */
export function sortedOut(agents: readonly Agent[], seen: readonly string[] = []): Sorted {
  const latest = [...agents].reverse()
  const [works, waits] = ['working', 'waiting'].map(state => latest.filter(({ status }) => stateOf(status) === state)) as [Agent[], Agent[]]
  const over = latest.filter(agent => !works.includes(agent) && !waits.includes(agent)).sort((a, b) => (endOf(b) ?? 0) - (endOf(a) ?? 0))
  const isNew = (agent: Agent): boolean => isTrouble(agent) && !seen.includes(sightOf(agent))
  return { working: [...works, ...waits], trouble: over.filter(isNew), ended: over.filter(agent => !isNew(agent)) }
}
export const inOrder = (agents: readonly Agent[], seen?: readonly string[]): Agent[] => {
  const { working, trouble, ended } = sortedOut(agents, seen)
  return [...working, ...trouble, ...ended]
}

/** Agents that ended in one hour or on one day, from `from` to `to`. Neither is there where nobody knows when they ended. */
export type Group = { key: string; from?: number; to?: number; isDay?: true; count: number; states: ReturnType<typeof counts>; cost: string; agents: Agent[] }

type Span = Pick<Group, 'key' | 'from' | 'to' | 'isDay'>
/** The group for what ended at `at`: its hour, or its day where that is longer ago. */
function spanOf(at: number | undefined, now: number): Span {
  if (at === undefined) return { key: 'before' }
  const first = hourOf(now) - (HOURS - 1) * HOUR
  if (at >= first) return { key: `hour-${hourOf(at)}`, from: hourOf(at), to: hourOf(at) + HOUR }
  const from = dayOf(at)
  return { key: `day-${from}`, from, to: Math.min(first, new Date(from).setHours(24)), isDay: true }
}

/** The groups of what has no row of its own, the latest first: `ended`, whose rows are at hand, and `past`, which is only counted. `last` is when the
 *  last one that has a row ended, since what else ended in that hour did so before it. */
export function groupsOf(ended: readonly Agent[], past: readonly Past[], now: number, last = Infinity): Group[] {
  const groups = new Map<string, { span: Span; agents: Agent[]; past: Past[] }>()
  const groupAt = (at: number | undefined): { agents: Agent[]; past: Past[] } => {
    const span = spanOf(at, now)
    if (!groups.has(span.key)) groups.set(span.key, { span, agents: [], past: [] })
    return groups.get(span.key)!
  }
  for (const agent of ended) groupAt(endOf(agent)).agents.push(agent)
  for (const one of past) groupAt(one.at).past.push(one)
  return [...groups.values()].sort((a, b) => (b.span.from ?? 0) - (a.span.from ?? 0)).map(({ span, agents, past }) => ({
    ...span, ...(span.to !== undefined && last > span.from! && last < span.to ? { to: last } : {}), agents, states: counts(agents, past),
    count: agents.length + past.reduce((sum, { count }) => sum + count, 0), cost: total(agents, past),
  }))
}

/** A group's agents, the latest first, with those that the board only counts as far as their rows are kept. */
export function within({ key, agents }: Group, gone: readonly Gone[], now: number): Agent[] {
  const own = new Set(agents.map(({ id }) => id))
  const kept = gone.filter(({ row, past }) => !own.has(row.id) && spanOf(past.at, now).key === key).map(({ row }) => row)
  return [...agents, ...kept].sort((a, b) => (endOf(b) ?? 0) - (endOf(a) ?? 0))
}

/** Where the calls of those agents went, by call. */
export const goneRoutes = (gone: readonly Gone[]): Record<string, Route> => Object.fromEntries(gone.flatMap(({ row: { call }, route }) => (call && route ? [[call, route]] : [])))

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

/** When a group's agents ended, in words. */
export function whenOf({ from, to, isDay }: Pick<Group, 'from' | 'to' | 'isDay'>): string {
  if (from === undefined || to === undefined) return 'Earlier'
  if (!isDay) return `${clock(from)} to ${clock(to)}`
  const date = new Date(from)
  const day = `${date.getDate()} ${MONTHS[date.getMonth()]}`
  return to < new Date(from).setHours(24) ? `${day}, before ${clock(to)}` : day
}

export type Listing = Sorted & { groups: Group[] }
/** What the pane lists with room for `most` of those that are over: `ended` has the latest of them, and `groups` the rest. */
export function listOf({ board, seen, now }: Pick<Shown, 'board' | 'seen' | 'now'>, most: number): Listing {
  const { working, trouble, ended } = sortedOut(board?.agents ?? [], seen)
  const [shown, rest] = [ended.slice(0, most), ended.slice(most)]
  const at = now ?? board?.now ?? Math.max(0, ...ended.map(agent => endOf(agent) ?? 0), ...(board?.past ?? []).map(one => one.at ?? 0))
  return { working, trouble, ended: shown, groups: groupsOf(rest, board?.past ?? [], at, shown.length ? endOf(shown.at(-1)!) : undefined) }
}

const [FEW, LATEST] = [12, 8]
/** How many of those that are over a drawing lists that has no rows to count: all where they are few. */
export function mostOf({ board, seen }: Pick<Shown, 'board' | 'seen'>): number {
  const { length } = sortedOut(board?.agents ?? [], seen).ended
  return !board?.past?.length && length <= FEW ? length : LATEST
}
