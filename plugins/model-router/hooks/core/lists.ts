// availableModels, deniedModels, modelOverrides and the effort settings, as Claude Code applies them over every settings source.
import type { Config } from './config'
import { bare, claudeForm, compare, familyIn, fullId, isCurrent, isDated, isOwnForm, older, prefixOf, version } from './ids'
import type { Version } from './ids'
import { EFFORTS, highest, isEffort, lowest } from './levels'
import type { Registry } from './registry'
import { strip } from './text'

export type Source = 'policy' | 'user' | 'project' | 'local' | 'flag'
/** Settings precedence, highest first (https://code.claude.com/docs/en/settings.md#settings-precedence). */
export const PRECEDENCE: readonly Source[] = ['policy', 'flag', 'local', 'project', 'user']
const JOINED: readonly Source[] = ['user', 'project', 'local', 'flag'] // the order Claude Code joins their lists in
const MODES = ['best', 'opusplan', 'default'] // aliases with no family of their own
// Where a blocked family alias moves to the newest permitted version (model-config.md); null is the Anthropic API. Live requests
// showed it move to a listed version on the rest of MOVING too, from the user's own pin on the first three only.
const SUBSTITUTING: readonly (string | null)[] = [null, 'anthropic_aws']
const PIN_MOVING = [...SUBSTITUTING, 'anthropic_google_cloud']
const MOVING = [...PIN_MOVING, 'bedrock', 'mantle', 'vertex', 'foundry']
const MANTLE_OLDEST: Readonly<Record<string, Version>> = { opus: [4, 7], sonnet: [5] }
const [ENTRIES, CHARS] = [200, 200]
// effortLevel and lockedEffortLevel take no "max".
const LEVELS_OF = { maxEffortLevel: EFFORTS, effortLevel: EFFORTS.slice(0, 4), lockedEffortLevel: EFFORTS.slice(0, 4) } as const
type EffortKey = keyof typeof LEVELS_OF

export type Layer = {
  allow?: string[]
  deny?: string[]
  unreadable?: boolean // a policy list that can't be trusted, which leaves nothing open
  exact?: boolean
  fallback?: string[]
  unmapped?: boolean // modelOverrides is set to something that is no map
  ids?: Map<string, string>
  models?: Map<string, Partial<Record<EffortKey, string>>> // modelSettings
} & Partial<Record<EffortKey, string>>
export type Layers = Partial<Record<Source, Layer>>

const isDict = (value: unknown): value is Record<string, unknown> => !!value && typeof value === 'object' && !Array.isArray(value)
const strings = (raw: unknown[]): string[] => raw.filter((e): e is string => typeof e === 'string').map(strip)
/** An allow list cut to the cap: fewer entries allow less, so a cut is the safe direction. */
const cut = (raw: unknown[]): string[] => strings(raw).filter(e => e && e.length <= CHARS).slice(0, ENTRIES)

function efforts(raw: Record<string, unknown>, keys: readonly EffortKey[]): Partial<Record<EffortKey, string>> {
  return Object.fromEntries(keys.flatMap(key => {
    const value = raw[key]
    return isEffort(value) && LEVELS_OF[key].includes(value) ? [[key, value]] : []
  }))
}

/** One source's settings cut to the keys read here, each right-shaped. A bad key counts as unset, but a deny list over the cap or
 *  a policy list that is no list marks the layer, since dropping it would drop a deny. */
