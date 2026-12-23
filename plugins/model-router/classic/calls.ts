// An Agent call: its model and effort as it starts, and what its result or its failure shows of the models.
import { offerAfter, swapped } from '../hooks/core/after'
import { atResult, counted } from '../hooks/core/book'
import { routeCall, runOf, taskOf } from '../hooks/core/call'
import type { Call, Routed } from '../hooks/core/call'
import { blind, isFork } from '../hooks/core/claude'
import { VARIABLE } from '../hooks/core/limits'
import { ended, failed, isModelError, lastRun, ran, requested, started, switched } from '../hooks/core/records'
import type { Runs } from '../hooks/core/records'
import { forkHeld, needsModel } from '../hooks/core/route'
import type { Setup } from '../hooks/core/setup'
import { isDict } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import { aroundOf, look, sceneOf, seen, withMarks } from './scene'
import type { Answer, Hook, Look } from './scene'
import { kept } from './store'
import type { End, Sent, Shared } from './store'

const agentOf = (toolInput: Dict): string => String(toolInput.subagent_type || 'general-purpose')

async function callOf(hook: Hook, found: Look, toolInput: Dict): Promise<Call> {
  const agent = agentOf(toolInput)
  const { agentTeams } = found.world.options
  // A named call from the main conversation starts a teammate where agent teams are on (agent-teams.md).
  const isTeammate = agentTeams && !hook.agentId && !toolInput.isolation && typeof toolInput.name === 'string' && !!toolInput.name.trim()
  return { agent, toolInput, definition: await found.define(agent), kind: isTeammate ? 'teammate' : 'subagent', ...aroundOf(hook, found),
    last: lastRun(found.session.book.runs, taskOf(agent, toolInput), hook.now) }
}

/** Whether the exact model the router keeps runs with nothing written, which only an alias could be: the call names it, or with no limits
 *  set the agent's own file or the person's variable does. */
function runsUnwritten(setup: Setup, { facts, decision, sent }: Routed): boolean {
  const { toolInput, definition } = facts
  const { cap, floor, subagentModel } = setup.input.options
  if (!sent || !decision.model || sent !== decision.version || blind(definition)) return false
  const own = !toolInput.model && definition?.model === sent && definition.source !== 'project'
  if (!needsModel({ facts, reg: setup.reg, settings: setup.input.options })) return own || toolInput.model === sent
  const theirs = sent === subagentModel && !!definition && !definition.model && !definition.inherits && !facts.projectPins.has(VARIABLE)
  return !cap && !floor && (own || theirs)
}

/** The call's input as it goes out, whole since Claude Code takes it in place of the call's own; null where nothing changes. */
export function rewritten(setup: Setup, routed: Routed): Dict | null {
  const { decision, answer, facts: { toolInput } } = routed
  if (!answer || answer.deny !== undefined) return null
  const { model, ...rest } = toolInput
  const next: Dict = answer.dropModel ? rest
    : decision.action === 'rewrite' && decision.model && !runsUnwritten(setup, routed) ? { ...toolInput, model: decision.model } : { ...toolInput }
  if (answer.effort) next.effort = answer.effort
  return next.model === model && next.effort === toolInput.effort ? null : next
}

/** Routes one call. A fork takes no model from it, so that one is held by its conversation's alone. */
export function routed(setup: Setup, call: Call): Routed {
  const found = routeCall(setup, call)
  const held = forkHeld({ facts: found.facts, reg: setup.reg, settings: setup.input.options })
  return held ? { ...found, decision: held, answer: { deny: held.reason, effort: null } } : found
}

/** The exact model the caller or the agent named, where the call keeps it: its failure says nothing of the family's alias. */
function versionOf({ reg }: Setup, { facts, decision }: Routed, updated: Dict | null, runsOn: string | null): string | null {
  const named = facts.toolInput.model || facts.definition?.model
  if (typeof named !== 'string' || !runsOn || (updated && updated.model !== facts.toolInput.model) || decision.action === 'deny' || reg.family(named) !== runsOn) return null
  return named.toLowerCase() === runsOn || reg.data.aliases.get(named.toLowerCase()) === runsOn ? null : named
}

