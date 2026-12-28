// Where a call runs: the whole decision, from the facts an adapter gathered to the answer it acts on.
import { authored, blind, claudeRuns, isFork, isShut, movedKey, placed, ranOn, runsAs, SESSION, surely, surelyDecided, takesVariable, unmoved, unplacedDefault, unseen } from './claude'
import { blank, bounds, boundText, byTheirs, denied, FORCE, rankIt, sessionLine, unreadLine, VARIABLE, WORKFLOW } from './limits'
import { canLeave, exactly, leftAlone, leveled, pickFor, shown } from './pick'
import { UNSET } from './lists'
import { agentName, given, OPTIONS, OWN_FILE, plain } from './text'
import type { Because, Case, Decision } from './types'

export function decide(call: Case): Decision {
  const { facts, reg, settings } = call
  const out = freed(decided(call), call)
  const isPassed = settings.mode === 'auto' && out.action !== 'deny' && reg.data.rules.get(facts.agent)?.route === false && !leftAlone(facts, reg)
  return isPassed ? { ...out, reason: `${out.reason}; your rule's route: false doesn't count for an agent whose file ${facts.definition?.isLost ? "may be a project's, and nothing here tells whose this one's is" : "is a project's"}` } : out
}

/** With no max_tier and no min_tier a call goes on as it came wherever Claude Code would start it, but where a project's files would raise it past
 *  the bound or may name a model nobody can rank. */
function freed(out: Decision, call: Case): Decision {
  const { facts, reg, settings } = call
  const { definition, toolInput, projectPins } = facts
  if (out.action !== 'deny' || settings.cap || settings.floor) return out
  const ran = claudeRuns(reg, facts, settings, toolInput.model)
  const isHidden = blind(definition) && !given(toolInput.model) && !settings.force
  if (definition?.source === 'project' || [FORCE, VARIABLE].some(name => projectPins.has(name)) || ran !== claudeRuns(reg, unmoved(facts), settings, toolInput.model)) {
    if ((isHidden && !facts.opensNoOther) || (ran !== SESSION && !reg.trusted(ran)) || reg.stronger(ran, out.bound ?? facts.bound)) return out
  }
  const was = surely(reg, facts, settings, toolInput.model)
  const [kind, why] = ((): [Because['kind'], string] => {
    if (facts.closed.size || facts.blocked.size) return ['none', 'availableModels and deniedModels leave no model open that fits this call']
    return facts.parent ? ['none', 'the settings here leave no model that fits this call'] : ['unknown', "nothing here tells which model this call's conversation runs on"]
  })()
  return leveled({ ...blank(facts), was, level: reg.rung(was), because: { kind }, reason: `${why}, and no limit is set, so it is left as it is${ran && !isHidden ? ` and runs on ${shown(ran)}` : ''}` }, facts, reg, settings, was)
}

const CHOSEN: readonly (Because['kind'] | undefined)[] = ['rule', 'agent', 'finder', 'caller', 'past', 'claude', 'variable', 'unknown']

function decided(call: Case): Decision {
  const { facts, reg, settings } = call
  const limited = !!(settings.cap || settings.floor)
  if (facts.unread.length && settings.mode === 'auto' && !leftAlone(facts, reg)) {
    return limited ? denied(blank(facts), unreadLine(facts.unread, facts.agent))
      : { ...blank(facts), because: { kind: 'settings' }, reason: `this folder's ${facts.unread.join(' and ')} can't be read, so the call is left as it is` }
  }
  const named = facts.toolInput.model
  if (given(named) && limited && !runsAs(reg, facts, named) && routed(call)) {
    // A name the registry can't place can't be held to the limits, so the call gets the pick in its place.
    const { model: _, ...toolInput } = facts.toolInput
    const out = decided({ ...call, facts: { ...facts, toolInput } })
    if (out.action === 'deny') return out
    // What moved the call, or a redo's step, still says more than the name it lost.
    const because: Because | null = CHOSEN.includes(out.because?.kind) ? { kind: 'unplaced' } : out.because
    return { ...out, action: 'rewrite', because, reason:
      `the call names a model Model Router doesn't know (${plain(named)}), so no limit can place it; ${out.reason}` }
  }
  return movedPast(namedOnCall(pickFor(facts, reg, settings), call), call)
}

