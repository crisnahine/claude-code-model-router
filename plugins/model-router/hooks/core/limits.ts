// Holding a call to the user's limits, and the words for a call that can't be held.
import { mover, movedKey, movedText, placed, ranOn, replaced, runsAs, takenOver, unmoved } from './claude'
import { plainly } from './ids'
import type { Level } from './levels'
import { above, capped, isEffort } from './levels'
import { LIST } from './lists'
import type { Registry } from './registry'
import { agentName, given, OPTIONS, plain } from './text'
import type { Because, Decision, Facts, Settings } from './types'

/** The part of a reason that says where the effort is from. */
export const RULED = '; a rule in model-router.json sets its effort'
export const unheldFloor = (floor: string): string => `; the floor the user set (${floor}) could not be held`
/** The same, with what pins the model where that is why. */
export const UNHELD = /; the floor the user set \(\w+\) could not be held(?: \([^)]*\))?/
/** The half of a reason that names the model the router writes. */
export const WRITTEN = /; the router writes \S+ on the call/
export const FORCE = 'CLAUDE_CODE_SUBAGENT_MODEL_FORCE'
export const VARIABLE = 'CLAUDE_CODE_SUBAGENT_MODEL'
export const WORKFLOW = 'CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL'
export const EFFORT = 'CLAUDE_CODE_SUBAGENT_EFFORT'
export const LEVEL = 'CLAUDE_CODE_EFFORT_LEVEL'

/** A pin that no call can move: its variable, what it covers, the family it runs on and the setting that moved it there. */
export type Pin = { name: string; scope: string; named?: string | null; moved?: string; mover?: string }

export function blank(facts: Facts): Decision {
  return { action: 'keep', model: null, effort: null, level: null, source: null, was: null, reason: '', because: null,
    escalatedFrom: facts.redoes, version: null, held: null, noStep: false, bound: null, noModel: false, isHeld: false, isFloor: false }
}

export const denied = (out: Decision, reason: string, more: Partial<Decision> = {}): Decision =>
  Object.assign(out, { action: 'deny', effort: null, because: null, ...more, reason: `Model Router: ${reason}` })

/** A model setting, with the file of a project's that holds it. */
export const byTheirs = ({ whose }: Pick<Facts, 'whose'>, by: string): string => (whose.has(by) ? `${by} in ${whose.get(by)}` : by)
/** What the person can do about a setting that runs a model outside the limits, or may. Of a project's, the same in their own settings is sure. */
export const ownToo = ({ whose }: Pick<Facts, 'whose'>, by: string): string =>
  whose.has(by) ? `to put the same ${by} in their own settings.json${by === LIST ? ', with names and versions that `/model` shows' : ''}` : `to change ${by}`

/** What the person can do where a project runs `family` on the name `to` by the setting `by`, and nobody can tell its model. */
export const rankIt = (reg: Registry, family: string, to: string, by = 'modelOverrides'): string => plainly(reg, to)
  ? `to take ${by === 'modelOverrides' ? 'that entry' : by} out of this folder's settings.`
  : `${by === 'modelOverrides' ? `to add that entry to ${by} in their own settings.json` : `to set ${by} to that name in their own settings.json too`} if the name stands for ${family}, or else to take it out of this folder's settings.`

/** Where `model` stands outside the user's cap or floor, as a clause; '' inside both. */
export function bounds(reg: Registry, { cap, floor }: Settings, model: string | null): string {
  if (model && cap && reg.stronger(model, cap)) return `above the max_tier the user set (${cap})`
  if (model && floor && reg.stronger(floor, model)) return `below the min_tier the user set (${floor})`
  return ''
}

export const boundText = ({ cap }: Settings, limit: string | null): string | null =>
  cap ? `${cap}, the max_tier the user set` : limit ? `${limit}, the most this call may run on` : null

const HELD = 'each of its requests is held to' // by the mod, which the settings hooks can't do

/** Why a pin outside the limits is kept: managed settings set it, or may have, which never keeps a project's. With the mod a pin stands for the
 *  requests too only where its variable names the model, and not where it runs the session's, or another one since the lists close its own (`isOwn`). */
