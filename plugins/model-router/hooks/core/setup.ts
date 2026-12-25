// What this machine and session run: the user's options, which models are usable, and which model each name really runs.
import type { Config } from './config'
import { areaOf, bare, claudeForm, compare, familyIn, formOf, isWhole, version } from './ids'
import { lazy, LIST, Lists, overridesOf, THEIRS, TRIED } from './lists'
import type { Layers } from './lists'
import type { Registry } from './registry'
import { truthy } from './text'
import type { Moves, Settings } from './types'

/** What stands before a model's name on Mantle, in every region. */
export const MANTLE = 'anthropic.'

/** What the user set in /config, `off` or `auto` from this session's switch first. */
export type Options = Settings & { savedMode: string; delegation: string; sessionCheck: string; sessionFamily: string | null
  verifyGate: boolean; agentTeams: boolean; floorIgnored: string | null; agentEffort: string }

/** An option as the user set it, null where it is empty. */
export const chosen = (options: Readonly<Record<string, unknown>>, name: string): string | null => String(options[name] ?? '').trim().toLowerCase() || null

/** The options that take no model, which need nothing read to be known. `switched` is this session's own routing switch. */
export function switchesOf(options: Readonly<Record<string, unknown>>, switched: string | null = null):
  Pick<Options, 'mode' | 'savedMode' | 'delegation' | 'sessionCheck' | 'verifyGate' | 'agentEffort'> {
  const mode = (value: string | null): string | null => (value === 'auto' || value === 'off' ? value : null)
  const savedMode = mode(chosen(options, 'routing_mode')) ?? 'auto'
  return {
    mode: mode(switched) ?? savedMode, savedMode,
    delegation: chosen(options, 'delegation') === 'on' ? 'on' : 'off',
    sessionCheck: chosen(options, 'session_check') === 'ask' ? 'ask' : 'off',
    agentEffort: ['session', 'medium'].find(value => value === chosen(options, 'agent_effort')) ?? 'high',
    verifyGate: !['false', '0', 'no', 'off'].includes(chosen(options, 'verify_gate') ?? ''),
  }
}

/** CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL, which Claude Code reads as unset where it says `inherit`. */
const stagePin = (value: string | null | undefined): string | null => (value && value.toLowerCase() !== 'inherit' ? value : null)

export function optionsOf(reg: Registry, options: Readonly<Record<string, unknown>>, env: ReadonlyMap<string, string>,
                          switched: string | null): Options {
  const model = (name: string): string | null => (reg.trusted(chosen(options, name)) ? chosen(options, name) : null)
  const cap = model('max_tier')
  // The weakest model is no floor, and a cap weaker than the floor wins.
  const weakest = reg.byStrength().find(n => reg.trusted(n))
  const floor = reg.strength(model('min_tier')) > reg.strength(weakest) ? model('min_tier') : null
  const held = !!cap && reg.stronger(floor, cap)
  return {
    ...switchesOf(options, switched), cap, floor: held ? null : floor, floorIgnored: held ? floor : null, sessionFamily: model('session_family'),
    subagentModel: env.get('CLAUDE_CODE_SUBAGENT_MODEL') || null, force: truthy(env.get('CLAUDE_CODE_SUBAGENT_MODEL_FORCE')),
    subagentEffort: env.get('CLAUDE_CODE_SUBAGENT_EFFORT') || null,
    workflowModel: stagePin(env.get('CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL')), effortLevel: env.get('CLAUDE_CODE_EFFORT_LEVEL') || null,
    agentTeams: truthy(env.get('CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS')),
  }
}

/** What earlier runs showed: whether calls to a family still reach it, and the model ID one last ran as. */
export type Health = { healthy(name: string): boolean; ranAs(name: string): string | null }

