// Where a call runs: the whole decision, from the facts an adapter gathered to the answer it acts on.
import { blind, claudeRuns, isFork, placed, runsAs, SESSION, unmoved, unseen } from './claude'
import { above, capped, DEFAULT_EFFORT, highest, isEffort, lowest, step } from './levels'
import { blank, boundText, denied, refused, sessionLine, unreadLine, WORKFLOW } from './limits'
import { exactly, leftAlone } from './pick'
import { blamed, closesAll, guarded, heldTo, lowered, projectValues, ranOn } from './project'
import type { World } from './project'
import { choose, given, plain, withNote } from './text'
import type { Decision } from './types'

/** Before the session's model is known, with no max_tier, no bound holds a project's values, so they only lower the call.
 *  `replay` false skips the trial decisions a refusal's advice is checked with. */
export function decide(world: World, replay = true): Decision {
  const { facts, reg, settings } = world
  const limited = !!(settings.cap || settings.floor)
  if (facts.unread.length && settings.mode === 'auto' && !leftAlone(facts, reg)) {
    return denied(blank(facts), unreadLine(facts.unread, `${facts.agent} can't start`, limited, facts.start))
  }
  const named = facts.toolInput.model
  if (given(named) && limited && !runsAs(reg, facts, named) && routed(world)) {
    // A name the registry can't place can't be held to the limits, so the call gets the pick in its place.
    const { model: _, ...toolInput } = facts.toolInput
    const out = decide({ ...world, facts: { ...facts, toolInput } }, replay)
    return out.action === 'deny' ? out : { ...out, action: 'rewrite', reason:
      `the call names a model outside the registry (${plain(named)}), which no limit can place; ${out.reason}` }
  }
  const bounded = !!(facts.bound || settings.cap)
  const values = bounded ? [] : projectValues(world)
  let out = lowered(answer(world, values), world, values)
  if (!bounded) out = levelHeld(out, world)
  if (values.length && facts.definition && out.action === 'deny') out = blamed(out, world, values, decide, replay)
  return movedPast(namedOnCall(out, world), world)
}

/** Whether what a call runs on is past the cap, or past the bound where there is none; no limit, no. */
const isOver = ({ facts, reg, settings }: World, ran: string | null): boolean => {
  const limit = settings.cap || facts.bound
  return !!limit && reg.stronger(ran, limit)
}
const isUnder = ({ reg, settings }: World, ran: string | null): boolean => reg.stronger(settings.floor, ran)

/** What to do about a call no name holds to the limits: the models a call can name instead, else what the user can change. */
function advice(world: World, setting: string | null, isLow = false): string {
  const { facts, reg, settings } = world
  const others = facts.usable.filter(name => reg.trusted(name) && !facts.projectMoves.has(name)
    && ![isOver, isUnder].some(is => is(world, runsAs(reg, facts, name))))
  const change = isLow ? 'to change min_tier' : settings.cap ? 'to raise max_tier' : 'to set max_tier'
  return `${others.length ? `Call it again and name ${others.join(' or ')}, or ask` : 'Ask'} the user ${setting ? `to change ${setting}, or ` : ''}${change} in /config.`
}

/** A name that a project's settings run past the cap or the session's bound, or under the floor, refuses the spawn: every limit up to here
 *  weighs a call by the name it goes out with. */
function movedPast(out: Decision, world: World): Decision {
  const { facts, reg, settings } = world
  if (!facts.projectMoves.size || out.action === 'deny' || settings.mode !== 'auto' || leftAlone(facts, reg)
    || isFork(facts.agent, facts.definition)) return out
  const goes = out.noModel ? null : (out.action === 'rewrite' ? out.version ?? out.model : null) ?? facts.toolInput.model
  const [ran, own] = [facts, unmoved(facts)].map(at => claudeRuns(reg, at, settings, goes))
  const [past, under] = [isOver(world, ran!) && reg.stronger(ran, own), isUnder(world, ran!) && !isUnder(world, own!)]
  if (!past && !under) return out
  const by = [...facts.projectMoves].find(([name, from]) => from === own && facts.runs.get(name) === ran)?.[0]
  const setting = facts.movedBy.get(by ?? '') ?? 'modelOverrides'
  return denied(out, `${setting} in this folder's settings runs ${own} on ${ran}, ${past ? `past ${boundText(settings, facts.bound)}` : `under ${settings.floor}, the min_tier the user set`}, `
    + `so ${facts.agent} can't start on it. ${advice(world, setting, !past)}`)
}

