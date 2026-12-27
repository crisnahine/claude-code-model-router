// What Claude is told of the model it runs on, where the main conversation runs on another one than Claude Code names: the line that signs a commit, and a
// sentence beside it. Claude Code sends both in a row after all that was sent before, so what either model has in its prompt cache stands (measured on 2.1.355
// and 2.1.358).
import type { AttributionTextInput, AttributionTextResult, EngineInterface, PromptAttachmentInput, PromptAttachmentResult } from 'claude-code'
import { bare, claudeForm, escaped } from '../core/ids'
import { isPlain } from '../core/text'
import { modelName } from '../view/marks'
import type { Desk } from './board'
import { goesOut, readable } from './conversation'
import { look } from './live'
import type { Live } from './live'

type Row = Extract<PromptAttachmentInput, { detail?: undefined }>
type Sends<E, R> = ((e: E) => Promise<R>) & { signal: AbortSignal }

const SAYS = 'This conversation now runs on'
const nameOf = (model: string): string => modelName(claudeForm(bare(model)))
/** `text` with the name of the model `to` where it has the one of `from`, and not that of another version. */
const renamed = (text: string, from: string, to: string): string => text.replace(new RegExp(`Claude ${escaped(nameOf(from))}(?![ .]?\\d)`), `Claude ${nameOf(to)}`)

/** A line that Claude Code has Claude write under a commit or a pull request. It asks before each request, and that waits for the answer. Nothing tells whose request
 *  it is: an agent's row gets the name back. */
export async function signed($: EngineInterface, live: Live, desk: Desk, e: AttributionTextInput, next: Sends<AttributionTextInput, AttributionTextResult>): Promise<AttributionTextResult> {
  const [done, model] = [await next(e), await $.session.model()]
  if (!model || renamed(done.text, model, '') === done.text) return done // nothing to choose a model for yet
  const to = await goesOut($, live, desk, model, next.signal)
  return to ? { ...done, text: renamed(done.text, model, to) } : done
}

/** What a fork reads beside its prompt where it runs on `model`, null for the session's own, and its conversation on another one. The names that it copies from that are
 *  the other one's, and no row takes them back (measured on 2.1.358). */
export async function forkNote($: EngineInterface, live: Live, desk: Desk, parent: string, model: string | null, signal: AbortSignal): Promise<string> {
  const to = await goesOut($, live, desk, parent, signal)
  if (!to) return ''
  const { setup } = await look($, live)
  const on = readable(live, setup, model ?? parent)
  return !on || bare(on) === bare(to) ? '' : `\n\nYou run on ${nameOf(on)} (${on}), whatever was said of the model above. Under a commit of yours, name that one.`
}

/** The model that Claude last read this conversation runs on, undefined where nothing here told it. */
async function lastTold($: EngineInterface): Promise<string | undefined> {
  const said = JSON.stringify(await $.session.messages({ as: 'api' }).catch(() => []))
  return [...said.matchAll(new RegExp(`${SAYS} [^(]{1,99}\\(([^)\\s]{1,200})\\)`, 'g'))].at(-1)?.[1]
}

/** The row that brings these lines to Claude, once they are others than before. */
export async function told($: EngineInterface, live: Live, desk: Desk, e: Row, next: Sends<Row, PromptAttachmentResult>): Promise<PromptAttachmentResult> {
  const model = await $.session.model()
  const to = model && await goesOut($, live, desk, model, next.signal)
  if (e.agentId !== undefined) {
    const own = to ? (await $.agent.list()).find(({ id }) => id === e.agentId)?.model ?? live.loops.get(e.agentId)?.startedOn : undefined
    return next(own && bare(own) === bare(model) ? { ...e, text: renamed(e.text, to!, model!) } : e)
  }
  const on = to || model
  // Another model signs where a command names one for the turn, and none where the person set a line of their own. That one never changes, so no row could take
  // the sentence back.
  if (!isPlain(on) || renamed(e.text, on, '') === e.text) return next(e)
  const before = to ? undefined : await lastTold($)
  return next(to || (before && before !== on) ? { ...e, text: `${e.text}\n\n${SAYS} ${nameOf(on)} (${on}), whatever was said of its model before.` } : e)
}