export function layerOf(raw: unknown, policy = false): Layer {
  if (!isDict(raw)) return {}
  const { availableModels: allow, deniedModels: deny, modelOverrides: map, modelSettings } = raw
  const denied = Array.isArray(deny) ? strings(deny).filter(e => e) : null
  const cropped = !!denied && (denied.length > ENTRIES || denied.some(e => e.length > CHARS))
  const odd = policy && [['availableModels', allow], ['deniedModels', deny]].some(([key, value]) => (key as string) in raw && !Array.isArray(value))
  // Claude Code matches a key as written, so one with a capital or a space, or without its date, maps nothing.
  const ids = isDict(map) ? new Map(Object.entries(map).flatMap(([key, to]): [string, string][] =>
    (key && key === fullId(strip(key).toLowerCase()) && typeof to === 'string' && strip(to) ? [[key, strip(to)]] : []))) : undefined
  const models = new Map(Object.entries(isDict(modelSettings) ? modelSettings : {}).flatMap(([key, value]) => {
    const kept = isDict(value) ? efforts(value, ['maxEffortLevel', 'effortLevel']) : {}
    return key && key.length <= CHARS && Object.keys(kept).length ? [[key, kept] as const] : []
  }).slice(0, ENTRIES))
  return {
    ...(Array.isArray(allow) ? { allow: cut(allow) } : {}),
    ...(denied && !cropped ? { deny: denied } : {}),
    ...(cropped || odd ? { unreadable: true } : {}),
    ...(raw.availableModelsMatch === 'exact' ? { exact: true } : {}),
    ...(Array.isArray(raw.fallbackModel) ? { fallback: cut(raw.fallbackModel) } : {}),
    ...(map === true ? { unmapped: true } : {}),
    ...(ids ? { ids } : {}),
    ...efforts(raw, ['maxEffortLevel', 'effortLevel', ...(policy ? ['lockedEffortLevel' as const] : [])]), // only managed settings lock
    ...(models.size ? { models } : {}),
  }
}

/** modelOverrides over the given sources, a key the higher source sets taking its value. */
export const overridesOf = (layers: Layers, skip: readonly Source[] = []): Map<string, string> =>
  new Map([...PRECEDENCE].reverse().filter(source => !skip.includes(source)).flatMap(source => [...(layers[source]?.ids ?? [])]))

export class Lists {
  readonly allow: readonly string[] | null // null: no source sets availableModels
  readonly deny: readonly string[] | null
  readonly exact: boolean
  readonly layers: Layers
  readonly ids: ReadonlyMap<string, string>
  private readonly config: Config
  private readonly reg: Registry
  readonly provider: string | null
  private readonly pins: ReadonlyMap<string, string> // family: its ANTHROPIC_DEFAULT_<FAMILY>_MODEL

  /** A policy list applies alone, else the others join; deniedModels and availableModelsMatch count only in policy. */
  constructor(config: Config, layers: Layers, provider: string | null, pins: ReadonlyMap<string, string>,
              change: { allow?: readonly string[] | null; ids?: ReadonlyMap<string, string> } = {}) {
    const policy: Layer = layers.policy?.unreadable ? { allow: [] } : layers.policy ?? {}
    const joined = JOINED.flatMap(source => (layers[source]?.allow ? [layers[source].allow] : []))
    const allow = policy.allow ?? (joined.length ? joined.flat() : null)
    this.exact = !!policy.exact
    this.allow = 'allow' in change ? change.allow! : allow && this.exact ? allow.filter(e => !MODES.includes(e.toLowerCase().split('[')[0]!)) : allow
    this.deny = policy.deny ?? null
    this.layers = layers
    this.ids = change.ids ?? overridesOf(layers)
    this.config = config
    this.reg = config.registry
    this.provider = provider
    this.pins = pins
  }

  private with(change: { allow?: readonly string[] | null; ids?: ReadonlyMap<string, string> }): Lists {
    return new Lists(this.config, this.layers, this.provider, this.pins, { allow: this.allow, ids: this.ids, ...change })
  }

  get isSet(): boolean {
    return this.allow !== null || !!this.deny?.length
  }

  private isPlain(entry: string): boolean {
    return this.reg.has(bare(entry)) || this.reg.data.aliases.has(bare(entry))
  }

  /** The allow entries as Claude Code applies them: one naming a version turns off the one naming its family. */
  private effective(): string[] {
    const specific = new Set((this.allow ?? []).filter(e => !this.isPlain(e) && /\d|^claude-|^[\w-]+[./]/.test(bare(e)))
      .map(e => familyIn(this.reg, e)))
    return (this.allow ?? []).filter(e => !specific.has(bare(e)))
  }

  /** Whether `name`, a name the user's own settings give a model, is an allow entry as a whole. */
  private names(name: string | null | undefined): boolean {
    return !!name && (this.allow ?? []).some(e => bare(e) === bare(name))
  }

  /** The registry model a deny entry blocks whole: one naming the family with no version. */
  private blocks(entry: string): string | null {
    const name = bare(entry)
    if (MODES.includes(name)) return null
    if (this.reg.has(name)) return name
    return /\p{Nd}/u.test(name) ? null : familyIn(this.reg, name)
  }

