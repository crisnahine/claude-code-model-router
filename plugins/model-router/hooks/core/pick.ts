// The model and effort one call gets, before a project's values are weighed (route.ts does that).
import { authored, blind, builtInModel, claudeRuns, effortsOf, envEffort, inVariable, isFork, isShut, leastOf, mainOn, mayRun, movedKey, movedText, mover, ranOn, runsAs, SESSION, surely, takenOver, takesVariable, unmoved, unplacedDefault } from './claude'
import { bare } from './ids'
import { above, below, capped, DEFAULT_EFFORT, highest, isEffort, LEVELS, oneStep, parseLevel, rank, step } from './levels'
import type { Level } from './levels'
import { blank, bounds, boundText, byTheirs, denied, FORCE, keptBy, movedWhy, onSession, outside, pinned as pinnedTo, projectAbove, rankIt, refused,
  effortOn, sessionLine, unknownForce, unplacedForce, VARIABLE, WORKFLOW } from './limits'
import type { Pin } from './limits'
import { lower } from './registry'
import type { Registry } from './registry'
import { agentName, given, OPTIONS, OWN_FILE, plain, withNote } from './text'
import type { Because, Decision, Earlier, Facts, Rule, Settings } from './types'

/** The exact ID a call goes out with for `final`: the first of `names` for that model, where it runs on nothing stronger than that does or than
 *  `most`, the cap or the bound, as an ID can whose alias is pinned to a weaker model. Nor does it run under `floor` where the
 *  alias, by a pin, doesn't. A twin's bare name, such as `mythos`, is none that Claude Code knows. A family whose alias the lists close goes by the ID
 *  that opens it. */
export function exactly(reg: Registry, facts: Facts, names: readonly unknown[], final: string, most: string | null, floor: string | null): string | null {
  const named = names.find((name): name is string => typeof name === 'string' && !!name && runsAs(reg, facts, name) === final)
  const [ran, alias] = [runsAs(reg, facts, named), runsAs(reg, facts, final)]
  const isFit = !!named && named.toLowerCase() !== final && !reg.data.models.get(final)?.twins.includes(bare(named)) && reg.family(named) === final
    && !isShut(reg, facts, named) && !reg.stronger(ran, reg.strongest([alias, most])) && !(reg.stronger(floor, ran) && !reg.stronger(floor, alias))
  return isFit ? named : facts.opened.get(final) ?? null
}
/** What names a model for a call, in the order it counts: the user's rule, which holds no name its registry can't place, the call and the agent's file. */
const namesIn = (reg: Registry, { toolInput, definition }: Facts, { model }: Rule): unknown[] => [reg.family(model) ? model : null, toolInput.model, definition?.model]

/** Whether the call sent with no model runs on the session's model. */
function noModel(reg: Registry, facts: Facts, settings: Settings): boolean {
  return !blind(facts.definition) && claudeRuns(reg, facts, settings, null) === SESSION
}

/** The user's own rule `route: false` names this agent, and no project file of that name may run in its place. */
export const leftAlone = (facts: Pick<Facts, 'agent' | 'definition'>, reg: Registry): boolean =>
  reg.data.rules.get(facts.agent)?.route === false && facts.definition?.source !== 'project'

const VOUCHED = 'a model only that file vouches for'
const heldTo = (top: string): string => `held to ${top}: with no max_tier set, a project raises a call no higher than the session's model`
const effortOf = (done: Earlier): string => (isEffort(done.effort) ? done.effort : DEFAULT_EFFORT)
const heldClause = (out: Decision): string => (out.held ? `; ${out.held}` : '')

/** What Claude Code runs the call on where nothing of a project's has a say: its agent files, its variables, and what its settings move or close. */
function withoutProject(reg: Registry, facts: Facts, settings: Settings): string | null {
  const { definition, projectPins, toolInput, closedByProject } = facts
  const ran = claudeRuns(reg, { ...unmoved(facts), closed: new Set([...facts.closed].filter(n => !closedByProject.has(n))), opened: new Map([...facts.opened].filter(([n]) => !closedByProject.has(n))), definition: definition?.source === 'project' ? { ...definition, model: null } : definition },
    { ...settings, subagentModel: projectPins.has(VARIABLE) ? null : settings.subagentModel }, toolInput.model)
  return ran === SESSION ? facts.parent : ran
}

/** With no max_tier, the strongest model a call may run on: `bound`, or what someone outside the project chose for the call, or Claude Code
 *  for an agent of its own, if stronger. Null with a cap. */
function topOf(reg: Registry, facts: Facts, settings: Settings, { rule, ownModel, pinned, requested, envDefault }: Asked): string | null {
  if (!facts.bound) return null
  const mine = unmoved(facts)
  const ruled = reg.family(rule.model) && runsAs(reg, mine, rule.model) // a rule's `default` is ignored and lifts nothing
  return reg.strongest([facts.bound, withoutProject(reg, facts, settings), runsAs(reg, mine, facts.toolInput.model), ruled,
    reg.trustedModel(rule.level), pinned && facts.definition?.source !== 'project' ? runsAs(reg, mine, ownModel) : null,
    envDefault && !(requested || pinned || facts.projectPins.has(VARIABLE)) ? runsAs(reg, inVariable(mine), settings.subagentModel) : null])
}

/** Where the user's `unnamed` setting runs a call that names neither a model nor an effort, nor does its agent's file, in a session on a stronger model. */
function unnamedModel(reg: Registry, facts: Facts, { effort, builtIn }: Asked): string | null {
  const { definition, teammate, workflow, usable, session } = facts
  // Its author may have named one in a file nobody here can read. The mod's dry run counts one that no request has shown yet as naming none.
  const isHidden = blind(definition) && (!definition!.isLost || !!facts.saved || !!definition!.modelUnread)
  const model = reg.data.unnamed && builtIn === undefined && !definition?.inherits && !isHidden && !(effort || teammate || workflow) ? reg.select(reg.data.unnamed.needs) : null
  return model && usable.includes(model) && reg.has(session) && reg.stronger(session, facts.runs.get(model) ?? model) ? model : null
}

/** Whether a call on `model`, at the effort `sets` where a setting of the user's gives one, stands under `floor`, a rule's level: by its model, and
 *  under the user's own by its effort too. */
