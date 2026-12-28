// An Agent call: its model and effort as it starts, and what its result or its failure shows of the models.
import { isOfOne, movedOutside, offerAfter, ranOn, swapped } from '../hooks/core/after'
import { atBrief, counted, later, owed } from '../hooks/core/book'
import { markedRedo, meantOf, routeCall, runOf, runsUnwritten, taskOf } from '../hooks/core/call'
import type { Call, Routed } from '../hooks/core/call'
import { isFork } from '../hooks/core/claude'
import { above } from '../hooks/core/levels'
import { ended, failed, isModelError, lastRun, markedAt, marksAt, ran, reported, requested, sentFor, started, switched, without } from '../hooks/core/records'
import type { Runs } from '../hooks/core/records'
import { forkHeld } from '../hooks/core/route'
import type { Setup } from '../hooks/core/setup'
import { BRIEFS } from '../hooks/core/notes'
import { isDict } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import { isUnwarned } from '../hooks/core/work'
import { askedIn, failedIn, late, logOf, TAIL } from './log'
import { endsUntold, strayOf } from './runs'
import { aroundOf, look, lookOwn, seen, withMarks } from './scene'
import type { Answer, Hook, Look } from './scene'
import { kept } from './store'
import type { End, Sent, Session } from './store'

/** The agent a call names, as it is written there. */
export const agentOf = (toolInput: Dict): string => String(toolInput.subagent_type || 'general-purpose')

async function callOf(hook: Hook, found: Look, toolInput: Dict): Promise<Call> {
  const agent = await found.nameOf(agentOf(toolInput))
  const { agentTeams } = found.world.options
  // A named call from the main conversation starts a teammate where agent teams are on (agent-teams.md), but not in a `-p` run (measured).
  const isTeammate = agentTeams && !hook.host.env.CLAUDE_CODE_ENTRYPOINT?.startsWith('sdk') && !hook.agentId && !toolInput.isolation && typeof toolInput.name === 'string' && !!toolInput.name.trim()
  return { agent, toolInput, definition: await found.define(agent), kind: isTeammate ? 'teammate' : 'subagent', ...aroundOf(hook, found),
    last: lastRun(found.session.book.runs, taskOf(agent, toolInput), hook.now) }
}

/** The call's input as it goes out, whole since Claude Code takes it in place of the call's own; null where nothing changes. */
export function rewritten(setup: Setup, routed: Pick<Routed, 'facts' | 'decision' | 'answer'>): Dict | null {
  const { decision, answer, facts: { toolInput } } = routed
  if (!answer || answer.deny !== undefined) return null
  const { model, ...rest } = toolInput
  const next: Dict = answer.dropModel ? rest
    : decision.action === 'rewrite' && decision.model && !runsUnwritten(setup, routed.facts, decision) ? { ...toolInput, model: decision.model } : { ...toolInput }
  if (answer.effort) next.effort = answer.effort
  return next.model === model && next.effort === toolInput.effort ? null : next
}

/** Routes one call. A fork takes no model from it, so that one is held by its conversation's alone. */
export function routed(setup: Setup, call: Call): Routed {
  const found = routeCall(setup, call)
  const held = forkHeld({ facts: { ...found.facts, parent: setup.renamed() ?? found.facts.parent }, reg: setup.reg, settings: setup.input.options }, !!setup.input.parent, !!setup.inside().length)
  return held ? { ...found, decision: held, answer: { deny: held.reason, effort: null }, ends: null, isChanged: true } : found
}

/** The same with the turn on record as one whose effort may be somebody's, where the person asked for more thinking in it or nothing tells. Read only
 *  where an agent of this call would be held. */
async function withWord(hook: Hook, found: Look): Promise<Look> {
  const { agentId, effort, store, input: { prompt_id: prompt, tool_use_id, transcript_path } } = hook
  if (agentId || typeof prompt !== 'string' || found.session.turn?.prompt === prompt || !above(effort, found.world.options.agentEffort)) return found
  if (await late(() => askedIn(transcript_path, prompt, tool_use_id), asked => asked !== undefined) === false) return found
  return { ...found, session: await store.edit(was => ({ ...was, turn: { prompt, effort: null } })) }
}

/** An agent is about to start. */
export async function beforeAgent(hook: Hook): Promise<Answer> {
  const { input: { tool_input: toolInput, tool_use_id }, store } = hook
  if (!isDict(toolInput)) return null
  const plain = await lookOwn(hook)
  const { setup, world } = plain
  if (world.options.mode !== 'auto') return null
  const found = await withWord(hook, plain)
  const call = await callOf(hook, found, toolInput)
  const route = routed(setup, call)
  const { decision, answer } = route
  const updated = rewritten(setup, route)
  const run = runOf(setup, route)
  const id = String(tool_use_id)
  await store.edit(was => {
    const now = { ...seen(hook, was), book: counted(was.book, route.isChanged, !!decision.escalatedFrom) }
    if (answer?.deny !== undefined) return now
    const { name, model, effort } = toolInput
    const given = { subagent_type: call.agent, name, ...(model ? { model } : {}), ...(effort ? { effort } : {}), ...(markedRedo(toolInput) ? { description: 'Redo:' } : {}) }
    const sent = { ...meantOf(setup, route, (updated ?? toolInput).model), was: decision.was, given, ...(world.options.cap ? { cap: world.options.cap } : {}), ...(answer?.note ? { note: answer.note } : {}) }
    // The agent's id is known once the call answers; until then its run goes by the call's.
    const runs = isFork(call.agent, call.definition) ? now.book.runs : started(now.book.runs, id, { ...run, task: taskOf(call.agent, toolInput) })
    return { ...now, book: { ...now.book, runs }, sent: kept(now.sent, id, sent) }
  })
  if (answer?.deny !== undefined) return { deny: answer.deny }
  return updated ? { updated } : {}
}