  /** Each family an allow entry names by a provider's own ID, and the versions; only those under a Bedrock `prefix`, if given. */
  private native(prefix = ''): Map<string, Version[]> {
    const found = new Map<string, Version[]>()
    for (const entry of this.allow ?? []) {
      const family = isOwnForm(entry) && (!prefix || prefixOf(entry) === prefix) ? familyIn(this.reg, entry) : null
      if (!family) continue
      const [versions, own] = [found.get(family) ?? [], version(entry, family)]
      if (!versions.some(v => compare(v, own) === 0)) versions.push(own)
      found.set(family, versions)
    }
    return found
  }

  /** The registry models the lists leave open. An allow entry opens its family, or the one whose pin or modelOverrides target it
   *  equals. A deny entry closes a family, and where the alias doesn't move, the one whose alias runs the version it names. */
  permitted(sendable: ReadonlySet<string> = new Set(), known: ReadonlyMap<string, string> = new Map()): Set<string> {
    const { reg } = this
    let open = reg.names
    if (this.allow !== null) {
      const mapped = [...this.ids].filter(([, to]) => this.names(to)).map(([id]) => familyIn(reg, id))
      const opened = new Set([...this.effective().map(e => familyIn(reg, e)), ...this.native().keys(), ...mapped,
        ...reg.names.filter(n => this.names(this.pins.get(n)))])
      open = open.filter(n => opened.has(n))
    }
    if (this.deny !== null) {
      const blocked = new Set(this.deny.map(e => this.blocks(e)).filter(n => n !== null))
      // A project's model that resolves to a blocked family, such as `best`, goes with it.
      open = open.filter(n => !blocked.has(reg.family(n) ?? ''))
    }
    if (SUBSTITUTING.includes(this.provider)) return new Set(open)
    const denied = this.with({ allow: null })
    const newest = this.config.newest
    const runs = (name: string): string => {
      const pin = strip(this.pins.get(name) ?? '').toLowerCase()
      const moves = PIN_MOVING.includes(this.provider) && !denied.permits(name, pin)
      return known.get(name) || (pin && !moves ? pin : this.config.olderAliases.get(this.provider ?? '')?.get(name) ?? newest.get(name)!)
    }
    return new Set(open.filter(n => !newest.has(n) || sendable.has(n) || denied.permits(n, runs(n))))
  }

  /** The ID family `name`'s alias runs where it, or the user's pin, resolves to `runs`: that ID where the lists permit it, else the
   *  version Claude Code moves the alias to, or '' where the call runs on `near`, the conversation's model. `later` is a Claude
   *  Code from `laterFrom` on. */
  aliasRuns(name: string, runs: string, later: boolean, near: string): string {
    if (!this.isSet) return runs
    const { newest, laterAliases, blockedAliases } = this.config
    const pinned = !!this.pins.get(name)
    if (pinned) {
      if (this.permits(name, strip(runs).toLowerCase())) return runs
      if (!PIN_MOVING.includes(this.provider)) return ''
      runs = (later && laterAliases.get(name)) || (newest.get(name) ?? '')
    }
    const ids = [runs]
    const at = (id: string): Version => version(id, name)
    const descending = (a: Version, b: Version): number => compare(b, a)
    // Bedrock moves a `sonnet` that runs Sonnet 4.5 nowhere, and from `laterFrom` on to an exact version an entry names.
    const stuck = this.provider === 'bedrock' && laterAliases.has(name) && compare(at(runs), at(newest.get(name) ?? '')) < 0
    if (MOVING.includes(this.provider) && !stuck) {
      const oldest = this.provider === 'mantle' ? MANTLE_OLDEST[name] ?? [] : []
      ids.push(...(blockedAliases.get(name) ?? []).filter(id => compare(at(id), oldest) >= 0))
    }
    if (this.provider === 'mantle' && later) ids.push(laterAliases.get(name) ?? '') // the alias asks for this one, which Mantle may not serve
    if (this.provider === 'bedrock' && later) {
      ids.push(...(this.native(prefixOf(near)).get(name) ?? []).filter(v => v.length > 1).sort(descending).map(v => `claude-${name}-${v.join('-')}`))
      ids.push(...[...this.ids.keys()].filter(id => familyIn(this.reg, id) === name).sort((a, b) => descending(at(a), at(b))))
    }
    // On the Claude API a listed modelOverrides target opens a version the alias moves to only as a dated ID of the family.
    const moved = PIN_MOVING.includes(this.provider)
      ? this.with({ ids: new Map([...this.ids].filter(([, to]) => isDated(to) && this.reg.family(to) === name)) }) : this
    return ids.find((id, n) => id && (n || pinned ? moved : this).permitsAlias(name, id, near)) ?? ''
  }

