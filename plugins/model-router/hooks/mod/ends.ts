// One run of an agent is over: what it used, what a redo climbs from, and what Claude reads beside its report.
import type { AgentInfo, EngineInterface, ModelUsage, TurnCompleteInput } from 'claude-code'
import { movedOutside } from '../core/after'
import { later } from '../core/book'
import type { Book } from '../core/book'
import { ended, requested } from '../core/records'
import { finished, spent } from '../core/usage'
import type { Spent } from '../core/usage'
import { checked, isReviewer, shellNote } from '../core/work'
import { noted } from './board'
import type { Desk } from './board'
import { edit, look, loopOf, switches } from './live'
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

async function agents($: EngineInterface): Promise<readonly AgentInfo[]> {
  return $.agent.list().catch(() => [])
}

/** Whether the session is on a plan with windows of its own; a gateway's spend limit is no plan. */
async function onPlan($: EngineInterface): Promise<boolean> {
  return $.session.usage().then(({ rateLimits }) => !!rateLimits?.some(({ kind }) => kind === 'five_hour' || kind === 'seven_day'), () => false)
}

/** Takes what each agent used before this load of the mod as counted. */
export async function takeStock($: EngineInterface, live: Live): Promise<void> {
  for (const agent of await agents($)) {
    if (!agent.usage?.length || live.loops.has(agent.id)) continue
    const loop = loopOf(live, agent.id)
    Object.assign(loop, { agent: agent.type, spent: spentOf(agent.usage, agent.cost, false), isCounted: agent.status !== 'running' })
  }
}

/** Drops the runs of agents that are gone, such as those of a process this conversation was resumed from. */
export async function dropGone($: EngineInterface, live: Live): Promise<void> {
  const out = Object.keys(live.book.runs.out) // one that starts during the read may not be listed yet
  const listed = out.length ? await $.agent.list().catch(() => null) : null
  if (!listed) return
  const working = new Set(listed.filter(({ taskStatus }) => taskStatus === 'running' || taskStatus === 'pending').map(({ id }) => id))
  const gone = out.filter(id => !working.has(id))
  if (gone.length) void edit($, live, book => ({ ...book, runs: gone.reduce((runs, id) => ended(runs, id, 0, false), book.runs) }))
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
  const agent = listed.find(({ id }) => id === e.agentId)
  const name = loop.agent ?? agent?.type ?? null
  const last = agent?.lastRequest
  const model = last?.model ?? loop.models.at(-1) ?? e.usage?.model ?? null
  const effort = last ? (typeof last.effort === 'string' ? last.effort : null) : loop.effort
  const used = agent ? figuresOf(agent, loop.summaries) : []
  if (name && used.length) record($, loop, name, now, model, effort, spentOf(used, agent!.cost, plan))
  else if (name && e.usage) {
    const turn = spentOf([e.usage, ...(loop.summaries ? [loop.summaries] : [])], undefined, plan)
    loop.spent = null // each turn's own
    loop.summaries = null
    record($, loop, name, now, model, effort, turn)
  }
  noted(desk, e.agentId, { status: STATUS[e.reason], now, cost: agent?.cost, model, effort })

  const answered = e.reason === 'answer'
  const oneModel = new Set(loop.models.map(one => reg.family(one) ?? one)).size <= 1
  const at = ranAt(setup, model, effort)
  const { mode, cap, floor } = setup.input.options
  const lines = mode === 'auto' ? [cap || floor ? movedOutside(setup, name, loop.models) : null, switches(live).verifyGate ? shellNote(e.agentId, [...loop.wrote]) : null] : []
  const { startedAt } = loop
  const reviewed = answered && loop.hasRead && !!name && isReviewer(name)
  loop.wrote.clear()
  await edit($, live, (book: Book) => {
    const next = { ...book, runs: ended(at ? requested(book.runs, e.agentId, at) : book.runs, e.agentId, now, answered && oneModel),
      work: reviewed ? checked(book.work, startedAt) : book.work }
    return lines.reduce(later, next)
  })
}
