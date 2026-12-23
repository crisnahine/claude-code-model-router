// What the drawings are drawn from: the routing as it stands, where each call went, and the session's agents. A drawing reads it from
// $.state, so one is drawn again when what it shows has changed and at no other time.
import type { EngineInterface } from 'claude-code'
import type { Agent, Board, Route, Routes } from '../view/ladder'
import { plainName, stateOf, tidy, word } from '../view/marks'

export const PANE = 'model-router'
const TITLE = 'Model Router'
const ROUTES = { plugin: 'model-router', key: 'routes' } as const
const BOARD = { plugin: 'model-router', key: 'board' } as const
const UNFOLDED = { plugin: 'model-router', key: 'unfolded' } as const
const CLOSED = 'view-closed' // kept while the person has the pane closed, so a new session leaves it closed
const TICK_MS = 1000
const SHOWN = 50 // the newest calls a drawing gets
const KEPT_AGENTS = 30
const KEPT_OLD = 100

export type Gauge = NonNullable<Board['delegation']>
type Listed = Awaited<ReturnType<EngineInterface['agent']['list']>>[number]
/** What the session check asks about: the model the session is on, and the one it recommends. */
export type Asking = { question: string; now: string; best: string }
/** What the mod keeps between draws. */
export type Desk = {
  routes: Map<string, Route> // where the session's calls went, by tool_use_id
  calls: Map<string, string> // the Agent call each agent came from
  seen: Map<string, Agent>
  gauge: () => Gauge | undefined
  routing: () => boolean | undefined
  sent: Record<string, string> // what $.state last took, as text
  plain?: boolean
  cleared?: boolean // the conversation was cleared, so the last board is another conversation's
  old?: Set<string> // the agents of cleared conversations, which Claude Code lists for a while after they end
  agentless?: boolean // the main session can't start an agent, so no refusal can come
  drawing?: 'once' | 'again' // the status is being drawn, and is drawn once more after that
  asking?: Asking // the session check's question, while it stands
  pinned?: string // the line under an app's prompt
  tick?: { cancel: () => void }
}

const isWorking = (agent: Agent): boolean => stateOf(agent.status) === 'working'

function rowOf(agent: Listed, call: string | undefined): Agent {
  const runs = plainName(agent.lastRequest?.model ?? agent.model)
  const effort = word(agent.lastRequest?.effort ?? agent.effort)
  const [name, type, doing] = [tidy(agent.description || agent.label || agent.type), plainName(agent.type), tidy(agent.label ?? '')]
  return {
    id: agent.id, name, status: agent.status, started: agent.startTime,
    ...(type ? { type } : {}), ...(doing && doing !== name ? { doing } : {}), ...(call ? { call } : {}), ...(runs ? { model: runs } : {}), ...(effort ? { effort } : {}),
    ...costIn(agent.cost), ...(agent.tokenCount ? { tokens: agent.tokenCount } : {}),
  }
}

const costIn = (cost: { usd?: unknown; hasUnknownPrice?: unknown } | undefined): Pick<Agent, 'usd' | 'unpriced'> =>
  ({ ...(typeof cost?.usd === 'number' ? { usd: cost.usd } : {}), ...(cost?.hasUnknownPrice ? { unpriced: true } : {}) })

function keep(desk: Pick<Desk, 'seen'>, row: Agent): void {
  desk.seen.set(row.id, row)
  for (const id of desk.seen.keys()) {
    if (desk.seen.size <= KEPT_AGENTS) break
    desk.seen.delete(id)
  }
}

/** An agent this mod saw start: Claude Code stops listing an agent soon after it ends, so the drawings keep their own list. */
export function began(desk: Desk, id: string, call: string | undefined, { name, type, now }: { name: string; type: string; now: number }): void {
  if (!desk.seen.has(id)) keep(desk, { id, name: tidy(name) || id, status: 'running', started: now, ...(plainName(type) ? { type } : {}), ...(call ? { call } : {}) })
}

/** An agent starts a run: its first, or a later one that a message woke it for. */
export function woke(desk: Desk, id: string, now: number): void {
  const before = desk.seen.get(id)
  if (!before) return
  const { ms: _, ...rest } = before
  keep(desk, { ...rest, status: 'running', started: now })
}

/** What an agent's run came to, as it ends, from the figures its usage is counted from. */
export type Ended = { status: string; now: number; cost?: object; model?: unknown; effort?: unknown }
export function noted(desk: Desk, id: string, { status, now, cost, model, effort }: Ended): void {
  const before = desk.seen.get(id)
  if (!before) return
  const [ran, at] = [plainName(model), word(effort)]
  const ms = before.started === undefined ? undefined : now - before.started
  const spent = costIn(cost)
  // A figure read on the way is not what the run came to.
  const { doing: _, usd: __, unpriced: ___, ...rest } = before
  keep(desk, { ...rest, status, ...(ran ? { model: ran } : {}), ...(at ? { effort: at } : {}), ...(ms === undefined ? {} : { ms }), ...spent })
  const route = before.call ? desk.routes.get(before.call) : undefined
  if (route) Object.assign(route, { ...(ran ? { ran } : {}), ...(at ? { effort: at } : {}), ...(ms === undefined ? {} : { ms }), ...spent })
}

