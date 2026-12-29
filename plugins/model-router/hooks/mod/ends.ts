// One run of an agent is over: what it used, what a redo climbs from, and what Claude reads beside its report.
import { update } from 'claude-code'
import type { AgentInfo, AgentReportInput, EngineInterface, ModelUsage, TurnCompleteInput } from 'claude-code'
import { movedOutside } from '../core/after'
import { later } from '../core/book'
import type { Book } from '../core/book'
import { unseenText } from '../core/notes'
import { ended, requested } from '../core/records'
import type { Setup } from '../core/setup'
import { finished, runFailed, spent } from '../core/usage'
import type { Spent } from '../core/usage'
import { checked, edited, isReviewer, shellLine } from '../core/work'
import { began, noted } from './board'
import type { Desk } from './board'
import { forget } from './lean'
import { AGENTS, edit, effortNow, look, loopOf, newRun, switches } from './live'
import type { Live, Loop, Run } from './live'
import { total } from './requests'
import { ranAt } from './spawns'
import { count } from './storage'

const COUNTED = { plugin: 'model-router', key: 'counted' } as const
const TYPES = { plugin: 'model-router', key: 'types' } as const

type Used = ModelUsage & { model: string }
type End = TurnCompleteInput & { agentId: string }
/** How a run that ended so stands in Claude Code's own list. */
const STATUS = { answer: 'completed', aborted: 'killed', refusal: 'failed', error: 'failed' } as const

/** Claude Code's own figures for one agent, all its turns together, with the summaries this mod had made for it. */
const figuresOf = (agent: AgentInfo, summaries: Used | null): Used[] => [...(agent.usage ?? []), ...(summaries ? [summaries] : [])]

const spentOf = (used: readonly Used[], cost: AgentInfo['cost'], plan: boolean): Spent => ({
  tokens: used.reduce<Record<string, number>>((all, one) => ({ ...all, [one.model]: (all[one.model] ?? 0) + total(one) }), {}),
  usd: cost ? cost.usd : null, noPrice: !!cost?.hasUnknownPrice, plan,
})

export async function agents($: EngineInterface): Promise<readonly AgentInfo[]> {
  return $.agent.list().catch(() => [])
}

/** Whether the session is on a plan with windows of its own; a gateway's spend limit is no plan. */
async function onPlan($: EngineInterface): Promise<boolean> {
  return $.session.usage().then(({ rateLimits }) => !!rateLimits?.some(({ kind }) => kind === 'five_hour' || kind === 'seven_day'), () => false)
}

/** A table by agent with what it holds of some of them now, for the newest agents alone. */
function withNow<T>(was: Readonly<Record<string, T>> = {}, now: readonly (readonly [string, T])[]): Record<string, T> {
  const ids = new Set(now.map(([id]) => id))
  return Object.fromEntries([...Object.entries(was).filter(([id]) => !ids.has(id)), ...now].slice(-AGENTS))
}

/** Keeps what these agents had used as they were last counted, for the next load of the mod. A session's end waits for it. */
export function keepCounted($: EngineInterface, live: Live, ids: Iterable<string> = live.loops.keys()): void {
  const now = [...ids].flatMap(id => { const spent = live.loops.get(id)?.spent; return spent ? [[id, spent] as const] : [] })
  if (now.length) live.saving = live.saving.then(() => update($, COUNTED, was => withNow(was, now))).then(() => {}, () => {})
}

/** Keeps the types of these agents in the same way: of a workflow's, which Claude Code never lists, nothing tells it again. */
export function keepTypes($: EngineInterface, live: Live, ids: Iterable<string> = live.loops.keys()): void {
  const now = [...ids].flatMap(id => { const type = live.loops.get(id)?.agent; return type ? [[id, type] as const] : [] })
  if (now.length) live.saving = live.saving.then(() => update($, TYPES, was => withNow(was, now))).then(() => {}, () => {})
}

const isRunning = ({ status, taskStatus }: AgentInfo): boolean => status === 'running' || taskStatus === 'running'

