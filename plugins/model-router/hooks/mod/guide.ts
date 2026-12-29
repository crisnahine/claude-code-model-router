// The guide for agents, where Claude reads it: under the list of the agents it can start, and in a note once it changed. Every request opens with
// the tools and the system prompt. Those stay as they are, so a session finds them in the prompt cache that all sessions without a mod share.
import type { EngineInterface, PromptAttachmentInput, PromptAttachmentResult, ToolDescribeResult } from 'claude-code'
import { freed, guided, unbriefed } from '../core/book'
import { guideMark, guideNote, guideOf, HEAD, markIn, stagesGuide } from '../core/guide'
import type { Setup } from '../core/setup'
import { edit, leaveWay, look, wake } from './live'
import type { Live } from './live'

type Listing = Extract<PromptAttachmentInput, { detail?: undefined }>

/** How Claude Code opens the whole list. One of the agents that came or went since begins otherwise (both measured on 2.1.358). */
const WHOLE = /^Available agent types\b/

/** So many messages Claude Code tells of at most, the newest (Types, `ApiMessage`). */
const MOST = 4096

/** Whether the conversation had an answer, also one that a compaction took from what Claude gets, and can start agents. With nothing on record of the guide, it began without the plugin, and Claude Code goes on
 *  sending what it began with. */
async function hasNone($: EngineInterface): Promise<boolean> {
  return (await $.tool.list()).some(({ name }) => name === 'Agent') && (await $.session.messages()).some(({ role }) => role === 'assistant')
}

/** Whether an agent has had its list of agents for a while. Claude Code gives it that after its first reply, and after a compaction, which leaves none. */
async function isUnderWay($: EngineInterface, agentId: string): Promise<boolean> {
  const rows = await $.session.messages({ agentId, as: 'api' })
  return Array.isArray(rows) && rows.filter(({ role }) => role === 'assistant').length > 1
}

/** Notes which guide Claude reads, in a conversation where nothing tells of it yet. */
async function noteGuide($: EngineInterface, live: Live, setup: Setup): Promise<void> {
  if (live.book.rule !== undefined) return
  const isNone = await hasNone($).catch(() => false)
  void edit($, live, book => (book.rule !== undefined ? book : isNone ? { ...book, rule: null } : guided(book, setup)))
}

/** The list of agents with the guide under it. Claude Code gives the whole list as a conversation begins and after a compaction, to an agent that can start
 *  others too, and sends it as it was given then. */
export async function listed($: EngineInterface, live: Live, e: Listing, next: (e: Listing) => Promise<PromptAttachmentResult>): Promise<PromptAttachmentResult> {
  const done = await next(e)
  await wake($, live)
  if (!live.merged.isAsked || !done.text || !WHOLE.test(done.text) || done.text.includes(HEAD)) return done
  const isMain = e.agentId === undefined
  // Asked about the list of a conversation under way, or of an agent, which began without the plugin: a word more there costs the prompt cache of all that follows.
  if (e.agentId === undefined ? !live.isCompacted && await hasNone($).catch(() => false) : await isUnderWay($, e.agentId).catch(() => false)) return done
  const { setup } = await look($, live)
  if (isMain) {
    live.isCompacted = false
    void edit($, live, book => guided(book, setup))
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
  if (tool === 'Agent') await noteGuide($, live, setup)
  // The Workflow tool's line points at the Agent tool's description, which a session may leave out.
  const guide = tool === 'Agent' ? guideOf(setup) : (await $.tool.list()).some(({ name }) => name === 'Agent') ? stagesGuide(setup) : null
  return guide ? { ...done, description: `${done.description}\n\n${guide}` } : done
}

/** The mark of the guide Claude read last, as `Book.rule` has it. What stands in the conversation says so: a rewind can take out a note, and the list of agents too, and this
 *  mod hears of neither. The record says it where the conversation doesn't tell. */
async function readMark($: EngineInterface, live: Live, setup: Setup): Promise<string | null | undefined> {
  const { book: { rule }, merged: { isAsked }, turn: { isOver } } = live
  if (!isOver) return rule // a note beside a prompt that waits for the end of a turn doesn't stand there yet
  const rows = await $.session.messages({ as: 'api' })
  const hasReply = rows.some(({ role }) => role === 'assistant')
  // The built-in guard keeps a compaction from this mod. That leaves none of the replies there were, and Claude Code asks for a new description.
  if (!isAsked && rule !== undefined) return !hasReply && await hasNone($) ? guideMark(setup) : rule
  if (isAsked) {
    // What a tool found is no guide, be it a file with the same words.
    const texts = rows.flatMap(({ role, content }) => (role === 'user' ? content.flatMap(part => (part.type === 'text' ? [part.text] : [])) : []))
    const found = markIn(texts.join('\n'), setup)
    if (found !== undefined || rows.length >= MOST) return found === undefined ? rule : found
  }
  return hasReply && (await $.tool.list()).some(({ name }) => name === 'Agent') ? null : rule
}

/** Whether another guide holds, as a prompt enters, than the one Claude read last. */
export async function hasNewGuide($: EngineInterface, live: Live, setup: Setup): Promise<boolean> {
  const rule = await readMark($, live, setup).catch(() => live.book.rule)
  if (rule === undefined) return false
  if (rule !== live.book.rule) await edit($, live, book => ({ ...book, rule }))
  if (rule === guideMark(setup)) return false
  $.ui.invalidate('tool.describe') // for the agents that start from now on
  return true
}

/** The conversation was compacted, so Claude Code is about to give the list of agents again. */
export async function compacted($: EngineInterface, live: Live): Promise<void> {
  await wake($, live)
  leaveWay(live)
  live.isCompacted = true
  await edit($, live, ({ rule: _, ...book }) => freed(unbriefed(book)))
}
