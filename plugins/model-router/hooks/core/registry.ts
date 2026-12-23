// The models, how they rank, and which one a level runs on.
import { DEFAULT_EFFORT, EFFORTS, LEVELS, isEffort, rank, step } from './levels'
import type { Level } from './levels'
import type { Levels, Model, Rule } from './types'

export type RegistryData = {
  models: ReadonlyMap<string, Model>
  levels: Levels
  trustedLevels: Levels // the levels without a project's file
  aliases: ReadonlyMap<string, string>
  rules: ReadonlyMap<string, Rule>
  unnamed: { needs: number; effort: string | null } | null
  ownStandard: boolean // the user's file sets the standard level's `needs`
}

export class Registry {
  readonly data: RegistryData
  constructor(data: RegistryData) {
    this.data = data
  }

  with(change: Partial<RegistryData>): Registry {
    return new Registry({ ...this.data, ...change })
  }

  get names(): string[] {
    return [...this.data.models.keys()]
  }

  has(name: unknown): name is string {
    return typeof name === 'string' && this.data.models.has(name)
  }

  trusted(name: string): boolean {
    const model = this.data.models.get(name)
    return !!model && !model.project
  }

  strength(name: string | null | undefined): number {
    return this.data.models.get(name ?? '')?.strength ?? 0
  }

  stronger(a: string | null | undefined, b: string | null | undefined): boolean {
    return this.strength(a) > this.strength(b)
  }

  byStrength(names: Iterable<string> = this.names): string[] {
    return [...names].sort((a, b) => this.strength(a) - this.strength(b) || (a < b ? -1 : a > b ? 1 : 0))
  }

  /** The strongest of `names`, the first of equals; null for none. */
  strongest(names: readonly (string | null | undefined)[]): string | null {
    return names.reduce<string | null>((best, n) => (n && (best === null || this.stronger(n, best)) ? n : best), null)
  }

  weakest(names: readonly string[]): string | null {
    return names.reduce<string | null>((best, n) => (best === null || this.stronger(best, n) ? n : best), null)
  }

  /** An alias or a full model ID as a registry name; null when unknown. A project's own names match only exactly, so
   *  they can't capture an ID outside the registry. Without `twins` a model only another name places (Mythos for Fable) is
   *  unknown, as Claude Code's lists match by name. */
  family(model: unknown, twins = true): string | null {
    if (!model || typeof model !== 'string') return null
    const lower = model.toLowerCase().split('[')[0]!
    const name = this.data.aliases.get(lower) ?? lower
    if (this.data.models.has(name)) return name
    const own = this.names.filter(n => this.trusted(n))
    const others = twins ? own.flatMap(n => this.data.models.get(n)!.twins.map(t => [t, n] as const)) : []
    const texts = [...own.map(n => [n, n] as const), ...others]
    return texts.sort((a, b) => b[0].length - a[0].length).find(([text]) => name.includes(text))?.[1] ?? null
  }

  /** `name` if usable, else the strongest usable model no stronger than it, else the weakest above it. */
  clamp(name: string, usable: readonly string[]): string {
    if (usable.includes(name) || !usable.length) return name
    const own = usable.filter(n => this.trusted(n))
    const trusted = own.length ? own : usable
    return trusted.filter(n => this.strength(n) <= this.strength(name)).at(-1) ?? trusted[0]!
  }

  /** `name`, or the next stronger usable model when its alias runs an older version here. */
  pastLag(name: string, usable: readonly string[], lagging: ReadonlySet<string>): string {
    if (!lagging.has(name)) return name
    return this.byStrength(usable).find(n => this.trusted(n) && this.stronger(n, name)) ?? name
  }

  /** The cheapest model strong enough for `needs`, else the strongest; never one a repository added. */
  select(needs: number, from: readonly string[] = this.byStrength()): string | null {
    const usable = from.filter(n => this.trusted(n))
    if (!usable.length) return null
    const least = Math.min(needs, Math.max(...usable.map(n => this.strength(n))))
    const cost = (n: string): number => this.data.models.get(n)!.cost ?? this.strength(n)
    return usable.filter(n => this.strength(n) >= least)
      .sort((a, b) => cost(a) - cost(b) || this.strength(a) - this.strength(b) || (a < b ? -1 : 1))[0]!
  }

  effort(level: Level): string | null {
    return this.data.levels.get(level)!.effort
  }

  modelFor(level: Level): string | null {
    return this.select(this.data.levels.get(level)!.needs)
  }

  /** The model `level` runs on without a project's file. */
  trustedModel(level: Level | null | undefined): string | null {
    return level ? this.select(this.data.trustedLevels.get(level)!.needs) : null
  }

  /** The level `model` stands for: its lowest rung, or the lowest whose effort reaches `named`. */
  rung(model: string | null | undefined, named: string | null = null): Level | null {
    if (!model) return null
    let own = LEVELS.filter(level => this.trustedModel(level) === model)
    if (!own.length) own = [LEVELS.filter(level => this.data.trustedLevels.get(level)!.needs <= this.strength(model)).at(-1) ?? LEVELS[0]]
    if (!isEffort(named)) return own[0]!
    return own.find(level => step(this.effort(level) || DEFAULT_EFFORT) >= step(named)) ?? own.at(-1)!
  }

  /** The effort `level` gets on `model`: its own, and one step more, up to xhigh, on a model weaker than it needs. */
  effortOn(level: Level, model: string | null): string | null {
    const value = this.effort(level)
    if (model && isEffort(value) && this.strength(model) < this.data.levels.get(level)!.needs && step(value) < step('xhigh')) {
      return EFFORTS[step(value) + 1]!
    }
    return value
  }

  /** Whether a project's file changes any level. */
  get levelsRaised(): boolean {
    return LEVELS.some(level => {
      const [now, own] = [this.data.levels.get(level)!, this.data.trustedLevels.get(level)!]
      return now.needs !== own.needs || now.effort !== own.effort
    })
  }
}

export const lower = (a: Level | null, b: Level): boolean => a === null || rank(a) < rank(b)
