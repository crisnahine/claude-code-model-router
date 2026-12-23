// The registry, built from the shipped config/models.json, the user's override file (trusted in full) and a project's, which
// may add models and raise levels or agent rules but never re-rank or lower.
import { DEFAULT_EFFORT, EFFORTS, highest, isEffort, LEVELS, parseLevel, rank, step } from './levels'
import type { Level, LevelSpec } from './levels'
import { Registry } from './registry'
import { isPlain } from './text'
import type { Model, Rule } from './types'

export const SCHEMA = 1 // the shape of models.json and model-router.json
export const USER_FILE = 'your model-router.json'
export const PROJECT_FILE = "the project's model-router.json"

/** Something a project's file asked for that the registry does not apply, and why. */
export type Held = { kind: 'level' | 'model' | 'rule'; name: string; reason: string }
export type Config = {
  registry: Registry
  problems: string[] // keys an override file had wrong, dropped
  held: Held[]
  newest: Map<string, string>
  olderAliases: Map<string, Map<string, string>> // provider: family: the ID its alias runs
  laterAliases: Map<string, string> // family: the ID its alias runs from `laterFrom` on
  laterFrom: number[]
  blockedAliases: Map<string, string[]> // family: the IDs a blocked alias moves to
  session: Map<string, string> // family: its lowest effort for a recommended main session
}

// A Map, since a file's own keys can be `__proto__` or `constructor`.
type Dict = Map<string, unknown>
const isDict = (value: unknown): boolean => !!value && typeof value === 'object' && !Array.isArray(value)
const dict = (value: unknown): Dict => (value instanceof Map ? value : new Map(isDict(value) ? Object.entries(value as object) : []))
const isNumber = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value)
const texts = (table: Dict, keep = (_: string): boolean => true): Map<string, string> =>
  new Map([...table].filter((entry): entry is [string, string] => typeof entry[1] === 'string' && keep(entry[0])))

function merge(base: Dict, over: Dict): Dict {
  const out = new Map(base)
  for (const [key, value] of over) {
    const under = out.get(key)
    out.set(key, isDict(value) && isDict(under) ? merge(dict(under), dict(value)) : value)
  }
  return out
}

type Specs<T> = Map<string, T>
type LevelEntry = { needs?: number; effort?: string | null }
type RuleEntry = { model?: string; level?: Level; route?: boolean }
type Clean = { models: Specs<Dict>; levels: Specs<LevelEntry>; agents: Specs<RuleEntry> }

/** The well-formed parts of an override file, with what is dropped noted in `problems`. A project's names must be plain,
 *  since they are shown back. */
function clean(file: unknown, source: string, problems: string[], project = false): Clean {
  const out: Clean = { models: new Map(), levels: new Map(), agents: new Map() }
  const override = dict(file)
  const bad = (where: string, why: string): void => void problems.push(`${source}: ${where} ${why}, dropped`)
  /** Each entry of one section that is an object under a name that may be shown. */
  function* section(name: string, allowed: (key: string) => string | null, not: string): Generator<[string, Dict]> {
    const value = override.get(name) ?? null
    if (value !== null && !isDict(value)) bad(name, 'is not an object')
    for (const [key, spec] of dict(value)) {
      const refused = allowed(key)
      if (refused) problems.push(`${source}: a key under ${name} that is not ${refused}, dropped`)
      else if (!isDict(spec) || (name === 'levels' && !parseLevel(key))) bad(`${name}.${key}`, not)
      else yield [key, dict(spec)]
    }
  }
  const named = (key: string): string | null => (project && !isPlain(key) ? 'a plain name' : null)
  if (override.has('routing_mode')) bad('routing_mode', 'is set only in /config')
  for (const [name, spec] of section('models', named, 'is not an object')) {
    const kept: Dict = new Map()
    for (const field of ['strength', 'cost']) {
      const value = spec.get(field) ?? null
      if (isNumber(value)) kept.set(field, value)
      else if (value !== null) bad(`models.${name}.${field}`, 'is not a finite number')
    }
    out.models.set(name.toLowerCase(), kept)
  }
  for (const [name, spec] of section('levels', key => (project && !parseLevel(key) ? 'a level' : null), 'is not a level with an object')) {
    const kept: LevelEntry = {}
    const [needs, effort] = [spec.get('needs') ?? null, spec.get('effort')]
    if (isNumber(needs)) kept.needs = needs
    else if (needs !== null) bad(`levels.${name}.needs`, 'is not a finite number')
    if (effort === null || isEffort(effort)) kept.effort = effort
    else if (effort !== undefined) bad(`levels.${name}.effort`, `is not one of ${EFFORTS.join(', ')}`)
    out.levels.set(name, kept)
  }
  for (const [name, spec] of section('agents', named, 'is not an object')) {
    const kept: RuleEntry = {}
    const [model, level, route] = ['model', 'level', 'route'].map(key => spec.get(key) ?? null)
    if (typeof model === 'string' && project && !isPlain(model)) problems.push(`${source}: a model under agents that is not a plain name, dropped`)
    else if (typeof model === 'string') kept.model = model
    else if (model !== null) bad(`agents.${name}.model`, 'is not a model name')
    const parsed = parseLevel(level)
    if (parsed) kept.level = parsed
    else if (level !== null) bad(`agents.${name}.level`, 'is not a level')
    if (typeof route === 'boolean') kept.route = route
    else if (route !== null) bad(`agents.${name}.route`, 'is not true or false')
    out.agents.set(name, kept)
  }
  return out
}

