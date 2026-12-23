// One run of an agent is over: what it used, what a redo climbs from, and what Claude reads beside its report.
import type { AgentInfo, EngineInterface, ModelUsage, TurnCompleteInput } from 'claude-code'
import { movedOutside } from '../core/after'
import { later } from '../core/book'
import type { Book } from '../core/book'
import { ended, requested } from '../core/records'
import { finished, spent } from '../core/usage'
import type { Spent } from '../core/usage'
import { checked, edited, isReviewer, shellLine } from '../core/work'
import { began, noted } from './board'
import type { Desk } from './board'
import { edit, effortNow, look, loopOf, switches } from './live'
import type { Live, Loop } from './live'
import { ranAt } from './spawns'
import { count } from './storage'

type Used = ModelUsage & { model: string }
type End = TurnCompleteInput & { agentId: string }
/** How a run that ended so stands in Claude Code's own list. */
const STATUS = { answer: 'completed', aborted: 'killed', refusal: 'failed', error: 'failed' } as const

const total = (used: ModelUsage): number => used.input_tokens + used.output_tokens + used.cache_read_input_tokens + used.cache_creation_input_tokens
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

/** Takes what each agent used before this load of the mod as counted, but for one still on its first run, which nothing has counted. */
export async function takeStock($: EngineInterface, live: Live): Promise<void> {
  for (const agent of await agents($)) {
    if (!agent.usage?.length || live.loops.has(agent.id)) continue
    const loop = loopOf(live, agent.id)
    const isFirst = agent.taskStatus === 'running' && Object.hasOwn(live.book.runs.out, agent.id)
    Object.assign(loop, { agent: agent.type, spent: isFirst ? null : spentOf(agent.usage, agent.cost, false), isCounted: agent.status !== 'running' })
  }
}

/** The conversation ends, and with it Claude Code's figures: what the agents still at work used so far is counted now. As the session
 *  closes (`isLast`) Claude Code lists no agent any more, so there what it listed after the last answer counts, and an answer that still comes
 *  finds that as it stands and adds nothing. Gives what it read. */
export async function countSoFar($: EngineInterface, live: Live, isLast: boolean): Promise<readonly AgentInfo[]> {
  const [listed, plan] = await Promise.all([agents($), onPlan($)])
  for (const [id, loop] of live.loops) {
    const agent = loop.isWorking ? listed.find(one => one.id === id) ?? loop.row : undefined
    const used = agent ? figuresOf(agent, loop.summaries) : []
    if (!agent || !used.length) continue
    const [{ model = null, effort } = {}, figures] = [agent.lastRequest, spentOf(used, agent.cost, plan)]
    record($, loop, loop.agent ?? agent.type, Date.now(), model, typeof effort === 'string' ? effort : null, figures)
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
function record($: EngineInterface, loop: Loop, name: string, now: number, model: string | null, effort: string | null, figures: Spent): void {
  const [isFirst, before] = [!loop.isCounted, loop.spent]
  Object.assign(loop, { isCounted: true, spent: figures })
  void count($, now, day => spent(isFirst ? finished(day, name, model, effort) : day, name, figures, before))
}

/** One run ended. Its report reaches the main conversation after this. */
export async function runEnded($: EngineInterface, live: Live, desk: Desk, e: End): Promise<void> {
  const loop = loopOf(live, e.agentId)
  const [{ setup }, listed, plan] = await Promise.all([look($, live), agents($), onPlan($)])
  const { reg } = setup
  const now = Date.now()
  const agent = listed.find(({ id }) => id === e.agentId) ?? loop.row
  loop.row = undefined
  // Where the agent's own work ended during the run, Claude Code can start the next one before it tells of this one's end.
  const isLast = (loop.turnId ?? e.turnId) === e.turnId
  if (isLast) loop.isWorking = false
  const name = loop.agent ?? agent?.type ?? null
  const last = agent?.lastRequest
  const model = last?.model ?? loop.models.at(-1) ?? e.usage?.model ?? null
  const effort = last ? (typeof last.effort === 'string' ? last.effort : null) : effortNow(loop)
  const used = agent ? figuresOf(agent, loop.summaries) : []
  if (name && used.length) record($, loop, name, now, model, effort, spentOf(used, agent!.cost, plan))
  else if (name && e.usage) {
    const turn = spentOf([e.usage, ...(loop.summaries ? [loop.summaries] : [])], undefined, plan)
    loop.spent = null // each turn's own
    loop.summaries = null
    record($, loop, name, now, model, effort, turn)
  }

  const answered = e.reason === 'answer'
  const oneModel = new Set(loop.models.map(one => reg.family(one) ?? one)).size <= 1
  const at = ranAt(setup, model, effort)
  const { mode, cap, floor } = setup.input.options
  const waits = live.shellLine && live.book.lines.includes(live.shellLine.line) ? live.shellLine : null
  const shell = mode === 'auto' && switches(live).verifyGate ? shellLine(waits, e.agentId, loop.wrote) : null
  if (shell) live.shellLine = shell
  const lines = mode === 'auto' ? [cap || floor ? movedOutside(setup, name, loop.models) : null, shell?.line ?? null] : []
  const { startedAt, apart } = loop
  loop.apart = undefined
  const reviewed = answered && loop.hasRead && !!name && isReviewer(name)
  loop.wrote.clear()
  const saved = edit($, live, (book: Book) => {
    // Until it ended, a check of the project could cover nothing of what it changed in its own copy.
    const next = { ...book, lines: shell ? book.lines.filter(line => line !== waits?.line) : book.lines, runs: ended(at ? requested(book.runs, e.agentId, at) : book.runs, e.agentId, now, answered && oneModel),
      work: reviewed ? checked(book.work, startedAt) : apart && book.work.apart?.[apart] ? edited(book.work, now, apart) : book.work }
    return lines.reduce(later, next)
  })
  // The view comes last, so where it fails nothing of the routing's own is lost.
  // One with no call, such as a fork the person started, is known only by Claude Code's own row, which goes soon after this.
  if (isLast && agent && !desk.old?.has(e.agentId)) began(desk, e.agentId, undefined, { name: agent.description, type: agent.type, now: agent.startTime })
  if (isLast) noted(desk, e.agentId, { status: STATUS[e.reason], now, cost: agent?.cost, model, effort })
  await saved
}
