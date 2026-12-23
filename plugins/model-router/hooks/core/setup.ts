// What this machine and session run: the user's options, which models are usable, and which model each name really runs.
import type { Config } from './config'
import { bare, compare, familyIn, isSame, undated, version } from './ids'
import { Lists, overridesOf } from './lists'
import type { Layers, Source } from './lists'
import type { Registry } from './registry'
import { strip, truthy } from './text'
import type { Settings } from './types'

const THEIRS: readonly Source[] = ['project', 'local']

/** What the user set in /config, `off` or `auto` from this session's switch first. */
export type Options = Settings & { savedMode: string; delegation: string; sessionCheck: string; sessionFamily: string | null
  verifyGate: boolean; agentTeams: boolean; floorIgnored: string | null }

/** An option as the user set it, null where it is empty. */
export const chosen = (options: Readonly<Record<string, unknown>>, name: string): string | null => strip(String(options[name] ?? '')).toLowerCase() || null

/** The options that take no model, which need nothing read to be known. `switched` is this session's own routing switch. */
export function switchesOf(options: Readonly<Record<string, unknown>>, switched: string | null = null):
  Pick<Options, 'mode' | 'savedMode' | 'delegation' | 'sessionCheck' | 'verifyGate'> {
  const mode = (value: string | null): string | null => (value === 'auto' || value === 'off' ? value : null)
  const savedMode = mode(chosen(options, 'routing_mode')) ?? 'auto'
  return {
    mode: mode(switched) ?? savedMode, savedMode,
    delegation: chosen(options, 'delegation') === 'on' ? 'on' : 'off',
    sessionCheck: chosen(options, 'session_check') === 'ask' ? 'ask' : 'off',
    verifyGate: !['false', '0', 'no', 'off'].includes(chosen(options, 'verify_gate') ?? ''),
  }
}