/** The run on record under the call's id goes on under the agent's, and ends where the agent has stopped. */
function settle(runs: Runs, call: string, agentId: string, end: End | undefined, isBack: boolean, now: number): Runs {
  const { [call]: run, ...out } = runs.out
  if (!run) return runs
  const next = started({ ...runs, out }, agentId, run)
  if (!end && !isBack) return next
  return ended(end?.ran ? requested(next, agentId, end.ran) : next, agentId, end?.at ?? now, end?.answered ?? true)
}

/** The calls on record as under way that started no agent, by the conversation's transcript: no hook tells of one that another hook or a permission
 *  rule refused after ours. It is read only where such a call may keep back the word on a missing check. */
export async function neverStarted({ input }: Hook, { book, sent }: Session): Promise<string[]> {
  const calls = isUnwarned(book.work) ? Object.keys(book.runs.out).filter(id => Object.hasOwn(sent, id)) : []
  const failed = calls.length ? failedIn(await logOf(input.transcript_path, 0, TAIL)) : []
  return calls.filter(id => failed.includes(id))
}

/** What the model an agent ran on shows of the one it was meant for. */
async function judge({ store, now }: Hook, { setup, server }: Look, sent: Sent, ranAs: string): Promise<void> {
  const family = setup.ranFamily(ranAs, false)
  if (!sent.asked || !family || setup.isTheirs(sent.asked)) return
  await store.editShared(shared => {
    const marks = markedAt(shared.marks, server, was => ran(was, sent, ranAs, family, now))
    return marks === shared.marks ? shared : { ...shared, marks }
  })
}

/** Where a call failed on its model: the health that leaves, and another model for it. */
async function offered(hook: Hook, found: Look, { asked, version, given }: Sent, toolInput: Dict, error: string): Promise<string[]> {
  if (!asked || version || !isModelError(error)) return []
  // A project's settings can name a model that isn't there, which says nothing of the family elsewhere.
  const isTheirs = found.setup.isTheirs(asked)
  const { server } = found
  const marks = isTheirs ? found.marks
    : marksAt((await hook.store.editShared(was => ({ ...was, marks: markedAt(was.marks, server, marks => failed(marks, asked, error, hook.now)) }))).marks, server)
  const { model: _model, effort: _effort, ...rest } = toolInput
  const offer = offerAfter(withMarks(found, marks, hook.now), await callOf(hook, found, { ...given, ...rest }), asked)
  return offer ? [offer] : []
}

/** What Claude reads of a call: without a record that can be written, not what it reads once, which would come each time. */
const onRecord = ({ store }: Hook, said: readonly string[]): string[] => said.filter(line => store.isKept || line !== BRIEFS)

