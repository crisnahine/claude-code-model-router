// What this machine and session run: the user's options, which models are usable, and which model each name really runs.
import type { Config } from './config'
import { bare, compare, familyIn, fullId, older, version } from './ids'
import { Lists, overridesOf } from './lists'
import type { Layers, Source } from './lists'
import type { Registry } from './registry'
import { strip, truthy } from './text'
import type { Settings } from './types'

const UNKNOWN = 'unknown' // several providers on at once: only aliases are sent, and none counts as moving
export const ALIAS_ONLY: readonly string[] = ['mantle', 'gateway'] // no page says which full IDs these serve, so none is sent
const PROVIDERS = ['bedrock', 'vertex', 'foundry', 'anthropic_aws', 'anthropic_google_cloud', 'mantle']
const REGIONAL = ['eu', 'apac', 'jp', 'au'] // the Bedrock prefixes under which an alias can keep an older model
const REGION = /^[a-z]+(-[a-z]+)+-\d+$/
const THEIRS: readonly Source[] = ['project', 'local']

/** Bedrock and Foundry win over Claude Platform on AWS, and Claude Models on Google Cloud over Agent Platform. Beside Bedrock,
 *  Mantle takes only IDs in its own form, so the aliases are Bedrock's. Any other mix is UNKNOWN; null is the Anthropic API. */
export function providerOf(env: ReadonlyMap<string, string>, gateway = false): string | null {
  const on = new Set(PROVIDERS.filter(name => truthy(env.get(`CLAUDE_CODE_USE_${name.toUpperCase()}`))))
  if (!on.size) return gateway ? 'gateway' : null
  if (on.has('bedrock') || on.has('foundry')) on.delete('anthropic_aws')
  if (on.has('anthropic_google_cloud')) on.delete('vertex')
  if (on.size === 2 && on.has('bedrock')) on.delete('mantle')
  return on.size === 1 ? [...on][0]! : UNKNOWN
}

/** What the user set in /config, `off` or `auto` from this session's switch first. */
export type Options = Settings & { savedMode: string; delegation: string; sessionCheck: string; sessionFamily: string | null
  verifyGate: boolean; agentTeams: boolean; floorIgnored: string | null }

const chosen = (options: Readonly<Record<string, unknown>>, name: string): string | null => strip(String(options[name] ?? '')).toLowerCase() || null

/** The options that take no model, which need nothing read to be known. `switched` is this session's own routing switch. */
export function switchesOf(options: Readonly<Record<string, unknown>>, switched: string | null = null):
  Pick<Options, 'mode' | 'savedMode' | 'delegation' | 'sessionCheck' | 'verifyGate'> {
  const mode = (value: string | null): string | null => (value === 'auto' || value === 'off' ? value : null)
  const savedMode = mode(chosen(options, 'routing_mode')) ?? 'auto'
  const delegation = chosen(options, 'delegation')
  return {
    mode: mode(switched) ?? savedMode, savedMode, delegation: delegation === 'on' || delegation === 'off' ? delegation : 'strict',
    sessionCheck: chosen(options, 'session_check') === 'off' ? 'off' : 'ask',
    verifyGate: !['false', '0', 'no', 'off'].includes(chosen(options, 'verify_gate') ?? ''),
  }
}

export function optionsOf(reg: Registry, options: Readonly<Record<string, unknown>>, env: ReadonlyMap<string, string>,
                          own: ReadonlyMap<string, string>, provider: string | null, switched: string | null = null): Options {
  const model = (name: string): string | null => (reg.has(chosen(options, name)) ? chosen(options, name) : null)
  const cap = model('max_tier')
  // The weakest model is no floor, and a cap weaker than the floor wins.
  const weakest = reg.weakest(reg.names.filter(n => reg.trusted(n)))
  const floor = reg.strength(model('min_tier')) > reg.strength(weakest) ? model('min_tier') : null
  const held = !!cap && !!floor && reg.stronger(floor, cap)
  return {
    ...switchesOf(options, switched), cap, floor: held ? null : floor, floorIgnored: held ? floor : null, sessionFamily: model('session_family'),
    subagentModel: env.get('CLAUDE_CODE_SUBAGENT_MODEL') || null, force: truthy(env.get('CLAUDE_CODE_SUBAGENT_MODEL_FORCE')),
    subagentEffort: env.get('CLAUDE_CODE_SUBAGENT_EFFORT') || null,
    workflowModel: env.get('CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL') || null, effortLevel: env.get('CLAUDE_CODE_EFFORT_LEVEL') || null,
    agentTeams: truthy(env.get('CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS')), own, provider,
  }
}