export function optionsOf(reg: Registry, options: Readonly<Record<string, unknown>>, env: ReadonlyMap<string, string>,
                          own: ReadonlyMap<string, string>, switched: string | null = null): Options {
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
    agentTeams: truthy(env.get('CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS')), own,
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
  private readonly near: string // the model of the conversation the call comes from

  constructor(input: SetupInput) {
    this.input = input
    this.reg = input.config.registry
    this.lists = new Lists(this.reg, input.layers, input.pins)
    this.near = input.parent ?? ''
  }

  /** The family of the parent conversation's model and that model, where it names a version: a subagent naming that family's alias
   *  runs on it (sub-agents.md). */
  readonly parents = lazy((): ReadonlyMap<string, string> => {
    const { parent, nested, sessionModel } = this.input
    const id = strip((parent || nested ? parent : sessionModel) ?? '').toLowerCase()
    const family = familyIn(this.reg, id)
    return new Map(family && version(id, family).length ? [[family, id]] : [])
  })

  /** The model ID `model` runs as, as far as anyone here can tell: an ID with a version as named, else the listed one that goes out for
   *  its family, else the parent's own model for it, else the user's pin; null where only Claude Code knows. */
  runsAs(model: string | null): string | null {
    const family = familyIn(this.reg, model)
    if (!family) return null
    return version(model, family).length ? model : this.listedId(family) ?? this.parents().get(family) ?? this.input.pins.get(family) ?? null
  }

  /** The ID to send in place of `name`'s alias where the lists name only versions of it: the newest of them. */
  listedId(name: string): string | null {
    return this.lists.versionsOf(name, this.near)[0] ?? null
  }

  /** The registry models the lists leave open to a subagent here. */
  readonly permitted = lazy(() => this.lists.permitted())

  /** The usable models, weakest first: inside the cap, permitted, healthy and no weaker than the floor. The health filter drops before
   *  leaving nothing, the strongest stands in below the floor, and the lists' never drops. */
  readonly usable = lazy((): string[] => {
    const { options: { cap, floor }, health } = this.input
    const strength = (name: string): number => this.reg.strength(this.runs().get(name) ?? name)
    let names = this.reg.byStrength()
    // Under a limit, only models whose strength the user vouches for count.
    if ((cap || floor) && names.some(n => this.reg.trusted(n))) names = names.filter(n => this.reg.trusted(n))
    if (cap) names = names.filter(n => strength(n) <= this.reg.strength(cap))
    names = names.filter(n => this.permitted().has(n))
    const well = names.filter(n => health.healthy(n))
    if (well.length) names = well
    if (!floor) return names
    const above = names.filter(n => strength(n) >= this.reg.strength(floor))
    return above.length ? above : names.slice(-1)
  })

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

  /** The families the ID or alias `model` may run as under `maps`: what each entry it could match says, else its own. Which version an
   *  alias runs isn't known here, so each entry of its family could match, and it could be one that none does. */
  private reach(maps: ReadonlyMap<string, string>, model: string): string[] {
    const { reg } = this
    const [own, isAlias] = [reg.family(model), reg.has(model)]
    const found = [...maps].filter(([id]) => (isAlias ? reg.family(id) === own : isSame(id, model))).map(([, to]) => reg.family(to) ?? own)
    return [...(isAlias || !found.length ? [own] : []), ...found].filter(family => family !== null)
  }

  /** Each name that runs on another family's model than its own, with that family and the setting that moves it: a family alias its
   *  variable or modelOverrides points there, by the listed ID that goes out for it where one does, and a model ID modelOverrides maps
   *  there. One that may run as several counts as the strongest. */
  private moves(maps: ReadonlyMap<string, string>, pins: ReadonlyMap<string, string>): Map<string, readonly [string, string]> {
    const { reg } = this
    const found = new Map<string, readonly [string, string]>()
    for (const name of reg.names) {
      const listed = this.listedId(name)
      const pin = listed ? '' : strip(pins.get(name) ?? '')
      const top = reg.strongest(this.reach(maps, listed ?? (pin || name))) ?? name
      if (top !== name) found.set(name, [top, pin && reg.family(pin) === top ? `ANTHROPIC_DEFAULT_${name.toUpperCase()}_MODEL` : 'modelOverrides'])
    }
    for (const id of maps.keys()) {
      const [own, top] = [reg.family(id), reg.strongest(this.reach(maps, id))]
      if (own && top && top !== own) for (const key of [id, undated(id)]) if (!reg.has(key)) found.set(key, [top, 'modelOverrides'])
    }
    return found
  }

  private readonly moved = lazy(() => this.moves(this.lists.ids, this.input.pins))
  readonly runs = lazy(() => new Map([...this.moved()].map(([name, [family]]) => [name, family])))
  readonly movedBy = lazy(() => new Map([...this.moved()].map(([name, [, by]]) => [name, by])))

  /** The names in `runs` that a project's settings move, each with the family it runs on without them. */
  readonly projectMoves = lazy((): ReadonlyMap<string, string> => {
    if (!this.moved().size) return new Map()
    const own = this.moves(overridesOf(this.input.layers, THEIRS), this.input.ownPins)
    const without = (name: string): string => own.get(name)?.[0] ?? this.reg.family(name) ?? name
    return new Map([...this.moved()].filter(([name, [family]]) => without(name) !== family).map(([name]) => [name, without(name)]))
  })

  /** What a `turn.step` hook can name to run family `name` between `cap` and `floor`, or null. Claude Code moves no blocked alias there
   *  and drops a name the lists block, so where they may block the alias it is an ID they permit: a listed one, else the newest of those
   *  modelOverrides names, the parent's own and the one the family last ran as, else what modelOverrides runs one as. */
  stepName(name: string, cap: string | null, floor: string | null): string | null {
    const { reg, lists } = this
    if (!this.permitted().has(name)) return null
    const { ids } = lists
    const pin = strip(this.input.pins.get(name) ?? '')
    const isInside = (ran: string): boolean => !past(reg, ran, cap) && (!reg.stronger(floor, ran) || reg.stronger(floor, name))
    const fits = (model: string): boolean => {
      const reached = this.reach(ids, model)
      return (reached.length ? reached : [name]).every(isInside)
    }
    const listed = lists.versionsOf(name, this.near)
    if (!listed.length && fits(pin || name) && lists.permitsStep(name)) return name
    const newest = (a: string, b: string): number => compare(version(b, name), version(a, name))
    const mapped = pin ? [] : [...ids].filter(([id]) => familyIn(reg, id) === name).sort(([a], [b]) => newest(a, b))
    const known = [this.parents().get(name), this.input.health.ranAs(name)].filter((id): id is string => familyIn(reg, id) === name && !!version(id, name).length)
    return [...listed, ...[...mapped.map(([id]) => id), ...known].filter(id => lists.permits(name, id)).sort(newest)].find(fits)
      ?? mapped.find(([id, to]) => fits(to) && lists.permitsTarget(name, id, to))?.[1] ?? null
  }
}