/** Takes what each agent had used as an earlier load of the mod last counted it. One at work that none counted is on its first run. A clear
 *  or a quit may come before this load hears a request of one at work, so what they need of it is taken too. */
export async function takeStock($: EngineInterface, live: Live): Promise<void> {
  const kept = <T>(read: Promise<{ value?: Record<string, T> }>): Promise<Record<string, T>> => read.then(({ value = {} }) => value, () => ({}))
  const [listed, counted, types] = await Promise.all([agents($), kept<Spent>($.state.get(COUNTED)), kept<string>($.state.get(TYPES))])
  const known = (id: string): Loop => Object.assign(loopOf(live, id), { hasChanged: true, isOld: true }) // for all this load can tell
  for (const agent of listed) {
    const loop = known(agent.id)
    const isOver = !isRunning(agent)
    if (!isOver) Object.assign(loop, { isWorking: true, row: loop.row ?? agent, want: loop.want ?? live.book.wants[agent.id] })
    if (loop.isCounted) continue
    const spent = counted[agent.id] ?? (isOver && agent.usage?.length ? spentOf(agent.usage, agent.cost, false) : null)
    Object.assign(loop, { agent: loop.agent ?? agent.type, spent, isCounted: !!spent })
  }
  // Claude Code soon drops an agent that Claude waited for from its list, and a message can still wake it.
  for (const [id, spent] of Object.entries(counted)) {
    const loop = known(id)
    if (!loop.isCounted) Object.assign(loop, { spent, isCounted: true })
  }
  for (const [id, type] of Object.entries(types)) known(id).agent ??= type
}

/** Whether an agent's turn is over while its own work in the background goes on, which wakes it. */
const isWaiting = ({ status }: AgentInfo): boolean => status === 'waiting'
export const waits = (listed: readonly AgentInfo[], agentId: string): boolean => listed.some(one => one.id === agentId && isWaiting(one))

/** The conversation ends, and with it Claude Code's figures: what the agents still at work used so far is counted now. As the session
 *  closes (`isLast`) Claude Code lists no agent any more, so there what it listed after the last answer counts, and an answer that still comes
 *  finds that as it stands and adds nothing. Gives what it read. */
export async function countSoFar($: EngineInterface, live: Live, isLast: boolean): Promise<readonly AgentInfo[]> {
  const [listed, plan] = await Promise.all([agents($), onPlan($)])
  for (const [id, loop] of live.loops) {
    const agent = loop.isWorking || waits(listed, id) ? listed.find(one => one.id === id) ?? loop.row : undefined
    const used = agent ? figuresOf(agent, loop.summaries) : []
    if (!agent || !used.length) continue
    const [{ model = null, effort } = {}, figures] = [agent.lastRequest, spentOf(used, agent.cost, plan)]
    record($, live, id, loop.agent ?? agent.type, Date.now(), model, typeof effort === 'string' ? effort : null, figures)
    if (!isLast) Object.assign(loop, { spent: { ...figures, tokens: {}, usd: figures.usd === null ? null : 0 }, summaries: null, row: undefined })
  }
  return listed
}

/** Drops the runs of agents that are gone, such as those of a process this conversation was resumed from. Claude Code can start the turn
 *  with an agent's report before this mod hears that the agent's own turn is over, so an agent that just answered isn't gone yet. */
export async function dropGone($: EngineInterface, live: Live): Promise<void> {
  const out = Object.keys(live.book.runs.out) // one that starts during the read may not be listed yet
  const listed = out.length ? await $.agent.list().catch(() => null) : null
  if (!listed) return
  const working = new Set(listed.filter(({ id, taskStatus }) => taskStatus === 'running' || taskStatus === 'pending' || (taskStatus === 'completed' && live.loops.get(id)?.isWorking)).map(({ id }) => id))
  const gone = out.filter(id => !working.has(id))
  if (gone.length) void edit($, live, book => ({ ...book, runs: gone.reduce((runs, id) => ended(runs, id, 0, false), book.runs) }))
}

