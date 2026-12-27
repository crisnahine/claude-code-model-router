// Each event of the settings hooks: what answers it, and the form Claude Code reads the answer in.
import { isDict, unmarked } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import { afterAgent, afterFailure, afterWorkflow, beforeAgent } from './calls'
import type { Host } from './machine'
import { agentStarts, agentStops, beforeMessage, onStep } from './runs'
import { hookOf } from './scene'
import type { Answer, Hook } from './scene'
import { beforeWorkflow } from './stages'
import { onCommand, onCompact, onModel, onOpen, onPrompt, onSkill, onStop } from './turns'

const MOST = 10_000 // characters Claude Code takes from one hook

/** What runs for each event, and the name Claude Code gives it. */
const EVENTS: Readonly<Record<string, readonly [(hook: Hook) => Promise<Answer>, string]>> = {
  agent: [beforeAgent, 'PreToolUse'], skill: [onSkill, 'PreToolUse'], step: [onStep, 'PreToolUse'], stages: [beforeWorkflow, 'PreToolUse'], message: [beforeMessage, 'PreToolUse'],
  answered: [afterAgent, 'PostToolUse'], failed: [afterFailure, 'PostToolUseFailure'], workflow: [afterWorkflow, 'PostToolUse'],
  started: [agentStarts, 'SubagentStart'], stopped: [agentStops, 'SubagentStop'],
  prompt: [onPrompt, 'UserPromptSubmit'], command: [onCommand, 'UserPromptExpansion'], stop: [onStop, 'Stop'], compacted: [onCompact, 'SessionStart'],
  opened: [onOpen, 'SessionStart'], switched: [onModel, 'PostModelSwitch'],
}

/** An answer in the form Claude Code reads. With `isOver` the agent whose call is refused stops too. */
function written(answer: Answer, name: string, isOver: boolean): Dict | null {
  const { deny, updated, said = [], shown } = answer ?? {}
  if (deny !== undefined && name !== 'PreToolUse') return { decision: 'block', reason: name === 'UserPromptExpansion' ? unmarked(deny) : deny } // what a person typed, else Claude's own stop
  const own: Dict = {
    ...(deny === undefined ? {} : { permissionDecision: 'deny', permissionDecisionReason: deny }), ...(updated ? { updatedInput: updated } : {}),
    ...(said.length ? { additionalContext: said.join('\n\n').slice(0, MOST) } : {}),
  }
  const out: Dict = { ...(isOver && deny !== undefined ? { continue: false, stopReason: deny } : {}), ...(shown ? { systemMessage: unmarked(shown) } : {}), ...(Object.keys(own).length ? { hookSpecificOutput: { hookEventName: name, ...own } } : {}) }
  return Object.keys(out).length ? out : null
}

/** What the hook for `event` prints, or null for nothing. `tell` gets it as soon as it stands, where the hook has work left then. */
export async function answer(event: string, input: unknown, host: Host, now = Date.now(), tell: (out: Dict | null) => void = () => {}): Promise<Dict | null> {
  const [run, name] = EVENTS[event] ?? []
  if (!run || !name || !isDict(input)) throw new Error(`no event ${event} with this input`)
  const form = (given: Answer): Dict | null => written(given, name, event === 'step')
  return form(await run(await hookOf(host, input, now, given => tell(form(given)))))
}
