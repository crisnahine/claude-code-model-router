// What the drawings are drawn from: the routing as it stands, where each call went, and the session's agents. A drawing reads it from
// $.state, so one is drawn again when what it shows has changed and at no other time.
import type { EngineInterface, UiOpenResult } from 'claude-code'
import { timeOf } from '../view/facts'
import { endOf, isCostOpen, knownCost, modelOf } from '../view/ladder'
import type { Agent, Board, Gone, Past, Route, Routes } from '../view/ladder'
import { hourOf, isTrouble } from '../view/list'
import { modelName, plainName, stateOf, tidy, word } from '../view/marks'
import { AGENTS, remember } from './live'
import { saves } from './storage'

export const PANE = 'model-router'
const TITLE = 'Model Router'
const ROUTES = { plugin: 'model-router', key: 'routes' } as const
const BOARD = { plugin: 'model-router', key: 'board' } as const
const GONE = { plugin: 'model-router', key: 'gone' } as const
const UNFOLDED = { plugin: 'model-router', key: 'unfolded' } as const
const CLOSED = { plugin: 'model-router', key: 'closed' } as const
const FOR_ALL = 'view-closed' // in the store of 0.3.3, where a close held for every new session
const SHOWN = 50 // the newest calls a drawing gets, with those of the agents in the pane
const KEPT_AGENTS = 30
const KEPT_OVER = 15 // of those, that are over, however many are at work
const KEPT_TROUBLE = 10 // of these, that failed or were stopped, for as long as others can go in their place
const KEPT_SEEN = 200
const KEPT_OLD = 500
const KEPT_RESTS = 20 // of the times that an agent was idle, the latest

type Listed = Awaited<ReturnType<EngineInterface['agent']['list']>>[number]
/** What the mod keeps between draws. */
export type Desk = {
  routes: Map<string, Route> // where the session's calls went, by tool_use_id
  stages?: Map<string, Route> // where a workflow's stages went, by agent: a list of their own, since many of them would push the calls out
  calls: Map<string, string> // the Agent call each agent came from
  seen: Map<string, Agent>
  past: Past[]
  dropped?: Map<string, Gone> // the agents with no row any more
  isCarried?: true // the last board, which outlives a reload of the mod, was taken over
  load?: number // when this load of the mod began
  ends?: Map<string, Ended> // the ends of agents whose row this load doesn't have yet
  routing: () => boolean
  blocked?: string // why no agent can start, while none can
  on?: string | undefined // the model the conversation runs on where that isn't the session's own
  own?: (model: string | null) => string | null // the session's own where Claude Code names `model` for it
  asked: (id: string) => { models: readonly string[]; effort: string | null } | undefined // the models an agent's requests named, the latest last, and the effort it runs at
  sent: Record<string, string> // what $.state last took, as text
  plain?: boolean
  isColorless?: boolean
  cleared?: boolean // the conversation was cleared, so the last board is another conversation's
  old?: Map<string, Pick<Agent, 'started' | 'earlier'>> // the agents of cleared conversations, which Claude Code lists for a while after they end, and since when one that works does and what it had cost
  drawing?: 'once' | 'again' // the status is being drawn, and is drawn once more after that
  pinned?: string // the line under an app's prompt
  isTicking?: boolean // the agents are read again within a second
  model?: string | null // the session's model as it was drawn last
  isWatching?: boolean // that is compared again within two seconds
  isOpened?: true // the pane had its turn as the session began, so where it isn't on the screen it is offered
  isOffered?: boolean // the line above the prompt stood there as it was drawn last
  faulted?: string // the look whose moving picture failed. The pane is drawn without one until another is chosen, or the mod loaded again
  isClosed?: boolean // the person closed the pane in this window, or opened it again
  isQuiet?: () => boolean // this mod has Claude Code's summaries of what agents are at turned off
  stale?: Map<string, string> // the one that each agent had then, which stands until the next
}

type Rows = Pick<Desk, 'seen' | 'past' | 'dropped' | 'old' | 'routes' | 'stages' | 'ends'>

