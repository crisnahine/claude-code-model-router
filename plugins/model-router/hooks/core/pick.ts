// The model and effort one call gets, before a project's values are weighed (route.ts does that).
import { blind, claudeRuns, envEffort, isFork, movedText, mover, readOnly, runsAs, SESSION, unmoved } from './claude'
import { above, below, capped, DEFAULT_EFFORT, isEffort, LEVELS, oneStep, parseLevel, rank, step } from './levels'
import type { Level } from './levels'
import { blank, bounds, boundText, denied, FORCE, keptBy, movedWhy, onSession, outside, pinned as pinnedTo, projectAbove, refused,
  sessionFloor, unknownForce, unplacedForce, VARIABLE, WORKFLOW } from './limits'
import type { Pin } from './limits'
import { lower } from './registry'
import type { Registry } from './registry'
import { given, plain, strip, withNote } from './text'
import type { Decision, Definition, Earlier, Facts, Rule, Settings } from './types'

const PLUGIN = 'model-router'
const JUDGES = [`${PLUGIN}:reviewer`, `${PLUGIN}:architect`]

/** The exact ID someone named, which only survives a cap that keeps its family, and where it runs on nothing stronger than that does:
 *  `opusplan` can. */
export const exactly = (reg: Registry, facts: Pick<Facts, 'runs'>, named: unknown, final: string | null): string | null =>
  typeof named === 'string' && named.toLowerCase() !== final && reg.family(named) === final
    && !reg.stronger(runsAs(reg, facts, named), runsAs(reg, facts, final)) ? named : null

/** Whether the call sent with no model runs on the session's model. */
export function noModel(reg: Registry, facts: Facts, settings: Settings): boolean {
  if (blind(facts.definition)) return false
  return facts.sentBare ?? claudeRuns(reg, facts, settings, null) === SESSION
}

/** The user's own rule `route: false` names this agent, and no project file of that name may run in its place. */
export const leftAlone = (facts: Facts, reg: Registry): boolean =>
  reg.data.rules.get(facts.agent)?.route === false && facts.definition?.source !== 'project'

const effortOf = (done: Earlier): string => (isEffort(done.effort) ? done.effort : DEFAULT_EFFORT)
const heldClause = (out: Decision): string => (out.held ? `; ${out.held}` : '')

/** `model`, or the session's when `model` is the shipped standard level's and stronger. */
function standardHeld(reg: Registry, facts: Facts, model: string | null): string | null {
  return !reg.data.ownStandard && model === reg.trustedModel('standard') && reg.has(facts.session) && reg.stronger(model, facts.session)
    ? facts.session : model
}

/** What names a model for the call, as `topOf` and `firstLine` weigh it: the agent's file and the variable by what they run where no
 *  project's settings move their names, since a project can't raise its own bound. */
type Named = { rule: Rule; pinned: string | null; variable: string | null; pick: Level | null; inherits: boolean; implementer: boolean }

/** With no max_tier, the strongest model a call may run on: the session's bound, or what someone outside the project
 *  chose for it, if stronger. Null with a cap. */
function topOf(reg: Registry, facts: Facts, by: Named): string | null {
  if (!facts.bound) return null
  return reg.strongest([facts.bound, by.implementer || facts.definition?.source === 'project' ? null : by.pinned,
    reg.family(by.rule.model), facts.projectPins.has(VARIABLE) ? null : by.variable, by.inherits ? facts.parent : null,
    reg.trustedModel(by.rule.level), by.pick === 'standard' && !reg.data.ownStandard ? null : reg.trustedModel(by.pick),
    facts.teammate ? standardHeld(reg, facts, reg.trustedModel('standard')) : null])
}

/** The strongest model a call's first run may get: the strongest usable one under the session's, or a stronger one the
 *  person chose. Null when that weaker model is the registry's weakest, or the session's model isn't known. */
function firstLine(reg: Registry, facts: Facts, by: Named): string | null {
  const main = facts.session
  const under = reg.strongest(reg.has(main) ? facts.usable.filter(n => reg.trusted(n) && reg.stronger(main, n)) : [])
  if (!under || !reg.stronger(under, reg.weakest(reg.names.filter(n => reg.trusted(n))))) return null
  const theirs = facts.definition?.source === 'user'
  return reg.strongest([under, reg.family(facts.asked), reg.family(by.rule.model), reg.trustedModel(by.rule.level),
    reg.trustedModel(by.pick), facts.teammate ? reg.trustedModel('standard') : null, theirs ? by.pinned : null,
    by.inherits && theirs ? facts.parent : null, facts.projectPins.has(VARIABLE) ? null : by.variable])
}

