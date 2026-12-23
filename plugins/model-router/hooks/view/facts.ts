// What the pane says, in words and numbers, for whichever surface draws it.
import type { Asking } from '../mod/board'
import { isCostOpen, knownCost, modelOf, routeOf } from './ladder'
import type { Agent, Board, Routes } from './ladder'
import { chip, familyOf, joined, lasted, modelName, money, ROUTE, short, stateColor, stateMark, stateOf } from './marks'
import type { Look, Part, State } from './marks'
import { effortPart, whyParts } from './parts'

/** What a press runs. */
export type Acts = { route: () => Promise<unknown>; retry: () => Promise<unknown>; close: () => Promise<unknown>; unfold: (id: string) => Promise<unknown> }
export type Shown = { view?: Routes; board?: Board; unfolded?: string | null; look: Look; acts: Acts }

export const NO_AGENTS = 'No agent has started yet. When Claude starts one, it runs on the model that fits its work.'
const IS_OFF = 'Routing is off: each agent runs on the model Claude or the agent itself picks.'
export const ESTIMATES = "Costs are Claude Code's own estimates."

export const isOff = ({ board }: Shown): boolean => board?.routing === false

const NEAR = 75 // the share of the hand-off limit from which it is worth a warning
const SHOWN: readonly State[] = ['working', 'failed', 'stopped', 'waiting', 'done', 'ended']
/** How many agents stand in each state, those that may need the person first. */
export function counts(agents: readonly Agent[]): { state: State; count: number }[] {
  const states = agents.map(agent => stateOf(agent.status))
  return SHOWN.map(state => ({ state, count: states.filter(one => one === state).length })).filter(({ count }) => count)
}

export function countPart(state: State, count: number): Part[] {
  const color = stateColor(state)
  return [{ text: `${count} ${state}`, ...(color ? { color } : state === 'working' ? { strong: true } : { dim: true }) }]
}

/** What all the agents cost so far, or '' where nothing is known of it. */
export function total(agents: readonly Agent[]): string {
  const usd = agents.reduce((sum, agent) => sum + knownCost(agent), 0)
  return usd ? `${agents.some(isCostOpen) ? 'at least ' : ''}${money(usd)}` : ''
}

/** The agents at work first, and the rest with the latest first. */
export const inOrder = (agents: readonly Agent[]): Agent[] => {
  const latest = [...agents].reverse()
  const works = (agent: Agent): boolean => stateOf(agent.status) === 'working'
  return [...latest.filter(works), ...latest.filter(agent => !works(agent))]
}

/** How long an agent has worked, or did. */
export function timeOf({ status, started, ms }: Agent, now: number | undefined): string {
  if (ms !== undefined) return lasted(ms)
  return stateOf(status) === 'working' && started !== undefined && now !== undefined ? lasted(now - started) : ''
}

/** What this session runs on, and the person's own limits. */
export function sessionParts({ view, board, look }: Shown): Part[] {
  const [model, last] = [board?.model ?? view?.session?.model, view?.session]
  // The effort is the last request's, so it says nothing of a model switched to since.
  const effort = last?.effort && familyOf(last.model) === familyOf(model) ? last.effort : undefined
  return joined([
    model ? [{ text: 'This session: ', dim: true }, ...chip(model, look), ...(effort ? [{ text: `, ${effort} effort`, dim: true as const }] : [])] : [],
    view?.cap ? [{ text: 'limit ', dim: true }, ...chip(view.cap, look)] : [], view?.floor ? [{ text: 'minimum ', dim: true }, ...chip(view.floor, look)] : [],
  ], look)
}

/** The second line of an agent: what it runs on, at what effort, and why there. */
export function runParts(agent: Agent, { view, look }: Shown): Part[] {
  const route = routeOf(view, agent)
  const model = modelOf(agent, route)
  const effort = agent.effort ?? route?.effort
  return joined([model ? chip(model, look) : [], whyParts(route, look, model), effortPart(effort)], look)
}

