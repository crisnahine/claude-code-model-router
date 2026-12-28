// What Claude Code itself does with a call: which model a name means here and which model a subagent runs on.
import { bare, plainly } from './ids'
import { above, DEFAULT_EFFORT, highest, isEffort } from './levels'
import type { Registry } from './registry'
import { given, isPlain } from './text'
import type { Decision, Definition, Earlier, Facts, Moves, Settings } from './types'

export const SESSION = 'session' // the session's model, where nothing says which that is
const OWN: Readonly<Record<string, string>> = { 'web-fetch': 'haiku', 'claude-code-guide': 'haiku', 'statusline-setup': 'sonnet' }
/** The built-in agents of every session, but for two variables that take some away. */
export const COMMON: readonly string[] = ['general-purpose', 'Explore', 'Plan']
/** Those and the ones that some sessions lack. */
export const BUILT_IN: readonly string[] = [...COMMON, 'claude', ...Object.keys(OWN)]

/** Whether the agent's file may set a model no reader here can see. */
export const blind = (definition: Definition | null): boolean => !!(definition?.unread || definition?.modelUnread)

/** An agent whose file may name a model or an effort nobody here can see, called with no model. With no limit to hold it to, its author's choice
 *  stands, but where a project's settings could take it past the session's bound, or its file, where that is a project's. */
export function authored(facts: Facts, reg: Registry, { cap, floor, subagentModel }: Settings): boolean {
  const { definition, toolInput, projectPins, bound } = facts
  if (!blind(definition) || given(toolInput.model) || cap || floor) return false
  const isIn = (ran: string | null = null): boolean => reg.trusted(ran) && !reg.stronger(ran, bound)
  if (!['user', 'plugin'].includes(definition!.source ?? '') && !definition!.among?.every(name => isIn(runsAs(reg, facts, name)))) return false
  const moved = [facts, facts.byVariable].flatMap(({ projectMoves, runs }) => [...projectMoves.keys()].map(name => runs.get(name)))
  const theirs = projectPins.has('CLAUDE_CODE_SUBAGENT_MODEL') ? subagentModel ?? 'inherit' : 'inherit'
  return moved.every(ran => isIn(ran)) && (['inherit', 'default'].includes(theirs.toLowerCase()) || isIn(runsAs(reg, inVariable(facts), theirs)))
}

/** The stand-in for an agent Claude Code may know that no file was found for. Where nothing tells its source either, it counts as a project's. */
export const unseen = (name: string, source?: string): Definition => ({ source: source ?? 'project', name, unread: true, ...(source ? {} : { isLost: true }) })

/** A call Claude Code runs as a fork of the conversation: `fork` with no project or user file of that name. */
export const isFork = (agent: string, definition: Definition | null): boolean =>
  agent === 'fork' && (!definition || definition.source === 'builtin')

/** The family a model name runs an agent as at most: `default` can be any default. */
export function placed(reg: Registry, model: unknown): string | null {
  const found = reg.family(model)
  return found || bare(model) !== 'default' ? found : reg.strongest(reg.names.filter(n => reg.trusted(n)))
}

/** The family a model name runs on here, moved where an alias variable or modelOverrides points it at another. An alias but for a family's own name,
 *  such as `best` or `opus[1m]`, goes by its pin as one in a variable does. */
export function runsAs(reg: Registry, facts: Pick<Facts, 'runs' | 'byVariable'>, model: unknown): string | null {
  const found = placed(reg, model)
  if (!found || typeof model !== 'string') return found
  const name = bare(model)
  const alias = reg.has(name) || reg.data.aliases.has(name) || name === 'default'
  return (reg.has(model.trim().toLowerCase()) ? facts : facts.byVariable).runs.get(alias ? found : name) ?? found
}

/** The model Claude Code gives a built-in agent that CLAUDE_CODE_SUBAGENT_MODEL alone doesn't move, where the call names none (sub-agents.md,
 *  Built-in subagents); undefined for any other agent, and for a stage that says `inherit`. Null where nothing here tells it: under Fable,
 *  Explore runs on Opus or stays on Fable by how the person connects. */
export function builtInModel(reg: Registry, facts: Facts): string | null | undefined {
  const { agent, definition, parent } = facts
  if (definition?.source !== 'builtin' || definition.inherits) return undefined
  if (agent === 'Explore' || agent === 'Plan') return agent === 'Explore' && parent === 'fable' ? null : parent
  return OWN[agent] && runsAs(reg, facts, OWN[agent])
}

const unmovedIn = ({ runs, projectMoves }: Pick<Moves, 'runs' | 'projectMoves'>): Pick<Moves, 'runs' | 'unranked'> => ({ runs: new Map([...runs, ...projectMoves]), unranked: new Map() })
/** The facts as they stand where a project's settings move no name. */
export const unmoved = (facts: Facts): Facts => ({ ...facts, ...unmovedIn(facts), byVariable: { ...facts.byVariable, ...unmovedIn(facts.byVariable) } })

/** The facts for a name in a variable. */
export const inVariable = (facts: Facts): Facts => ({ ...facts, ...facts.byVariable })