const routeOf = ({ routes, stages }: Rows, call: string | undefined): Route | undefined => (call ? routes.get(call) ?? stages?.get(call) : undefined)

const isWorking = (agent: Agent): boolean => stateOf(agent.status) === 'working'
/** A workflow's agent, which stands for its own call. Claude Code never lists one: its own events tell when it ends, also after a clear. */
const isStage = ({ id, call }: Agent): boolean => call === id

/** What Claude Code says that an agent does: its latest summary, else its description. One from before this mod turned the summaries off is old, so
 *  the description stands in for it until another comes. */
export function labelNow(desk: Pick<Desk, 'isQuiet' | 'stale'>, { id, label, description }: Pick<Listed, 'id' | 'label' | 'description'>): string {
  if (desk.isQuiet?.()) (desk.stale ??= new Map()).set(id, label)
  else if (desk.stale?.get(id) !== label) desk.stale?.delete(id)
  return desk.stale?.has(id) ? description || label : label
}

function rowOf(agent: Listed, call: string | undefined, earlier: Agent['earlier']): Agent {
  const runs = plainName(agent.lastRequest?.model ?? agent.model)
  const effort = word(agent.lastRequest?.effort ?? agent.effort)
  const [name, type, doing] = [tidy(agent.description || agent.label || agent.type), plainName(agent.type), tidy(agent.label ?? '')]
  // A forked skill that is through stays idle, as a teammate between two turns does, whose task goes on.
  const status = agent.status === 'idle' && agent.taskStatus === 'completed' ? 'completed' : agent.status
  return {
    id: agent.id, name, status, started: agent.startTime,
    ...(type ? { type } : {}), ...(doing && doing !== name ? { doing } : {}), ...(call ? { call } : {}), ...(runs ? { model: runs } : {}), ...(effort ? { effort } : {}),
    ...costIn(agent.cost, earlier), ...(agent.tokenCount ? { tokens: agent.tokenCount } : {}),
  }
}

/** What an agent cost, with what it had `earlier`, before a clear: Claude Code starts its figures over there. */
const costIn = (cost: { usd?: unknown; hasUnknownPrice?: unknown } | undefined, earlier?: Agent['earlier']): Pick<Agent, 'usd' | 'unpriced'> =>
  ({ ...(typeof cost?.usd === 'number' ? { usd: cost.usd + (earlier?.usd ?? 0) } : {}), ...(cost?.hasUnknownPrice || earlier?.unpriced ? { unpriced: true } : {}) })

function addPast(past: Past[], { at, status, model, count, usd, isOpen }: Past): void {
  const same = past.find(one => one.at === at && one.status === status && one.model === model)
  if (!same) past.push({ ...(at === undefined ? {} : { at }), status, ...(model ? { model } : {}), count, usd, ...(isOpen ? { isOpen } : {}) })
  else Object.assign(same, { count: same.count + count, usd: same.usd + usd, ...(isOpen ? { isOpen } : {}) })
}

/** What an agent adds to the counts and the cost once it has no row. */
function drop(desk: Rows, row: Agent): Past {
  const route = routeOf(desk, row.call)
  const [model, end] = [modelOf(row, route), endOf(row)]
  const { reason: _, ...went } = route ?? {} // the long reason of each would be most of what is kept
  const past = { ...(end === undefined ? {} : { at: hourOf(end) }), status: row.status, ...(model ? { model } : {}), count: 1, usd: knownCost(row), ...(isCostOpen(row) ? { isOpen: true } : {}) }
  return remember(desk.dropped ??= new Map(), row.id, { row, past, ...(route ? { route: went } : {}) }, AGENTS).past
}

/** The row that can go: of what is over, the one that ended first. One that failed or was stopped goes only where none that is done can, or where
 *  many of them would push those out. One that waits for a message goes last. */
