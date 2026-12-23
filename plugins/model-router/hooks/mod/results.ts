// An Agent or a Workflow call answered: what it shows of the models, and what Claude reads beside it.
import type { EngineInterface } from 'claude-code'
import { idRefused, offerAfter, swapped } from '../core/after'
import { atResult } from '../core/book'
import { failed, isModelError, isRefusal, learned, ran, switched } from '../core/records'
import { failedOnce } from '../core/usage'
import { look, sceneOf, tell, withMarks } from './live'
import type { Live, Sent } from './live'
import { count, mark } from './storage'

export type Answered = { deny?: string; isError?: boolean; text?: string; result?: unknown }
type Record_ = { status?: unknown; resolvedModel?: unknown; modelsUsed?: unknown }

const recordOf = (done: Answered): Record_ => (done.result && typeof done.result === 'object' ? done.result as Record_ : {})

/** A call that failed on its model: the health it leaves, and another model for it. */
async function afterFailure($: EngineInterface, live: Live, sent: Sent, error: string): Promise<string[]> {
  const { asked, sent: id, version, isMoved, call } = sent
  if (!asked || isMoved) return []
  const now = Date.now()
  if (id && id.toLowerCase() !== asked && !version && isRefusal(error)) {
    // The full ID that stood in for the alias was refused: the alias runs until the ID is tried again.
    void count($, now, failedOnce)
    await mark($, marks => failed(marks, id, error, now, true))
    return [idRefused(id, asked)]
  }
  if (!isModelError(error)) return []
  void count($, now, failedOnce)
  if (version) return []
  const marks = await mark($, before => failed(before, asked, error, now))
  const found = await look($, live)
  const offer = offerAfter(withMarks(found, marks, now), call, asked, (marks[asked]?.fails ?? 0) >= 2)
  return offer ? [offer] : []
}

/** What the model an agent runs on shows of the one it was meant for. */
async function judge($: EngineInterface, live: Live, { asked, sent, was, version, isMoved, call }: Sent, ranAs: string): Promise<void> {
  if (!asked || isMoved) return
  const { world, setup, now } = await look($, live)
  const family = setup.reg.family(ranAs, false)
  if (!family || world.options.force) return
  const name = sent ?? call.toolInput.model
  const isAlias = !version && family === asked && typeof name === 'string' && name.toLowerCase() === asked
  await mark($, marks => {
    const next = ran(marks, asked, ranAs, family, now, was)
    return isAlias ? learned(next, setup, asked, ranAs, now, world.place) : next
  })
}

/** What Claude reads beside an Agent call's answer. `isMain`: the call is the main conversation's. */
export async function afterAgent($: EngineInterface, live: Live, { id, agent, isMain }: { id: string; agent: string; isMain: boolean }, done: Answered): Promise<string[]> {
  const sent = live.sent.get(id)
  live.sent.delete(id)
  if (done.deny !== undefined) return []
  if (done.isError) return sent ? afterFailure($, live, sent, done.text ?? '') : []
  const { status, resolvedModel, modelsUsed } = recordOf(done)
  const models = switched(Array.isArray(modelsUsed) ? modelsUsed : [])
  if (sent && typeof resolvedModel === 'string' && !models.length) await judge($, live, sent, resolvedModel)
  const own = [...(models.length ? [swapped(models)] : []), ...(sent?.note ? [sent.note] : [])]
  if (!isMain) return own
  const scene = await sceneOf($, live)
  // A background agent's call answers as it starts, and a teammate's as it joins.
  return [...own, ...await tell($, live, book => atResult(book, scene, { agent, isBack: status === 'completed' }))]
}

export async function afterWorkflow($: EngineInterface, live: Live, done: Answered): Promise<string[]> {
  if (done.deny !== undefined || done.isError) return []
  const scene = await sceneOf($, live)
  return tell($, live, book => atResult(book, scene, { agent: null, isBack: false }))
}