function isUnder(reg: Registry, facts: Facts, { rule, decided, effort, unsure }: Asked, floor: Level, model: string | null, sets: string | null = null): boolean {
  const level = reg.rung(model, sets ?? effort)
  if (level ? lower(level, floor) : !reg.stronger('opus', reg.trustedModel(floor))) return true // a model nobody knows may be Opus
  if (!rule.level || decided || level !== floor) return false
  const own = takenOver(facts, model)
  // Elsewhere an agent runs at a level saved for the version that runs, or at that model's own default, and one of an agent's own at the effort
  // that somebody chose for that one. Nothing here knows any of these for sure.
  const runs = sets ?? (facts.teammate ? null : facts.turnEffort) ?? (own === undefined || !facts.isSame ? null : own ?? facts.spawnerEffort)
  return runs === null ? !unsure : above(reg.effort(floor), runs)
}

const redoLevel = (reg: Registry, model: string | null, effort: string | null, done: Level): Level =>
  LEVELS[Math.max(rank(reg.rung(model, effort) ?? done), Math.min(rank(done), rank('standard')))]!

/** Whether a call with `model`, every name for which the lists close, may be left to Claude Code under a limit: it then runs on the session's
 *  model, and that is inside it. */
export const canLeave = (facts: Facts, reg: Registry, settings: Settings, model: unknown): boolean =>
  claudeRuns(reg, facts, settings, model) === SESSION && !sessionLine(reg, facts, settings, facts.parent)

/** Whether the call has to drop the model it names to run on its conversation's; null where that isn't inside the limits, or Claude Code runs the
 *  call elsewhere with that model and without it. */
function leftBy(facts: Facts, reg: Registry, settings: Settings): { noModel: boolean } | null {
  const isLeft = (name: unknown): boolean => (given(name) || !blind(facts.definition)) && canLeave(facts, reg, settings, name)
  return isLeft(facts.toolInput.model) ? { noModel: false } : isLeft(null) ? { noModel: true } : null
}

/** Whether the call runs on `model` as it came, by its conversation's own name for that: at a gateway the alias may not work. */
const isByName = (facts: Facts, reg: Registry, settings: Settings, model: string): boolean => facts.isOwnName && model === facts.parent && leftBy(facts, reg, settings)?.noModel === false

/** Whether a call does better on its conversation's model than on `clamped`, the best the lists leave open for `target`: a project's settings
 *  close what it would run on without them, and they lower no call, or `clamped` is under the user's floor, or under `done`, the run a redo
 *  repeats, or under a limit it is past `top` or closed itself. Says why, and whether the call has to drop the model it names to run there. */
function betterLeft(facts: Facts, reg: Registry, settings: Settings, target: string, clamped: string, top: string | null,
                    done: string | null = null): { why: string; noModel: boolean } | null {
  const { parent } = facts
  const isLowered = reg.stronger(target, clamped)
    && [...facts.closedByProject].some(n => reg.stronger(n, clamped) && !(reg.stronger(n, target) && reg.stronger(n, parent)))
  const ran = runsAs(reg, facts, clamped) // which a pin can put inside the floor, though not the name
  const isShort = reg.stronger(settings.floor, clamped) && (reg.stronger(settings.floor, ran) || !reg.stronger(parent, ran))
  const least = isShort ? settings.floor : reg.stronger(done, clamped) ? done : undefined
  const isPast = !!(settings.cap || settings.floor) && (facts.closed.has(clamped) || (!!top && reg.stronger(clamped, top)))
  if (!(isPast || ((isLowered || least) && reg.stronger(parent, clamped))) || (top && reg.stronger(parent, top))) return null
  const left = leftBy(facts, reg, settings)
  const from = settings.floor && reg.stronger(settings.floor, least ?? target) ? settings.floor : least ?? target
  return left && { ...left, why: `; ${isLowered ? `a project's availableModels leaves open nothing over ${clamped}`
    : reg.stronger(parent, from) ? `a call can name no model from ${from} up to ${parent} here` : `a call can't name ${from} here`}, so this runs on its conversation's model` }
}

/** A call that is left on the first of `models`, for which no call can name another here, and that may end on the others: a rule's level still sets its
 *  effort, the most that any of them asks for. */
export function leveled(out: Decision, facts: Facts, reg: Registry, settings: Settings, ...models: (string | null)[]): Decision {
  const asked = askedOf(facts, reg, settings)
  const { level } = asked.rule
  if (!level || !models.some(model => isUnder(reg, facts, asked, level, model))) return out
  const [most, why] = models.map(model => effortOn(ruledEffort(reg, asked), model, facts, true)).reduce((a, b) => (above(b[0], a[0]) ? b : a))
  const [effort] = capped(most, facts.effortCaps.get(models[0] ?? ''), facts.effortLock)
  return effort ? { ...out, action: 'rewrite', effort, isFloor: true, reason: `${out.reason}; a rule in model-router.json sets its effort${why}` } : out
}

/** The least effort of a workflow stage whose model is at the user's level already, where the decision sets none: its script can name a lower one, which
 *  `agent.spawn` doesn't carry. */
export function stageLeast(out: Decision, facts: Facts, reg: Registry, settings: Settings): string | null {
  const [{ rule: { level }, decided }, model] = [askedOf(facts, reg, settings), out.model ?? out.was]
  if (!facts.workflow || !level || decided || out.effort || leftAlone(facts, reg) || reg.rung(model, null) !== level) return null
  return capped(reg.effort(level), facts.effortCaps.get(model!), facts.effortLock)[0]
}

/** Nothing usable: say which limit leaves nothing, or leave the call alone where the lists close every model. */
function nothingUsable(out: Decision, facts: Facts, reg: Registry, settings: Settings): Decision {
  const isShut = reg.names.every(n => facts.closed.has(n))
  const left = leftBy(facts, reg, settings)
  if (left && (settings.cap || settings.floor || !left.noModel)) {
    out.because = { kind: 'none' }
    out.reason = isShut ? 'availableModels and deniedModels leave no model open here, so the call is left as it is'
      : "no model a call can name is usable inside the limits here, so this runs on its conversation's model"
    return leveled(unnamed(out, facts.parent!, null, left.noModel), facts, reg, settings, facts.parent)
  }
  if (isShut) return refused(out, facts, null, boundText(settings, null))
  const cap = settings.cap
  const opened = reg.byStrength().filter(n => !facts.closed.has(n))
  const moved = cap ? opened.find(n => facts.runs.has(n) && !reg.stronger(n, cap)) : undefined
  const by = facts.movedBy.get(moved ?? '')
  if (moved && facts.unranked.has(moved)) {
    return denied(out, `max_tier is ${cap}, and ${byTheirs(facts, by!)} runs ${moved} on ${ranOn(reg, facts, moved)}, so no model is sure to run at or under it `
      + `and ${agentName(facts.agent)} can't start. Ask the user ${rankIt(reg, moved, facts.unranked.get(moved)!, by)}`)
  }
  if (moved) {
    return denied(out, `max_tier is ${cap}, and ${byTheirs(facts, by!)} runs ${moved} on ${facts.runs.get(moved)}, so no model runs at or under it `
      + `and ${agentName(facts.agent)} can't start. Ask the user to change ${by}, or to raise max_tier in ${OPTIONS}.`)
  }
  if (opened.length && cap && opened.every(n => reg.stronger(n, cap))) {
    return denied(out, `max_tier is ${cap}, and availableModels and deniedModels leave open only models above it (${opened.join(', ')}), `
      + `so ${agentName(facts.agent)} can't start. Ask the user to raise max_tier to ${opened[0]} or higher in ${OPTIONS}, or to open a model at or `
      + `under ${cap} in availableModels or deniedModels.`)
  }
  return refused(out, facts, out.was || cap, boundText(settings, null))
}