function spare(rows: readonly Agent[]): Agent | undefined {
  const waits = rows.filter(row => stateOf(row.status) === 'waiting')
  const over = rows.filter(row => !isWorking(row) && !waits.includes(row))
  const [trouble, done] = [over.filter(isTrouble), over.filter(row => !isTrouble(row))]
  const from = trouble.length > KEPT_TROUBLE || !done.length ? trouble : done
  return (from.length ? from : waits).reduce<Agent | undefined>((first, row) => (first && (endOf(first) ?? 0) <= (endOf(row) ?? 0) ? first : row), undefined)
}

/** Keeps the rows that ended last, some of them also where those at work alone would fill the list, and each whose agent still works. One that goes stays in the counts and the cost. */
function keep(desk: Rows, row: Agent): void {
  desk.seen.set(row.id, row)
  while (desk.seen.size > KEPT_AGENTS && [...desk.seen.values()].filter(one => !isWorking(one)).length > KEPT_OVER) {
    const old = spare([...desk.seen.values()])
    if (!old) break
    desk.seen.delete(old.id)
    addPast(desk.past, drop(desk, old))
  }
}

/** An agent this mod saw start: Claude Code stops listing an agent soon after it ends, so the drawings keep their own list. */
export function began(desk: Desk, id: string, call: string | undefined, { name, type, model, now }: { name: string; type: string; model?: string; now: number }): void {
  if (!desk.seen.has(id) && !desk.dropped?.has(id)) keep(desk, { id, name: tidy(name) || id, status: 'running', started: now, ...(plainName(type) ? { type } : {}), ...(plainName(model) ? { model } : {}), ...(call ? { call } : {}) })
}

/** The row of an agent that has none any more and works again: what it added to `past` goes. */
function takeBack(desk: Rows, id: string): Agent | undefined {
  const one = desk.dropped?.get(id)
  if (!one) return undefined
  desk.dropped!.delete(id)
  addPast(desk.past, { ...one.past, count: -1, usd: -one.past.usd })
  desk.past = desk.past.filter(({ count }) => count)
  return one.row
}

const REPORT = '<task-notification>' // in the text of a turn that the end of the agent's own work starts, such as of an agent it waited for
/** An agent starts a turn. Its time runs on where the end of its last turn wasn't heard yet, or where its own work held it, as Claude Code
 *  counts it too. One that a message wakes goes on from the time it had, so what it was idle doesn't count. */
export function woke(desk: Rows, id: string, text: string, now: number): void {
  const before = desk.seen.get(id) ?? takeBack(desk, id)
  desk.ends?.delete(id)
  // One of a cleared conversation starts anew, as its cost does.
  if (!before && desk.old?.has(id) && !text.includes(REPORT)) desk.old.set(id, { started: now })
  if (!before) return
  const { ms = 0, ...rest } = before
  const [end, isHeld] = [before.ms === undefined ? undefined : endOf(before), isWorking(before) || text.includes(REPORT)]
  const rests = isHeld || end === undefined || end >= now ? before.rests : [...before.rests ?? [], [end, now] as [number, number]].slice(-KEPT_RESTS)
  keep(desk, { ...rest, ...(before.ms === undefined ? {} : { runs: (before.runs ?? 1) + 1 }), ...(rests ? { rests } : {}), status: 'running', ...(isHeld ? {} : { started: now - ms }) })
}

/** The model an agent's latest request names, or `shown` where none is known: Claude Code lists what the latest answer came from, and not what
 *  a request under way asks for. An alias, which the router's own hold sends, tells no more than the version in the answer before it. */
const asksFor = (desk: Pick<Desk, 'asked'>, id: string, shown: string | undefined): string | undefined =>
  (desk.asked(id)?.models.slice(-2) ?? []).reduce<string | undefined>((last, one) => {
    const asks = plainName(one)
    return !asks || (last && `${modelName(last)} `.startsWith(`${modelName(asks)} `)) ? last : asks
  }, shown)

/** The effort an agent's latest request runs at, or `shown` where this mod heard none. A request whose effort is not known has none. */
const effortShown = (desk: Pick<Desk, 'asked'>, id: string, shown: string | undefined): { effort?: string } => {
  const asked = desk.asked(id)
  const effort = asked?.models.length ? word(asked.effort) : shown
  return effort ? { effort } : {}
}