/** What earlier runs showed: which models failed, and what an alias ran. */
export type Health = {
  healthy(name: string): boolean
  ranOlder(name: string): boolean | null // whether the alias last ran an older model than it can; null with no run to tell
  ranBehind(name: string): boolean // whether a run on it lately was on a version older than the newest
}

export type SetupInput = {
  config: Config
  options: Options
  layers: Layers
  read: boolean // every settings source was read, so a list that is not in `layers` is not set
  pins: ReadonlyMap<string, string> // family: its ANTHROPIC_DEFAULT_<FAMILY>_MODEL
  ownPins: ReadonlyMap<string, string> // the same without what a project's settings set
  declared: ReadonlyMap<string, string> // a model name the user's own settings point a family at, and that family
  region: { prefix: string; names: readonly string[]; profile: string } // the Bedrock prefix, and the AWS regions set
  claudeCode: readonly number[] // its version, empty when unknown
  parent: string | null // the model of the conversation the call comes from
  nested: boolean // that conversation is a subagent's
  sessionModel: string | null
  health: Health
}

const lazy = <T>(make: () => T): (() => T) => {
  let kept: { value: T } | undefined
  return () => (kept ??= { value: make() }).value
}
const past = (reg: Registry, a: string, b: string | null): boolean => !!b && reg.stronger(a, b)

export class Setup {
  readonly input: SetupInput
  readonly reg: Registry
  readonly lists: Lists
  readonly near: string
  private readonly provider: string | null

  constructor(input: SetupInput) {
    this.input = input
    this.reg = input.config.registry
    this.provider = input.options.provider
    this.lists = new Lists(input.config, input.layers, this.provider, input.pins)
    this.near = input.parent ?? ''
  }

  private table(): ReadonlyMap<string, string> {
    return this.input.config.olderAliases.get(this.provider ?? '') ?? new Map()
  }

  private pin(name: string): string {
    return this.input.pins.get(name) ?? ''
  }

  private newest(name: string): string | undefined {
    return this.input.config.newest.get(name)
  }

  /** A Claude Code known to be from before the later aliases. */
  private get early(): boolean {
    return older(this.input.claudeCode, this.input.config.laterFrom)
  }

  /** Whether Bedrock may run a prefix under which an alias can keep an older model (amazon-bedrock.md). */
  private regional(): boolean {
    const { prefix, names, profile } = this.input.region
    if ([...REGIONAL, 'us', 'global'].includes(prefix)) return REGIONAL.includes(prefix)
    const far = (region: string): boolean => /^(eu|ap)-/.test(region)
    const region = [...names, ...this.near.split(':').slice(3, 4)].find(name => REGION.test(name))
    if (region) return far(region)
    if (/^us(-gov)?\./.test(this.near)) return false
    return !REGION.test(profile) || far(profile)
  }

  private readonly inDoubt = lazy(() => !this.input.claudeCode.length || (this.provider === 'bedrock' && this.regional()))

  /** Each family whose alias can ask for a later model than its newest here, and that model's ID. */
  private readonly asksLater = lazy(() => new Map(this.provider === UNKNOWN || ALIAS_ONLY.includes(this.provider ?? '') || this.early ? []
    : [...this.input.config.laterAliases].filter(([name]) => !this.pin(name))))

  /** Those whose later model the lists let the alias run. */
  readonly maybeLater = lazy(() => new Map([...this.asksLater()].filter(([name, id]) => this.lists.permitsAlias(name, id, this.near))))

  /** Those whose alias runs that later model: as its last run here showed, else on a Claude Code and in a region known to. */
  readonly later = lazy(() => new Map([...this.maybeLater()].filter(([name, id]) => {
    const ran = this.input.health.ranOlder(name)
    if (ran !== null) return !ran
    // A known Claude Code also runs it where a list blocks the older model.
    const runs = this.table().get(name)
    return !this.inDoubt() || (this.input.claudeCode.length > 0 && !!runs && this.lists.aliasRuns(name, runs, true, this.near) === id)
  })))

  /** Each family whose alias runs an older model than its newest here, or may, and that model's ID. */
  readonly older = lazy(() => new Map([...this.table()].filter(([name]) => !this.later().has(name))))

  /** Families whose alias may run an older model than the newest here or a later one, with no run yet to tell. */
  readonly unsure = lazy(() => new Set([...this.older().keys()].filter(name =>
    this.maybeLater().has(name) && this.input.health.ranOlder(name) === null)))

