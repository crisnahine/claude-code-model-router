// One Agent call: the facts its routing needs, and what the mod sets on it.
import { blind, claudeRuns, isFork, isShut, mainOn, meantBy, runsAs, runsAt, sendsNone, SESSION, surely, surelyDecided, takenOver, takesVariable } from './claude'
import type { Meant } from './claude'
import { bare, compare, familyIn, version } from './ids'
import { above, capped, DEFAULT_EFFORT, highest, isEffort, lowest, parseLevel } from './levels'
import { bounds, byTheirs, denied, FORCE, ownToo, RULED, UNHELD, unheldFloor, VARIABLE, WORKFLOW, WRITTEN } from './limits'
import { LIST, MODES } from './lists'
import type { Lists } from './lists'
import type { Registry } from './registry'
import { leftAlone, leveled } from './pick'
import { decide, routed } from './route'
import { Setup } from './setup'
import { agentName, given, OPTIONS } from './text'
import type { Because, Case, Decision, Definition, Earlier, Facts } from './types'

const REDO = /^\s*redo:/i

export type Call = {
  agent: string
  toolInput: Readonly<Record<string, unknown>>
  definition: Definition | null
  kind: 'subagent' | 'workflow' | 'teammate'
  sessionEffort: string | null // the main conversation's level, also for a subagent's call
  spawnerEffort: string | null // that of the subagent the call comes from
  turnEffort: string | null // the level a skill set for this turn
  isUnchosen?: boolean // it is certain that nobody chose the effort an agent of this conversation takes over: no skill in this turn, and nobody for the agent that calls
  isGuessed?: boolean // the conversation's model is the one it ran on before it was resumed, which nothing has named since
  managed: ReadonlySet<string> // the model variables managed settings set
  policyUnread: boolean
  projectPins: ReadonlySet<string> // those a project's settings set
  asked: readonly string[] // the models the person's own words named in this conversation
  last: Earlier | null // the finished run a marked redo repeats
  unread: readonly string[] // project settings files that couldn't be read
}

/** Whether the description starts with "Redo:", the mark in the one field Claude doesn't rewrite when it resends a brief. */
export const markedRedo = (toolInput: Call['toolInput']): boolean => REDO.test(String(toolInput.description ?? ''))

const TASK = 200 // characters of a description: the conversation's record, which holds each run's, has a limit in Claude Code

/** What names the work a call does, whatever its prompt says: its agent and the start of its description without the redo mark; null with
 *  no description. */
export function taskOf(agent: string, toolInput: Call['toolInput']): string | null {
  const described = String(toolInput.description ?? '').replace(/^(?:\s*redo:)+/i, '').toLowerCase().trim().split(/\s+/).join(' ')
  return described ? `${agent}\0${described.slice(0, TASK)}` : null
}

/** The names the lists block, but for a family's own, and those outside the registry they may block, as named. */
function blockedNames(setup: Setup, names: readonly unknown[]): { blocked: Set<string>; doubtful: Set<string> } {
  const { reg, lists } = setup
  const all = names.filter((n): n is string => typeof n === 'string').map(n => n.trim())
  const found = new Set(all.filter(n => n && n !== 'inherit' && !reg.family(n)))
  const blocked = new Set([...[...found].filter(n => setup.blocks(n)), ...all.filter(n => reg.family(n) && !reg.has(bare(n)) && !lists.permits(reg.family(n)!, n.toLowerCase()))])
  return { blocked, doubtful: new Set([...found].filter(n => lists.mayBlock(n) && !blocked.has(n))) }
}

/** The family the main session runs when availableModels names that one alone: the list binds the session's model too. */
function onlyFamily(reg: Registry, lists: Lists): string | null {
  const names = (lists.allow ?? []).map(bare)
  if (!names.length || names.some(e => MODES.includes(e) || !(reg.has(e) || /(^|[./:])claude-/.test(e)))) return null
  const found = new Set(names.map(e => reg.family(e)))
  for (const entry of lists.deny) found.delete(entry.toLowerCase())
  const [only] = found
  return found.size === 1 && only && reg.trusted(only) ? only : null
}

/** What every call of one conversation has in common: the parent's family, the main session's, and with no cap the most a call may run on where
 *  nobody outside the project chose more: the session's model, or a stronger one that this turn runs on, as by a typed skill, or that the floor sets. Where nothing tells the session's, as with
 *  a gateway's own name, the one for work that needs judgment stands in, so a project can't raise a call to the costliest. */
export function commonOf(setup: Setup): Pick<Facts, 'parent' | 'parentId' | 'isOwnName' | 'session' | 'bound'> {
  const { reg, lists, input: { parent, nested, sessionModel, options } } = setup
  const main = (model: string | null): string | null => (model ? reg.family(model) : onlyFamily(reg, lists)) ?? setup.placed(model, true)
  const from = parent ? setup.own() : nested ? null : main(sessionModel)
  const session = nested ? main(sessionModel) : from
  const own = main(sessionModel)
  return { parent: from, parentId: reg.family(parent) && !reg.has(bare(parent)) ? parent : null, isOwnName: !!parent && !reg.family(parent) && (!(options.cap || options.floor) || setup.input.ownNames.has(bare(parent))), session, bound: options.cap ? null : reg.strongest([session ?? own ?? reg.trustedModel('complex'), reg.trusted(own) ? own : null, setup.given(sessionModel)?.most, setup.least()]) }
}

