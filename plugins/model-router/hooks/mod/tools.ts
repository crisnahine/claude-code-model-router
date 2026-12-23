// One tool call: the count of the main conversation's own work, and what Claude reads beside a result.
import type { EngineInterface, ToolCallInput, ToolCallResult } from 'claude-code'
import { atHandOff } from '../core/book'
import { isEffort } from '../core/levels'
import { afterTool, EDITS, SHELLS } from './changes'
import type { Counter } from './delegation'
import { remember, sceneOf, switches, tell, wake } from './live'
import type { Live } from './live'
import { afterAgent, afterWorkflow } from './results'

const WORK: readonly string[] = ['Read', 'Grep', 'Glob', ...EDITS, ...SHELLS, 'WebFetch', 'WebSearch']
// A shell command that runs code or writes a file. A false match, such as `grep make src`, only gives the conversation more room.
const RUNS = /<<|(?<![\w./-])(?:python[\d.]*|py|node|deno|bun|ruby|perl|php|java|go|cargo|make|npm|npx|pnpm|yarn|pytest|jest|vitest|rspec|tox|dotnet|tee)(?![\w./-])|\bsed\s+-i\b|\bgit\s+apply\b/
// The built-in agent that reads a page for a conversation with no WebFetch tool of its own: that read is the conversation's work too.
export const FETCHER = 'web-fetch'

type Call = ToolCallInput & Record<string, unknown>
type Next = ((e: ToolCallInput) => Promise<ToolCallResult>) & { origin?: { plugin?: string } }

/** Whether a hook's event came from the main conversation itself: another mod's own calls carry that mod's name. */
export const isOwn = (agentId: string | undefined, next: { origin?: { plugin?: string } }): boolean =>
  agentId === undefined && (next.origin?.plugin ?? 'engine') === 'engine'

const acts = ({ tool, command }: Call): boolean => EDITS.includes(tool) || (SHELLS.includes(tool) && typeof command === 'string' && RUNS.test(command))

/** Whether the main conversation can start an agent now. A failed read counts as no. Never throws. */
async function canStartAgent($: EngineInterface): Promise<boolean> {
  try {
    if (!(await $.tool.list()).some(({ name }) => name === 'Agent')) return false
    return (await $.tool.check({ tool: 'Agent', input: { description: 'check', prompt: 'check' } })).decision !== 'deny'
  } catch {
    return false
  }
}

/** What Claude reads beside the result of one of the main conversation's own work calls. */
async function afterWork($: EngineInterface, live: Live, counter: Counter, e: Call, text: string | undefined): Promise<string[]> {
  if (!counter.isOn || !counter.count(JSON.stringify(e).length + (text?.length ?? 0), acts(e)) || !await canStartAgent($)) return []
  const scene = await sceneOf($, live)
  return tell($, live, book => atHandOff(book, scene, counter.acted))
}

/** Everything Claude reads beside one result. */
async function beside($: EngineInterface, live: Live, counter: Counter, e: Call, agent: string, isWork: boolean, done: ToolCallResult): Promise<string[]> {
  const isMain = e.agentId === undefined
  return [
    ...(agent ? await afterAgent($, live, { id: e.tool_use_id, agent, isMain }, done) : []),
    ...(e.tool === 'Workflow' && isMain ? await afterWorkflow($, live, done) : []),
    ...(isWork ? await afterWork($, live, counter, e, done.text) : []),
  ]
}

export async function toolCall($: EngineInterface, live: Live, counter: Counter, e: Call, next: Next): Promise<ToolCallResult> {
  const { tool, tool_use_id: id, agentId } = e
  const agent = tool === 'Agent' ? String(e.subagent_type ?? 'general-purpose') : ''
  if (agent && id && isEffort(e.effort)) remember(live.named, id, e.effort)
  await wake($, live)
  if (switches(live).mode !== 'auto') return next(e)
  const startedAt = Date.now()
  const done = await next(e)
  if (done.deny !== undefined) return done
  await afterTool($, live, { tool, agentId, command: e.command, file_path: e.file_path, notebook_path: e.notebook_path }, done, startedAt)
  const isWork = isOwn(agentId, next) && (agent === FETCHER || WORK.includes(tool))
  const said = await beside($, live, counter, e, agent, isWork, done).catch(() => [])
  return said.length ? { ...done, context: [...(done.context ?? []), ...said] } : done
}
