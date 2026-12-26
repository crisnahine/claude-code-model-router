// The rule for choosing a model, where Claude reads it: in the descriptions of the tools that start agents, and in a note once it changed.
import type { EngineInterface, ToolDescribeResult } from 'claude-code'
import { freed, ruled } from '../core/book'
import { guideOf, ruleOf, stagesGuide } from '../core/guide'
import type { Setup } from '../core/setup'
import { edit, look, wake } from './live'
import type { Live } from './live'

/** Whether the conversation had an answer and can start agents, with nothing on record of the rule: it began without the plugin, and Claude
 *  Code goes on sending the descriptions it began with. */
async function hasNone($: EngineInterface): Promise<boolean> {
  return (await $.tool.list()).some(({ name }) => name === 'Agent') && (await $.session.messages()).some(({ role }) => role === 'assistant')
}

/** Notes which rule Claude reads, in a conversation where nothing tells of it yet. */
async function noteRule($: EngineInterface, live: Live, setup: Setup): Promise<void> {
  if (live.book.rule !== undefined) return
  const isNone = await hasNone($).catch(() => false)
  void edit($, live, book => (book.rule !== undefined ? book : isNone ? { ...book, rule: null } : ruled(book, setup)))
}

/** A tool's description with the rule under it. Claude Code asks for it ahead of a conversation's first request, and sends that answer until
 *  a compaction, whatever it hears later. */
export async function described($: EngineInterface, live: Live, tool: string, done: ToolDescribeResult): Promise<ToolDescribeResult> {
  await wake($, live)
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

/** The conversation was compacted, so its next request brings the descriptions as they are now. */
export async function compacted($: EngineInterface, live: Live): Promise<void> {
  await wake($, live)
  const { setup } = await look($, live)
  live.turn.way = undefined
  await edit($, live, book => freed(ruled(book, setup)))
}
