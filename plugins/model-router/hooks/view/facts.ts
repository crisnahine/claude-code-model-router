// What the pane says, in words and numbers, for whichever surface draws it.
import { listed, toPerson, unmarked } from '../core/text'
import { sumOf } from '../core/usage'
import { costOf, endOf, isCostOpen, knownCost, modelOf, routeOf, sightOf } from './ladder'
import type { Agent, Board, Gone, Past, Routes } from './ladder'
import type { Line, Look } from './looks/look'
import { chip, clock, held, joined, lasted, modelName, short, size, stateColor, stateOf, urgent } from './marks'
import type { Manner, Part, State } from './marks'
import { effortPart, whyParts } from './parts'

/** What a press runs. `look` takes whether its button had no room for the name of the look. */
export type Acts = { route: (to: 'auto' | 'off') => Promise<unknown>; retry: () => Promise<unknown>; close: () => Promise<unknown>; unfold: (id: string) => Promise<unknown>; open: (group: string, isDesktop?: boolean) => Promise<unknown>; putAway: (sights: readonly string[]) => Promise<unknown>; look: (isUnnamed?: boolean) => Promise<unknown> }
/** `gone`: the agents with no row on the board, read where the person opened a group (`open`). `seen`: the failures they put away. */
export type Shown = { view?: Routes; board?: Board; gone?: readonly Gone[]; unfolded?: string | null; open?: string | null; seen?: readonly string[]; now: number; manner: Manner; look: Look; acts: Acts }

export const NO_AGENTS = 'No agent has started since this session was opened. When Claude starts one, it shows here with the model it runs on.'
const IS_OFF = 'Routing is off: the router leaves the model of each agent as it is.'
const NO_LIMITS = " Your limits don't hold until it is on again."
/** What the lowest pane says with no agent in it: one row, however narrow. */
export const nothingYet = (shown: Shown): string => (shown.board?.blocked ? '/model-router says why' : !isOff(shown) ? 'No agents yet' : shown.view?.cap || shown.view?.floor ? 'Routing is off, and so are your limits.' : 'Routing is off.')
export const ESTIMATES = "Costs are Claude Code's own estimates."

export const isOff = ({ board }: Shown): boolean => board?.routing === false

const SHOWN: readonly State[] = ['working', 'failed', 'stopped', 'waiting', 'done', 'ended']
/** How many agents stand in each state, those that may need the person first. */
export function counts(agents: readonly Agent[], past: readonly Past[] = []): { state: State; count: number }[] {
  const all = [...agents.map(({ status }) => ({ status, count: 1 })), ...past]
  return SHOWN.map(state => ({ state, count: all.reduce((sum, { status, count }) => sum + (stateOf(status) === state ? count : 0), 0) })).filter(({ count }) => count)
}

export function countPart(state: State, count: number, manner: Manner): Part[] {
  const color = stateColor(state)
  const text = held(`${count} ${state}`, manner)
  return [color ? urgent(text, color, manner) : { text, ...(state === 'working' ? { strong: true } : { dim: true }) }]
}

/** What all the agents cost so far. `isShort`: it is only the least it can be. */
export function wholeOf(agents: readonly Agent[], past: readonly Past[] = []): { usd: number; isShort: boolean } {
  const usd = agents.reduce((sum, agent) => sum + knownCost(agent), 0) + past.reduce((sum, one) => sum + one.usd, 0)
  return { usd, isShort: agents.some(isCostOpen) || past.some(({ isOpen }) => isOpen) }
}

/** The same in words, or '' where nothing is known of it. */
export function total(agents: readonly Agent[], past: readonly Past[] = []): string {
  const { usd, isShort } = wholeOf(agents, past)
  return sumOf(usd, isShort)
}

/** How long an agent has worked, or did. */
export function timeOf({ status, started, ms }: Agent, now: number | undefined): string {
  if (ms !== undefined) return lasted(ms)
  return stateOf(status) === 'working' && started !== undefined && now !== undefined ? lasted(now - started) : ''
}

