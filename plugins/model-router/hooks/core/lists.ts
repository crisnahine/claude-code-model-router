// availableModels, deniedModels, modelOverrides and the effort settings, as Claude Code applies them over every settings source.
import { bare, claudeForm, compare, escaped, familyIn, formOf, isOlder, version } from './ids'
import { DEFAULT_EFFORT, EFFORTS, highest, lowest } from './levels'
import type { Registry } from './registry'
import { asText, isDict } from './text'
import type { Dict } from './text'

export type Source = 'policy' | 'user' | 'project' | 'local' | 'flag'
/** Settings precedence, highest first (https://code.claude.com/docs/en/settings.md#settings-precedence). */
export const PRECEDENCE: readonly Source[] = ['policy', 'flag', 'local', 'project', 'user']
/** The sources a repository can write. */
export const THEIRS = ['project', 'local'] as const
const JOINED: readonly Source[] = ['user', 'project', 'local', 'flag'] // the order Claude Code joins their lists in
export const MODES = ['best', 'opusplan', 'default'] // aliases with no family of their own
const OPENED: Readonly<Record<string, string>> = { best: 'opus', opusplan: 'sonnet' } // the alias an allow entry for one opens, at its newest version
/** The setting that may run an alias on its conversation's model, as `movedBy` names it. */
export const LIST = 'availableModels'
export const MAPS = 'modelOverrides'
export const UNSET = 'the unset ANTHROPIC_DEFAULT_OPUS_MODEL' // which takes a named `opus` to the conversation's own model on a cloud provider
/** The keys of a settings file that choose an agent's model or effort. `isMove`: a project's can run a name on another model. `isWhole`: of several managed
 *  sources the highest that sets it counts alone. `isUsual`: it is the effort where nothing else gives one, and holds no other to it. */
export const KEYS: Readonly<Record<string, { isMove?: true; isWhole?: true; isUsual?: true }>> = {
  [LIST]: { isMove: true, isWhole: true }, [MAPS]: { isMove: true, isWhole: true }, fallbackModel: { isWhole: true },
  availableModelsMatch: {}, deniedModels: {}, modelSettings: {}, maxEffortLevel: {}, lockedEffortLevel: {}, effortLevel: { isUsual: true },
}
export const keysOf = (kind: 'isMove' | 'isWhole' | 'isUsual'): string[] => Object.keys(KEYS).filter(key => KEYS[key]![kind])
const [ENTRIES, CHARS] = [200, 200]
/** The IDs of one family that modelOverrides, or a list, may name for a look at each: a repository's can name any number. */
export const TRIED = 200
// effortLevel and lockedEffortLevel take no "max".
const LEVELS_OF = { maxEffortLevel: EFFORTS, effortLevel: EFFORTS.slice(0, 4), lockedEffortLevel: EFFORTS.slice(0, 4) }
type Efforts = Partial<Record<keyof typeof LEVELS_OF, string>>
/** The variables and the settings that choose which server gets a request and which account pays, none of which names a model. */
const ACCOUNT = /^(?:ANTHROPIC_(?!\w*MODEL)\w+|CLAUDE_CODE_(?:USE_(?:ANTHROPIC_\w+|BEDROCK|FOUNDRY|GATEWAY|MANTLE|VERTEX)|SKIP_\w+_AUTH|OAUTH_\w+|API_KEY_FILE_DESCRIPTOR|CLIENT_(?:CERT|KEY)|EXTRA_BODY)|(?:AWS|AZURE|GOOGLE|VERTEX_REGION)_\w+|GCLOUD_PROJECT|CLOUD_ML_REGION|\w+_PROXY)$/i
const HELPERS = ['apiKeyHelper', 'awsAuthRefresh', 'awsCredentialExport', 'gcpAuthRefresh', 'proxyAuthHelper']

export type Layer = Efforts & {
  allow?: string[]
  deny?: string[]
  exact: boolean
  fallback?: string[]
  ids: Map<string, string> // modelOverrides
  given: Map<string, string> // the same with the keys that match no ID
  account: Map<string, string> // what sets the server and the account of a request
  models: Map<string, Efforts> // modelSettings
}
export type Layers = Partial<Record<Source, Layer>>

