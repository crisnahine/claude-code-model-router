// availableModels, deniedModels, modelOverrides and the effort settings, as Claude Code applies them over every settings source.
import { bare, claudeForm, compare, familyIn, formOf, version } from './ids'
import { EFFORTS, highest, isEffort, lowest } from './levels'
import type { Registry } from './registry'
import { isDict, strip } from './text'

export type Source = 'policy' | 'user' | 'project' | 'local' | 'flag'
/** Settings precedence, highest first (https://code.claude.com/docs/en/settings.md#settings-precedence). */
export const PRECEDENCE: readonly Source[] = ['policy', 'flag', 'local', 'project', 'user']
const JOINED: readonly Source[] = ['user', 'project', 'local', 'flag'] // the order Claude Code joins their lists in
export const MODES = ['best', 'opusplan', 'default'] // aliases with no family of their own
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
  ids?: Map<string, string>
  models?: Map<string, Partial<Record<EffortKey, string>>> // modelSettings
} & Partial<Record<EffortKey, string>>
export type Layers = Partial<Record<Source, Layer>>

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
  // Claude Code matches a key as written, so one with a capital or a space maps nothing.
  const ids = isDict(map) ? new Map(Object.entries(map).flatMap(([key, to]): [string, string][] =>
    (key && key === strip(key).toLowerCase() && typeof to === 'string' && strip(to) ? [[key, strip(to)]] : []))) : undefined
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
  private readonly reg: Registry
  private readonly pins: ReadonlyMap<string, string> // family: its ANTHROPIC_DEFAULT_<FAMILY>_MODEL

  /** A policy list applies alone, else the others join; deniedModels and availableModelsMatch count only in policy. */
  constructor(reg: Registry, layers: Layers, pins: ReadonlyMap<string, string>) {
    const policy: Layer = layers.policy?.unreadable ? { allow: [] } : layers.policy ?? {}
    const joined = JOINED.flatMap(source => (layers[source]?.allow ? [layers[source].allow] : []))
    const allow = policy.allow ?? (joined.length ? joined.flat() : null)
    this.exact = !!policy.exact
    this.allow = allow && this.exact ? allow.filter(e => !MODES.includes(bare(e))) : allow
    this.deny = policy.deny ?? null
    this.layers = layers
    this.ids = overridesOf(layers)
    this.reg = reg
    this.pins = pins
  }

  /** The allow entries as Claude Code applies them: one naming a version turns off the one naming its family. */
  private effective(): string[] {
    const isAlias = (e: string): boolean => this.reg.has(bare(e)) || this.reg.data.aliases.has(bare(e))
    const specific = new Set((this.allow ?? []).filter(e => !isAlias(e) && /\d|^claude-|^[\w-]+[./]/.test(bare(e)))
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

  /** The registry models the lists leave open. Any allow entry that names a family opens it, and so does one that equals the family's pin
   *  or what modelOverrides runs it as. Only a deny entry for the whole family closes it: Claude Code moves an alias off a version alone. */
  permitted(): Set<string> {
    const { reg, allow } = this
    const opened = allow && new Set([...allow.map(e => familyIn(reg, e)), ...[...this.ids].filter(([, to]) => this.names(to)).map(([id]) => familyIn(reg, id)),
      ...reg.names.filter(name => this.names(this.pins.get(name)))])
    const blocked = new Set((this.deny ?? []).map(e => this.blocks(e)).filter(name => name !== null))
    // A project's model that resolves to a blocked family, such as `best`, goes with it.
    return new Set(reg.names.filter(name => (!opened || opened.has(name)) && !blocked.has(reg.family(name) ?? '')))
  }

  /** The allow entries that name family `name`, but for a mode that only runs on it. */
  private entriesOf(name: string): string[] {
    return this.effective().filter(e => !MODES.includes(bare(e)) && familyIn(this.reg, e) === name)
  }

  /** What to name in place of family `name`'s alias where the lists permit only versions of it: those they name, the newest first, in the
   *  form of `near` where some are. Empty where the alias itself can go out, as it can where they permit the user's pin. */
  versionsOf(name: string, near: string): string[] {
    const [entries, pin] = [this.entriesOf(name), this.pins.get(name)]
    if (entries.some(e => !version(e, name).length) || (pin && this.takes(name, pin))) return []
    const open = entries.filter(e => this.permits(name, e.toLowerCase()))
    const alike = open.filter(e => formOf(e) === formOf(near))
    return (alike.length ? alike : open).sort((a, b) => compare(version(b, name), version(a, name)))
  }

  /** Whether the lists let family `name` run as `given`, the user's own name for its model. */
  private takes(name: string, given: string): boolean {
    return this.allow === null || this.names(given) ? this.undenied(name, given) : this.permits(name, strip(given).toLowerCase())
  }

  /** Whether the lists name `given`, what modelOverrides runs `id` of family `name` as, and deny neither. */
  permitsTarget(name: string, id: string, given: string): boolean {
    return this.names(given) && this.undenied(name, id, given)
  }

  /** Whether deniedModels leaves open every one of `ids`, each a name of one model of family `name`. One that holds no Claude ID,
   *  such as a deployment's, is closed only by an entry that names it whole. */
  private undenied(name: string, ...ids: string[]): boolean {
    const whole = (this.deny ?? []).map(bare)
    return ids.every(id => (id.toLowerCase().includes('claude-') ? !this.denies(name, id.toLowerCase()) : !whole.includes(bare(id))))
  }

  /** Whether a `turn.step` hook can name family `name`'s alias, whichever version it runs: Claude Code moves no alias there, and drops one
   *  whose version the lists block. So a deny entry for any version of the family rules it out, and each name modelOverrides gives must
   *  pass. Beside a managed list, one that managed settings give passes whatever it is, and any other only where a listed family's name
   *  stands alone in it (measured on 2.1.357). */
  permitsStep(name: string): boolean {
    const pin = this.pins.get(name)
    if (pin) return this.takes(name, pin)
    const isOpen = this.allow === null || this.entriesOf(name).some(e => !version(e, name).length)
    if (!isOpen || (this.deny ?? []).some(e => !MODES.includes(bare(e)) && familyIn(this.reg, e) === name)) return false
    const { allow, ids: own } = this.layers.policy ?? {}
    const families = this.effective().map(bare)
    const shows = (id: string, to: string): boolean => !allow || !!own?.has(id) || to.toLowerCase().split(/[^a-z0-9]+/).some(word => families.includes(word))
    return [...this.ids].every(([id, to]) => familyIn(this.reg, id) !== name || ((this.names(to) || shows(id, to)) && this.undenied(name, id, to)))
  }

  /** Past an entry and a hyphen, `prefix` takes any ID, else only the entry's dated one. */
  private matches(name: string, entry: string, asked: string, prefix: boolean): boolean {
    return entry === asked || (entry === name && familyIn(this.reg, asked) === name) // a twin's ID isn't in its family's name to Claude Code
      || (asked.startsWith(`${entry}-`) && (prefix || /^\d{8}$/.test(asked.slice(entry.length + 1))))
  }

  private denies(name: string, id: string): boolean {
    const [denied, plain] = [(this.deny ?? []).map(bare).flatMap(e => [e, claudeForm(e)]), id.split('[')[0]!]
    return [plain, claudeForm(plain)].some(asked => denied.some(e => this.matches(name, e, asked, true)))
  }

  /** Whether availableModels and deniedModels let the full ID `id` of family `name` run. Both drop a [1m] suffix from the entry and the
   *  request. */
  permits(name: string, id: string): boolean {
    const plain = id.split('[')[0]!
    return (this.allow === null || this.effective().some(e => this.matches(name, bare(e), plain, !this.exact))) && !this.denies(name, id)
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
   *  precedence order with a level for that model, else a top-level one, which Claude Code ignores in the user's own file. */
  savedEffort(name: string | null, id: string | null, skip: readonly Source[] = []): string | null {
    for (const source of PRECEDENCE) {
      const layer = this.layers[source]
      if (!layer || skip.includes(source)) continue
      const own = this.levelsFor(layer, 'effortLevel', name, id)
      if (own.length) return highest(own)
      if (layer.effortLevel && source !== 'user') return layer.effortLevel
    }
    return null
  }
}