type Redo = { done: Earlier; level: Level; free: boolean; keeps: boolean; isSaid?: boolean }

/** The effort the user's own rule gives an agent whose model a variable pins. */
const ruledEffort = (reg: Registry, { rule, decided }: Asked): string | null => (rule.level && !decided ? reg.effort(rule.level) : null)

/** What decided a call whose variable names a closed model: that, unless its conversation runs on the model all the same. */
const shutPin = (set: string, model: string | null): Because => (set.toLowerCase() === model ? { kind: 'caller' } : { kind: 'closed', on: set })

/** Under the force variable no call moves the model, so only effort is left to set. */
function forced(out: Decision, facts: Facts, reg: Registry, settings: Settings, asked: Asked, redo: Redo | null): Decision {
  const at = inVariable(facts)
  const set = settings.subagentModel
  const named = reg.family(set) ? runsAs(reg, at, set) : null
  if (set && !['', 'inherit'].includes(set.trim().toLowerCase()) && !named) return unplacedForce(out, reg, facts, settings, set)
  // Claude Code runs a closed variable's agents on their conversation's model, as with none set, which is fine wherever that is inside the limits.
  const shut = !!named && isShut(reg, facts, set!) && !(mayRun(reg, facts, set!) && bounds(reg, settings, named))
  const isLeft = shut && !!(settings.cap || settings.floor) && canLeave(facts, reg, settings, facts.toolInput.model)
  const variable = isLeft ? null : named
  const model = variable || facts.parent
  const pin: Pin = { name: FORCE, scope: 'subagent', named: reg.family(set), moved: movedText(reg, at, set), mover: mover(reg, at, set) }
  if (variable && projectAbove(out, reg, at, pin, variable, VARIABLE, set)) return out
  if (variable && facts.bound && facts.projectPins.has(FORCE) && reg.stronger(variable, facts.bound)) {
    // The user's own variable only stands in for a model nobody named, and a project's force variable can't lift a call past the bound to it.
    const free = { ...settings, force: false }
    const plain = pickFor({ ...facts, earlier: null }, reg, free)
    if (plain.action === 'deny' || reg.stronger(variable, claudeRuns(reg, facts, free, plain.model ?? facts.toolInput.model))) {
      return denied(out, `this folder's settings set ${FORCE}, which runs every subagent on ${variable}, above ${facts.bound}, the most this call `
        + `may run on, so it can't start. Ask the user to unset ${FORCE} in this folder's settings, or to set max_tier in ${OPTIONS}.`, { was: variable })
    }
  }
  // With no variable every subagent runs on the main conversation's model, or its parent's when nested.
  const ran = variable ? [variable] : [...new Set([facts.parent, facts.session])].filter(n => reg.has(n))
  if (!ran.length && (settings.cap || settings.floor)) return unknownForce(out, reg, facts, settings)
  let kept = isLeft ? `; availableModels and deniedModels close ${plain(set!)}, so this runs on its conversation's model` : ''
  for (const each of ran.length ? ran : [model]) {
    const got = outside(out, reg, settings, pin, each, keptBy(facts, set ? [FORCE, VARIABLE] : [FORCE], !variable), !!variable && shut)
    if (typeof got !== 'string') return got
    kept ||= got
  }
  let because: Because = isLeft ? shutPin(set!, model) : { kind: 'force' }
  let level = reg.rung(model, asked.effort)
  let effort = ruledEffort(reg, asked)
  if (!model && above(facts.sessionEffort, effort)) effort = null // on its conversation's model, which nothing places, it runs at more
  let said = ''
  if (redo) {
    const before = effortOf(redo.done)
    effort = redo.done.noEffort ? null : redo.free ? oneStep(before) : redo.keeps ? before : null
    const gains = above(effortOn(effort, model, facts)[0], before)
    level = redoLevel(reg, model, effort, redo.level)
    Object.assign(out, { escalatedFrom: redo.level, noStep: !gains && reg.family(redo.done.model) === model })
    if (!isLeft && reg.family(redo.done.model) === model) because = { kind: gains ? 'up' : 'same' }
    said = `; a redo of the ${redo.level} run, ${gains ? redo.free ? 'one effort step up' : 'at more effort' : `and ${model || 'its model'} gets no more effort`}`
  }
  out.level = level
  return pinnedTo(out, pin, model, effort, facts, because, said, kept)
}

/** A workflow pin decides each stage, whatever model its script names, and refuses one it would run outside the limits; null where the
 *  call goes on to the usual choice. */
function workflowPin(out: Decision, facts: Facts, reg: Registry, settings: Settings, asked: Asked): Decision | null {
  const set = facts.workflow ? settings.workflowModel : null
  if (!set) return null
  const family = reg.family(set)
  const at = inVariable(facts)
  // A closed pin's stage runs on the variable's model, else on the session's, whatever the stage or a hook names (measured on 2.1.357).
  const shut = isShut(reg, facts, set)
  const ran = shut ? claudeRuns(reg, facts, settings, null) : null
  const model = !shut ? runsAs(reg, at, set) : ran === SESSION ? facts.session : ran
  const closes = `availableModels and deniedModels close ${plain(set)}`
  if (shut && !reg.has(model) && (settings.cap || settings.floor)) {
    return denied(out, `${closes}, which ${WORKFLOW} names, so every workflow agent runs on ${ran === SESSION ? "the session's model" : plain(model!)}, `
      + `${sessionLine(reg, facts, settings, null)}, so this agent can't start. Ask the user to unset ${WORKFLOW} or to open ${plain(set)} in availableModels or deniedModels.`)
  }
  const pin: Pin = { name: WORKFLOW, scope: 'workflow agent', named: shut ? model : family, moved: shut ? `, since ${closes}` : movedText(reg, at, set),
    mover: shut ? 'availableModels or deniedModels' : mover(reg, at, set) }
  if (ran !== SESSION && projectAbove(out, reg, at, shut ? { ...pin, name: VARIABLE } : pin, model, shut ? VARIABLE : WORKFLOW, shut ? settings.subagentModel : set)) return out
  const got = outside(out, reg, settings, pin, model, keptBy(facts, [WORKFLOW], shut), false)
  if (typeof got !== 'string') return got
  out.level = reg.rung(model, asked.effort)
  return pinnedTo(out, pin, model, ruledEffort(reg, asked), facts, shut ? shutPin(set, model) : { kind: 'stage' }, '', shut ? `; ${closes}, so this runs on ${ran === SESSION ? "the session's model" : model}${got}` : got)
}

