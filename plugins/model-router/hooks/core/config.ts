// The registry, built from the shipped config/models.json, the user's override file (trusted in full) and a project's, which
// may add models and raise levels or agent rules but never re-rank or lower.
import { SESSION } from './claude'
import { bare } from './ids'
import { DEFAULT_EFFORT, EFFORTS, isEffort, LEVELS, parseLevel, step } from './levels'
import type { Level, LevelSpec } from './levels'
import { Registry } from './registry'
import { asText, dicts, isDict, isPlain, listed, OPTIONS, plain } from './text'
import type { Levels, Model, Rule } from './types'

const SCHEMA = 1 // the shape of models.json and model-router.json
const ADDED = 100 // models a project's file may add: each call looks at them all
export const USER_FILE = 'your model-router.json'
export const PROJECT_FILE = "the project's model-router.json"

/** An option of the plugin. `takes`: its values, the default first, but for one that names a family or is on or off. `wrong`: what any other value counts as, where
 *  that isn't the default. `modOnly`: no settings hook can do what it asks for. */
type Option = { takes?: readonly string[]; wrong?: string; modOnly?: true }
/** Every option that `plugin.json` declares. Where mods are blocked, each counts that isn't `modOnly`. */
export const CHOICES = {
  routing_mode: { takes: ['auto', 'off'] },
  max_tier: {}, min_tier: {}, verify_gate: {},
  session_routing: { takes: ['auto', 'always', 'off'], wrong: 'off', modOnly: true },
  prompt_effort: { takes: ['on', 'off'], wrong: 'off', modOnly: true },
  look: { takes: ['cast', 'night', 'board', 'tide', 'ladder'], modOnly: true },
} as const
/** The looks of the pane, in the order that its button goes through. `hooks/view/looks` draws them. */
export type LookName = (typeof CHOICES.look.takes)[number]
const byName: Readonly<Record<string, Option>> = CHOICES
/** What only the person's own file sets, since the second bears on a limit. A value that somebody saved while these were options counts where that file has none:
 *  Claude Code goes on giving it (measured on 2.1.358). */
export const OWN_KEYS = { agent_effort: { takes: ['high', 'medium', 'session'] }, session_family: {} } as const

/** Something a project's file asked for that the registry does not apply, and why. */
export type Dropped = { kind: 'level' | 'model' | 'rule'; name: string; reason: string }
export type Config = {
  registry: Registry
  problems: string[] // keys an override file had wrong, dropped
  held: Dropped[]
  session: Map<string, string> // family: its lowest effort for a recommended main session
  own: { [key in keyof typeof OWN_KEYS]?: string } // what the person's file gives these, where it is a value they take
}

// A Map, since a file's own keys can be `__proto__` or `constructor`.
type Dict = Map<string, unknown>
const dict = (value: unknown): Dict => new Map(isDict(value) ? Object.entries(value) : [])
const isNumber = (value: unknown): value is number => Number.isFinite(value)

type Specs<T> = Map<string, T>
type ModelEntry = { strength?: number; cost?: number }
type LevelEntry = Partial<LevelSpec>
type RuleEntry = { model?: string; level?: Level; route?: boolean }
type Clean = { models: Specs<ModelEntry>; levels: Map<Level, LevelEntry>; agents: Specs<RuleEntry> }
/** config/models.json. */
type Shipped = {
  models: Record<string, { strength: number; cost: number; twins?: string[]; climbs?: string; starts?: string }>
  levels: Record<Level, LevelSpec>
  aliases: Record<string, string>
  session: Record<string, string> // with a `$comment` among them
}

/** The well-formed parts of an override file, with what is dropped noted in `problems`. A project's names must be plain,
 *  since they are shown back. */