export const ALL = 'all' // unfolds every agent at once
export const isUnfolded = ({ id }: Agent, { unfolded }: Shown): boolean => unfolded === id || unfolded === ALL

/** What an unfolded agent adds. */
export function moreOf(agent: Agent, { view }: Shown): string[] {
  const reason = routeOf(view, agent)?.reason
  const facts = [agent.type, agent.tokens && `${short(agent.tokens)} tokens in use`].filter(Boolean).join(', ')
  return [agent.doing && `Now: ${agent.doing}`, reason && `${reason.charAt(0).toUpperCase()}${reason.slice(1).replace(/\.+$/, '')}.`, facts].filter(line => !!line) as string[]
}

/** How near Claude is to the point where it has to hand work to an agent: a share of the way there, or what to say where none is
 *  left. Undefined where no such limit runs. */
export function handOff(board: Board | undefined): { percent: number; isNear: boolean } | { said: string; isNear: boolean } | undefined {
  const gauge = board?.delegation
  if (!gauge?.strict || gauge.bar === undefined) return undefined
  if (gauge.lifted) return { said: 'The hand-off limit is paused until an agent starts.', isNear: false }
  if (gauge.moved >= gauge.bar) return { said: 'Claude has to hand work to an agent before it goes on.', isNear: true }
  const percent = Math.floor(100 * gauge.moved / gauge.bar)
  return { percent, isNear: percent >= NEAR }
}

/** The way from the model a session is on to the one recommended for it: the ladder in a terminal, one line in an app. */
export function climbLines(rungs: readonly string[], { now, best }: Asking, look: Look): Part[][] {
  if (now === best) return []
  if (look === 'app') return [joined([[...chip(now, look), { text: ' now', dim: true }], [...chip(best, look), { text: ' recommended', dim: true }]], look)]
  const names = Math.max(...rungs.map(name => modelName(name).length))
  const [from, to] = [rungs.indexOf(now), rungs.indexOf(best)]
  const [rail, way, tip] = look === 'plain' ? ['-', '|', from < to ? '^' : 'v'] : ['─', '│', from < to ? '▲' : '▼']
  return rungs.map((name, at): Part[] => {
    const [mark, label] = chip(name, look, at !== from && at !== to)
    const isBetween = at > Math.min(from, to) && at < Math.max(from, to)
    const on: Part = at === from ? { ...mark!, text: stateMark('working', look) } : at === to ? { text: tip, color: ROUTE } : isBetween ? { text: way, color: ROUTE } : { text: rail, color: 'subtle' }
    const said = at === from ? '  this session now' : at === to ? '  recommended' : ''
    return [mark!, { ...label!, text: `${label!.text.padEnd(names)}  ` }, { text: rail.repeat(2), color: 'subtle' }, on, { text: rail.repeat(2), color: 'subtle' }, { text: said }]
  }).reverse()
}

/** How the routing and its agents stand, in one line. */
export function statusParts(board: Board, look: Look): Part[] {
  const [agents, spent, limit] = [board.agents, total(board.agents), handOff(board)]
  const off = board.routing === false
  return joined([
    [{ text: off ? 'routing off' : 'routing on', ...(off ? { color: 'warning' } : { dim: true as const }) }],
    ...counts(agents).filter(({ state }) => state !== 'ended').map(({ state, count }) => countPart(state, count)),
    spent ? [{ text: `${spent} est.`, dim: true }] : [], limit?.isNear ? [{ text: 'percent' in limit ? `${limit.percent}% of the hand-off limit` : 'hand-off due', color: 'warning' }] : [],
  ], look)
}

/** What the person may want to act on. */
export function notices(shown: Shown): string[] {
  const rests = resting(shown)
  return [...(isOff(shown) ? [IS_OFF] : []), ...(rests.length ? [`${rests.join(' and ')} ${rests.length > 1 ? 'rest' : 'rests'} after failed calls, so other models take the work.`] : [])]
}

/** The models that rest after failed calls, by name. */
export const resting = ({ view }: Shown): string[] => (view?.rungs ?? []).filter(({ retry }) => retry).map(({ name }) => modelName(name))