/** What `make` gives, worked out once, as it is first asked for. */
export const lazy = <T>(make: () => T): (() => T) => {
  let kept: { value: T } | undefined
  return () => (kept ??= { value: make() }).value
}

/** `items` by the family each belongs to. */
function byFamily<T>(items: Iterable<T>, familyOf: (item: T) => string | null): ReadonlyMap<string | null, readonly T[]> {
  const found = new Map<string | null, T[]>()
  for (const item of items) {
    const family = familyOf(item)
    const others = found.get(family)
    if (others) others.push(item)
    else found.set(family, [item])
  }
  return found
}

/** Whether `entry` permits every version of family `name`. A deployment's name with the family's in it permits none but itself. */
const isAlias = (entry: string, name: string): boolean => [name, `claude-${name}`].includes(bare(entry))
/** Whether an entry has the form of the Claude API. */
const isApi = (entry: string): boolean => formOf(entry) === ''
/** Whether an allow entry turns off the one that is the name of family `name`: a hyphen or nothing follows where that name first stands in it
 *  (measured on 2.1.358). */
function narrows(entry: string, name: string): boolean {
  const [text, at] = [bare(entry), bare(entry).indexOf(name)]
  return at >= 0 && text !== name && ['', '-'].includes(text.charAt(at + name.length))
}

/** Whether `entry` is `name` or, up to a hyphen, its start: any with `prefix`, else only what a date follows. */
const starts = (entry: string, name: string, prefix: boolean): boolean => name === entry || (name.startsWith(`${entry}-`) && (prefix || /^\d{8}$/.test(name.slice(entry.length + 1))))
/** Whether one of two names may stand for the other. */
function isLike(entry: string, name: string): boolean {
  const [one, other] = [bare(entry), bare(name)]
  const holds = (part: string, whole: string, start: string): boolean => new RegExp(`${start}${escaped(part)}($|[-@:._/])`).test(whole)
  return !!one && !!other && (holds(one, other, '(^|[./:])') || holds(other, one, '[./:]'))
}

const listed = (raw: unknown[]): string[] => raw.filter((e): e is string => typeof e === 'string').map(e => e.trim()).filter(e => e)
/** The models of a fallbackModel chain, which a repository can write, cut to the cap: with fewer of them an agent stops sooner. */
const cut = (raw: unknown[]): string[] => listed(raw).filter(e => e.length <= CHARS).slice(0, ENTRIES)

const efforts = (raw: Dict): Efforts => Object.fromEntries(Object.entries(LEVELS_OF).filter(([key, levels]) => levels.includes(raw[key] as string)).map(([key]) => [key, raw[key]]))

/** One source's settings cut to the keys read here, each right-shaped. A bad key counts as unset, but a managed availableModels that is no
 *  list allows nothing. */
export function layerOf(raw: Dict, policy: boolean): Layer {
  const { availableModels: allow, deniedModels: deny, availableModelsMatch: match, modelOverrides: map, modelSettings } = raw
  const given = new Map<string, string>()
  for (const [key, to] of Object.entries(isDict(map) ? map : {})) if (key && typeof to === 'string' && to.trim()) given.set(key, to.trim())
  // Claude Code matches a key as written with the plain ID, so one with a capital, a space, a [1m] or a provider's form maps nothing (measured on 2.1.358).
  const ids = new Map([...given].filter(([key]) => /^claude-[a-z0-9-]+$/.test(key)))
  const account = [...Object.entries(isDict(raw.env) ? raw.env : {}).filter(([name]) => ACCOUNT.test(name)), ...HELPERS.filter(key => key in raw).map(key => [key, raw[key]] as const)]
  const models = Object.entries(isDict(modelSettings) ? modelSettings : {}).filter(([key]) => key.length <= CHARS).slice(0, ENTRIES)
  return {
    // Never cut, since any entry can turn off another one.
    ...(Array.isArray(allow) ? { allow: listed(allow) } : policy && 'availableModels' in raw ? { allow: [] } : {}),
    // Claude Code drops a [1m] anywhere in one (measured on 2.1.358).
    ...(Array.isArray(deny) ? { deny: listed(deny.map(e => (typeof e === 'string' ? e.replace(/\[1m\]/gi, '') : e))) } : {}),
    exact: (match ?? 'prefix') !== 'prefix', // Claude Code takes any other value as "exact"
    ...(Array.isArray(raw.fallbackModel) ? { fallback: cut(raw.fallbackModel) } : {}),
    ids, given, account: new Map(account.map(([name, value]) => [name, asText(value) ?? typeof value])),
    models: new Map(models.map(([key, value]) => [key, efforts(isDict(value) ? value : {})])), ...efforts(raw),
  }
}