/** The user's `unnamed` setting's model for an unnamed call on standard, in a session on a stronger model. */
function unnamedModel(reg: Registry, facts: Facts): string | null {
  const model = reg.data.unnamed ? reg.select(reg.data.unnamed.needs) : null
  return model && facts.usable.includes(model) && reg.has(facts.session) && reg.stronger(facts.session, model) ? model : null
}

/** Whether a rule's level moves a call on the parent's model: the user's wherever the call stands below it, a project's
 *  only when its model is stronger than the call's. */
function floorLifts(reg: Registry, rule: Rule, floor: Level, level: Level | null, runsOn: string | null, usable: readonly string[]): boolean {
  if (rule.level) return lower(level, floor)
  const lift = reg.clamp(reg.modelFor(floor) ?? '', usable)
  if (runsOn === null) return !reg.names.some(n => reg.trusted(n) && reg.stronger(n, lift))
  return lower(level, floor) && reg.stronger(lift, runsOn)
}

const redoLevel = (reg: Registry, model: string | null, effort: string | null, done: Level): Level =>
  LEVELS[Math.max(rank(reg.rung(model, effort) ?? done), Math.min(rank(done), rank('standard')))]!

/** Nothing usable: say which limit leaves nothing, or leave the call alone where the lists close every model. */
function nothingUsable(out: Decision, facts: Facts, reg: Registry, settings: Settings): Decision {
  if (reg.names.every(n => facts.closed.has(n))) {
    out.reason = 'availableModels and deniedModels leave no registry model open here, so the call is left as it is'
    return out
  }
  const cap = settings.cap
  const opened = reg.byStrength().filter(n => !facts.closed.has(n))
  const moved = cap ? opened.find(n => facts.runs.has(n) && !reg.stronger(n, cap)) : undefined
  if (moved) {
    const by = facts.movedBy.get(moved)
    return denied(out, `max_tier is ${cap}, and ${by} runs ${moved} on ${facts.runs.get(moved)}, so no model runs at or under it `
      + `and ${facts.agent} can't start. Ask the user to change ${by}, or to raise max_tier in /config.`)
  }
  if (opened.length && cap && opened.every(n => reg.stronger(n, cap))) {
    return denied(out, `max_tier is ${cap}, and availableModels and deniedModels leave open only models above it (${opened.join(', ')}), `
      + `so ${facts.agent} can't start. Ask the user to raise max_tier to ${opened[0]} or higher in /config, or to open a model at or `
      + `under ${cap} in availableModels or deniedModels.`)
  }
  return refused(out, out.was || cap, boundText(settings, null), facts.usable)
}

type Redo = { done: Earlier; level: Level; free: boolean; keeps: boolean }

/** Under the force variable no call moves the model, so only effort is left to set. */
function forced(out: Decision, facts: Facts, reg: Registry, settings: Settings, { effort: named, decided }: Asked, redo: Redo | null): Decision {
  const variable = reg.family(settings.subagentModel) ? runsAs(reg, facts, settings.subagentModel) : null
  const model = variable || facts.parent
  const set = settings.subagentModel
  if (set && !['', 'inherit'].includes(strip(set).toLowerCase()) && !variable) return unplacedForce(out, facts, settings, set)
  const pin: Pin = { name: FORCE, scope: 'subagent', named: reg.family(set), moved: movedText(reg, facts, set), mover: mover(reg, facts, set) }
  if (variable && projectAbove(out, reg, facts, pin, variable, VARIABLE, set)) return out
  if (variable && facts.bound && facts.projectPins.has(FORCE) && !facts.managed.has(FORCE) && reg.stronger(variable, facts.bound)) {
    // The user's own variable only stands in for a model nobody named, and a project's force variable can't lift a call past the bound to it.
    const free = { ...settings, force: false }
    const plain = pickFor({ ...facts, earlier: null }, reg, free)
    if (plain.action === 'deny' || reg.stronger(variable, claudeRuns(reg, facts, free, plain.model ?? facts.toolInput.model))) {
      return denied(out, `this folder's settings set ${FORCE}, which runs every subagent on ${variable}, above ${facts.bound}, the most this call `
        + `may run on, so it can't start. Ask the user to unset ${FORCE} in this folder's settings, or to set max_tier in /config.`, { was: variable })
    }
  }
  // With no variable every subagent runs on the main conversation's model, or its parent's when nested.
  const ran = variable ? [variable] : [...new Set([facts.parent, facts.session])].filter(n => reg.has(n))
  if (!ran.length && (settings.cap || settings.floor)) return unknownForce(out, facts)
  let kept = ''
  for (const each of ran.length ? ran : [model]) {
    const got = outside(out, reg, settings, pin, each, keptBy(facts, set ? [FORCE, VARIABLE] : [FORCE]), facts.closed)
    if (typeof got !== 'string') return got
    kept ||= got
  }
  let level = reg.rung(model, named)
  let effort = decided || given(facts.toolInput.model) || !level ? null : reg.effort(level)
  let said = ''
  if (redo) {
    const before = effortOf(redo.done)
    effort = redo.done.noEffort ? null : redo.free ? oneStep(before) : redo.keeps ? before : null
    const gains = above(capped(effort, facts.effortCaps.get(model ?? ''), facts.effortLock)[0], before)
    level = redoLevel(reg, model, effort, redo.level)
    Object.assign(out, { escalatedFrom: redo.level, noStep: !gains })
    said = `; a redo of the ${redo.level} run, ${gains ? 'one effort step up' : `and ${model || 'its model'} gets no more effort`}`
  }
  out.level = level
  return pinnedTo(out, pin, model, level, effort, facts, said, kept)
}

