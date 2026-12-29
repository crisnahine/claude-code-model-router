// What was read from this machine, the same whichever way the router runs, turned into what it decides by.
import type { Call } from './call'
import { build } from './config'
import type { Config } from './config'
import { areaOf, bare, TIERS } from './ids'
import { EFFORT, FORCE, LEVEL, VARIABLE, WORKFLOW } from './limits'
import { layerOf, LIST, MAPS, MODES, PRECEDENCE, THEIRS } from './lists'
import type { Layer, Layers, Source } from './lists'
import type { Theirs } from './notes'
import { healthOf } from './records'
import type { Marks } from './records'
import type { Registry } from './registry'
import { MANTLE, optionsOf } from './setup'
import type { Given, Options, SetupInput } from './setup'
import { asText, hashOf, isDict, truthy } from './text'
import type { Dict } from './text'

const SEARCH = 'CLAUDE_CODE_WEB_SEARCH_MODEL'
const CHECKS = 'CLAUDE_CODE_AUTO_MODE_MODEL'
const QUICK = 'ANTHROPIC_SMALL_FAST_MODEL' // goes before the pin of `haiku` for the request that reads a page (measured on 2.1.358)
const CHOOSERS = ['ANTHROPIC_MODEL', 'ANTHROPIC_DEFAULT_MODEL'] // those that name the session's model
/** Whether Claude Code reads the variable `name` with this value: it passes over four words in ANTHROPIC_DEFAULT_MODEL, as if nobody had set it, in capitals and with [1m] too (measured on 2.1.358). */
const isRead = (name: string, value: unknown): boolean => name !== 'ANTHROPIC_DEFAULT_MODEL' || !['default', 'inherit', 'opusplan', 'haiku'].includes(bare(value))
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
const URL_ = 'ANTHROPIC_BASE_URL'
/** What says which server each provider's models come from: its address, or what Claude Code makes that of. The first one set counts. */
const SERVER: Readonly<Record<string, readonly string[]>> = {
  CLAUDE_CODE_USE_BEDROCK: ['ANTHROPIC_BEDROCK_BASE_URL', ...REGION],
  CLAUDE_CODE_USE_MANTLE: ['ANTHROPIC_BEDROCK_MANTLE_BASE_URL', ...REGION],
  CLAUDE_CODE_USE_FOUNDRY: ['ANTHROPIC_FOUNDRY_BASE_URL', 'ANTHROPIC_FOUNDRY_RESOURCE'],
  CLAUDE_CODE_USE_VERTEX: ['ANTHROPIC_VERTEX_BASE_URL', 'CLOUD_ML_REGION'],
  CLAUDE_CODE_USE_ANTHROPIC_AWS: ['ANTHROPIC_AWS_BASE_URL', ...REGION],
  CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD: ['ANTHROPIC_GOOGLE_CLOUD_BASE_URL', 'ANTHROPIC_GOOGLE_CLOUD_LOCATION'],
}
/** Every variable the router reads. */
export const VARIABLES: readonly string[] = [...PINS, ...CLOUDS, PREFIX, URL_, ...new Set(Object.values(SERVER).flat()), SEARCH, CHECKS, QUICK, ...CHOOSERS, ...TIERS.map(pinOf), 'CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS']
export const FILES = { project: '.claude/settings.json', local: '.claude/settings.local.json' } as const

