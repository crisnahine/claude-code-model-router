// An agent is about to start: its model, its effort and the note it starts with.
import type { AgentSpawnInput, AgentSpawnResult, ClassicResultOf, EngineInterface } from 'claude-code'
import { counted, wanting } from '../core/book'
import type { Want } from '../core/book'
import { meantOf, routeCall, runOf, taskOf } from '../core/call'
import type { Call, Routed } from '../core/call'
import { bare, inPlanMode } from '../core/ids'
import { asksIn, startsLean, together } from '../core/lean'
import type { Asks } from '../core/lean'
import { ROLE_AGENTS, skillsNote, startNote } from '../core/notes'
import { stageLeast } from '../core/pick'
import { lastRun, started } from '../core/records'
import { Setup } from '../core/setup'
import { sparedRun } from '../core/spared'
import { holdStep } from '../core/steps'
import { called } from '../core/usage'
import type { Route } from '../view/ladder'
import { whyOf } from '../view/why'
import { definitionFor } from './agents'
import { began } from './board'
import type { Desk } from './board'
import { aroundOf, edit, look, loopOf, noteRun, offerOf, ownOf, remember, saidOf, switches, wantFor } from './live'
import type { Live, Look, Sent, Start } from './live'
import { forkNote } from './names'
import { count } from './storage'

/** What a call reads under a limit where the check of it failed or took too long, so that nothing shows where the agent would run. */
export const notStarted = "Model Router: its check of this call failed or took too long, so nothing shows that this agent would run inside the max_tier or min_tier the user set, and it can't start. "
  + "Try once more. If it goes on, ask the user to look for very long files in this folder's .claude."

type Spawned = AgentSpawnResult | { deny: string }
type Next = ((e: AgentSpawnInput) => Promise<Spawned>) & { signal: AbortSignal; trace: readonly { plugin: string; received: { model?: string } }[] }

/** Whether a later mod moved the spawn to another family than this one sent: the engine's own entry holds what core was asked for. */
function isMovedOn({ reg }: Setup, trace: Next['trace'], sent: string | undefined): boolean {
  const asked = trace.find(entry => entry.plugin === 'engine')?.received.model
  return asked !== undefined && (reg.family(asked) ?? asked) !== (reg.family(sent) ?? sent)
}

const isForked = (live: Live, { parentAgentId }: AgentSpawnInput): boolean => !!parentAgentId && !!live.loops.get(parentAgentId)?.isForked

/** What the call finds from the conversation it comes from. A main one that was resumed counts as on the person's own model, but a fork takes the one that
 *  Claude Code put it on. In plan mode Claude Code names Sonnet for a main one on `opusplan` and Haiku for one on `haiku`, though its requests
 *  go out on Opus and on Sonnet, and so do those of an agent that takes over its model (measured on 2.1.358). */
async function lookFrom($: EngineInterface, live: Live, e: AgentSpawnInput): Promise<{ found: Look; from: Sent['from'] }> {
  const isNested = !!e.parentAgentId
  // One that a skill's agent starts comes from the person's own model too, where that agent does.
  const from = { parent: (isNested && !isForked(live, e)) || e.fork ? e.parentModel : ownOf(live, e.parentModel), isNested }
  const found = await look($, live, from)
  const [{ reg, input }, { model }] = [found.setup, live.turn]
  const planned = e.permissionMode === 'plan' ? inPlanMode(reg.family(e.parentModel)) : null
  if (!model || !planned || from.isNested || reg.family(model) !== planned) return { found, from }
  return { found: { ...found, setup: new Setup({ ...input, parent: model, sessionModel: model }) }, from: { ...from, parent: model } }
}

async function callOf($: EngineInterface, live: Live, e: AgentSpawnInput): Promise<{ call: Call; found: Look; from: Sent['from'] }> {
  const { found, from } = await lookFrom($, live, e)
  const agent = e.subagentType
  const kind = e.workflow ? 'workflow' : e.isTeammate ? 'teammate' : 'subagent'
  const effort = live.named.get(e.tool_use_id)
  const inherits = kind === 'workflow' && e.model?.toLowerCase() === 'inherit' // the session's model, whatever the variable for agents says (measured on 2.1.358)
  const toolInput = { subagent_type: agent, prompt: e.prompt, description: e.description, ...(e.model && !inherits ? { model: e.model } : {}), ...(effort ? { effort } : {}) }
  // A workflow stage and a teammate can have a role no file defines.
  const own = kind === 'subagent' || live.offers.has(agent) || ROLE_AGENTS.includes(agent) ? await definitionFor($, live.seen, agent, offerOf(live, agent)) : null
  const definition = inherits ? { ...own, model: null, modelUnread: false, inherits } : own
  return { found, from, call: { agent, toolInput, definition, kind, ...aroundOf(live, found.world, e.parentAgentId), last: lastRun(live.book.runs, taskOf(agent, toolInput), found.now) } }
}