/** An Agent call answered: with the agent's report, or for one in the background as it starts. */
export async function afterAgent(hook: Hook): Promise<Answer> {
  const { input: { tool_input, tool_response, tool_use_id }, store, now, agentId: caller } = hook
  const result = isDict(tool_response) ? tool_response : {}
  const call = String(tool_use_id)
  const isBack = result.status === 'completed'
  if (isBack && typeof result.agentId === 'string' && !(result.agentId in (await store.load()).ends)) await endsUntold(hook, { agentId: result.agentId, isBack, calls: Number(result.totalToolUseCount ?? Infinity) })
  const found = await look(hook)
  const { mode, verifyGate } = found.world.options
  if (mode !== 'auto') return null
  const sent = found.session.sent[call]
  const familyOf = (model: string): string | null => found.setup.ranFamily(model)
  const used = switched(Array.isArray(result.modelsUsed) ? result.modelsUsed : [], familyOf)
  const { by } = found.session.ends[String(result.agentId)] ?? {}
  // A version that took over before any answer did all the work, though the result names the one that was asked first too.
  const isTakenOver = !!by && used.length > 0 && used.every(one => isOfOne(found.setup, one, by))
  const models = isTakenOver ? [] : used
  // It names the model of a first request that failed too, which the agent's transcript doesn't.
  const outside = movedOutside(found.setup, String(result.agentType ?? ''), models)
  const ranAs = isTakenOver ? by : typeof result.resolvedModel === 'string' ? result.resolvedModel : undefined
  const own = [...(models.length ? [swapped(models)] : []), ...(sent?.note ? [sent.note] : [])]
  if (sent && ranAs && isBack && !models.length) await judge(hook, found, sent, ranAs)
  const refused = isBack && !caller && verifyGate ? await neverStarted(hook, found.session) : []
  const isMate = result.status === 'teammate_spawned'
  // It names the model the agent was started on, on which a message wakes it. Where a first request that failed moved it, that can be one inside.
  const itsId = String(result.agentId)
  const wakesInside = !!found.session.ends[itsId]?.stays && !!ranAs && !await strayOf({ ...hook, agentId: itsId }, found, String(result.agentType ?? ''), ranAs, async () => ({ toolUseId: call }))
  const type = isMate ? await found.nameOf(agentOf(isDict(tool_input) ? tool_input : {})) : ''
  let said: string[] = []
  await store.edit(was => {
    const { [call]: _, ...rest } = was.sent
    const agentId = typeof result.agentId === 'string' ? result.agentId : call
    const end = was.ends[agentId]
    const ends = wakesInside && end ? { ...was.ends, [agentId]: { ...end, stays: undefined } } : was.ends
    // The answer says better how an agent came to run outside the limits than its own end did, unless that was read already.
    const { lines } = was.book
    const isTold = end?.isToldMoved || (!!end?.strayed && !lines.includes(end.strayed))
    const next = { ...was.book, lines: outside ? lines.filter(line => line !== end?.strayed) : lines, runs: settle(without(was.book.runs, refused), call, agentId, end, isBack, now) }
    const book = later(next, isTold ? null : outside)
    // A nested agent's report goes to the agent that asked for it, and so does why it was stopped.
    const done = caller ? { book, said: isBack && end?.stopped ? [end.stopped] : [] } : atBrief(owed(book, verifyGate, isBack, now))
    said = done.said
    const mates = isMate ? kept(was.mates, agentId, { type, isWorking: !!was.mates[agentId]?.isWorking }) : was.mates
    // One in the background answers before its first request, so its report shows whether its model works.
    return { ...seen(hook, was), sent: sent && result.status === 'async_launched' ? kept(rest, call, { ...sent, agentId, ...(ranAs ? { ranAs } : {}) }) : rest, ends, mates, book: done.book }
  })
  return { said: [...own, ...onRecord(hook, said)] }
}

/** An Agent call failed: where that was its model, the health it leaves and another model for it. */
export async function afterFailure(hook: Hook): Promise<Answer> {
  const { input: { tool_input: toolInput, tool_use_id, error }, store } = hook
  const call = String(tool_use_id)
  await endsUntold(hook, { call, isBack: false })
  const { sent: { [call]: sent } } = await store.edit(was => {
    const { [call]: _, ...out } = was.book.runs.out
    return call in was.book.runs.out ? { ...was, book: { ...was.book, runs: { ...was.book.runs, out } } } : was
  })
  if (!sent || typeof error !== 'string' || !isDict(toolInput)) return null
  const found = await look(hook)
  return found.world.options.mode === 'auto' ? { said: await offered(hook, found, sent, toolInput, error) } : null
}

/** A background agent's report came as a prompt: what it shows of the model, and what Claude reads beside it. */
export async function afterReport(hook: Hook, found: Look, text: string): Promise<string[]> {
  const report = reported(text)
  if (!report) return []
  const { isDone, error } = report
  const call = sentFor(report, Object.entries(found.session.sent).map(([id, { agentId, given }]) => [id, { agentId, name: given.name }])) ?? ''
  const sent = found.session.sent[call]
  const agentId = sent?.agentId ?? report.agent
  await endsUntold(hook, { agentId, isBack: isDone, calls: Number([...text.matchAll(/<tool_uses>(\d+)</g)].at(-1)?.[1] ?? Infinity) })
  let end: End | undefined
  await hook.store.edit(was => {
    const { [call]: _, ...rest } = was.sent
    end = was.ends[agentId]
    // SubagentStop doesn't come for one that failed or was stopped, so nothing else ends its run.
    const runs = isDone ? was.book.runs : ended(was.book.runs, agentId, hook.now, false)
    return { ...was, sent: rest, book: { ...was.book, runs } }
  })
  if (!sent) return []
  if (error !== null) return offered(hook, found, sent, {}, error)
  // One whose first request failed ran on another model all through.
  const hasMoved = !!sent.ranAs && !!end?.ran && end.ran.model !== ranOn(found.setup, sent.ranAs)
  if (isDone && sent.ranAs && !hasMoved && end?.answered !== false && !end?.isEmpty) await judge(hook, found, sent, sent.ranAs)
  return []
}

/** A Workflow or a Skill call answered: what waits to be said, such as that a skill's agent was stopped. */
export async function afterWorkflow(hook: Hook): Promise<Answer> {
  if (hook.agentId || (await look(hook)).world.options.mode !== 'auto') return null
  let said: string[] = []
  await hook.store.edit(was => {
    const due = owed(was.book, false, false, hook.now)
    const done = hook.input.tool_name === 'Workflow' ? atBrief(due) : due // a skill may have run in the conversation
    said = done.said
    return { ...seen(hook, was), book: done.book }
  })
  return { said: onRecord(hook, said) }
}
