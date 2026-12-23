// What Claude Code itself does with a call: which model a name means here and which model a subagent runs on.
import { isEffort } from './levels'
import type { Registry } from './registry'
import { bareName, given, strip } from './text'
import type { Decision, Definition, Facts, Settings } from './types'

export const SESSION = 'session' // the session's model, where nothing says which that is
const CHANGES = ['Edit', 'Write', 'NotebookEdit', 'Bash', 'PowerShell', 'Monitor']
const READERS = ['Explore', 'Plan', 'web-fetch', 'claude-code-guide'] // the built-in agents that edit no file
const OWN: Readonly<Record<string, string>> = { 'web-fetch': 'haiku', 'claude-code-guide': 'haiku', 'statusline-setup': 'sonnet' }

/** Whether the agent can change nothing: its tools hold none of CHANGES, or its disallowed tools remove them. */
export function readOnly(definition: Definition): boolean {
  if (definition.source === 'builtin') return READERS.includes(definition.name ?? '')
  const bare = (tools: readonly string[]): string[] => tools.map(tool => strip(tool.split('(')[0]!))
  const names = definition.tools ? bare(definition.tools) : null
  const can = !names || names.includes('*') ? CHANGES
    : [...CHANGES.filter(tool => names.includes(tool)), ...(given(definition.memory) ? ['Write', 'Edit'] : [])]
  const gone = bare(definition.disallowed ?? [])
  return can.every(tool => gone.includes(tool))
}

/** Whether the agent's file may set a model no reader here can see. */
export const blind = (definition: Definition | null): boolean => !!(definition?.unread || definition?.modelUnread)

/** An agent of the person's, of a plugin or of managed settings whose file may name a model or an effort nobody here can see, called with
 *  no model. With no limit to hold it to, its author's choice stands. */
export const authored = ({ definition, toolInput }: Pick<Facts, 'definition' | 'toolInput'>, { cap, floor }: Settings): boolean =>
  blind(definition) && ['user', 'plugin'].includes(definition!.source ?? '') && !given(toolInput.model) && !cap && !floor

/** The stand-in for an agent Claude Code may know that no file was found for. */
export const unseen = (name: string): Definition => ({ source: 'project', name, unread: true })

/** A call Claude Code runs as a fork of the conversation: `fork` with no project or user file of that name. */
export const isFork = (agent: string, definition: Definition | null): boolean =>
  agent === 'fork' && (!definition || definition.source === 'builtin')

/** The family a model name runs as at most. `opusplan` runs Opus in plan mode, and `default` can be any default. */
export function placed(reg: Registry, model: unknown): string | null {
  const found = reg.family(model)
  return found || bareName(model) !== 'default' ? found : reg.strongest(reg.names.filter(n => reg.trusted(n)))
}

/** The family a model name runs on here, moved where an alias variable or modelOverrides points it at another. */
export function runsAs(reg: Registry, facts: Pick<Facts, 'runs'>, model: unknown): string | null {
  const found = placed(reg, model)
  if (!found || typeof model !== 'string') return found
  const name = bareName(model)
  if (name === 'opusplan') {
    return reg.strongest(['opus', 'sonnet'].filter(m => reg.family(m)).map(m => runsAs(reg, facts, m) ?? m)) ?? found
  }
  const alias = reg.has(name) || reg.data.aliases.has(name) || name === 'default'
  return facts.runs.get(alias ? found : name) ?? found
}

/** The model Claude Code gives a built-in agent that CLAUDE_CODE_SUBAGENT_MODEL alone doesn't move, where the call names none (sub-agents.md,
 *  Built-in subagents); undefined for any other agent. Null where nothing here tells it: under Fable, Explore runs on Opus or stays on Fable
 *  by how the person connects. */