/** A workflow pin decides a stage that names no model, and refuses one it would run outside the limits; null where the
 *  call goes on to the usual choice. */
function workflowPin(out: Decision, facts: Facts, reg: Registry, settings: Settings, { effort: named, decided }: Asked): Decision | null {
  const set = facts.workflow ? settings.workflowModel : null
  if (!set) return null
  const family = reg.family(set)
  const pin: Pin = { name: WORKFLOW, scope: 'workflow agent', named: family, moved: family ? movedText(reg, facts, set) : '',
    mover: family ? mover(reg, facts, set) : '' }
  const model = runsAs(reg, facts, set)
  const shut = !!family && facts.closed.has(family)
  const kept = keptBy(facts, [WORKFLOW])
  if (given(facts.toolInput.model)) {
    const stops = !shut && (projectAbove(out, reg, facts, pin, model, WORKFLOW, set)
      || typeof outside(out, reg, settings, pin, model, kept) !== 'string')
    return stops ? out : null
  }
  // Claude Code runs a closed pin's call on the session's model, which is fine wherever that is within the bound.
  const bound = facts.bound || settings.cap
  const main = facts.session
  const within = !!(bound && main && !facts.closed.has(main) && !reg.stronger(main, bound) && !bounds(reg, settings, main))
  if (shut && (within || !(settings.cap || facts.bound)) && noModel(reg, facts, settings)) {
    const level = reg.rung(within ? main : model, named)
    return onSession(out, facts, model, decided || !level ? null : reg.effort(level), level,
      `${WORKFLOW} runs every workflow agent on ${model}`, '', true)
  }
  if (projectAbove(out, reg, facts, pin, model, WORKFLOW, set)) return out
  const got = outside(out, reg, settings, pin, model, kept, facts.closed)
  if (typeof got !== 'string') return got
  const level = (out.level = reg.rung(model, named))
  return pinnedTo(out, pin, model, level, decided || !level ? null : reg.effort(level), facts, '', got)
}

/** What a call and its agent say for themselves, before any of it is weighed. */
type Asked = {
  rule: Rule
  requested: string | null // the family the call names, as it runs here
  ownModel: string | null // what the agent's file names, as written
  pinned: string | null // the family that runs as
  envDefault: string | null // the family CLAUDE_CODE_SUBAGENT_MODEL gives an agent without a model
  special: boolean // the built-in Explore and Plan have had their own default model in some versions, so theirs isn't assumed
  inherits: boolean
  unsure: boolean // a file that may set a model no reader can see: whatever the pick, the call must write it
  isBuilder: boolean // this plugin's agent for standard work, which its file's model stands in for with the router off
  decided: boolean // someone chose the effort
  effort: string | null // the effort the call or the agent's file names
}

function askedOf(facts: Facts, reg: Registry, settings: Settings): Asked {
  const { toolInput, agent, definition } = facts
  const ownModel = definition?.model || null
  const family = reg.family(ownModel)
  // A project's agent file can't name a model only a project's file ranks: the claim would lift it past every bound.
  const pinned = family && (definition?.source !== 'project' || reg.trusted(family)) ? runsAs(reg, facts, ownModel) : null
  const special = definition?.source === 'builtin' && (agent === 'Explore' || agent === 'Plan')
  const inherits = !!definition?.inherits
  const unsure = blind(definition) && !given(toolInput.model)
  const isBuilder = !!pinned && agent === `${PLUGIN}:implementer`
  // The builder's effort in its file stands for the standard level's, which a model someone else pins doesn't run.
  const isMoot = isBuilder && !given(toolInput.effort) && (settings.force || (facts.workflow && !!settings.workflowModel))
  const effort = isMoot ? undefined : [toolInput.effort, definition?.effort].find(given)
  return { rule: reg.data.rules.get(agent) ?? {}, requested: runsAs(reg, facts, toolInput.model), ownModel, pinned, special, inherits, unsure, isBuilder,
    // Unforced, the variable moves neither Explore and Plan nor an agent that says inherit (sub-agents.md).
    envDefault: !special && !inherits && !unsure && reg.family(settings.subagentModel) ? runsAs(reg, facts, settings.subagentModel) : null,
    decided: 'effort' in toolInput || (!isMoot && !!definition?.effort) || envEffort(settings, facts.teammate),
    effort: effort === undefined ? null : String(effort).toLowerCase() }
}

