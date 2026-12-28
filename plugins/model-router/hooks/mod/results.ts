// An Agent or a Workflow call answered: what it shows of the models, and what Claude reads beside it.
import type { EngineInterface } from 'claude-code'
import { offerAfter, swapped } from '../core/after'
import { atBrief, owed } from '../core/book'
import { isSame } from '../core/ids'
import { failed, isModelError, ran, reported, sentFor, switched } from '../core/records'
import { failedOnce } from '../core/usage'
import { look, loopOf, remember, switches, tell, withMarks } from './live'
import type { Live, Sent } from './live'
import { count, mark } from './storage'

export type Answered = { deny?: string; isError?: boolean; text?: string; result?: unknown }
type Result = { status?: unknown; agentId?: unknown; resolvedModel?: unknown; modelsUsed?: unknown }

const recordOf = (done: Answered): Result => (done.result && typeof done.result === 'object' ? done.result as Result : {})

/** A call that failed on its model: the health it leaves, and another model for it. */
async function afterFailure($: EngineInterface, live: Live, sent: Sent, error: string): Promise<string[]> {
  const { asked, version, isMoved, call } = sent
  if (!asked || isMoved || !isModelError(error)) return []
  const now = Date.now()
  void count($, now, failedOnce)
  if (version) return []
  const found = await look($, live, sent.from)
  // A project's settings can name a model that isn't there, which says nothing of the family elsewhere.
  const isTheirs = found.setup.isTheirs(asked)
  const marks = isTheirs ? found.marks : failed(found.marks, asked, error, now)
  if (!isTheirs) void mark($, found.server, before => failed(before, asked, error, now))
  const offer = offerAfter(withMarks(found, marks, now), call, asked)
  return offer ? [offer] : []
}

/** What the model an agent ran on shows of the one it was meant for. `models` are those its requests went to, where they are known. */
async function judge($: EngineInterface, live: Live, sent: Sent, ranAs: string, models: readonly string[] = []): Promise<void> {
  const { asked, isMoved } = sent
  if (!asked || isMoved) return
  const { setup, server, now } = await look($, live)
  const family = setup.reg.family(ranAs, false) ?? setup.placed(ranAs)
  if (!family || setup.isTheirs(asked) || models.some(model => (setup.reg.family(model) ?? family) !== family)) return
  void mark($, server, marks => ran(marks, sent, ranAs, family, now))
}

/** What waits to be said to the main conversation, beside the answer to a call that started agents. */
async function due($: EngineInterface, live: Live, isBack: boolean): Promise<string[]> {
  if (!isBack && !live.book.lines.length && live.book.isBriefed) return []
  return tell($, live, book => atBrief(owed(book, switches(live).verifyGate, isBack, Date.now())))
}

/** What Claude reads beside an Agent call's answer. `isMain`: the call is the main conversation's. */
export async function afterAgent($: EngineInterface, live: Live, { id, isMain }: { id: string; isMain: boolean }, done: Answered): Promise<string[]> {
  const sent = live.sent.get(id)
  live.sent.delete(id)
  if (done.isError) return sent ? afterFailure($, live, sent, done.text ?? '') : []
  const { status, agentId, resolvedModel, modelsUsed } = recordOf(done)
  // Claude Code names every model a request asked for, also one that the router kept the agent off.
  const { models: went = [], isStopped = false } = (typeof agentId === 'string' && live.loops.get(agentId)?.run) || {}
  const { setup: { reg } } = await look($, live)
  const family = (name: string): string | null => reg.family(name)
  // It names none where it switched none itself. Then a name with no family in it, such as an ARN, is the model that answered to it.
  const models = switched(!Array.isArray(modelsUsed) ? went.filter(family) : went.length ? went : modelsUsed, family)
  const ranAs = typeof resolvedModel === 'string' ? resolvedModel : undefined
  if (sent && status === 'async_launched') remember(live.sent, id, { ...sent, ...(typeof agentId === 'string' ? { agentId } : {}), ...(ranAs ? { ranAs } : {}) })
  else if (sent && ranAs && status === 'completed' && !models.length && !isStopped) await judge($, live, sent, ranAs)
  const own = [...(models.length && !isStopped ? [swapped(models)] : []), ...(sent?.note ? [sent.note] : [])]
  if (!isMain) return own
  // A background agent's call answers as it starts, and a teammate's as it joins.
  return [...own, ...await due($, live, status === 'completed')]
}

/** A background agent's report came as a prompt: what it shows of the model, and what Claude reads beside it. */
export async function afterReport($: EngineInterface, live: Live, text: string): Promise<string[]> {
  const report = reported(text)
  const call = report && sentFor(report, live.sent)
  const sent = call ? live.sent.get(call) : undefined
  if (!report || !call || !sent) return []
  live.sent.delete(call)
  if (report.error !== null) return afterFailure($, live, sent, report.error)
  const { models, isStopped } = loopOf(live, sent.agentId ?? report.agent).run
  if (!report.isDone || !sent.ranAs || isStopped) return []
  // Claude Code can have fallen back to another version than the one its call named as it started. A request with no reply leaves an alias here.
  const { setup } = await look($, live)
  const { reg } = setup
  const all = [sent.ranAs, ...models]
  const named = all.filter(name => !reg.has(name))
  const last = named.at(-1) ?? sent.ranAs
  // The mod can send again what goes on record, so that is the name the provider took and not the one it answered with. An ARN goes by its family.
  const ranAs = named.find(name => isSame(name, last, one => reg.family(one) ?? setup.placed(one))) ?? last
  await judge($, live, sent, ranAs, all)
  return []
}

export async function afterWorkflow($: EngineInterface, live: Live, done: Answered): Promise<string[]> {
  return done.isError ? [] : due($, live, false)
}
