// What was read from this machine, the same whichever way the router runs, turned into what it decides by.
import type { Call } from './call'
import { build } from './config'
import type { Config } from './config'
import { areaOf, bare } from './ids'
import { EFFORT, FORCE, LEVEL, VARIABLE, WORKFLOW } from './limits'
import { layerOf, PRECEDENCE, THEIRS } from './lists'
import type { Layers, Source } from './lists'
import type { Theirs } from './notes'
import { healthOf } from './records'
import type { Marks } from './records'
import { MANTLE, optionsOf } from './setup'
import type { Options, SetupInput } from './setup'
import { isDict, strip, truthy } from './text'
import type { Dict } from './text'

const SEARCH = 'CLAUDE_CODE_WEB_SEARCH_MODEL'
const FAMILIES = ['HAIKU', 'SONNET', 'OPUS', 'FABLE'] // those Claude Code reads an ANTHROPIC_DEFAULT_<FAMILY>_MODEL for
const pinOf = (family: string): string => `ANTHROPIC_DEFAULT_${family.toUpperCase()}_MODEL`
/** The variables whose source counts: one managed settings set stands even outside the user's limits, and a project's only lowers a call. */
const PINS = [FORCE, VARIABLE, WORKFLOW, EFFORT, LEVEL]
/** Those of the variables below that name a provider whose IDs have a form of their own. */
const OWN_FORM = ['BEDROCK', 'MANTLE'].map(name => `CLAUDE_CODE_USE_${name}`)
/** Those of a provider where an alias whose pin the lists block stays blocked. */
const STAYS_BLOCKED = [...OWN_FORM, 'CLAUDE_CODE_USE_FOUNDRY', 'CLAUDE_CODE_USE_VERTEX']
/** Each says that Claude Code gets its models from a cloud provider, whose `haiku` is an older one, as a Claude apps gateway's is. */
const CLOUDS = [...STAYS_BLOCKED, 'CLAUDE_CODE_USE_ANTHROPIC_AWS', 'CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD']
const PREFIX = 'ANTHROPIC_BEDROCK_REGION_PREFIX'
const REGION = ['AWS_REGION', 'AWS_DEFAULT_REGION'] // the first that names one counts
/** Every variable the router reads. */
export const VARIABLES: readonly string[] = [...PINS, ...CLOUDS, PREFIX, ...REGION, SEARCH, ...FAMILIES.map(pinOf), 'CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS']
const FILES = { project: '.claude/settings.json', local: '.claude/settings.local.json' } as const

export type Raw = {
  files: { shipped: unknown; user?: unknown; project?: unknown } // models.json and the two model-router.json files
  options: Readonly<Dict> // as the user set them in /config
  env: ReadonlyMap<string, string>
  settings: Partial<Record<Source, unknown>> // each settings source that could be read
  anyCase?: boolean // Windows reads a variable's name in any case
  switched?: string | null // this session's routing switch
  marks: Marks
  now: number
}
/** The conversation a call comes from. */
type From = { parent: string | null; nested: boolean; sessionModel: string | null }
export type World = {
  config: Config
  options: Options
  layers: Layers
  theirs: Theirs // what a project's settings set, for the notices
  around: Pick<Call, 'managed' | 'policyUnread' | 'projectPins' | 'unread'>
  from: (at: From) => SetupInput
}
type Sources = Partial<Record<Source, Dict>>
type Sets = Record<Source, ReadonlyMap<string, unknown> | null>

/** A user's and a project's own file of models, levels and rules, in the config folder and in `.claude`. */
export const OVERRIDES = 'model-router.json'
/** An override file for `build`: undefined where there is none or it is blank, and null, which `build` reports, where it isn't JSON. */
export function overrideOf(text: string | null): unknown {
  if (!text?.trim()) return undefined
  try {
    return JSON.parse(text.replace(/^\uFEFF/, '')) // some Windows editors write that mark first
  } catch {
    return null
  }
}

/** A JSON file as an object, {} for one that is missing or isn't one. */
export function parsed(text: string | null): Dict {
  try {
    const found = JSON.parse(text ?? '{}')
    return isDict(found) ? found : {}
  } catch {
    return {}
  }
}

/** A path with forward slashes, which Windows reads too, and none at its end. */
export const slashed = (path: string): string =>
  (/^(?:[A-Za-z]:|\\\\)/.test(path) ? path.replaceAll('\\', '/') : path).replace(/(?<=[^/:])\/+$/, '')
/** `folder` and each folder above it up to `top`, or null where it isn't inside. Both as `slashed` writes them. */
export function upTo(folder: string, top: string): string[] | null {
  if (folder !== top && !folder.startsWith(top.endsWith('/') ? top : `${top}/`)) return null
  const found = [folder]
  while (found.at(-1) !== top) found.push(found.at(-1)!.replace(/\/[^/]+$/, '').replace(/^[A-Za-z]:$/, '$&/') || '/')
  return found
}