/** The usable models and the families the lists close for this call. `opened` has each family whose alias they close and an exact ID opens, with
 *  that ID: one that the call, the user's rule, the agent's file or the variable names, or its conversation's own where the call goes by that (a
 *  Mythos ID for Fable, which Claude Code runs as named). The settings hooks can't write it, so there only one that runs with nothing written counts:
 *  the call's, or with no limit the file's or the variable's. */
function usableFor(setup: Setup, { agent, toolInput, definition }: Call): Pick<Facts, 'usable' | 'opened'> & { closed: Set<string> } {
  const { reg, lists, input: { parent, isAliasOnly } } = setup
  const { cap, floor, subagentModel } = setup.settings()
  const { runs } = setup.named()
  const closed = new Set(reg.names.filter(n => !setup.permitted().has(n)))
  const opened = new Map<string, string>()
  const named = [toolInput.model, reg.data.rules.get(agent)?.model, definition?.model, subagentModel].filter(given)
  // Under a limit the file's or the variable's counts where it runs outside, so that the call is held or refused and not left to run there.
  const isOut = (id: unknown): boolean => !!bounds(reg, setup.settings(), runsAs(reg, { runs, byVariable: setup.byVariable() }, id))
  const unwritten = cap || floor ? [toolInput.model, ...[definition?.model, subagentModel].filter(isOut)].filter(given) : [toolInput.model, definition?.model, subagentModel].filter(given).slice(0, 1)
  // Where the lists leave no model by its alias, a call runs on its conversation's as it came. A closed alias gives way to the variable first.
  const isOwn = setup.usable().length > 0 && (!named.length || (reg.family(named[0]) === reg.family(parent) && !(isAliasOnly && subagentModel)))
  for (const id of [...(isAliasOnly ? unwritten : named), isOwn ? parent : null]) {
    const family = reg.family(id)
    if (typeof id !== 'string' || !family || !closed.has(family) || id.toLowerCase() === family || !lists.permits(family, id)) continue
    closed.delete(family)
    opened.set(family, id)
  }
  const fits = [...opened].filter(([family, id]) => {
    const ends = cap || floor ? [...setup.mayRun(id).keys()] : [runs.get(id.trim().toLowerCase()) ?? family]
    return !ends.some(ran => (cap && reg.stronger(ran, cap)) || (floor && reg.stronger(floor, ran)))
  }).map(([family]) => family)
  return { usable: fits.length ? reg.byStrength([...setup.usable(), ...fits]) : setup.usable(), closed, opened }
}

/** The user's own CLAUDE_CODE_SUBAGENT_MODEL, where nothing places its name and no limit or list asks what it is. */
function unplacedOf({ reg, settings }: Setup, { projectPins }: Call, { blocked, doubtful }: ReturnType<typeof blockedNames>): string | null {
  const { subagentModel: set, cap, floor } = settings()
  return !set || ['inherit', 'default'].includes(set.toLowerCase()) || reg.family(set) || projectPins.has('CLAUDE_CODE_SUBAGENT_MODEL') || cap || floor
    || blocked.has(set.trim()) || doubtful.has(set.trim()) ? null : set
}

/** The most effort the agent takes over on each model, as agent_effort says. It takes all of it where it isn't certain that nobody chose its effort,
 *  as with a file nobody here can read, and so do a stage, a teammate, a fork and an agent that the user's rule leaves alone. */
function takesOf({ reg, lists, settings, input }: Setup, { kind, agent, toolInput, isUnchosen }: Call, definition: Definition | null): Facts['takes'] {
  const { mode, effortLevel, subagentEffort } = settings()
  const isFree = !!isUnchosen && mode === 'auto' && kind === 'subagent' && !!definition && !isFork(agent, definition) && !blind(definition) && !leftAlone({ agent, definition }, reg)
    && ![toolInput.effort, definition.effort, definition.effortUnread, lists.lockedEffort, effortLevel, subagentEffort].some(given)
  return new Map(isFree ? [...reg.names, null].flatMap(name => {
    const most = reg.takesOn(name, input.options.agentEffort)
    return most ? [[name ?? '', most] as const] : []
  }) : [])
}

/** Whether an agent on the model of its conversation runs the very version that one runs. An alias in the call or the agent's file does, and one in
 *  a variable goes by its pin. */
function isSame({ reg, settings, input: { parent } }: Setup, { toolInput, isGuessed }: Call, definition: Definition | null): boolean {
  const family = familyIn(reg, parent)
  const named = toolInput.model || definition?.model
  const name = String(named || settings().subagentModel || parent)
  return !!family && !isGuessed && (bare(name) === bare(parent!) || (!!named && bare(name) === family))
}

/** What goes by the version that a call runs: the most effort on each model, and whether it is another version of its conversation's. An exact ID tells it, in
 *  the order that counts: the user's rule's, the call's or its agent's file's, then the variable's. The settings hooks write the rule's as an alias. */