/** Keeps what Claude Code lists of an agent now: it drops one that Claude waited for from its list once the report is out, and every one as
 *  the session closes. */
export async function keepRow($: EngineInterface, live: Live, agentId: string): Promise<void> {
  const row = (await agents($)).find(({ id }) => id === agentId)
  if (row) loopOf(live, agentId).row = row
}

/** What the run used goes to the day's usage: Claude Code's figures, or where it lists no such agent, as for a workflow's, the turn's. */
function record($: EngineInterface, live: Live, id: string, name: string, now: number, model: string | null, effort: string | null, figures: Spent): void {
  const loop = loopOf(live, id)
  const [isFirst, before] = [!loop.isCounted, loop.spent]
  Object.assign(loop, { isCounted: true, spent: figures })
  keepCounted($, live, [id])
  void count($, now, day => spent(isFirst ? finished(day, name, model, effort) : day, name, figures, before))
}

/** What a run ran as and at, by Claude Code's own list where it has one, which tells of the agent's last request alone. */
function ranOn(loop: Loop, run: Run, agent: AgentInfo | undefined, used?: string): { name: string | null; model: string | null; effort: string | null } {
  const isLatest = run === loop.run
  const last = isLatest || !loop.run.models.length ? agent?.lastRequest : undefined
  return {
    name: loop.agent ?? agent?.type ?? null, model: last?.model ?? run.models.at(-1) ?? used ?? null,
    effort: last ? (typeof last.effort === 'string' ? last.effort : null) : isLatest ? effortNow(loop) : run.effort ?? null,
  }
}

/** Puts on the record what a run leaves: its end, for a redo to climb from, and what Claude reads beside its report. Nothing goes there
 *  twice, so its report and its end each bring what is still left. `text` is its answer, null for a run that came to none. */
function settle($: EngineInterface, live: Live, agentId: string, { setup, run, agent, used, text }: { setup: Setup; run: Run; agent: AgentInfo | undefined; used?: string; text: string | null }): Promise<void> {
  const [loop, now] = [loopOf(live, agentId), Date.now()]
  const { name, model, effort } = ranOn(loop, run, agent, used)
  const familyOf = (model: string): string => setup.ranFamily(model) ?? model
  const oneModel = new Set(run.went.map(familyOf)).size <= 1
  const at = ranAt(setup, model, effort)
  const { mode, cap, floor } = setup.input.options
  const waiting = live.shellLine && live.book.lines.includes(live.shellLine.line) ? live.shellLine : null
  const shell = mode === 'auto' && switches(live).verifyGate ? shellLine(waiting, agentId, loop.wrote) : null
  if (shell) live.shellLine = shell
  const moved = mode === 'auto' && (cap || floor) && !run.isToldMoved ? movedOutside(setup, name, run.models) : null
  // Of an agent that was at work before this load of the mod, nothing here says what was heard.
  const heard = new Set([...loop.heard ?? []].map(familyOf))
  const unheard = mode === 'auto' && loop.heard && !loop.isOld ? (agent?.usage ?? []).map(one => one.model).filter(one => !heard.has(familyOf(one))) : []
  for (const one of unheard) loop.heard!.add(one)
  const lines = [moved, unseenText(setup, name, unheard), shell?.line ?? null]
  const [{ startedAt, isFiled }, { codeAt }, isLatest] = [run, loop, run === loop.run]
  // Until it ended, a check of the project could cover nothing of what it changed in its own copy.
  const apart = loop.apart && { ...loop.apart, at: loop.apart.isBack ? loop.apart.at : now, isBack: true as const }
  // Both times stay: it can wait for its own work now, and a clear would take the record's.
  loop.apart = apart
  Object.assign(run, { isToldMoved: run.isToldMoved || !!moved, isFiled: true })
  // One that the router stopped answers with the router's words, and one out of turns with none.
  const isAnswered = text !== null && !run.isStopped
  const reviewed = isAnswered && !!text.trim() && run.hasRead && !!name && isReviewer(name)
  loop.wrote.clear()
  return edit($, live, (book: Book) => {
    const known = codeAt === undefined ? book.work : edited(book.work, codeAt) // the record began after that where the conversation was cleared
    const left = apart ? edited(known, apart.at, apart.copy) : known
    const runs = ended(at ? requested(book.runs, agentId, at) : book.runs, agentId, now, isAnswered && oneModel)
    // By an earlier run's end the agent is still out, in its next one.
    const next = { ...book, lines: shell ? book.lines.filter(line => line !== waiting?.line) : book.lines, runs: isLatest ? runs : isFiled ? book.runs : { ...runs, out: book.runs.out },
      work: reviewed ? checked(left, startedAt) : left }
    return lines.reduce(later, next)
  })
}

