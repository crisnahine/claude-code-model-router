// Holding a call to the user's limits, and the words for a call that can't be held.
import { mover, movedKey, movedText, placed, runsAs } from './claude'
import type { Level } from './levels'
import { capped, isEffort, step } from './levels'
import type { Registry } from './registry'
import { plain } from './text'
import type { Decision, Facts, Settings } from './types'

export const FORCE = 'CLAUDE_CODE_SUBAGENT_MODEL_FORCE'
export const VARIABLE = 'CLAUDE_CODE_SUBAGENT_MODEL'
export const WORKFLOW = 'CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL'
export const EFFORT = 'CLAUDE_CODE_SUBAGENT_EFFORT'
export const LEVEL = 'CLAUDE_CODE_EFFORT_LEVEL'
const SETS = ' (sets '

/** A pin that no call can move: its variable, what it covers, the family it runs on and the setting that moved it there. */
export type Pin = { name: string; scope: string; named?: string | null; moved?: string; mover?: string }

export function blank(facts: Facts): Decision {
  return { agent: facts.agent, action: 'keep', model: null, effort: null, level: null, source: null, was: null, reason: '',
    escalatedFrom: facts.redoes, version: null, held: null, noStep: false, bound: null, noModel: false }
}

export const denied = (out: Decision, reason: string, more: Partial<Decision> = {}): Decision =>
  Object.assign(out, { action: 'deny', effort: null, ...more, reason: `Model Router: ${reason}` })

/** Where `model` stands outside the user's cap or floor, as a clause; '' inside both. */
export function bounds(reg: Registry, { cap, floor }: Settings, model: string | null): string {
  if (model && cap && reg.stronger(model, cap)) return `above the max_tier the user set (${cap})`
  if (model && floor && reg.stronger(floor, model)) return `below the min_tier the user set (${floor})`
  return ''
}

export const boundText = ({ cap }: Settings, limit: string | null): string | null =>
  cap ? `${cap}, the max_tier the user set` : limit ? `${limit}, the most this call may run on` : null

/** Why a pin outside the limits is kept: managed settings set it, or may have, which never keeps a project's. */
export function keptBy(facts: Facts, pins: readonly string[]): string {
  if (pins.every(pin => facts.managed.has(pin))) return 'managed settings set it'
  return facts.policyUnread && !pins.some(pin => facts.projectPins.has(pin)) ? 'managed settings could not be read' : ''
}

/** A pin outside the limits, or on a model the lists close, refuses the spawn, unless `kept` says why it stays: then the
 *  clause for the reason. */
export function outside(out: Decision, reg: Registry, settings: Settings, pin: Pin, model: string | null, kept: string,
                        closed: ReadonlySet<string> = new Set()): Decision | string {
  const named = pin.named || model
  if (named && closed.has(named)) {
    return Object.assign(out, { action: 'deny', was: named, reason:
      `Model Router: ${pin.name} runs every ${pin.scope} on ${named}, which availableModels and deniedModels close, so this `
      + `agent can't start. Ask the user to unset ${pin.name} or to open ${named} in availableModels or deniedModels.` })
  }
  const where = bounds(reg, settings, model)
  if (!where) return ''
  const runs = `${pin.name} runs every ${pin.scope} on ${named}${pin.moved ?? ''}, ${where}`
  if (kept) return `; ${runs}, and ${kept}, so it is kept`
  const setting = pin.moved ? pin.mover : ''
  return Object.assign(out, { action: 'deny', was: model, reason:
    `Model Router: ${runs}, so this agent can't start. Ask the user to `
    + (setting ? `change ${setting}, or to unset ${pin.name}` : `unset ${pin.name} in this folder's settings or their environment`)
    + ', or to change max_tier or min_tier in /config.' })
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
    + `${theirs ? 'change' : 'unset'} ${setting}${theirs ? '' : " in this folder's settings"}, or to set max_tier in /config.` })
  return true
}

/** A model the lists close, with nothing usable at or under it: Claude Code would run it on another model, so the spawn is
 *  refused, naming the models a call can name instead. */
export function refused(out: Decision, model: string | null, bound: string | null, usable: readonly string[], known = true): Decision {
  const closes = !model ? 'leave nothing open' : known ? `close ${model}, and leave nothing open at or under it` : `block ${model}`
  return denied(out, `availableModels and deniedModels ${closes}`
    + (bound && model ? ` or above it up to ${bound}` : bound ? ` up to ${bound}` : '')
    + `, so ${out.agent} can't start (open here: ${usable.join(', ') || 'none'}). `
    + (usable.length ? 'Call it again and name a model they leave open, or ask' : 'Ask')
    + ' the user to open one in availableModels or deniedModels.')
}

/** The force variable runs a model the registry can't place: the user's own is kept, and a project's refuses the spawn
 *  under a cap or a floor. */
export function unplacedForce(out: Decision, facts: Facts, settings: Settings, variable: string): Decision {
  const project = [VARIABLE, FORCE].filter(name => facts.projectPins.has(name))
  const shown = plain(variable)
  if ((settings.cap || settings.floor) && project.length && !project.every(name => facts.managed.has(name))) {
    return denied(out, `this folder's settings set ${project.join(' and ')}, which run every subagent on ${shown}, a model the `
      + "registry can't place, so it can't be held to the max_tier or min_tier the user set and this agent can't start. Ask the "
      + `user to unset ${project.join(' and ')} in this folder's settings.`, { was: null })
  }
  return Object.assign(out, { was: null, reason:
    `${FORCE} pins every subagent's model to ${shown}, which the registry can't place, so it is kept` })
}