  /** The allow entries that can match the ID an alias of family `name` runs, in the Claude API form. Claude Code checks the
   *  provider's own ID: on Bedrock one with the prefix of `near`, on Mantle `anthropic.` and the ID, on Agent Platform one with a
   *  date before 4.6. */
  private asChecked(name: string, near: string): string[] {
    return this.effective().filter(entry => {
      if (this.isPlain(entry)) return true
      const [own, found] = [isOwnForm(entry), version(entry, name)]
      switch (this.provider) {
        case 'bedrock': return own && ['', prefixOf(entry)].includes(prefixOf(near))
        case 'mantle': return bare(entry).startsWith('anthropic.')
        case 'vertex': return own || !(found.length === 2 && compare(found, [4, 6]) < 0)
        case 'foundry': return !own && !/-20\d{6}$/.test(bare(entry)) // the alias asks for an undated ID, which no dated entry matches
        default: return !own
      }
    }).map(entry => claudeForm(bare(entry)))
  }

  /** The allow entry that names `id` in the provider's own form under the prefix of `near`; where that shows none, the only such
   *  entry. One that names its major version alone gets the minor one. */
  ownId(name: string, id: string, near: string): string | null {
    const asked = version(id, name)
    const found = (this.allow ?? []).map(strip).flatMap(entry => {
      if (!isOwnForm(entry) || familyIn(this.reg, entry) !== name) return []
      if (!this.exact && asked.length === 2 && entry.toLowerCase().endsWith(`claude-${name}-${asked[0]}`)) return [`${entry}-${asked[1]}`]
      return compare(version(entry, name), asked) === 0 ? [entry] : []
    })
    const prefix = prefixOf(near)
    const fits = prefix ? found.filter(e => prefixOf(e) === prefix) : found.length === 1 ? found : []
    const denied = this.with({ allow: null })
    return fits.find(e => denied.permits(name, id) && denied.permits(name, e.toLowerCase())) ?? null
  }

  /** Whether the lists let family `name`'s alias run `id` in a conversation on `near`: a modelOverrides target that is an allow
   *  entry opens its model too, and so does an entry in the Claude API form for a model with an override. */
  permitsAlias(name: string, id: string, near: string): boolean {
    const given = this.ids.get(fullId(id)) ?? ''
    if (this.names(given)) return this.undenied(name, id, given)
    if ((this.allow === null || given) && this.permits(name, id)) return true
    return this.allow !== null && this.with({ allow: this.asChecked(name, near) }).permits(name, id)
  }

  /** Whether the lists name `given`, what modelOverrides runs `id` of family `name` as, and deny neither. */
  permitsTarget(name: string, id: string, given: string): boolean {
    return this.names(given) && this.undenied(name, id, given)
  }

  /** Whether deniedModels leaves open every one of `ids`, each a name of one model of family `name`. One that holds no Claude ID,
   *  such as a deployment's, is closed only by an entry that names it whole. */
  private undenied(name: string, ...ids: string[]): boolean {
    const denied = this.with({ allow: null })
    const whole = (this.deny ?? []).map(bare)
    return ids.every(id => (id.toLowerCase().includes('claude-') ? denied.permits(name, id.toLowerCase()) : !whole.includes(bare(id))))
  }