  /** The family of the parent conversation's model and that model, where it names a version: a subagent naming that family's alias
   *  runs on it (sub-agents.md). */
  readonly parents = lazy((): ReadonlyMap<string, string> => {
    const versioned = (model: string | null): ReadonlyMap<string, string> => {
      const id = strip(model ?? '').toLowerCase()
      const family = familyIn(this.reg, id)
      return new Map(family && version(id, family).length ? [[family, id]] : [])
    }
    return this.input.parent || this.input.nested ? versioned(this.input.parent) : versioned(this.input.sessionModel)
  })

  /** How the parent's version of `family` compares with the family's newest; null where either isn't known. */
  private parentAge(family: string): number | null {
    const [model, newest] = [this.parents().get(family), this.newest(family)]
    return model && newest ? compare(version(model, family), version(newest, family)) : null
  }

  private parentLater(family: string): boolean {
    return (this.parentAge(family) ?? 0) > 0
  }

  /** The version a family's alias runs where the tables for the newest don't say, as the lists see it. */
  private readonly listIds = lazy(() => new Map(!this.lists.isSet ? []
    : [...[...this.maybeLater()].filter(([name]) => !this.input.health.ranOlder(name)), ...this.parents()]))

  /** The newest full ID of `name`'s family where the provider's alias runs an older model, or null to send the alias; never past the
   *  user's own pins, overrides or lists, and an ID that failed here is routed around. */
  private servedId(name: string): string | null {
    const id = this.newest(name)
    if (!id || ALIAS_ONLY.includes(this.provider ?? '') || !this.table().has(name) || this.pin(name)) return null
    const sent = this.lists.permitsId(name, id) ? id : this.lists.mapsOther(name, id) ? null : this.lists.ownId(name, id, this.near)
    return sent && this.input.health.healthy(sent) ? sent : null
  }

  /** The newest ID to send in place of `name`'s alias, or null to send the alias, as where the parent already runs a later version.
   *  A call that would run on the family anyway (`own`) keeps an alias that may run a later model, unless a parent on an older one
   *  holds it there or it would run past the cap. */
  newestId(name: string, own = false): string | null {
    if (!this.older().has(name) || this.parentLater(name)) return null
    if (own && this.unsure().has(name) && !this.parents().has(name) && !this.pastCap().has(name)) return null
    return this.servedId(name)
  }

  /** Families whose alias runs an older model here and whose newest ID is sent in its place. */
  readonly sendable = lazy(() => new Set([...this.older().keys()].filter(name => this.servedId(name))))

  /** Families whose alias runs an older model than the newest here with no newest ID sent in its place; the router's own pick moves
   *  one family up from them. */
  readonly lagging = lazy(() => new Set(this.reg.names.filter(name =>
    !this.sendable().has(name) && (this.parentAge(name) ?? -1) < 0 && this.behind(name))))

  private behind(name: string): boolean {
    const [newest, pinned] = [this.newest(name), !!this.pin(name)]
    if (this.older().has(name) && !pinned) return true
    if (!newest || this.parents().has(name)) return false
    // Only a run shows what a gateway serves, or what a list that wasn't read here leaves the alias on.
    if (!pinned && (this.provider === 'gateway' || !this.input.read) && this.input.health.ranBehind(name)) return true
    const alias = this.aliasRuns(name) ?? ''
    const ran = this.overrides.get(pinned ? alias.toLowerCase() : fullId(alias)) ?? alias
    return older(version(ran, name), version(newest, name))
  }

  /** The model ID family `name`'s alias runs here once the user's pin and the lists count, '' where Claude Code runs the call on the
   *  conversation's model instead, or null where no table names one. */
  aliasRuns(name: string): string | null {
    const { claudeCode, config, health } = this.input
    let runs = this.runsAs(name, { sent: false })
    // A list moves the alias on from the model it asks for.
    if (!this.inDoubt() && health.ranOlder(name) !== true) runs = this.asksLater().get(name) ?? runs
    return runs && this.lists.aliasRuns(name, runs, config.laterFrom.length > 0 && compare(claudeCode, config.laterFrom) >= 0, this.near)
  }