/** The force variable alone runs every subagent on the session's model, which isn't known here. */
export function unknownForce(out: Decision, facts: Facts): Decision {
  if (facts.projectPins.has(FORCE) && !facts.managed.has(FORCE)) {
    return denied(out, `this folder's settings set ${FORCE}, which runs every subagent on the session's model, not known here, so `
      + "it can't be held to the max_tier or min_tier the user set and this agent can't start. Ask the user to unset "
      + `${FORCE} in this folder's settings.`, { was: null })
  }
  return Object.assign(out, { was: null, reason: `${FORCE} runs every subagent on the session's model, which isn't known here, so `
    + "the max_tier or min_tier set can't hold it and it is kept" })
}

/** The session's model is within the bound, known or not, so the call goes with no model and runs there. */
export function onSession(out: Decision, facts: Facts, model: string | null, effort: string | null, level: Level | null,
                          why: string, held: string, pin = false): Decision {
  return Object.assign(out, { action: effort || facts.toolInput.model ? 'rewrite' : 'keep', model: null, was: facts.parent, effort,
    level, source: 'router', version: null, noModel: true, reason: `${why}; availableModels and deniedModels close ${model}`
    + `${pin ? '' : ' and leave nothing open at or under it'}, so this runs on the session's model${held}` })
}

/** Why `final` isn't `target`, and whether the user's floor was held, as a clause for the reason. */
export function movedWhy(reg: Registry, { cap, floor }: Settings, target: string, final: string, closed: ReadonlySet<string>): string {
  const short = !!floor && reg.stronger(floor, final)
  if (floor && !short && reg.stronger(floor, target)) {
    return final === floor ? `; raised to the floor the user set (${floor})` : `; raised to ${final} for the floor the user set (${floor})`
  }
  const moved = final === target ? ''
    : closed.has(target) && !(cap && reg.stronger(target, cap))
      ? `; availableModels and deniedModels don't allow ${target} here, so it runs on ${final}, `
        + (reg.stronger(target, final) ? 'the strongest usable model under it' : 'the next one up, as nothing usable is at or under it')
      : `; ${target} is over the cap or unavailable here`
  return moved + (short ? `; the floor the user set (${floor}) could not be held` : '')
}

/** On the session's own model an agent never gets less than the session's effort from the router. */
export function sessionFloor(effort: string | null, model: string | null, facts: Facts): [string | null, string] {
  const floor = facts.sessionEffort
  return isEffort(effort) && isEffort(floor) && model && model === facts.parent && step(floor) > step(effort)
    ? [floor, `; at least the session's ${floor} on its own model`] : [effort, '']
}

/** The user pinned the model, so effort is the one lever left. */
export function pinned(out: Decision, pin: Pin, model: string | null, level: Level | null, effort: string | null, facts: Facts,
                       redo = '', kept = ''): Decision {
  Object.assign(out, { was: model, reason: `${pin.name} pins every ${pin.scope}'s model${kept}` })
  if (!effort) return out
  const [raised, floor] = sessionFloor(effort, model, facts)
  const [final, held] = capped(raised, facts.effortCaps.get(model ?? ''), facts.effortLock)
  return Object.assign(out, { action: 'rewrite', effort: final, source: 'router',
    reason: `${level} subtask; the model is pinned by ${pin.name}, so only effort is set${redo}${floor}${held}${kept}` })
}

/** Why a subagent that runs on the session's model can't start under the limits; '' where it is inside both. */
export function sessionLine(reg: Registry, facts: Facts, settings: Settings, model: string | null): string {
  if (model === null) return "which the router can't tell here and can't hold to the max_tier or min_tier the user set"
  const where = bounds(reg, settings, runsAs(reg, facts, model) || model)
  return where ? `${model}${movedText(reg, facts, model)}, ${where}` : ''
}

/** The refusal for project settings files that can't be read, which may run a model outside the limits. */
export function unreadLine(files: readonly string[], what: string, limited = true, start: string | null = null): string {
  const moved = files.filter(file => file.includes(SETS))
  if (moved.length) {
    const rest = files.filter(file => !moved.includes(file))
    const line = `the session may have moved into another folder or entered a worktree, and its ${moved.join(' and ')} would then `
      + "apply to Claude Code but not to this reader, which can't tell a /cd from a cd in a shell, or either from EnterWorktree, "
      + `so ${what}. Either cd back to the folder the session started in${start ? ` (${start})` : ''} (the user can /cd back, or call `
      + "ExitWorktree after a worktree), or ask the user to remove those keys from the file, or to let Model Router's mod run (an "
      + "organization's allowManagedModsOnly stops it), or to set max_tier and min_tier to none in /config."
    return rest.length ? `${unreadLine(rest, what, limited, start)} Also, ${line}` : line
  }
  const names = files.join(' and ')
  return `this folder's ${names} can't be read, so the router can't tell whether its modelOverrides or the model variables in its `
    + (limited ? `env run a model outside the max_tier or min_tier the user set, and ${what}. Ask the user to fix the file.`
      : `env run a model above the session's model, and ${what}. Ask the user to fix the file.`)
}