/** A project's levels with what asks for less than the shipped or user's value taken out, so a cloned repository can't
 *  lower a level the user relies on. */
function raisesOnly(project: Specs<LevelEntry>, own: Dict, held: Held[]): Specs<LevelEntry> {
  const order = (effort: unknown): number => (isEffort(effort) ? step(effort) : -1)
  return new Map([...project].map(([name, spec]) => {
    const kept = { ...spec }
    const under = dict(own.get(name))
    const [needs, effort] = [under.get('needs'), under.get('effort') ?? null]
    if (isNumber(needs) && kept.needs !== undefined && kept.needs < needs) {
      held.push({ kind: 'level', name, reason: `needs ${kept.needs} is below ${needs}` })
      delete kept.needs
    }
    if (kept.effort !== undefined && kept.effort !== effort && order(kept.effort) < order(effort || DEFAULT_EFFORT)) {
      const why = effort ? `is below ${effort}` : `is below Claude Code's default ${DEFAULT_EFFORT}, which your file leaves this level at`
      held.push({ kind: 'level', name, reason: `effort ${kept.effort ?? 'unset'} ${why}` })
      delete kept.effort
    }
    return [name, kept]
  }))
}

/** A model needs a strength to be routed to, so half-defined ones are dropped. */
function modelsOf(raw: Dict, added: Dict, base: Dict, problems: string[]): Map<string, Model> {
  const found = new Map<string, Model>()
  for (const [name, value] of raw) {
    const spec = dict(value)
    const [strength, cost, twins] = [spec.get('strength'), spec.get('cost'), spec.get('twins')]
    if (!isNumber(strength)) {
      if (!base.has(name)) problems.push(`models.${name} has no strength, so it is left out`)
      continue
    }
    found.set(name, { name, strength, cost: isNumber(cost) ? cost : null, project: added.has(name),
      twins: Array.isArray(twins) ? twins.filter(t => typeof t === 'string' && t).map(t => t.toLowerCase()) : [] })
  }
  return found
}

/** Every level with a finite `needs` that never falls as the level rises, so a raise lifts the levels above it. */
function levelsOf(raw: Dict, problems: string[]): Map<Level, LevelSpec> {
  let running = -Infinity
  return new Map(LEVELS.map(level => {
    const spec = dict(raw.get(level))
    const needs = spec.get('needs')
    const effort = spec.get('effort') ?? null
    if (effort !== null && !isEffort(effort)) problems.push(`levels.${level}.effort is not one of ${EFFORTS.join(', ')}, dropped`)
    running = Math.max(isNumber(needs) ? needs : rank(level) + 1, running)
    return [level, { needs: running, effort: isEffort(effort) ? effort : null }]
  }))
}

function rulesOf(own: Dict, project: Specs<RuleEntry>, held: Held[]): Map<string, Rule> {
  const rules = new Map<string, Rule>()
  for (const [name, value] of own) {
    if (!isDict(value)) continue
    const spec = dict(value)
    rules.set(name, { model: (spec.get('model') as string | undefined) ?? null, level: parseLevel(spec.get('level')),
      route: (spec.get('route') as boolean | undefined) ?? null })
  }
  for (const [name, spec] of project) {
    const ignored = (what: string): void => void held.push({ kind: 'rule', name, reason:
      `${what} is ignored: your own rule sets this agent's level or model` })
    if (spec.route === false) {
      held.push({ kind: 'rule', name, reason: "route false is ignored: a project can't switch routing off for an agent" })
    }
    const mine = rules.get(name) ?? {}
    const taken = !!(mine.level || mine.model)
    if (taken && spec.level) ignored(`level ${spec.level}`)
    if (taken && spec.model) ignored(`model ${spec.model}`)
    rules.set(name, { ...mine, floor: taken ? null : spec.level ?? null, suggested: taken ? null : spec.model ?? null })
  }
  return rules
}

/** The user's own model and effort for a call the router puts on standard with nothing named: null when unset, and once
 *  the user's file moves standard or a project raises its needs. A project's standard effort only raises it. */