/** A source that sets nothing. */
export const EMPTY: Layer = layerOf({}, false)

/** modelOverrides, or what sets the account, over the given sources, a key the higher source sets taking its value. */
export function overridesOf(layers: Layers, skip: readonly Source[] = [], of: 'ids' | 'given' | 'account' = 'ids'): Map<string, string> {
  const found = new Map<string, string>()
  for (const source of [...PRECEDENCE].reverse()) if (!skip.includes(source)) for (const [key, value] of layers[source]?.[of] ?? []) found.set(key, value)
  return found
}

export class Lists {
  readonly allow: readonly string[] | null // null: no source sets availableModels
  readonly deny: readonly string[]
  readonly exact: boolean
  readonly layers: Layers
  readonly ids: ReadonlyMap<string, string>
  private readonly reg: Registry
  private readonly pins: ReadonlyMap<string, string> // family: its ANTHROPIC_DEFAULT_<FAMILY>_MODEL
  private readonly staysBlocked: boolean // what SetupInput says of the provider
  private readonly isOwn: (entry: string) => boolean // whether an entry has the form of the provider's own IDs
  private readonly gone: ReadonlySet<string> // the keys of modelOverrides that open nothing, since a project's settings give them something else

  /** A policy list applies alone, else the others join; deniedModels and availableModelsMatch count only in policy. */
  constructor(reg: Registry, layers: Layers, pins: ReadonlyMap<string, string>, staysBlocked: boolean, isOwn = isApi, gone: ReadonlySet<string> = new Set()) {
    const { policy } = layers
    const joined = JOINED.flatMap(source => (layers[source]?.allow ? [layers[source].allow] : []))
    const allow = policy?.allow ?? (joined.length ? joined.flat() : null)
    this.exact = !!policy?.exact
    this.allow = allow && this.exact ? allow.filter(e => !MODES.includes(bare(e))) : allow
    this.deny = policy?.deny ?? []
    this.layers = layers
    this.ids = overridesOf(layers)
    this.reg = reg
    this.pins = pins
    this.staysBlocked = staysBlocked
    this.isOwn = isOwn
    this.gone = gone
  }

  /** Whether `entry` opens the alias of family `name` whatever version that runs: the family's own name, and where the provider's own form stands before
   *  it, `claude-` and that name or, but under an exact match, `claude` alone. In the Claude API's form both open it on any provider where an override moves an
   *  ID of the family (measured on 2.1.358). */
  private isOpening(entry: string, name: string): boolean {
    const [text, form] = [bare(entry), formOf(`${bare(entry)}-`)]
    const isBroad = !this.exact && [`${form}claude`, `${form}claude-${name}`].includes(text)
    return text === name || (this.isOwn(`${text}-`) ? isBroad || (!form && text === `claude-${name}`) : isBroad && !form && !!this.mapped().get(name)?.length)
  }

  /** The allow entries as Claude Code applies them: without a family's own name where another entry turns it off. */
  private readonly effective = lazy((): readonly string[] => {
    const all = this.allow ?? []
    const off = new Set(this.reg.names.filter(name => all.some(e => narrows(e, name))))
    return all.filter(e => !off.has(bare(e)))
  })

  /** The registry model whose alias an allow entry opens: one that names the family or a version of it, or a mode that starts on it. A
   *  deployment's own name opens none, whatever words are in it, nor does a version's `-0`, which permits that very ID alone. */
  private opens(entry: string): string | null {
    const [name, family] = [bare(entry), familyIn(this.reg, entry)]
    if (MODES.includes(name)) return OPENED[name] ?? null
    const [major, minor] = family ? version(name, family) : []
    return family && (isAlias(entry, family) || (major !== undefined && minor !== 0)) ? family : null
  }