/** The run a marked redo climbs from, and whether it may set an effort of its own. */
function redoOf({ earlier: done, teammate }: Facts, reg: Registry, settings: Settings): Redo | null {
  const level = done && parseLevel(done.level)
  if (!level || !reg.family(done.model)) return null
  return { done, level, free: !envEffort(settings, teammate),
    // A call's effort beats CLAUDE_CODE_SUBAGENT_EFFORT, so a redo left on its model can keep the effort it redoes.
    keeps: !!(settings.subagentEffort && !settings.effortLevel && !teammate) }
}

/** A model to run on, who chose it and why. `chosen`: the router picked it and nobody named it. */
type Start = { target: string; level: Level; source: Decision['source']; why: string; chosen: boolean }
const BY_RULE = "a rule in model-router.json sets this agent's model"

/** The model a project's rule names, where it isn't weaker than what the call would run on without it; else why not, or null where it
 *  changes nothing. */
function suggested(facts: Facts, reg: Registry, { rule, pinned, envDefault, isBuilder }: Asked, pick: Level | null, was: string | null): { model: string } | { held: string } | null {
  if (!reg.family(rule.suggested)) return null
  const model = runsAs(reg, facts, rule.suggested)!
  const own = isBuilder && pick !== null ? null : pinned
  const base = own || (pick ? reg.clamp(reg.modelFor(pick) ?? '', facts.usable) : was)
  const runsOn = isBuilder || pick === 'standard' ? standardHeld(reg, facts, base) : base
  const asked = `a project rule names ${model} for ${facts.agent}`
  if (!reg.trusted(model)) return { held: `${asked}, a model only that file vouches for` }
  if (reg.clamp(model, facts.usable) === runsOn) return null // applying it would only reset the effort
  if (!runsOn) return { held: `${asked}, and the model the call would run on isn't known` }
  if (!reg.stronger(runsOn, model)) return { model }
  const basis = own ? "the agent's own model" : pick ? `the ${pick} level's`
    : envDefault && runsOn === envDefault ? 'the CLAUDE_CODE_SUBAGENT_MODEL default' : "the parent's model"
  return { held: `${asked}, weaker than ${basis} ${runsOn}` }
}

/** The start of a call that names no model for an agent whose file names none: the level its tools put it at, or a rule's higher one. */
function unnamedStart(facts: Facts, reg: Registry, { decided, isBuilder }: Asked, pick: Level, floor: Level | null): Start & { unnamed: string | null } {
  const { definition, teammate, workflow } = facts
  const reads = !!definition && readOnly(definition)
  const isRaised = !!floor && lower(pick, floor)
  const level = isRaised ? floor : pick
  const unnamed = pick === 'standard' && !(decided || teammate || workflow || isRaised) ? unnamedModel(reg, facts) : null
  const why = teammate && reads ? 'no model is named, and a teammate starts no lower than standard, since its model is fixed for all its tasks'
    : isBuilder ? 'the agent runs at the standard level'
      : definition!.unread && !reads ? `no model is named, and no file for this agent could be read here, so it counts as one that can change files: ${pick}`
        : `no model is named, and this agent ${reads ? 'only reads' : 'can change files'}: ${pick}`
  return { target: (unnamed || reg.modelFor(level))!, level, source: isRaised ? 'rule' : isBuilder ? 'pin' : 'router', chosen: true, unnamed,
    why: isRaised ? `${why}; a rule in model-router.json raises it to ${floor}` : why }
}

/** The start of a call whose agent inherits: the parent's model, held and raised like any agent's own. Null leaves it on that model;
 *  `held` says which raise of a project's it didn't take. */