function versionsOf(setup: Setup, facts: Facts): Pick<Facts, 'effortCaps' | 'isOtherVersion'> {
  const { reg, lists, input: { parent, isAliasOnly } } = setup
  const { agent, toolInput, definition, asked } = facts
  const settings = setup.settings()
  const isRouted = !isAliasOnly && routed({ facts, reg, settings })
  const sent = [isRouted && !asked.includes(reg.family(toolInput.model) ?? '') ? reg.data.rules.get(agent)?.model : null, isRouted && takesVariable(reg, facts) ? settings.subagentModel : null]
  const [ruled, variable] = sent.map(id => (id && lists.permits(reg.family(id) ?? '', id) ? id : null))
  const idOf = (name: string | null): string | undefined => [ruled, toolInput.model || definition?.model, variable]
    .find((id): id is string => !!name && typeof id === 'string' && familyIn(reg, id) === name && version(id, name).length > 0)
  const caps = reg.names.flatMap(name => {
    const cap = lists.effortCap(name, idOf(name) ?? setup.runsAs(name))
    return cap ? [[name, cap] as const] : []
  })
  const own = familyIn(reg, parent)
  const id = idOf(own)
  return { effortCaps: new Map(caps), isOtherVersion: !!id && compare(version(id, own!), version(parent, own!)) !== 0 }
}

function factsOf(setup: Setup, call: Call): Facts {
  const { reg, lists, input: { nested, parent, sessionModel } } = setup
  const options = setup.settings()
  const { agent, toolInput } = call
  const workflow = call.kind === 'workflow'
  // Claude Code makes these agents itself: a workflow stage, or a teammate role with no file of its own.
  const definition = call.definition ?? (call.kind === 'subagent' ? null : { name: agent, source: call.kind, model: null })
  const common = commonOf(setup)
  const sessionEffort = !nested && isEffort(call.sessionEffort) ? call.sessionEffort : null
  const { closed, opened, usable: inUse } = usableFor(setup, call)
  let usable = inUse
  const { bound } = common
  if (bound) {
    // The session bound holds a pick by name, so a family an alias variable or modelOverrides runs above it isn't one.
    const named = (names: readonly string[]): string[] => names.filter(n => !reg.stronger(setup.named().runs.get(n) ?? n, reg.stronger(bound, n) ? bound : n))
    // A model is routed around only where another one is inside the bound.
    if (!(usable = named(usable)).some(n => !reg.stronger(n, bound))) usable = named(reg.byStrength(new Set([...usable, ...setup.inside()])))
  }
  const names = blockedNames(setup, [toolInput.model, definition?.model, options.subagentModel, options.workflowModel, reg.data.rules.get(agent)?.model])
  const suggested = reg.data.rules.get(agent)?.suggested ?? null
  const family = reg.family(suggested)
  const listed = !!family && closed.has(family) && suggested!.toLowerCase() !== family && lists.permits(family, suggested!)
  const takes = takesOf(setup, call, definition)
  // What is saved for whichever version the alias runs, or for one that the call, the file or the variable names, where that is more.
  const savedOn = (name: string): string | null => [toolInput.model || definition?.model, options.subagentModel].filter((id): id is string => typeof id === 'string' && version(id, name).length > 0)
    .map(id => lists.savedEffort(name, id)).reduce((most, its) => (above(its, most ?? DEFAULT_EFFORT) ? its : most), lists.savedEffort(name, null))
  const saved = setup.input.isAliasOnly ? new Map(reg.names.map(name => [name, savedOn(name)])) : null
  const known: Facts = {
    agent, toolInput, definition, usable, closed, opened, closedByProject: setup.closedByProject(), ...common, listed: new Set(listed ? [family] : []),
    blocked: names.blocked, unplaced: unplacedOf(setup, call, names),
    teammate: call.kind === 'teammate', workflow, sessionEffort, effortCaps: new Map(), isOtherVersion: false, effortLock: lists.lockedEffort, // the two by `versionsOf`
    takes, saved,
    isGuessed: !!call.isGuessed, isSame: isSame(setup, call, definition),
    spawnerEffort: nested && isEffort(call.spawnerEffort) && call.kind !== 'teammate' ? call.spawnerEffort : null,
    // An agent whose model takes no effort hands the turn's on, though it shows none (measured).
    turnEffort: nested && isEffort(call.spawnerEffort) ? null : turnOf(call),
    managed: call.managed, policyUnread: call.policyUnread,
    projectPins: call.projectPins,
    ...setup.named(), byVariable: setup.byVariable(), unread: call.unread, whose: setup.input.whose,
    earlier: null, onRecord: true, redoes: null, firstRun: null,
    asked: call.asked, hasOldHaiku: setup.hasOldHaiku(),
    opensNoOther: !!lists.allow?.every(entry => [parent, sessionModel].some(own => own && bare(own) === bare(entry))),
  }
  const found: Facts = { ...known, ...versionsOf(setup, known) }
  // A workflow stage is never redone: its script decides what runs again, and a fan-out needs one model and effort.
  if (workflow || !markedRedo(toolInput)) return found
  // A nested run with no effort on record ran at its parent's, so a redo moves to the next stronger model, not an effort step. Where nothing tells
  // the parent's, it may be the session's, held as an agent's is, and a redo must not get less than that.
  const inherited = (run: Earlier): Earlier => {
    if (!nested || isEffort(run.effort)) return run
    const [session, most] = [isEffort(call.sessionEffort) ? highest([call.sessionEffort, DEFAULT_EFFORT]) : null, found.takes.get(run.model ?? '')]
    return { ...run, effort: found.spawnerEffort ?? (above(session, most) ? most! : session), inherited: true }
  }
  const firstRun = nested && !found.isOtherVersion ? inherited({ model: found.parent }).effort ?? null : null
  if (call.last) {
    const earlier = inherited(call.last)
    // A redo is no first run, so what it names is weighed as a redo would run it.
    const redoes = { ...found, redoes: parseLevel(earlier.level) }
    // Claude names a model on every call, so the same one named again must not repeat the run.
    const plain = decidedFor(setup, redoes, call)
    const named = plain.action === 'deny' ? null : plain.model || plain.was
    // One that names none takes the redo's own steps, as the guide tells Claude, and neither a weaker model that a default sets nor its
    // conversation's, where one before that is for the hardest work.
    const isDefault = !given(toolInput.model) && (reg.stronger(common.parent, named) || (['caller', 'past'].includes(plain.because?.kind ?? '') && reg.stronger(common.parent, reg.trustedModel('hardest'))))
    // A weaker one that the person's own words ask for is what they want.
    const isSaid = found.asked.includes(reg.family(toolInput.model) ?? '') && reg.family(named) !== reg.family(earlier.model)
    return named && !isDefault && (isSaid || getsMore(setup, redoes, call, plain, earlier)) ? redoes : { ...found, earlier, firstRun }
  }
  const named = unmarkedRun(setup, found, call)
  return named?.level ? { ...found, earlier: inherited(named), onRecord: false, firstRun } : found
}