export function worldOf(raw: Raw): World {
  const { env, now } = raw
  const config = build(raw.files.shipped, raw.files.user, raw.files.project)
  const settings = Object.fromEntries(Object.entries(raw.settings).filter(([, read]) => isDict(read))) as Sources
  /** The variables each source sets, null for one that wasn't read or whose `env` is no map. */
  const sets = Object.fromEntries(PRECEDENCE.map(source => {
    const { env: found = {} } = settings[source] ?? { env: null }
    return [source, isDict(found) ? new Map(Object.entries(found).map(([name, value]) => [raw.anyCase ? name.toUpperCase() : name, value])) : null]
  })) as Sets
  const text = (source: Source, name: string): string | null => {
    const value = sets[source]?.get(name)
    return ['string', 'number', 'boolean'].includes(typeof value) ? String(value) : null // Claude Code makes text of the last two
  }
  const live = (name: string): boolean => !!env.get(name)
  /** Whether a project's settings set the variable, or may, and nothing above them does. */
  const byProject = (name: string): boolean => !text('policy', name) && !text('flag', name)
    && THEIRS.some(source => !sets[source] || ![undefined, null, ''].includes(sets[source].get(name) as null))

  const options = optionsOf(config.registry, raw.options, env, raw.switched ?? null)
  const layers: Layers = Object.fromEntries(Object.entries(settings).map(([source, read]) => [source, layerOf(read, source === 'policy')]))

  const pins = new Map<string, string>(), ownPins = new Map<string, string>(), declared = new Map<string, string>()
  const declare = (model: unknown, family: string): void => {
    if (typeof model !== 'string' || !strip(model)) return
    // Two families can share a deployment, one of them with [1m].
    declared.set(strip(model).toLowerCase(), family)
    declared.set(bare(model), family)
  }
  for (const source of ['user', 'flag', 'policy'] as const) {
    const map = settings[source]?.modelOverrides
    for (const [id, to] of Object.entries(isDict(map) ? map : {})) {
      const family = config.registry.family(id)
      if (family) declare(to, family)
    }
  }
  for (const family of config.registry.names) {
    const [name, value] = [pinOf(family), env.get(pinOf(family))]
    if (!value) continue
    pins.set(family, value)
    const theirs = byProject(name)
    const mine = theirs ? text('user', name) : value
    if (!mine) continue
    ownPins.set(family, mine)
    declare(mine, family)
  }

  const isGateway = (['policy', 'user'] as const).some(source => settings[source]?.forceLoginMethod === 'gateway' || !!settings[source]?.forceLoginGatewayUrl)
  const clouds = CLOUDS.filter(name => truthy(env.get(name)))
  const isOwnForm = clouds.some(name => OWN_FORM.includes(name))

  return {
    config, options, layers, theirs: theirsIn(env, settings, layers, sets),
    around: {
      managed: new Set(PINS.filter(name => live(name) && text('policy', name))), policyUnread: !sets.policy,
      // Claude Code takes WORKFLOW from no project (measured on 2.1.357), so the value it has is the person's.
      projectPins: new Set(PINS.filter(name => name !== WORKFLOW && live(name) && byProject(name))),
      // A modelOverrides entry in one that wasn't read could move a model outside the limits.
      unread: THEIRS.filter(source => !settings[source]).map(source => `${FILES[source]} (not read)`),
    },
    from: at => ({ config, options, layers, pins, ownPins, declared, isCloud: isGateway || !!clouds.length, isOwnForm, ...regionOf(env), onMantle: truthy(env.get('CLAUDE_CODE_USE_MANTLE')),
      staysBlocked: clouds.some(name => STAYS_BLOCKED.includes(name)), ...at, health: healthOf(raw.marks, now) }),
  }
}

/** What stands before a model's name in the IDs Claude Code sends to Amazon Bedrock from this region, or to Mantle (amazon-bedrock.md, Cross-region
 *  inference profile prefixes), and the part of the world the region is in; null where only the AWS profile may tell the region. */
function regionOf(env: Raw['env']): Pick<SetupInput, 'ownForm' | 'area'> {
  if (!truthy(env.get('CLAUDE_CODE_USE_BEDROCK'))) return { ownForm: MANTLE, area: null }
  const [chosen, region] = [env.get(PREFIX) ?? '', REGION.map(name => env.get(name) ?? '').find(value => /^[\w-]+$/.test(value))]
  const [part, gov] = region?.split('-') ?? []
  const usual = !region ? null : `${gov === 'gov' ? 'us-gov' : { us: 'us', eu: 'eu', ap: 'apac' }[part!] ?? 'global'}.${MANTLE}`
  const ownForm = gov !== 'gov' && /^(?:us|eu|apac|jp|au|global)$/.test(chosen) ? `${chosen}.${MANTLE}` : usual
  return { ownForm, area: areaOf(usual) ?? areaOf(ownForm) }
}

/** What a project's settings set that moves a subagent past the router, where no higher source sets the same. */
function theirsIn(env: Raw['env'], settings: Sources, layers: Layers, sets: Sets): Theirs {
  const found = <T>(read: (source: Source) => T | null | undefined): { value: T; file: string } | null => {
    for (const source of PRECEDENCE) {
      const value = read(source)
      if (value === null || value === undefined) continue
      return source === 'project' || source === 'local' ? { value, file: FILES[source] } : null
    }
    return null
  }
  const text = (value: unknown): string | null => (typeof value === 'string' ? value : null)
  const chain = found(source => layers[source]?.fallback)
  const advisor = found(source => text(settings[source]?.advisorModel))
  const search = found(source => text(sets[source]?.get(SEARCH)))
  return {
    ...(chain ? { fallback: { models: chain.value, file: chain.file } } : {}),
    ...(advisor ? { advisor: { model: advisor.value, file: advisor.file } } : {}),
    ...(search && search.value === env.get(SEARCH) ? { webSearch: { model: search.value, file: search.file } } : {}),
  }
}