  private readonly whole = lazy((): ReadonlySet<string> => new Set((this.allow ?? []).map(bare)))
  /** Whether `name` is an allow entry as a whole. */
  names(name: string): boolean {
    return this.whole().has(bare(name))
  }

  /** Whether the lists name `to` whole and let it run, which modelOverrides runs an ID of family `name` as. */
  private namesTarget(name: string, to: string): boolean {
    return this.names(to) && this.allows(familyIn(this.reg, to) ?? name, to)
  }
  /** Whether modelOverrides opens family `name` by such a one. */
  private isByTarget(name: string): boolean {
    return this.idsOf(name).some(([id, to]) => !this.gone.has(id) && this.namesTarget(name, to))
  }

  private readonly idsByFamily = lazy(() => byFamily(this.ids, ([id]) => familyIn(this.reg, id)))
  /** What modelOverrides says of the IDs of family `name`. */
  idsOf(name: string): readonly (readonly [id: string, to: string])[] {
    return this.idsByFamily().get(name) ?? []
  }

  /** The registry models the lists leave open. Any allow entry that names a family opens it, and so do lists that let its pin run and an
   *  entry that equals what modelOverrides runs it as. Only a deny entry that is the family's alias closes it, and not an ID with no version, such as
   *  claude-opus: Claude Code moves an alias off a version alone. */
  readonly permitted = lazy((): Set<string> => {
    const { reg, allow } = this
    const opened = allow && new Set([...this.effective().map(e => this.opens(e)), ...reg.names.filter(name => this.isNamed(name) || this.isByTarget(name)),
      ...reg.names.filter(name => this.pins.has(name) && this.takesPin(name, this.pins.get(name)!))])
    const denied = this.deny.map(bare)
    // A project's model that resolves to a denied family, such as `best`, goes with it.
    return new Set(reg.names.filter(name => (!opened || opened.has(name)) && !denied.includes(reg.family(name)!)))
  })

  private readonly entriesByFamily = lazy(() => byFamily(this.effective().filter(e => !MODES.includes(bare(e))), e => familyIn(this.reg, e)))
  /** The allow entries that name family `name`, but for a mode that only runs on it. */
  private entriesOf(name: string): readonly string[] {
    return this.entriesByFamily().get(name) ?? []
  }

  /** Whether an allow entry opens the alias of family `name` whatever version that runs. */
  private isNamed(name: string): boolean {
    return this.named().has(name)
  }
  private readonly named = lazy((): ReadonlySet<string> => new Set(this.reg.names.filter(name => this.effective().some(e => this.isOpening(e, name)))))

  /** Whether a mode among the allow entries opens family `name`. */
  private isByMode(name: string): boolean {
    return MODES.some(mode => OPENED[mode] === name && this.whole().has(mode))
  }

  /** Whether `id` of family `name` may be open though no entry permits it: a mode opens the version that the alias runs, which nothing here knows. Of several
   *  keys of modelOverrides that give it Claude Code goes by the first (measured on 2.1.358 and 2.1.355), and nothing here knows their order. */
  mayPermit(name: string, id: string): boolean {
    return this.permits(name, id) || (!this.denies(name, id) && (this.isByMode(name) || this.keysOf(id).slice(0, TRIED).some(key => this.isListed(key))))
  }

  /** The IDs whose entries in modelOverrides open an alias a list names versions of: beside a managed list, only managed settings' own (measured on
   *  2.1.357). */
  private readonly mapped = lazy(() => byFamily((this.layers.policy?.allow ? this.layers.policy.ids : this.ids).keys(), id => familyIn(this.reg, id)))

  /** The entries that name a version of family `name` they permit, and those of them that open its alias: in the provider's own form, or with an override
   *  for what they name. */
  private versions(name: string): { all: string[]; opening: string[] } {
    const all = this.entriesOf(name).slice(0, TRIED).filter(e => version(e, name).length && version(e, name)[1] !== 0 && this.permits(name, e))
    const mapped = (this.mapped().get(name) ?? []).slice(0, TRIED)
    return { all, opening: all.filter(e => this.isOwn(e) || mapped.some(id => this.matches(name, bare(e), id, !this.exact))) }
  }