/** An agent as a line of a look's table. `isQuiet`: it needs nobody any more. */
export function lineOf(agent: Agent, { view, board, seen }: Shown): Line {
  const [model, state] = [modelOf(agent, routeOf(view, agent)), stateOf(agent.status)]
  return { name: agent.name, state, ...(model ? { model } : {}), time: timeOf(agent, board?.now), cost: costOf(agent), isQuiet: state === 'done' || !!seen?.includes(sightOf(agent)) }
}

/** What this session runs on, and the person's own limits. With routing off none holds: an app strikes them out, since without their words
 *  the button that turns it on would move away from under the pointer that turned it off. */
export function sessionParts(shown: Shown): Part[] {
  const { view, board, manner } = shown
  const { cap, floor } = !view || (isOff(shown) && manner !== 'app') ? {} : view
  const limit = (text: string, name?: string): Part[] => (name ? [{ text, dim: true as const }, ...chip(name, manner)].map(part => (isOff(shown) ? { ...part, struck: true as const } : part)) : [])
  const [model, effort, on] = [board?.model ?? view?.session?.model, view?.session?.effort, board?.on]
  return joined([
    model ? [{ text: 'This session: ', dim: true }, ...chip(model, manner), ...(effort ? [{ text: `, ${held(`${effort} effort`, manner)}`, dim: true as const }] : []),
      ...(on ? [{ text: ', this conversation: ', dim: true as const }, ...chip(on, manner)] : [])] : [],
    limit('limit ', cap), limit('minimum ', floor),
  ], manner)
}

/** What an agent runs on, why there, and at what effort. */
export function runsOf(agent: Agent, { view, manner }: Shown): [model: Part[], why: Part[], effort: Part[]] {
  const route = routeOf(view, agent)
  const model = modelOf(agent, route)
  return [model ? chip(model, manner) : [], whyParts(route, manner, model), effortPart(agent.effort ?? route?.effort, manner)]
}
export const runParts = (agent: Agent, shown: Shown): Part[] => joined(runsOf(agent, shown), shown.manner)

export const ALL = 'all' // unfolds every agent at once
export const isUnfolded = ({ id }: Agent, { unfolded }: Shown): boolean => unfolded === id || unfolded === ALL

/** What an unfolded agent adds. */
export function moreOf(agent: Agent, { view }: Shown): string[] {
  const reason = unmarked(toPerson(routeOf(view, agent)?.reason ?? ''))
  const end = agent.ms === undefined ? undefined : endOf(agent)
  const facts = [agent.type, end !== undefined && `ended at ${clock(end)}`, agent.runs && `${agent.runs} runs`, agent.tokens && `${short(agent.tokens)} tokens in use`].filter(Boolean).join(', ')
  return [agent.doing && `Now: ${agent.doing}`, reason && `${reason.charAt(0).toUpperCase()}${reason.slice(1).replace(/(?<!\.)\.+$/, '').replace(/(?<!…)$/, '.')}`, facts].filter(line => !!line) as string[]
}

/** The counts and the cost as far as `room` takes them: those that are done give way first, then the cost to each shorter one of `costs`, then all of it. */
export function fitted(states: ReturnType<typeof counts>, costs: readonly Part[][], manner: Manner, room: number, lead: Part[][] = []): Part[] {
  const open = states.filter(({ state }) => state !== 'done')
  const ways = ([[states, costs[0]!], ...costs.map(cost => [open, cost] as const), [open.length ? open : states, []]] as const)
    .map(([some, sum]) => joined([...lead, ...some.map(({ state, count }) => countPart(state, count, manner)), sum], manner))
  return ways.find(parts => size(parts) <= room) ?? ways.at(-1)!
}

/** Whether the routing is on, or that no agent can start. */
export const leadOf = ({ routing, blocked }: Board, manner: Manner): Part => (routing === false ? urgent('routing off', 'warning', manner)
  : blocked ? urgent('no agent can start', 'warning', manner) : { text: 'routing on', dim: true })

/** The model that answers the person, where that isn't the session's own. */
export const answersOf = ({ on }: Board, manner: Manner): Part[] => (on ? [...chip(on, manner), { text: held(' answers', manner) }] : [])