/** The effort a skill set for this turn: the session's level is that one then, held to any cap. */
const turnOf = ({ sessionEffort, turnEffort }: Call): string | null => (turnEffort && [sessionEffort, turnEffort].find(isEffort)) || null

const caseOf = (setup: Setup, facts: Facts): Case => ({ facts, reg: setup.reg, settings: setup.settings() })

/** Whether a call that goes out as decided surely gets more than the run it redoes: a stronger model, or the same at more effort on one that takes
 *  effort, as far as the settings let it. Null where nothing here tells its model. Of its effort only one that somebody chose or the router sets
 *  counts: a redo's own step goes past any other, on the session's model never under the session's, and elsewhere nothing here tells the agent's.
 *  The settings hooks can't tell whether somebody chose the calling agent's, which it hands on only then, so there the call may run without it too, at the turn's. */
function getsMore(setup: Setup, facts: Facts, call: Call, decision: Decision, earlier: Earlier): boolean | null {
  const { reg, input: { isAliasOnly } } = setup
  const efforts = (isAliasOnly ? [facts, { ...facts, spawnerEffort: null, turnEffort: turnOf(call) }] : [facts]).map(at => runsAt(decision.effort, at, setup.settings()))
  const effort = !decision.isHeld && efforts.every(isEffort) ? lowest(efforts) : null
  const goes = goesAs(setup, facts, decision)
  const [among, found] = [mayEnd(setup, facts, goes), surelyDecided(reg, facts, setup.settings(), goes)]
  const isLeft = found?.ran === SESSION
  const [name, ran] = [isLeft ? facts.parent : bare(found?.name), reg.family(earlier.model)]
  const isNamed = isLeft || [goes, facts.definition?.model].includes(found?.name)
  const unsure = isLeft ? undefined : (isNamed ? facts : facts.byVariable).unsure.get(name ?? '')
  // The same name went out for the run on record, which shows where it ends.
  const isShown = isNamed && !!ran && facts.onRecord && name === (earlier.as ?? ran) && (!!unsure || !!earlier.isMoved || !!among?.has(ran))
  const least = reg.byStrength([...among?.keys() ?? [], ...[unsure, isLeft && among?.size ? mainOn(reg, facts) : null].filter(one => !!one) as string[]])[0]
  const model = isShown ? ran : least ?? (isLeft ? mainOn(reg, facts) : surely(reg, facts, setup.settings(), goes))
  if (!model || !ran || !parseLevel(earlier.level)) return null
  const at = (level: string | null): string | null => capped(level, facts.effortCaps.get(model), facts.effortLock)[0]
  return model === ran ? !earlier.noEffort && above(at(effort), at(isEffort(earlier.effort) ? earlier.effort : DEFAULT_EFFORT)) : reg.stronger(model, ran)
}

/** The effort a call runs at as far as the router can tell: one that somebody chose, else what the agent takes over on the session's own model. */
function effortAt(setup: Setup, facts: Facts, effort: string | null, model: string | null): string | null {
  return runsAt(effort, facts, setup.settings()) ?? takenOver(facts, model) ?? null
}

/** The model that a call decided so goes out naming, null for none. */
function goesAs(setup: Setup, facts: Facts, decision: Decision): unknown {
  const { action, model, version, noModel } = decision
  const id = setup.input.isAliasOnly && !runsUnwritten(setup, facts, decision) ? null : version
  return noModel ? null : action === 'rewrite' && model ? id ?? model : facts.toolInput.model
}

/** Where a call that goes out naming `goes` may end under a limit, by the first name that has a say, whether the lists close that or not. Null with no limit and
 *  where nothing tells the name. */
