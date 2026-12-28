// What this machine and session run: the user's options, which models are usable, and which model each name really runs.
import { placed as placedIn } from './claude'
import { CHOICES, OWN_KEYS } from './config'
import type { Config } from './config'
import { areaOf, bare, claudeForm, compare, familyIn, formOf, isWhole, plainly, tidy, version } from './ids'
import { EMPTY, lazy, LIST, Lists, MODES, MAPS, overridesOf, THEIRS, TRIED, UNSET } from './lists'
import type { Layer, Layers } from './lists'
import type { Registry } from './registry'
import { OPTIONS, truthy } from './text'
import type { Moves, Settings } from './types'

/** What stands before a model's name on Mantle, in every region. */
export const MANTLE = 'anthropic.'

/** What the user set in /config, `off` or `auto` from this session's switch first. */
export type Options = Settings & { savedMode: string; sessionRouting: string; sessionFamily: string | null
  verifyGate: boolean; agentTeams: boolean; floorIgnored: string | null; agentEffort: string }
/** What the person is told where their `min_tier` is above their `max_tier`; null where it isn't. */
export const crossedText = ({ cap, floorIgnored: floor }: Options): string | null =>
  (floor ? `min_tier (${floor}) is stronger than max_tier (${cap}), so only max_tier holds. Change one of the two in ${OPTIONS}.` : null)

/** An option as the user set it, null where it is empty. */
export const chosen = (options: Readonly<Record<string, unknown>>, name: string): string | null => String(options[name] ?? '').trim().toLowerCase() || null