/** What an agent's run came to, as it ends, from the figures its usage is counted from. */
type Ended = { status: string; now: number; cost?: object; model?: unknown; effort?: unknown }
export function noted(desk: Rows, id: string, ended: Ended): void {
  const { status, now, cost, model, effort } = ended
  const hasRow = desk.seen.has(id)
  const before = desk.seen.get(id) ?? takeBack(desk, id)
  if (!before) {
    remember(desk.ends ??= new Map(), id, ended, KEPT_OLD)
    return
  }
  const [ran, at] = [plainName(model), word(effort)]
  const ms = before.started === undefined ? undefined : now - before.started
  const spent = costIn(cost, before.earlier)
  // A figure read on the way is not what the run came to.
  const { usd: _, unpriced: __, ...rest } = before
  const row = { ...rest, status, ...(ran ? { model: ran } : {}), ...(at ? { effort: at } : {}), ...(ms === undefined ? {} : { ms }), ...spent }
  // Of many that end together, Claude Code lists all as over before the mod hears the first end, so one can have lost its row by then.
  if (hasRow) keep(desk, row)
  else addPast(desk.past, drop(desk, row))
  const route = routeOf(desk, before.call)
  if (route) Object.assign(route, { ...(ran ? { ran } : {}), ...(at ? { effort: at } : {}), ...(ms === undefined ? {} : { ms }), ...spent })
}

/** Another conversation begins in this process, in which what is at work goes on, with what it had cost as `listed` last. */
export function forget(desk: Desk, listed: readonly Listed[] = []): void {
  const [dropped, rows] = [[...desk.dropped?.keys() ?? []], [...desk.seen.values()]]
  const kept = ({ id, started, usd, unpriced, earlier }: Agent): Pick<Agent, 'started' | 'earlier'> => {
    const agent = listed.find(one => one.id === id)
    return { ...(started === undefined ? {} : { started }), earlier: agent ? costIn(agent.cost, earlier) : costIn({ usd, hasUnknownPrice: unpriced }) }
  }
  desk.old = new Map([...desk.old ?? [], ...dropped.map(id => [id, {}] as const), ...rows.map(row => [row.id, isWorking(row) ? kept(row) : {}] as const)].slice(-KEPT_OLD))
  // The mod may have loaded again since the call, so only the row still tells which one it was.
  for (const { id, call } of rows) if (call) remember(desk.calls, id, call)
  for (const row of rows) if (!isStage(row) || !isWorking(row)) desk.seen.delete(row.id)
  desk.dropped = undefined
  desk.past = []
  desk.sent = {}
  desk.cleared = true
}

const MINUTE = 60_000
/** The clock of the board. It stays where `prior` had it as long as each time reads the same, since a change of the board draws the pane anew. */
const clockOf = (rows: readonly Agent[], prior: number | undefined, now: number): number =>
  (prior !== undefined && now >= prior && now - prior < MINUTE && rows.every(row => timeOf(row, prior) === timeOf(row, now)) ? prior : now)

/** The session's agents, oldest first: the ones Claude Code lists now over the ones this mod saw start, and over `prior`, the last
 *  board, which outlives a reload of the mod, as does `gone`, the agents that had no row on it any more. */
