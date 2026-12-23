// An agent is about to start: its model, its effort and the note it starts with.
import type { AgentSpawnInput, AgentSpawnResult, EngineInterface } from 'claude-code'
import { counted, wanting } from '../core/book'
import type { Want } from '../core/book'
import { routeCall, runOf, taskOf } from '../core/call'
import type { Call, Routed } from '../core/call'
import { startNote } from '../core/notes'
import { lastRun, started } from '../core/records'
import type { Setup } from '../core/setup'
import { called } from '../core/usage'
import { whyOf } from '../view/why'
import { began } from './board'
import type { Desk } from './board'
import { definitionsOf, edit, look, remember, aroundOf, loopOf, OWN } from './live'
import type { Live, Sent } from './live'
import { count } from './storage'

type Spawned = AgentSpawnResult | { deny: string }
type Next = ((e: AgentSpawnInput) => Promise<Spawned>) & { trace: readonly { plugin: string; received: { model?: string } }[] }

/** Whether a later mod moved the spawn to another family than this one sent: the engine's own entry holds what core was asked for.
 *  Never throws. */
function isMovedOn({ reg }: Setup, trace: Next['trace'], sent: string | undefined): boolean {
  try {
    const asked = trace.find(entry => entry.plugin === 'engine')?.received?.model
    return typeof asked === 'string' && (reg.family(asked) ?? asked) !== (reg.family(sent) ?? sent)
  } catch {
    return false
  }
}

/** The exact model the caller or the agent named, where the call keeps it: its failure says nothing of the family's alias. */
function versionOf({ reg }: Setup, { decision, facts, sent }: Routed, runsOn: string | null): string | null {
  const named = facts.toolInput.model || facts.definition?.model
  if (typeof named !== 'string' || !runsOn || (decision.action === 'rewrite' && sent !== named) || reg.family(named) !== runsOn) return null
  return named.toLowerCase() === runsOn || reg.data.aliases.get(named.toLowerCase()) === runsOn ? null : named
}

async function callOf($: EngineInterface, live: Live, e: AgentSpawnInput): Promise<{ call: Call; found: Awaited<ReturnType<typeof look>> }> {
  const found = await look($, live, { parent: e.parentModel, isNested: !!e.parentAgentId })
  const agent = e.subagentType
  const kind = e.workflow ? 'workflow' : e.isTeammate ? 'teammate' : 'subagent'
  const effort = live.named.get(e.tool_use_id)
  const toolInput = { subagent_type: agent, prompt: e.prompt, description: e.description, ...(e.model ? { model: e.model } : {}), ...(effort ? { effort } : {}) }
  // A workflow stage and a teammate can have a role no file defines.
  const definition = kind === 'subagent' || live.offers.has(agent) || OWN.includes(agent) ? (await definitionsOf($, live, [agent])).get(agent)! : null
  const spawner = e.parentAgentId ? loopOf(live, e.parentAgentId).effort : null
  return { found, call: { agent, toolInput, definition, kind, ...aroundOf(live, found.world, spawner), last: lastRun(live.book.runs, taskOf(agent, toolInput), found.now) } }
}

/** Starts the agent on the model the router picks. A fork runs on its conversation's model and a resumed run on its first run's, whatever
 *  a hook sends, so both go through as they are, and each request of theirs is held on its own. */
export async function spawn($: EngineInterface, live: Live, desk: Desk, e: AgentSpawnInput, next: Next): Promise<Spawned> {
  if (e.fork || e.resume) return next(e)
  const { call, found: { world, setup, marks, now } } = await callOf($, live, e)
  if (world.options.mode !== 'auto') return next(e)
  const routed = routeCall(setup, call)
  const { decision, answer } = routed
  const isChanged = decision.action === 'rewrite'
  void count($, now, day => called(day, { agent: call.agent, level: decision.level, changed: isChanged, redoes: decision.escalatedFrom, held: decision.held }))
  void edit($, live, book => counted(book, isChanged, !!decision.escalatedFrom))
  if (answer?.deny !== undefined) return { deny: answer.deny }

  const model = answer?.dropModel ? undefined : answer?.model ?? e.model
  const said = startNote(call.agent, world.options.verifyGate)
  const prompt = said ? `${e.prompt}\n\n${said}` : e.prompt
  const want: Want | null = answer?.effort ? { effort: answer.effort, raiseOnly: !!e.workflow } : null
  const run = runOf(setup, routed)
  // The agent's first request can go out before its id is known here, so the prompt it starts with finds what it should run at.
  const waiting = live.waiting.get(prompt) ?? []
  live.waiting.set(prompt, waiting)
  waiting.push(want)
  try {
    // The model stays on the call as undefined, since the engine puts back a key that a hook leaves out.
    const done = await next({ ...e, prompt, ...(model === e.model ? {} : { model }) })
    const { agentId } = done.deny === undefined ? done : { agentId: undefined }
    // A workflow's id is shared by all of its agents, so it can't tell one call from another.
    const id = e.workflow ? '' : e.tool_use_id
    if (id) {
      const sent: Sent = { call, asked: run.model ?? null, was: decision.was,
        version: versionOf(setup, routed, run.model ?? null), isMoved: isMovedOn(setup, next.trace, model), ...(answer?.note ? { note: answer.note } : {}) }
      remember(live.sent, id, sent)
      const why = whyOf(setup, decision, marks, now)
      remember(desk.routes, id, { ...(run.model ? { model: run.model } : {}), ...(decision.was ? { was: decision.was } : {}),
        ...(run.effort ? { effort: run.effort } : {}), ...(why ? { why } : {}), reason: decision.reason })
    }
    if (agentId) {
      loopOf(live, agentId).agent = call.agent
      if (id) remember(live.calls, agentId, id)
      if (live.isInteractive) began(desk, agentId, id || undefined, { name: e.description, type: call.agent, now })
      void edit($, live, book => ({ ...(want ? wanting(book, agentId, want) : book),
        // A stage is never redone, and a fan-out of them would push out the runs that can be.
        runs: e.workflow ? book.runs : started(book.runs, agentId, { ...run, task: taskOf(call.agent, call.toolInput) }) }))
    }
    return done
  } finally {
    waiting.splice(waiting.indexOf(want), 1)
    if (!waiting.length) live.waiting.delete(prompt)
  }
}

/** The effort of an agent whose first run starts before its spawn has said its id: what every spawn under way with that prompt got. */
export function firstWant($: EngineInterface, live: Live, agentId: string, prompt: string): void {
  const [want, ...others] = live.book.wants[agentId] ? [] : live.waiting.get(prompt) ?? []
  if (want && others.every(other => other?.effort === want.effort && other.raiseOnly === want.raiseOnly)) void edit($, live, book => wanting(book, agentId, want))
}

/** What a run ran at, as its last request carried it, for the redo that may follow. */
export function ranAt({ reg }: Setup, model: string | null, effort: string | null) {
  const family = reg.family(model)
  return family ? { model: family, effort, level: reg.rung(family, effort) } : null
}