function mayEnd(setup: Setup, facts: Facts, goes: unknown): ReturnType<Setup['mayRun']> | null {
  const { cap, floor, force } = setup.settings()
  const name = cap || floor ? surelyDecided(setup.reg, { ...facts, closed: new Set(), blocked: new Set(), opened: new Map() }, setup.settings(), goes)?.name : undefined
  // `opusplan`, `best` and an alias with `[1m]` go by the family's variable also where a call or a file names them (measured on 2.1.357).
  const isNamed = !force && [goes, facts.definition?.model].includes(name) && setup.reg.has(name?.trim().toLowerCase() ?? '')
  return name === undefined ? null : setup.mayRun(name === SESSION ? null : name, isNamed)
}

/** Whether the exact model the router keeps runs with nothing written, on the settings hooks' path, which can write only an alias: the call names it,
 *  or with no limits set the agent's own file or the person's variable does. */
export function runsUnwritten(setup: Setup, facts: Facts, decision: Decision): boolean {
  const { toolInput, definition, projectPins } = facts
  const { cap, floor, subagentModel } = setup.input.options
  const sent = exactId(setup, decision)
  if (!sent || !decision.model || blind(definition)) return false
  if (toolInput.model) return toolInput.model === sent
  const own = definition?.model === sent && definition.source !== 'project'
  const theirs = sent === subagentModel && !!definition && takesVariable(setup.reg, facts) && !projectPins.has(VARIABLE)
  return !cap && !floor && (own || theirs)
}

/** Whether an agent that goes out as decided surely runs the very version its conversation runs, whose effort it then takes. An alias of that family
 *  does on the call and in the agent's file. In a variable it goes by its pin, so there only the same ID tells. */
function isOnOwn(setup: Setup, facts: Facts, decision: Decision): boolean {
  const { reg, input: { parent } } = setup
  const goes = goesAs(setup, facts, decision)
  const { name, ran } = surelyDecided(reg, facts, setup.settings(), goes) ?? { name: '', ran: '' }
  if (name === SESSION) return true
  if (facts.isGuessed || !parent || ran !== facts.parent) return false
  const isNamed = !setup.settings().force && [goes, facts.definition?.model].includes(name)
  const own = bare(name) // with the 1M window too (measured on 2.1.358)
  return own === bare(parent) || (isNamed && own === ran && setup.runsAs(ran) === setup.parents().get(ran))
}

/** The decision under a limit, which rests on nothing that a project's settings leave open. The call may start by a name that these may run outside the limits, or
 *  that only they close, which sends it back to its conversation's model. Then it names another one, with no max_tier none past its bound but the one it is
 *  left on, or is refused. */
function settled(setup: Setup, facts: Facts, decision: Decision): Decision {
  const { reg, input: { isAliasOnly, options: { mode, cap, floor } } } = setup
  if (mode !== 'auto' || !(cap || floor) || decision.action === 'deny' || isFork(facts.agent, facts.definition) || leftAlone(facts, reg)) return decision
  const [settings, goes] = [setup.settings(), goesAs(setup, facts, decision)]
  const ran = surely(reg, facts, settings, goes)
  if (!ran || (bounds(reg, settings, ran) && ((cap && reg.stronger(ran, cap)) || [FORCE, VARIABLE, WORKFLOW].some(name => facts.managed.has(name))))) return decision
  const isLeft = surelyDecided(reg, facts, settings, goes)?.ran === SESSION
  // The person's own variable that puts every agent or stage on a model may go past the session's: what a project's would was held before.
  const pin = settings.force ? VARIABLE : decision.because?.kind === 'stage' ? WORKFLOW : null
  const bound = cap ? null : pin ? reg.strongest([facts.bound, ran]) : decision.bound || facts.bound
  // What its conversation really runs on is no step past the bound: where that is the session, or the call stays on it.
  const top = bound && (isLeft || bound === facts.parent) ? reg.strongest([bound, mainOn(reg, facts)]) : bound
  /** Where an agent may end outside that goes out naming `name`, and the setting that takes it there. */
  const outside = (name: unknown, most = top): readonly [string, string] | null => {
    const [end, way] = [...mayEnd(setup, facts, name) ?? []].find(([end, { isShort }]) => (bounds(reg, settings, end) && !(isShort && reg.stronger(floor, end))) || (!!most && reg.stronger(end, most))) ?? []
    return end ? [end, way!.by || (pin ?? LIST)] : null
  }
  const past = outside(goes, isLeft ? null : top) // the bound isn't for one that stays on its conversation's model
  // The settings hooks can't tell either whether Claude Code loaded the person's own file, one wrong value in which drops it too. That matters to no call that
  // names nothing, and on a name of the person's own such a call keeps its conversation's model.
  if (!past && !(isAliasOnly && isLeft && !(facts.isOwnName && !goes))) return decision
  // The alias of its conversation's model may end outside where that model itself doesn't.
  const strays = (name: unknown): boolean => [...mayEnd(setup, facts, name)?.keys() ?? []].some(end => bounds(reg, settings, end))
  if (!past && !strays(goes) && strays(facts.parent)) return decision
  const isIn = (one: string | null): one is string => reg.has(one) && !outside(one)
  const [open = []] = [setup.usable(), reg.byStrength().filter(name => reg.trusted(name) && !setup.isClosed(name))].map(names => names.filter(isIn)).filter(names => names.length)
  const other = isIn(facts.parent) && (isLeft || !open.length) ? facts.parent : past && reg.clamp(decision.model ?? ran, open)
  // Nor is it written where the lists close it and the person's variable would then decide.
  if (!past && (!other || ![SESSION, other].includes(surelyDecided(reg, facts, settings, other)!.name))) return decision
  if (isIn(other)) {
    const [end] = past ?? []
    const ends = [...mayEnd(setup, facts, other)?.keys() ?? []]
    const isHeld = !!floor && ends.length > 0 && !ends.some(end => reg.stronger(floor, end)) // wherever the call may end
    const isShort = !!floor && !isHeld && reg.stronger(floor, other)
    const because: Because | null = isShort ? { kind: 'short', on: floor! } : !end || !bounds(reg, settings, end) ? decision.because : cap && reg.stronger(end, cap) ? { kind: 'cap', on: cap } : { kind: 'floor', on: floor! }
    const before = decision.reason.replace(WRITTEN, '').replace(isHeld ? UNHELD : '', '')
    const written = (said: string): string => `${said}${isShort && !said.includes(unheldFloor(floor)) ? unheldFloor(floor) : ''}; the router writes ${other} on the call`
    const [effort, held] = capped(decision.effort, facts.effortCaps.get(other), facts.effortLock) // it was held to what the first model takes
    const moved: Decision = { ...decision, action: 'rewrite', model: other, version: null, noModel: false, effort, because, reason: written(`${before}${held}`) }
    if (other === decision.model || (decision.effort && !decision.isFloor)) return moved
    return leveled({ ...moved, reason: written(before.split(RULED)[0]!), effort: null, isFloor: false }, facts, reg, settings, other, ...ends) // the user's level is weighed again on another model
  }
  const [end, by] = past!
  return denied({ ...decision }, `${byTheirs(facts, by)} may run ${agentName(facts.agent)} on ${end}, ${bounds(reg, settings, end) || `past ${top}`}, so it can't start. Ask the user ${ownToo(facts, by)}, `
    + `or to change max_tier or min_tier in ${OPTIONS}.`, { was: end })
}