  /** Whether Claude Code runs the alias of an open family `name` where an entry for a version counts only if it opens it, and else runs the
   *  conversation's model: by a permitted pin, by the family's own name or a mode, or, where `staysBlocked`, by what modelOverrides runs any ID as.
   *  Elsewhere only the entry for the alias's usual version does that, and nothing here knows which that is (measured on 2.1.357). `isReal` tells which
   *  entries for a version count. */
  opensAlias(name: string, isReal: (entry: string) => boolean = () => true): boolean {
    const pin = this.pins.get(name)
    if (pin && (this.staysBlocked || this.takesPin(name, pin))) return this.takesPin(name, pin)
    return this.allow === null || this.isByMode(name) || (this.staysBlocked && this.isByTarget(name))
      || this.isNamed(name) || this.versions(name).opening.some(isReal)
  }

  /** The versions of family `name` the lists name where they permit no other, the newest first, and whether its alias runs one of them: those that open
   *  it, or all where none does. An entry may leave out `claude-`, which no model's ID does. None where they permit the alias as it is, or the user's pin
   *  for it. */
  versionsOf(name: string): { ids: readonly string[]; opens: boolean } {
    return this.versionsBy().get(name)!
  }
  private readonly versionsBy = lazy(() => new Map(this.reg.names.map(name => [name, this.findVersions(name)])))
  private findVersions(name: string): { ids: readonly string[]; opens: boolean } {
    const [entries, pin] = [this.entriesOf(name), this.pins.get(name)]
    if (this.isNamed(name) || entries.some(e => isAlias(e, name)) || this.isByMode(name) || (pin && this.takesPin(name, pin))) return { ids: [], opens: true }
    const { all, opening } = this.versions(name)
    const ids = (opening.length ? opening : all).map(e => (bare(e).startsWith(`${name}-`) ? `claude-${bare(e)}` : e))
    return { ids: ids.sort((a, b) => compare(version(b, name), version(a, name))), opens: !!opening.length && !(pin && this.staysBlocked) }
  }

  /** The same for what its variable names, which modelOverrides may open by itself. */
  private takesPin(name: string, pin: string): boolean {
    return this.takes(name, pin) || this.isGivenOpen(familyIn(this.reg, pin) ?? name, pin)
  }
  /** Whether the lists let family `name` run as `given`, the user's own name for its model, which may be another family's. */
  takes(name: string, given: string): boolean {
    const own = familyIn(this.reg, given) ?? name
    return this.allow === null || this.names(given) ? this.undenied(own, given) : this.permits(own, given)
  }

  /** Whether Claude Code passes over the modelOverrides entry that runs `id` of family `name` as `given`: deniedModels blocks that, or a managed list
   *  leaves it out and the entry isn't managed settings' own (measured on 2.1.357). */
  passesOver(id: string, name: string, given: string): boolean {
    const { allow, ids } = this.layers.policy ?? {}
    return !this.undenied(familyIn(this.reg, given) ?? name, given) || (!!allow && ids?.get(id) !== given && !this.takes(name, given))
  }

  /** Whether the lists name `given`, what modelOverrides runs `id` of family `name` as, and deny neither. */
  permitsTarget(name: string, id: string, given: string): boolean {
    return this.namesTarget(name, given) && this.undenied(name, id, given)
  }

  /** Whether deniedModels leaves open every one of `ids`, each a name of one model of family `name`. One that holds no Claude ID,
   *  such as a deployment's, is closed only by an entry that names it whole. */
  private undenied(name: string, ...ids: string[]): boolean {
    const whole = this.deny.map(bare)
    return ids.map(bare).every(id => (id.includes('claude-') ? !this.denies(name, id) : !whole.includes(id)))
  }

  private readonly keysByTarget = lazy(() => byFamily(overridesOf(this.layers, [], 'given'), ([, to]) => bare(to)))
  /** The same without those that open nothing, worked out once, since a repository can write thousands of keys that give one model and each of them asks. */
  private readonly openKeys = lazy(() => {
    const { policy } = this.layers
    return new Map([...this.keysByTarget()].map(([to, entries]) => [to, entries.map(([key]) => key).filter(key => !this.gone.has(key) && (!policy?.allow || policy.given.has(key)))]))
  })
  /** The keys of modelOverrides that run as `to`, in any spelling. Beside a managed list only managed entries count (measured on 2.1.357). */
  keysOf(to: string): readonly string[] {
    return this.openKeys().get(bare(to)) ?? []
  }