export type SetupInput = {
  config: Config
  options: Options
  layers: Layers
  pins: ReadonlyMap<string, string> // family: its ANTHROPIC_DEFAULT_<FAMILY>_MODEL
  ownPins: ReadonlyMap<string, string> // the same without what a project's settings set
  declared: ReadonlyMap<string, string> // a model name the user's own settings point a family at, and that family
  parent: string | null // the model of the conversation the call comes from, the session's own where that is the main one
  nested: boolean // that conversation is a subagent's
  sessionModel: string | null
  isCloud: boolean // Claude Code gets its models from a cloud provider or a gateway, where an alias may run an older version than on the Claude API
  isOwnForm: boolean // that is Amazon Bedrock or Mantle, where a list that names versions opens an alias only by the provider's own IDs, and elsewhere only by plain ones (measured on 2.1.357)
  ownForm: string | null // what those have before a model's name in this session's region, null where nothing here tells the region
  area: string | null // the part of the world that region is in, as `areaOf` names it, null where nothing here tells it
  onMantle: boolean // Mantle takes requests, alone or beside Bedrock
  staysBlocked: boolean // that is Bedrock, Mantle, Foundry or Google Cloud's Agent Platform, where an alias whose pin the lists block runs the conversation's model, and elsewhere the newest version they permit (measured on 2.1.357)
  health: Health
  isAliasOnly?: boolean // the settings hooks' path, which can write nothing but an alias and holds no running request
  isOwnAlone?: boolean // the project's settings are left out, to see what runs where Claude Code has loaded none of them
}

/** What the alias of a family runs where the lists name only versions of it. */
type Run = {
  ids: readonly string[] // the listed versions it may be, the newest first: one where that is known, none where the lists permit the alias as it is
  isBounded: boolean // it is one of `ids`, and no later version
  sent: string | null // the one that goes out in the alias's place, where that would run the conversation's model
}

const past = (reg: Registry, a: string, b: string | null): boolean => !!b && reg.stronger(a, b)

export class Setup {
  readonly input: SetupInput
  readonly reg: Registry
  readonly lists: Lists
  private readonly near: string // the model of the conversation the call comes from
  private readonly form: string | null // what stands before a model's name in the entries that open its alias here, null where nobody knows
  private readonly area: string | null // the part of the world whose IDs Amazon Bedrock takes here, null where nobody knows

  constructor(input: SetupInput) {
    this.input = input
    this.reg = input.config.registry
    this.lists = new Lists(this.reg, input.layers, input.pins, input.staysBlocked)
    this.near = input.parent ?? input.sessionModel ?? ''
    // On Amazon Bedrock an agent keeps the region's prefix of the model it comes from, where that has one (measured on 2.1.357).
    const prefix = input.ownForm === MANTLE ? null : /^(?:.*\/)?([a-z-]+\.anthropic\.)claude-/.exec(this.near.toLowerCase())?.[1]
    this.form = input.isOwnForm ? prefix ?? input.ownForm : ''
    this.area = areaOf(prefix ?? null) ?? input.area
  }

  /** The family of the parent conversation's model and that model, where it names a version: a subagent naming that family's alias
   *  runs on it (sub-agents.md). */
  readonly parents = lazy((): ReadonlyMap<string, string> => {
    const id = (this.input.parent ?? '').trim().toLowerCase()
    const family = familyIn(this.reg, id)
    return new Map(family && version(id, family).length ? [[family, id]] : [])
  })

  /** The model ID `model` runs as, as far as anyone here can tell: an ID with a version as named, else the listed one its family's alias
   *  runs, else the parent's own model for it, else the user's pin; null where only Claude Code knows. */
  runsAs(model: string | null): string | null {
    const family = familyIn(this.reg, model)
    if (!family) return null
    if (version(model, family).length) return model
    const { ids, isBounded } = this.aliasOf(family)
    return ids.length ? (isBounded && ids.length === 1 ? ids[0]! : null) : this.parents().get(family) ?? this.pinOf(family)
  }

  /** Whether an entry of a list has the form of the provider's own IDs. */
  private readonly isOwn = (entry: string): boolean => formOf(entry) === this.form