/** What a call and its agent say for themselves, before any of it is weighed. */
type Asked = {
  rule: Rule // the agent's, empty where the person's own words name the call's model
  isSaid: boolean // they do
  requested: string | null // the family the call names, as it runs here
  ownModel: string | null // what the agent's file names, as written, else a name in the user's variable that nothing places
  pinned: string | null // the family that runs as
  envDefault: string | null // the family CLAUDE_CODE_SUBAGENT_MODEL gives an agent without a model
  builtIn: string | null | undefined // the family a built-in agent has whatever that variable names
  unsure: boolean // a file that may set a model no reader can see: whatever the pick, the call must write it
  decided: boolean // someone chose the effort
  effort: string | null // the effort the call or the agent's file names
}

function askedOf(facts: Facts, reg: Registry, settings: Settings): Asked {
  const { toolInput, agent, definition } = facts
  const ownModel = definition?.model || unplacedDefault(reg, facts)
  const family = reg.family(ownModel)
  // A project's agent file can't name a model only a project's file ranks: the claim would lift it past every bound.
  const pinned = family && (definition?.source !== 'project' || reg.trusted(family)) ? runsAs(reg, facts, ownModel) : null
  const builtIn = builtInModel(reg, facts)
  const inherits = !!definition?.inherits
  const unsure = blind(definition) && !given(toolInput.model)
  const requested = runsAs(reg, facts, toolInput.model)
  const envDefault = builtIn === undefined && !inherits && !unsure && reg.family(settings.subagentModel) ? runsAs(reg, inVariable(facts), settings.subagentModel) : null
  const effort = [toolInput.effort, definition?.effort].find(given)
  const isSaid = !!requested && facts.asked.includes(reg.family(toolInput.model)!)
  return { rule: isSaid ? {} : reg.data.rules.get(agent) ?? {}, isSaid, requested, ownModel, pinned, builtIn, unsure, envDefault,
    decided: 'effort' in toolInput || !!definition?.effort || envEffort(settings, facts.teammate),
    effort: effort === undefined ? null : String(effort).toLowerCase() }
}

/** The run a marked redo climbs from, and whether it may set an effort of its own. */
function redoOf({ earlier: done, teammate }: Facts, reg: Registry, settings: Settings): Redo | null {
  const level = done && parseLevel(done.level)
  if (!level || !reg.family(done.model)) return null
  return { done, level, free: !envEffort(settings, teammate),
    // A call's effort beats CLAUDE_CODE_SUBAGENT_EFFORT, so a redo left on its model can keep the effort it redoes, where that gives no more.
    keeps: !!(settings.subagentEffort && !settings.effortLevel && !teammate) }
}

/** A model to run on, who chose it and why. `isRaised`: to a rule's level, which gives it that level's effort. `sets`: the effort the
 *  user's `unnamed` setting gives it. Any other call gets none, and runs at what Claude Code gives the model. */
type Start = { target: string; level: Level; source: Decision['source']; why: string; because: Because; isRaised?: boolean; sets?: string | null }
type Choice = Pick<Start, 'target' | 'source' | 'why' | 'because'>
/** A call left as it came, and why. */
type Kept = { stays: string; because: Because }
const BY_RULE = "a rule in model-router.json sets this agent's model"
const byRule = (target: string, why = BY_RULE): Choice => ({ target, source: 'rule', why, because: { kind: 'rule' } })

/** The model a project's rule names, where it isn't weaker than what the call would run on without it; else why not, or null where it
 *  changes nothing. */
function suggested(facts: Facts, reg: Registry, settings: Settings, { rule, pinned, builtIn, envDefault }: Asked, moved: Start | null, was: string | null, top: string | null): { model: string } | { held: string } | null {
  const asks = (model: string): string => `a project rule names ${model} for ${agentName(facts.agent)}`
  const idle = bare(rule.suggested)
  if (reg.data.idle?.has(idle)) return { held: `${asks(idle)}, ${VOUCHED}` }
  if (!reg.family(rule.suggested)) return null
  const runsOn = moved?.target ?? was
  const model = runsAs(reg, facts, rule.suggested)!
  const lands = moved && top && reg.stronger(model, top) ? top : model // where nothing moves the call, what holds the rule back is told
  const asked = asks(model)
  if (!reg.trusted(model)) return { held: `${asked}, ${VOUCHED}` }
  if (landing(facts, reg, settings, lands, top) === runsOn) return lands === model ? null : { held: `${asked}, ${heldTo(top!)}` } // applying it would only reset the effort
  if (!runsOn) return { held: `${asked}, and the model the call would run on isn't known` }
  if (!reg.stronger(runsOn, model)) return { model }
  const basis = moved ? 'the model Model Router gives it,' : pinned ? "the agent's own model" : builtIn && builtIn !== facts.parent ? 'the model Claude Code gives it,' : envDefault ? 'the CLAUDE_CODE_SUBAGENT_MODEL default' : "its conversation's model"
  return { held: `${asked}, weaker than ${basis} ${runsOn}` }
}

/** What is set for this agent, which a model Claude names gives way to: the user's rule's model, or a stronger one in the agent's own file.
 *  Null where the person's own words name the call's model. */
function setFor(facts: Facts, reg: Registry, { rule, ownModel, pinned, requested, isSaid }: Asked, ruleModel: string | null): Choice | null {
  const named = reg.family(facts.toolInput.model)
  if (!named || isSaid) return null
  if (ruleModel) return ruleModel === requested && (reg.has(rule.model) || rule.model === facts.toolInput.model) ? null : byRule(ruleModel, `the call names ${plain(named)}, and ${BY_RULE}`)
  return pinned && reg.stronger(pinned, requested)
    ? { target: pinned, source: 'pin', why: `the call names ${plain(named)}, and the agent's file a stronger model, ${plain(ownModel!)}`, because: { kind: 'agent' } } : null
}