export function boardOf(agents: readonly Listed[], desk: Rows & Pick<Desk, 'calls' | 'routing' | 'blocked' | 'on' | 'asked' | 'isCarried' | 'isQuiet' | 'stale' | 'load'>, model: string | undefined,
  prior: Board | undefined, now: number, gone: readonly Gone[] = []): Board {
  const last = desk.isCarried ? undefined : prior
  desk.isCarried = true
  for (const one of last?.past ?? []) addPast(desk.past, one)
  if (last) {
    // One that the last board still has a row for lost it as the mod was loaded again.
    const shown = new Set(last.agents.map(({ id }) => id))
    desk.dropped = new Map([...gone.filter(({ row }) => !shown.has(row.id)).map(one => [one.row.id, one] as const), ...desk.dropped ?? []])
  }
  if (last?.old) desk.old = new Map([...last.old.map(id => [id, {}] as const), ...desk.old ?? []])
  // The load before this one can still add a row after that (`handOver`).
  const earlier = (prior?.agents ?? []).filter(row => !desk.seen.has(row.id) && !desk.old?.has(row.id) && !desk.dropped?.has(row.id))
  if (earlier.length) {
    // The last board's rows go before any agent seen to start since the reload.
    const since = [...desk.seen.values()]
    desk.seen.clear()
    for (const row of [...earlier, ...since]) keep(desk, row)
    for (const { id } of earlier) {
      const end = desk.ends?.get(id)
      if (end) noted(desk, id, end)
    }
  }
  const live = new Set(agents.map(agent => agent.id))
  for (const agent of [...agents].sort((a, b) => a.startTime - b.startTime)) {
    // A message can have woken one of the last board while the plugin was off.
    if (last && agent.status === 'running') woke(desk, agent.id, '', now)
    const before = desk.seen.get(agent.id)
    const old = before ?? desk.old?.get(agent.id)
    const row = rowOf({ ...agent, label: labelNow(desk, agent) }, desk.calls.get(agent.id) ?? before?.call, old?.earlier)
    // Claude Code lists an agent for a while after it ended.
    if (!before && (desk.dropped?.has(agent.id) || (desk.old?.has(agent.id) && !isWorking(row)))) continue
    if (!before) keep(desk, { ...row, started: old?.started ?? agent.startTime, ...(old?.earlier ? { earlier: old.earlier } : {}) })
    else {
      const { doing: _, ...rest } = before
      // Claude Code lists a run that just ended as running for a moment more, and one that the router stopped as completed on the model it was refused.
      const isStopped = before.status === 'killed' && row.status === 'completed'
      const status = isStopped || (before.ms !== undefined && isWorking(row)) ? before.status : row.status
      // Of one that ended before its first answer it names no request, only the agent's own model.
      const isUnanswered = before.ms !== undefined && !agent.lastRequest
      desk.seen.set(agent.id, { ...rest, ...row, status, ...((isStopped || isUnanswered) && before.model ? { model: before.model } : {}), started: before.started ?? agent.startTime })
    }
  }
  // A request of one that `leaveStages` took as ended was heard, so it works on.
  for (const row of [...desk.seen.values(), ...[...desk.dropped?.values() ?? []].map(one => one.row)]) {
    if (!isStage(row) || row.status !== 'ended' || !desk.asked(row.id)?.models.length) continue
    takeBack(desk, row.id)
    keep(desk, { ...row, status: 'running' })
  }
  const rows = [...desk.seen.values()].map(({ doing, ...row }) => {
    // Claude Code keeps what an agent did last as its label, also once it ended.
    if (!isWorking(row)) return row
    // One that left the list while it ran has ended, and how is not known.
    if (!live.has(row.id) && !isStage(row)) return { ...row, status: 'ended' }
    const { effort, ...rest } = row
    const model = asksFor(desk, row.id, row.model)
    return { ...rest, ...(doing ? { doing } : {}), ...(model ? { model } : {}), ...effortShown(desk, row.id, effort) }
  })
  const old = [...desk.old?.keys() ?? []].filter(id => live.has(id) && !desk.seen.has(id))
  const on = 'on' in desk ? desk.on : prior?.on // the mod loaded again knows nothing of it at first
  return { ...(desk.load ? { load: desk.load } : {}), ...(model ? { model } : {}), ...(on ? { on } : {}), routing: desk.routing(), ...(desk.blocked && desk.routing() ? { blocked: desk.blocked } : {}), ...(rows.some(isWorking) ? { now: clockOf(rows, prior?.now, now) } : {}), agents: rows, ...(desk.past.length ? { past: desk.past } : {}), ...(old.length ? { old } : {}) }
}