/** Puts the agent that started in the pane. The agents of a workflow share its call, so each stands for its own. One that runs in the cloud
 *  has no turn here, so nothing would tell of its end. */
function shows(desk: Desk, e: AgentSpawnInput, done: Spawned, now: number): void {
  if (done.deny !== undefined || !done.agentId || (e.workflow && e.background)) return
  const { agentId, model } = done
  began(desk, agentId, e.workflow ? agentId : e.tool_use_id, { name: e.description, type: e.subagentType, model, now })
}

/** What the pane says of an agent that starts on `model`, and whose requests a limit sends on another one. */
function heldRoute(setup: Setup, model: string, held: { model: string; isOver: boolean }, reason: string): Route {
  const { cap, floor } = setup.input.options
  // A name whose model nobody can tell stands for the family that it says itself, if any.
  const ran = setup.byVariable().unranked.has(bare(model)) ? null : setup.requested(model)
  const [kind, on, name] = held.isOver ? ['cap', cap, 'max_tier'] as const : ['floor', floor, 'min_tier'] as const
  return { model: held.model, was: ran ?? setup.known(model) ?? model, why: whyOf({ because: { kind, on: on! } }), reason: `${reason}, and ${name}, ${on}, holds each of its requests` }
}

/** The same for one that no call started, such as the agent of a skill. Never throws. */
export async function noteHeld($: EngineInterface, live: Live, desk: Desk, id: string, model: string, held: { model: string; isOver: boolean }): Promise<void> {
  if (desk.calls.has(id) || desk.seen.get(id)?.call) return
  try {
    const { setup } = await look($, live)
    const call = `held ${id}`
    remember(desk.routes, call, heldRoute(setup, model, held, 'no Agent call started it'))
    remember(desk.calls, id, call)
  } catch {}
}

/** Where a fork goes: to its conversation's model, or to the one that the limits send its requests on in place of that. Where its first request would only be
 *  answered with why it stops, it doesn't start. */
async function forkRoute($: EngineInterface, live: Live, e: AgentSpawnInput): Promise<Route | { deny: string }> {
  const { found: { setup, world }, from: { parent: model } } = await lookFrom($, live, e)
  const reason = saidOf(live, setup, "a fork runs on its conversation's model")
  const held = holdStep(setup, world, { model, first: null, sent: null, again: false })
  if (held && 'answer' in held) return { deny: held.answer.replace('this agent stopped', "a fork can't start") }
  if (!held) return { model, why: saidOf(live, setup, whyOf({ because: { kind: 'caller' } })!), reason }
  return heldRoute(setup, model, held, reason)
}

/** The effort the agent's requests are to go out at, null where they go out as they are. What it takes over shows in each request, so there it is held. */
function wantOf(setup: Setup, { facts, decision, answer }: Routed): Want | null {
  const least = stageLeast(decision, facts, setup.reg, setup.settings())
  const effort = decision.isHeld ? undefined : answer?.effort ?? least
  const most = facts.takes.get(decision.model ?? decision.was ?? '')
  return effort || most ? { ...(effort ? { effort } : {}), ...(effort && (decision.isFloor || least) ? { raiseOnly: true } : {}), ...(most ? { most } : {}) } : null
}

/** Starts an agent whose requests are to go out at `want`. The first can go out before its id is known here, so the prompt it starts with finds that. */
async function startAt(live: Live, prompt: string, want: Want | null, start: () => Promise<Spawned>, asks: Asks | null = null): Promise<Spawned> {
  const waiting = live.waiting.get(prompt) ?? []
  const own: Start = { want, asks }
  live.waiting.set(prompt, waiting)
  waiting.push(own)
  try {
    return await start()
  } finally {
    waiting.splice(waiting.indexOf(own), 1)
    if (!waiting.length) live.waiting.delete(prompt)
  }
}