/** Another conversation begins in this process. */
export function forget(desk: Desk): void {
  desk.old = new Set([...(desk.old ?? []), ...desk.seen.keys()].slice(-KEPT_OLD))
  desk.seen.clear()
  desk.sent = {}
  desk.cleared = true
}

/** The session's agents, oldest first: the ones Claude Code lists now over the ones this mod saw start, and over `prior`, the last
 *  board, which outlives a reload of the mod. */
export function boardOf(agents: readonly Listed[], desk: Pick<Desk, 'calls' | 'gauge' | 'routing' | 'seen' | 'agentless' | 'old'>, model: string | undefined,
  prior: Board | undefined, now: number): Board {
  const earlier = (prior?.agents ?? []).filter(row => !desk.seen.has(row.id) && !desk.old?.has(row.id))
  if (earlier.length) {
    // The last board's rows go before any agent seen to start since the reload.
    const since = [...desk.seen.values()]
    desk.seen.clear()
    for (const row of [...earlier, ...since]) keep(desk, row)
  }
  const live = new Set(agents.map(agent => agent.id))
  for (const agent of [...agents].sort((a, b) => a.startTime - b.startTime)) {
    const before = desk.seen.get(agent.id)
    const row = rowOf(agent, desk.calls.get(agent.id) ?? before?.call)
    if (!before && desk.old?.has(agent.id) && !isWorking(row)) continue
    if (!before) keep(desk, row)
    else {
      const { doing: _, ...rest } = before
      // Claude Code lists a run that just ended as running for a moment more.
      const status = before.ms !== undefined && isWorking(row) ? before.status : row.status
      desk.seen.set(agent.id, { ...rest, ...row, status, started: Math.max(before.started ?? 0, agent.startTime) })
    }
  }
  // One that left the list while it ran has ended, and how is not known.
  const rows = [...desk.seen.values()].map(row => live.has(row.id) || !isWorking(row) ? row : { ...row, status: 'ended' })
  const routing = desk.routing()
  // With routing off, or no agent able to start, no call is refused, so there is no count to show.
  const gauge = routing === false || desk.agentless ? undefined : desk.gauge()
  return { ...(model ? { model } : {}), ...(routing === undefined ? {} : { routing }), ...(rows.some(isWorking) ? { now } : {}),
    ...(gauge ? { delegation: gauge } : {}), agents: rows }
}

/** Whether only ASCII is sure to draw: a console with no Unicode face, or a locale that is not UTF-8. */
async function plainTerminal($: EngineInterface): Promise<boolean> {
  try {
    const term = await $.env.get('TERM') ?? ''
    if (term === 'dumb' || term === 'linux') return true
    if ((await $.session.info()).platform === 'windows') return !(await $.env.get('WT_SESSION')) && !(await $.env.get('TERM_PROGRAM'))
    const locale = await $.env.get('LC_ALL') || await $.env.get('LC_CTYPE') || await $.env.get('LANG') || ''
    return !!locale && !/utf-?8/i.test(locale)
  } catch {
    return false
  }
}

// The value as text when it differs from what the atom last took, so an unchanged one redraws nothing. An atom that holds
// nothing takes it again: each session has its own, and a write just before a clear switches the session went to the old one.
function fresh(desk: Desk, key: string, value: Routes | Board, held: Routes | Board | undefined): string | undefined {
  const text = JSON.stringify(value)
  return held !== undefined && desk.sent[key] === text ? undefined : text
}

/** What the drawings take of the routing. Each name goes in only as a plain one: a model's can come from a repository's settings. */
export type Given = {
  cap: string | null
  floor: string | null
  session: { model: string | null; effort: string | null }
  rungs: NonNullable<Routes['rungs']>
}

function routesOf({ cap, floor, session, rungs }: Given, routes: readonly (readonly [id: string, route: Route])[], plain: boolean): Routes {
  const named = <K extends string>(key: K, value: string | undefined): Partial<Record<K, string>> => (value ? { [key]: value } as Record<K, string> : {})
  const model = plainName(session.model)
  return {
    ...named('cap', plainName(cap)), ...named('floor', plainName(floor)), ...(model ? { session: { model, ...named('effort', word(session.effort)) } } : {}),
    ...(plain ? { plain: true as const } : {}),
    rungs: rungs.filter(({ name }) => plainName(name)),
    routes: Object.fromEntries(routes.map(([id, { model, was, effort, why, reason, ran, ...run }]) => [id, { ...named('model', plainName(model)), ...named('was', plainName(was)),
      ...named('effort', word(effort)), ...named('why', why), ...named('reason', reason && tidy(reason, 400)), ...named('ran', plainName(ran)), ...run }])),
  }
}