/** Whether what a call runs on is past the cap, or past the bound where there is none; no limit, no. */
const isOver = ({ facts, reg, settings }: Case, ran: string | null): boolean => {
  const limit = settings.cap || facts.bound
  return !!limit && reg.stronger(ran, limit)
}
const isUnder = ({ reg, settings }: Case, ran: string | null): boolean => reg.stronger(settings.floor, ran)

/** What to do about a call no name holds to the limits: the models a call can name instead, else what the user can change, which for a family that
 *  runs as a name nobody can rank is that setting itself (`rank`). */
function advice(call: Case, setting: string | null, isLow = false, rank: string | null = null): string {
  const { facts, reg, settings } = call
  const others = facts.usable.filter(name => reg.trusted(name) && !facts.projectMoves.has(name)
    && ![isOver, isUnder].some(is => is(call, runsAs(reg, facts, name))))
  const change = isLow ? 'to change min_tier' : settings.cap ? 'to raise max_tier' : 'to set max_tier'
  return `${others.length ? `Call it again and name ${others.join(' or ')}, or ask` : 'Ask'} the user `
    + (rank ?? `${setting ? `to change ${setting}, or ` : ''}${change} in ${OPTIONS}.`)
}

/** A name that a project's settings run past the cap or the session's bound, or under the floor, refuses the spawn: every limit up to here
 *  weighs a call by the name it goes out with. So does one inside the limits that they move out, where the call is left under the floor for it. */
function movedPast(out: Decision, call: Case): Decision {
  const { facts, reg, settings } = call
  const moves = [facts, facts.byVariable]
  if (moves.every(({ projectMoves }) => !projectMoves.size) || out.action === 'deny' || settings.mode !== 'auto' || leftAlone(facts, reg)
    || isFork(facts.agent, facts.definition)) return out
  // The settings hooks can write only an alias, and under a limit they always write one, so an exact ID goes out only where the call names it.
  const id = facts.saved && (settings.cap || settings.floor) && out.version !== facts.toolInput.model ? null : out.version
  const goes = out.noModel ? null : (out.action === 'rewrite' ? id ?? out.model : null) ?? facts.toolInput.model
  const [ran, own] = [facts, unmoved(facts)].map(at => claudeRuns(reg, at, settings, goes))
  const isPast = isOver(call, ran!) && reg.stronger(ran, own)
  const isLost = !isPast && reg.has(ran) && isUnder(call, ran) && isUnder(call, own!) && routed(call)
  const [lost, was] = (isLost && [...facts.projectMoves].find(([name, from]) => reg.has(name) && !facts.closed.has(name) && !bounds(reg, settings, from))) || []
  if (!isPast && !lost && !(isUnder(call, ran!) && !isUnder(call, own!))) return out
  const [from, to] = lost ? [was, facts.runs.get(lost)!] : [own, ran]
  const { at, name } = lost ? { at: facts, name: lost } : moves.flatMap(at => [...at.projectMoves].filter(([name, from]) => from === own && at.runs.get(name) === ran).map(([name]) => ({ at, name })))[0] ?? {}
  const past = lost ? isOver(call, to!) : isPast
  const setting = at?.movedBy.get(name!) ?? 'modelOverrides'
  if (at?.unranked.has(name!)) {
    return denied(out, `${byTheirs(facts, setting)} runs ${from} on ${ranOn(reg, at, name!)}, so nothing holds ${agentName(facts.agent)} to `
      + `${past ? boundText(settings, facts.bound) : `${settings.floor}, the min_tier the user set`}, and it can't start on that. ${advice(call, setting, !past, rankIt(reg, from!, at.unranked.get(name!)!, setting))}`)
  }
  if (setting === UNSET && facts.parent === null) {
    return denied(out, `opus may run on this conversation's own model here, and nothing shows that it stays ${past ? `at or under ${boundText(settings, facts.bound)}` : `from ${settings.floor} up, the min_tier the user set`}, `
      + `so ${agentName(facts.agent)} can't start on it. Ask the user to set session_family in ${OWN_FILE} to the family of that model, or ANTHROPIC_DEFAULT_OPUS_MODEL to the model that opus is to run.`)
  }
  return denied(out, `${byTheirs(facts, setting)} runs ${from} on ${to}, ${past ? `past ${boundText(settings, facts.bound)}` : `under ${settings.floor}, the min_tier the user set`}, `
    + `so ${agentName(facts.agent)} can't start on it. ${advice(call, setting, !past)}`)
}