function inheritedStart(facts: Facts, reg: Registry, { rule, effort }: Asked, runsOn: string | null, level: Level | null, floor: Level | null, first: string | null):
  { start: Start | null; held?: string } {
  const { usable, agent, teammate } = facts
  if (floor && floorLifts(reg, rule, floor, level, runsOn, usable)) {
    return { start: { target: reg.modelFor(floor)!, level: floor, source: 'rule', chosen: true, why: `a rule in model-router.json raises this agent to ${floor}` } }
  }
  const held = floor && !rule.level && lower(level, floor) ? `a project rule raises ${agent} to ${floor}, ${runsOn
    ? `whose model here is no stronger than the parent's ${runsOn}` : "and the model the call would run on isn't known"}` : undefined
  const standard = reg.modelFor('standard')!
  const on = `the agent's definition says inherit`
  let start: Start | null = null
  if (runsOn && teammate && reg.stronger(standardHeld(reg, facts, standard), runsOn)) {
    start = { target: standard, level: 'standard', source: 'router', chosen: true, why: `a teammate starts no lower than ${standard}, since its model is fixed for all its tasks` }
  } else if (runsOn && reg.clamp(runsOn, usable) !== runsOn) {
    // Inherit names no level, so the model the cap leaves runs at its own level.
    start = { target: runsOn, level: reg.rung(reg.clamp(runsOn, usable), effort)!, source: 'router', chosen: false, why: `${on}, and the parent's ${runsOn}` }
  } else if (runsOn && first && reg.stronger(runsOn, first)) {
    start = { target: runsOn, level: level!, source: 'router', chosen: false, why: `${on}, the parent's ${runsOn}` }
  }
  return { start, ...(held ? { held } : {}) }
}

/** What an agent's file or the subagent variable makes of a call that names no model: the model to weigh, or why the call is left alone.
 *  Null where neither names one. */
function namedElsewhere(facts: Facts, reg: Registry, settings: Settings, { ownModel, pinned, envDefault }: Asked, isOurs: boolean, limits: readonly (string | null)[]):
  Pick<Start, 'target' | 'source' | 'why'> | string | null {
  if (!facts.definition) return "this agent's definition wasn't found, so it is left alone"
  if (ownModel && !pinned) {
    return `the agent names a model outside the registry (${plain(ownModel)})${facts.blocked.has(strip(ownModel))
      ? `, which availableModels and deniedModels block, so it runs on ${shown(claudeRuns(reg, facts, settings, null))}` : ''}`
  }
  if (pinned && !isOurs) return { target: pinned, source: 'pin', why: 'the agent names its own model' }
  if (!envDefault) return null
  const why = `${VARIABLE} sets the model for agents without one`
  const where = bounds(reg, settings, envDefault)
  if (where && facts.managed.has(VARIABLE)) return `${why}, ${where}, and managed settings set it, so it is kept`
  const isPast = facts.projectPins.has(VARIABLE) && limits.some(limit => limit && reg.stronger(envDefault, limit))
  // A call's model outranks the variable, so the router can move it.
  return where || facts.closed.has(envDefault) || isPast ? { target: envDefault, source: 'router', why } : why
}