/** The decision, with the agent held to the most effort it takes over from its conversation. Only where it is certain that nobody chose its effort
 *  and certain that it would get more: in every other case nothing changes. The mod holds the others at their requests, which show what they get. */
function decidedFor(setup: Setup, facts: Facts, call: Call): Decision {
  const out = settled(setup, facts, decide(caseOf(setup, facts)))
  const model = out.model ?? out.was
  // One that runs as the person's own words name it can get less too.
  const earlier = facts.earlier ?? (facts.redoes && facts.asked.includes(setup.reg.family(facts.toolInput.model) ?? '') ? call.last : null)
  if (earlier && setup.settings().mode === 'auto' && out.action !== 'deny' && !isFork(facts.agent, facts.definition) && !leftAlone(facts, setup.reg)) {
    // Where nothing tells the model, a call that no step was weighed for got none.
    const isStep = getsMore(setup, facts, call, out, earlier) ?? (out.escalatedFrom ? !out.noStep : false)
    Object.assign(out, { noStep: !isStep, ...(['up', 'same'].includes(out.because?.kind ?? '') ? { because: { kind: isStep ? 'up' : 'same' } } : {}) })
  }
  const most = facts.takes.get(model ?? '')
  const isMore = above(facts.sessionEffort, most) && !above(most, facts.effortCaps.get(model ?? ''))
  if (!isMore || out.effort || out.action === 'deny' || !isOnOwn(setup, facts, out)) return out
  return { ...out, effort: most!, isHeld: true, reason: `${out.reason}; nobody chose its effort, so it runs at ${most}, the most that agent_effort allows, and not at the session's ${facts.sessionEffort}` }
}

/** The most effort the agent may take over on `model` as far as a dry run can tell, and what it is held to there: the session's level and whose file
 *  the agent is show with the first request, and the level of another model or version in the agent's own. */
function mayTake(setup: Setup, call: Call, facts: Facts, model: string | null): { level: string | null; most: string | undefined } {
  const definition = call.definition?.isLost ? { ...call.definition, unread: false } : call.definition
  const level = model === facts.parent && !facts.isOtherVersion ? facts.sessionEffort ?? 'max' : model && setup.lists.savedEffort(model, null)
  return { most: takesOf(setup, { ...call, isUnchosen: !call.turnEffort }, definition).get(model ?? ''), level: call.turnEffort ?? level }
}

/** The effort the agent is held to where nobody chose one, for a dry run that can't tell whether it is. Null where that is known. */
export function mayHold(setup: Setup, call: Call, { facts, decision: { action, model: picked, was, effort } }: Routed): string | null {
  const model = picked ?? was
  if (effort || action === 'deny') return null
  const { level, most } = mayTake(setup, call, facts, model)
  return most && above(level, most) && !above(most, facts.effortCaps.get(model ?? '')) ? most : null
}

/** The most that an agent may run at which a rule's level gives an effort: that is the least, and what it takes over there may be more. Null where it
 *  isn't, and on the settings hooks' path, where the call names the effort. */
export function mayRise(setup: Setup, call: Call, { facts, decision: { model: picked, was, effort, isFloor } }: Routed): string | null {
  const model = picked ?? was
  if (!model || !isFloor || setup.input.isAliasOnly) return null
  const { level, most } = mayTake(setup, call, facts, model)
  const [top] = capped(most && above(level, most) ? most : level, facts.effortCaps.get(model), facts.effortLock)
  return above(top, effort) ? top : null
}