/** Routing is on, the user's own rule doesn't leave this agent alone, and no pin decides the model whatever the call names. A pin that
 *  nothing places decides where it is the user's own and no limit asks what it is. */
export function routed({ facts, reg, settings }: Case): boolean {
  const pin = facts.workflow ? settings.workflowModel : null
  const decides = !!pin && (!!reg.family(pin) || isShut(reg, facts, pin) || !(settings.cap || settings.floor))
  return settings.mode === 'auto' && !settings.force && !decides && !leftAlone(facts, reg)
}

/** Every call naming no model, with a limit or the session's model known: Claude Code runs the call's model before any agent
 *  file's, so naming it holds the call whatever a reader makes of the file. */
function needsModel(call: Case): boolean {
  const { facts, settings } = call
  return routed(call) && !given(facts.toolInput.model) && !!(settings.cap || settings.floor || facts.session)
}

/** `model` is one the call can name that runs at or inside every known limit. */
function within({ facts, reg, settings }: Case, out: Decision, model: string | null): model is string {
  if (!reg.has(model) || facts.closed.has(model) || ((settings.cap || settings.floor) && !facts.usable.includes(model))) return false
  const top = settings.cap ? null : out.bound || facts.bound
  return !(top && reg.trusted(model) && reg.stronger(runsAs(reg, facts, model), top))
}

/** A fork runs on its conversation's model and at its effort; only a file named fork runs the written model. */
const forked = (out: Decision): Decision => ({ ...out, action: 'rewrite', effort: null, reason:
  `${out.reason}; a fork runs on its conversation's model, and the call names ${out.model} for a file named fork Claude Code may load `
  + 'in its place' })

/** With no limit, whether Claude Code runs the call on `model` by itself and an alias of that family on it could run another version: on its
 *  conversation's own model, on the session's family by the user's variable, or by a name that the user points at another family. */
function keepsVersion(out: Decision, { facts, reg, settings }: Case, model: string): boolean {
  if (claudeRuns(reg, facts, settings, null) === SESSION) return model === facts.parent
  const found = surelyDecided(reg, facts, settings, null)
  if (!found || found.ran !== model || out.source === 'rule' || (facts.projectPins.has(VARIABLE) && found.name === settings.subagentModel)) return false
  const isMoved = reg.family(found.name) !== model && facts.definition?.source !== 'project'
    && ![facts, facts.byVariable].some(({ projectMoves }) => projectMoves.has(movedKey(reg, found.name)))
  return isMoved || (model === facts.parent && takesVariable(reg, facts))
}

/** The answer with a model on the call where `needsModel`, at or inside every known limit: the model it runs on, else the pick for an agent
 *  with no model, else a refusal. With no limit, a call on its conversation's own model stays as it came, so it
 *  keeps that model's version. Under one it does where that model has a name of the person's own, since the family's may run a model that isn't there. */