/** Routing is on, the user's own rule doesn't leave this agent alone, and no pin decides the model whatever the call names. */
function routed({ facts, reg, settings }: World): boolean {
  const pin = facts.workflow ? reg.family(settings.workflowModel) : null
  return settings.mode === 'auto' && !settings.force && !(pin && !facts.closed.has(pin)) && !leftAlone(facts, reg)
}

/** Every call naming no model, with a limit or the session's model known: Claude Code runs the call's model before any agent
 *  file's, so naming it holds the call whatever a reader makes of the file. */
export function needsModel(world: World): boolean {
  const { facts, settings } = world
  return routed(world) && !given(facts.toolInput.model) && !!(settings.cap || settings.floor || facts.bound || facts.session)
}

function answer(world: World, values: readonly string[]): Decision {
  const { facts, settings } = world
  const out = heldTo(world, values)
  if (facts.bound || settings.cap || settings.mode !== 'auto' || !facts.definition || out.action === 'deny' || closesAll(world)) return out
  if (!(values.length || facts.closed.size || facts.blocked.size || facts.doubtful.size)) return out
  if (!facts.doubtful.size) return guarded(out, world, values, decide)
  // A name the lists may block is read blocked and permitted, each with the others: an answer must hold under all.
  const doubts = [...facts.doubtful].sort()
  const readings: World[] = [0, ...doubts.map((_, at) => at + 1)].flatMap(size => choose(doubts, size)).map(some =>
    ({ ...world, facts: { ...facts, blocked: new Set([...facts.blocked, ...some]), doubtful: new Set<string>() } }))
  const tried = [out, ...readings.map(read => guarded(out, read, values, decide))]
  return tried.find(t => t.action !== 'deny' && readings.every(read => guarded(t, read, values, decide) === t))
    ?? tried.find(t => t.action === 'deny')
    ?? refused({ ...out }, plain(doubts[0]), null, facts.usable, false)
}

/** A project's effortLevel only lowers: a call left to the session's level, which it sets, names the level it runs at
 *  without the project. A session level that isn't the project's was picked, which beats settings on the session's model. */
function levelHeld(out: Decision, world: World): Decision {
  const { facts, reg } = world
  if (facts.effortLock || !facts.projectLevels.size || !facts.definition || isFork(facts.agent, facts.definition)) return out
  const ran = ranOn(out, world)
  if (!ran || ran[1] !== null) return out
  const pick = out.level ? reg.effort(out.level) : null
  const fallback = isEffort(pick) && step(pick) < step(DEFAULT_EFFORT) ? pick : DEFAULT_EFFORT
  let over = (reg.has(ran[0]) ? [ran[0]] : reg.names).flatMap(model => {
    const [set, own] = facts.projectLevels.get(model) ?? [null, null]
    return above(set, own || fallback) ? [{ model, set: set!, own: own || fallback }] : []
  })
  const chose = facts.sessionEffort
  if (isEffort(chose) && over.every(({ model, set }) => chose !== set && chose !== capped(set, facts.effortCaps.get(model))[0])) {
    if (ran[0] === SESSION) return out
    // A named model may not be the session's, where the picked level doesn't apply.
    over = over.map(each => ({ ...each, own: lowest([each.own, chose]) }))
  }
  if (!over.length) return out
  const effort = lowest(over.map(each => each.own))
  const note = `a project's effortLevel would run it at ${highest(over.map(each => each.set))}, held to ${effort}`
  return { ...out, action: 'rewrite', effort, source: out.source || 'router', reason: `${out.reason}; ${note}`, held: withNote(out.held, note) }
}