const unnamedBy = (definition: Facts['definition']): string => (definition?.inherits ? "the agent's definition says inherit"
  : definition?.isPast ? "the agent's file was not read, since this project has more agent files than Model Router looks at"
  : definition?.passed ? `the agent's file names a model Model Router doesn't know (${plain(definition.passed)})`
    : `no model is named${blind(definition) ? ' that could be read here' : ''}`)

/** Why a call that nothing names a model for runs on `model`: its conversation runs on it, or Claude Code gives this agent of its own that one. */
function restsOn({ agent, definition, parent }: Facts, { builtIn }: Asked, model: string): { why: string; because: Because } {
  return builtIn && builtIn !== parent ? { why: `Claude Code runs ${agentName(agent)} on ${model}`, because: { kind: 'agent' } }
    : { why: `${unnamedBy(definition)}, so it runs on its conversation's model, ${model}`, because: { kind: definition?.isPast ? 'past' : 'caller' } }
}

/** What moves a call that nothing names a model for off its conversation's: the built-in Explore only finds, which is the weakest model's work, and the
 *  user's `unnamed` setting. */
function movedStart(facts: Facts, reg: Registry, settings: Settings, asked: Asked): Start | null {
  const { agent, definition, parent, runs } = facts
  // Behind a gateway's own model name nothing tells that the weakest is there.
  const finder = agent === 'Explore' && definition?.source === 'builtin' && !definition.inherits && parent ? reg.modelFor('lookup') : null
  if (finder && !(finder === 'haiku' && facts.hasOldHaiku) && reg.stronger(parent, runs.get(finder) ?? finder)) {
    const target = (settings.floor && runs.get(finder)) || finder
    return { target, level: 'lookup', source: 'router', because: { kind: 'finder' }, why: `${agentName(agent)} only finds, so it runs on ${target}` }
  }
  const small = unnamedModel(reg, facts, asked)
  const sets = asked.decided ? null : reg.data.unnamed?.effort ?? null
  return small ? { ...byRule(small, `${unnamedBy(definition)}, and your \`unnamed\` setting runs such a call on ${small}`), level: reg.rung(small, sets)!, sets } : null
}

/** The start of a call that runs on its conversation's model, `runsOn`, where a limit moves it. Null leaves the call on it. */
function limitedStart(facts: Facts, reg: Registry, settings: Settings, asked: Asked, runsOn: string | null): Start | null {
  const { usable, parent } = facts
  const isLimited = !!(settings.cap || settings.floor)
  const target = runsOn ? (reg.clamp(runsOn, usable) !== runsOn ? runsOn : null) : isLimited ? parent : null
  if (target) return { target, level: reg.rung(target, asked.effort)!, source: 'router', ...restsOn(facts, asked, target) }
  // Under a limit the call has to name a model, and nothing tells which one its conversation runs, so it gets one for any work.
  return runsOn || !isLimited ? null
    : { target: reg.modelFor('complex'), level: 'complex', source: 'router', because: { kind: 'unknown' }, why: `${unnamedBy(facts.definition)}, and its conversation's isn't known here` }
}

/** The usable model that stands in for `target`, or that itself. Claude Code runs a closed model's call on the variable's, else on its conversation's, so
 *  what gives way goes up as far as that, inside `top`, before it goes down. */
function landing(facts: Facts, reg: Registry, settings: Settings, target: string, top: string | null): string {
  const ran = facts.closed.has(target) ? claudeRuns(reg, facts, settings, target) : null
  const next = reg.has(ran) ? ran : facts.parent
  return reg.clamp(target, facts.usable, top && reg.stronger(next, top) ? top : next)
}

/** Whether a rule's level moves a call that runs on `base`: the user's wherever the call stands under it, a project's only where its model, inside
 *  `top` and the limits, is stronger than the one it ends on without. */
function raises(facts: Facts, reg: Registry, settings: Settings, asked: Asked, floor: Level, base: string | null, sets: string | null, top: string | null): boolean {
  const own = reg.modelFor(floor) // which a project's file can make a stronger one
  const lift = top && reg.stronger(own, top) ? top : own
  if (asked.rule.level) return isUnder(reg, facts, asked, floor, base, sets) || (!!base && reg.stronger(lift, base))
  return !!base && reg.stronger(landing(facts, reg, settings, lift, top), landing(facts, reg, settings, base, top))
}

/** `start`, or a call that runs on `base`, raised to `floor`, a rule's level. One already on a stronger model than the level's, short of its effort alone,
 *  stays there. */
function raisedStart(reg: Registry, floor: Level, start: Start | null, base: string | null): Start {
  const own = reg.modelFor(floor)
  const to = byRule(reg.stronger(base, own) ? base! : own, `${start ? `${start.why}; a rule in model-router.json raises it` : 'a rule in model-router.json raises this agent'} to ${floor}`)
  return { ...to, ...(start && { source: start.source }), ...(start?.target === to.target && { because: start.because }), level: floor, isRaised: true }
}

/** What to say of a project's level that raises nothing. */
function heldLevel({ agent, parent }: Facts, reg: Registry, { rule, effort }: Asked, floor: Level, base: string | null, ends: string | null): string | null {
  if (rule.level || !lower(reg.rung(base, effort), floor)) return null
  return `a project rule raises ${agentName(agent)} to ${floor}, ${!ends ? "and the model the call would run on isn't known"
    : `whose model here is no stronger than ${ends === parent ? `its conversation's ${ends}` : `the ${ends} it runs on`}`}`
}

/** What an agent's file or the subagent variable makes of a call that names no model: the model to weigh, or why the call is left alone.
 *  Null where neither names one. */
function namedElsewhere(facts: Facts, reg: Registry, settings: Settings, { ownModel, pinned, envDefault }: Asked):
  Choice | Kept | null {
  if (ownModel && !pinned) {
    const [isBlocked, isFile] = [facts.blocked.has(ownModel.trim()), !!facts.definition?.model]
    return { because: isBlocked ? { kind: 'closed', on: ownModel } : { kind: isFile ? 'agent' : 'variable' }, stays: `${isFile ? 'the agent' : VARIABLE} names a model Model Router doesn't know (${plain(ownModel)})${isBlocked
      ? `, which availableModels and deniedModels block, so it runs on ${shown(claudeRuns(reg, facts, settings, null))}` : ''}` }
  }
  if (pinned) return { target: pinned, source: 'pin', why: 'the agent names its own model', because: { kind: 'agent' } }
  // A call's model outranks the variable, so the router can move it, whoever set it.
  return envDefault ? { target: envDefault, source: 'router', why: `${VARIABLE} sets the model for agents without one`, because: { kind: 'variable' } } : null
}