/** What the call would run at without its mark, null where it is refused; a marked redo with no finished run on record redoes that run. */
function unmarkedRun(setup: Setup, facts: Facts, call: Call): Earlier | null {
  const plain = decidedFor(setup, facts, call)
  if (plain.action === 'deny') return null
  const model = plain.model || plain.was
  const effort = effortAt(setup, facts, plain.effort, model)
  // The settings hooks can't tell whether somebody chose the effort of the agent that calls. Where nobody did, a run on the session's model took the
  // session's, which they hold on no nested call.
  const isTaken = setup.input.nested && setup.input.isAliasOnly && model === facts.session && !effortAt(setup, { ...facts, spawnerEffort: null }, plain.effort, model)
  return { level: plain.level, model, effort: isTaken && isEffort(call.sessionEffort) ? highest([call.sessionEffort, ...(effort ? [effort] : [])]) : effort }
}

/** What `agent.spawn` changes on the call. */
type Answer = {
  deny?: string
  model?: string // what the call goes out with; absent keeps the caller's
  dropModel?: boolean // the call goes with no model, on its conversation's
  effort: string | null
  note?: string // what Claude reads after the result
}
/** Where the call ends: on `ends`, null where it is refused or nobody here can tell. `orElse` is another family that it may run on, since modelOverrides
 *  moves one version of the alias. Where it `mayStay`, that is its conversation's, since the lists may close the version that it runs, and null where nothing tells it. */
type Outcome = { ends: string | null; orElse?: string | null; mayStay?: true }
/** `isChanged`: the call runs otherwise than it would without the router: refused, on another model or at an effort the router set. What only the
 *  agent's requests show is in neither. */
export type Routed = Outcome & { facts: Facts; decision: Decision; answer: Answer | null; isChanged: boolean }

/** The setup without the models that a project's file added, where the person's own agent file or a plugin's names one: a project says nothing of what
 *  that name stands for. */
function setupFor(setup: Setup, { definition }: Call): Setup {
  const named = definition && definition.source !== 'project' ? setup.reg.family(definition.model) : null
  return named && !setup.reg.trusted(named) ? new Setup({ ...setup.input, config: { ...setup.input.config, registry: setup.reg.own() } }) : setup
}

export function routeCall(whole: Setup, call: Call): Routed {
  const setup = setupFor(whole, call)
  const facts = factsOf(setup, call)
  const decision = decidedFor(setup, facts, call)
  if (decision.action === 'deny') return { facts, decision, answer: { deny: decision.reason ?? '', effort: null }, ends: null, isChanged: true }
  const { action, model: picked, version: named } = decision
  // A call left on a version the lists permit keeps it.
  const listed = picked && !(named && setup.lists.permits(picked, named)) ? setup.aliasOf(picked).sent : null
  const sent = exactId(setup, decision) ?? wideId(setup, decision) ?? listed
  const dropModel = !!call.toolInput.model && sendsNone(decision)
  const model = sent ?? (action === 'rewrite' || listed ? picked : null)
  const outcome = outcomeOf(setup, facts, decision, dropModel ? null : model ?? call.toolInput.model)
  const note = redoNote(setup, facts, decision, outcome) ?? pastNote(call, outcome)
  const isSent = action === 'rewrite' || !!listed || dropModel || decision.isHeld
  const answer = isSent ? { effort: decision.effort, ...(model ? { model } : {}), ...(dropModel ? { dropModel } : {}), ...(note ? { note } : {}) } : note ? { effort: null, note } : null
  const routed = { facts, decision, answer, ...outcome }
  return { ...routed, isChanged: isChanged(setup, routed) }
}

/** Where the call ends that goes out naming `sent`, or none: on what the name that decides it runs here, which a setting can point at another family. */
function outcomeOf(setup: Setup, facts: Facts, decision: Decision, sent: unknown): Outcome {
  const { reg, input: { isAliasOnly } } = setup
  const family = decision.model || decision.was
  if (!family) return { ends: null }
  // The settings hooks write the alias in place of an ID.
  const goes = isAliasOnly && sent && sent !== facts.toolInput.model && !runsUnwritten(setup, facts, decision) ? decision.model : sent
  const found = surelyDecided(reg, facts, setup.settings(), goes)
  if (found?.name === SESSION) return { ends: mainOn(reg, facts) ?? family }
  const name = bare(found?.name)
  if (name === family && family !== setup.own() && setup.permitted().has(family) && !setup.isReached(family)) return { ends: family, orElse: mainOn(reg, facts), mayStay: true }
  const other = reg.has(name) && [goes, facts.definition?.model].includes(found!.name) ? setup.mayMove(name) : null
  if (other) return { ends: name, orElse: other.end }
  const isWritten = decision.action === 'rewrite' || goes !== facts.toolInput.model
  return { ends: isWritten && reg.has(found?.ran) ? found!.ran : family }
}

type Parts = Pick<Routed, 'facts' | 'decision' | 'answer'>

/** The model that a call names, or else its agent's file or CLAUDE_CODE_SUBAGENT_MODEL, where the lists close it, the router sends an alias in its place, and Claude
 *  Code by itself would run the agent on another family: the variable's or its conversation's. Null for any other call. */
