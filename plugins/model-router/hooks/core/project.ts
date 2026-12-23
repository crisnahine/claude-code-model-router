// A project's own files and settings only lower a call while the session's model isn't known and no max_tier is set: this
// file works out what the call gets without them and holds it there.
import { blind, claudeRuns, runsAs, runsAt, sendsNone, SESSION } from './claude'
import { above, DEFAULT_EFFORT, isEffort, step } from './levels'
import { bounds, EFFORT, FORCE, LEVEL, refused, VARIABLE, WORKFLOW } from './limits'
import { noModel, pickFor, shown } from './pick'
import type { Registry } from './registry'
import { choose, listed, plain, strip, truthy, withNote } from './text'
import type { Decision, Facts, Settings } from './types'

export type World = { facts: Facts; reg: Registry; settings: Settings }
export type Decide = (world: World, replay?: boolean) => Decision
/** The model and the effort a call runs on, an unset effort as null. */
export type Ran = readonly [string | null, string | null]

const UNTIL = "before the session's model is known and with no max_tier set, a project's files only lower a call"
const ASK = 'Ask the user to set max_tier in /config.'
const pickIn = ({ facts, reg, settings }: World): Decision => pickFor(facts, reg, settings)
const runs = (out: Decision): string | null => out.model || out.was
const without = <T>(set: ReadonlySet<T>, gone: readonly T[]): Set<T> => new Set([...set].filter(item => !gone.includes(item)))
export const closesAll = ({ facts, reg }: World): boolean => reg.names.every(n => facts.closed.has(n))

/** The values a project sets for this call: its agent file's model and effort, its rule, its levels, and the model and
 *  effort variables its settings set. */
export function projectValues({ facts, reg }: World): string[] {
  const { definition } = facts
  const rule = reg.data.rules.get(facts.agent)
  const project = definition?.source === 'project'
  return [
    ...(project && ((definition.model ?? null) !== null || definition.inherits) ? ['file'] : []),
    ...(project && definition.effort ? ['effort'] : []),
    ...(rule?.suggested || rule?.floor ? ['rule'] : []),
    ...(reg.levelsRaised ? ['levels'] : []),
    ...[...facts.projectPins].sort(),
  ]
}

/** `settings` with the named project variables set back to the person's own values, if any. */
function ownSettings(settings: Settings, gone: readonly string[], projectPins: ReadonlySet<string>): Settings {
  const own = (name: string): string | null => settings.own.get(name) ?? null
  return {
    ...settings,
    ...(gone.includes(VARIABLE) ? { subagentModel: own(VARIABLE) } : {}),
    // A project's force variable means nothing without its model variable, so both go together.
    ...(gone.includes(FORCE) || (gone.includes(VARIABLE) && projectPins.has(FORCE)) ? { force: truthy(own(FORCE)) } : {}),
    ...(gone.includes(WORKFLOW) ? { workflowModel: own(WORKFLOW) } : {}),
    ...(gone.includes(EFFORT) ? { subagentEffort: own(EFFORT) } : {}),
    ...(gone.includes(LEVEL) ? { effortLevel: own(LEVEL) } : {}),
  }
}