  private isListed(key: string): boolean {
    return this.lists(familyIn(this.reg, key) ?? '', key)
  }
  /** Whether the lists leave out a key of modelOverrides that runs as `to`. Claude Code takes a request for `to` as one for such a key, unless they
   *  name `to` whole. */
  private isForClosed(to: string): boolean {
    const keys = this.keysOf(to)
    return keys.length > TRIED || keys.some(key => !this.isListed(key))
  }

  /** Whether the lists let the full ID `id` of family `name` run since they name each key of modelOverrides that gives it, in any spelling, denied or not
   *  (measured on 2.1.358 and 2.1.355). */
  isGivenOpen(name: string, id: string): boolean {
    return this.keysOf(id).length > 0 && !this.isForClosed(id) && !this.denies(name, id)
  }

  /** Whether modelOverrides gives `entry` for a model that isn't family `name`'s. Claude Code reads an entry of a list as the key that gives it, so it may open
   *  the alias of that one's family and no longer its own (measured on 2.1.358). */
  isForOther(entry: string, name: string): boolean {
    return this.keysOf(entry).some(key => familyIn(this.reg, key) !== name)
  }

  /** What the alias of family `name` may run by a key in any spelling: an entry that such a key gives, where the lists don't name the family itself (measured
   *  on 2.1.358). */
  byKeys(name: string): readonly string[] {
    return this.isNamed(name) ? [] : [...this.whole()].filter(to => this.keysOf(to).some(key => familyIn(this.reg, key) === name)).slice(0, TRIED)
  }

  /** Whether modelOverrides leaves `name`'s alias to a `turn.step` hook: Claude Code takes the alias, and the ID it runs, which nothing here knows, for
   *  what they are given for. */
  private isPlainStep(name: string): boolean {
    const given = [...this.keysByTarget()].filter(([to]) => familyIn(this.reg, to) === name)
    return given.length <= TRIED && given.every(([to, keys]) => this.allows(name, to!) && !(to === name && keys.some(([key]) => this.denies(familyIn(this.reg, key) ?? '', key))))
  }

  /** Whether a `turn.step` hook can name family `name`'s alias, whichever version it runs: Claude Code moves no alias there, and drops one
   *  whose version the lists block. So a deny entry for any version of the family rules it out, and each name modelOverrides gives must
   *  pass. Beside a managed list, one that managed settings give passes whatever it is, and any other only where a listed family's name
   *  stands alone in it (measured on 2.1.357). Beside a list a pin that is an alias doesn't pass, nor does an alias that an ID with no version opens
   *  where an override may be for its usual version (measured on 2.1.358). */
  permitsStep(name: string): boolean {
    if (!this.isPlainStep(name)) return false
    const pin = this.pins.get(name)
    if (pin) return this.takes(name, pin) && (this.allow === null || !this.reg.has(bare(pin)))
    const isOpen = this.allow === null || this.entries().has(name) || (this.isNamed(name) && !this.idsOf(name).length)
    if (!isOpen || this.deny.some(e => !MODES.includes(bare(e)) && familyIn(this.reg, e) === name)) return false
    const { allow, ids: own } = this.layers.policy ?? {}
    const families = new Set(this.effective().map(bare))
    const shows = (id: string, to: string): boolean => !allow || !!own?.has(id) || to.toLowerCase().split(/[^a-z0-9]+/).some(word => families.has(word))
    return this.idsOf(name).every(([id, to]) => (this.names(to) || shows(id, to)) && this.undenied(name, id, to))
  }

  /** Whether a `turn.step` hook can name `best` for family `name`: an entry says so, and nothing else has a say in the family. Claude Code drops the
   *  family's alias there, though that entry opens it for a call, and `best` too where a variable names another version than its usual one (measured on
   *  2.1.355 and 2.1.358). */
  isByBest(name: string): boolean {
    return OPENED.best === name && this.entries().has('best') && this.isPlainStep(name) && !this.pins.has(name) && !this.idsOf(name).length && !this.denies(name, 'best')
  }