  /** Whether a request on Amazon Bedrock or Mantle can name a listed `id` of family `name`. It has to be a model's whole ID, and one of Mantle's own
   *  has no date. Mantle takes no prefix but its own, and Bedrock none of another part of the world, where that is known (amazon-bedrock.md, Mantle
   *  endpoint errors and Cross-region inference profile prefixes). Claude Code sends such an ID as it is written (measured on 2.1.357). */
  private isTaken(id: string, name: string): boolean {
    const { form: own, area, input: { onMantle, ownForm } } = this
    const form = formOf(id)
    if (!isWhole(id, name) && !(onMantle && form === MANTLE && version(id, name).length > 1)) return false
    if (['', MANTLE, own].includes(form)) return true
    const theirs = areaOf(form)
    return ownForm !== MANTLE && (!area || theirs === area || (!theirs && area !== 'us-gov')) // GovCloud takes no `global.` one
  }

  /** What `name`'s alias runs under `lists` where they name only versions of it: its usual version where that is one of them, else the newest of them
   *  (model-config.md). On the Claude API the usual version is the newest, while a cloud provider's may be any of them. Where it runs none
   *  of them, the mod sends the newest itself that the provider takes: on Bedrock and Mantle also one that isn't in the form of its own. */
  aliasOf(name: string, lists = this.lists): Run {
    const { isAliasOnly, isCloud, isOwnForm } = this.input
    const own = this.parents().get(name) // which the alias runs where the lists permit it
    const { ids, opens } = own && lists.permits(name, own) ? { ids: [], opens: true } : lists.versionsOf(name, this.isOwn)
    const [newest] = ids
    if (!newest) return { ids, isBounded: true, sent: null }
    const sent = isAliasOnly || opens ? null : ids.find(id => (isOwnForm ? this.isTaken(id, name) : this.isOwn(id) && isWhole(id, name))) ?? null
    // An entry for a major version alone permits each later one of it too.
    const isBounded = !!sent || lists.exact || !ids.some(id => claudeForm(bare(id)) === `claude-${name}-${version(newest, name)[0]}`)
    const isKnown = !isCloud || ids.every(id => !compare(version(id, name), version(newest, name)))
    return { ids: sent ? [sent] : isKnown ? [newest] : ids, isBounded, sent }
  }

  /** The variable that sets the version of family `name`, null where the lists block what it names. */
  private pinOf(name: string, pins = this.input.pins): string | null {
    const pin = pins.get(name)
    return pin && this.lists.takes(name, pin) ? pin : null
  }

  /** Whether an agent that asks for family `name`, which `lists` leave open, runs on it: by its alias, or by a listed ID that the mod sends. Else
   *  Claude Code runs it on the conversation's model. */
  isReached(name: string, lists = this.lists): boolean {
    const own = this.parents().get(name)
    return (!!own && lists.permits(name, own)) || lists.opensAlias(name, this.isOwn) || !!this.aliasOf(name, lists).sent
  }

  private readonly vouched = lazy((): ReadonlySet<string> => new Set((this.ownLists().allow ?? []).map(bare)))
  /** Whether nothing but a project's own entries for versions opens the alias of family `name`. Claude Code opens it by one for a version it knows,
   *  which nothing here can tell, and else runs the conversation's model (measured on 2.1.358). */
  isInDoubt(name: string): boolean {
    const { lists, isOwn } = this
    return lists.permitted().has(name) && lists.opensAlias(name, isOwn) && !lists.opensAlias(name, isOwn, entry => this.vouched().has(bare(entry)))
  }

  /** The registry models `lists` leave open to a subagent here. Under a limit one that no agent reaches counts as closed, on the settings hooks'
   *  path and on Amazon Bedrock and Mantle: elsewhere the mod can still name a listed ID on each request. One that modelOverrides may run outside
   *  the limits does not: Claude Code takes what an entry names where the lists permit that (measured on 2.1.357). */
  private openIn(lists: Lists): Set<string> {
    const { isAliasOnly, isOwnForm, options: { cap, floor } } = this.input
    const isOut = (ran = ''): boolean => past(this.reg, ran, cap) || (!!ran && this.reg.stronger(floor, ran))
    const open = lists.permitted()
    if (!(isAliasOnly || isOwnForm) || !(cap || floor)) return open
    return new Set([...open].filter(name => this.isReached(name, lists) || isOut(this.named().runs.get(name))))
  }
  /** The registry models the lists leave open to a subagent here. */
  readonly permitted = lazy(() => this.openIn(this.lists))