/** What an agent reads as it starts that no `agent.spawn` told of, since a skill runs in it. Its first turn begins before this event (measured on 2.1.358). */
export function withSkillsNote(live: Live, { agent_id, agent_type }: { agent_id: string; agent_type: string }, done: ClassicResultOf['classic.SubagentStart']): ClassicResultOf['classic.SubagentStart'] {
  const loop = live.loops.get(agent_id)
  const note = loop?.isUntold && switches(live).mode === 'auto' ? skillsNote(agent_type) : null
  if (loop) loop.isUntold = false
  return note ? { ...done, additionalContext: [...(done.additionalContext ?? []), note] } : done
}

/** Starts the agent on the model the router picks. A fork runs on its conversation's model and a resumed run on its first run's, whatever
 *  a hook sends, so both go through as they are, and each request of theirs is held on its own. */
export async function spawn($: EngineInterface, live: Live, desk: Desk, e: AgentSpawnInput, next: Next): Promise<Spawned> {
  if (e.resume) {
    // One that a message continues takes over this turn's effort. One that Claude Code wakes, since what it waited for is done or a message came as it
    // ended, has no call. With `-p` it runs at that of the turn that started it, and in a terminal at the session's (measured on 2.1.355 and 2.1.358).
    const { agentId } = e.resume
    const turn = e.tool_use_id ? live.turn : live.loops.get(agentId)?.turn
    loopOf(live, agentId).isUntold = false // its first run read what there was to read
    noteRun($, live, agentId, !!turn && turn.chosen !== 'no')
    const done = await next(e)
    // A redo of its task climbs from this run too, once its last request tells what it ran at.
    if (done.deny === undefined) void edit($, live, book => ({ ...book, runs: started(book.runs, agentId, { task: taskOf(e.subagentType, { description: e.description }) }) }))
    return done
  }
  const turn = e.parentAgentId ? live.loops.get(e.parentAgentId)?.turn : live.turn
  if (e.fork) {
    const route = e.tool_use_id && switches(live).mode === 'auto' ? await forkRoute($, live, e) : null // one that a person starts has no call
    if (route && 'deny' in route) return route
    // One that an agent starts goes on at that agent's effort, or it would find none of its conversation in the prompt cache.
    const want = e.parentAgentId ? wantFor(live, e.parentAgentId) : undefined
    const said = e.parentAgentId ? '' : await forkNote($, live, desk, e.parentModel, route?.model ?? null, next.signal)
    const prompt = `${e.prompt}${said}`
    const done = await startAt(live, prompt, want ?? null, async () => {
      const done = await next(said ? { ...e, prompt } : e)
      const agentId = done.deny === undefined && done.agentId
      if (agentId) loopOf(live, agentId).turn = turn
      if (agentId && want) void edit($, live, book => wanting(book, agentId, want))
      return done
    })
    if (!route || done.deny !== undefined) return done
    remember(desk.routes, e.tool_use_id, route)
    if (done.agentId) remember(desk.calls, done.agentId, e.tool_use_id)
    shows(desk, e, done, Date.now())
    return done
  }
  const { call, from, found: { world, setup, now } } = await callOf($, live, e)
  const routed = routeCall(setup, call)
  // Without a name Claude Code would start it on the model that the resumed conversation had been moved to.
  const own = ownOf(live, e.parentModel)
  const unnamed = (!from.isNested || isForked(live, e)) && own !== e.parentModel && setup.reg.family(runOf(setup, routed).model) === setup.reg.family(own) ? own : undefined
  if (world.options.mode !== 'auto') {
    const done = await next(unnamed && !e.model ? { ...e, model: unnamed } : e)
    shows(desk, e, done, now)
    return done
  }
  const { decision, answer, isChanged: changed } = routed
  void count($, now, day => called(day, { agent: call.agent, level: decision.level, changed, redoes: decision.escalatedFrom, held: decision.held }))
  void edit($, live, book => counted(book, changed, !!decision.escalatedFrom))
  if (answer?.deny !== undefined) return { deny: answer.deny }

  const model = answer?.dropModel ? undefined : answer?.model ?? e.model
  const said = startNote(call.agent, world.options.verifyGate)
  const prompt = said ? `${e.prompt}\n\n${said}` : e.prompt
  const want = wantOf(setup, routed)
  const run = runOf(setup, routed)
  const named = model ?? unnamed
  return startAt(live, prompt, want, async () => {
    const done = await next({ ...e, prompt, ...(named === e.model ? {} : { model: named }) })
    const { agentId, model: startedOn } = done.deny === undefined ? done : { agentId: undefined, model: undefined }
    // A workflow's id is shared by all of its agents, so it can't tell one call from another.
    const id = e.workflow ? '' : e.tool_use_id
    if (id) {
      // An ID that the router itself sends in place of a family's alias stands for that alias.
      const goes = model === e.model || model === decision.version ? model : decision.model
      const sent: Sent = { ...meantOf(setup, routed, goes), call, from, was: decision.was, isMoved: isMovedOn(setup, next.trace, named), ...(e.name ? { name: e.name } : {}), ...(answer?.note ? { note: answer.note } : {}) }
      remember(live.sent, id, sent)
    }
    if (agentId) {
      Object.assign(loopOf(live, agentId), { agent: call.agent, turn, startedOn })
      void edit($, live, book => ({ ...(want ? wanting(book, agentId, want) : book),
        // A stage is never redone, and a fan-out of them would push out the runs that can be.
        runs: e.workflow ? book.runs : started(book.runs, agentId, { ...run, task: taskOf(call.agent, call.toolInput) }) }))
    }
    // The pane comes last, so where it fails nothing of the routing's own is lost.
    const spared = sparedRun(setup, call, routed, done.deny === undefined ? done.model : undefined)
    // What an alias runs on by a setting is told where the agent did start on that. An override of one version may leave the alias where it was.
    const lands = setup.reg.family(startedOn)
    const [ends, why] = [spared ? spared.model : lands && [routed.ends, routed.orElse].includes(lands) ? lands : run.model, whyOf(spared ?? decision)]
    const route: Route = { ...(ends ? { model: ends } : {}), ...(decision.was ? { was: decision.was } : {}),
      ...(run.effort ? { effort: run.effort } : {}), ...(why ? { why: saidOf(live, setup, why) } : {}), reason: saidOf(live, setup, spared?.reason ?? decision.reason) }
    if (id && done.deny === undefined) remember(desk.routes, id, route)
    if (agentId && id) remember(desk.calls, agentId, id)
    else if (agentId) remember(desk.stages ??= new Map(), agentId, route)
    shows(desk, e, done, now)
    return done
  }, startsLean(call.agent, call.kind, call.definition) ? together([asksIn(e.prompt), call.definition?.asks]) : null)
}

