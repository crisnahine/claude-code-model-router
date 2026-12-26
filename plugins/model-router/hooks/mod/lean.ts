// The list of skills an agent starts with, as Claude Code is about to add it: the router takes out what core/lean.ts says.
import type { EngineInterface, PromptAttachmentInput, PromptAttachmentResult } from 'claude-code'
import { asksFor, listWithout, ownIn, ownNames } from '../core/lean'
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