/** The call as it stands without those project values; `alone`, as a call of its own, not judged on the real call's facts. */
function leaveOut(world: World, values: readonly string[], alone = false): World {
  let { facts, reg } = world
  const redo = facts.earlier && !facts.onRecord ? facts.earlier : null
  const sentBare = alone && !redo ? null : noModel(reg, facts, world.settings)
  const rule = reg.data.rules.get(facts.agent)
  if (values.includes('rule') && rule) {
    reg = reg.with({ rules: new Map([...reg.data.rules, [facts.agent, { ...rule, suggested: null, floor: null }]]) })
  }
  if (values.includes('levels')) reg = reg.with({ levels: reg.data.trustedLevels })
  const settings = ownSettings(world.settings, values, facts.projectPins)
  const definition = facts.definition && {
    ...facts.definition,
    ...(values.includes('file') ? { model: null, inherits: false } : {}),
    ...(values.includes('effort') ? { effort: null } : {}),
  }
  facts = { ...facts, definition, projectPins: without(facts.projectPins, values), sentBare }
  if (redo) {
    // A redo with no run on record redoes what the call runs at unmarked, which these values helped decide.
    const again = pickFor({ ...facts, earlier: null }, reg, settings)
    const model = runs(again)
    const effort = runsAt(again.effort, facts, definition, settings) || (model && model === facts.parent ? facts.sessionEffort : null)
    facts = { ...facts, earlier: again.level ? { ...redo, level: again.level, model, effort } : null, sentBare: alone ? null : sentBare }
  }
  return { facts, reg, settings }
}

const sent = (out: Decision, facts: Facts): unknown => out.model || (sendsNone(out) ? null : facts.toolInput.model)

/** What Claude Code runs an answer on; null for a refusal. */
export function ranOn(out: Decision, { facts, reg, settings }: World): Ran | null {
  if (out.action === 'deny') return null
  return [claudeRuns(reg, facts, settings, sent(out, facts)), runsAt(out.effort, facts, facts.definition, settings)]
}

const nameable = ({ facts, reg }: World, model: string | null): boolean => reg.has(model) && !facts.closed.has(model)

/** Whether `ran` may be above `than`: a stronger model, any other model where either can't be ranked, or on the same model
 *  an effort that isn't the same or lower. */
function over(reg: Registry, [model, effort]: Ran, [other, otherEffort]: Ran, weighEffort = true): boolean {
  if (model !== other) {
    return !([model, other].every(m => reg.has(m) && reg.trusted(m)) && reg.stronger(other, model))
  }
  return weighEffort && effort !== otherEffort && !(isEffort(effort) && isEffort(otherEffort) && step(effort) < step(otherEffort))
}

/** Whether `out` runs on a stronger trusted model than `than`, or on the same one at more effort. */
function raises(reg: Registry, out: Decision, than: Decision, usable: readonly string[], unsetTop: boolean): boolean {
  const [model, other] = [runs(out), runs(than)]
  if (!reg.has(model) || !reg.trusted(model)) return false
  if (other === null) return usable.length > 0 && reg.stronger(model, reg.weakest(usable))
  if (!reg.has(other)) return false
  if (model !== other) return reg.stronger(model, other)
  // An effort left unset runs at the session's, which can be any.
  if (unsetTop && (out.effort === null || than.effort === null)) return than.effort !== null
  return above(out.effort, isEffort(than.effort) ? than.effort : DEFAULT_EFFORT)
}

/** On the model the call gets without a project's values, it gets that call's effort too, unset included. */
function bareEffort(out: Decision, bare: Decision, unsure: boolean): Decision {
  if (out.action === 'deny' || bare.action === 'deny' || runs(out) !== runs(bare) || out.effort === bare.effort) return out
  out.effort = bare.effort
  const keeps = out.effort === null && (out.model === null || out.model === out.was) && !(unsure && out.model)
  out.action = keeps ? 'keep' : 'rewrite'
  return out
}

