// The rule for choosing a model, where Claude reads it: under the list of the agents it can start, and in a note once it changed. Every request opens with
// the tools and the system prompt. Those stay as they are, so a session finds them in the prompt cache that all sessions without a mod share.
import type { EngineInterface, PromptAttachmentInput, PromptAttachmentResult, ToolDescribeResult } from 'claude-code'
import { freed, ruled } from '../core/book'
import { guideNote, guideOf, HEAD, ruleOf, stagesGuide } from '../core/guide'
import type { Setup } from '../core/setup'
import { edit, leaveWay, look, wake } from './live'
import type { Live } from './live'

type Listing = Extract<PromptAttachmentInput, { detail?: undefined }>

/** How Claude Code opens the whole list. One of the agents that came or went since begins otherwise (both measured on 2.1.358). */
const WHOLE = /^Available agent types\b/

/** Whether the conversation had an answer and can start agents. With nothing on record of the rule, it began without the plugin, and Claude Code goes on
 *  sending what it began with. */
async function hasNone($: EngineInterface): Promise<boolean> {
  return (await $.tool.list()).some(({ name }) => name === 'Agent') && (await $.session.messages()).some(({ role }) => role === 'assistant')
}

/** Notes which rule Claude reads, in a conversation where nothing tells of it yet. */
async function noteRule($: EngineInterface, live: Live, setup: Setup): Promise<void> {
  if (live.book.rule !== undefined) return
  const isNone = await hasNone($).catch(() => false)
  void edit($, live, book => (book.rule !== undefined ? book : isNone ? { ...book, rule: null } : ruled(book, setup)))
}

/** The list of agents with the rule under it. Claude Code gives the whole list as a conversation begins and after a compaction, to an agent that can start
 *  others too, and sends it as it was given then. */
export async function listed($: EngineInterface, live: Live, e: Listing, next: (e: Listing) => Promise<PromptAttachmentResult>): Promise<PromptAttachmentResult> {
  const done = await next(e)
  await wake($, live)
  if (!live.merged.isAsked || !done.text || !WHOLE.test(done.text) || done.text.includes(HEAD)) return done
  const isMain = e.agentId === undefined
  // Asked about the list of a conversation under way, which began without the plugin: a word more there costs the prompt cache of all that follows.
  if (isMain && !live.isCompacted && await hasNone($).catch(() => false)) return done
  const { setup } = await look($, live)
  if (isMain) {
    live.isCompacted = false
    void edit($, live, book => ruled(book, setup))
  }
  const guide = guideNote(setup)
  return guide ? { text: `${done.text}\n\n${guide}` } : done
}

/** The same in a tool's description, where the built-in guard keeps the list from this mod. Claude Code asks for it ahead of a conversation's first request,
 *  and sends that answer until a compaction, whatever it hears later. */
export async function described($: EngineInterface, live: Live, tool: string, done: ToolDescribeResult): Promise<ToolDescribeResult> {
  await wake($, live)
  if (live.merged.isAsked) return done
  const { setup } = await look($, live)
  if (tool === 'Agent') await noteRule($, live, setup)
  // The Workflow tool's line points at the Agent tool's description, which a session may leave out.
  const guide = tool === 'Agent' ? guideOf(setup) : (await $.tool.list()).some(({ name }) => name === 'Agent') ? stagesGuide(setup) : null
  return guide ? { ...done, description: `${done.description}\n\n${guide}` } : done
}

/** Whether another rule holds, as a prompt enters, than the one Claude read last. */
export async function hasNewRule($: EngineInterface, live: Live, setup: Setup): Promise<boolean> {
  if (live.book.rule === undefined && await hasNone($).catch(() => false)) await edit($, live, book => ({ ...book, rule: null }))
  const { rule } = live.book
  if (rule === undefined || rule === ruleOf(setup)) return false
  $.ui.invalidate('tool.describe') // for the agents that start from now on
  return true
}

/** The conversation was compacted, so Claude Code is about to give the list of agents again. */
export async function compacted($: EngineInterface, live: Live): Promise<void> {
  await wake($, live)
  leaveWay(live)
  live.isCompacted = true
  await edit($, live, ({ rule: _, ...book }) => freed(book))
}