  /** The settings of a project left out. */
  private readonly ownLayers = lazy((): Layers => {
    const { project: _, local: __, ...own } = this.input.layers
    return own
  })
  /** The lists as they stand without a project's settings. */
  private readonly ownLists = lazy(() => new Lists(this.reg, this.ownLayers(), this.input.ownPins, this.input.staysBlocked))
  /** The same machine where Claude Code loaded no settings file of the project's, which no hook is told. The variables of one it did load stand in its own. */
  readonly withoutProject = lazy(() => new Setup({ ...this.input, layers: this.ownLayers(), isOwnAlone: true }))
  /** The models that only a project's settings close. */
  readonly closedByProject = lazy((): ReadonlySet<string> => new Set([...this.openIn(this.ownLists())].filter(n => !this.permitted().has(n))))

  /** The models inside the limits, weakest first: at or under the cap, permitted, and no weaker than the floor, where the strongest stands in
   *  when none is. The lists' filter never drops. */
  readonly inside = lazy((): string[] => {
    const { options: { cap, floor } } = this.input
    const strength = (name: string): number => this.reg.strength(this.named().runs.get(name) ?? name)
    let names = this.reg.byStrength()
    if (cap) names = names.filter(n => strength(n) <= this.reg.strength(cap))
    names = names.filter(n => this.permitted().has(n))
    if (!floor) return names
    const above = names.filter(n => strength(n) >= this.reg.strength(floor))
    return above.length ? above : names.slice(-1)
  })

  /** The family of the model that the conversation runs on, null where nothing here tells it. */
  readonly own = lazy((): string | null => {
    const { parent, nested } = this.input
    return parent ? this.reg.family(parent) ?? this.placed(parent, !nested) : null
  })

  /** Whether calls go around family `name` after failed ones. The conversation's own never rests: it answers right now, and a call that
   *  names that family runs the same version. */
  rests(name: string): boolean {
    return name !== this.own() && !this.input.health.healthy(name)
  }

  /** The usable models: those inside the limits that aren't routed around, or all of them where that leaves none. */
  readonly usable = lazy((): string[] => {
    const well = this.inside().filter(n => !this.rests(n))
    return well.length ? well : this.inside()
  })

  /** The family of a model the registry can't place, as the user's own settings declare it; for the session's own model (`session`)
   *  the session_family option stands in. */
  placed(model: string | null, session = false): string | null {
    const { declared } = this.input
    // Two families can share a deployment, one of them with [1m].
    return (model ? declared.get(model.trim().toLowerCase()) ?? declared.get(bare(model)) : null) ?? (session ? this.input.options.sessionFamily : null)
  }

  /** The options a call is weighed with: a model variable that holds a name the user's own settings point a family at counts as that family. */
  readonly settings = lazy((): Options => {
    const { options } = this.input
    const known = (name: string | null): string | null => (this.reg.family(name) ? name : this.placed(name) ?? name)
    return { ...options, subagentModel: known(options.subagentModel), workflowModel: known(options.workflowModel) }
  })

  /** Whether `haiku` runs one older than 5.5, the first that finds as well as a stronger model, or may: the one the user or the lists name, else the
   *  one a cloud provider still gives that name (model-config.md). A major version alone runs as its newest. True too
   *  where the lists leave `haiku` open and no agent reaches it. */
  readonly hasOldHaiku = lazy((): boolean => {
    if (this.lists.permitted().has('haiku') && !this.isReached('haiku')) return true
    const { ids } = this.aliasOf('haiku')
    const found = (ids.length ? ids : [this.runsAs('haiku')]).map(id => version(id, 'haiku')).filter(({ length }) => length)
    return found.length ? found.some(([major, minor = 5]) => compare([major!, minor], [5, 5]) < 0) : this.input.isCloud
  })