export function builtInModel(reg: Registry, facts: Facts): string | null | undefined {
  const { agent, definition, parent } = facts
  if (definition?.source !== 'builtin') return undefined
  if (agent === 'Explore' || agent === 'Plan') return agent === 'Explore' && parent === 'fable' ? null : parent
  return OWN[agent] && runsAs(reg, facts, OWN[agent])
}

/** The facts as they stand where a project's settings move no name. */
export const unmoved = <T extends Pick<Facts, 'runs' | 'projectMoves'>>(facts: T): T =>
  (facts.projectMoves.size ? { ...facts, runs: new Map([...facts.runs, ...facts.projectMoves]) } : facts)

/** The name `runs` keys the move of `model` by: its family for an alias, else the ID. */
export function movedKey(reg: Registry, model: unknown): string {
  const name = bareName(model)
  return reg.has(name) || reg.data.aliases.has(name) ? placed(reg, model) ?? '' : name
}

/** The setting that runs `model` on another family; '' where none does. */
export function mover(reg: Registry, facts: Facts, model: unknown): string {
  const found = placed(reg, model)
  return found && runsAs(reg, facts, model) !== found ? facts.movedBy.get(movedKey(reg, model)) ?? '' : ''
}

export function movedText(reg: Registry, facts: Facts, model: unknown): string {
  const by = mover(reg, facts, model)
  return by ? `, which ${by} runs on ${runsAs(reg, facts, model)}` : ''
}

/** The model Claude Code runs a subagent on (sub-agents.md, Choose a model) when the call carries `model`: forced, the
 *  variable; else a workflow pin the lists leave open, the call's, a closed pin, the agent's own, then the variable. One
 *  the lists close or block gives way to the variable, then to the session's. */
export function claudeRuns(reg: Registry, facts: Facts, settings: Settings, model: unknown): string | null {
  const definition = facts.definition
  if (!definition) return null
  const text = (value: unknown): string | null => (typeof value === 'string' && value ? value : null)
  const set = text(settings.subagentModel)
  const variable = set && set.toLowerCase() !== 'inherit' ? set : null
  const pin = facts.workflow ? text(settings.workflowModel) : null
  const shut = (name: string): boolean => {
    const family = reg.family(name)
    return family ? facts.closed.has(family) : facts.blocked.has(strip(name))
  }
  const order = settings.force ? [variable] : builtInModel(reg, facts) !== undefined ? [text(model), text(OWN[facts.agent])]
    : [pin && !shut(pin) ? pin : null, text(model), pin, definition.inherits ? SESSION : text(definition.model), variable]
  const asked = order.find(name => name) ?? SESSION
  if (asked === SESSION || !shut(asked)) return runsAs(reg, facts, asked) ?? asked
  return variable === null || shut(variable) ? SESSION : runsAs(reg, facts, variable) ?? variable
}

/** The effort a call runs at as far as anyone here can tell, in Claude Code's order; null when none is set. */
export function runsAt(effort: string | null, facts: Pick<Facts, 'toolInput' | 'teammate' | 'spawnerEffort' | 'turnEffort'>,
                       definition: Definition | null, settings: Settings): string | null {
  const env = (settings.effortLevel ?? '').toLowerCase()
  if (env) return isEffort(env) ? env : null // auto or unset sends no effort
  const mate = facts.teammate
  const chosen = [effort, facts.toolInput.effort, definition?.effort, mate ? null : facts.spawnerEffort,
    mate ? null : facts.turnEffort, mate ? null : settings.subagentEffort]
  return chosen.filter(given).map(value => String(value).toLowerCase()).find(isEffort) ?? null
}

/** The user's environment sets the effort. CLAUDE_CODE_SUBAGENT_EFFORT skips teammates. */
export const envEffort = (settings: Settings, teammate: boolean): boolean =>
  !!(settings.effortLevel || (settings.subagentEffort && !teammate))

/** The answer takes any model off the call, so it runs on the session's model. */
export const sendsNone = (decision: Decision): boolean =>
  decision.action !== 'deny' && decision.model === null && decision.noModel