/** The answer, held where the project's `values` would raise it to what the call runs without them. */
export function heldTo(world: World, values: readonly string[]): Decision {
  const { facts, reg, settings } = world
  const out = pickIn(world)
  // Lists that close every model leave the call as it is, so no project value moves it.
  if (!values.length || out.action === 'deny' || closesAll(world)) return out
  const unsure = blind(facts.definition) && !facts.toolInput.model
  // Every set of them left out, so a value that lowers still counts when another would raise.
  let [base, meantIn]: [Decision, World] = [out, world]
  let bare: Decision | null = null
  for (let size = values.length; size > 0; size -= 1) {
    for (const gone of choose(values, size)) {
      const other = leaveOut(world, gone)
      const one = pickIn(other)
      bare ??= one // the call without any of them: an effort it sets is never left to the session's
      // A call refused without them is refused with them too, and one on the session's model names none.
      if (base.action !== 'deny' && (one.action === 'deny' || raises(reg, base, one, facts.usable, bare.effort !== null)
        || (sendsNone(one) && !!runs(base)))) [base, meantIn] = [one, other]
    }
  }
  if (base === out) return bareEffort(out, bare!, unsure)
  const [now, would] = [runs(out), runs(base)]
  if (base.action === 'deny') {
    base.reason += `; a project's files would run ${facts.agent} on ${now || 'the model it inherits'}, and ${UNTIL}`
    return base
  }
  const lower = would ? (would === now ? `${would} at ${base.effort || 'its own effort'}` : would)
    : sendsNone(base) ? "the session's model" : 'the model it inherits, not known yet'
  const note = `a project's files would run ${facts.agent} on ${now}, held to ${lower}: ${UNTIL}`
  const pin = settings.force ? FORCE : facts.workflow && settings.workflowModel && !facts.toolInput.model ? WORKFLOW : null
  if (pin && out.model === null) {
    if (would === now) { // more effort on the same model, which a call still sets under the pin
      Object.assign(out, { action: 'rewrite', effort: base.effort, source: 'router', reason: `${out.reason}; ${note}`,
        held: withNote(out.held, note) })
      return bareEffort(out, bare!, unsure)
    }
    const variable = pin === FORCE && !facts.projectPins.has(pin) ? VARIABLE : pin
    return Object.assign(out, { action: 'deny', effort: null, reason:
      `Model Router: ${variable} in this folder's settings pins ${facts.agent} to ${now || "the session's model"}, and without the `
      + `project's values it runs on ${lower}: before the session's model is known and with no max_tier set, a project's settings only `
      + `lower a call, and no call moves the pin, so this agent can't start. Ask the user to unset ${variable} in this folder's `
      + 'settings, or to set max_tier in /config.' })
  }
  // An answer that names no model meets the project's file and variable at Claude Code, so it names the model.
  const alone = claudeRuns(reg, facts, settings, facts.toolInput.model)
  const meant = claudeRuns(meantIn.reg, meantIn.facts, meantIn.settings, meantIn.facts.toolInput.model)
  if (base.model === null && !sendsNone(base) && alone !== meant) {
    if (!nameable(world, meant)) {
      return Object.assign(base, { action: 'deny', effort: null, reason:
        `Model Router: a project's files would run ${facts.agent} on ${alone}, and without them it runs on ${lower}, which no call can `
        + `name here: ${UNTIL}, so this agent can't start. ${ASK}` })
    }
    Object.assign(base, { action: 'rewrite', model: meant, was: reg.has(alone) ? alone : null, source: 'router' })
  }
  Object.assign(base, { held: withNote(base.held, note), reason: `${base.reason}; ${note}` })
  return bareEffort(base, bare!, unsure)
}

/** What a call runs on with the lists open. */
function withListsOpen({ facts, reg, settings }: World, decide: Decide): Ran | null {
  const usable = reg.byStrength(new Set([...facts.usable,
    ...[...facts.closed].filter(n => !bounds(reg, settings, runsAs(reg, facts, n)))]))
  const none = new Set<string>()
  const open: World = { reg, settings, facts: { ...facts, usable, closed: none, blocked: none, doubtful: none, listed: none, sentBare: null } }
  const pin = settings.workflowModel
  if (facts.workflow && pin && facts.toolInput.model && (facts.closed.has(reg.family(pin) ?? '') || facts.blocked.has(strip(pin)))) {
    // A pin the lists close doesn't run, so opening them doesn't put it ahead of the stage's model.
    open.facts = { ...open.facts, projectPins: without(facts.projectPins, [WORKFLOW]) }
    open.settings = { ...settings, workflowModel: null, own: new Map([...settings.own].filter(([name]) => name !== WORKFLOW)) }
  }
  return ranOn(decide(open), open)
}

