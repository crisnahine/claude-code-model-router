// What the pane says, in words and numbers, for whichever surface draws it.
import { listed, toPerson, unmarked } from '../core/text'
import type { Asking } from '../mod/board'
import { isCostOpen, knownCost, modelOf, routeOf } from './ladder'
import type { Agent, Board, Past, Routes } from './ladder'
import { chip, cut, held, isTelling, joined, lasted, MODEL, modelName, money, ROUTE, short, size, stateColor, stateMark, stateOf } from './marks'
import type { Look, Part, State } from './marks'
import { effortPart, whyParts } from './parts'

/** What a press runs. */
export type Acts = { route: (to: 'auto' | 'off') => Promise<unknown>; retry: () => Promise<unknown>; close: () => Promise<unknown>; unfold: (id: string) => Promise<unknown> }
export type Shown = { view?: Routes; board?: Board; unfolded?: string | null; look: Look; acts: Acts }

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

export function countPart(state: State, count: number, look: Look): Part[] {
  const color = stateColor(state)
  return [{ text: held(`${count} ${state}`, look), ...(color ? { color } : state === 'working' ? { strong: true } : { dim: true }) }]
}

/** What all the agents cost so far, or '' where nothing is known of it. */
export function total(agents: readonly Agent[], past: readonly Past[] = []): string {
  const usd = agents.reduce((sum, agent) => sum + knownCost(agent), 0) + past.reduce((sum, one) => sum + one.usd, 0)
  const isLeast = agents.some(isCostOpen) || past.some(({ isOpen }) => isOpen)
  return isTelling(usd, isLeast) ? `${isLeast ? 'at least ' : ''}${money(usd)}` : ''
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

/** What this session runs on, and the person's own limits. With routing off none holds: an app strikes them out, since without their words
 *  the button that turns it on would move away from under the pointer that turned it off. */
export function sessionParts(shown: Shown): Part[] {
  const { view, board, look } = shown
  const { cap, floor } = !view || (isOff(shown) && look !== 'app') ? {} : view
  const limit = (text: string, name?: string): Part[] => (name ? [{ text, dim: true as const }, ...chip(name, look)].map(part => (isOff(shown) ? { ...part, struck: true as const } : part)) : [])
  const [model, effort, on] = [board?.model ?? view?.session?.model, view?.session?.effort, board?.on]
  return joined([
    model ? [{ text: 'This session: ', dim: true }, ...chip(model, look), ...(effort ? [{ text: `, ${held(`${effort} effort`, look)}`, dim: true as const }] : []),
      ...(on ? [{ text: ', this conversation: ', dim: true as const }, ...chip(on, look)] : [])] : [],
    limit('limit ', cap), limit('minimum ', floor),
  ], look)
}

/** What an agent runs on, why there, and at what effort. */
export function runsOf(agent: Agent, { view, look }: Shown): [model: Part[], why: Part[], effort: Part[]] {
  const route = routeOf(view, agent)
  const model = modelOf(agent, route)
  return [model ? chip(model, look) : [], whyParts(route, look, model), effortPart(agent.effort ?? route?.effort, look)]
}
export const runParts = (agent: Agent, shown: Shown): Part[] => joined(runsOf(agent, shown), shown.look)

export const ALL = 'all' // unfolds every agent at once
export const isUnfolded = ({ id }: Agent, { unfolded }: Shown): boolean => unfolded === id || unfolded === ALL

/** What an unfolded agent adds. */
export function moreOf(agent: Agent, { view }: Shown): string[] {
  const reason = unmarked(toPerson(routeOf(view, agent)?.reason ?? ''))
  const facts = [agent.type, agent.tokens && `${short(agent.tokens)} tokens in use`].filter(Boolean).join(', ')
  return [agent.doing && `Now: ${agent.doing}`, reason && `${reason.charAt(0).toUpperCase()}${reason.slice(1).replace(/(?<!\.)\.+$/, '').replace(/(?<!…)$/, '.')}`, facts].filter(line => !!line) as string[]
}

/** The way from the model a session is on to the one recommended for it: the ladder in a terminal, one line in an app. */
export function climbLines(rungs: readonly string[], { now, best }: Asking, look: Look): Part[][] {
  if (now === best) return []
  if (look === 'app' || look === 'spoken') return [joined([[...chip(now, look), { text: ' now', dim: true }], [...chip(best, look), { text: ' recommended', dim: true }]], look)]
  const names = Math.min(MODEL, Math.max(...rungs.map(name => modelName(name).length)))
  const [from, to] = [rungs.indexOf(now), rungs.indexOf(best)]
  const [rail, way, tip] = look === 'plain' ? ['-', '|', from < to ? '^' : 'v'] : ['─', '│', from < to ? '▲' : '▼']
  return rungs.map((name, at): Part[] => {
    const [mark, label] = chip(name, look, at !== from && at !== to)
    const isBetween = at > Math.min(from, to) && at < Math.max(from, to)
    const on: Part = at === from ? { ...mark!, text: stateMark('working', look) } : at === to ? { text: tip, color: ROUTE } : isBetween ? { text: way, color: ROUTE } : { text: rail, color: 'subtle' }
    const said = at === from ? '  this session now' : at === to ? '  recommended' : ''
    return [mark!, { ...label!, text: `${cut(label!.text, names, look).padEnd(names)}  ` }, { text: rail.repeat(2), color: 'subtle' }, on, { text: rail.repeat(2), color: 'subtle' }, { text: said }]
  }).reverse()
}

/** The counts and the cost as far as `room` takes them: those that are done give way first, then the cost. */
export function fitted(states: ReturnType<typeof counts>, cost: Part[], look: Look, room: number, lead: Part[][] = []): Part[] {
  const open = states.filter(({ state }) => state !== 'done')
  const ways = ([[states, cost], [open, cost], [open.length ? open : states, []]] as const)
    .map(([some, sum]) => joined([...lead, ...some.map(({ state, count }) => countPart(state, count, look)), sum], look))
  return ways.find(parts => size(parts) <= room) ?? ways.at(-1)!
}

/** Whether the routing is on, or that no agent can start. */
export const leadOf = ({ routing, blocked }: Board): Part => (routing === false ? { text: 'routing off', color: 'warning' }
  : blocked ? { text: 'no agent can start', color: 'warning' } : { text: 'routing on', dim: true })

type Fits = (parts: readonly Part[]) => boolean
/** What is left of the line where even that has no room: the model that answers, the states that may need the person first, and how many more agents there are. */
function squeezed(states: ReturnType<typeof counts>, lead: Part, answers: Part[], look: Look, fits: Fits): Part[] {
  const sum = (some: typeof states): number => some.reduce((all, { count }) => all + count, 0)
  const open = [...states.filter(({ state }) => state !== 'working' && state !== 'done'), ...states.filter(({ state }) => state === 'working')]
  const some = open.length ? open : states
  const ways = Array.from({ length: some.length + 1 }, (_, out): Part[] => {
    const kept = some.slice(0, some.length - out)
    const more = !out ? '' : kept.length ? `${sum(some.slice(kept.length))} more` : `${sum(states)} ${sum(states) === 1 ? 'agent' : 'agents'}`
    return joined([lead.color ? [lead] : [], answers, ...kept.map(({ state, count }) => countPart(state, count, look)), more ? [{ text: held(more, look), dim: true }] : []], look)
  })
  return [...ways, joined([lead.color ? [lead] : [], answers], look)].find(parts => parts.length && fits(parts)) ?? (answers.length ? answers : [lead])
}

/** How the routing and its agents stand, in one line. An app can cut it anywhere, so there what the person needs comes first. A terminal cuts
 *  what goes past its last row, so there the line keeps to those it has, as `fits` tells. */
export function statusParts(board: Board, look: Look, room = Infinity, fits: Fits = () => true): Part[] {
  const { agents, past, on } = board
  const spent = total(agents, past)
  const lead = leadOf(board)
  const answers: Part[] = on ? [...chip(on, look), { text: held(' answers', look) }] : [] // where that isn't the session's own model
  const [states, cost] = [counts(agents, past).filter(({ state }) => state !== 'ended'), spent ? [{ text: held(`${spent} est.`, look), dim: true as const }] : []]
  if (look !== 'app') {
    const parts = fitted(states, cost, look, room, [[lead], answers])
    return fits(parts) ? parts : squeezed(states, lead, answers, look, fits)
  }
  const some = (is: (state: State) => boolean): Part[][] => states.filter(({ state }) => is(state)).map(({ state, count }) => countPart(state, count, look))
  const facts = [...some(state => state === 'failed'), ...some(state => state !== 'failed' && state !== 'done'), cost, ...some(state => state === 'done')]
  return joined([answers, ...(lead.color || !states.length ? [[lead]] : []), ...facts], look)
}

/** What the person may want to act on. */
export function notices(shown: Shown): string[] {
  const [left, kept] = [resting(shown, true), resting(shown, false)]
  return [
    ...(isOff(shown) ? [IS_OFF + (shown.view?.cap || shown.view?.floor ? NO_LIMITS : '')] : []),
    ...(shown.board?.blocked ? [`No agent can start: ${shown.board.blocked}.`] : []),
    ...(left.length ? [`${listed(left)} ${left.length > 1 ? 'rest' : 'rests'} after failed calls${shown.board?.blocked ? '' : ', so other models take the work'}.`] : []),
    ...(kept.length ? [`Calls to ${listed(kept)} failed. No other model can take them here, so agents still run on ${kept.length > 1 ? 'them' : 'it'}.`] : []),
  ]
}

/** The models that rest after failed calls, by name: all of them, or those whose calls go to other models (`isLeft`), or those that still get them. */
export const resting = ({ view }: Shown, isLeft?: boolean): string[] =>
  (view?.rungs ?? []).filter(({ retry, out }) => retry && (isLeft === undefined || isLeft === !!out)).map(({ name }) => modelName(name))