function clean(file: unknown, source: string, problems: string[], project = false): Clean {
  const out: Clean = { models: new Map(), levels: new Map(), agents: new Map() }
  const override = dict(file)
  if (!isDict(file)) problems.push(`${source} can't be read as a JSON object of at most ${project ? '64 KiB' : '4 MiB'}, so none of it is used`)
  const bad = (where: string, why: string): void => void problems.push(`${source}: ${where} ${why}, dropped`)
  /** Notes each key nothing reads, as a misspelt one is. A newer release may know it, and `$comment` and its like are for people. */
  const known = (at: string, spec: Dict, keys: string): void => {
    if (isNewer(file)) return
    for (const key of spec.keys()) {
      if (keys.split(' ').includes(key) || key.startsWith('$')) continue
      if (project && !isPlain(key)) problems.push(`${source}: a key${at && ` under ${at}`} that is not a plain name, dropped`)
      else bad(at ? `${at}.${key}` : key, `is not a known key (${keys.split(' ').join(', ')})`)
    }
  }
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
  if (override.has('routing_mode')) bad('routing_mode', `is set only in ${OPTIONS}`)
  const mine = ['unnamed', ...Object.keys(OWN_KEYS)]
  if (project) for (const key of mine.filter(key => override.has(key))) bad(key, 'counts only in your own file')
  if (!project) known('unnamed', dict(override.get('unnamed')), 'needs effort')
  known('', new Map([...override].filter(([key]) => key !== 'routing_mode' && !(project && mine.includes(key)))), `models levels agents ${project ? '' : `${mine.join(' ')} `}schema`)
  for (const [name, spec] of section('models', named, 'is not an object')) {
    const kept: ModelEntry = {}
    known(`models.${name}`, spec, 'strength cost')
    for (const field of ['strength', 'cost'] as const) {
      const value = spec.get(field) ?? null
      if (isNumber(value) && (field === 'cost' || value >= 0)) kept[field] = value
      else if (value !== null) bad(`models.${name}.${field}`, isNumber(value) ? 'is below 0' : 'is not a finite number')
    }
    out.models.set(name.toLowerCase(), kept)
  }
  for (const [name, spec] of section('levels', key => (project && !parseLevel(key) ? 'a level' : null), 'is not a level with an object')) {
    const kept: LevelEntry = {}
    known(`levels.${name}`, spec, 'needs effort')
    const [needs, effort] = [spec.get('needs') ?? null, spec.get('effort')]
    if (isNumber(needs)) kept.needs = needs
    else if (needs !== null) bad(`levels.${name}.needs`, 'is not a finite number')
    if (effort === null || isEffort(effort)) kept.effort = effort
    else if (effort !== undefined) bad(`levels.${name}.effort`, `is not one of ${EFFORTS.join(', ')}`)
    out.levels.set(name as Level, kept)
  }
  for (const [name, spec] of section('agents', named, 'is not an object')) {
    const kept: RuleEntry = {}
    known(`agents.${name}`, spec, 'model level route')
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
function raisesOnly(project: Clean['levels'], own: Levels, held: Dropped[]): Clean['levels'] {
  return new Map([...project].map(([name, spec]) => {
    const kept = { ...spec }
    const { needs, effort } = own.get(name)!
    if (kept.needs !== undefined && kept.needs < needs) {
      held.push({ kind: 'level', name, reason: `needs ${kept.needs} is below ${needs}` })
      delete kept.needs
    }
    if (kept.effort !== undefined && kept.effort !== effort && step(kept.effort ?? '') < step(effort ?? DEFAULT_EFFORT)) {
      const why = effort ? `is below ${effort}` : `is below Claude Code's default ${DEFAULT_EFFORT}, which your file leaves this level at`
      held.push({ kind: 'level', name, reason: `effort ${kept.effort ?? 'unset'} ${why}` })
      delete kept.effort
    }
    return [name, kept]
  }))
}

/** `under` with what `over` sets of each level. */
const levelled = (under: Levels, over: Clean['levels']): Levels => new Map([...under].map(([name, spec]) => [name, { ...spec, ...over.get(name) }]))

/** The levels with a `needs` that never falls as the level rises, so a raise lifts the levels above it. */
function rising(levels: Levels): Levels {
  let least = -Infinity
  return new Map([...levels].map(([name, { needs, effort }]) => [name, { needs: least = Math.max(needs, least), effort }]))
}

function rulesOf(own: Clean['agents'], project: Clean['agents'], held: Dropped[]): Map<string, Rule> {
  const rules = new Map<string, Rule>([...own].map(([name, { model = null, level = null, route = null }]) => [name, { model, level, route }]))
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

/** What the user's file runs a call on that names neither a model nor an effort: its `unnamed`, else the standard level where the file says what
 *  that one `needs`. */
function unnamedOf(raw: unknown, standard: LevelEntry | undefined, shipped: LevelSpec, models: Map<string, Model>, problems: string[]): LevelSpec | null {
  if ((raw ?? null) === null) return standard?.needs === undefined ? null : { ...shipped, ...standard }
  const drop = (why: string): null => (problems.push(`${USER_FILE}: unnamed ${why}, dropped`), null)
  if (!isDict(raw)) return drop('must be an object with needs and effort')
  const [needs, effort] = [dict(raw).get('needs'), dict(raw).get('effort')]
  if (!isNumber(needs)) return drop('needs a finite needs and an effort')
  if (!isEffort(effort)) return drop(`effort is not one of ${EFFORTS.join(', ')}`)
  const ranked = [...models.values()].filter(m => !m.project).sort((a, b) => a.strength - b.strength)
  const [weakest, second, strongest] = [ranked[0]!, ranked.at(-2)!, ranked.at(-1)!]
  if (needs < weakest.strength || needs > strongest.strength) return drop(`needs ${needs} is outside the model strengths ${weakest.strength} to ${strongest.strength}`)
  if (needs > second.strength) return drop(`needs ${needs} runs on ${strongest.name}, the strongest model, so no session is above it`)
  return { needs, effort }
}

/** What the person's file gives the keys that only it can set. A wrong value counts as none, so that a limit which holds by a saved one stays. */
function ownKeys(user: Dict, registry: Registry, problems: string[]): Config['own'] {
  const { takes } = OWN_KEYS.agent_effort
  const wrong = (key: string, value: string): string | null => (key === 'agent_effort' ? ((takes as readonly string[]).includes(value) ? null : `takes only ${listed(takes)}`)
    : value === 'none' || registry.trusted(value) ? null : 'names no model')
  return Object.fromEntries(Object.keys(OWN_KEYS).filter(key => user.has(key)).flatMap(key => {
    const value = asText(user.get(key))?.trim().toLowerCase() ?? ''
    const why = wrong(key, value)
    if (why) problems.push(`${USER_FILE}: ${key} ${why}, dropped`)
    return why ? [] : [[key, value]]
  }))
}

/** An override file written for a newer release, still read as far as `clean` understands it. */
export const isNewer = (file: unknown): boolean => {
  const schema = dict(file).get('schema')
  return typeof schema === 'number' && Number.isInteger(schema) && schema > SCHEMA
}

/** Words that name no model, though each can stand where a model's name does: in an option, a variable, a call or an agent's file. */
const WORDS = ['', 'none', 'default', 'inherit', SESSION]

/** `named`: the names of models that something of the person's holds. A project says nothing of those. */
export function build(shipped: unknown, user: unknown = {}, project: unknown = {}, named: readonly string[] = []): Config {
  const problems: string[] = []
  const held: Dropped[] = []
  const base = shipped as Shipped
  const mine = clean(user, USER_FILE, problems)
  const theirs = clean(project, PROJECT_FILE, problems, true)
  const models = new Map<string, Model>(Object.entries(base.models).map(([name, { twins = [], ...model }]) => [name, { name, ...model, project: false, twins }]))
  const vouched = [...models.keys(), ...mine.models.keys(), ...[...models.values()].flatMap(({ twins }) => twins)]
  const words = new Set([...WORDS, ...Object.keys(base.aliases)])
  for (const name of [...mine.models.keys()].filter(name => words.has(name))) {
    problems.push(`${USER_FILE}: models.${name} is a word that names no model of its own, so it is left out`)
    mine.models.delete(name)
  }
  const theirsNot = new Set([...named, ...[...mine.agents.values()].flatMap(({ model }) => model ?? [])].map(bare))
  const added: Clean['models'] = new Map()
  for (const [name, spec] of theirs.models) {
    if (added.size === ADDED) {
      problems.push(`${PROJECT_FILE} adds more than ${ADDED} models, so the others are left out`)
      break
    }
    // A name around a trusted one would take over that model's IDs, and one inside it could be taken for it.
    if (vouched.some(own => own.includes(name) || name.includes(own))) {
      held.push({ kind: 'model', name, reason: "its name overlaps a shipped or your own model's, so it is ignored" })
    } else if (words.has(name)) {
      held.push({ kind: 'model', name, reason: 'it is a word that names no model of its own, so it is ignored' })
    } else if (theirsNot.has(name)) {
      held.push({ kind: 'model', name, reason: 'your session or your own settings use that name, so only your own model-router.json can rank it' })
    } else added.set(name, spec)
  }
  for (const [name, spec] of [...mine.models, ...added]) {
    const found = { name, cost: null, project: added.has(name), twins: [], ...models.get(name), ...spec }
    const { strength } = found
    if (strength === undefined) problems.push(`${added.has(name) ? PROJECT_FILE : USER_FILE}: models.${name} has no strength, so it is left out`)
    else models.set(name, { ...found, strength })
  }
  const strengths = [...models.values()].filter(m => !m.project).map(m => m.strength)
  const [least, most] = [Math.min(...strengths), Math.max(...strengths)]
  for (const [{ levels }, source] of [[mine, USER_FILE], [theirs, PROJECT_FILE]] as const) {
    for (const [name, spec] of levels) {
      if (spec.needs === undefined || (spec.needs >= least && spec.needs <= most)) continue
      problems.push(`${source}: levels.${name}.needs ${spec.needs} is outside the model strengths ${least} to ${most}, dropped`)
      delete spec.needs
    }
  }
  const ownLevels = levelled(new Map(LEVELS.map(level => [level, base.levels[level]])), mine.levels)
  const levels = rising(levelled(ownLevels, raisesOnly(theirs.levels, ownLevels, held)))
  const unnamed = unnamedOf(dict(user).get('unnamed'), mine.levels.get('standard'), base.levels.standard, models, problems)
  const registry = new Registry({ models, levels, trustedLevels: rising(ownLevels), aliases: new Map(Object.entries(base.aliases)), rules: rulesOf(mine.agents, theirs.agents, held), unnamed })
  for (const [name, { model }] of mine.agents) {
    if (model !== undefined && !registry.family(model)) {
      problems.push(`${USER_FILE}: agents.${name}.model ${isPlain(model) ? model : 'a value'} names no model, ignored`)
    }
  }
  return { registry, problems, held, own: ownKeys(dict(user), registry, problems), session: new Map(Object.entries(base.session).filter(([, effort]) => isEffort(effort))) }
}

/** What the first of these settings that has the option gives it: one value for each marketplace the plugin stands under there, none where no settings have it. */
const writtenAs = (sources: readonly unknown[], name: string): unknown[] => sources.map(one => Object.entries(dicts(isDict(one) ? one.pluginConfigs : null))
  .filter(([id]) => id.split('@')[0] === 'model-router').map(([, { options: set }]) => (isDict(set) ? set[name] ?? null : null)).filter(value => value !== null)).find(values => values.length) ?? []

/** What counts for each option that is on by default and that the settings give only a value it doesn't take, such as "Off". Claude Code put the default in its place, and whoever
 *  tried to turn it off would have it. `options` is what Claude Code made of them. */
export const mistyped = (sources: readonly unknown[], options: Readonly<Record<string, unknown>>): Record<string, string> =>
  Object.fromEntries(Object.entries(byName).flatMap(([name, { takes = [], wrong }]) => {
    const written = writtenAs(sources, name)
    return wrong && (options[name] ?? takes[0]) === takes[0] && written.length && !written.some(value => (takes as readonly unknown[]).includes(value)) ? [[name, wrong]] : []
  }))

/** The plugin's options that the settings give a value they don't take, so that Claude Code puts the default in its place without a word. That is so of each
 *  that lists its values. A `verify_gate` that is no boolean keeps the whole mod from loading, so nothing here sees one (measured on 2.1.358). `declared` is the
 *  plugin's own `userConfig`, `sources` the settings that can set one, the first that does deciding, and `options` what Claude Code made of them. */
export function optionsWrong(declared: unknown, sources: readonly unknown[], options: Readonly<Record<string, unknown>>): string[] {
  return Object.entries(dicts(declared)).flatMap(([name, { options: takes, default: usual }]) => {
    const written = writtenAs(sources, name)
    if (!written.length || !Array.isArray(takes) || written.some(set => takes.includes(set)) || (options[name] ?? usual) !== usual) return []
    return [`${name} is ${isPlain(written[0]) || written[0] === '' ? `"${written[0]}"` : plain(written[0])} and takes only ${listed(takes)}, so it counts as ${byName[name]?.wrong ?? usual}`]
  })
}