export type Raw = {
  files: { shipped: unknown; user?: unknown; project?: unknown } // models.json and the two model-router.json files
  options: Readonly<Dict> // as the user set them in /config, with what they saved for one that is gone
  env: ReadonlyMap<string, string>
  settings: Partial<Record<Source, unknown>> // each settings source that could be read
  apart?: readonly unknown[] // each settings file of the project's by itself, where a source joins two
  anyCase?: boolean // Windows reads a variable's name in any case
  switched?: string | null // this session's routing switch
  sessionModel?: string | null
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
/** The most bytes of the person's own override file that are read, and of a project's, since a repository's file can be any size. */
export const [OWN_MAX, PROJECT_MAX] = [4 * 1024 * 1024, 64 * 1024]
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
export const isWindows = (path: string): boolean => /^(?:[A-Za-z]:|\/\/)/.test(path)
/** A path from a shell or a tool call, as `slashed` writes it where `root` shows that this is Windows: its Git Bash has `/c/work` for `C:\work`. */
export const pathIn = (root: string, path: string): string =>
  (isWindows(root) ? slashed(path.replace(/^\/([A-Za-z])(?=\/)/, '$1:').replaceAll('\\', '/')) : slashed(path))
/** Whether `short` is the name Windows gives `long` beside its own, such as `RUNNER~1` for `runneradmin`. */
const isShort = (short: string, long: string): boolean => {
  const start = /^([^~]{1,6})~\d+(?:\.|$)/.exec(short)?.[1]
  return start !== undefined && long.replace(/[ .]/g, '').startsWith(start)
}
/** Whether two names lead to the same thing in one folder. Windows takes a name in any case, and by its short form. */
function isAlike(one: string, other: string): boolean {
  const [a, b] = [one.toLowerCase(), other.toLowerCase()]
  return a === b || isShort(a, b) || isShort(b, a)
}
/** The path of `path` under the folder `top`, '' for that folder itself and null for a place outside. Both as `slashed` writes them. On Windows
 *  Git, a link's end and the session can each spell one folder another way. */
export function under(path: string, top: string): string | null {
  const holder = top.replace(/\/$/, '')
  if (path === top) return ''
  if (!top) return null
  if (path.startsWith(`${holder}/`)) return path.slice(holder.length + 1)
  if (!isWindows(path) || !isWindows(top)) return null
  for (let [at, its] = [0, 0]; ;) {
    const [end, itsEnd] = [path.indexOf('/', at), holder.indexOf('/', its)]
    if (!isAlike(path.slice(at, end < 0 ? undefined : end), holder.slice(its, itsEnd < 0 ? undefined : itsEnd))) return null
    if (itsEnd < 0) return end < 0 ? '' : path.slice(end + 1)
    if (end < 0) return null
    ;[at, its] = [end + 1, itsEnd + 1]
  }
}
export const isSame = (one: string, other: string): boolean => under(one, other) === ''
export const joined = (folder: string, path: string): string => `${folder.replace(/\/$/, '')}/${path}`
/** The folder a path lies in, and the path itself for a root. */
export const folderOf = (path: string): string => path.replace(/(?<=[^/])\/[^/]+$|(?<=^\/)[^/]+$/, '').replace(/^[A-Za-z]:$/, '$&/')
/** `folder` and each folder above it up to `top`, or null where it isn't inside. */
export function upTo(folder: string, top: string): string[] | null {
  const inside = under(folder, top)
  if (inside === null) return null
  const found = [folder]
  for (let left = inside ? inside.split('/').length : 0; left; left--) found.push(folderOf(found.at(-1)!))
  return found
}

const cloudsIn = (env: Raw['env']): string[] => CLOUDS.filter(name => truthy(env.get(name)))

/** The server this machine gets its models from, as the health record names it: the provider, and a hash of the address without a login or
 *  a query in it. The address itself is never kept. */
export function serverOf({ env, settings }: Pick<Raw, 'env' | 'settings'>): string {
  const clouds = cloudsIn(env)
  const gateway = ['policy' as const, 'user' as const].map(source => settings[source]).map(read => (isDict(read) ? read.forceLoginGatewayUrl : null)).find(url => typeof url === 'string' && url)
  const chosen = clouds.length ? clouds.map(name => SERVER[name]!.map(one => env.get(one)).find(Boolean)) : [gateway ?? env.get(URL_)]
  const address = chosen.map(one => String(one ?? '').trim().toLowerCase().replace(/[?#][^]*/, '').replace(/\/\/[^/]*@/, '//').replace(/(?<!\/)\/+$/, '')).join(' ')
  const provider = clouds.map(name => name.slice('CLAUDE_CODE_USE_'.length).toLowerCase()).join('+')
  return `${provider || 'anthropic'}:${hashOf(address === 'https://api.anthropic.com' ? '' : address)}`
}

/** The settings sources that are the person's or stand over theirs, and the keys there that hold names of models. */
const MINE = ['user', 'flag', 'policy'] as const
const NAMING = ['model', 'fallbackModel', 'advisorModel', 'modelOverrides', 'modelSettings']
/** Each text in `value`, its keys too. */
const textsIn = (value: unknown): string[] =>
  (typeof value === 'string' ? [value] : value && typeof value === 'object' ? Object.entries(value).flatMap(([key, one]) => [key, ...textsIn(one)]) : [])

/** What a name counts as that the person's own settings give to each of `families`. All of them run the one model then, so it is inside the limits where one of
 *  them is, and counts as the one of those nearest to the limit: the strongest, and the weakest under `min_tier` alone, where a call may run on little more. */
function countsAs(reg: Registry, families: readonly string[], { cap, floor }: Options): Given {
  const inside = families.filter(family => !(cap && reg.stronger(family, cap)) && !reg.stronger(floor, family))
  const counted = reg.byStrength(inside.length ? inside : families)
  const most = counted.at(-1)!
  return { family: floor && !cap && inside.length ? counted[0]! : most, most }
}

/** The most entries and characters that a project's settings may hold of what is worked through here, more than any real one has: each look goes through
 *  them all, and a repository's file can be any size. */
const [ENTRIES, CHARS] = [1_000, 100_000]
/** Whether a project's settings hold more. Only the keys read here count, since a long list of permissions is nothing odd. */
function isVast(read: Dict): boolean {
  let [entries, chars] = [0, 0]
  const holds = (value: unknown, depth: number): boolean => {
    if (typeof value === 'string') return (chars += value.length) > CHARS
    if (!value || typeof value !== 'object' || !depth) return false
    const keys = Object.keys(value)
    entries += keys.length
    return entries > ENTRIES || keys.some(key => holds(key, 0) || holds((value as Dict)[key], depth - 1))
  }
  // Four levels lead to each of the hooks, whose own texts can be long.
  return ['env', 'hooks', LIST, 'deniedModels', ...NAMING].some(key => holds(read[key], 4))
}

/** `isBounded`: a project's file that holds too much counts as unread. With no limit set it doesn't, since leaving a call as it is would let the project
 *  raise it past the session's model. */
export function worldOf(raw: Raw, isBounded = true): World {
  const { env, now } = raw
  const large = THEIRS.filter(source => isBounded && isDict(raw.settings[source]) && isVast(raw.settings[source]))
  const settings = Object.fromEntries(Object.entries(raw.settings).filter(([source, read]) => isDict(read) && !large.includes(source as 'project'))) as Sources
  /** The variables each source sets, null for one that wasn't read or whose `env` is no map. */
  const sets = Object.fromEntries(PRECEDENCE.map(source => {
    const { env: found = {} } = settings[source] ?? { env: null }
    const given = isDict(found) ? Object.entries(found).map(([name, value]) => [raw.anyCase ? name.toUpperCase() : name, value] as const) : null
    return [source, given && new Map(given.filter(([name, value]) => isRead(name, value)))]
  })) as Sets
  const text = (source: Source, name: string): string | null => asText(sets[source]?.get(name))
  const live = (name: string): boolean => !!env.get(name)
  /** Whether a project's settings set the variable, or may, and nothing above them does. */
  const byProject = (name: string): boolean => !text('policy', name) && !text('flag', name)
    && THEIRS.some(source => !sets[source] || ![undefined, null, ''].includes(sets[source].get(name) as null))

  const theirOwn = [...env].filter(([name, value]) => !THEIRS.some(source => text(source, name) === value)).map(([, value]) => value)
  const whole = build(raw.files.shipped, raw.files.user, raw.files.project, textsIn([raw.sessionModel, theirOwn, MINE.map(source => NAMING.map(key => settings[source]?.[key]))]))
  const options = optionsOf(whole.registry, { ...raw.options, ...whole.own }, env, raw.switched ?? null)
  if (large.length && !(options.cap || options.floor)) return worldOf(raw, false)
  // Under a limit only models whose strength the person vouches for count, and any other name is one that nobody can place.
  const config = options.cap || options.floor ? { ...whole, registry: whole.registry.own() } : whole
  const layered = new Map<Dict, Layer>() // a project's file can stand in `apart` too, and be long
  const layerIn = (read: Dict): Layer => layered.get(read) ?? layered.set(read, layerOf(read, read === settings.policy)).get(read)!
  const layers: Layers = Object.fromEntries(Object.entries(settings).map(([source, read]) => [source, layerIn(read)]))

  const pins = new Map<string, string>(), ownPins = new Map<string, string>()
  const written = new Map<string, Set<string>>(), cut = new Map<string, Set<string>>() // the names given, as they stand and with no [1m] at the end
  const declare = (model: unknown, family: string): void => {
    if (typeof model !== 'string' || !model.trim() || MODES.includes(bare(model))) return
    const says = config.registry.family(model) ?? family // a name that tells its family by itself is no other's
    for (const [names, name] of [[written, model.trim().toLowerCase()], [cut, bare(model)]] as const) names.set(name, (names.get(name) ?? new Set()).add(says))
  }
  for (const source of MINE) {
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

  // Two families can share a deployment, one of them with [1m]. The name without it is the other's then.
  const declared = new Map([...written, ...[...cut].filter(([name]) => !written.has(name))].map(([name, families]) => [name, countsAs(config.registry, [...families], options)]))

  const files = (raw.apart ?? THEIRS.map(source => settings[source])).filter(isDict).filter(read => !isBounded || !isVast(read)).map(layerIn)
  const whose = new Map([LIST, MAPS, ...config.registry.names.map(pinOf)].flatMap(name => {
    const found = THEIRS.filter(source => (name === LIST ? layers[source]?.allow : name === MAPS ? layers[source]?.given.size : text(source, name)))
    return found.length ? [[name, `this folder's ${found.map(source => FILES[source]).join(' and ')}`] as const] : []
  }))

  // A project's advisor is told of and held also where its file counts as unread.
  const named = { ...settings, ...Object.fromEntries(large.map(source => [source, { advisorModel: (raw.settings[source] as Dict).advisorModel }])) }
  const theirs = { ...theirsIn(env, named, layers, sets), ...(large.length ? { vast: large.map(source => FILES[source]) } : {}) }
  // Nothing tells of --model, nor whose a model is that an agent file, a skill or a command chose. A name they give for a family is theirs wherever it comes from.
  const chosen = [...declared.keys(), ...MINE.flatMap(source => [settings[source]?.model, ...CHOOSERS.map(name => text(source, name))]), ...CHOOSERS.map(name => (byProject(name) || !isRead(name, env.get(name)) ? null : env.get(name)))]
  const ownNames = new Set(chosen.flatMap(name => (typeof name === 'string' && name ? [bare(name)] : [])))
  const isNamed = ownNames.size > 0 || pins.size > 0 || PRECEDENCE.some(source => !settings[source] || !!settings[source].model || CHOOSERS.some(name => text(source, name)))
  const isTheirs = (family: string | null): boolean => !!family && !config.registry.trusted(family)
  const isGateway = (['policy', 'user'] as const).some(source => settings[source]?.forceLoginMethod === 'gateway' || !!settings[source]?.forceLoginGatewayUrl)
  const clouds = cloudsIn(env)
  const isOwnForm = clouds.some(name => OWN_FORM.includes(name))

  return {
    config, options, layers, theirs,
    around: {
      managed: new Set(PINS.filter(name => live(name) && text('policy', name))), policyUnread: !sets.policy,
      // Claude Code takes WORKFLOW from no project (measured on 2.1.357), so the value it has is the person's.
      projectPins: new Set(PINS.filter(name => name !== WORKFLOW && live(name) && byProject(name))),
      // A modelOverrides entry in one that wasn't read could move a model outside the limits.
      unread: THEIRS.filter(source => !settings[source]).map(source => `${FILES[source]} (${large.includes(source as 'project') ? 'too much in it' : 'not read'})`),
    },
    // Nothing tells who chose the model that the calling agent runs on, so a project says nothing of what that name stands for.
    from: at => ({ ownNames, isNamed, config: isTheirs(config.registry.family(at.parent)) ? { ...config, registry: config.registry.own() } : config, options, layers, files, whose, pins, ownPins, declared, isCloud: isGateway || !!clouds.length, isOwnForm, ...regionOf(env), onMantle: truthy(env.get('CLAUDE_CODE_USE_MANTLE')),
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

/** The models that hooks of type `agent` and `prompt`, or one of them, name in one settings file or a skill's. */
export function hookModels(hooks: unknown, kinds: readonly unknown[] = ['agent', 'prompt']): string[] {
  const list = (value: unknown): unknown[] => (Array.isArray(value) ? value : [])
  const all = Object.values(isDict(hooks) ? hooks : {}).flatMap(list).flatMap(group => (isDict(group) ? list(group.hooks) : []))
  return all.flatMap(hook => (isDict(hook) && kinds.includes(hook.type) && typeof hook.model === 'string' ? [hook.model] : []))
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
  // Once a session runs with an advisor, Claude Code names its model among the flags too, so there a project's own is still the project's (measured on 2.1.358).
  const own = text(settings.local?.advisorModel) ?? text(settings.project?.advisorModel)
  const advisor = own === text(settings.user?.advisorModel) ? null : found(source => (source === 'flag' && settings.flag?.advisorModel === own ? null : text(settings[source]?.advisorModel)))
  /** What a project's `env` sets, where the session runs with it. */
  const variable = (name: string): { model: string; file: string } | null => {
    const by = found(source => text(sets[source]?.get(name)))
    return by && by.value === env.get(name) ? { model: by.value, file: by.file } : null
  }
  const [search, checks] = [variable(SEARCH), variable(CHECKS)]
  const key = env.get(QUICK) ? QUICK : pinOf('haiku')
  const pages = variable(key)
  const setter = (key: string, read: (source: Source) => unknown): NonNullable<Theirs['session']> => {
    const by = found(source => text(read(source)))
    return by ? [{ key, value: by.value, file: by.file }] : []
  }
  const session = [...setter('model', source => settings[source]?.model), ...setter('agent', source => settings[source]?.agent),
    ...CHOOSERS.flatMap(name => setter(name, source => sets[source]?.get(name)))]
  // The hooks of every source run, so nothing above a project's takes the place of its own.
  const hooks = (['project', 'local'] as const).flatMap(source => hookModels(settings[source]?.hooks).map(model => ({ model, file: FILES[source] })))
  return {
    ...(chain ? { fallback: { models: chain.value, file: chain.file } } : {}),
    ...(advisor ? { advisor: { model: advisor.value, file: advisor.file } } : {}),
    ...(search ? { webSearch: search } : {}),
    ...(pages ? { pages: { key, ...pages } } : {}),
    ...(checks ? { checks } : {}),
    ...(session.length ? { session } : {}),
    ...(hooks.length ? { hooks } : {}),
  }
}