/** The options that take no model, which need nothing read to be known. `switched` is this session's own routing switch. */
export function switchesOf(options: Readonly<Record<string, unknown>>, switched: string | null = null):
  Pick<Options, 'mode' | 'savedMode' | 'sessionRouting' | 'verifyGate'> {
  const valueOf = (name: 'routing_mode' | 'session_routing'): string => {
    const set = chosen(options, name)
    const { takes, wrong = takes[0] }: { takes: readonly [string, ...string[]]; wrong?: string } = CHOICES[name]
    return set === null ? takes[0] : takes.includes(set) ? set : wrong
  }
  const savedMode = valueOf('routing_mode')
  return {
    mode: CHOICES.routing_mode.takes.find(value => value === switched) ?? savedMode, savedMode,
    sessionRouting: valueOf('session_routing'),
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
  const { takes } = OWN_KEYS.agent_effort
  return {
    ...switchesOf(options, switched), cap, floor: held ? null : floor, floorIgnored: held ? floor : null, sessionFamily: model('session_family'),
    agentEffort: takes.find(value => value === chosen(options, 'agent_effort')) ?? takes[0],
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
  declared: ReadonlyMap<string, Given> // a model name the user's own settings point families at, and what it counts as
  parent: string | null // the model of the conversation the call comes from, the session's own where that is the main one
  nested: boolean // that conversation is a subagent's
  sessionModel: string | null
  ownNames: ReadonlySet<string> // what the person's own settings and variables name as the session's model
  isNamed: boolean // any settings file or variable names a model, also a project's, or may
  isCloud: boolean // Claude Code gets its models from a cloud provider or a gateway, where an alias may run an older version than on the Claude API
  isOwnForm: boolean // that is Amazon Bedrock or Mantle, where a list that names versions opens an alias only by the provider's own IDs, and elsewhere only by plain ones (measured on 2.1.357)
  ownForm: string | null // what those have before a model's name in this session's region, null where nothing here tells the region
  area: string | null // the part of the world that region is in, as `areaOf` names it, null where nothing here tells it
  onMantle: boolean // Mantle takes requests, alone or beside Bedrock
  staysBlocked: boolean // that is Bedrock, Mantle, Foundry or Google Cloud's Agent Platform, where an alias whose pin the lists block runs the conversation's model, and elsewhere the newest version they permit (measured on 2.1.357)
  health: Health
  isAliasOnly?: boolean // the settings hooks' path, which can write nothing but an alias, holds no running request, and isn't told which files Claude Code loaded
  files: readonly Layer[] // each settings file of the project's by itself
  whose: ReadonlyMap<string, string> // the file of a project's that holds each model setting, in words
}

/** The family that such a name counts as, and `most`: the strongest inside the limits of those it is given for, which bounds the agents of a session on it. */
export type Given = { family: string; most: string }

/** What the alias of a family runs where the lists name only versions of it. */
type Run = {
  ids: readonly string[] // the listed versions it may be, the newest first: one where that is known, none where the lists permit the alias as it is
  isBounded: boolean // it is one of `ids`, and no later version
  sent: string | null // the one that goes out in the alias's place, where that would run the conversation's model
}

/** The setting that takes an agent to a family, '' for none, the name nobody can place that this gives, whether a project's settings do it, and whether it does so
 *  only where no model from `min_tier` up can run. */
type Way = { by: string; to?: string; isTheirs?: boolean; isShort?: boolean }
/** What an agent may end on. */
type Ends = Map<string, Way>
const add = (ends: Ends, families: Iterable<string>, way: Way): void => {
  for (const family of families) if (!ends.has(family)) ends.set(family, way)
}
/** The lists as they stand with some of a project's files loaded. Of the entries in those files that tell nothing by a look, the families whose names stand
 *  in one, and whether there is one with none. */
type Reading = { lists: Lists; doubtful: ReadonlySet<string>; isOdd: boolean }
/** What a project's overrides may make of some of a family's IDs: the families, and a name that may be any model. */
type Claim = { families: Set<string>; unknown?: string }

/** The variable that sets the version of family `name`. */
const variableOf = (name: string): string => `ANTHROPIC_DEFAULT_${name.toUpperCase()}_MODEL`
const past = (reg: Registry, a: string, b: string | null): boolean => !!b && reg.stronger(a, b)

export class Setup {
  readonly input: SetupInput
  readonly reg: Registry
  readonly lists: Lists
  private readonly isLimited: boolean
  private readonly near: string // the model of the conversation the call comes from
  private readonly form: string | null // what stands before a model's name in the entries that open its alias here, null where nobody knows
  private readonly area: string | null // the part of the world whose IDs Amazon Bedrock takes here, null where nobody knows

  constructor(input: SetupInput) {
    this.input = input
    this.reg = input.config.registry
    this.isLimited = !!(input.options.cap || input.options.floor)
    this.near = input.parent ?? input.sessionModel ?? ''
    // On Amazon Bedrock an agent keeps the region's prefix of the model it comes from, where that has one (measured on 2.1.357).
    const prefix = input.ownForm === MANTLE ? null : /^(?:.*\/)?([a-z-]+\.anthropic\.)claude-/.exec(this.near.toLowerCase())?.[1]
    this.form = input.isOwnForm ? prefix ?? input.ownForm : ''
    this.area = areaOf(prefix ?? null) ?? input.area
    this.lists = this.isLimited ? this.readings().at(-1)!.lists : this.listsOf(input.layers)
  }

  /** The family of the parent conversation's model and that model, where it names a version: a subagent naming that family's alias
   *  runs on it (sub-agents.md). */
  readonly parents = lazy((): ReadonlyMap<string, string> => {
    const id = (this.input.parent ?? '').trim().toLowerCase()
    const family = familyIn(this.reg, id)
    // An override gave the conversation that ID for one of another family, whose alias then runs it (measured on 2.1.358), or a project's settings an odd name.
    const isGiven = this.isLimited && (this.unrankable().has(bare(id)) || [...this.lists.ids].some(([key, to]) => bare(to) === bare(id) && this.reg.family(key) !== family))
    return new Map(family && !isGiven && version(id, family).length ? [[family, id]] : [])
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
    const { ids, opens } = own && lists.permits(name, own) ? { ids: [], opens: true } : lists.versionsOf(name)
    const [newest] = ids
    if (!newest) return { ids, isBounded: true, sent: null }
    const sent = isAliasOnly || opens ? null : ids.find(id => (isOwnForm ? this.isTaken(id, name) : this.isOwn(id) && isWhole(id, name))) ?? null
    // An entry for a major version alone permits each later one of it too.
    const isBounded = !!sent || lists.exact || !ids.some(id => claudeForm(bare(id)) === `claude-${name}-${version(newest, name)[0]}`)
    const isKnown = !isCloud || ids.every(id => !compare(version(id, name), version(newest, name)))
    return { ids: sent ? [sent] : isKnown ? [newest] : ids, isBounded, sent }
  }

  /** The variable that sets the version of family `name`, null where the lists block what it names. */
  private pinOf(name: string): string | null {
    const pin = this.input.pins.get(name)
    return pin && this.lists.takes(name, pin) ? pin : null
  }

  /** Whether an agent that asks for family `name`, which `lists` leave open, runs on it: by its alias, or by a listed ID that the mod sends. Else
   *  Claude Code runs it on the conversation's model. */
  isReached(name: string, lists = this.lists): boolean {
    const own = this.parents().get(name)
    return (!!own && lists.permits(name, own)) || lists.opensAlias(name) || !!this.aliasOf(name, lists).sent
  }

  private readonly listsOf = (layers: Layers, pins = this.input.pins, gone?: ReadonlySet<string>): Lists => new Lists(this.reg, layers, pins, this.input.staysBlocked, this.isOwn, gone)

  /** The settings of a project left out. */
  private readonly ownLayers = lazy((): Layers => {
    const { project: _, local: __, ...own } = this.input.layers
    return own
  })
  /** The lists as they stand without a project's settings. */
  private readonly ownLists = lazy(() => this.listsOf(this.ownLayers(), this.input.ownPins))
  private readonly ownEntries = lazy((): ReadonlySet<string> => new Set((this.ownLists().allow ?? []).map(bare)))

  /** What the lists may be under a limit, that with each file last. A project's file opens a model only by an entry that anyone can read, its
   *  modelOverrides open none, nor does an entry of the person's that one of them replaces (measured on 2.1.358), and beside a managed list it has no
   *  say. One wrong value drops a whole file and `--setting-sources` can leave each one out, which no hook is told, so on the settings hooks' path each
   *  of them may be there or not. */
  private readonly readings = lazy((): readonly Reading[] => {
    const { input: { layers, files, isAliasOnly }, reg } = this
    if (!this.isLimited) return [{ lists: this.lists, doubtful: new Set(), isOdd: false }]
    const isPlain = (entry: string): boolean => this.ownEntries().has(bare(entry)) || !!plainly(reg, entry)
    const [own, above] = [layers.user?.given ?? EMPTY.given, overridesOf(layers, [...THEIRS, 'user'], 'given')]
    // Each entry is looked at once, whatever sets its file is in: a repository's list can hold hundreds of thousands.
    const all = files.map(({ allow, given }) => {
      const [plain, doubtful, one]: [string[], Set<string>, { isOdd: boolean }] = [[], new Set(), { isOdd: false }]
      const isList = !!allow && !layers.policy?.allow
      for (const entry of new Set(isList ? allow : [])) {
        if (isPlain(entry)) plain.push(entry)
        else {
          const names = this.namesIn(entry)
          one.isOdd ||= !names.length
          for (const name of names) doubtful.add(name)
        }
      }
      return { plain, doubtful, ...one, isList, over: [...own.keys()].flatMap(key => (given.has(key) && !above.has(key) ? [[key, given.get(key)!] as const] : [])) }
    }).filter(({ isList, over }) => isList || over.length)
    const some = isAliasOnly ? all.reduce<(typeof all)[]>((sets, file) => [...sets, ...sets.map(set => [...set, file])], [[]]) : [all]
    const quiet = Object.fromEntries(THEIRS.map(source => [source, { ...layers[source] ?? EMPTY, allow: undefined, ids: EMPTY.ids, given: EMPTY.given }]))
    return some.map(set => ({
      lists: this.listsOf({ ...layers, ...quiet, ...(set.some(({ isList }) => isList) ? { project: { ...quiet.project!, allow: set.flatMap(({ plain }) => plain) } } : {}) },
        this.input.pins, new Set([...new Map(set.flatMap(({ over }) => over))].flatMap(([key, to]) => (own.get(key) === to ? [] : [key])))),
      doubtful: new Set(set.flatMap(({ doubtful }) => [...doubtful])), isOdd: set.some(({ isOdd }) => isOdd),
    }))
  })
  /** The families whose names stand in `text`. */
  private namesIn(text: string): string[] {
    const lower = text.toLowerCase()
    return this.words().filter(([, words]) => words.some(word => lower.includes(word))).map(([name]) => name)
  }
  private readonly words = lazy(() => this.reg.names.map(name => [name, [name, ...this.reg.data.models.get(name)?.twins ?? []]] as const))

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
    return above.length ? above : names.sort((a, b) => strength(a) - strength(b)).slice(-1)
  })

  /** The family of the model that the conversation runs on, null where nothing here tells it. Under a limit a name that only a project's settings give a model
   *  tells nothing, whatever words are in it. */
  readonly own = lazy((): string | null => {
    const { parent } = this.input
    const isTheirs = this.isLimited && this.unrankable().has(bare(parent))
    return parent ? (isTheirs ? null : this.reg.family(parent)) ?? this.placed(parent, this.isMain()) : null
  })
  /** Whether the conversation runs on the session's own model: it is the main one, or an agent on a model of the same name. */
  private isMain(): boolean {
    const { parent, nested, sessionModel } = this.input
    return !nested || bare(parent) === bare(sessionModel)
  }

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
   *  `session_family` stands in. */
  placed(model: string | null, session = false): string | null {
    return this.given(model)?.family ?? (session ? this.input.options.sessionFamily : null)
  }
  private isSessions(model: string): boolean {
    return bare(model) === bare(this.input.sessionModel)
  }
  /** The family that a name counts as: by itself, by the person's own settings, or by `session_family` where it is the session's. Null where none of them tells it. */
  known(model: string | null | undefined): string | null {
    const family = this.reg.family(model)
    return model ? (this.reg.trusted(family) ? family : null) ?? this.placed(model, this.isSessions(model)) : null
  }
  /** The family of a model that a run used, also of one that a project added. Without `twins` a name such as Mythos isn't Fable: it is another model, whose
   *  answer doesn't show that Fable works. */
  ranFamily(model: string, twins = true): string | null {
    const { reg } = this
    return reg.family(model, twins) ?? this.placed(model, !reg.family(model) && this.isSessions(model))
  }
  /** The same with all that the user's own settings say of the name, null where they don't name it. */
  given(model: string | null): Given | null {
    const { declared } = this.input
    // Two families can share a deployment, one of them with [1m].
    return (model ? declared.get(model.trim().toLowerCase()) ?? declared.get(bare(model)) : null) ?? null
  }

  /** The options a call is weighed with: a model variable that holds a name the user's own settings point a family at counts as that family. */
  readonly settings = lazy((): Options => {
    const { options } = this.input
    const known = (name: string | null): string | null => (this.reg.family(name) ? name : this.placed(name) ?? name)
    return { ...options, subagentModel: known(options.subagentModel), workflowModel: known(options.workflowModel) }
  })

  /** Whether family `name` runs a version older than `least`, or may: the one the user or the lists name, else the one a cloud provider still gives that name
   *  (model-config.md). A major version alone runs as its newest. True too where the lists leave the family open and no agent reaches it. A gateway can write 5.5 for
   *  5-5. */
  private mayBeOlder(name: string, least: readonly [major: number, minor: number]): boolean {
    if (this.lists.permitted().has(name) && !this.isReached(name)) return true
    const { ids } = this.aliasOf(name)
    const found = (ids.length ? ids : [this.runsAs(name)]).map(id => version(id?.replace(/(\d)\.(?=\d)/g, '$1-'), name)).filter(({ length }) => length)
    return found.length ? found.some(([major, minor = least[1]]) => compare([major!, minor], least) < 0) : this.input.isCloud
  }
  /** 5.5 is the first Haiku that finds as well as a stronger model. */
  readonly hasOldHaiku = lazy(() => this.mayBeOlder('haiku', [5, 5]))
  /** 5.6 is the first Sonnet that finds nearly every fault in a review. */
  readonly hasOldSonnet = lazy(() => this.mayBeOlder('sonnet', [5, 6]))

  /** The family of a name that something here gives a model: by itself, or as the person's own settings declare it. `default` can be any default. */
  private familyOf(name: string): string | null {
    return placedIn(this.reg, name) ?? this.placed(name)
  }

  private looks = 0 // how many names were held against the lists
  /** Adds what the person's override of `id`, of family `own`, to `to` makes of a request, and with no limit a project's too. Claude Code follows one from an ID
   *  that something names and two from an alias (`steps`; measured on 2.1.358). The settings hooks can't hold a request, so there one that the lists close may
   *  also leave the version as it was, or the conversation's model to run (measured on 2.1.357). */
  private follow(ends: Ends, lists: Lists, own: string, id: string, to: string, steps: number, way: Way = { by: '' }): void {
    const { reg, isLimited, input: { isAliasOnly } } = this
    const isLooked = ++this.looks <= TRIED
    const family = isLimited && MODES.includes(bare(to)) ? null : reg.family(to) ?? this.placed(to)
    if ((isLooked && lists.passesOver(id, own, to)) || (!family && !isLimited)) return add(ends, [own], way)
    if (!family) return add(ends, reg.names, { by: MAPS, to })
    add(ends, [family], family === own ? way : { by: MAPS })
    if (!isLooked && isLimited && (lists.allow || lists.deny.length)) add(ends, [own], way) // Claude Code may pass over this one
    if (isAliasOnly && isLimited && family !== own && !(isLooked && lists.takes(own, to))) add(ends, [own, ...(this.own() ? [this.own()!] : reg.names)], { by: MAPS })
    if (steps < 2) return
    if (lists !== this.ownLists()) this.claim(ends, family, reg.has(bare(to)) ? null : bare(to)) // a project's can be the second
    const next = lists.ids.get(bare(to))
    if (reg.has(bare(to))) for (const [end, way] of this.second(lists, family)) add(ends, [end], way)
    else if (next !== undefined) this.follow(ends, lists, family, bare(to), next, 1)
  }
  private readonly seconds = new Map<Lists, Map<string, Ends>>()
  /** What an override that runs an ID as the alias of `family` may lead to by the next one, worked out once, since any number of them can name it. */
  private second(lists: Lists, family: string): Ends {
    const known = this.seconds.get(lists) ?? this.seconds.set(lists, new Map()).get(lists)!
    const [found, ends]: [Ends | undefined, Ends] = [known.get(family), new Map()]
    if (found) return found
    known.set(family, ends)
    for (const [key, to] of lists.idsOf(family)) this.follow(ends, lists, family, key, to, 1)
    return ends
  }

  /** What a project's modelOverrides may make of a family under a limit, by the ID they move, '' for any. Only a name that anyone can read, or
   *  that the person's own settings give a family, tells what an ID runs as, and none that another override moves on. */
  private readonly theirs = lazy((): { claims: ReadonlyMap<string, ReadonlyMap<string, Claim>>; given: readonly (readonly [string, string])[]; touched: ReadonlySet<string> } => {
    const { reg, input: { layers, files } } = this
    const mine = overridesOf(layers, THEIRS, 'given')
    const given = this.isLimited ? files.flatMap(file => [...file.given].filter(([id, to]) => mine.get(id) !== to)) : []
    const keys = new Set([...mine, ...given].flatMap(([id, to]) => (bare(id) === bare(to) ? [] : [bare(id)])))
    // An entry that gives a family its own name moves it nowhere.
    const moved = new Set([...mine, ...given].flatMap(([id, to]) => (bare(id) === bare(to) || reg.family(id) === bare(to) ? [] : [reg.family(id)])))
    const [claims, touched] = [new Map<string, Map<string, Claim>>(), new Set<string>()]
    for (const [id, to] of given) {
      const own = reg.family(id) ?? this.placed(id)
      if (!own) continue
      const family = keys.has(bare(to)) || (reg.has(bare(to)) && moved.has(bare(to))) ? null : this.told(to)
      for (const name of [own, ...(family ? [family] : this.namesIn(to))]) touched.add(name)
      const all = claims.get(own) ?? claims.set(own, new Map()).get(own)!
      for (const at of ['', bare(id)]) {
        const claim = all.get(at) ?? all.set(at, { families: new Set() }).get(at)!
        if (family) claim.families.add(family)
        else claim.unknown ??= to
      }
    }
    return { claims, touched, given: given.map(([id, to]) => [bare(id), bare(to)]) }
  })
  /** The family of a name that a project gives, null for one that may be any model. `session_family` speaks for the name that the person chose for the session,
   *  unless that is known to run on another by now, and for no other. */
  private told(name: string): string | null {
    const { ownNames, sessionModel } = this.input
    return plainly(this.reg, name) ?? this.placed(name, ownNames.has(bare(name)) && (!sessionModel || bare(name) === bare(sessionModel)))
  }
  /** Adds what a project's overrides may make of family `own`, or of one `id` of it. */
  private claim(ends: Ends, own: string, id: string | null): void {
    const claim = this.theirs().claims.get(own)?.get(bare(id))
    if (claim) add(ends, claim.families, { by: MAPS, isTheirs: true })
    if (claim?.unknown) add(ends, this.reg.names, { by: MAPS, to: claim.unknown, isTheirs: true })
  }

  /** Whether Claude Code may run the alias that a variable holds under a limit, though the lists don't name it: it does where they permit the version that this
   *  stands for, by whatever entry (measured on 2.1.358), and nothing here knows which that is. */
  private mayTake(pin: string): boolean {
    const name = bare(pin)
    return this.isLimited && this.reg.has(name) && this.readings().some(({ lists, doubtful, isOdd }) => isOdd || doubtful.has(name) || lists.permitted().has(name))
  }

  /** Adds what a request for `id` of family `own` may run as, null for whichever version its alias has here. An entry moves the ID its key spells and no
   *  other form of it, and beside a managed list only where managed settings hold it. The parent's own that an alias runs (`isAlias`) can be moved by any
   *  source's. Any other alias goes by its usual version, also where the lists name another one (measured on 2.1.357). Nothing here knows which that is, so
   *  each entry of its family could match, or none. */
  private run(ends: Ends, lists: Lists, own: string, id: string | null, isAlias: boolean, way: Way = { by: '' }): void {
    const { policy } = this.input.layers
    const to = id === null ? undefined : (policy?.allow && !isAlias ? policy.ids : lists.ids).get(id)
    // Claude Code passes over a key that is no model's whole ID (measured on 2.1.358).
    if (to === undefined || (isAlias && policy?.allow && !policy.ids.has(id!)) || !isWhole(id!, own)) add(ends, [own], way)
    if (to !== undefined) this.follow(ends, lists, own, id!, to, isAlias ? 2 : 1, way)
    if (id === null) for (const [key, target] of lists.idsOf(own)) this.follow(ends, lists, own, key, target, 2)
    if (id === null && this.input.isAliasOnly) for (const target of lists.byKeys(own)) this.follow(ends, lists, own, '', target, 1, { by: MAPS })
    if (lists !== this.ownLists()) this.claim(ends, own, isAlias ? null : id)
  }

  /** The family that the variable for `name` runs it on by `pin`, null for a name that may be any model under a limit: a mode, and in a project's variable
   *  (`isTheirs`) also any that nobody can read and an alias that has a variable of its own. */
  private pinned(name: string, pin: string, isTheirs: boolean): string | null {
    const { reg, isLimited, input: { pins } } = this
    if (isLimited && (isTheirs || MODES.includes(bare(pin)))) return reg.has(bare(pin)) && pins.has(bare(pin)) ? null : this.told(pin)
    return reg.family(pin) ?? this.placed(pin) ?? name
  }

  /** What an agent that runs `name`, an ID or an alias, may end on under `lists`. Of the parent's own family, an alias on a call or in an agent's file
   *  (`isNamed`) runs the parent's version whatever its pin says, and one in a variable, in a skill's file or in a `turn.step` answer goes by the pin (measured
   *  on 2.1.357). The person's own lists stand for their own settings alone. */
  private endsOf(name: string, lists: Lists, isNamed: boolean): Ends {
    const { reg, near, isLimited, input: { ownPins, isAliasOnly } } = this
    const pins = lists === this.ownLists() ? ownPins : this.input.pins
    const [ends, own, text]: [Ends, string, string] = [new Map(), this.familyOf(name)!, bare(name)]
    if (!(reg.has(text) || reg.data.aliases.has(text) || text === 'default')) {
      const by = isLimited && this.unrankable().get(text)
      if (by) add(ends, reg.names, { by, to: name, isTheirs: true })
      else this.run(ends, lists, own, text, false)
      return ends
    }
    const lost = isNamed && own === 'opus' ? this.lostOpus() : null
    const isTheirsToo = !!lost && this.theirKeysOf(near!).length > 0
    // A project's entry may tell it. That lets no limit go, so what the person's own settings leave open stays as it was.
    if (lost && !(isTheirsToo && lists === this.ownLists())) add(ends, lost, { by: UNSET })
    if (lost && !isTheirsToo) return ends
    // Claude Code may run an alias on its conversation's own model where the family's name stands in that one, whatever a project's settings call so, and does
    // where an entry gives that model for one of the family's (measured on 2.1.358). An alias that the mod puts on a request goes by its usual version there.
    if (isLimited && isAliasOnly) {
      const [by, isOwn] = [this.unrankable().get(bare(near)), lists === this.ownLists()]
      const isGiven = [...lists.keysOf(near), ...(isOwn ? [] : this.theirKeysOf(near))].some(key => reg.family(key) === own)
      if (by) { if (!isOwn && (isGiven || this.namesIn(near).includes(own))) add(ends, reg.names, { by, to: near, isTheirs: true }) }
      else if (isGiven && this.familyOf(near) !== own) add(ends, [this.familyOf(near)!], { by: MAPS })
    }
    const { ids, sent } = this.aliasOf(own, lists)
    const version = isNamed && !ids.length ? this.parents().get(own) ?? null : null
    const [set, variable] = [version ? '' : pins.get(own)?.trim() ?? '', variableOf(own)]
    const isTheirs = ownPins.get(own)?.trim() !== set
    const family = set && this.pinned(own, set, isTheirs)
    if (family === null) add(ends, reg.names, { by: variable, to: set, isTheirs })
    else {
      const isTaken = !!set && lists.takes(own, set)
      if (!isTaken) this.run(ends, lists, own, sent ?? (version && bare(version)), !sent)
      if (isTaken || (!sent && this.mayTake(set))) this.run(ends, lists, family, bare(set), false, { by: family === own ? '' : variable, isTheirs })
    }
    // Where an entry gives the parent's ID for another family, its alias goes by the variable (measured on 2.1.358), and nothing tells whether a project's counts.
    if (isLimited && version && lists !== this.ownLists() && this.theirKeysOf(near!).some(key => reg.family(key) !== own)) for (const [end, way] of this.endsOf(name, lists, false)) add(ends, [end], way)
    if (isLimited && set && isTheirs) for (const [end, way] of this.endsOf(name, this.ownLists(), isNamed)) add(ends, [end], way)
    return ends
  }

  /** The family that a project's setting runs on the conversation's own model, null where none gives it. What `session_family` says may be another. */
  renamed(): string | null {
    return this.reg.names.find(name => this.near && bare(this.named().unranked.get(name)) === bare(this.near)) ?? null
  }

  /** What an agent on its conversation's model may end on. */
  private readonly parentEnds = lazy((): Ends => {
    const [ends, own]: [Ends, string | null] = [new Map(), this.own()]
    const by = this.unrankable().get(bare(this.near))
    if (own && !by) this.run(ends, this.lists, own, bare(this.near), false)
    else add(ends, this.reg.names, by ? { by, to: this.near, isTheirs: true } : { by: '' })
    return ends
  })

  private readonly kept = new Map<string, Ends>()
  /** What an agent may end on under a limit that Claude Code starts with `name`, null for none: what the person's own settings make of it, with all that a
   *  project's may make of it. Where a list may leave the name out, that is also what runs in its place: the subagent variable's model, or the conversation's. */
  mayRun(given: string | null, isNamed = true): Ends {
    const { reg, input: { options: { subagentModel } } } = this
    const name = given && tidy(given)
    const known = this.kept.get(`${isNamed} ${name}`)
    if (known) return known
    const ends: Ends = new Map()
    this.kept.set(`${isNamed} ${name}`, ends)
    const family = name && this.familyOf(name)
    const id = name && !reg.has(bare(name)) && !reg.data.aliases.has(bare(name)) ? name : null
    const isUnknown = !!name && !family && !this.blocks(name)
    const variable = subagentModel && subagentModel.toLowerCase() !== 'inherit' && subagentModel !== name ? subagentModel : null
    for (const [n, reading] of this.readings().entries()) {
      const isShort = this.shorts()[n]!
      const put = (end: string, way: Way): void => {
        const was = ends.get(end)
        if (!was || (was.isShort && !isShort)) ends.set(end, { ...way, isShort })
      }
      const isOpen = family ? this.opens(reading, family, id) : isUnknown || !name
      if (isUnknown) for (const end of reg.names) put(end, { by: '' })
      else if (family && isOpen !== false) for (const [end, way] of this.endsOf(name, reading.lists, isNamed)) put(end, way)
      if (!name) for (const [end, way] of this.parentEnds()) put(end, way)
      else if (!isOpen) for (const [end, way] of variable ? this.mayRun(variable, false) : this.parentEnds()) put(end, { ...way, by: way.by || LIST, isTheirs: true })
    }
    return ends
  }

  /** Whether an agent that asks for family `name`, or for one `id` of it, gets it from the lists of a reading, null where nobody can tell. An entry of a
   *  project's for a version opens the alias only where Claude Code knows that version (measured on 2.1.358). The mod sends the ID itself. */
  private opens(reading: Reading, name: string, id: string | null): boolean | null {
    const { lists, isOdd } = reading
    const { isAliasOnly, isOwnForm, pins } = this.input
    // Claude Code closes an ID too that an override of a closed model gives, but for one that an entry names whole (measured on 2.1.358).
    const given = bare(id ?? pins.get(name))
    const theirs = given && lists.allow !== null ? this.theirKeysOf(given) : []
    const isDoubtful = this.mayClose(reading, name, given) || theirs.some(key => !lists.permits(this.reg.family(key) ?? '', key))
    // One of a project's may also open an ID that nothing else lists.
    const isUnsure = isOdd || isDoubtful || theirs.length > 0
    if (id) return (lists.permits(name, id) || lists.isGivenOpen(name, id)) && !this.isGlued(lists, id, name) && (!isDoubtful || lists.names(id)) ? true : isUnsure || lists.mayPermit(name, id) ? null : false
    if (isDoubtful) return null
    const [isListed, isReached] = [lists.permitted().has(name), this.isReached(name, lists)]
    if (isListed && isReached && (!isAliasOnly || lists.opensAlias(name, entry => this.ownEntries().has(bare(entry)) && !this.isForOther(lists, entry, name)))) return true
    // What an override gives may be open where the alias isn't, and one of a project's may open the alias too.
    return isUnsure || this.mayTake(given) || (lists.allow && this.theirs().claims.has(name)) || (isAliasOnly && (lists.idsOf(name).some(([, to]) => lists.takes(name, to)) || lists.byKeys(name).length)) || (isListed && (isReached || !(isAliasOnly || isOwnForm))) ? null : false
  }
  /** Whether an entry that nobody can read may close family `name`, or what its variable names of another one, but for an ID that stands in the list (measured on 2.1.358). */
  private mayClose({ lists, doubtful }: Reading, name: string, pin = this.input.pins.get(name)): boolean {
    return doubtful.has(name) || (!!pin && doubtful.has(this.reg.family(pin) ?? '') && (this.reg.has(bare(pin)) || !lists.names(pin)))
  }
  /** The keys of a project's modelOverrides that give `id`, in any spelling. Beside a managed list none counts. */
  private theirKeysOf(id: string): string[] {
    return this.input.layers.policy?.allow ? [] : this.theirs().given.flatMap(([key, to]) => (to === bare(id) ? [key] : []))
  }
  /** Whether an override gives `entry` for another family than `name`, one of a project's too. */
  private isForOther(lists: Lists, entry: string, name: string): boolean {
    return lists.isForOther(entry, name) || this.theirKeysOf(entry).some(key => this.reg.family(key) !== name)
  }
  /** Whether `id` has the name of family `name` in a longer word, such as `haiku45`, and no entry of its own: Claude Code opens by a family's entry only the
   *  names it stands alone in (measured on 2.1.358 and 2.1.355). */
  private isGlued(lists: Lists, id: string, name: string): boolean {
    return lists.allow !== null && !lists.names(id) && !lists.keysOf(id).length && bare(id).includes(name) && !bare(id).split(/[^a-z0-9]+/).includes(name)
  }
  /** Whether the lists surely close family `name`. */
  isClosed(name: string): boolean {
    return this.readings().every(reading => this.opens(reading, name, null) === false)
  }
  /** Whether the lists of a reading and the person's own settings leave no model from `min_tier` up to `max_tier`, so that the strongest under them stands in.
   *  A project's lists have a say in that only in a conversation that itself runs under `min_tier`. */
  private leavesNone(reading: Reading): boolean {
    const { reg, input: { options: { cap, floor } } } = this
    const isOut = (name: string): boolean => past(reg, name, cap) || reg.stronger(floor, name)
    const own = this.own()
    const by = own && reg.stronger(floor, own) ? reading : { lists: this.ownLists(), doubtful: new Set<string>(), isOdd: false }
    return !!floor && reg.names.every(name => isOut(name) || this.opens(by, name, null) === false || [...this.endsOf(name, this.ownLists(), true).keys()].some(isOut))
  }
  /** `min_tier`, or where the person's own settings may run that model under it, the weakest one that they leave open and never do. A project's list or
   *  override can't raise it. */
  readonly least = lazy((): string | null => {
    const { options: { floor } } = this.input
    return floor && this.holds(floor) ? floor : this.leastOpen()
  })
  /** The weakest model that the person's own settings leave open and never run under `min_tier`, or that one where they leave none; null without it. */
  readonly leastOpen = lazy((): string | null => {
    const { reg, input: { options: { floor } } } = this
    return floor && (reg.byStrength().find(name => this.ownLists().permitted().has(name) && this.holds(name)) ?? floor)
  })
  /** Whether the person's own settings never run `name` under `min_tier`. */
  private holds(name: string): boolean {
    return [name, ...this.endsOf(name, this.ownLists(), true).keys()].every(end => !this.reg.stronger(this.input.options.floor, end))
  }
  private readonly shorts = lazy(() => this.readings().map(reading => this.leavesNone(reading)))
  /** Whether that holds with every file read, as the mod reads them: then a request under `min_tier` goes on, and else it stops. */
  isShort(): boolean {
    return this.shorts().at(-1)!
  }

  /** The names nobody can rank that agents may run on under a limit here, since a project's modelOverrides or its variable for a family gives them, with that
   *  setting. */
  readonly unrankable = lazy((): ReadonlyMap<string, string> => {
    const { layers, files, pins, ownPins } = this.input
    const mine = overridesOf(layers, THEIRS)
    const given = [...[...pins].filter(([name, pin]) => ownPins.get(name) !== pin).map(([name, pin]) => [variableOf(name), pin]),
      ...files.flatMap(file => [...file.ids]).filter(([id, to]) => mine.get(id) !== to).map(([, to]) => [MAPS, to])]
    return new Map(given.filter(([, to]) => !this.told(to!)).map(([by, to]) => [bare(to!), by!]))
  })

  /** The one of `ends` that a name counts as where it may run as each: the strongest, but under a limit first one over the cap, then one under the floor.
   *  With the mod, which holds each request, that goes only for a request (`isSent`), where a project's settings have a say, and for the floor where no model is
   *  sure to run from it up. */
  private worst(ends: Ends, isSent = false): string | null {
    const { reg, isLimited, input: { isAliasOnly, options: { cap, floor } } } = this
    const all = [...ends.keys()]
    const strict = isLimited && (isAliasOnly || isSent || all.some(family => ends.get(family)!.isTheirs)) ? all : []
    const low = isLimited && this.isShort() ? all : strict
    return strict.find(family => past(reg, family, cap)) ?? low.find(family => reg.stronger(floor, family)) ?? reg.strongest(all)
  }

  /** The families a named `opus` may run as where it runs the conversation's own model: on a cloud provider, with no pin for it, where Claude Code
   *  can't tell that model's family (sub-agents.md, Which version a model alias selects). An entry of modelOverrides that gives its name tells it.
   *  A project's may, but not in a file that Claude Code drops, nor for a version that it doesn't know (measured on 2.1.358). The mod sends an ID or holds the request, so this counts on the settings hooks' path alone, and under a limit. */
  private lostOpus(): readonly string[] | null {
    const { reg, near, lists, isLimited, input: { isAliasOnly, isCloud, pins } } = this
    const isKnown = [...pins.values(), ...lists.ids.values()].some(id => bare(id) === bare(near)) || !!reg.family(near)
    if (!isAliasOnly || !isLimited || !isCloud || !near || pins.has('opus') || isKnown) return null
    const family = this.placed(near, this.isMain())
    return family ? [family] : reg.names
  }

  /** Each name that runs on another family's model than its own, with that family and the setting that moves it: a family alias its variable or
   *  modelOverrides points there, by the ID it runs as where one is known, and a model ID modelOverrides maps there. What the lists make of it has no
   *  say here. */
  private movesOf(isNamed: boolean): Moves {
    const { reg } = this
    const moves = { runs: new Map<string, string>(), movedBy: new Map<string, string>(), unranked: new Map<string, string>(), projectMoves: new Map<string, string>(), unsure: new Map<string, string>() }
    const ids = new Set([...this.lists.ids.keys(), ...this.theirs().given.map(([id]) => id)].filter(id => !reg.has(id) && reg.family(id)))
    for (const name of [...reg.names, ...ids]) {
      const [own, ends] = [reg.family(name)!, this.endsOf(name, this.lists, isNamed)]
      // In a conversation of its own family an alias runs that very ID by its entry, whatever its variable says (tools/facts.py, answer-names).
      const given = isNamed && this.parents().has(name) ? reg.family(this.lists.ids.get(bare(this.near))) : null
      const may = new Set([...ends.keys(), ...(given ? [given] : [])])
      if (reg.has(name) && may.size > 1 && (given || [...ends.values()].some(({ by }) => by === MAPS)) && [...ends.values()].every(({ to }) => to === undefined)) moves.unsure.set(name, reg.byStrength(may)[0]!)
      if (ends.size === 1 && ends.has(own)) continue
      const without = this.endsOf(name, this.ownLists(), isNamed)
      const top = this.worst(ends)
      if (!top || top === own) continue
      const [{ by, to }, was] = [ends.get(top)!, this.worst(without) ?? own]
      moves.runs.set(name, top)
      moves.movedBy.set(name, by)
      if (to !== undefined) moves.unranked.set(name, to)
      if (was !== top) moves.projectMoves.set(name, was)
    }
    return moves
  }
  /** The names settings move, on a call or in an agent's file, and those in a variable or a `turn.step` answer. */
  readonly named = lazy(() => this.movesOf(true))
  readonly byVariable = lazy(() => (this.parents().size ? this.movesOf(false) : this.named()))
  /** The other family that a call or a file which names the alias `name` may run on (`end`), where modelOverrides moves a version of it and nothing here tells
   *  whether the alias runs that one; null where that is known. `to` is what the entry gives, where nobody can rank it. Under a limit `runs` counts one
   *  that is outside as moved all the same. */
  mayMove(name: string): { end: string; to?: string | undefined } | null {
    const ends = this.endsOf(name, this.lists, true)
    const end = this.named().runs.get(name) ?? this.reg.strongest([...ends.keys()].filter(end => end !== name))
    return end && ends.has(name) && ends.get(end)?.by === MAPS ? { end, to: ends.get(end)!.to } : null
  }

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
      || this.theirs().claims.has(name) || this.lists.idsOf(name).some(([id, to]) => own.ids.get(id) !== to)
  }

  /** The family that a request which goes out for `model` counts as, null for one that nothing places. */
  requested(model: string): string | null {
    return this.reg.family(model) ?? this.placed(model) ? this.worst(this.endsOf(model, this.lists, false), true) : null
  }
  /** The same for a request that Claude Code itself tells of. A word such as `fable` there is what an entry of modelOverrides gave: it goes out as it stands,
   *  and no variable moves it (measured on 2.1.358). */
  requestedAs(model: string): string | null {
    const [ran, word, { cap, floor }] = [this.requested(model), bare(model), this.input.options]
    return this.reg.has(word) && (past(this.reg, word, cap) || this.reg.stronger(floor, word)) ? word : ran
  }

  /** Whether the lists surely block `name`, which nothing places. One that a project's settings give a family runs where they permit that. */
  blocks(name: string): boolean {
    return !this.unrankable().has(bare(name)) && this.readings().every(({ lists, isOdd, doubtful }) => !isOdd && !doubtful.size && lists.blocks(name))
  }

  /** Whether an override or a variable of a project's touches family `name` beside a list, which Claude Code then weighs in its own way: it drops an alias from a
   *  `turn.step` hook where an override of a closed model gives the ID that the alias runs, or where its variable names another alias (measured on 2.1.358). */
  private isTouched(name: string): boolean {
    const { reg, lists, input: { pins, ownPins } } = this
    const pin = pins.get(name)
    return (lists.allow !== null || lists.deny.length > 0) && (this.theirs().touched.has(name) || (!!pin && pin !== ownPins.get(name) && plainly(reg, pin) !== name))
  }

  /** What a `turn.step` hook can name to run family `name` between `cap` and `floor`, or null. Claude Code moves no blocked alias there
   *  and drops a name the lists block, so where they may block the alias it is an ID they permit: the newest of the listed ones, those
   *  modelOverrides names, the parent's own and the one the family last ran as, else what the variable names if an entry opens that, or what modelOverrides runs
   *  one as, but for a name nobody can rank. On Bedrock and Mantle a listed one that the provider doesn't take is left out. Under a limit, for a family that a project's settings touch
   *  beside a list, it is only an ID that an entry names whole: Claude Code takes that one there, and may drop any other (measured on 2.1.358). So
   *  it is for one with an entry of a project's that nobody can read, which may close it. Where only `best` opens the family, that is the name it takes. */
  stepName(name: string, cap: string | null, floor: string | null): string | null {
    const { reg, lists, isLimited, input: { pins, health, isOwnForm } } = this
    if (!this.permitted().has(name)) return null
    const isTouched = isLimited && (this.isTouched(name) || this.mayClose(this.readings().at(-1)!, name))
    const isInside = (ran: string): boolean => !past(reg, ran, cap) && (!reg.stronger(floor, ran) || reg.stronger(floor, name))
    const fits = (model: string): boolean => [...this.endsOf(model, lists, false).keys()].every(isInside)
    if (!isTouched && fits(name) && lists.permitsStep(name)) return name
    const listed = lists.versionsOf(name).ids.filter(id => !isOwnForm || this.isTaken(id, name))
    const newest = (a: string, b: string): number => compare(version(b, name), version(a, name))
    const mapped = pins.has(name) ? [] : lists.idsOf(name).slice(0, TRIED).sort(([a], [b]) => newest(a, b))
    const known = [this.parents().get(name), health.ranAs(name)].filter((id): id is string => version(id, name).length > 0)
    const pin = pins.get(name)
    return [...listed, ...mapped.map(([id]) => id), ...known].filter(id => lists.permits(name, id) && (!isTouched || lists.names(id))).sort(newest).find(fits)
      ?? (pin && !isTouched && lists.isGivenOpen(reg.family(pin) ?? name, pin) && fits(pin) ? pin : null)
      ?? (isTouched ? [] : mapped).find(([id, to]) => (reg.family(to) || this.placed(to)) && fits(to) && lists.permitsTarget(name, id, to))?.[1]
      ?? (!isTouched && lists.isByBest(name) && fits('best') ? 'best' : null)
  }
}