/** `model` is one the call can name that runs at or inside every known limit. */
function within({ facts, reg, settings }: World, out: Decision, model: string | null): model is string {
  if (!reg.has(model) || facts.closed.has(model) || ((settings.cap || settings.floor) && !facts.usable.includes(model))) return false
  const top = settings.cap ? null : out.bound || facts.bound
  return !(top && reg.trusted(model) && reg.stronger(runsAs(reg, facts, model), top))
}

/** A fork runs on its conversation's model and at its effort; only a file named fork runs the written model. */
const forked = (out: Decision): Decision => ({ ...out, action: 'rewrite', effort: null, reason:
  `${out.reason}; a fork runs on its conversation's model, and the call names ${out.model} for a file named fork Claude Code may load `
  + 'in its place' })

/** The answer with a model on the call where `needsModel`, at or inside every known limit: the model it runs on, else the
 *  pick for an agent with no model, else a refusal. */
function namedOnCall(out: Decision, world: World): Decision {
  const { facts, reg, settings } = world
  if (!needsModel(world) || out.action === 'deny') return out
  const { definition } = facts
  const fork = isFork(facts.agent, definition)
  const model = out.model || out.was
  if (within(world, out, model)) {
    if (!(out.action === 'rewrite' && out.model)) {
      // The exact ID that would have run, a trusted file's or the variable's, stays for the mod to send.
      const own = definition?.source !== 'project' ? definition?.model : null
      const exact = out.version || ([own, settings.subagentModel].find(id => exactly(reg, facts, id, model)) ?? null)
      out = { ...out, action: 'rewrite', model, noModel: false, source: out.source || 'router', version: blind(definition) ? null : exact,
        reason: `${out.reason}; the call names ${model}, so no model in an agent file runs` }
    }
    return fork ? forked(out) : out
  }
  const own = definition?.model
  const limited = !!(settings.cap || settings.floor)
  if (own && !placed(reg, own) && !limited && !blind(definition) && ['user', 'plugin'].includes(definition?.source ?? '')) {
    return out // a provider's or gateway's own ID in a trusted file: with only the session's bound, as a named one
  }
  if (!blind(definition)) {
    const again = decide({ ...world, facts: { ...facts,
      definition: { ...(definition ?? unseen(facts.agent)), model: null, inherits: false, modelUnread: true } } })
    return fork && again.action !== 'deny' ? forked(again) : again
  }
  return facts.usable.length ? unheld({ ...out }, world) : refused({ ...out }, null, boundText(settings, facts.bound), facts.usable)
}

/** No model anyone can name holds the call to the user's limits, with models open. */
function unheld(out: Decision, world: World): Decision {
  const { facts, settings } = world
  const moved = movedPast(out, world)
  if (moved.action === 'deny') return moved
  const stage = facts.workflow ? settings.workflowModel : null
  const pin = stage ? `: ${WORKFLOW} runs it on ${plain(stage)}, which the registry can't place` : ''
  const setting = [...new Set([...facts.projectMoves.keys()].map(name => facts.movedBy.get(name)))].join(' and ')
  return denied(out, `no model the router can name holds ${out.agent} at or under ${boundText(settings, facts.bound) || 'the limits the user set'}${pin}, `
    + `so it can't start. ${stage ? `Ask the user to set ${WORKFLOW} to a model the registry knows, or to unset it.`
      : advice(world, setting ? `${setting} in this folder's settings` : null)}`)
}

/** A true fork runs on its conversation's model and takes none from the call, so under a cap or a floor it starts only where
 *  that model is inside both. Null where nothing holds it. */
export function forkHeld(world: World): Decision | null {
  const { facts, reg, settings } = world
  if (!isFork(facts.agent, facts.definition) || !(settings.cap || settings.floor) || settings.mode !== 'auto' || leftAlone(facts, reg)) {
    return null
  }
  const why = sessionLine(reg, facts, settings, facts.parent)
  return why ? denied(blank(facts), `a fork runs on the session's model, ${why}, so it can't start. `
    + `${facts.parent === null ? "Try again once the session's first reply is in. " : ''}To go on, name an agent in the call, or ask the `
    + "user to change the session's model, or max_tier or min_tier in /config.") : null
}

