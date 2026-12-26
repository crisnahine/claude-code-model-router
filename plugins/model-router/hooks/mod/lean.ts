// The tools and the list of skills an agent starts with, as Claude Code is about to give them: the router takes out what core/lean.ts says.
import type { EngineInterface, PromptAttachmentInput, PromptAttachmentResult, ToolOfferInput, ToolOfferResult } from 'claude-code'
import { asksFor, listWithout, ownIn, ownNames, reviews } from '../core/lean'
import { wake } from './live'
import type { Live } from './live'

type Attachment = Extract<PromptAttachmentInput, { detail?: undefined }>
type Next = (e: Attachment) => Promise<PromptAttachmentResult>

/** One text that Claude Code adds for a model: the CLAUDE.md files, which speak to each agent too, or a list of skills. An agent gets the whole list as it
 *  starts and again once its conversation was compacted, and one of a folder's own skills as it reads there. */
export async function attached($: EngineInterface, live: Live, e: Attachment, next: Next): Promise<PromptAttachmentResult> {
  if (e.type === 'instructions') live.rules = e.text
  const loop = e.type === 'skill_listing' && e.agentId !== undefined ? live.loops.get(e.agentId) : undefined
  if (loop?.brief === undefined) return next(e)
  const names = ownIn(e.text, ownNames(await $.command.list()))
  if (asksFor(`${loop.brief}\n${live.rules}`, names)) {
    loop.brief = undefined
    return next(e)
  }
  loop.brief = ''
  const text = listWithout(e.text, names)
  return text === null ? { text } : next(text === e.text ? e : { ...e, text })
}

/** Whether an agent's model is shown the tool for the findings of a code review. Claude Code asks before the agent's first request, when its run may still wait for this mod to load. */
export async function offered($: EngineInterface, live: Live, e: ToolOfferInput, next: (e: ToolOfferInput) => Promise<ToolOfferResult>): Promise<ToolOfferResult> {
  if (e.agentId === undefined) return next(e)
  await wake($, live)
  const brief = live.loops.get(e.agentId)?.brief
  return brief === undefined || reviews(`${brief}\n${live.rules}`) ? next(e) : { isOffered: false }
}