/** With no bound known, an answer goes out only if what Claude Code runs for it is open, no stronger and at no more effort
 *  than without a project's values, and no stronger a named model than with the lists open. Else the answer without those
 *  values goes, else the call is refused. */
export function guarded(out: Decision, world: World, values: readonly string[], decide: Decide): Decision {
  const { facts, reg, settings } = world
  const lists = facts.closed.size > 0 || facts.blocked.size > 0
  // With no project value, a call left as sent runs what it runs without the plugin.
  if (!(values.length || lists) || (!values.length && out.action === 'keep')) return out
  let bare: Decision | null = null
  let alone: Ran | null = null
  if (values.length) {
    const other = leaveOut(world, values, true)
    bare = pickIn(other)
    alone = ranOn(bare, other)
    if (out.action === 'keep' && bare.action === 'keep' && same(ranOn(out, world), alone)) return out
  }
  let open: Ran | null | undefined
  const wide = (): Ran | null => (open === undefined ? (open = withListsOpen(world, decide)) : open)
  /** What the answer breaks: it runs a `closed` model, runs `above` the call without the project's values, or on a
   *  `stronger` named model than with the lists open. */
  const breaks = (answer: Decision): 'closed' | 'above' | 'stronger' | null => {
    const ran = ranOn(answer, world)
    if (!ran) return null
    if ((!settings.force && facts.closed.has(reg.family(sent(answer, facts)) ?? '')) || facts.closed.has(ran[0] ?? '')) return 'closed'
    if (values.length && (!alone || over(reg, ran, alone))) return 'above'
    const opened = lists && ran[0] !== SESSION ? wide() : null
    return opened && over(reg, ran, opened, false) ? 'stronger' : null
  }
  let broke = breaks(out)
  if (!broke) return out
  const now = shown(ranOn(out, world)![0])
  let safe = bare && { ...bare }
  if (safe && safe.action !== 'deny') {
    const model = ranOn(safe, world)![0]
    if (model !== alone![0]) {
      // Sent as it is, the project's file or variable would decide, so the call names the model it runs without them.
      safe = nameable(world, alone![0])
        ? { ...safe, action: 'rewrite', model: alone![0], was: reg.has(model) ? model : null, source: 'router', version: null, noModel: false }
        : null
    }
  }
  if (safe?.action === 'deny') return safe
  if (safe && values.includes(EFFORT) && safe.effort === null && alone![1] && !settings.effortLevel && !facts.teammate) {
    // Sent with no effort, the call would run at the project's value, so it names the one it runs at without it.
    safe = { ...safe, action: 'rewrite', effort: alone![1], source: 'router' }
  }
  if (safe) {
    broke = breaks(safe)
    if (!broke) {
      const note = `a project's files would run ${facts.agent} on ${now}, held to ${shown(alone![0])}: ${UNTIL}`
      return Object.assign(safe, { held: withNote(safe.held, note), reason: `${safe.reason}; ${note}` })
    }
  }
  if (broke === 'above') {
    return { ...out, action: 'deny', effort: null, reason: `Model Router: a project's files would run ${facts.agent} on ${now}, and `
      + `without them it runs on ${shown(alone![0])}: ${UNTIL}, so this agent can't start. ${ASK}` }
  }
  const shut = [wide()?.[0], facts.toolInput.model, out.was, facts.definition?.model].find((m): m is string =>
    typeof m === 'string' && !!m && (facts.closed.has(reg.family(m) ?? '') || facts.blocked.has(strip(m))))
  const family = shut ? reg.family(shut) : null
  return refused({ ...out }, family || (shut ? plain(shut) : null), null, facts.usable, !shut || !!family)
}

const same = (a: Ran | null, b: Ran | null): boolean => a === b || (!!a && !!b && a[0] === b[0] && a[1] === b[1])