/** Where a call runs and at what effort, weighing no project value against what the call would get without it. */
export function pickFor(facts: Facts, reg: Registry, settings: Settings): Decision {
  const { toolInput, agent, definition, usable } = facts
  const out = blank(facts)
  const left = (reason: string, more: Partial<Decision> = {}): Decision => Object.assign(out, { ...more, reason })
  if (isFork(agent, definition)) return left("a fork runs on its conversation's model")
  const asked = askedOf(facts, reg, settings)
  const { rule, requested, ownModel, pinned, envDefault, special, inherits, isBuilder, decided } = asked
  if (requested || pinned) out.was = requested || pinned
  else if (definition && !ownModel && !special) out.was = envDefault || facts.parent
  if (settings.mode !== 'auto') return left(`routing is ${settings.mode}`)
  if (!usable.length) return nothingUsable(out, facts, reg, settings)
  if (leftAlone(facts, reg)) return left('a rule in model-router.json leaves this agent alone')

  const redo = redoOf(facts, reg, settings)
  if (settings.force) return forced(out, facts, reg, settings, asked, redo)
  const pin = workflowPin(out, facts, reg, settings, asked)
  if (pin) return pin
  if (given(toolInput.model) && !requested) return left(`the call names a model outside the registry (${plain(toolInput.model)})`, { was: null })

  // A call nothing names a model for gets a level from what its agent can do, never from its brief.
  const ruleModel = reg.family(rule.model) ? runsAs(reg, facts, rule.model) : null
  const pick: Level | null = definition && !requested && (!ownModel || isBuilder) && !inherits && !envDefault && !ruleModel
    ? (facts.teammate || !readOnly(definition) ? 'standard' : 'lookup') : null
  const isOurs = isBuilder && pick !== null
  const mine = unmoved(facts)
  const by: Named = { rule, pinned: pinned && runsAs(reg, mine, ownModel), variable: envDefault && runsAs(reg, mine, settings.subagentModel),
    pick, inherits, implementer: isBuilder }
  const top = (out.bound = topOf(reg, facts, by))
  const first = redo || facts.redoes ? null : firstLine(reg, facts, by)

  let named: Pick<Start, 'target' | 'source' | 'why'> | string | null = null
  if (requested && !redo) named = { target: requested, source: 'caller', why: 'the call names a model' }
  else if (ruleModel) named = { target: ruleModel, source: 'rule', why: BY_RULE }
  else {
    const found = suggested(facts, reg, asked, pick, out.was)
    if (found && 'held' in found) out.held = found.held
    // A redo always climbs, so `climb` holds it to the limits.
    named = found && 'model' in found ? { target: found.model, source: 'rule', why: BY_RULE }
      : redo ? null : namedElsewhere(facts, reg, settings, asked, isOurs, [top, first])
  }
  const level = reg.rung((typeof named === 'object' && named?.target) || out.was, asked.effort)
  if (typeof named === 'string') return left(named + heldClause(out), { level })
  if (redo) return climb(out, facts, reg, settings, redo, heldClause(out), top, rule)

  const floor = rule.level || rule.floor || null
  // A model the call names, and this plugin's reviewer and architect on their files' models, aren't held under the session's.
  const lifted = (named?.source === 'caller' && !facts.holdNamed ? requested : null) || (JUDGES.includes(agent) ? by.pinned : null)
  const holds = { ...asked, out, by, top, first, lifted, unnamed: null, isUnseen: false }
  if (named) {
    // A named model keeps its rung from the ladder without a project's file, which may still raise the floor's model.
    const isRaised = !!floor && (lower(level, floor) || reg.stronger(reg.modelFor(floor), named.target))
    return held(facts, reg, settings, isRaised ? { ...holds, ...named, target: reg.modelFor(floor)!, level: floor, chosen: true, why: `${named.why}; a rule in model-router.json raises it to ${floor}` }
      : { ...holds, ...named, level: level!, chosen: false })
  }
  if (pick) return held(facts, reg, settings, { ...holds, ...unnamedStart(facts, reg, asked, pick, floor) })
  const { start, held: raise } = inheritedStart(facts, reg, asked, out.was, level, floor, first)
  if (raise) out.held = withNote(out.held, raise)
  if (start) {
    // A project's floor moved a call whose inherited model and effort nobody can see.
    return held(facts, reg, settings, { ...holds, ...start, isUnseen: start.source === 'rule' && out.was === null && !rule.level && facts.sessionEffort === null })
  }
  return left(`the agent's definition says inherit, so it runs on ${out.was ? `the parent's model, ${out.was}` : "Claude Code's own choice"}${heldClause(out)}`, { level })
}

/** A start with what else weighs on it: the bounds, and what the call and its agent asked for. */
type Weighed = Asked & Start & {
  out: Decision; by: Named; top: string | null; first: string | null; lifted: string | null
  unnamed: string | null; isUnseen: boolean
}

/** The chosen model held to the session's line, the lists, the cap and the floor, with the effort it gets there. */
function held(facts: Facts, reg: Registry, settings: Settings, start: Weighed): Decision {
  const { toolInput, agent, definition, usable } = facts
  const { out, rule, pinned, level, source, chosen, requested, top, lifted, ownModel, envDefault, unnamed, isBuilder } = start
  const isOurs = isBuilder && start.by.pick !== null
  let { target, why, first } = start
  if (((source === 'router' && chosen && level === 'standard') || (source === 'pin' && isBuilder))
    && standardHeld(reg, facts, target) !== target) {
    why += `; standard work runs no stronger than the session's ${facts.session}`
    target = facts.session!
  }
  // A model a project added has only that file's claim to a rank, so no bound compares it.
  if (top && reg.trusted(target) && reg.stronger(target, top)) {
    if (source === 'caller' && target === requested) {
      why += `; ${target} is held to ${top}: with no max_tier set, a model a call names runs no stronger than the session's unless `
        + "the user's prompt named it"
    } else {
      const asks = chosen && (source === 'router' || (isOurs && source === 'pin'))
        ? `a project's model-router.json sets the ${level} level to ${target}`
        : source === 'pin' ? `a project's agent file names ${target} for ${agent}`
          : target === envDefault && source === 'router' && !chosen ? `a project's settings set ${VARIABLE} to ${target}`
            : `a project's model-router.json raises ${agent} to ${target}`
      out.held = withNote(out.held, `${asks}, held to ${top}: with no max_tier set, a project raises a call no higher than the `
        + "session's model")
    }
    target = top
  }
  if (lifted && reg.clamp(target, usable) === reg.clamp(top && reg.stronger(lifted, top) ? top : lifted, usable)) {
    first = null // only a project's raise the bounds leave above that model is held to the line
  }
  if (first && reg.trusted(target) && reg.stronger(reg.clamp(target, usable), first)) {
    why += `; a first run goes no higher than ${first}, the strongest model under the session's ${facts.session}`
    target = first
  }
  const named = source === 'caller' ? toolInput.model : source === 'pin' ? ownModel : source === 'rule' ? rule.model : null
  let clamped = reg.clamp(target, usable)
  const limits = [top, first].filter((n): n is string => !!n)
  const limit = reg.weakest(limits)
  // With nothing usable at or under it (or the floor), the next usable model up runs only inside a known bound.
  const low = settings.floor && reg.stronger(settings.floor, target) ? settings.floor : target
  // The implementer's own effort is standard's on the model its file names, so it gets standard's on the model it runs on.
  const standardEffort = isBuilder && !('effort' in toolInput) && !settings.effortLevel
  const decided = start.decided || start.isUnseen
  if (reg.trusted(target) && reg.stronger(clamped, low) && ((limit && reg.stronger(clamped, limit)) || !(limit || settings.cap))) {
    if (facts.closed.has(low)) {
      if (!(limit || settings.cap) && noModel(reg, facts, settings)) {
        const effort = standardEffort ? reg.effortOn('standard', low) : decided ? null : reg.effortOn(level, low)
        return onSession(out, facts, low, effort, level, why, heldClause(out))
      }
      return refused(out, low, boundText(settings, limit), usable)
    }
    why += `; no usable model is at or under ${low}${limit ? ' or the bound' : ' and no bound is known'}, so the call names ${low}`
    clamped = low
  }
  out.version = exactly(reg, facts, named, clamped)
  // Only the user's own exact ID reopens a family the lists close, never a project's.
  const projectId = source === 'rule' && clamped !== target && facts.listed.has(target) && !reg.family(rule.model)
    && reg.family(rule.suggested) === target
  if (projectId) {
    out.held = withNote(out.held, `a project's model-router.json raises ${agent} to ${target}, held to ${clamped}: an exact ID a list `
      + "names opens its closed family only when the call, your own rule or the agent's file names it")
  }
  why += movedWhy(reg, settings, projectId ? clamped : target, clamped, facts.closed)
  if (limit && reg.trusted(target) && reg.stronger(clamped, target)) {
    const setters = new Map<string | null, string>([
      [definition?.source !== 'project' ? pinned : null, "the user's own agent file"],
      [reg.family(rule.model), "the user's own rule"], [facts.projectPins.has(VARIABLE) ? null : envDefault, VARIABLE]])
    const setter = limit === facts.bound ? undefined : setters.get(limit)
    why += `, inside the bound, ${limit}${setter ? `, which ${setter} sets` : ''}`
  }
  // Effort is set whenever nobody chose it: on current models it is the cheaper lever for quality.
  let effort = standardEffort ? reg.effortOn('standard', clamped) : decided ? null
    : unnamed && clamped === unnamed ? reg.data.unnamed!.effort : reg.effortOn(level, clamped)
  if (standardEffort && clamped === pinned && effort === (definition?.effort ?? null)) effort = null // its own file already runs it there
  const [raised, floorNote] = sessionFloor(effort, clamped, facts)
  const [last, cappedNote] = capped(raised, facts.effortCaps.get(clamped), facts.effortLock)
  Object.assign(out, { model: clamped, source, level, reason: why + floorNote + cappedNote + heldClause(out) })
  // It would run on this model anyway, unless the lists close the name the call gives for it.
  const shut = source === 'caller' && facts.closed.has(reg.family(named) ?? '')
  if (clamped === out.was && !last && !start.unsure && !shut) return out
  return Object.assign(out, { action: 'rewrite', effort: last })
}

/** A marked redo climbs from the run it redoes: one effort step up on the same model while that run's effort was below
 *  high, else the next stronger usable model one level below it, else one more step, at most max. */
function climb(out: Decision, facts: Facts, reg: Registry, settings: Settings, redo: Redo, heldBy: string, bound: string | null,
               rule: Rule): Decision {
  const { done, level, free, keeps } = redo
  const ran = reg.family(done.model)!
  const before = effortOf(done)
  const up = oneStep(before)!
  // A run that sent no effort was on a model that takes none, so only a stronger model is a step up.
  const gains = free && !done.noEffort && above(capped(up, facts.effortCaps.get(ran), facts.effortLock)[0], before)
  let usable = [...facts.usable]
  let bounded = ''
  // The step is taken as if the lists were open, then a model they close gives way like a first run's.
  let opened = reg.byStrength(new Set([...usable, ...[...facts.closed].filter(n => !bounds(reg, settings, runsAs(reg, facts, n)))]))
  if (bound) {
    const top = (out.bound = reg.stronger(ran, bound) ? ran : bound)
    usable = usable.filter(n => !reg.stronger(n, top))
    opened = opened.filter(n => !reg.stronger(n, top))
    if (facts.usable.some(n => reg.trusted(n) && reg.stronger(n, top))) {
      bounded = `; with no max_tier set, a redo climbs no higher than ${top}`
    }
  }
  const known = !!(bound || settings.cap)
  const stronger = opened.find(n => reg.trusted(n) && reg.stronger(n, ran))
  const own = gains ? up : done.noEffort ? null : before // what a redo left on `ran` runs at
  let model = ran
  let effort: string | null = own
  let how: string
  // A nested run at its parent's effort may already have run at the step up.
  if (gains && !done.inherited && step(before) < step('high') && (opened.includes(ran) || !stronger)) {
    [effort, how] = [up, `one effort step up on ${ran}`]
  } else if (stronger) {
    [model, effort, how] = [stronger, below(before), `the next stronger model, ${stronger}`]
  } else {
    how = `no stronger model is usable${gains ? ', so it runs one effort step up' : free ? `, and ${ran} gets no more effort` : ''}`
  }
  let final = usable.length ? reg.clamp(model, usable) : model
  let fallback = ''
  let moved: string | null = null
  const came = facts.onRecord ? 'the run that came back before' : 'the run it would get unmarked'
  const at = done.inherited ? "its parent's effort" : done.noEffort ? 'no effort' : before
  if (!facts.closed.has(model)) {
    const low = settings.floor && reg.stronger(settings.floor, model) ? settings.floor : model
    if (!known && reg.stronger(final, low)) {
      [final, fallback] = [low, `; no usable model is at or under ${low} and no bound is known, so the call names ${low}`]
    }
  } else if (!usable.includes(final) || (reg.stronger(final, model) && !known)) {
    if (!known && usable.includes(final) && noModel(reg, facts, settings)) {
      out.escalatedFrom = level
      return onSession(out, facts, model, free ? effort : null, redoLevel(reg, model, effort, level),
        `a redo of ${came} (${ran} at ${at}): ${how}`, heldBy)
    }
    return refused(out, model, boundText(settings, bound ? out.bound : null), facts.usable)
  } else if (reg.stronger(final, model)) {
    effort = below(before) // a model step from the run it redoes
  } else {
    if (!reg.stronger(final, ran) && isEffort(own) && (!isEffort(effort) || above(own, effort))) {
      effort = own // at or under the run it redoes, the redo gets at least that run's own step
    }
    if (!(reg.stronger(final, ran) || (final === ran && above(effort, before)))) {
      // With a bound known, the weakest usable model above the run it redoes takes over.
      const next = known ? usable.find(n => reg.trusted(n) && reg.stronger(n, ran)) : undefined
      if (next) {
        fallback = `; that is no stronger than the ${ran} run it redoes, so it runs on ${next}, the next one up`;
        [moved, final, effort] = [final, next, below(before)]
      } else {
        fallback = `; availableModels and deniedModels leave nothing stronger than ${ran} open`
          + (known ? ' within the bound' : ', and with no bound known a closed model never moves a redo up')
      }
    }
  }
  const notes = movedWhy(reg, settings, model, moved || final, facts.closed) + fallback + bounded
  const kept = keeps && final === ran && !done.noEffort ? before : null
  const [raised, floorNote] = sessionFloor(free ? effort : kept, final, facts)
  const [last, cappedNote] = capped(raised, facts.effortCaps.get(final), facts.effortLock)
  // The session's effort floor can lift a kept effort, which is a step too.
  out.noStep = final === ran && !(last && above(last, before))
  const definition = facts.definition
  const named = [facts.toolInput.model, reg.family(rule.model) ? rule.model : null, definition?.model,
    definition?.inherits || facts.projectPins.has(VARIABLE) ? null : settings.subagentModel].find(given)
  out.version = exactly(reg, facts, named, final)
  Object.assign(out, { model: final, source: 'router', level: redoLevel(reg, final, last, level), escalatedFrom: level,
    reason: `a redo of ${came} (${ran} at ${at}): ${how}${free ? '' : ', at the effort the environment sets'}${notes}${floorNote}`
      + `${cappedNote}${heldBy}` })
  if (final === out.was && !last && !(blind(definition) && !given(facts.toolInput.model))) return out
  return Object.assign(out, { action: 'rewrite', effort: last })
}

export const shown = (model: string | null): string => (model === SESSION ? "the session's model" : plain(model || ''))