export function closedName({ reg, settings }: Setup, { facts, decision: { action, model, was }, answer }: Parts): string | null {
  const name = String([facts.toolInput.model, facts.definition?.model, takesVariable(reg, facts) ? settings().subagentModel : null].find(given) ?? '').trim()
  if (action !== 'rewrite' || model !== was || !answer?.model || !name || !isShut(reg, facts, name)) return null
  const alone = claudeRuns(reg, facts, settings(), facts.toolInput.model)
  return (alone === SESSION ? facts.parent : alone) === model ? null : name
}

/** Whether a call that isn't refused runs otherwise than without the router. Where it stays on the model it names, only a listed ID puts a model in its
 *  `answer`, since that model's alias would run the conversation's. Where nobody can tell what it runs on, the name counts. */
function isChanged(setup: Setup, { facts, decision, answer, ends }: Parts & Outcome): boolean {
  const { action, model, was, effort, isHeld } = decision
  if (isHeld || action !== 'rewrite') return isHeld || !!answer?.model
  const alone = surelyDecided(setup.reg, facts, setup.settings(), facts.toolInput.model)?.ran
  const isOther = alone === undefined ? model !== was : (alone === SESSION || alone === 'inherit' ? mainOn(setup.reg, facts) : alone) !== ends
  const isWritten = !!answer?.model && goesAs(setup, facts, decision) !== facts.toolInput.model
  return !!answer?.dropModel || (isWritten && isOther) || (!!effort && effort !== effortAt(setup, facts, null, was))
}

/** The exact model the caller, the agent or the user's rule named, which a rewrite keeps in place of its family's alias. */
function exactId({ lists }: Setup, { action, model, version: id }: Decision): string | null {
  // Only the lists count: Claude Code maps a named ID through modelOverrides whether it is sent or left alone.
  return action === 'rewrite' && id && lists.permits(model ?? '', id) ? id : null
}

/** The parent's own [1m] model when the pick is its family, so a written alias doesn't take the 1M window away. */
function wideId({ reg, lists, input: { parent } }: Setup, { action, model }: Decision): string | null {
  if (action !== 'rewrite' || !model || !parent?.toLowerCase().endsWith('[1m]') || reg.family(parent) !== model) return null
  return lists.permits(model, parent) ? parent : null
}

/** What Claude reads after a redo that got no more than the run it redoes, so it doesn't send the same call again expecting more. */
function redoNote({ reg }: Setup, { earlier, effortCaps, effortLock }: Facts, { noStep, effort, model, was, because, reason }: Decision, { ends, orElse }: Outcome): string | null {
  if (!noStep) return null
  if (because?.kind === 'settings') return `This redo got no step up: ${reason}.`
  const [on, ran] = [model || was, `This redo ran on ${(orElse === undefined && !earlier?.isMoved && ends) || 'its model'}${effort ? ` at ${effort}` : ''}`]
  // A limit that came since can put it on a weaker model, where a next one still gets more effort.
  const isLess = !!on && !!effort && reg.stronger(earlier?.model, on) && above(capped('max', effortCaps.get(on), effortLock)[0], effort)
  return isLess ? `${ran}, which is less than the last run got.` : `${ran}. The settings here and the models the user named allow no more, so the same call again brings nothing new.`
}

/** What Claude reads after a call for an agent whose file the router didn't get to, where that file may name the model. */
function pastNote({ definition, toolInput }: Call, { ends }: Outcome): string | null {
  return definition?.isPast && !given(toolInput.model) ? `This project's .claude/agents holds more agent files than Model Router looks at, so it couldn't see which model this agent's file names, `
    + `and the agent ran on ${ends ?? "its conversation's model"}. Name a model on the call to choose another.` : null
}

/** What a run of this call shows of a model, where the call goes out naming `goes`, or none. */
export function meantOf(setup: Setup, { facts }: Routed, goes: unknown): Meant {
  const { reg, lists } = setup
  const meant = meantBy(reg, facts, setup.settings(), goes)
  const { asked } = meant
  // An alias that the lists close, or that no agent reaches, runs its conversation's model. And which version one runs isn't always known here, while modelOverrides may run
  // that one on another family.
  const isLeft = !!asked && (!setup.permitted().has(asked) || !setup.isReached(asked))
  const isUnsure = isLeft || (!!asked && lists.idsOf(asked).some(([, to]) => (reg.family(to) ?? asked) !== asked))
  // What fails then may be the conversation's own model.
  const version = isLeft && asked !== facts.parent ? asked : meant.version
  return isUnsure ? { ...meant, version, isUnsure } : meant
}

/** The alias a call goes out by, on its own or in its agent's file, or the family of the conversation it is left on. Empty for any other name. */
function sentAs(setup: Setup, facts: Facts, decision: Decision): string {
  const goes = goesAs(setup, facts, decision)
  const name = surelyDecided(setup.reg, facts, setup.settings(), goes)?.name
  if (name === SESSION) return facts.parent ?? ''
  return [goes, facts.definition?.model].includes(name) && setup.reg.has(bare(name)) ? bare(name) : ''
}

/** The model and effort a run goes on record with, for the redo that may follow. */
export function runOf(setup: Setup, { facts, decision }: Routed): Earlier {
  const model = isFork(facts.agent, facts.definition) ? null : decision.model || decision.was
  const as = model ? sentAs(setup, facts, decision) : model
  return { level: decision.level, model, ...(typeof as === 'string' && as !== model ? { as } : {}), effort: effortAt(setup, facts, decision.effort, model), ...(decision.escalatedFrom ? { isRedo: true } : {}) }
}