type Fits = (parts: readonly Part[]) => boolean
/** What is left of the line where even that has no room: the model that answers, the states that may need the person first, and how many more agents there are. */
function squeezed(states: ReturnType<typeof counts>, lead: Part, answers: Part[], manner: Manner, fits: Fits): Part[] {
  const sum = (some: typeof states): number => some.reduce((all, { count }) => all + count, 0)
  const open = [...states.filter(({ state }) => state !== 'working' && state !== 'done'), ...states.filter(({ state }) => state === 'working')]
  const some = open.length ? open : states
  const ways = Array.from({ length: some.length + 1 }, (_, out): Part[] => {
    const kept = some.slice(0, some.length - out)
    const more = !out ? '' : kept.length ? `${sum(states) - sum(kept)} more` : `${sum(states)} ${sum(states) === 1 ? 'agent' : 'agents'}`
    return joined([lead.color ? [lead] : [], answers, ...kept.map(({ state, count }) => countPart(state, count, manner)), more ? [{ text: held(more, manner), dim: true }] : []], manner)
  })
  return [...ways, joined([lead.color ? [lead] : [], answers], manner)].find(parts => parts.length && fits(parts)) ?? (answers.length ? answers : [lead])
}

/** How the routing and its agents stand, in one line. An app can cut it anywhere, so there what the person needs comes first. A terminal cuts
 *  what goes past its last row, so there the line keeps to those it has, as `fits` tells. */
export function statusParts(board: Board, manner: Manner, room = Infinity, fits: Fits = () => true): Part[] {
  const { agents, past } = board
  const spent = total(agents, past)
  const lead = leadOf(board, manner)
  const answers = answersOf(board, manner)
  const [states, cost] = [counts(agents, past).filter(({ state }) => state !== 'ended'), spent ? [{ text: held(`${spent} est.`, manner), dim: true as const }] : []]
  if (manner !== 'app') {
    const parts = fitted(states, [cost], manner, room, [[lead], answers])
    return fits(parts) ? parts : squeezed(states, lead, answers, manner, fits)
  }
  const some = (is: (state: State) => boolean): Part[][] => states.filter(({ state }) => is(state)).map(({ state, count }) => countPart(state, count, manner))
  const facts = [...some(state => state === 'failed'), ...some(state => state !== 'failed' && state !== 'done'), cost, ...some(state => state === 'done')]
  return joined([answers, ...(lead.color || !states.length ? [[lead]] : []), ...facts], manner)
}

/** The counts in the one row that a low pane has for them, those that may need the person first, after the model that `answers` where that is given. */
export const briefly = (board: Board, manner: Manner, room: number, answers: Part[] = []): Part[] => squeezed(counts(board.agents, board.past), leadOf(board, manner), answers, manner, parts => size(parts) <= room)

/** What the person may want to act on. `isShort` leaves out what to do about it. */
export function notices(shown: Shown, isShort = false): string[] {
  const [left, kept] = [resting(shown, true), resting(shown, false)]
  const { cap, ignored } = shown.view ?? {}
  return [
    ...(isOff(shown) ? [IS_OFF + (shown.view?.cap || shown.view?.floor ? NO_LIMITS : '')] : []),
    ...(shown.board?.blocked ? [`No agent can start: ${isShort ? shown.board.blocked.split('. ')[0] : shown.board.blocked}.`] : []),
    ...(ignored && cap && !isOff(shown) ? [`Your minimum, ${modelName(ignored)}, is stronger than your limit, ${modelName(cap)}, so only the limit holds.${isShort ? '' : ' Change max_tier or min_tier.'}`] : []),
    ...(left.length ? [`${listed(left)} ${left.length > 1 ? 'rest' : 'rests'} after failed calls${shown.board?.blocked ? '' : ', so other models take the work'}.`] : []),
    ...(kept.length ? [`Calls to ${listed(kept)} failed. No other model can take them here, so agents still run on ${kept.length > 1 ? 'them' : 'it'}.`] : []),
  ]
}

/** The models that rest after failed calls, by name: all of them, or those whose calls go to other models (`isLeft`), or those that still get them. */
export const resting = ({ view }: Shown, isLeft?: boolean): string[] =>
  (view?.rungs ?? []).filter(({ retry, out }) => retry && (isLeft === undefined || isLeft === !!out)).map(({ name }) => modelName(name))