/** Reads the agents as they stand now. A failure leaves the last board up. */
export async function snapshot($: EngineInterface, desk: Desk): Promise<Board | undefined> {
  try {
    const [agents, model, prior] = await Promise.all([$.agent.list(), $.session.model(), $.state.get(BOARD)])
    const board = boardOf(agents, desk, plainName(model), desk.cleared ? undefined : prior.value, Date.now())
    const text = fresh(desk, 'board', board, prior.value)
    if (text !== undefined) {
      await $.state.set(BOARD, board)
      desk.sent.board = text
      desk.cleared = false
    }
    return board
  } catch {
    return undefined
  }
}

/** The pane as Claude Code lists it: undefined while closed. One that waits undrawn on a narrow terminal has `isPlaced` false. */
async function paneOf($: EngineInterface): Promise<{ isPlaced: boolean } | undefined> {
  return (await $.ui.panes()).find(pane => pane.id === PANE)
}

function rest(desk: Desk): void {
  desk.tick?.cancel()
  desk.tick = undefined
}

/** Reads the agents again in a second. A drawing of an agent at work asks for it, and what is read draws it again, so the clock runs
 *  only while the pane is drawn and something works. */
export function again($: EngineInterface, desk: Desk): void {
  desk.tick ??= $.clock.after(TICK_MS, () => {
    desk.tick = undefined
    void snapshot($, desk)
  })
}

/** Hands the drawings the routing, where the calls went, and the agents. */
export async function publish($: EngineInterface, desk: Desk, given: Given): Promise<Board | undefined> {
  try {
    desk.plain ??= await plainTerminal($)
    const { value: held } = await $.state.get(ROUTES)
    // A reload of the mod starts with no routes, and what it drew before still stands.
    if (desk.sent.routes === undefined && !desk.cleared) for (const [id, route] of Object.entries(held?.routes ?? {})) if (!desk.routes.has(id)) desk.routes.set(id, route)
    const view = routesOf(given, [...desk.routes].slice(-SHOWN), desk.plain)
    const text = fresh(desk, 'routes', view, held)
    if (text !== undefined) {
      await $.state.set(ROUTES, view)
      desk.sent.routes = text
    }
  } catch {}
  return snapshot($, desk)
}

/** A new session opens the pane unless the person closed it. Opened unasked, it waits undrawn on a narrow terminal. */
export async function openAtStart($: EngineInterface, desk: Desk): Promise<void> {
  try {
    if (await $.store.get(CLOSED)) return
    await $.ui.open({ id: PANE, title: TITLE })
    await snapshot($, desk)
  } catch {}
}

/** Unfolds one agent in the pane, or folds it again. */
export async function unfold($: EngineInterface, id: string): Promise<void> {
  const { value } = await $.state.get(UNFOLDED)
  await $.state.set(UNFOLDED, { id: value?.id === id ? null : id })
}

/** The person closed the pane by hand. */
export async function closedByHand($: EngineInterface, desk: Desk): Promise<void> {
  rest(desk)
  await keepClosed($, true)
}

/** Closes the pane for its own button. */
export async function shut($: EngineInterface, desk: Desk): Promise<void> {
  await $.ui.close({ id: PANE }).catch(() => {})
  await closedByHand($, desk)
}

/** Whether the store holds the person's choice now: a write that can't take the store's lock in time saves nothing. */
async function keepClosed($: EngineInterface, closed: boolean): Promise<boolean> {
  try {
    if (!!await $.store.get(CLOSED) === closed) return true
    if (closed) await $.store.set(CLOSED, true)
    else await $.store.delete(CLOSED)
    return true
  } catch {
    return false
  }
}

/** /model-router view: closes the pane when it is drawn, else opens it, which draws one that waits. Answers the line the person reads. */
export async function toggle($: EngineInterface, desk: Desk): Promise<string> {
  try {
    if ((await paneOf($))?.isPlaced) {
      await $.ui.close({ id: PANE })
      rest(desk)
      return await keepClosed($, true) ? 'The view is closed, and new sessions start without it. `/model-router view` opens it again.'
        : "The view is closed. New sessions still open it, since Claude Code couldn't save that."
    }
    const opened = await $.ui.open({ id: PANE, title: TITLE })
    await snapshot($, desk)
    const kept = await keepClosed($, false) ? '' : " New sessions still start without it, since Claude Code couldn't save that."
    return (opened.isPlaced ? 'The view is open. `/model-router view` closes it.' : `The view is open and waits for room to draw: ${opened.reason}`) + kept
  } catch {
    return "The view can't open here."
  }
}