/** What the spawns under way with the prompt an agent's first text holds got. A workflow's agent and a teammate get theirs inside a text of
 *  Claude Code's own, with its lines indented or not. Of several that the text holds, the longest is its own. */
function waitingFor(live: Live, text: string): Start[] {
  const own = live.waiting.get(text)
  if (own) return own
  const plain = (words: string): string => words.replace(/^[ \t]+/gm, '')
  const said = plain(text)
  const held = [...live.waiting.keys()].filter(prompt => prompt.trim() && said.includes(plain(prompt)))
  return live.waiting.get(held.sort((a, b) => b.length - a.length)[0] ?? text) ?? []
}

/** What holds for an agent whose first run starts before its spawn has said its id: what its prompt finds, where every spawn with it got the same. */
export function firstRun($: EngineInterface, live: Live, agentId: string, text: string): void {
  const starts = waitingFor(live, text)
  const loop = loopOf(live, agentId)
  loop.isUntold ??= !starts.length && !loop.isOld
  const asks = starts.flatMap(({ asks }) => asks ?? [])
  if (asks.length && asks.length === starts.length) loopOf(live, agentId).asks = together(asks)
  const [want, ...others] = live.book.wants[agentId] ? [] : starts.map(({ want }) => want)
  if (want && others.every(other => other?.effort === want.effort && other?.raiseOnly === want.raiseOnly && other?.most === want.most)) void edit($, live, book => wanting(book, agentId, want))
}

/** What a run ran at, as Claude Code lists its last request, for the redo that may follow. The list names the model that answered (measured on 2.1.358). */
export function ranAt({ reg }: Setup, model: string | null, effort: string | null) {
  const family = reg.family(model)
  return family ? { model: family, effort, level: reg.rung(family, effort) } : null
}