  /** The model ID `model` runs as: an ID with a version as named, else the one its family's alias runs here, or with `sent` the newest
   *  ID sent in its place; null where that isn't known. With `spawned`, for a subagent, an alias of the parent's family runs the
   *  parent's own model. */
  runsAs(model: string | null, { sent = true, spawned = false } = {}): string | null {
    const family = familyIn(this.reg, model)
    if (!family || !model || this.provider === UNKNOWN) return null
    if (version(model, family).length) return model
    if (spawned && this.parentLater(family)) return this.parents().get(family)!
    if (sent && this.sendable().has(family)) return this.newest(family) ?? null
    if (spawned && this.parents().has(family)) return this.parents().get(family)!
    return this.pin(family) || (this.later().get(family) ?? this.older().get(family) ?? this.newest(family) ?? null)
  }

  /** The families the lists open and whose alias Claude Code would still run on the conversation's model, where that is past the
   *  user's cap or not known. */
  private readonly pastCap = lazy((): ReadonlySet<string> => {
    const { options, nested, claudeCode } = this.input
    if (!options.cap || !this.lists.isSet) return new Set()
    const parent = this.reg.family(this.near) || this.placed(this.near) || [...this.parents().keys()][0]
      || (nested ? null : options.sessionFamily)
    if (!(parent ? [parent] : this.reg.names).some(name => past(this.reg, name, options.cap))) return new Set()
    // On an unknown Claude Code, one the lists open to a later model isn't counted: only a run can settle it.
    return new Set([...this.lists.permitted(this.sendable(), this.listIds())].filter(name =>
      this.aliasRuns(name) === '' && (claudeCode.length > 0 || !this.maybeLater().has(name))))
  })

  /** The families whose alias would take the call past the cap and that no newest ID stands in for. */
  readonly heldOut = lazy(() => new Set([...this.pastCap()].filter(name => !this.sendable().has(name))))

  /** The registry models the lists leave open to a subagent here. */
  readonly permitted = lazy(() => new Set([...this.lists.permitted(this.sendable(), this.listIds())].filter(n => !this.heldOut().has(n))))

  /** The usable models, weakest first: inside the cap, permitted, healthy and no weaker than the floor. The health filter drops before
   *  leaving nothing, the strongest stands in below the floor, and the lists' never drops. */
  readonly usable = lazy((): string[] => {
    const { options: { cap, floor }, health } = this.input
    const strength = (name: string): number => this.reg.strength(this.runs().get(name) ?? name)
    let names = this.reg.byStrength()
    // Under a limit, only models whose strength the user vouches for count.
    if ((cap || floor) && names.some(n => this.reg.trusted(n))) names = names.filter(n => this.reg.trusted(n))
    if (cap) names = names.filter(n => strength(n) <= this.reg.strength(cap))
    const open = this.lists.permitted(this.sendable(), this.listIds())
    names = names.filter(n => open.has(n))
    const well = names.filter(n => health.healthy(n))
    if (well.length) names = well
    if (floor) {
      const above = names.filter(n => strength(n) >= this.reg.strength(floor))
      names = above.length ? above : names.slice(-1)
    }
    return names.filter(n => !this.heldOut().has(n))
  })

  get overrides(): ReadonlyMap<string, string> {
    return this.lists.ids
  }

  /** The family of a model the registry can't place, as the user's own settings declare it; for the session's own model (`session`)
   *  the session_family option stands in. */
  placed(model: string | null, session = false): string | null {
    const { declared } = this.input
    // Two families can share a deployment, one of them with [1m].
    return (model ? declared.get(strip(model).toLowerCase()) ?? declared.get(bare(model)) : null) ?? (session ? this.input.options.sessionFamily : null)
  }

  /** The family of the conversation's model, a model the user's or managed modelOverrides or the user's pin names too. */
  readonly nearFamily = lazy((): string | null => {
    const found = [...this.parents().keys()][0] ?? this.reg.family(this.near) ?? this.placed(this.near)
    if (found || !this.near) return found ?? null
    const id = [...overridesOf(this.input.layers, THEIRS)].find(([, to]) => bare(to) === bare(this.near))?.[0]
    return id ? this.reg.family(id) : null
  })

  /** Each name that runs on another family's model than its own, with that family and the setting that moves it: a family alias its
   *  variable or modelOverrides points there, and a model ID modelOverrides maps there. */
  private moves(maps: ReadonlyMap<string, string>, pins: ReadonlyMap<string, string>): Map<string, readonly [string, string]> {
    const { reg } = this
    const found = new Map<string, readonly [string, string]>()
    const target = (id: string): string | null => reg.family(maps.get(strip(id).toLowerCase()) ?? id) ?? reg.family(id)
    for (const name of reg.names) {
      const pinned = pins.get(name)
      const ids = pinned ? [pinned] : [this.older().get(name), this.later().get(name), this.newest(name)].filter(id => !!id).map(id => fullId(id!))
      const top = reg.strongest(ids.map(id => target(id) ?? name)) ?? name
      if (top !== name) found.set(name, [top, pinned && reg.family(pinned) === top ? `ANTHROPIC_DEFAULT_${name.toUpperCase()}_MODEL` : 'modelOverrides'])
    }
    for (const [id, to] of maps) {
      const [from, family] = [reg.family(id), reg.family(to)]
      if (from && family && from !== family) found.set(id, [family, 'modelOverrides'])
    }
    return found
  }