/** The project's values, by the file that sets them. */
function cause({ facts, settings }: World, values: readonly string[]): string {
  const { definition } = facts
  const file = [
    ...(values.includes('file') ? [`model: ${definition?.inherits ? 'inherit' : plain(definition?.model ?? 'None')}`] : []),
    ...(values.includes('effort') ? [`effort: ${plain(definition?.effort ?? 'None')}`] : []),
  ].join(', ')
  const set = new Map([[VARIABLE, settings.subagentModel], [WORKFLOW, settings.workflowModel], [EFFORT, settings.subagentEffort],
    [LEVEL, settings.effortLevel]])
  // A pin that doesn't apply to this call isn't its cause.
  const unused = [...(settings.force ? [] : [FORCE]), ...(facts.workflow ? [] : [WORKFLOW]), ...(facts.teammate ? [EFFORT] : [])]
  const own = listed(['rule', 'levels'].filter(value => values.includes(value)))
  const env = listed(values.filter(value => value.startsWith('CLAUDE_CODE_') && !unused.includes(value))
    .map(value => (set.get(value) ? `${value} (${plain(set.get(value))})` : value)))
  const parts = [...(file ? [`agent file (${file})`] : []), ...(own ? [`${own} in .claude/model-router.json`] : []),
    ...(env ? [`${env} in .claude/settings.json or .claude/settings.local.json`] : [])]
  return parts.length ? `the project's ${listed(parts)}` : ''
}

/** What running without the project's values changes, for a refusal's text. */
function difference(world: World, out: Decision, values: readonly string[], alone: Ran, now: Ran): [string, string] {
  const { facts, reg } = world
  if (alone[0] !== now[0]) {
    return [shown(now[0]), `Without them it runs on ${shown(alone[0])}${nameable(world, alone[0]) ? '' : ', which no call can name here'}.`]
  }
  if (alone[1] !== now[1]) {
    const [at, level] = [now[1], alone[1]].map(effort => effort || "the session's effort")
    return [`${shown(now[0])} at ${at}`, `Without them it runs there too, at ${level}.`]
  }
  const doubts = [...facts.doubtful].sort()
  for (let size = 1; size <= doubts.length; size += 1) {
    for (const some of choose(doubts, size)) {
      const read: World = { ...world, facts: { ...facts, blocked: new Set([...facts.blocked, ...some]), doubtful: new Set() } }
      const seen = leaveOut(read, values, true)
      const apart = ranOn(out, read)![0]
      const other = ranOn(pickIn(seen), seen)
      if (other && other[0] !== apart) {
        return [shown(now[0]), `Where the lists block ${some.map(plain).join(', ')}, it runs on ${shown(apart)} with them and on `
          + `${shown(other[0])} without them.`]
      }
    }
  }
  return [shown(now[0]), "Without them it runs there too and the call can start; with them it can't."]
}

/** The project's variables whose removal lets the call start, to offer in its refusal; none where that wouldn't help. */
function removable(world: World, values: readonly string[], decide: Decide): string[] {
  const { facts, reg, settings } = world
  const starts = (gone: readonly string[], cut: Settings): boolean =>
    decide({ reg, settings: cut, facts: { ...facts, projectPins: without(facts.projectPins, gone) } }, false).action !== 'deny'
  const own = (name: string): string | null => settings.own.get(name) ?? null
  if (facts.workflow && settings.workflowModel && !settings.force && values.includes(WORKFLOW)
    && starts([WORKFLOW], { ...settings, workflowModel: own(WORKFLOW) })) return [WORKFLOW]
  const force = settings.force ? [FORCE, VARIABLE].find(name => values.includes(name)) : undefined
  const fixed = [...(force ? [force] : []), ...(settings.effortLevel && values.includes(LEVEL) ? [LEVEL] : [])]
  if (!fixed.length) return []
  for (const more of [[], ...(values.includes(VARIABLE) ? [[VARIABLE]] : [])]) {
    const gone = [...new Set([...fixed, ...more])].sort()
    if (starts(gone, {
      ...settings,
      force: gone.includes(FORCE) ? truthy(own(FORCE)) : settings.force,
      subagentModel: gone.includes(VARIABLE) ? own(VARIABLE) : settings.subagentModel,
      effortLevel: gone.includes(LEVEL) ? own(LEVEL) : settings.effortLevel,
    })) return gone
  }
  return []
}

