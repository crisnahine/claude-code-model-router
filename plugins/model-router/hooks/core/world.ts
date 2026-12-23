// What was read from this machine, the same whichever way the router runs, turned into what it decides by.
import type { Call } from './call'
import { build } from './config'
import type { Config } from './config'
import { bare } from './ids'
import { EFFORT, FORCE, LEVEL, VARIABLE, WORKFLOW } from './limits'
import { layerOf, PRECEDENCE } from './lists'
import type { Layers, Source } from './lists'
import type { Theirs } from './notes'
import { healthOf } from './records'
import type { Marks, Place } from './records'
import { optionsOf, providerOf } from './setup'
import type { Health, Options, SetupInput } from './setup'
import { strip } from './text'

const SEARCH = 'CLAUDE_CODE_WEB_SEARCH_MODEL'
const FAMILIES = ['HAIKU', 'SONNET', 'OPUS', 'FABLE'] // those Claude Code reads an ANTHROPIC_DEFAULT_<FAMILY>_MODEL for
const pinOf = (family: string): string => `ANTHROPIC_DEFAULT_${family.toUpperCase()}_MODEL`
/** The variables whose source counts: one managed settings set stands even outside the user's limits, and a project's only lowers a call. */
const PINS = [FORCE, VARIABLE, WORKFLOW, EFFORT, LEVEL]
/** Every variable the router reads. */
export const VARIABLES: readonly string[] = [...PINS, SEARCH, ...FAMILIES.map(pinOf), 'CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS',
  ...['BEDROCK', 'VERTEX', 'FOUNDRY', 'ANTHROPIC_AWS', 'ANTHROPIC_GOOGLE_CLOUD', 'MANTLE'].map(name => `CLAUDE_CODE_USE_${name}`),
  'ANTHROPIC_BEDROCK_REGION_PREFIX', 'AWS_REGION', 'AWS_DEFAULT_REGION', 'AWS_PROFILE']
const FILES = { project: '.claude/settings.json', local: '.claude/settings.local.json' } as const

type Dict = Record<string, unknown>
export type Raw = {
  files: { shipped: unknown; user?: unknown; project?: unknown } // models.json and the two model-router.json files
  options: Readonly<Dict> // as the user set them in /config
  env: ReadonlyMap<string, string>
  settings: Partial<Record<Source, unknown>> // each settings source that could be read
  anyCase?: boolean // Windows reads a variable's name in any case
  version: string // Claude Code's
  awsRegion?: string // the region the active AWS profile sets
  folder: string // where the session started
  switched?: string | null // this session's routing switch
  marks: Marks
  now: number
}
/** The conversation a call comes from. */
export type From = { parent: string | null; nested: boolean; sessionModel: string | null }
export type World = {
  config: Config
  options: Options
  layers: Layers
  place: Place // what a mark about an alias holds for
  theirs: Theirs // what a project's settings set, for the notices
  around: Pick<Call, 'managed' | 'policyUnread' | 'projectPins' | 'start' | 'unread'>
  health: (marks: Marks, now: number) => Health
  from: (at: From) => SetupInput
}

const isDict = (value: unknown): value is Dict => !!value && typeof value === 'object' && !Array.isArray(value)

/** A user's and a project's own file of models, levels and rules, in the config folder and in `.claude`. */
export const OVERRIDES = 'model-router.json'
/** An override file as an object, {} for one that is missing or isn't one. */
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
  while (found.at(-1) !== top) found.push(found.at(-1)!.replace(/\/[^/]+$/, '') || '/')
  return found
}

/** Whether only the active AWS profile can tell the region Bedrock runs in. */
export const needsRegion = (env: ReadonlyMap<string, string>): boolean =>
  providerOf(env) === 'bedrock' && !env.get('AWS_REGION') && !env.get('AWS_DEFAULT_REGION')