export function keptBy(facts: Facts, pins: readonly string[], isOwn = false): string {
  const how = isOwn && !facts.saved ? `the agent starts, and ${HELD} the limits` : 'it is kept'
  if (pins.every(pin => facts.managed.has(pin))) return `managed settings set it, so ${how}`
  return facts.policyUnread && !pins.some(pin => facts.projectPins.has(pin)) ? `managed settings could not be read, so ${how}` : ''
}

/** The names that managed settings run agents on past the user's limits, or may where they couldn't be read: the one for stages, and the one for every agent
 *  where they force it too. Without that it is a default, which outranks no limit. */
export function managedPins({ subagentModel, workflowModel, force }: Settings, { managed, policyUnread, projectPins }: Pick<Facts, 'managed' | 'policyUnread' | 'projectPins'>): string[] {
  const isTheirs = (pin: string): boolean => managed.has(pin) || (policyUnread && !projectPins.has(pin))
  return [force && [FORCE, VARIABLE].every(isTheirs) ? subagentModel : null, isTheirs(WORKFLOW) ? workflowModel : null].filter((name): name is string => !!name)
}

/** Whether the mod holds a request to `cap` whose model nothing places: it counts as the strongest. No model of a project's stands here under a limit
 *  (world.ts). */
const holdsAny = (reg: Registry, facts: Facts, { cap }: Settings): boolean =>
  !facts.saved && !!cap && reg.names.some(name => reg.stronger(name, cap))

/** A pin outside the limits, or on a model the lists close, refuses the spawn, unless `kept` says why it stays: then the
 *  clause for the reason. */
export function outside(out: Decision, reg: Registry, settings: Settings, pin: Pin, model: string | null, kept: string, shut: boolean): Decision | string {
  const named = pin.named || model
  if (shut) {
    return Object.assign(out, { action: 'deny', was: named, reason:
      `Model Router: ${pin.name} runs every ${pin.scope} on ${named}, which availableModels and deniedModels close, so this `
      + `agent can't start. Ask the user to unset ${pin.name} or to open ${named} in availableModels or deniedModels.` })
  }
  const where = bounds(reg, settings, model)
  if (!where) return ''
  const runs = `${pin.name} runs every ${pin.scope} on ${named}${pin.moved ?? ''}, ${where}`
  if (kept) return `; ${runs}, and ${kept}`
  const setting = pin.moved ? pin.mover : ''
  return Object.assign(out, { action: 'deny', was: model, reason:
    `Model Router: ${runs}, so this agent can't start. Ask the user to `
    + (setting ? `change ${setting}, or to unset ${pin.name}` : `unset ${pin.name} in this folder's settings or their environment`)
    + `, or to change max_tier or min_tier in ${OPTIONS}.` })
}

/** With no max_tier, a pin a project's settings set, or move, above the session's bound refuses the spawn. */
export function projectAbove(out: Decision, reg: Registry, facts: Facts, pin: Pin, model: string | null, variable: string,
                             value: string | null): boolean {
  const theirs = !!pin.moved && facts.projectMoves.has(movedKey(reg, value))
  const shown = theirs || !pin.moved ? model : placed(reg, value)
  if (!((facts.projectPins.has(variable) || theirs) && shown && facts.bound && reg.stronger(shown, facts.bound))) return false
  const setting = theirs ? mover(reg, facts, value) : variable
  Object.assign(out, { action: 'deny', was: shown, reason:
    `Model Router: ${pin.name} runs every ${pin.scope} on ${shown}, which ${theirs ? `${setting} sets` : "a project's settings set"}`
    + `, above ${facts.bound}, the most a subagent runs on with no max_tier set, so this agent can't start. Ask the user to `
    + `${theirs ? 'change' : 'unset'} ${setting}${theirs ? '' : " in this folder's settings"}, or to set max_tier in ${OPTIONS}.` })
  return true
}

/** A model the lists close, with nothing usable at or under it, or from the user's `floor` up: Claude Code would run it on another model, so the
 *  spawn is refused, naming the models a call can name instead. */
