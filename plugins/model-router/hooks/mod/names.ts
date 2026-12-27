// What Claude is told of the model it runs on, where the main conversation runs on another one than Claude Code names: the line that signs a commit, and a
// sentence beside it. Claude Code sends both in a row after all that was sent before, so what either model has in its prompt cache stands (measured on 2.1.355
// and 2.1.358).
import type { AttributionTextInput, AttributionTextResult, EngineInterface, PromptAttachmentInput, PromptAttachmentResult } from 'claude-code'
import { bare, claudeForm, escaped } from '../core/ids'
import { modelName } from '../view/marks'
import type { Desk } from './board'
import { goesOut } from './conversation'
import type { Live } from './live'

type Row = Extract<PromptAttachmentInput, { detail?: undefined }>
type Sends<E, R> = ((e: E) => Promise<R>) & { signal: AbortSignal }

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

/** The row that brings these lines to Claude, once they are others than before. */
export async function told($: EngineInterface, live: Live, desk: Desk, e: Row, next: Sends<Row, PromptAttachmentResult>): Promise<PromptAttachmentResult> {
  const model = await $.session.model()
  const to = model && await goesOut($, live, desk, model, next.signal)
  if (e.agentId !== undefined) {
    const own = to ? (await $.agent.list()).find(({ id }) => id === e.agentId)?.model : undefined
    return next(own && bare(own) === bare(model) ? { ...e, text: renamed(e.text, to!, model!) } : e)
  }
  const on = to || (live.isRenamed && model)
  live.isRenamed = !!to
  return next(on ? { ...e, text: `${e.text}\n\nThis conversation now runs on ${nameOf(on)} (${on}), whatever was said of its model before.` } : e)
}