/** The region a profile sets in an AWS config file, '' for none. */
export function awsRegion(text: string, profile: string | null): string {
  const found = new Map<string, string>()
  let section = ''
  for (const line of text.split(/\r?\n/).map(line => line.split(/(?:^|\s)[;#]/)[0]!.trimEnd())) {
    if (line.startsWith('[')) section = line.replace(/^\[profile\s(["']?)([^\s"']+)\1\]$/, '[profile $2]')
    const region = /^region\s*=\s*(\S+)$/.exec(line)?.[1]
    if (region) found.set(section, region)
  }
  return found.get(`[profile ${profile ?? 'default'}]`) ?? ((profile ?? 'default') === 'default' ? found.get('[default]') : null) ?? ''
}

/** Whether managed settings, or with none of them the user's own, sign Claude Code in through a Claude apps gateway. */
function byGateway({ policy, user }: Raw['settings']): boolean {
  if (isDict(policy) && Object.keys(policy).length) {
    const url = policy.forceLoginGatewayUrl
    return policy.forceLoginMethod === 'gateway' || (typeof url === 'string' && !!strip(url))
  }
  return isDict(user) && user.forceLoginMethod === 'gateway'
}

export function worldOf(raw: Raw): World {
  const { env, settings, now } = raw
  const config = build(raw.files.shipped, raw.files.user, raw.files.project)
  /** The variables each source sets, null for one that wasn't read or whose `env` is no map. */
  const sets = Object.fromEntries(PRECEDENCE.map(source => {
    const [read, found] = [settings[source], isDict(settings[source]) ? settings[source].env : null]
    if (!isDict(read) || (found !== undefined && !isDict(found))) return [source, null]
    return [source, new Map(Object.entries(found ?? {}).map(([name, value]) => [raw.anyCase ? name.toUpperCase() : name, value]))]
  })) as Record<Source, ReadonlyMap<string, unknown> | null>
  const text = (source: Source, name: string): string | null => {
    const value = sets[source]?.get(name)
    return typeof value === 'string' && value ? value : null
  }
  const live = (name: string): boolean => !!env.get(name)
  /** Whether a project's settings set the variable, or may, and nothing above them does. */
  const byProject = (name: string): boolean => !text('policy', name) && !text('flag', name)
    && (['project', 'local'] as const).some(source => !sets[source] || !!sets[source].get(name))

  // The user's own value where a project's settings replace it. What the shell set before that can't be read.
  const own = new Map(PINS.filter(name => live(name) && byProject(name)).flatMap(name => {
    const value = text('user', name)
    return value ? [[name, value] as const] : []
  }))
  const provider = providerOf(env, byGateway(settings))
  const options = optionsOf(config.registry, raw.options, env, own, provider, raw.switched ?? null)
  const layers: Layers = Object.fromEntries(PRECEDENCE.filter(source => isDict(settings[source]))
    .map(source => [source, layerOf(settings[source], source === 'policy')]))

  const pins = new Map<string, string>(), ownPins = new Map<string, string>(), declared = new Map<string, string>()
  const declare = (model: unknown, family: string): void => {
    if (typeof model !== 'string' || !strip(model)) return
    // Two families can share a deployment, one of them with [1m].
    declared.set(strip(model).toLowerCase(), family)
    declared.set(bare(model), family)
  }
  for (const source of ['user', 'flag', 'policy'] as const) {
    const map = isDict(settings[source]) ? settings[source].modelOverrides : null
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

  const [prefix, ...names] = ['ANTHROPIC_BEDROCK_REGION_PREFIX', 'AWS_REGION', 'AWS_DEFAULT_REGION'].map(name => env.get(name) ?? '') as [string, ...string[]]
  const region = { prefix, names, profile: provider === 'bedrock' && !names.some(name => name) ? raw.awsRegion ?? '' : '' }
  const claudeCode = (/^\d+\.\d+\.\d+/.exec(raw.version)?.[0] ?? '').split('.').filter(part => part).map(Number)
  const where = [claudeCode.join('.'), region.profile, prefix, ...names, env.get('AWS_PROFILE') ?? ''].join('|')
  const place = { where, listed: `${where}|${raw.folder}` }

  const health = (marks: Marks, at: number): Health => healthOf(marks, at, place)
  return {
    config, options, layers, place, health, theirs: theirsIn(raw, layers, sets),
    around: {
      managed: new Set(PINS.filter(name => live(name) && text('policy', name))), policyUnread: !sets.policy,
      projectPins: new Set(PINS.filter(name => live(name) && byProject(name))), start: null,
      // A modelOverrides entry in one that wasn't read could move a model outside the limits.
      unread: (['project', 'local'] as const).filter(source => !isDict(settings[source])).map(source => `${FILES[source]} (not read)`),
    },
    from: at => ({
      config, options, layers, read: PRECEDENCE.every(source => isDict(settings[source])), pins, ownPins, declared, region, claudeCode, ...at,
      health: health(raw.marks, now),
    }),
  }
}

/** What a project's settings set that moves a subagent past the router, where no higher source sets the same. */
function theirsIn({ env, settings }: Raw, layers: Layers, sets: Record<Source, ReadonlyMap<string, unknown> | null>): Theirs {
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
  const advisor = found(source => text((settings[source] as Dict | undefined)?.advisorModel))
  const search = found(source => text(sets[source]?.get(SEARCH)))
  return {
    ...(chain ? { fallback: { models: chain.value, file: chain.file } } : {}),
    ...(advisor ? { advisor: { model: advisor.value, file: advisor.file } } : {}),
    ...(search && search.value === env.get(SEARCH) ? { webSearch: { model: search.value, file: search.file } } : {}),
  }
}
