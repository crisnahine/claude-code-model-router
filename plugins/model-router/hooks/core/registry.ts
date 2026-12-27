// The models, how they rank, and which one a level runs on.
import { bare } from './ids'
import { above, DEFAULT_EFFORT, isEffort, LEVELS, rank, step } from './levels'
import type { Level, LevelSpec } from './levels'
import type { Levels, Model, Rule } from './types'

type RegistryData = {
  models: ReadonlyMap<string, Model>
  levels: Levels
  trustedLevels: Levels // the levels without a project's file
  aliases: ReadonlyMap<string, string>
  rules: ReadonlyMap<string, Rule>
  unnamed: LevelSpec | null // what the user's file runs a call on that names neither a model nor an effort
  idle?: ReadonlyMap<string, Model> // the models a project's file added that aren't used, since a limit is set
}

/** What an ID is looked through for, with the model each text stands for. */
type Texts = readonly (readonly [text: string, model: string])[]

export class Registry {
  readonly data: RegistryData
  private readonly ownNames: Texts
  private readonly allNames: Texts // with the names of twins
  constructor(data: RegistryData) {
    this.data = data
    // The longest first. Worked out once, since a project's files can hold any number of IDs.
    const longest = (texts: Texts): Texts => [...texts].sort(([a], [b]) => b.length - a.length)
    const own = [...data.models.values()].filter(model => !model.project)
    this.ownNames = longest(own.map(({ name }) => [name, name]))
    this.allNames = longest([...own.map(({ name }) => [name, name] as const), ...own.flatMap(({ name, twins }) => twins.map(twin => [twin, name] as const))])
  }

  get names(): string[] {
    return [...this.data.models.keys()]
  }

  has(name: unknown): name is string {
    return typeof name === 'string' && this.data.models.has(name)
  }

  trusted(name: string | null): boolean {
    const model = this.data.models.get(name ?? '')
    return !!model && !model.project
  }

  /** The same without the models that a project's file added. */
  own(): Registry {
    const those = (isOwn: boolean) => new Map([...this.data.models].filter(([name]) => this.trusted(name) === isOwn))
    return new Registry({ ...this.data, models: those(true), idle: those(false) })
  }

  strength(name: string | null | undefined): number {
    return this.data.models.get(name ?? '')?.strength ?? 0
  }

  stronger(a: string | null | undefined, b: string | null | undefined): boolean {
    return this.strength(a) > this.strength(b)
  }

  byStrength(names: Iterable<string> = this.names): string[] {
    return [...names].sort((a, b) => this.strength(a) - this.strength(b) || (a < b ? -1 : 1))
  }

  /** The strongest of `names`, the first of equals; null for none. */
  strongest(names: readonly (string | null | undefined)[]): string | null {
    return names.reduce<string | null>((best, n) => (n && (best === null || this.stronger(n, best)) ? n : best), null)
  }

  /** An alias or a full model ID as a registry name; null when unknown. A project's own names match only exactly, so
   *  they can't capture an ID outside the registry. Without `twins` a model only another name places (Mythos for Fable) is
   *  unknown, as Claude Code's lists match by name. A name with several of them in it is the strongest one's, whichever it runs. */
  family(model: unknown, twins = true): string | null {
    const lower = bare(model).replaceAll('[1m]', '') // Claude Code sends a name without one anywhere in it (measured on 2.1.358)
    if (!lower) return null
    const name = this.data.aliases.get(lower) ?? lower
    if (this.data.models.has(name)) return name
    const found = (twins ? this.allNames : this.ownNames).filter(([text]) => name.includes(text))
    return this.strongest(found.filter(([text], at) => !found.slice(0, at).some(([longer]) => longer.includes(text))).map(([, own]) => own))
  }

  /** `name` if usable, else the next usable model up, no stronger than `most`, else the strongest under it, else the weakest above it; never one a
   *  repository added. */
  clamp(name: string, usable: readonly string[], most: string | null = null): string {
    const trusted = usable.filter(n => this.trusted(n))
    if (usable.includes(name) || !trusted.length) return name
    return trusted.find(n => this.stronger(n, name) && !this.stronger(n, most ?? name)) ?? trusted.filter(n => !this.stronger(n, name)).at(-1) ?? trusted[0]!
  }

  /** The cheapest model strong enough for `needs`, the weakest of equals, else the strongest; never one a repository added. */
  select(needs: number): string {
    const own = this.byStrength().filter(n => this.trusted(n))
    const least = Math.min(needs, this.strength(own.at(-1)))
    const cost = (n: string): number => this.data.models.get(n)!.cost ?? this.strength(n)
    return own.filter(n => this.strength(n) >= least).sort((a, b) => cost(a) - cost(b))[0]!
  }

  effort(level: Level): string | null {
    return this.data.levels.get(level)!.effort
  }

  modelFor(level: Level): string {
    return this.select(this.data.levels.get(level)!.needs)
  }

  /** Whether a failed run of `model` at `effort` may gain from one effort step more there, before the next stronger model. */
  climbsOn(model: string, effort: string): boolean {
    return step(effort) < step(this.data.models.get(model)?.climbs ?? 'high')
  }

  /** The most effort an agent on `model` takes over where the agent_effort option says `most`; null for all of it. A model nobody can place may be the
   *  strongest. */
  takesOn(model: string | null, most: string): string | null {
    const { starts } = this.data.models.get(model ?? this.strongest(this.names.filter(name => this.trusted(name)))!) ?? {}
    return isEffort(most) ? (above(starts, most) ? starts! : most) : null
  }

  /** The model `level` runs on without a project's file. */
  trustedModel(level: Level | null | undefined): string | null {
    return level ? this.select(this.data.trustedLevels.get(level)!.needs) : null
  }

  /** The level `model` stands for: its lowest rung, or the lowest whose effort reaches `named`. */
  rung(model: string | null | undefined, named?: string | null): Level | null {
    if (!model) return null
    let own = LEVELS.filter(level => this.trustedModel(level) === model)
    if (!own.length) own = [LEVELS.filter(level => this.data.trustedLevels.get(level)!.needs <= this.strength(model)).at(-1) ?? LEVELS[0]]
    return own.find(level => step(this.effort(level) || DEFAULT_EFFORT) >= step(named ?? '')) ?? own.at(-1)!
  }
}

export const lower = (a: Level | null, b: Level): boolean => a === null || rank(a) < rank(b)
