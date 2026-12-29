// One tool call: what it changed, and what Claude reads beside its result.
import type { EngineInterface, ToolCallInput, ToolCallResult } from 'claude-code'
import { SHELLS } from '../core/work'
import { afterTool, beforeShell, whileUnderWay } from './changes'
import { remember, switches, wake } from './live'
import type { Live } from './live'
import { afterAgent, afterWorkflow } from './results'
import { heldSearch } from './searches'
import { skillRan } from './turns'

type Call = ToolCallInput & Record<string, unknown>
type Next = ((e: ToolCallInput) => Promise<ToolCallResult>) & { origin?: { plugin?: string }; signal?: AbortSignal }

/** Whether a hook's event came from the main conversation itself: another mod's own calls carry that mod's name. */
const isOwn = (agentId: string | undefined, next: { origin?: { plugin?: string } }): boolean =>
  agentId === undefined && (next.origin?.plugin ?? 'engine') === 'engine'

/** Everything Claude reads beside one result. */
async function beside($: EngineInterface, live: Live, e: Call, isMain: boolean, done: ToolCallResult): Promise<string[]> {
  if (e.tool === 'Agent') return afterAgent($, live, { id: e.tool_use_id, isMain }, done)
  return e.tool === 'Workflow' && isMain ? afterWorkflow($, live, done) : []
}

export async function toolCall($: EngineInterface, live: Live, e: Call, next: Next): Promise<ToolCallResult> {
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
  const said = await beside($, live, e, isOwn(agentId, next), done).catch(() => [])
  return said.length ? { ...done, context: [...(done.context ?? []), ...said] } : done
}