/** Where a call runs and at what effort, weighing no project value against what the call would get without it. */
export function pickFor(facts: Facts, reg: Registry, settings: Settings): Decision {
  const { toolInput, agent, definition, usable } = facts
  const out = blank(facts)
  const left = (because: Because, reason: string, more: Partial<Decision> = {}): Decision => Object.assign(out, { ...more, reason, because })
  if (isFork(agent, definition)) return left({ kind: 'caller' }, "a fork runs on its conversation's model")
  const asked = askedOf(facts, reg, settings)
  const { rule, isSaid, requested, ownModel, pinned, envDefault, builtIn } = asked
  if (requested || pinned) out.was = requested || pinned
  else if (definition && !ownModel) out.was = builtIn === undefined ? envDefault || facts.parent : builtIn
  if (settings.mode !== 'auto') return left({ kind: 'off' }, `routing is ${settings.mode}`, { was: surely(reg, facts, settings, toolInput.model) })
  if (leftAlone(facts, reg)) return left({ kind: 'spared' }, 'a rule in model-router.json leaves this agent alone', { was: surely(reg, facts, settings, toolInput.model) })
  // A model that managed settings pin stands over the limits too.
  const pins = settings.force ? [FORCE, ...(settings.subagentModel ? [VARIABLE] : [])] : facts.workflow && settings.workflowModel ? [WORKFLOW] : []
  if (!usable.length && !(pins.length && keptBy(facts, pins))) return nothingUsable(out, facts, reg, settings)

  const redo = redoOf(facts, reg, settings)
  if (settings.force) return forced(out, facts, reg, settings, asked, redo)
  const pin = workflowPin(out, facts, reg, settings, asked)
  if (pin) return pin
  if (given(toolInput.model) && !requested) return left({ kind: 'call' }, `the call names a model Model Router doesn't know (${plain(toolInput.model)})`, { was: null })

  const ruleModel = reg.family(rule.model) ? runsAs(reg, facts, rule.model) : null
  const top = (out.bound = topOf(reg, facts, settings, asked))
  const isAuthored = authored(facts, reg, settings) // its author may have chosen a stronger model than a project's rule asks for
  let named: Choice | Kept | null = null
  let moved: Start | null = null
  if (requested && !redo) named = setFor(facts, reg, asked, ruleModel) ?? { target: requested, source: 'caller', why: 'the call names a model', because: { kind: 'call' } }
  else if (ruleModel) named = byRule(ruleModel)
  else {
    const own = namedElsewhere(facts, reg, settings, asked)
    moved = own || isAuthored ? null : movedStart(facts, reg, settings, asked)
    const found = suggested(facts, reg, settings, asked, moved, isAuthored ? null : out.was, top)
    if (found && 'held' in found) out.held = found.held
    // A redo always climbs, so `climb` holds it to the limits.
    named = found && 'model' in found ? byRule(found.model) : redo ? null : own
  }
  const level = reg.rung((named && 'target' in named && named.target) || out.was, asked.effort)
  if (named && 'stays' in named) return left(named.because, named.stays + heldClause(out), { level })
  if (redo) return climb(out, facts, reg, settings, { ...redo, isSaid }, heldClause(out), top, rule)

  const floor = rule.level || (isAuthored ? null : rule.floor) || null
  const chosen = named && { ...named, level: level! }
  const start = chosen ?? moved ?? limitedStart(facts, reg, settings, asked, out.was)
  const base = start?.target ?? out.was
  const isRaised = !!floor && raises(facts, reg, settings, asked, floor, base, moved?.sets ?? null, top)
  if (isRaised) return held(facts, reg, settings, { ...asked, ...raisedStart(reg, floor, chosen, base), out, top })
  const isHeld = floor && heldLevel(facts, reg, asked, floor, base, base && landing(facts, reg, settings, base, top))
  if (isHeld) out.held = withNote(out.held, isHeld)
  if (isAuthored && !named) {
    const short = rule.level ? `; the level a rule in model-router.json sets for it (${rule.level}) could not be held` : ''
    return left({ kind: 'unread' }, `no file for this agent could be read here, so it keeps the model and effort Claude Code gives it${short}${heldClause(out)}`, { was: null, level: null })
  }
  if (start) return held(facts, reg, settings, { ...asked, ...start, out, top })
  if (!out.was) {
    const unweighed = rule.level ? `; your rule's level for it (${rule.level}) can't be weighed, since nothing here tells that model${facts.parent || facts.session ? '' : `: set session_family in ${OWN_FILE}`}` : ''
    return left({ kind: facts.parent ? 'claude' : 'unknown' }, `${unnamedBy(definition)}, so it runs on Claude Code's own choice${unweighed}${heldClause(out)}`, { level })
  }
  const ran = claudeRuns(reg, facts, settings, toolInput.model) === SESSION ? mainOn(reg, facts) : runsAs(reg, facts, out.was)
  const [rests, short] = [restsOn(facts, asked, out.was), movedWhy(reg, facts, settings, out.was, out.was, ran!)]
  return left(short.because ?? rests.because, rests.why + short.why + heldClause(out), { level })
}

/** A start with what else weighs on it: the bound, and what the call and its agent asked for. */
type Weighed = Asked & Start & { out: Decision; top: string | null }

/** The call goes with the model it came with, or with none where `noModel`, and runs on `parent`, its conversation's. */
const unnamed = (out: Decision, parent: string, effort: string | null, noModel: boolean): Decision =>
  Object.assign(out, { action: noModel || effort ? 'rewrite' : 'keep', model: null, was: parent, effort, version: null, noModel })

/** Whether the call runs on `model` as it came, inside the limits: the user's rule may name another version, the lists may close or block the name
 *  that decides it, and an alias may be usable only because a setting runs it on another model. */
function isThere(out: Decision, reg: Registry, facts: Facts, settings: Settings, rule: Rule, model: string): boolean {
  const { toolInput, definition, parent, opened } = facts
  const name = toolInput.model || (blind(definition) ? null : definition?.model) || (takesVariable(reg, facts) ? settings.subagentModel : null)
  // A closed alias falls back to the conversation's own model, which can be the ID that opens its family.
  const isOwn = opened.has(model) && parent === model && claudeRuns(reg, facts, settings, toolInput.model) === SESSION
  if (out.version && out.version === rule.model && out.version !== name) return false
  return model === out.was && (isOwn || !(typeof name === 'string' && isShut(reg, facts, name))) && !(facts.runs.has(model) && bounds(reg, settings, model))
}