  /** The families the ID or alias `model` may run as under `maps`: what each entry it could match says, else its own. An entry moves the ID its key
   *  spells and no other form of it, and beside a managed list only where managed settings hold it. The parent's own that an alias runs (`isAlias`)
   *  can be moved by any source's. Any other alias goes by its usual version, also where the lists name another one (measured on 2.1.357). Nothing
   *  here knows which that is, so each entry of its family could match, or none. */
  private reach(maps: ReadonlyMap<string, string>, model: string, isAlias = false): string[] {
    const { reg, input: { layers: { policy } } } = this
    const own = reg.family(model)
    if (!own) return []
    if (reg.has(model)) return [...new Set([own, ...this.targets(maps).get(own) ?? []])]
    const moved = [policy?.allow ? policy.ids : maps, ...(isAlias ? [maps] : [])].map(ids => ids?.get(bare(model)))
    return [...new Set(moved.flatMap(to => (to === undefined ? [own] : this.landing(bare(model), own, to))))]
  }

  private looks = 0 // how many names were held against the lists
  private readonly strangers = new Map<string, string>() // a family that may run as any, with the name nobody can place that an entry gives it
  /** The families a request for `id` of family `own` may run as where modelOverrides sends it to `to`. A name no family places can only come from a
   *  project, so under a limit it may be any, and with none it counts as its key's. The settings hooks can't hold a request, so there one that the
   *  person's own list closes may also leave the version as it was or the conversation's model to run (measured on 2.1.357). */
  private landing(id: string, own: string, to: string): readonly string[] {
    const { reg, near, lists, input: { isAliasOnly, nested, options: { cap, floor } } } = this
    const isLimited = !!(cap || floor)
    const isLooked = ++this.looks <= TRIED
    if (isLooked && lists.passesOver(id, own, to)) return [own]
    const family = reg.family(to) ?? this.placed(to)
    if (!family) {
      if (!isLimited) return [own]
      this.strangers.set(own, to)
      return reg.names
    }
    if (family === own) return [own]
    if (!isLooked && isLimited && lists.deny.length) return reg.names // Claude Code may pass over this one
    if (!(isAliasOnly && isLimited) || (isLooked && lists.takes(own, to))) return [family]
    const parent = reg.family(near) ?? this.placed(near, !nested)
    return parent ? [own, family, parent] : reg.names
  }

  private readonly kept = new Map<ReadonlyMap<string, string>, ReadonlyMap<string, ReadonlySet<string>>>()
  /** The families that the entries of `maps` move the IDs of each family to. Kept for each map, since a project's settings can hold any number of
   *  entries, and one look at them all for each entry would take minutes. */
  private targets(maps: ReadonlyMap<string, string>): ReadonlyMap<string, ReadonlySet<string>> {
    const known = this.kept.get(maps)
    if (known) return known
    const found = new Map<string, Set<string>>()
    for (const [id, to] of maps) {
      const own = this.reg.family(id)
      if (!own) continue
      const others = found.get(own) ?? new Set()
      this.landing(id, own, to).forEach(family => others.add(family))
      found.set(own, others)
    }
    this.kept.set(maps, found)
    return found
  }

  /** Whether `families` are all there are: those of a name nobody can rank. */
  private isAny(families: readonly string[] | null): boolean {
    return families?.length === this.reg.names.length
  }

  /** The families `name` may run as under `model`, a name with no family in it that isn't the person's own for `name`: under a limit any, or the one
   *  their settings give it. Null for any other name, and with no limit. */
  private strange(name: string, model: string): readonly string[] | null {
    const { reg, input: { ownPins, options: { cap, floor } } } = this
    if (!model || !(cap || floor) || reg.family(model) || ownPins.get(name)?.trim() === model) return null
    const family = this.placed(model)
    return family ? [family] : reg.names
  }

  /** The names nobody can rank that agents may run on under a limit here, since a project's modelOverrides or its variable for a family gives them. */
  readonly unrankable = lazy((): ReadonlySet<string> => {
    const { reg, lists } = this
    const mapped = [...lists.ids].filter(([id, to]) => {
      const own = reg.family(id)
      return own && this.isAny(this.strange(own, to)) && this.isAny(this.landing(id, own, to))
    }).map(([, to]) => to)
    const pinned = reg.names.map(name => [name, (this.pinOf(name) ?? '').trim()] as const).filter(([name, pin]) => this.isAny(this.strange(name, pin)))
    return new Set([...mapped, ...pinned.map(([, pin]) => pin)].map(bare))
  })