/** The name `runs` keys the move of `model` by: its family for an alias, else the ID. */
export function movedKey(reg: Registry, model: unknown): string {
  const name = bare(model)
  return reg.has(name) || reg.data.aliases.has(name) ? placed(reg, model) ?? '' : name
}

/** The setting that runs `model` on another family; '' where none does. */
export function mover(reg: Registry, facts: Facts, model: unknown): string {
  const found = placed(reg, model)
  return found && runsAs(reg, facts, model) !== found ? facts.movedBy.get(movedKey(reg, model)) ?? '' : ''
}

/** What a setting runs a name on where nobody can tell the model, in words: a name the router can't rank, which a repository may have chosen, or one that another
 *  setting moves on. */
export const unrankedText = (reg: Registry, to: string): string =>
  plainly(reg, to) ? `${bare(to)}, which another setting moves on` : `${isPlain(to) ? `${to}, ` : ''}a name the router can't rank`

/** What a setting runs the name `key` of `runs` on, in words: that family, or a name nobody can rank. */
export function ranOn(reg: Registry, { runs, unranked }: Pick<Moves, 'runs' | 'unranked'>, key: string): string {
  const to = unranked.get(key)
  return to === undefined ? runs.get(key)! : unrankedText(reg, to)
}

export function movedText(reg: Registry, facts: Facts, model: unknown): string {
  const [by, key, ran] = [mover(reg, facts, model), movedKey(reg, model), runsAs(reg, facts, model)]
  return by ? `, which ${by} runs on ${facts.unranked.has(key) ? `${ranOn(reg, facts, key)}, counted as ${ran}` : ran}` : ''
}

/** Whether CLAUDE_CODE_SUBAGENT_MODEL decides this agent's model where its call names none: its file names none, and Claude Code has none for it. */
export function takesVariable(reg: Registry, facts: Facts): boolean {
  const { agent, definition } = facts
  return !!definition && !definition.model && !definition.inherits && !blind(definition) && !isFork(agent, definition) && builtInModel(reg, facts) === undefined
}

/** `unplaced` where this agent runs on it. */
export const unplacedDefault = (reg: Registry, facts: Facts): string | null => (takesVariable(reg, facts) ? facts.unplaced ?? null : null)

/** Whether the lists close or block the model `name` names. */
export function isShut(reg: Registry, facts: Facts, name: string): boolean {
  const family = reg.family(name)
  return (!!family && (facts.closed.has(family) || (facts.opened.has(family) && bare(name) === family))) || facts.blocked.has(name.trim())
}

/** Whether `name`, an alias such as `best` that the lists shut, may still run on its family: they name versions of it, and nothing here knows whether
 *  the one it runs is among them. */
export const mayRun = (reg: Registry, { closed }: Pick<Facts, 'closed'>, name: string): boolean =>
  reg.data.aliases.has(bare(name)) && !closed.has(reg.family(name)!)

/** The model Claude Code runs a subagent on (sub-agents.md, Choose a model) when the call carries `model`, and the name that decides it: forced, the
 *  variable; else a workflow pin, the call's, the agent's own, then the variable. One the lists close or block gives way to
 *  the variable, then to the session's. The pin decides a built-in agent's stage too (measured on 2.1.357). */
function decided(reg: Registry, facts: Facts, settings: Settings, model: unknown): { name: string; ran: string } | null {
  const definition = facts.definition
  if (!definition) return null
  const text = (value: unknown): string | null => (typeof value === 'string' && value ? value : null)
  const set = text(settings.subagentModel)
  const variable = set && set.toLowerCase() !== 'inherit' ? set : null
  const pin = facts.workflow ? text(settings.workflowModel) : null
  const shut = (name: string): boolean => isShut(reg, facts, name)
  const at = inVariable(facts)
  const order = (settings.force ? [[variable, at]] : [[pin, at], [text(model), facts], ...(builtInModel(reg, facts) !== undefined ? [[text(OWN[facts.agent]), facts]]
    : [[definition.inherits ? SESSION : text(definition.model), facts], [variable, at]])]) as [string | null, Facts][]
  const [asked, by] = order.find(([name]) => name) ?? [SESSION, facts]
  const [name, from] = asked === SESSION || !shut(asked!) ? [asked!, by] : variable === null || shut(variable) ? [SESSION, facts] : [variable, at]
  return { name, ran: name === SESSION ? SESSION : runsAs(reg, from, name) ?? name }
}

/** The family that model is, its name where nothing places it, or SESSION; null for an agent nothing is known of. */
export const claudeRuns = (reg: Registry, facts: Facts, settings: Settings, model: unknown): string | null => decided(reg, facts, settings, model)?.ran ?? null

/** The same where it is sure. Null where nobody here can tell: a file no reader could read may name any model, and Explore under Fable goes by how
 *  the person connects. */
export function surelyDecided(reg: Registry, found: Facts, settings: Settings, model: unknown): { name: string; ran: string } | null {
  const facts = found.definition ? found : { ...found, definition: unseen(found.agent) }
  const isNamed = settings.force || (facts.workflow && !!settings.workflowModel) || given(model)
  return !isNamed && (blind(facts.definition) || builtInModel(reg, facts) === null) ? null : decided(reg, facts, settings, model)
}