/** The chosen model held to the bound, the lists, the cap and the floor, with the effort it gets there. */
function held(facts: Facts, reg: Registry, settings: Settings, start: Weighed): Decision {
  const { toolInput, agent, definition } = facts
  const { out, rule, pinned, level, source, top, ownModel, envDefault, isRaised } = start
  let { target, why } = start
  const name = isRaised ? null : source === 'caller' ? toolInput.model : source === 'pin' ? ownModel : source === 'router' ? settings.subagentModel : rule.model ?? rule.suggested
  const at = source === 'router' ? inVariable(facts) : facts
  const key = source === 'router' && start.because.kind !== 'variable' ? '' : movedKey(reg, name)
  if (at.unranked.has(key)) why += `; ${at.movedBy.get(key)} runs ${plain(name)} on ${ranOn(reg, at, key)}, so it counts as ${target}`
  // A model a project added has only that file's claim to a rank, so no bound compares it.
  if (top && reg.trusted(target) && reg.stronger(target, top)) {
    const asks = isRaised ? (rule.level ? `a project's model-router.json sets the ${level} level to ${target}` : `a project's model-router.json raises ${agentName(agent)} to ${target}`)
      : name && runsAs(reg, at, name) !== runsAs(reg, unmoved(at), name) ? `a project's settings run ${plain(name)} on ${target}`
        : source === 'pin' ? `a project's agent file names ${target} for ${agentName(agent)}`
          : source === 'router' ? `a project's settings set ${VARIABLE} to ${target}` : `a project's model-router.json raises ${agentName(agent)} to ${target}`
    out.held = withNote(out.held, `${asks}, ${heldTo(top)}`)
    target = top
  }
  let clamped = landing(facts, reg, settings, target, top)
  const own = betterLeft(facts, reg, settings, target, clamped, top)
  // With nothing usable at or under it (or the floor), the next usable model up runs only inside the bound.
  const low = settings.floor && reg.stronger(settings.floor, target) ? settings.floor : target
  const wanted = (model: string): string | null => {
    if (start.decided) return null
    if (start.sets && model === start.target) return start.sets
    // What moves the call can take it under the user's level, which it stood above. It names a model now, whatever a file nobody can read does.
    return isRaised || (rule.level && isUnder(reg, facts, { ...start, unsure: false }, rule.level, model)) ? reg.effort(rule.level ?? level) : null
  }
  if (own) {
    clamped = facts.parent!
  } else if (top && reg.trusted(target) && reg.stronger(clamped, low) && reg.stronger(clamped, top)) {
    if (facts.closed.has(low)) {
      // Claude Code runs it on its conversation's model, which nothing here can tell or name.
      if (!facts.parent && !settings.floor && noModel(reg, facts, settings)) return onSession(out, facts, low, wanted(low), level, why, heldClause(out))
      return refused(out, facts, low, boundText(settings, top), settings.floor)
    }
    why += `; no usable model is at or under ${low} or the bound, so the call names ${low}`
    clamped = low
  }
  // A level that writes a model on a call which the variable decides keeps the very name that has there.
  const variable = isRaised && envDefault && source === 'router' ? settings.subagentModel : null
  out.version = exactly(reg, facts, [...namesIn(reg, facts, rule), variable], clamped, settings.cap ?? top, settings.floor)
  // Only the user's own exact ID reopens a family the lists close, never a project's.
  const projectId = source === 'rule' && clamped !== target && facts.listed.has(target) && !reg.family(rule.model)
    && reg.family(rule.suggested) === target
  if (projectId) {
    out.held = withNote(out.held, `a project's model-router.json raises ${agentName(agent)} to ${target}, held to ${clamped}: an exact ID a list `
      + "names opens its closed family only when the call, your own rule or the agent's file names it")
  }
  const move = movedWhy(reg, facts, settings, projectId ? clamped : target, clamped, (own ? mainOn(reg, facts) : runsAs(reg, facts, out.version ?? clamped))!)
  why += own ? own.why : move.why
  // What moved the call last is what decided where it ends, whatever chose the model it was moved from.
  const because = move.because ?? (target !== start.target || projectId ? { kind: 'project' as const } : start.because)
  if (!own && top && reg.trusted(target) && reg.stronger(clamped, target)) {
    const setters = new Map<string | null, string>([
      [definition?.source !== 'project' ? pinned : null, "the user's own agent file"],
      [reg.family(rule.model), "the user's own rule"], [facts.projectPins.has(VARIABLE) ? null : envDefault, VARIABLE]])
    const setter = top === facts.bound ? undefined : setters.get(top)
    why += `, inside the bound, ${top}${setter ? `, which ${setter} sets` : ''}`
  }
  const [last, changed] = effortOn(wanted(clamped), clamped, facts, !(start.sets && clamped === start.target))
  Object.assign(out, { model: clamped, source, level, because, reason: why + changed + heldClause(out), isFloor: !!last && last !== start.sets })
  if (own || isByName(facts, reg, settings, clamped)) return unnamed(out, clamped, last, !!own?.noModel)
  if (isThere(out, reg, facts, settings, rule, clamped) && !last && !start.unsure) return Object.assign(out, variable && { version: null })
  return Object.assign(out, { action: 'rewrite', effort: last })
}

/** A marked redo climbs from the run it redoes. From a weaker model it goes to its conversation's own, or first to the one for the hardest work where
 *  that is weaker, as Opus is under Fable. There it gets one effort step more as long as the model `climbs`, then the next stronger usable
 *  model one level below that run, else one more step, at most max. */