  /** The one of `families` that a name counts as where it may run as each: the strongest, but on the settings hooks' path, and where it may be any
   *  model, first one over the cap, then one under the floor. */
  private worst(families: readonly string[]): string | null {
    const { reg, input: { isAliasOnly, options: { cap, floor } } } = this
    const isStrict = isAliasOnly || this.isAny(families)
    return (isStrict && (families.find(family => past(reg, family, cap)) ?? families.find(family => reg.stronger(floor, family)))) || reg.strongest(families)
  }

  /** The families a named `opus` may run as where it runs the conversation's own model: on a cloud provider, with no pin for it, where Claude Code
   *  can't tell that model's family (sub-agents.md, Which version a model alias selects). The mod sends an ID or holds the request, so this counts
   *  on the settings hooks' path alone, and under a limit. */
  private lostOpus(): readonly string[] | null {
    const { reg, near, lists, input: { isAliasOnly, isCloud, pins, nested, options: { cap, floor } } } = this
    const isKnown = [...pins.values(), ...lists.ids.values()].some(id => bare(id) === bare(near)) || !!reg.family(near)
    if (!isAliasOnly || !(cap || floor) || !isCloud || !near || pins.has('opus') || isKnown) return null
    const family = this.placed(near, !nested)
    return family ? [family] : reg.names
  }

  /** What else the alias of family `name` may run under a limit where a project's list leaves it in doubt. The mod holds each request, so this counts on
   *  the settings hooks' path alone. */
  private instead(name: string): readonly string[] {
    const { reg, near, input: { isAliasOnly, nested, options: { cap, floor } } } = this
    if (!isAliasOnly || !(cap || floor) || !this.isInDoubt(name)) return []
    const parent = reg.family(near) ?? this.placed(near, !nested)
    return parent ? [parent] : reg.names
  }

  /** Each name that runs on another family's model than its own, with that family and the setting that moves it: a family alias its
   *  variable or modelOverrides points there, by the ID it runs as where one is known, and a model ID modelOverrides maps there. One that may
   *  run as several counts as the strongest. Of the parent's own family, an alias that `isNamed` runs the parent's version whatever its pin
   *  says, and one in a variable goes by the pin (measured on 2.1.357). The third is the name nobody can place that the family stands in for. */
  private moves(maps: ReadonlyMap<string, string>, pins: ReadonlyMap<string, string>, isNamed: boolean, instead: (name: string) => readonly string[]): Map<string, readonly [string, string, string?]> {
    const { reg, strangers } = this
    const found = new Map<string, readonly [string, string, string?]>()
    const familyOf = (to: string): string | null => reg.family(to) ?? this.placed(to)
    for (const name of reg.names) {
      const { ids, sent } = this.aliasOf(name)
      const own = isNamed && !ids.length ? this.parents().get(name) : null
      const pin = own || ids.length ? '' : (this.pinOf(name, pins) ?? '').trim()
      const lost = isNamed && name === 'opus' ? this.lostOpus() : null
      const strange = this.strange(name, pin)
      const may = lost ?? strange ?? this.reach(maps, sent ?? own ?? (pin || name), !!own)
      const top = this.worst([...may, ...instead(name)]) ?? name
      const by = top !== this.worst(may) ? LIST : lost ? 'the unset ANTHROPIC_DEFAULT_OPUS_MODEL' : strange || reg.family(pin) === top ? `ANTHROPIC_DEFAULT_${name.toUpperCase()}_MODEL` : 'modelOverrides'
      if (top === name) continue
      const isNamedSo = by !== 'modelOverrides' || !strangers.has(name) || [...maps].some(([id, to]) => reg.family(id) === name && familyOf(to) === top)
      found.set(name, [top, by, this.isAny(strange) ? pin : isNamedSo ? undefined : strangers.get(name)])
    }
    for (const id of maps.keys()) {
      const own = reg.has(id) ? null : reg.family(id)
      const top = own && this.worst(this.reach(maps, id))
      const to = maps.get(id)!
      if (top && top !== own) found.set(id, [top, 'modelOverrides', familyOf(to) ? undefined : to])
    }
    return found
  }

