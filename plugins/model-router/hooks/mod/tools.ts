// One tool call: the count of the main conversation's own work, and what Claude reads beside a result.
import type { EngineInterface, ToolCallInput, ToolCallResult } from 'claude-code'
import { atHandOff } from '../core/book'
import { EDITS, LOOKS, SHELLS } from '../core/work'
import { afterTool, beforeShell, whileUnderWay } from './changes'
import type { Counter } from './delegation'
import { remember, switches, tell, wake } from './live'
import type { Live } from './live'
import { afterAgent, afterWorkflow } from './results'
import { heldSearch } from './searches'
import { skillRan } from './turns'

const WORK: readonly string[] = [...LOOKS, ...EDITS, 'WebFetch', 'WebSearch']
// A shell command that runs code or writes a file. A false match, such as `grep make src`, only gives the conversation more room.
const RUNS = /<<|(?<![\w./-])(?:python[\d.]*|py|node|deno|bun|ruby|perl|php|java|go|cargo|make|npm|npx|pnpm|yarn|pytest|jest|vitest|rspec|tox|dotnet|tee)(?![\w./-])|\bsed\s+-i\b|\bgit\s+apply\b/
// The built-in agent that reads a page for a conversation with no WebFetch tool of its own: that read is the conversation's work too.
export const FETCHER = 'web-fetch'

type Call = ToolCallInput & Record<string, unknown>
type Next = ((e: ToolCallInput) => Promise<ToolCallResult>) & { origin?: { plugin?: string }; signal?: AbortSignal }

/** Whether a hook's event came from the main conversation itself: another mod's own calls carry that mod's name. */
export const isOwn = (agentId: string | undefined, next: { origin?: { plugin?: string } }): boolean =>
  agentId === undefined && (next.origin?.plugin ?? 'engine') === 'engine'

const agentOf = (e: Call): string => String(e.subagent_type ?? 'general-purpose')
const acts = ({ tool, command }: Call): boolean => EDITS.includes(tool) || (SHELLS.includes(tool) && typeof command === 'string' && RUNS.test(command))

/** Whether the main conversation can start an agent now. */
async function canStartAgent($: EngineInterface): Promise<boolean> {
  return (await $.tool.list()).some(({ name }) => name === 'Agent')
    && (await $.tool.check({ tool: 'Agent', input: { description: 'check', prompt: 'check' } })).decision !== 'deny'
}

/** What Claude reads beside the result of one of the main conversation's own work calls. */
async function afterWork($: EngineInterface, live: Live, counter: Counter, e: Call, text: string | undefined): Promise<string[]> {
  if (!counter.isOn || !counter.count(JSON.stringify(e).length + (text?.length ?? 0), acts(e)) || !await canStartAgent($)) return []
  return tell($, live, book => atHandOff(book, counter.acted))
}

/** Everything Claude reads beside one result. */
async function beside($: EngineInterface, live: Live, counter: Counter, e: Call, isMain: boolean, done: ToolCallResult): Promise<string[]> {
  const agent = e.tool === 'Agent' ? agentOf(e) : null
  const isWork = isMain && (agent === FETCHER || WORK.includes(e.tool))
  return [
    ...(agent ? await afterAgent($, live, { id: e.tool_use_id, isMain }, done) : []),
    ...(e.tool === 'Workflow' && isMain ? await afterWorkflow($, live, done) : []),
    ...(isWork ? await afterWork($, live, counter, e, done.text) : []),
  ]
}

export async function toolCall($: EngineInterface, live: Live, counter: Counter, e: Call, next: Next): Promise<ToolCallResult> {
  const { tool, tool_use_id: id, agentId } = e
  if (tool === 'Agent' && id && e.effort !== undefined) remember(live.named, id, e.effort)
  await wake($, live)
  const isOn = switches(live).mode === 'auto'
  const done = await whileUnderWay(live, { tool, agentId, command: e.command, path: e.file_path ?? e.notebook_path, skill: e.skill }, async ran => {
    if (!isOn) return next(e)
    const before = agentId !== undefined && SHELLS.includes(tool) ? await beforeShell($, live, agentId, e.command) : null
    const startedAt = Date.now()
    const done = await (tool === 'WebSearch' && (agentId !== undefined || live.mate) ? heldSearch($, live, agentId, () => next(e), next.signal) : next(e))
    await afterTool($, live, ran, done, startedAt, before)
    if (tool === 'Skill' && done.deny === undefined && !done.isError) skillRan($, live, agentId)
    return done
  })
  if (!isOn || done.deny !== undefined) return done
  // What waits for Claude would reach only the mod whose call this is.
  const said = await beside($, live, counter, e, isOwn(agentId, next), done).catch(() => [])
  return said.length ? { ...done, context: [...(done.context ?? []), ...said] } : done
}