function climb(out: Decision, facts: Facts, reg: Registry, settings: Settings, redo: Redo, heldBy: string, bound: string | null,
               rule: Rule): Decision {
  const { done, level, free, keeps } = redo
  const ran = reg.family(done.model)!
  const stays = !!redo.isSaid && ran === runsAs(reg, facts, facts.toolInput.model) // the person's own words name it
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
  // An alias the settings point at a weaker model is no step up. One that they may point at `ran` is tried at an effort step more, or where no surer one is left.
  const least = (n: string): string => (facts.onRecord ? leastOf(facts, n, done) : facts.unsure.get(n) ?? facts.runs.get(n) ?? n)
  const isSure = (n: string): boolean => reg.trusted(n) && reg.stronger(least(n), ran)
  const mayBeUp = (n: string): boolean => reg.trusted(n) && least(n) === ran && facts.unsure.has(n) && n !== done.as && reg.stronger(facts.runs.get(n) ?? n, ran)
  const isUp = (n: string): boolean => isSure(n) || (mayBeUp(n) && ((gains && !done.inherited) || !usable.some(isSure)))
  const stronger = stays ? undefined : opened.find(isUp)
  const own = gains ? up : done.noEffort ? null : before // what a redo left on `ran` runs at
  let model = ran
  let effort: string | null = own
  let how: string
  // Where a limit or an outage keeps agents off the parent's model, the strongest one under it stands in.
  const hardest = reg.trustedModel('hardest')!
  const aim = reg.stronger(facts.parent, hardest) && usable.includes(hardest) ? hardest : facts.parent
  const main = stays || !aim || !opened.length ? null : reg.clamp(aim, opened)
  if (main && isUp(main) && !reg.stronger(main, facts.parent)) {
    [model, effort, how] = main === facts.parent ? [main, null, `its conversation's own model, ${main}`]
      : [main, step(before) > step('high') ? below(before) : null, main === aim ? `${main}, the model for the hardest work, before its conversation's own, ${facts.parent}`
        : `${main}, the strongest usable model under its conversation's own, ${facts.parent}`]
  // A nested run at its parent's effort may already have run at the step up.
  } else if (gains && !done.inherited && reg.climbsOn(ran, before) && (opened.includes(ran) || !stronger)) {
    [effort, how] = [up, `one effort step up on ${ran}`]
  } else if (stronger) {
    [model, effort, how] = [stronger, below(before), `the next stronger model, ${stronger}`]
  } else {
    how = `${stays ? `the user's own words name ${ran}` : 'no stronger model is usable'}${gains ? ', so it runs one effort step up' : free ? `, and ${ran} gets no more effort` : ''}`
  }
  let final = usable.length ? reg.clamp(model, usable) : model
  let fallback = ''
  let moved: string | null = null
  const came = facts.onRecord ? 'the run that came back before' : 'the run it would get unmarked'
  const at = done.inherited ? "its conversation's effort" : done.noEffort ? 'no effort' : before
  const isShut = facts.closed.has(model)
  const next = usable.find(isUp) // the weakest usable model above the run it redoes
  // Settings can run an alias on a stronger model, and where a list closes that one, what is left can be under a run whose own model is open.
  const isBack = !next && usable.includes(ran) && reg.stronger(ran, final)
  let left = isBack || (next && ![ran, facts.parent].includes(model)) ? null : betterLeft(facts, reg, settings, model, final, out.bound, ran)
  if (!left && isShut && !usable.includes(final)) return refused(out, facts, model, boundText(settings, out.bound), settings.floor)
  if (left) {
    if (model !== facts.parent) effort = reg.stronger(facts.parent, ran) ? null : own
    final = facts.parent!
  } else if (isBack) {
    fallback = `; that is weaker than the ${ran} run it redoes, so it stays on ${ran}`
    ;[moved, final, effort] = [final, ran, own]
  } else if (isShut && reg.stronger(final, model)) {
    effort = below(before) // a model step from the run it redoes
  } else if (isShut) {
    if (!isUp(final) && (!isEffort(effort) || above(own, effort))) {
      effort = own // at or under the run it redoes, the redo gets at least that run's own step
    }
    if (!(isUp(final) || (final === ran && above(effort, before)))) {
      if (next) {
        fallback = `; that is no stronger than the ${ran} run it redoes, so it runs on ${next}, the next one up`;
        [moved, final, effort] = [final, next, below(before)]
      } else {
        fallback = `; availableModels and deniedModels leave nothing stronger than ${ran} open within the bound`
      }
    }
  }
  // It may end on the last run's own model, where only more effort is a step.
  if (own && !left && mayBeUp(final)) {
    const [taken, most] = [facts.spawnerEffort ?? facts.sessionEffort, facts.takes.get(final)]
    effort = highest([own, ...[effort, above(taken, most) ? most : taken].filter(isEffort)])
    fallback += `; modelOverrides may run ${final} on ${ran}, so it runs at no less than a redo there would`
  }
  // What stays on `ran` goes out by the alias that the last run went by, or by one that surely ends there.
  const lands = (): string | null => (left ? mainOn(reg, facts) : least(final))
  if ((final === ran && !left) || reg.stronger(ran, lands())) {
    const last = done.as && !facts.closed.has(done.as) && !bounds(reg, settings, ran) ? [done.as] : []
    const home = [...last.filter(n => usable.includes(n)), ...(usable.includes(ran) ? [ran] : []), ...usable, ...last].find(n => least(n) === ran)
    if (home && final !== ran) effort = own
    final = home ?? final
    if (final !== facts.parent) left = null
  }
  const isOn = lands() === ran
  const variable = takesVariable(reg, facts) && !facts.projectPins.has(VARIABLE) ? settings.subagentModel : null
  out.version = exactly(reg, facts, [...namesIn(reg, facts, rule), variable], final, settings.cap ?? out.bound, settings.floor)
  const goesOn = (left ? mainOn(reg, facts) : runsAs(reg, facts, out.version ?? final))!
  const notes = (left ? left.why : movedWhy(reg, facts, settings, model, moved || final, moved || goesOn).why) + fallback + bounded
  // Any effort of the call may decide where the redo names none.
  const kept = keeps && isOn && !done.noEffort && !effortsOf(facts, settings).every(one => above(one, before)) ? before : null
  const [last, changed] = effortOn(free ? effort : kept, final, facts)
  // The session's effort floor can lift a kept effort, which is a step too.
  out.noStep = isOn && !(last && above(last, before))
  const definition = facts.definition
  // Under the run it redoes, or what the call would have run on, no step up is what decided it.
  const lost = [ran, out.was].find((n): n is string => reg.stronger(n, final) && !usable.includes(n!))
  // A step up from the weaker model that a rule sets can end under the model the call names.
  const isRule = !!out.was && reg.stronger(out.was, final) && !!reg.family(rule.model)
  const because: Because = movedWhy(reg, facts, settings, final, final, goesOn).because ?? (!lost ? { kind: isRule ? 'rule' : out.noStep ? 'same' : 'up' }
    : facts.usable.includes(lost) ? { kind: 'project' } : movedWhy(reg, facts, settings, lost, final).because!)
  Object.assign(out, { model: final, source: 'router', because, level: redoLevel(reg, final, last, level), escalatedFrom: level,
    reason: `a redo of ${came} (${ran} at ${at}): ${how}${free ? '' : ', at the effort the environment sets'}${notes}${changed}${heldBy}` })
  if (left || isByName(facts, reg, settings, final)) return unnamed(out, final, last, !!left?.noModel)
  if (isThere(out, reg, facts, settings, rule, final) && !last && !(blind(definition) && !given(facts.toolInput.model))) return out
  return Object.assign(out, { action: 'rewrite', effort: last })
}

export const shown = (model: string | null): string => (model === SESSION ? "its conversation's model" : plain(model || ''))