export function refused(out: Decision, { agent, usable }: Facts, model: string | null, bound: string | null, floor: string | null = null): Decision {
  const inside = floor ? 'inside min_tier' : 'here'
  return denied(out, `availableModels and deniedModels ${model ? `close ${model}, and ` : ''}leave nothing open`
    + (floor ? ` from the min_tier the user set (${floor})` : model ? ` at or under it${bound ? ' or above it' : ''}` : '') + (bound ? ` up to ${bound}` : '')
    + `, so ${agentName(agent)} can't start (open ${inside}: ${usable.join(', ') || 'none'}). `
    + (usable.length ? `Call it again and name a model that is open ${inside}, or ask` : 'Ask')
    + ` the user to open one in availableModels or deniedModels${floor ? `, or to change min_tier in ${OPTIONS}` : ''}.`)
}

/** The force variable runs a model the registry can't place: the user's own is kept, though the mod holds its requests under a cap, and a project's
 *  refuses the spawn under a cap or a floor. */
export function unplacedForce(out: Decision, reg: Registry, facts: Facts, settings: Settings, variable: string): Decision {
  const project = [VARIABLE, FORCE].filter(name => facts.projectPins.has(name))
  const shown = plain(variable)
  if ((settings.cap || settings.floor) && project.length) {
    return denied(out, `this folder's settings set ${project.join(' and ')}, which run every subagent on ${shown}, a model `
      + "Model Router doesn't know, so it can't be held to the max_tier or min_tier the user set and this agent can't start. Ask the "
      + `user to unset ${project.join(' and ')} in this folder's settings.`, { was: null })
  }
  return Object.assign(out, { was: null, because: { kind: 'force' }, reason:
    `${FORCE} pins every subagent's model to ${shown}, a model Model Router doesn't know, so ${holdsAny(reg, facts, settings) && !keptBy(facts, [FORCE, VARIABLE]) ? `${HELD} max_tier` : 'it is kept'}` })
}

/** The force variable alone runs every subagent on the session's model, which isn't known here. */
export function unknownForce(out: Decision, reg: Registry, facts: Facts, settings: Settings): Decision {
  if (facts.projectPins.has(FORCE)) {
    return denied(out, `this folder's settings set ${FORCE}, which runs every subagent on the session's model, not known here, so `
      + "it can't be held to the max_tier or min_tier the user set and this agent can't start. Ask the user to unset "
      + `${FORCE} in this folder's settings.`, { was: null })
  }
  const how = facts.saved ? "the max_tier or min_tier set can't hold it and it is kept" : holdsAny(reg, facts, settings) ? `${HELD} max_tier`
    : 'the limits hold only a request that names a model Model Router knows'
  return Object.assign(out, { was: null, because: { kind: 'force' }, reason: `${FORCE} runs every subagent on the session's model, which isn't known here, so ${how}` })
}

/** The session's model is within the bound, known or not, so the call goes with no model and runs there. */
export function onSession(out: Decision, facts: Facts, model: string, effort: string | null, level: Level | null,
                          why: string, held: string): Decision {
  return Object.assign(out, { action: effort || facts.toolInput.model ? 'rewrite' : 'keep', model: null, was: facts.parent, effort, isFloor: !!effort,
    level, source: 'router', version: null, noModel: true, because: { kind: 'closed', on: model }, reason: `${why}; availableModels and deniedModels close ${model} `
    + `and leave nothing open at or under it, so this runs on its conversation's model${held}` })
}

/** Why `final` isn't `target`, and whether the user's floor was held, as a clause for the reason and as what decided it: null where nothing did.
 *  `ran` is the model `final` goes out on, another one where a setting moves its alias. */
export function movedWhy(reg: Registry, facts: Facts, settings: Settings, target: string, final: string, ran = final): { why: string; because: Because | null } {
  const { floor } = settings
  const [isUnder, short] = [reg.stronger(floor, final), !!floor && reg.stronger(floor, ran)]
  const pinned = `(${facts.movedBy.get(final)} runs ${final} on ${facts.unranked.has(final) ? ranOn(reg, facts, final) : ran})`
  if (floor && !short && final !== target && reg.stronger(floor, target)) {
    return { because: { kind: 'floor', on: floor },
      why: final === floor ? `; raised to the floor the user set (${floor})` : `; raised to ${final} for the floor the user set (${floor})${isUnder ? ` ${pinned}` : ''}` }
  }
  const where = bounds(reg, settings, target)
  const [kind, why] = ((): [Because['kind'], string] => {
    if (where) return [settings.cap && reg.stronger(target, settings.cap) ? 'cap' : 'floor', `${target} is ${where}`]
    if (facts.closed.has(target)) return ['closed', `availableModels and deniedModels don't allow ${target} here`]
    if (facts.runs.has(target)) return ['moved', `${facts.movedBy.get(target)} runs ${target} on ${ranOn(reg, facts, target)}`]
    return ['rests', `${target} is resting after failed calls`]
  })()
  const moved = final === target ? '' : `; ${why}, so it runs on ${final}, ${reg.stronger(target, final) ? 'the strongest usable model under it' : 'the next one up'}`
  return { why: moved + (short ? `${unheldFloor(floor!)}${isUnder ? '' : ` ${pinned}`}` : ''),
    because: short ? { kind: 'short', on: floor! } : moved ? { kind, on: kind === 'cap' ? settings.cap! : target } : null }
}