/** An agent's report is on its way. Claude Code waits for this, and not for the hooks on the run's end, before the one that gets it goes on. */
export async function reports($: EngineInterface, live: Live, { agentId, status, text }: AgentReportInput): Promise<void> {
  const loop = loopOf(live, agentId)
  // Nothing tells which run it is of, but one that has sent no request has nothing to report.
  const run = loop.run.models.length || loop.run.isStopped ? loop.run : loop.past.at(-1) ?? loop.run
  loop.reported ??= run
  const [{ setup }] = await Promise.all([look($, live), keepRow($, live, agentId)])
  void settle($, live, agentId, { setup, run, agent: loop.row, text: status === 'completed' ? text : null })
}

/** One run ended: what it used, how the pane shows it, and what no report left on the record. A workflow's agent and a teammate have none. */
export async function runEnded($: EngineInterface, live: Live, desk: Desk, e: End): Promise<void> {
  const loop = loopOf(live, e.agentId)
  const { spent: was } = loop
  // The next run can begin before this end is heard, where another mod above holds it, or while this function still reads.
  const run = (loop.run.turnId ?? e.turnId) === e.turnId ? loop.run : loop.past.find(({ turnId }) => turnId === e.turnId) ?? newRun()
  const [{ setup }, listed, plan] = await Promise.all([look($, live), agents($), onPlan($)])
  const now = Date.now()
  const agent = listed.find(({ id }) => id === e.agentId) ?? loop.row
  const isLast = run === loop.run
  const status = run.isStopped ? 'killed' : STATUS[e.reason]
  if (status === 'failed') void count($, now, runFailed)
  if (isLast) loop.isWorking = false, loop.row = undefined, forget(loop)
  const { name, model, effort } = ranOn(loop, run, agent, e.usage?.model)
  const used = agent ? figuresOf(agent, loop.summaries) : []
  // A /clear that came meanwhile counted this run up to here (`countSoFar`), and Claude Code starts its figures over.
  if (loop.spent && loop.spent !== was && !Object.keys(loop.spent.tokens).length) loop.summaries = null
  else if (name && used.length) record($, live, e.agentId, name, now, model, effort, spentOf(used, agent!.cost, plan))
  else if (name && e.usage) {
    const turn = spentOf([e.usage, ...(loop.summaries ? [loop.summaries] : [])], undefined, plan)
    loop.spent = null // each turn's own
    loop.summaries = null
    record($, live, e.agentId, name, now, model, effort, turn)
  }
  const saved = settle($, live, e.agentId, { setup, run, agent, used: e.usage?.model, text: e.reason === 'answer' ? e.answer : null })
  // The pane comes last, so where it fails nothing of the routing's own is lost.
  // One with no call, such as a fork the person started, is known only by Claude Code's own row, which goes soon after this.
  if (isLast && agent && !desk.old?.has(e.agentId)) began(desk, e.agentId, undefined, { name: agent.description, type: agent.type, now: agent.startTime })
  if (isLast) noted(desk, e.agentId, { status, now, cost: agent?.cost, model, effort })
  await saved
}