/** Whether only ASCII is sure to draw: a console with no Unicode face, or a locale that is not UTF-8. */
async function plainTerminal($: EngineInterface): Promise<boolean> {
  const term = await $.env.get('TERM')
  if (term === 'dumb' || term === 'linux') return true
  if ((await $.session.info()).platform === 'windows') return !(await $.env.get('WT_SESSION')) && !(await $.env.get('TERM_PROGRAM'))
  const locale = await $.env.get('LC_ALL') || await $.env.get('LC_CTYPE') || await $.env.get('LANG')
  return !!locale && !/utf-?8/i.test(locale)
}

/** A load of the mod lives on after the next one until its last hook has returned. What it would draw is old by then. But it alone knows of a
 *  workflow's agent whose start or end it was hearing, so the board of the next load gets that row. */
async function handOver($: EngineInterface, desk: Desk, board: Board): Promise<void> {
  const rows = new Map(board.agents.map(row => [row.id, row]))
  const late = [...desk.seen.values()].filter(row => {
    const other = rows.get(row.id)
    return isStage(row) && (other ? isWorking(other) && row.ms !== undefined : isWorking(row))
  })
  for (const row of late) rows.set(row.id, row)
  desk.seen = rows
  if (late.length) await $.state.set(BOARD, { ...board, now: board.now ?? Date.now(), agents: [...rows.values()] })
}

/** Takes in how a workflow's agent ended where the load before this one wrote that on the board. */
function takeEnds(desk: Desk, board: Board): void {
  for (const row of board.agents) {
    const mine = desk.seen.get(row.id)
    if (mine && isStage(row) && isWorking(mine) && row.ms !== undefined) keep(desk, row)
  }
}

/** What the drawings take of the routing. Each name goes in only as a plain one: a model's can come from a repository's settings. */
export type Given = {
  cap: string | null
  floor: string | null
  floorIgnored: string | null // a `min_tier` above the `max_tier`
  session: { model: string | null; effort: string | null }
  on?: string | null
  rungs: NonNullable<Routes['rungs']>
  blocked?: string
  isStill?: boolean // Claude Code's own setting asks for less motion
}

function routesOf({ cap, floor, floorIgnored, session, rungs }: Given, routes: readonly (readonly [id: string, route: Route])[], plain: boolean): Routes {
  const named = <K extends string>(key: K, value: string | undefined): Partial<Record<K, string>> => (value ? { [key]: value } as Record<K, string> : {})
  const model = plainName(session.model)
  return {
    ...named('cap', plainName(cap)), ...named('floor', plainName(floor)), ...named('ignored', plainName(floorIgnored)), ...(model ? { session: { model, ...named('effort', word(session.effort)) } } : {}),
    ...(plain ? { plain: true as const } : {}),
    rungs: rungs.filter(({ name }) => plainName(name)),
    routes: Object.fromEntries(routes.map(([id, { model, was, effort, why, reason, ran, ...run }]) => [id, { ...named('model', plainName(model)), ...named('was', plainName(was)),
      ...named('effort', word(effort)), ...named('why', why), ...named('reason', reason && tidy(reason, 400)), ...named('ran', plainName(ran)), ...run }])),
  }
}

/** A mod that was just loaded draws from now on. A clock that was put back doesn't make it older than the load before. */
export async function takeBoard($: EngineInterface, desk: Desk): Promise<void> {
  const last = await $.state.get(BOARD).then(({ value }) => value?.load, () => undefined)
  if (last && last >= (desk.load ?? 0)) desk.load = last + 1
}

/** Reads the agents as they stand now. A failure leaves the last board up. */
export async function snapshot($: EngineInterface, desk: Desk): Promise<Board | undefined> {
  try {
    const [agents, model, prior, gone] = await Promise.all([$.agent.list(), $.session.model(), $.state.get(BOARD), desk.isCarried ? undefined : $.state.get(GONE)])
    const held = desk.cleared ? undefined : prior.value
    if (held?.load && held.load > (desk.load ?? 0)) {
      await handOver($, desk, held)
      return undefined
    }
    const heldText = JSON.stringify(held)
    if (held && desk.sent.board && heldText !== desk.sent.board) takeEnds(desk, held)
    const board = boardOf(agents, desk, plainName(desk.own ? desk.own(model) : model), held, Date.now(), gone?.value)
    const dropped = [...desk.dropped?.values() ?? []]
    const kept = JSON.stringify(dropped)
    if (kept !== (desk.sent.gone ?? '[]')) {
      await $.state.set(GONE, dropped)
      desk.sent.gone = kept
    }
    const text = JSON.stringify(board)
    if (text !== heldText) {
      await $.state.set(BOARD, board)
      desk.sent.board = text
      desk.cleared = false
    }
    return board
  } catch {
    return undefined
  }
}