  /** Past an entry and a hyphen, `prefix` takes any ID, else only the entry's dated one. */
  private matches(name: string, entry: string, asked: string, prefix: boolean): boolean {
    return entry === asked || (entry === name && familyIn(this.reg, asked) === name) // a twin's ID isn't in its family's name to Claude Code
      || (asked.startsWith(`${entry}-`) && (prefix || /^\d{8}$/.test(asked.slice(entry.length + 1))))
  }

  /** The deny entries as they are, in the Claude API form, and, for one that is a family and a version in either order, with or without `claude-`, the ID
   *  it stands for (measured on 2.1.358). */
  private readonly denied = lazy((): readonly string[] => this.deny.flatMap(entry => {
    const [plain, form, name] = [bare(entry), claudeForm(bare(entry)), familyIn(this.reg, entry)]
    const found = name && new RegExp(`^(?:claude-)?(?:${escaped(name)}((?:-\\d+){1,2})|(\\d+(?:-\\d+)?)-${escaped(name)})$`).exec(form)
    return [plain, form, ...(found ? [['claude', name, ...(found[1] ?? `-${found[2]}`).split('-').slice(1).map(Number)].join('-')] : [])]
  }))

  /** An entry that names no version blocks no ID it only starts, and one that ends in a version's `-0` blocks that major version alone. `best`
   *  and `opusplan` go with any of their family, since Claude Code moves them to no other version, and with none that is a mode's name (measured on
   *  2.1.358). */
  private denies(name: string, id: string): boolean {
    if (MODES.includes(bare(id))) return this.deny.some(e => !MODES.includes(bare(e)) && familyIn(this.reg, e) === name)
    const plain = bare(id)
    return [plain, claudeForm(plain)].some(asked => this.denied().some(e => {
      const alone = /^(.*-\d{1,2})-0$/.exec(e)?.[1]
      return this.matches(name, alone ?? e, asked, !alone && version(e, name).length > 0)
    }))
  }

  private readonly entries = lazy((): ReadonlySet<string> => new Set(this.effective().map(bare)))
  /** Whether the lists name `id` of family `name`: whole, by its start up to a hyphen, or by its family's name. An entry such as claude-opus permits
   *  every version under `exact` too, and one without `claude-`, such as opus-5-5 or a twin's own name, its IDs without `exact` alone (measured on
   *  2.1.358). The ID is cut and looked up, since a repository's list can hold any number of entries, and no model's ID is longer than CHARS. */
  private lists(name: string, id: string): boolean {
    const [all, plain] = [this.entries(), bare(id)]
    const isIn = (asked: string): boolean => all.has(asked) || (asked.length <= CHARS && [...asked.matchAll(/-/g)].some(({ index }) => {
      const start = asked.slice(0, index)
      return all.has(start) && (!this.exact || start === `claude-${name}` || /^\d{8}$/.test(asked.slice(index + 1)))
    }))
    return isIn(plain) || (all.has(name) && familyIn(this.reg, plain) === name) || (!this.exact && plain.startsWith('claude-') && isIn(plain.slice('claude-'.length)))
  }

  private allows(name: string, id: string): boolean {
    return this.allow === null || (this.names(id) && bare(id) !== name) || (this.lists(name, id) && !this.isForClosed(id))
  }

  /** Whether availableModels and deniedModels let the full ID `id` of family `name` run. Both drop a [1m] suffix from the entry and the
   *  request. */
  permits(name: string, id: string): boolean {
    return this.allows(name, id) && !this.denies(name, id)
  }

  /** Whether the lists surely block `name`, which nothing places in a family: no entry may permit it, or one surely denies it. The documentation doesn't say
   *  how letter case, a suffix such as [1m] or a provider's ID around an entry match, so those leave it in doubt. A name that modelOverrides gives runs where
   *  the lists permit the ID it is given for (measured on 2.1.358). */
  blocks(name: string): boolean {
    const isGiven = (): boolean => [...this.ids.values()].some(to => bare(to) === bare(name))
    return (this.allow !== null && !(bare(name) && this.names(name)) && !this.allow.some(entry => isLike(entry, name)) && !isGiven()) || this.deny.some(entry => starts(entry, name, true))
  }
  /** Whether they may: no entry surely permits it, or one may deny it. */
  mayBlock(name: string): boolean {
    return (this.allow !== null && !this.allow.some(entry => starts(entry, name, !this.exact))) || this.deny.some(entry => isLike(entry, name))
  }