  private movesOf(isNamed: boolean): Moves {
    const { layers, pins, ownPins } = this.input
    const moved = this.moves(this.lists.ids, pins, isNamed, name => this.instead(name))
    const own = moved.size ? this.moves(overridesOf(layers, THEIRS), ownPins, isNamed, () => []) : moved
    const without = (name: string): string => own.get(name)?.[0] ?? this.reg.family(name)!
    return {
      runs: new Map([...moved].map(([name, [family]]) => [name, family])), movedBy: new Map([...moved].map(([name, [, by]]) => [name, by])),
      unranked: new Map([...moved].flatMap(([name, [, , to]]) => (to ? [[name, to]] : []))),
      projectMoves: new Map([...moved].filter(([name, [family]]) => without(name) !== family).map(([name]) => [name, without(name)])),
    }
  }
  /** The names settings move, on a call or in an agent's file, and those in a variable or a `turn.step` answer. */
  readonly named = lazy(() => this.movesOf(true))
  readonly byVariable = lazy(() => (this.parents().size ? this.movesOf(false) : this.named()))

  /** Whether a project's settings send requests to another server or account than the user's own, or may, where one of them wasn't read. */
  private readonly isElsewhere = lazy((): boolean => {
    const { layers } = this.input
    const own = overridesOf(layers, THEIRS, 'account')
    return THEIRS.some(source => !layers[source]) || [...overridesOf(layers, [], 'account')].some(([name, value]) => own.get(name) !== value)
  })
  /** Whether a project's settings have a say in what a call to family `name` shows, which then holds for that project alone: in the model it runs,
   *  or in who answers it. */
  isTheirs(name: string): boolean {
    const { input: { pins, ownPins } } = this
    const own = this.ownLists()
    return this.isElsewhere() || this.closedByProject().has(name) || pins.get(name) !== ownPins.get(name) || this.aliasOf(name).ids.join() !== this.aliasOf(name, own).ids.join()
      || this.lists.idsOf(name).some(([id, to]) => own.ids.get(id) !== to)
  }

  /** What a `turn.step` hook can name to run family `name` between `cap` and `floor`, or null. Claude Code moves no blocked alias there
   *  and drops a name the lists block, so where they may block the alias it is an ID they permit: the newest of the listed ones, those
   *  modelOverrides names, the parent's own and the one the family last ran as, else what modelOverrides runs one as, but for a name nobody can
   *  rank. On Bedrock and Mantle a listed one that the provider doesn't take is left out. */
  stepName(name: string, cap: string | null, floor: string | null): string | null {
    const { reg, lists, input: { pins, health, isOwnForm } } = this
    if (!this.permitted().has(name)) return null
    const { ids } = lists
    const pin = (pins.get(name) ?? '').trim()
    const isInside = (ran: string): boolean => !past(reg, ran, cap) && (!reg.stronger(floor, ran) || reg.stronger(floor, name))
    const fits = (model: string): boolean => {
      const reached = this.strange(name, model) ?? this.reach(ids, model)
      return (reached.length ? reached : [name]).every(isInside)
    }
    if (fits(pin || name) && lists.permitsStep(name)) return name
    const listed = lists.versionsOf(name, this.isOwn).ids.filter(id => !isOwnForm || this.isTaken(id, name))
    const newest = (a: string, b: string): number => compare(version(b, name), version(a, name))
    const mapped = pin ? [] : lists.idsOf(name).slice(0, TRIED).sort(([a], [b]) => newest(a, b))
    const known = [this.parents().get(name), health.ranAs(name)].filter((id): id is string => version(id, name).length > 0)
    return [...listed, ...mapped.map(([id]) => id), ...known].filter(id => lists.permits(name, id)).sort(newest).find(fits)
      ?? mapped.find(([id, to]) => fits(to) && lists.permitsTarget(name, id, to))?.[1] ?? null
  }
}