/** The plugin is turned off, and maybe on again. A workflow's agent can end in between with nothing to tell of it, so on the last board
 *  each has ended, until a request of it is heard again. */
export async function leaveStages($: EngineInterface): Promise<void> {
  try {
    const { value } = await $.state.get(BOARD)
    if (value) await $.state.set(BOARD, { ...value, agents: value.agents.map(row => (isStage(row) && isWorking(row) ? { ...row, status: 'ended' } : row)) })
  } catch {}
}

/** Hands the drawings the routing, where the calls went, and the agents. */
export async function publish($: EngineInterface, desk: Desk, given: Given): Promise<Board | undefined> {
  Object.assign(desk, { blocked: given.blocked, on: plainName(given.on) })
  try {
    desk.plain ??= await plainTerminal($)
    desk.isColorless ??= !!(await $.env.get('NO_COLOR'))
    const { value: held } = await $.state.get(ROUTES)
    // A reload of the mod starts with no routes, and what it drew before still stands.
    if (desk.sent.routes === undefined && !desk.cleared) for (const [id, route] of Object.entries(held?.routes ?? {})) if (!desk.routes.has(id)) desk.routes.set(id, route)
    // The line under a call names the model and the effort its agent runs at now, as the pane does.
    for (const row of desk.seen.values()) {
      const route = isWorking(row) ? routeOf(desk, row.call) : undefined
      if (!route) continue
      const [ran, { effort }] = [asksFor(desk, row.id, route.ran), effortShown(desk, row.id, route.effort)]
      if (ran) route.ran = ran
      if (effort) route.effort = effort
      else delete route.effort
    }
    const drawn = new Set([...desk.seen.values()].map(({ call }) => call))
    const shown = [...[...desk.routes].filter(([id], at) => at >= desk.routes.size - SHOWN || drawn.has(id)), ...[...desk.stages ?? []].filter(([id]) => drawn.has(id))]
    const view = { ...routesOf(given, shown, desk.plain), ...(desk.isColorless ? { colorless: true as const } : {}), ...(given.isStill ? { still: true as const } : {}) }
    const text = JSON.stringify(view)
    // One that says the same redraws nothing. An atom that holds nothing takes it again: each session has its own, and a write just before a
    // clear switches the session went to the old one.
    if (held === undefined || text !== desk.sent.routes) {
      await $.state.set(ROUTES, view)
      desk.sent.routes = text
    }
  } catch {}
  return snapshot($, desk)
}

/** The pane opens with each session, unless the person closed it in this window before the mod was loaded again. Opened unasked, it waits undrawn on a
 *  narrow terminal. */
export async function openAtStart($: EngineInterface, desk: Desk): Promise<void> {
  try {
    desk.isClosed ??= await $.state.get(CLOSED).then(({ value }) => value?.isClosed, () => undefined)
    if (!desk.isClosed) {
      await $.ui.open({ id: PANE, title: TITLE })
      await snapshot($, desk)
    }
  } catch {}
  desk.isOpened = true
  if (await $.store.get(FOR_ALL).catch(() => {}) !== undefined) await saves(() => $.store.delete(FOR_ALL))
}

/** Whether the person has the pane closed. It holds for this window alone: `$.state` has it for the next load of the mod, and gets it again once
 *  another conversation stands here. */
export async function keepClosed($: EngineInterface, desk: Desk, isClosed = desk.isClosed): Promise<void> {
  desk.isClosed = isClosed
  if (isClosed !== undefined) await $.state.set(CLOSED, { isClosed }).catch(() => {})
}

