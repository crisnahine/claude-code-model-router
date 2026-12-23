// The model and effort one call gets, before a project's values are weighed (route.ts does that).
import { blind, claudeRuns, envEffort, exploreUnderFable, isFork, movedText, mover, readOnly, runsAs, SESSION } from './claude'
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
const JUDGE_AGENT = /(?<![a-z])(?:review|audit|architect|design(?:er)?(?![a-z])|plan(?:ner)?(?![a-z]))/i
const JUDGE_TASK = new RegExp('^[^\\p{L}\\p{N}_]*(?:re-?)?(?:review|audit|design|architect|plan)(?:n?ing)?(?![\\p{L}\\p{N}_])'
  + '|(?<![\\p{L}\\p{N}_])(?:review|audit)(?:\\s+(?:of|for)(?![\\p{L}\\p{N}_])|\\s*[:(]|[^\\p{L}\\p{N}_]*$)', 'iu')

/** Whether a call's work is a review or a design, by its agent's own name or by how its description opens or ends:
 *  "Review the diff" and "Security review" are, "Fix review findings" isn't. */
export function judges(agent: unknown, description: unknown): boolean {
  const name = String(agent || '').split(':').at(-1)!
  return JUDGE_AGENT.test(name) || (typeof description === 'string' && JUDGE_TASK.test(description))
}

/** The exact ID someone named, which only survives a cap that keeps its family. */
export const exactly = (reg: Registry, named: unknown, final: string | null): string | null =>
  typeof named === 'string' && named.toLowerCase() !== final && reg.family(named) === final ? named : null

/** Whether the call sent with no model runs on the session's model. */
export function noModel(reg: Registry, facts: Facts, settings: Settings): boolean {
  if (blind(facts.definition)) return false
  return facts.sentBare ?? claudeRuns(reg, facts, settings, null) === SESSION
}

/** The user's own rule `route: false` names this agent, and no project file of that name may run in its place. */
export const leftAlone = (facts: Facts, reg: Registry): boolean =>
  reg.data.rules.get(facts.agent)?.route === false && facts.definition?.source !== 'project'

const ranAt = (done: Earlier): string => (isEffort(done.effort) ? done.effort : DEFAULT_EFFORT)
const heldClause = (out: Decision): string => (out.held ? `; ${out.held}` : '')

/** `model`, or the session's when `model` is the shipped standard level's and stronger. */
function standardHeld(reg: Registry, facts: Facts, model: string | null): string | null {
  return !reg.data.ownStandard && model === reg.trustedModel('standard') && reg.has(facts.session) && reg.stronger(model, facts.session)
    ? facts.session : model
}

