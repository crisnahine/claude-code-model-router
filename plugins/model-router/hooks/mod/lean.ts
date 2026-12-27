// The tools and the list of skills an agent starts with, as Claude Code is about to give them: the router takes out what core/lean.ts says.
import type { EngineInterface, PromptAttachmentInput, PromptAttachmentResult, ToolOfferInput, ToolOfferResult } from 'claude-code'
import { asksFor, asksIn, listWithout, NOTHING, ownIn, ownNames, reviews, spareIn, together } from '../core/lean'
import { wake } from './live'
import type { Live, Loop } from './live'

type Attachment = Extract<PromptAttachmentInput, { detail?: undefined }>
type Next = (e: Attachment) => Promise<PromptAttachmentResult>

/** One text that Claude Code adds for a model: the CLAUDE.md files, which speak to each agent too, or a list of skills. An agent gets the whole list as it
 *  starts and again once its conversation was compacted, and one of a folder's own skills as it reads there. */
export async function attached($: EngineInterface, live: Live, e: Attachment, next: Next): Promise<PromptAttachmentResult> {
  if (e.type === 'instructions') live.rules = asksIn(e.text)
  const loop = e.type === 'skill_listing' && e.agentId !== undefined ? live.loops.get(e.agentId) : undefined
  if (!loop?.asks) return next(e)
  const own = ownIn(e.text, ownNames(await $.command.list()))
  const asks = together([loop.asks, live.rules])
  if (asksFor(asks, own)) {
    loop.asks = undefined
    return next(e)
  }
  forget(loop)
  const text = listWithout(e.text, spareIn(e.text, own, asks))
  return text === null ? { text } : next(text === e.text ? e : { ...e, text })
}

/** Once its list is made or its run is over, all that counts of what an agent was told is its topics, for the list it gets after a compaction. */
export function forget(loop: Loop): void {
  if (loop.asks) loop.asks = { ...NOTHING, topics: loop.asks.topics }
}

/** Whether an agent's model is shown the tool for the findings of a code review. Claude Code asks before the agent's first request, when its run may still wait for this mod to load. */
export async function offered($: EngineInterface, live: Live, e: ToolOfferInput, next: (e: ToolOfferInput) => Promise<ToolOfferResult>): Promise<ToolOfferResult> {
  if (e.agentId === undefined) return next(e)
  await wake($, live)
  const asks = live.loops.get(e.agentId)?.asks
  return !asks || reviews(together([asks, live.rules])) ? next(e) : { isOffered: false }
}