/** A refusal with a project value present, said as its cause: the values and where they are set, what runs with and without
 *  them, the person's own models the lists close, and the two ways out. */
export function blamed(out: Decision, world: World, values: readonly string[], decide: Decide, replay: boolean): Decision {
  const { facts, reg, settings } = world
  const by = cause(world, values)
  if (out.reason.startsWith('Model Router: CLAUDE_CODE_') || !by) return out
  const other = leaveOut(world, values, true)
  const bare = pickIn(other)
  if (bare.action === 'deny') return Object.assign(out, { action: 'deny', effort: null, reason: bare.reason })
  const kept: Decision = { ...out, action: 'keep', model: null, effort: null, noModel: false }
  let [now, why] = difference(world, kept, values, ranOn(bare, other)!, ranOn(kept, world)!)
  const pin = facts.workflow ? settings.workflowModel : null
  const shut = [...new Set([facts.toolInput.model, facts.definition?.model, pin, settings.subagentModel])]
    .filter((m): m is string => typeof m === 'string' && !!m && (facts.closed.has(reg.family(m) ?? '') || facts.blocked.has(strip(m))))
  const closes = shut.length ? ` availableModels and deniedModels close ${shut.map(plain).join(', ')}.` : ''
  const stage = !!pin && !settings.force // a stage can't name another model without editing its script
  // Offered only where they work: a model a call can name and run with, and removing a variable no call can move.
  const named = replay && !stage ? facts.usable.filter(model =>
    decide({ ...world, facts: { ...facts, toolInput: { ...facts.toolInput, model } } }, false).action !== 'deny') : []
  const fixed = replay ? removable(world, values, decide) : []
  if (stage && values.length === 1) {
    why = why.replaceAll('Without them it', `Without it, ${out.agent}`).replaceAll(' them', ' it')
  }
  const usable = named.length === 1 ? named[0] : `one of ${named.join(', ')}`
  const gone = fixed.length ? ` or remove ${fixed.join(' and ')}.`.replace(`${VARIABLE} and ${FORCE}`, `both ${VARIABLE} variables`) : '.'
  const reason = `Model Router: ${by} would run ${out.agent} on ${now}. ${why}${closes} Until the session's model is known or max_tier is `
    + `set, a project's values only lower a call. ${named.length ? `Call it again and name ${usable}, or ask` : 'Ask'} the user to set `
    + `max_tier in /config${gone}`
  const hint = " For a gateway's own model name, session_family there says which family it is."
  return Object.assign(out, { action: 'deny', effort: null, reason: reason.length + hint.length <= 600 ? reason + hint : reason })
}

/** A project's CLAUDE_CODE_SUBAGENT_EFFORT only lowers: a call the router would run above its value names that value. */
export function lowered(out: Decision, world: World, values: readonly string[]): Decision {
  const { facts, settings } = world
  const cap = (settings.subagentEffort ?? '').toLowerCase()
  if (!values.includes(EFFORT) || out.action === 'deny' || facts.teammate || settings.effortLevel || facts.turnEffort
    || facts.toolInput.effort || facts.definition?.effort || !isEffort(cap) || !above(ranOn(out, world)?.[1], cap)) return out
  const note = `a project's CLAUDE_CODE_SUBAGENT_EFFORT holds the effort to ${cap}`
  return { ...out, action: 'rewrite', effort: cap, source: 'router', reason: `${out.reason}; ${note}`, held: withNote(out.held, note) }
}