/** The family a call that names `model`, or none, surely runs on, or null. */
export function surely(reg: Registry, facts: Facts, settings: Settings, model: unknown): string | null {
  const ran = surelyDecided(reg, facts, settings, model)?.ran ?? null
  return ran === SESSION ? facts.parent : reg.has(ran) ? ran : null
}

/** What a run of a call shows of a model. `asked` is the family Claude Code gives the call. `version` is the name that decides it where that is
 *  another than the family's own: an exact ID, a name that a setting moves, `opusplan`, whose version can be another, `default`, which can run several
 *  families, or an alias that may run the conversation's model here. Its failure, or a run elsewhere, says nothing of the family. `isUnsure`: a run
 *  elsewhere says nothing either, since the call goes by its conversation's model, or by settings that may run it there. */
export type Meant = { asked: string | null; version: string | null; isUnsure?: true }

/** What a call shows that goes out naming `model`, or none: nothing where it isn't sure which family Claude Code gives it. */
export function meantBy(reg: Registry, facts: Facts, settings: Settings, model: unknown): Meant {
  const { name, ran } = surelyDecided(reg, facts, settings, model) ?? { name: '', ran: '' }
  if (name === SESSION) return { asked: facts.parent, version: null, isUnsure: true }
  const asked = reg.has(ran) ? ran : null
  const alias = name.toLowerCase() === 'best' ? 'opus' : name.toLowerCase() // the same one to Claude Code
  return { asked, version: asked && alias !== asked ? name : null, ...(facts.policyUnread ? { isUnsure: true } : {}) }
}

/** What may set the effort of a call that the router names none for, in Claude Code's order. */
export function effortsOf({ toolInput, definition, teammate, spawnerEffort, turnEffort }: Facts, settings: Settings): string[] {
  const around = teammate ? [] : [spawnerEffort, turnEffort ?? settings.subagentEffort?.toLowerCase()]
  return [toolInput.effort, definition?.effort, ...around].filter(given).map(String)
}

/** The effort a call runs at as far as anyone here can tell; null when none is set. */
export function runsAt(effort: string | null, facts: Facts, settings: Settings): string | null {
  const env = (settings.effortLevel ?? '').toLowerCase()
  if (env) return isEffort(env) ? env : null // auto or unset sends no effort
  return [...(effort ? [effort] : []), ...effortsOf(facts, settings)].map(value => value.toLowerCase()).find(isEffort) ?? null
}

/** What an agent on `model` takes over of its conversation's effort where it names none: null where nothing tells that effort, and undefined on
 *  another model or version, which it isn't for. */
export function takenOver({ parent, sessionEffort, takes, isOtherVersion }: Pick<Facts, 'parent' | 'sessionEffort' | 'takes' | 'isOtherVersion'>, model: string | null): string | null | undefined {
  if (!model || model !== parent || isOtherVersion) return undefined
  const most = takes.get(model)
  return most && above(sessionEffort, most) ? most : sessionEffort
}

/** The family the conversation runs on: on an ID that an override moves, what it moves to (measured on 2.1.358). */
export const mainOn = (reg: Registry, facts: Facts): string | null => (facts.parentId && runsAs(reg, facts, facts.parentId)) || facts.parent

/** The weakest family that the alias `name` may run on. The run that a redo climbs from shows where the one it was sent out on ends. */
export function leastOf({ unsure, runs }: Pick<Moves, 'unsure' | 'runs'>, name: string, { as, model, isMoved }: Earlier): string {
  const least = unsure.get(name)
  return ((least || isMoved) && model && (as ?? model) === name ? model : least) ?? runs.get(name) ?? name
}

/** The most effort that one which the settings hooks write may take the place of: the turn's, else what the agent takes over, what is saved for the
 *  model or its default, or the calling agent's, which nothing tells whether somebody chose. */
export function replaced({ parent, saved, takes, teammate, turnEffort, sessionEffort, spawnerEffort, isSame }: Facts, model: string | null): string | null {
  if (!saved) return null
  const [most, isOwn] = [takes.get(model ?? ''), model === parent]
  const free = [isOwn ? sessionEffort : null, isOwn && isSame ? null : saved.get(model ?? '') ?? DEFAULT_EFFORT].map(effort => (above(effort, most) ? most : effort))
  const efforts = [...(turnEffort && !teammate ? [turnEffort] : free), spawnerEffort].filter(isEffort)
  return efforts.length ? highest(efforts) : null
}

/** The user's environment sets the effort. CLAUDE_CODE_SUBAGENT_EFFORT skips teammates. */
export const envEffort = (settings: Settings, teammate: boolean): boolean =>
  !!(settings.effortLevel || (settings.subagentEffort && !teammate))

/** The answer takes any model off the call, so it runs on the session's model. */
export const sendsNone = (decision: Decision): boolean =>
  decision.action !== 'deny' && decision.model === null && decision.noModel