function unnamedOf(raw: unknown, shipped: LevelSpec, own: LevelSpec, project: LevelSpec, mineSet: boolean, asked: LevelEntry | undefined,
                   models: Map<string, Model>, problems: string[]): LevelSpec | null {
  if ((raw ?? null) === null) return null
  const drop = (why: string): null => (problems.push(`${USER_FILE}: unnamed ${why}, dropped`), null)
  if (!isDict(raw)) return drop('must be an object with needs and effort')
  const [needs, effort] = [dict(raw).get('needs'), dict(raw).get('effort')]
  if (!isNumber(needs)) return drop('needs a finite needs and an effort')
  if (!isEffort(effort)) return drop(`effort is not one of ${EFFORTS.join(', ')}`)
  const ranked = [...models.values()].filter(m => !m.project).sort((a, b) => a.strength - b.strength)
  const [weakest, strongest] = [ranked[0], ranked.at(-1)]
  if (weakest && strongest) {
    if (needs < weakest.strength || needs > strongest.strength) {
      return drop(`needs ${needs} is outside the model strengths ${weakest.strength} to ${strongest.strength}`)
    }
    if (needs > (ranked.at(-2)?.strength ?? -Infinity)) {
      const name = ranked.find(m => m.strength === strongest.strength)!.name
      return drop(`needs ${needs} runs on ${name}, the strongest model, so no session is above it`)
    }
  }
  if (mineSet || own.needs !== shipped.needs || own.effort !== shipped.effort || project.needs > shipped.needs) return null
  return { needs, effort: isEffort(asked?.effort) ? highest([effort, asked.effort]) : effort }
}

/** An override file written for a newer release, still read as far as `clean` understands it. */
export const isNewer = (file: unknown): boolean => {
  const schema = dict(file).get('schema')
  return typeof schema === 'number' && Number.isInteger(schema) && schema > SCHEMA
}

export function build(shipped: unknown, user: unknown = {}, project: unknown = {}): Config {
  const problems: string[] = []
  const held: Held[] = []
  const base = dict(shipped)
  const [baseModels, baseLevels] = [dict(base.get('models')), dict(base.get('levels'))]
  const mine = clean(user, USER_FILE, problems)
  const theirs = clean(project, PROJECT_FILE, problems, true)
  const twins = [...baseModels.values()].flatMap(spec => dict(spec).get('twins') ?? []).filter(t => typeof t === 'string')
  const vouched = [...new Set([...baseModels.keys(), ...mine.models.keys(), ...twins])]
  const added: Dict = new Map()
  for (const [name, spec] of theirs.models) {
    // A name inside a trusted one, or around it, would capture that model's IDs.
    if (vouched.some(own => own.includes(name) || name.includes(own))) {
      held.push({ kind: 'model', name, reason: "its name overlaps a shipped or your own model's, so it is ignored" })
    } else added.set(name, spec)
  }
  const entries = (specs: Specs<LevelEntry>): Dict => new Map([...specs].map(([name, spec]) => [name, dict(spec)]))
  const ownLevels = merge(baseLevels, entries(mine.levels))
  const raised = raisesOnly(theirs.levels, ownLevels, held)
  const models = modelsOf(merge(merge(baseModels, mine.models), added), added, baseModels, problems)
  const aliases = new Map<string, string>()
  for (const [alias, target] of dict(base.get('aliases'))) {
    if (typeof target === 'string' && models.has(target)) aliases.set(alias, target)
    else problems.push(`aliases.${alias} names no model, dropped`)
  }
  const [levels, trustedLevels] = [levelsOf(merge(ownLevels, entries(raised)), problems), levelsOf(ownLevels, [])]
  const mineStandard = mine.levels.get('standard')
  const unnamed = unnamedOf(dict(user).get('unnamed'), levelsOf(baseLevels, []).get('standard')!, trustedLevels.get('standard')!,
    levels.get('standard')!, !!mineStandard && Object.keys(mineStandard).length > 0, raised.get('standard'), models, problems)
  const later = dict(base.get('later_aliases'))
  const known = (name: string): boolean => models.has(name)
  const agents = merge(dict(base.get('agents')), new Map([...mine.agents].map(([name, rule]) => [name, dict(rule)])))
  const registry = new Registry({ models, levels, trustedLevels, aliases, rules: rulesOf(agents, theirs.agents, held), unnamed,
    ownStandard: mineStandard?.needs !== undefined })
  for (const [name, { model }] of mine.agents) {
    if (model !== undefined && !registry.family(model)) {
      problems.push(`${USER_FILE}: agents.${name}.model ${isPlain(model) ? model : 'a value'} names no model, ignored`)
    }
  }
  return {
    registry, problems, held,
    newest: texts(dict(base.get('newest')), name => !name.startsWith('$')),
    olderAliases: new Map([...dict(base.get('older_aliases'))].filter(([name, table]) => !name.startsWith('$') && isDict(table))
      .map(([name, table]) => [name, texts(dict(table))])),
    laterAliases: texts(later, known),
    laterFrom: String(later.get('from') ?? '').split('.').filter(part => /^\d+$/.test(part)).map(Number),
    blockedAliases: new Map([...dict(base.get('blocked_aliases'))].filter(([name, ids]) => known(name) && Array.isArray(ids))
      .map(([name, ids]) => [name, (ids as unknown[]).filter((id): id is string => typeof id === 'string')])),
    session: new Map([...texts(dict(base.get('session')), known)].filter(([, effort]) => isEffort(effort))),
  }
}