/** Unfolds one agent in the pane, or folds it again. */
export async function unfold($: EngineInterface, id: string): Promise<void> {
  const { value } = await $.state.get(UNFOLDED)
  await $.state.set(UNFOLDED, { ...value, id: value?.id === id ? null : id })
}

/** Opens a group of earlier agents in the pane, or closes it again. */
export async function openGroup($: EngineInterface, key: string, isDesktop = false): Promise<void> {
  const { value } = await $.state.get(UNFOLDED)
  const isOpen = value?.group !== key
  await $.state.set(UNFOLDED, { id: null, ...value, group: isOpen ? key : null })
  if (!isOpen) return // else most of its agents would stand below the list's edge
  const toGroup = (): Promise<unknown> => $.ui.scroll({ in: PANE, to: { key }, block: 'start' }).catch(() => {})
  if (!isDesktop) return void await toGroup()
  // Claude Code scrolls no further than the height the app last told it, and the app tells a new one only once the pane has moved.
  // So the pane goes to its end as the group is drawn, then to the group, and there again where the first try came too soon.
  $.clock.after(100, () => { $.ui.scroll({ in: PANE, to: 'end' }).catch(() => {}) })
  for (const ms of [200, 400]) $.clock.after(ms, () => { void toGroup() })
}

/** The person has seen how these agents ended, so they go among the others that are over. */
export async function putAway($: EngineInterface, sights: readonly string[]): Promise<void> {
  const { value } = await $.state.get(UNFOLDED)
  await $.state.set(UNFOLDED, { id: null, ...value, seen: [...new Set([...value?.seen ?? [], ...sights])].slice(-KEPT_SEEN) })
}

/** Keeps the focus on the button that was pressed. Claude Code holds it at the n-th button of the pane, and what a press changes can put more or fewer
 *  agents in front, so that the next Enter would press another one. `key` is one that only the next drawing has: Claude Code waits for that. */
export function focusOn($: EngineInterface, key: string): void {
  $.ui.focus({ requestId: PANE, key }).catch(() => {})
}

/** Closes the pane for its own button. */
export async function shut($: EngineInterface, desk: Desk): Promise<void> {
  await $.ui.close({ id: PANE }).catch(() => {})
  await keepClosed($, desk, true)
}

/** Whether the pane is on the screen. One that waits undrawn on a narrow terminal is not. */
export async function isUp($: EngineInterface): Promise<boolean> {
  return (await $.ui.panes()).some(({ id, isPlaced }) => id === PANE && isPlaced)
}

/** Opens the pane for the person, at any width. */
async function show($: EngineInterface, desk: Desk): Promise<UiOpenResult> {
  const opened = await $.ui.open({ id: PANE, title: TITLE })
  await snapshot($, desk)
  await keepClosed($, desk, false)
  $.ui.invalidate('ui.render') // an app can show a pane from its own memory, which draws nothing
  return opened
}

const NO_PANE = "The pane can't open here."
/** Opens the pane for the button above the prompt. */
export async function bringBack($: EngineInterface, desk: Desk): Promise<void> {
  await show($, desk).catch(() => { $.ui.toast(NO_PANE) })
}

/** /model-router view: closes the pane when it is drawn, else opens it, which draws one that waits. Answers the line the person reads. */
export async function toggle($: EngineInterface, desk: Desk): Promise<string> {
  try {
    if (await isUp($)) {
      await $.ui.close({ id: PANE })
      await keepClosed($, desk, true)
      $.ui.invalidate('ui.render')
      return 'The pane is closed. `/model-router view` opens it again.'
    }
    const opened = await show($, desk)
    return opened.isPlaced ? 'The pane is open. `/model-router view` closes it.'
      : opened.reason.startsWith('no-surface') ? 'There is nothing here to draw the pane in, as in a `claude -p` run. It shows in a terminal or an app.'
        : `The pane is open and waits for room to draw: ${opened.reason}`
  } catch {
    return NO_PANE
  }
}