  /** The levels a source's modelSettings give family `name` running as `id`, those for that version first and then as they were written, `best` for Opus
   *  and `opusplan` for Sonnet among them (measured on 2.1.358). Claude Code keys an entry by the model's canonical ID or its
   *  alias, so one for another version doesn't apply. With no version known, a cap for one doesn't count either, as Claude Code holds the
   *  request to it by itself, and a level does, since a project may have set it. An entry under the alias is for the version its pin names, else the
   *  newest alone, and on Amazon Bedrock and Foundry for each (measured on 2.1.357). Nothing here knows the newest, so elsewhere it counts for all but
   *  those isOlder knows: an entry named opus still counts for Opus 5.5 beside 5.6. */
  private levelsFor(layer: Layer, key: keyof Efforts, name: string | null, id: string | null): { level: string; isOwn: boolean }[] {
    const [ran, pin] = name ? [version(id, name), version(this.pins.get(name), name)] : [[], []]
    const isAliased = !name || !ran.length || (pin.length ? compare(pin, ran) === 0 : this.staysBlocked || !isOlder(id, name))
    const found = [...layer.models].flatMap(([entry, set]) => {
      const [level, own, alias] = [set[key], name ? version(entry, name) : [], OPENED[bare(entry)] ?? bare(entry)]
      if (!level || !(own.length ? familyIn(this.reg, entry) === name && (ran.length ? compare(own, ran) === 0 : key === 'effortLevel') : isAliased && alias === name)) return []
      return [{ level, isOwn: own.length > 0 }]
    })
    return [true, false].flatMap(isOwn => found.filter(one => one.isOwn === isOwn))
  }

  /** The highest effort `name`'s family may run at as `id`, or null: the lowest cap of any source, where the lowest of its
   *  modelSettings entries replaces its top-level one and "max" sets none. With no version known, an entry for one that lifts the source's cap counts too: it may be
   *  the one that runs, and Claude Code holds the request to the real cap. */
  effortCap(name: string | null, id: string | null): string | null {
    const found = Object.values(this.layers).flatMap(layer => {
      const own = this.levelsFor(layer, 'maxEffortLevel', name, id)
      const set = own.length ? lowest(own.map(({ level }) => level)) : layer.maxEffortLevel
      if (!set) return []
      const lifted = name && !version(id, name).length
        ? [...layer.models].flatMap(([entry, { maxEffortLevel: most }]) => (most && familyIn(this.reg, entry) === name && version(entry, name).length ? [most] : [])) : []
      const cap = highest([set, ...lifted])
      return cap === 'max' ? [] : [cap]
    })
    return found.length ? lowest(found) : null
  }

  /** The level managed settings lock every request to, before any cap holds it. */
  get lockedEffort(): string | null {
    return this.layers.policy?.lockedEffortLevel ?? null
  }

  /** The effort the settings set for family `name` running as `id`: that of the first source in precedence order with a level for that model or
   *  a top-level one, which counts in the user's own file for an older version alone. The highest that may apply where no version is known. */
  savedEffort(name: string, id: string | null, sources = PRECEDENCE): string | null {
    const maybe: string[] = [] // what is saved for one version may not count, and then the next source does, or Claude Code's default
    for (const source of sources) {
      const layer = this.layers[source]
      if (!layer) continue
      const own = this.levelsFor(layer, 'effortLevel', name, id)
      if (own.length && version(id, name).length) return own[0]!.level
      maybe.push(...own.map(({ level }) => level))
      if (own.some(({ isOwn }) => !isOwn)) return highest(maybe)
      if (layer.effortLevel && (source !== 'user' || isOlder(id, name))) return highest([...maybe, layer.effortLevel])
    }
    return maybe.length ? highest([...maybe, DEFAULT_EFFORT]) : null
  }
}