/** An agent is about to start. */
export async function beforeAgent(hook: Hook): Promise<Answer> {
  const { input: { tool_input: toolInput, tool_use_id }, store } = hook
  if (!isDict(toolInput)) return null
  const found = await look(hook)
  const { setup, world } = found
  if (world.options.mode !== 'auto') return null
  const call = await callOf(hook, found, toolInput)
  const route = routed(setup, call)
  const { decision, answer } = route
  const updated = rewritten(setup, route)
  const run = runOf(setup, route)
  const id = typeof tool_use_id === 'string' ? tool_use_id : ''
  await store.edit(was => {
    const now = { ...seen(hook, was), book: counted(was.book, !!updated, !!decision.escalatedFrom) }
    if (answer?.deny !== undefined || !id) return now
    const { model, effort } = toolInput
    const sent = { asked: run.model ?? null, was: decision.was,
      version: versionOf(setup, route, updated, run.model ?? null), given: { ...(model ? { model } : {}), ...(effort ? { effort } : {}) } }
    // The agent's id is known once the call answers; until then its run goes by the call's.
    const runs = isFork(call.agent, call.definition) ? now.book.runs : started(now.book.runs, id, { ...run, task: taskOf(call.agent, toolInput) })
    return { ...now, book: { ...now.book, runs }, sent: kept(now.sent, id, sent) }
  })
  if (answer?.deny !== undefined) return { deny: answer.deny }
  return { ...(updated ? { updated } : {}), ...(answer?.note ? { said: [answer.note] } : {}) }
}

/** The run on record under the call's id goes on under the agent's, and ends where the agent has stopped. */
function settle(runs: Runs, call: string, agentId: string, end: End | undefined, isBack: boolean, now: number): Runs {
  const { [call]: run, ...out } = runs.out
  if (!run) return runs
  const next = started({ ...runs, out }, agentId, run)
  if (!end && !isBack) return next
  return ended(end?.ran ? requested(next, agentId, end.ran) : next, agentId, end?.at ?? now, end?.answered ?? true)
}

/** What the model an agent runs on shows of the one it was meant for. */
function judged(shared: Shared, { setup, world }: Look, { asked, was }: Sent, ranAs: string, now: number): Shared {
  const family = setup.reg.family(ranAs, false)
  if (!asked || !family || world.options.force) return shared
  const marks = ran(shared.marks, asked, ranAs, family, now, was)
  return marks === shared.marks ? shared : { ...shared, marks }
}

/** An Agent call answered: with the agent's report, or for one in the background as it starts. */
export async function afterAgent(hook: Hook): Promise<Answer> {
  const { input: { tool_input, tool_response, tool_use_id }, store, now, agentId: caller } = hook
  const result = isDict(tool_response) ? tool_response : {}
  const call = String(tool_use_id)
  const found = await look(hook)
  if (found.world.options.mode !== 'auto') return null
  const sent = found.session.sent[call]
  const models = switched(Array.isArray(result.modelsUsed) ? result.modelsUsed : [])
  if (sent && typeof result.resolvedModel === 'string' && !models.length) {
    const ranAs = result.resolvedModel
    await store.editShared(was => judged(was, found, sent, ranAs, now))
  }
  const own = models.length ? [swapped(models)] : []
  const isBack = result.status === 'completed'
  const scene = caller ? null : await sceneOf(hook, found)
  let said: string[] = []
  await store.edit(was => {
    const { [call]: _, ...rest } = was.sent
    const agentId = typeof result.agentId === 'string' ? result.agentId : call
    const book = { ...was.book, runs: settle(was.book.runs, call, agentId, was.ends[agentId], isBack, now) }
    // A nested agent's report goes to the agent that asked for it.
    const done = scene ? atResult(book, scene, { agent: agentOf(isDict(tool_input) ? tool_input : {}), isBack }) : { book, said: [] }
    said = done.said
    return { ...seen(hook, was), sent: rest, book: done.book }
  })
  return { said: [...own, ...said] }
}

/** An Agent call failed: where that was its model, the health it leaves and another model for it. */
export async function afterFailure(hook: Hook): Promise<Answer> {
  const { input: { tool_input: toolInput, tool_use_id, error }, store, now } = hook
  const call = String(tool_use_id)
  const { sent: { [call]: sent } } = await store.edit(was => {
    const { [call]: _, ...out } = was.book.runs.out
    return call in was.book.runs.out ? { ...was, book: { ...was.book, runs: { ...was.book.runs, out } } } : was
  })
  if (!sent?.asked || sent.version || typeof error !== 'string' || !isModelError(error) || !isDict(toolInput)) return null
  const { asked, given } = sent
  const found = await look(hook)
  if (found.world.options.mode !== 'auto') return null
  const { marks } = await store.editShared(was => ({ ...was, marks: failed(was.marks, asked, error, now) }))
  const { model: _model, effort: _effort, ...rest } = toolInput
  const offer = offerAfter(withMarks(found, marks, now), await callOf(hook, found, { ...rest, ...given }), asked, (marks[asked]?.fails ?? 0) >= 2)
  return offer ? { said: [offer] } : null
}

/** A Workflow call answered. */
export async function afterWorkflow(hook: Hook): Promise<Answer> {
  if (hook.agentId) return null
  const scene = await sceneOf(hook, await look(hook))
  let said: string[] = []
  await hook.store.edit(was => {
    const done = atResult(was.book, scene, { agent: null, isBack: false })
    said = done.said
    return { ...seen(hook, was), book: done.book }
  })
  return { said }
}