/** What names a model for the call, as `top` and `firstLine` weigh it. */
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
  if (reg.names.every(n => facts.closed.has(n) && !facts.heldOut.has(n))) {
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
function forced(out: Decision, facts: Facts, reg: Registry, settings: Settings, variable: string | null, named: string | null,
                decided: boolean, redo: Redo | null): Decision {
  const model = variable || facts.parent
  const set = settings.subagentModel
  if (set && !['', 'inherit'].includes(strip(set).toLowerCase()) && !variable) return unplacedForce(out, facts, settings, set)
  const pin: Pin = { name: FORCE, scope: 'subagent', named: reg.family(set), moved: movedText(reg, facts, set), mover: mover(reg, facts, set) }
  if (variable && projectAbove(out, reg, facts, pin, variable, VARIABLE, set)) return out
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
    const before = ranAt(redo.done)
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
function workflowPin(out: Decision, facts: Facts, reg: Registry, settings: Settings, requested: string | null, named: string | null,
                     decided: boolean): Decision | null {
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

/** Where a call runs and at what effort, weighing no project value against what the call would get without it. */
export function pickFor(facts: Facts, reg: Registry, settings: Settings): Decision {
  const { toolInput, agent, definition, usable } = facts
  const out = blank(facts)
  if (isFork(agent, definition)) {
    out.reason = "a fork runs on its conversation's model"
    return out
  }
  const asksModel = given(toolInput.model)
  const requested = runsAs(reg, facts, toolInput.model)
  const ownModel = definition?.model || null
  const pinned = reg.family(ownModel) ? runsAs(reg, facts, ownModel) : null
  const envModel = reg.family(settings.subagentModel) ? runsAs(reg, facts, settings.subagentModel) : null
  // The built-in Explore and Plan have had their own default model in some versions, so theirs isn't assumed.
  const special = definition?.source === 'builtin' && (agent === 'Explore' || agent === 'Plan')
  const inherits = !!definition?.inherits
  // A file that may set a model no reader can see: whatever the pick, the call must write it.
  const unsure = blind(definition) && !asksModel
  // Unforced, the variable moves neither Explore and Plan nor an agent that says inherit (sub-agents.md).
  const envDefault = special || inherits || unsure ? null : envModel
  if (requested || pinned) out.was = requested || pinned
  else if (definition && !ownModel && !special) out.was = envDefault || facts.parent

  if (settings.mode !== 'auto') {
    out.reason = `routing is ${settings.mode}`
    return out
  }
  if (!usable.length) return nothingUsable(out, facts, reg, settings)
  const rule: Rule = reg.data.rules.get(agent) ?? {}
  if (leftAlone(facts, reg)) {
    out.reason = 'a rule in model-router.json leaves this agent alone'
    return out
  }
  const chose = (file: Definition | null): boolean => 'effort' in toolInput || !!file?.effort || envEffort(settings, facts.teammate)
  let decided = chose(definition)
  const saidEffort = [toolInput.effort, definition?.effort].find(given)
  let namedEffort = saidEffort === undefined ? null : String(saidEffort).toLowerCase()
  const done = facts.earlier
  const doneLevel = done ? parseLevel(done.level) : null
  const redo: Redo | null = done && doneLevel && reg.family(done.model)
    ? { done, level: doneLevel, free: !envEffort(settings, facts.teammate),
      // A call's effort beats CLAUDE_CODE_SUBAGENT_EFFORT, so a redo left on its model can keep the effort it redoes.
      keeps: !!(settings.subagentEffort && !settings.effortLevel && !facts.teammate) } : null
  const ownBuilder = !!pinned && agent === `${PLUGIN}:implementer`
  if (ownBuilder && !given(toolInput.effort) && (settings.force || (facts.workflow && settings.workflowModel))) {
    // Its file's effort stands for the standard level's, which a pinned model doesn't run.
    namedEffort = null
    decided = chose(null)
  }
  if (settings.force) return forced(out, facts, reg, settings, envModel, namedEffort, decided, redo)
  if (asksModel) {
    const stopped = workflowPin(out, facts, reg, settings, requested, namedEffort, decided)
    if (stopped) return stopped
    if (!requested) {
      return Object.assign(out, { was: null, reason: `the call names a model outside the registry (${plain(toolInput.model)})` })
    }
  } else {
    const pin = workflowPin(out, facts, reg, settings, requested, namedEffort, decided)
    if (pin) return pin
  }

  const floor = rule.level || rule.floor || null
  // A call nothing names a model for gets a level from what its agent can do, never from its brief.
  const reads = !!definition && readOnly(definition)
  const ruleModel = reg.family(rule.model) ? runsAs(reg, facts, rule.model) : null
  // This plugin's agent for standard work runs at the standard level; its file is what runs with the router off.
  const pick: Level | null = definition && !requested && (!ownModel || ownBuilder) && !inherits && !envDefault && !ruleModel
    ? (facts.teammate || !reads ? 'standard' : 'lookup') : null
  const ours = ownBuilder && pick !== null
  let target: string | null = null
  let source: Decision['source'] = null
  let why = ''
  let chosen = false // the router picked the model, nobody named it
  let unseenRaise = false // a project's floor moved a call whose inherited model and effort nobody can see
  if (requested && !redo) [target, source, why] = [requested, 'caller', 'the call names a model']
  else if (ruleModel) [target, source, why] = [ruleModel, 'rule', "a rule in model-router.json sets this agent's model"]
  else if (reg.family(rule.suggested)) {
    // A project's model applies only when it isn't weaker than what the call would run on without it.
    const suggested = runsAs(reg, facts, rule.suggested)!
    const base = (ours ? null : pinned) || (pick ? reg.clamp(reg.modelFor(pick) ?? '', usable) : out.was)
    const runsOn = ownBuilder || pick === 'standard' ? standardHeld(reg, facts, base) : base
    const basis = pinned && !ours ? "the agent's own model" : pick ? `the ${pick} level's`
      : envDefault && runsOn === envDefault ? 'the CLAUDE_CODE_SUBAGENT_MODEL default' : "the parent's model"
    const asked = `a project rule names ${suggested} for ${agent}`
    if (!reg.trusted(suggested)) out.held = `${asked}, a model only that file vouches for`
    else if (reg.clamp(suggested, usable) === runsOn) { /* it runs on it anyway, and applying it would reset the effort */ }
    else if (runsOn && !reg.stronger(runsOn, suggested)) {
      [target, source, why] = [suggested, 'rule', "a rule in model-router.json sets this agent's model"]
    } else {
      out.held = runsOn ? `${asked}, weaker than ${basis} ${runsOn}` : `${asked}, and the model the call would run on isn't known`
    }
  }
  const by: Named = { rule, pinned, variable: envDefault, pick, inherits, implementer: ownBuilder }
  const top = (out.bound = topOf(reg, facts, by))
  // Not held under the session's model: the model a call names for a review, a design, a teammate or a workflow stage, or
  // one no stronger than the line, and this plugin's reviewer and architect on their files' models.
  let first = redo || facts.redoes ? null : firstLine(reg, facts, by)
  const free = facts.teammate || facts.workflow || judges(agent, toolInput.description)
    || (!!first && !!requested && !reg.stronger(requested, first))
  const lifted = (source === 'caller' && free ? requested : null) || (JUDGES.includes(agent) ? pinned : null)
  const projectVariable = facts.projectPins.has(VARIABLE)
  if (target === null && !redo) { // a redo always climbs, so `climb` holds it to the limits
    if (!definition) why = "this agent's definition wasn't found, so it is left alone"
    else if (ownModel && !pinned) {
      why = `the agent names a model outside the registry (${plain(ownModel)})`
      if (facts.blocked.has(strip(ownModel))) {
        why += `, which availableModels and deniedModels block, so it runs on ${shown(claudeRuns(reg, facts, settings, null))}`
      }
    } else if (pinned && !ours) [target, source, why] = [pinned, 'pin', 'the agent names its own model']
    else if (envDefault) {
      why = `${VARIABLE} sets the model for agents without one`
      const where = bounds(reg, settings, envDefault)
      if (where && facts.managed.has(VARIABLE)) why += `, ${where}, and managed settings set it, so it is kept`
      else if (where || facts.closed.has(envDefault)
        || (projectVariable && [top, first].some(n => n && reg.stronger(envDefault, n)))) {
        [target, source] = [envDefault, 'router'] // a call's model outranks the variable, so the router can move it
      }
    }
  }
  let level = reg.rung(target || out.was, namedEffort)
  if (target === null && why) return Object.assign(out, { level, reason: why + heldClause(out) })
  if (redo) return climb(out, facts, reg, settings, redo, heldClause(out), top, rule)
  const unnamed = target === null && pick === 'standard' && !(decided || facts.teammate || facts.workflow || (floor && lower(pick, floor)))
    ? unnamedModel(reg, facts) : null
  if (target === null && pick) {
    [level, source, chosen] = [pick, ours ? 'pin' : 'router', true]
    why = ours ? 'the agent runs at the standard level'
      : definition!.unread && !reads
        ? `no model is named, and no file for this agent could be read here, so it counts as one that can change files: ${pick}`
        : `no model is named, and this agent ${reads ? 'only reads' : 'can change files'}: ${pick}`
    if (facts.teammate && reads) {
      why = 'no model is named, and a teammate starts no lower than standard, since its model is fixed for all its tasks'
    }
    if (floor && lower(pick, floor)) {
      [level, source] = [floor, 'rule']
      why += `; a rule in model-router.json raises it to ${floor}`
    }
    target = unnamed || reg.modelFor(level)
  } else if (target === null) {
    // The agent inherits: the parent's model, held and raised like any agent's own.
    const runsOn = out.was
    const lifts = !!floor && floorLifts(reg, rule, floor, level, runsOn, usable)
    if (floor && !lifts && !rule.level && lower(level, floor)) {
      out.held = withNote(out.held, `a project rule raises ${agent} to ${floor}, ${runsOn
        ? `whose model here is no stronger than the parent's ${runsOn}` : "and the model the call would run on isn't known"}`)
    }
    const standard = reg.modelFor('standard')
    if (lifts) {
      [level, target, source, chosen] = [floor, reg.modelFor(floor), 'rule', true]
      why = `a rule in model-router.json raises this agent to ${floor}`
      unseenRaise = runsOn === null && !rule.level && facts.sessionEffort === null
    } else if (facts.teammate && runsOn && reg.stronger(standardHeld(reg, facts, standard), runsOn)) {
      [level, target, source, chosen] = ['standard', standard, 'router', true]
      why = `a teammate starts no lower than ${target}, since its model is fixed for all its tasks`
    } else if (runsOn && reg.clamp(runsOn, usable) !== runsOn) {
      // Inherit names no level, so the model the cap leaves runs at its own level.
      level = reg.rung(reg.clamp(runsOn, usable), namedEffort);
      [target, source, why] = [runsOn, 'router', `the agent's definition says inherit, and the parent's ${runsOn}`]
    } else if (runsOn && first && reg.stronger(runsOn, first)) {
      [target, source, why] = [runsOn, 'router', `the agent's definition says inherit, the parent's ${runsOn}`]
    } else {
      return Object.assign(out, { level, reason: `the agent's definition says inherit, so it runs on ${runsOn
        ? `the parent's model, ${runsOn}` : "Claude Code's own choice"}${heldClause(out)}` })
    }
  } else if (floor && (lower(level, floor) || reg.stronger(reg.modelFor(floor), target))) {
    // A named model keeps its rung from the ladder without a project's file, which may still raise the floor's model.
    [level, target, chosen] = [floor, reg.modelFor(floor), true]
    why += `; a rule in model-router.json raises it to ${floor}`
  }
  return held(facts, reg, settings, { out, by, target: target!, level: level!, source, why, chosen, unnamed, requested, top, first, lifted,
    ownModel, namedDecided: decided, unseenRaise, unsure, special, envDefault, projectVariable })
}

type Choice = {
  out: Decision; by: Named; target: string; level: Level; source: Decision['source']; why: string; chosen: boolean
  unnamed: string | null; requested: string | null; top: string | null; first: string | null; lifted: string | null
  ownModel: string | null; namedDecided: boolean; unseenRaise: boolean; unsure: boolean; special: boolean
  envDefault: string | null; projectVariable: boolean
}

/** The chosen model held to the session's line, the lists, the cap and the floor, with the effort it gets there. */
function held(facts: Facts, reg: Registry, settings: Settings, choice: Choice): Decision {
  const { toolInput, agent, definition, usable } = facts
  const { out, by, level, source, requested, top, lifted, ownModel, envDefault, unnamed } = choice
  const { rule, pinned, implementer } = by
  const ours = implementer && by.pick !== null
  let { target, why, chosen, first } = choice
  if (((source === 'router' && chosen && level === 'standard') || (source === 'pin' && implementer))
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
      const asks = chosen && (source === 'router' || (ours && source === 'pin'))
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
    if (source === 'caller') why += `, unless it is a review or a design or the user's prompt asks for ${requested}`;
    [target, chosen] = [first, true]
  }
  const named = source === 'caller' ? toolInput.model : source === 'pin' ? ownModel : source === 'rule' ? rule.model : null
  let clamped = reg.clamp(target, usable)
  const limits = [top, first].filter((n): n is string => !!n)
  const limit = reg.weakest(limits)
  // With nothing usable at or under it (or the floor), the next usable model up runs only inside a known bound.
  const low = settings.floor && reg.stronger(settings.floor, target) ? settings.floor : target
  // The implementer's own effort is standard's on the model its file names, so it gets standard's on the model it runs on.
  const standardEffort = implementer && !('effort' in toolInput) && !settings.effortLevel
  const decided = choice.namedDecided || choice.unseenRaise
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
  const within = limit ? usable.filter(n => !reg.stronger(n, limit)) : usable
  // The router picks the stand-in for a family that isn't usable; for one under the floor the user's floor is the pick.
  chosen = chosen || clamped !== low
  let final = chosen ? reg.pastLag(clamped, within, facts.lagging) : clamped
  // The call stays on the model it would have run on where none under the bound is current, or where a file nobody here can
  // read may name an alias no run has placed yet.
  const unmoved = !(envDefault || ownModel || !definition)
  // A call naming a family the lists close runs on the conversation's model, unless the variable is set.
  const closedCall = source === 'caller' && facts.closed.has(target) && !settings.subagentModel
  let stays = closedCall ? facts.near : out.was || (unmoved ? facts.near : null)
  if (choice.special && stays && !closedCall && !out.was) {
    const ran = exploreUnderFable(reg, facts, settings, { name: agent, ...definition }, stays, SESSION)
    stays = ran && ran !== SESSION && !facts.closed.has(ran) ? ran : stays
  }
  if (stays && !closedCall && !usable.includes(stays)) stays = reg.clamp(stays, usable)
  if (chosen && (facts.lagging.has(final) || (facts.unsure.has(final) && blind(definition))) && stays && usable.includes(stays)
    && reg.stronger(stays, final) && !(top && reg.stronger(stays, top))) final = stays
  out.version = exactly(reg, named, final)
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
      [reg.family(rule.model), "the user's own rule"], [choice.projectVariable ? null : envDefault, VARIABLE]])
    const setter = limit === facts.bound ? undefined : setters.get(limit)
    why += `, inside the bound, ${limit}${setter ? `, which ${setter} sets` : ''}`
  }
  if (final !== clamped) why += `; ${clamped}'s alias ${facts.lagging.has(clamped) ? 'runs' : 'may run'} an older model here`
  // Effort is set whenever nobody chose it: on current models it is the cheaper lever for quality.
  let effort = standardEffort ? reg.effortOn('standard', final) : decided ? null
    : unnamed && final === unnamed ? reg.data.unnamed!.effort : reg.effortOn(level, final)
  if (standardEffort && final === pinned && effort === (definition?.effort ?? null)) effort = null // its own file already runs it there
  const [raised, floorNote] = sessionFloor(effort, final, facts)
  const [last, cappedNote] = capped(raised, facts.effortCaps.get(final), facts.effortLock)
  Object.assign(out, { model: final, source, level, reason: why + floorNote + cappedNote + heldClause(out) })
  if (final === out.was && !last && !choice.unsure) return out // it would run on this model anyway
  return Object.assign(out, { action: 'rewrite', effort: last })
}

/** A marked redo climbs from the run it redoes: one effort step up on the same model while that run's effort was below
 *  high, else the next stronger usable model one level below it, else one more step, at most max. */
function climb(out: Decision, facts: Facts, reg: Registry, settings: Settings, redo: Redo, heldBy: string, bound: string | null,
               rule: Rule): Decision {
  const { done, level, free, keeps } = redo
  const ran = reg.family(done.model)!
  const before = ranAt(done)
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
  let notes = movedWhy(reg, settings, model, moved || final, facts.closed) + fallback + bounded
  const current = reg.pastLag(final, usable, facts.lagging)
  if (model !== ran && current !== final) {
    // The next model is the router's own pick, so it passes over a family whose alias runs an older model.
    notes += `; ${final}'s alias runs an older model here`
    final = current
  }
  const kept = keeps && final === ran && !done.noEffort ? before : null
  const [raised, floorNote] = sessionFloor(free ? effort : kept, final, facts)
  const [last, cappedNote] = capped(raised, facts.effortCaps.get(final), facts.effortLock)
  // The session's effort floor can lift a kept effort, which is a step too.
  out.noStep = final === ran && !(last && above(last, before))
  const definition = facts.definition
  const named = [facts.toolInput.model, reg.family(rule.model) ? rule.model : null, definition?.model,
    definition?.inherits || facts.projectPins.has(VARIABLE) ? null : settings.subagentModel].find(given)
  out.version = exactly(reg, named, final)
  Object.assign(out, { model: final, source: 'router', level: redoLevel(reg, final, last, level), escalatedFrom: level,
    reason: `a redo of ${came} (${ran} at ${at}): ${how}${free ? '' : ', at the effort the environment sets'}${notes}${floorNote}`
      + `${cappedNote}${heldBy}` })
  if (final === out.was && !last && !(blind(definition) && !given(facts.toolInput.model))) return out
  return Object.assign(out, { action: 'rewrite', effort: last })
}

export const shown = (model: string | null): string => (model === SESSION ? "the session's model" : plain(model || ''))