  private readonly moved = lazy(() => this.moves(this.overrides, this.input.pins))
  readonly runs = lazy(() => new Map([...this.moved()].map(([name, [family]]) => [name, family])))
  readonly movedBy = lazy(() => new Map([...this.moved()].map(([name, [, by]]) => [name, by])))

  /** The names in `runs` that a project's settings move. */
  readonly projectMoves = lazy(() => {
    if (!this.moved().size) return new Set<string>()
    const own = this.moves(overridesOf(this.input.layers, THEIRS), this.input.ownPins)
    return new Set([...this.moved()].filter(([name, [family]]) => own.get(name)?.[0] !== family).map(([name]) => name))
  })

  /** What a `turn.step` hook can name to run family `name` between `cap` and `floor`, or null. Claude Code moves no blocked alias
   *  there and drops a name the lists block, so it is the alias only where they permit the model it asks for, else the newest ID they
   *  permit. */
  stepName(name: string, cap: string | null, floor: string | null): string | null {
    const { reg, lists, provider } = this
    const { config, claudeCode } = this.input
    const inside = (ran: string): boolean => !past(reg, ran, cap) && (!reg.stronger(floor, ran) || reg.stronger(floor, name))
    const family = (id: string): boolean => familyIn(reg, id) === name
    const pin = strip(this.pin(name)).toLowerCase()
    const base = this.table().get(name) ?? this.newest(name)
    // On Mantle too the alias asks for the later one, though Mantle may not serve it.
    const blind = provider === UNKNOWN || provider === 'gateway'
    const later = blind || this.early ? undefined : config.laterAliases.get(name)
    const doubt = blind || !claudeCode.length || (provider === 'bedrock' && this.regional())
    // In a region that may keep the older model, an override of the later one settles which the alias asks for.
    const settled = !blind && claudeCode.length > 0 && !!later && this.overrides.has(later)
    const asks = [...new Set(pin ? [pin] : doubt && !settled ? [later, base] : [later || base])]
    const maps = new Map(pin ? [] : asks.flatMap(id => (id && this.overrides.has(fullId(id)) ? [[id, this.overrides.get(fullId(id))!] as const] : [])))
    const listed = (lists.allow ?? []).filter(e => family(e) && version(e, name).length)
    const whole = !listed.length && !(lists.deny ?? []).some(family)
    if ([this.runs().get(name) ?? name, ...[...maps.values()].map(to => reg.family(to) ?? name)].every(inside)
      && asks.every(id => (id ? lists.permitsStep(name, id, this.near, (pin || maps.get(id)) ?? null)
        : whole && lists.permitted().has(name)))) return name
    // A version some provider or region may not serve is named only where a list or an override names it.
    const known = [...(provider === UNKNOWN || ALIAS_ONLY.includes(provider ?? '') ? []
      : [provider === 'bedrock' && doubt ? undefined : later, this.newest(name), ...(config.blockedAliases.get(name) ?? [])]), ...maps.keys()]
    let ids = [...listed.filter(e => lists.permits(name, e.toLowerCase())), ...known.filter((id): id is string => !!id && lists.permitsId(name, id))]
    if (['bedrock', 'mantle', 'vertex'].includes(provider ?? '')) ids = ids.map(fullId) // their own IDs come from the dated one
    ids = ids.filter(id => inside(this.runs().get(id.toLowerCase()) ?? name))
    const latest = (found: string[]): string | null => found.reduce<string | null>((best, id) =>
      (best === null || compare(version(id, name), version(best, name)) > 0 ? id : best), null)
    if (ids.length || pin) return latest(ids)
    // Named itself, a listed target goes out as it is, whichever version the alias asks for.
    const targets = [...this.overrides].filter(([id, to]) => family(id) && inside(reg.family(to) ?? name) && lists.permitsTarget(name, id, to))
    return targets.sort(([a, x], [b, y]) => compare(version(b, name), version(a, name)) || (x < y ? 1 : -1))[0]?.[1] ?? null
  }
}