  /** Whether a `turn.step` hook can name family `name`'s alias where it asks for `id`. Claude Code moves no alias there. It checks
   *  the name the user's own pin or modelOverrides gives (`given`) whole, a modelOverrides one by the bare family too, and a deny
   *  of `id` or of `given` closes it. Beside a managed list a modelOverrides name counts only where a listed family's name stands
   *  alone in it (measured on 2.1.354 and 2.1.355). */
  permitsStep(name: string, id: string, near: string, given: string | null): boolean {
    if (this.allow === null || this.names(given)) return this.undenied(name, id, given || id)
    if (given === null) return this.with({ ids: new Map() }).permitsAlias(name, id, near)
    if (given.toLowerCase() === id) return this.permits(name, id) // a pin, which no override moves here
    const families = this.effective().map(bare)
    if (this.layers.policy?.allow && !given.toLowerCase().split(/[^a-z0-9]+/).some(word => families.includes(word))) return false
    return families.includes(name) && this.undenied(name, id, given || id)
  }

  /** Whether availableModels and deniedModels let the full ID `id` of family `name` run. */
  permits(name: string, id: string): boolean {
    const own = familyIn(this.reg, id) === name // a twin's ID isn't in its family's name to Claude Code
    // Past an entry and a hyphen, prefix mode takes any ID and exact mode only the entry's dated one.
    const match = (entry: string, prefix: boolean, asked: string): boolean => entry === asked || (own && entry === name)
      || (asked.startsWith(`${entry}-`) && (prefix || /^\d{8}$/.test(asked.slice(entry.length + 1))))
    const plain = id.split('[')[0]! // both lists drop a [1m] suffix from the entry and the request
    if (this.allow !== null && !this.effective().some(e => match(e.toLowerCase().split('[')[0]!, !this.exact, plain))) return false
    const denied = (this.deny ?? []).map(bare).flatMap(e => [e, claudeForm(e)])
    return ![plain, claudeForm(plain)].some(asked => denied.some(e => match(e, true, asked)))
  }

  /** Whether the full ID may be sent: the lists let it run and modelOverrides doesn't rule it out. */
  permitsId(name: string, id: string): boolean {
    return this.permits(name, id) && !this.mapsOther(name, id)
  }

  /** Whether modelOverrides, which Claude Code applies to the ID itself, maps family `name` and leaves `id` out or runs it on an
   *  older version: the user chose what that family runs. */
  mapsOther(name: string, id: string): boolean {
    if (Object.values(this.layers).some(layer => layer.unmapped)) return true
    const to = this.ids.get(fullId(id))
    if (to === undefined) return [...this.ids.keys()].some(key => familyIn(this.reg, key) === name)
    return older(version(to, name), version(id, name))
  }

  /** The levels a source's modelSettings give family `name` running as `id`. Claude Code keys an entry by the model's canonical
   *  ID, so one for another version doesn't apply, and with no version known each one of the family does. */
  private levelsFor(layer: Layer, key: EffortKey, name: string | null, id: string | null): string[] {
    const ran = name ? version(id, name) : []
    return [...(layer.models ?? [])].flatMap(([entry, set]) => {
      if (!name || !set[key] || familyIn(this.reg, entry) !== name) return []
      const own = version(entry, name)
      return !ran.length || !own.length || compare(own, ran) === 0 ? [set[key]] : []
    })
  }

  /** The highest effort `name`'s family may run at as `id`, or null: the lowest cap of any source, where its modelSettings entry
   *  replaces its top-level one and "max" sets none. */
  effortCap(name: string | null, id: string | null): string | null {
    const found = Object.values(this.layers).flatMap(layer => {
      const own = this.levelsFor(layer, 'maxEffortLevel', name, id)
      const cap = own.length ? highest(own) : layer.maxEffortLevel
      return cap && cap !== 'max' ? [cap] : []
    })
    return found.length ? lowest(found) : null
  }

  /** The level managed settings lock every request to, before any cap holds it. */
  get lockedEffort(): string | null {
    return this.layers.policy?.lockedEffortLevel ?? null
  }

  /** The effort the settings set for `name`'s family running as `id`, leaving out the sources in `skip`: the first source in
   *  precedence order with a level for that model, else a top-level one. */
  savedEffort(name: string | null, id: string | null, skip: readonly Source[] = []): string | null {
    for (const source of PRECEDENCE) {
      const layer = this.layers[source]
      if (!layer || skip.includes(source)) continue
      const own = this.levelsFor(layer, 'effortLevel', name, id)
      const top = source !== 'user' || !isCurrent(id, name) ? layer.effortLevel : null
      if (own.length || top) return own.length ? highest(own) : top!
    }
    return null
  }
}