/** The effort a call asked to run at `effort` on `model` goes out with, and what changed it: never less than the call or the agent's file names,
 *  nor on the session's own model than an agent takes over from the session, and held to the settings' cap and lock. With `isLeast`, as for a rule's
 *  level, also never less than what it may take the place of. A name that is no level, such as a number, stays as it is. */
export function effortOn(effort: string | null, model: string | null, facts: Facts, isLeast = false): [string | null, string] {
  const { toolInput, definition, parent, sessionEffort, firstRun, effortCaps, effortLock } = facts
  const named = [toolInput.effort, definition?.effort].find(given) ?? null
  if (!isEffort(effort) || (named !== null && !isEffort(named))) return [null, '']
  const own = named === null ? takenOver(facts, model) ?? (model === parent ? firstRun : null) : null // one that names its effort takes none over
  const other = isLeast && named === null ? replaced(facts, model) : null
  const [least, why] = above(named, own ?? effort) ? [named, `the ${named} that ${toolInput.effort ? 'the call' : "the agent's file"} names`]
    : other && !(isEffort(own) && !above(other, own)) ? [other, `at least the ${other} it may run at there without that`]
    : [own, `at least ${own === sessionEffort ? `the session's ${own}` : `the ${own} it takes over from the session`} on its own model`]
  const isLifted = isEffort(least) && above(least, effort)
  const [final, held] = capped(isLifted ? least : effort, effortCaps.get(model ?? ''), effortLock)
  return [final, `${isLifted ? `; ${why}` : ''}${held}`]
}

/** The user pinned the model, so effort is the one lever left. */
export function pinned(out: Decision, pin: Pin, model: string | null, effort: string | null, facts: Facts, because: Because, redo = '', kept = ''): Decision {
  Object.assign(out, { was: model, because, reason: `${pin.name} pins every ${pin.scope}'s model${kept}` })
  if (!effort) return out
  const [final, held] = effortOn(effort, model, facts, !redo)
  return Object.assign(out, { action: 'rewrite', effort: final, source: 'router', isFloor: !!final && !redo,
    reason: `${out.reason}${redo || RULED}${held}` })
}

/** Why a subagent that runs on the session's model can't start under the limits; '' where it is inside both, also without what a project's
 *  settings move, since a variable moves an alias and not a session that runs. */
export function sessionLine(reg: Registry, facts: Facts, settings: Settings, model: string | null): string {
  if (model === null) return "which the router can't tell here and can't hold to the max_tier or min_tier the user set"
  const name = reg.family(facts.parentId) === model ? facts.parentId : model // its family's alias can go by a variable
  const at = [facts, unmoved(facts)].find(each => bounds(reg, settings, runsAs(reg, each, name)))
  return at ? `${model}${movedText(reg, at, name)}, ${bounds(reg, settings, runsAs(reg, at, name))}` : ''
}

/** Why nothing is sure to run inside a limit where project settings files can't be read. */
export const unreadWhy = (files: readonly string[]): string =>
  `this folder's ${files.join(' and ')} can't be read, so the router can't tell whether its modelOverrides or the model variables in its env run a model outside the max_tier or min_tier the user set`
/** The refusal of a call for that. */
export const unreadLine = (files: readonly string[], agent: string): string =>
  `${unreadWhy(files)}, and ${agentName(agent)} can't start. Call it again, or where that doesn't help, ask the user to look at the file.`
