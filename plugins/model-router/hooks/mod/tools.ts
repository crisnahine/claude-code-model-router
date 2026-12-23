// One tool call: the count of the main conversation's own work, and what Claude reads beside a result.
import type { EngineInterface, ToolCallInput, ToolCallResult } from 'claude-code'
import { atHandOff } from '../core/book'
import { isEffort } from '../core/levels'
import { FETCH, LIFTED, refusal } from '../core/notes'
import { afterTool, EDITS, SHELLS } from './changes'
import type { Counter } from './delegation'
import { remember, sceneOf, switches, tell, toast, wake } from './live'
import type { Live } from './live'
import { afterAgent, afterWorkflow } from './results'
import { routeFacts } from './status'

const WORK: readonly string[] = ['Read', 'Grep', 'Glob', ...EDITS, ...SHELLS, 'WebFetch', 'WebSearch']
// A shell command that runs code or writes a file. A false match, such as `grep make src`, only gives the conversation more room.
const RUNS = /<<|(?<![\w./-])(?:python[\d.]*|py|node|deno|bun|ruby|perl|php|java|go|cargo|make|npm|npx|pnpm|yarn|pytest|jest|vitest|rspec|tox|dotnet|tee)(?![\w./-])|\bsed\s+-i\b|\bgit\s+apply\b/
// The built-in agent that reads a page for a conversation with no WebFetch tool of its own: that read is the conversation's work too.
export const FETCHER = 'web-fetch'
export const ROUTE = 'model-router:route'
// For the person alone: a refusal's own text is for the model.
const OFF = 'Model Router refused a tool call: this conversation did a lot of work with no agent. To stop refusals, press Esc to end the turn, then set Delegation to on or off in /config.'

type Call = ToolCallInput & Record<string, unknown>
type Next = ((e: ToolCallInput) => Promise<ToolCallResult>) & { origin?: { plugin?: string } }

/** Whether a hook's event came from the main conversation itself: another mod's own calls carry that mod's name. */
export const isOwn = (agentId: string | undefined, next: { origin?: { plugin?: string } }): boolean =>
  agentId === undefined && (next.origin?.plugin ?? 'engine') === 'engine'

const acts = ({ tool, command }: Call): boolean => EDITS.includes(tool) || (SHELLS.includes(tool) && typeof command === 'string' && RUNS.test(command))

/** Whether the main conversation can start an agent now. A failed read counts as no, so nothing is refused on a guess. Never throws. */
export async function canStartAgent($: EngineInterface): Promise<boolean> {
  try {
    if (!(await $.tool.list()).some(({ name }) => name === 'Agent')) return false
    return (await $.tool.check({ tool: 'Agent', input: { description: 'check', prompt: 'check' } })).decision !== 'deny'
  } catch {
    return false
  }
}

/** Refuses a work call once the count is over its bar and nothing else holds it back; the refusal's text, else undefined. */
async function refused($: EngineInterface, live: Live, counter: Counter, isFetch: boolean): Promise<string | undefined> {
  // An agent can start or an Agent call fail during the wait, so the count is read again after it.
  if (!counter.mayRefuse || !await canStartAgent($) || !counter.mayRefuse || !counter.strike()) return undefined
  if (!live.hasRefused) toast($, OFF)
  live.hasRefused = true
  return refusal(counter.acted) + (isFetch ? ` ${FETCH}` : '')
}

/** What Claude reads beside the result of one of the main conversation's own work calls. */
async function afterWork($: EngineInterface, live: Live, counter: Counter, e: Call, text: string | undefined): Promise<string[]> {
  const lifted = counter.paid() ? [LIFTED] : []
  if (!counter.count(JSON.stringify(e).length + (text?.length ?? 0), acts(e)) || !await canStartAgent($)) return lifted
  const scene = await sceneOf($, live)
  return [...lifted, ...(scene.delegates ? await tell($, live, book => atHandOff(book, scene, counter.acted)) : [])]
}

type Kind = { agent: string; own: boolean; isWork: boolean }

/** Everything Claude reads beside one result. */
async function beside($: EngineInterface, live: Live, counter: Counter, e: Call, { agent, own, isWork }: Kind, done: ToolCallResult): Promise<string[]> {
  const isMain = e.agentId === undefined
  return [
    ...(agent ? await afterAgent($, live, { id: e.tool_use_id, agent, isMain }, done) : []),
    ...(e.tool === 'Workflow' && isMain ? await afterWorkflow($, live, done) : []),
    ...(e.tool === 'Skill' && e.skill === ROUTE ? [await routeFacts($, live)] : []),
    ...(isWork ? await afterWork($, live, counter, e, done.text) : own && counter.paid() ? [LIFTED] : []),
  ]
}

export async function toolCall($: EngineInterface, live: Live, counter: Counter, e: Call, next: Next): Promise<ToolCallResult> {
  const { tool, tool_use_id: id, agentId } = e
  const agent = tool === 'Agent' ? String(e.subagent_type ?? 'general-purpose') : ''
  if (agent && id && isEffort(e.effort)) remember(live.named, id, e.effort)
  await wake($, live)
  if (switches(live).mode !== 'auto') return next(e)
  const own = isOwn(agentId, next)
  const isWork = own && (agent === FETCHER || WORK.includes(tool))
  const deny = isWork ? await refused($, live, counter, agent === FETCHER) : undefined
  if (deny !== undefined) return { deny }

  const startedAt = Date.now()
  const done = await next(e)
  if (agent && agent !== FETCHER && own && counter.isRefusing && (done.deny !== undefined || done.isError)) {
    // No agent took the work, so the refusals end with this answer.
    counter.lift()
    if (done.deny !== undefined) return counter.paid() ? { ...done, deny: `${done.deny}\n${LIFTED}` } : done
  }
  if (done.deny !== undefined) return done
  await afterTool($, live, { tool, agentId, command: e.command, file_path: e.file_path, notebook_path: e.notebook_path }, done, startedAt)
  const said = await beside($, live, counter, e, { agent, own, isWork }, done).catch(() => [])
  return said.length ? { ...done, context: [...(done.context ?? []), ...said] } : done
}