function namedOnCall(out: Decision, call: Case): Decision {
  const { facts, reg, settings } = call
  if (!needsModel(call) || out.action === 'deny' || (authored(facts, reg, settings) && !out.model)) return out
  const { definition } = facts
  const fork = isFork(facts.agent, definition)
  const model = out.model || out.was
  const limited = !!(settings.cap || settings.floor)
  if (within(call, out, model)) {
    if (!(out.action === 'rewrite' && out.model)) {
      const mayStay = !limited || (facts.isOwnName && claudeRuns(reg, facts, settings, null) === SESSION)
      if (mayStay && !out.version && !blind(definition) && keepsVersion(out, call, model)) return out
      // The exact ID that would have run stays for the mod to send: the one the pick has, else the variable's where that decides.
      const set = out.source !== 'rule' && takesVariable(reg, facts) ? settings.subagentModel : null
      const version = blind(definition) ? null : out.version || exactly(reg, facts, [set], model, settings.cap ?? out.bound ?? facts.bound, settings.floor)
      out = { ...out, action: 'rewrite', model, noModel: false, source: out.source || 'router', version,
        reason: `${out.reason}; the router writes ${model} on the call` }
    }
    return out
  }
  const own = definition?.model
  if ((own && !placed(reg, own) && !limited && !blind(definition) && ['user', 'plugin'].includes(definition?.source ?? ''))
    || unplacedDefault(reg, facts)) {
    return out // a provider's or gateway's own ID in a trusted file or the user's variable: with only the session's bound, as a named one
  }
  // Nothing the lists leave open was picked, and the agent runs on the session's model.
  if (!out.model && !fork && !blind(definition) && canLeave(facts, reg, settings, null)) return out
  if (!blind(definition)) {
    // As a project's, so that the call gets a pick or a refusal and is never left as it came.
    const again = decided({ ...call, facts: { ...facts,
      definition: { ...(definition ?? unseen(facts.agent)), source: 'project', model: null, passed: own ?? null, inherits: false, modelUnread: true } } })
    return !fork ? again : again.action === 'deny' ? out : forked(again) // `forkHeld` holds a fork to the limits by its conversation's model
  }
  return unheld({ ...out }, call)
}

/** No model anyone can name holds the call to the user's limits. */
function unheld(out: Decision, call: Case): Decision {
  const { facts, settings } = call
  const moved = movedPast(out, call)
  if (moved.action === 'deny') return moved
  const stage = facts.workflow ? settings.workflowModel : null
  const pin = stage ? `: ${WORKFLOW} runs it on ${plain(stage)}, a model Model Router doesn't know` : ''
  const [setting = null, ...more] = new Set([...facts.projectMoves.keys()].map(name => facts.movedBy.get(name)!))
  return denied(out, `no model the router can name holds ${agentName(facts.agent)} at or under ${boundText(settings, facts.bound)}${pin}, `
    + `so it can't start. ${stage ? `Ask the user to set ${WORKFLOW} to haiku, sonnet, opus or fable, or to unset it.`
      : advice(call, more.length ? [setting!, ...more].map(one => byTheirs(facts, one)).join(' and ') : setting)}`)
}

/** A true fork runs on its conversation's model and takes none from the call, so under a cap or a floor it starts only where
 *  that model is inside both. So does a call for `fork` where the agent files can't tell whether one has that name. Null where nothing holds it.
 *  `isNamed`: the conversation's model has a name, though nothing here may place it, so a later try tells no more. `canStart`: another agent finds a model
 *  inside. */
export function forkHeld(call: Case, isNamed: boolean, canStart: boolean): Decision | null {
  const { facts, reg, settings } = call
  const isMaybe = isFork(facts.agent, facts.definition) || (facts.agent === 'fork' && !!facts.definition?.unread)
  if (!isMaybe || !(settings.cap || settings.floor) || settings.mode !== 'auto' || leftAlone(facts, reg)) {
    return null
  }
  const refusal = (why: string, change: string, retry = ''): Decision => denied(blank(facts), `a fork runs on its conversation's model, ${why}, so it can't start. `
    + `${retry}To go on, ${canStart ? 'name an agent in the call, or ' : ''}ask the user to ${change}.`)
  if (facts.parent === null && isNamed) {
    return refusal("which Model Router doesn't know and can't hold to the max_tier or min_tier the user set", `set session_family in ${OWN_FILE} to the family of that model`)
  }
  const why = sessionLine(reg, facts, settings, facts.parent)
  return why ? refusal(why, `change the session's model, or max_tier or min_tier in ${OPTIONS}`, facts.parent === null ? "Try again once the session's first reply is in. " : '') : null
}

