// The plugins of this machine as Claude Code takes them: where each lies, whether it runs, and what its manifest and its marketplace say it
// holds. All of it was measured on 2.1.357.
import { readdir, stat } from 'node:fs/promises'
import { basename, delimiter, dirname, isAbsolute, join, resolve, sep } from 'node:path'
import { isDict } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import { parsed } from '../hooks/core/world'
import { budgetOf, each } from './budget'
import type { Spend } from './budget'
import { fromHome, real, textOf, wordOf } from './machine'
import type { Host, Place } from './machine'

const MANIFEST = '.claude-plugin/plugin.json'
const MARKET = '.claude-plugin/marketplace.json'
const BESIDE = '@skills-dir' // ends the ID of a plugin that lies in a folder of skills
const OWN = 'model-router'
const LARGEST = 16 * 1024 * 1024
const LOCK = 'strictPluginOnlyCustomization'
/** The keys of a manifest that take paths, each with the end those have, and the others that don't take any value. */
const PATHS: Readonly<Record<string, string>> = { skills: '', commands: '', workflows: '', outputStyles: '', types: '.d.ts', agents: '.md',
  hooks: '.json', mcpServers: '.json', lspServers: '.json' }
const FORMED = ['dependencies', 'engines', 'userConfig', 'channels', 'settings', 'experimental', 'themes', 'monitors']

/** A file's text, null where there is none and '' where it can't be read or is over `LARGEST`. Claude Code takes a manifest of any size. */
const wholeOf = async (path: string): Promise<string | null> => await textOf(path, LARGEST).catch(() => '') ?? (await stat(path).catch(() => null) ? '' : null)
const jsonIn = async (path: string): Promise<Dict> => parsed(await wholeOf(path))
const dictOf = (value: unknown): Dict => (isDict(value) ? value : {})
const isPath = (value: unknown): value is string => typeof value === 'string' && !!value
const isFolder = (path: string): Promise<boolean> => stat(path).then(one => one.isDirectory(), () => false)
const isWithin = (folder: string, path: string): boolean => path === folder || path.startsWith(folder.endsWith(sep) ? folder : folder + sep)
/** Whether a file of a plugin's lies in its folder once every link is followed. Claude Code loads no other. */
export const isInside = async (folder: string, path: string): Promise<boolean> => isWithin(await real(folder), await real(path))

/** Whether settings lock a kind of customization to plugins and the organization's own files, or with no `kind` any of them. A value that is
 *  no list locks them all. */
function locks(settings: Dict, kind?: 'agents' | 'skills'): boolean {
  const lock = settings[LOCK] ?? false
  return Array.isArray(lock) ? (kind ? lock.includes(kind) : lock.length > 0) : lock !== false
}
/** Whether the organization locks a kind, undefined where it may: its settings can't be read, or its server once sent the lock. */
export async function lockOf({ config }: Place, { policy }: Dict, kind: 'agents' | 'skills'): Promise<boolean | undefined> {
  if (isDict(policy) && locks(policy, kind)) return true
  const sent = await textOf(join(config, 'remote-settings.json')).catch(() => undefined)
  return !isDict(policy) || sent === undefined || locks(parsed(sent), kind) ? undefined : false
}

/** A folder a plugin may run from, with the plugin's name, its manifest, and what its marketplace says it holds, now and as it was installed.
 *  Of two with one name the lower `rank` goes first: 0 for a marketplace's or the session's, 1 for one in the person's folder of skills, 2 for one in a
 *  project's. `isOn` is what the settings say, undefined where they say nothing. `isSure` marks one that Claude Code loads if it is on, which
 *  is never a project's: it loads that at the top of a trusted folder alone. */
export type Root = { path: string; name: string; manifest: Dict; told: Dict[]; rank: 0 | 1 | 2; isOn: boolean | undefined; isSure: boolean }

/** Whether Claude Code surely takes a manifest. For one key in a form it doesn't take, it leaves the whole plugin out, and what is named like it
 *  goes first then. Of a key that may hold more than paths only those count here. */
function isTaken({ name, version = '', defaultEnabled = true, ...others }: Dict): boolean {
  const isFile = (one: unknown, end: string): boolean => isPath(one) && one.startsWith('./') && one.endsWith(end) // it may lead out of the plugin
  return typeof name === 'string' && /^[\w.-]+$/.test(name) && typeof version === 'string' && typeof defaultEnabled === 'boolean'
    && Object.entries(others).every(([key, value]) => (key in PATHS ? [value].flat().every(one => isFile(one, PATHS[key]!)) : !FORMED.includes(key)))
}

type Market = { plugins: Dict[]; tops: string[]; isHere: boolean }
/** A marketplace: the plugins it lists, the folders their paths may start from, and whether it is a folder of this machine, from which Claude
 *  Code runs a plugin as it is now. */
async function marketOf(market: unknown): Promise<Market> {
  const { source, installLocation } = dictOf(market)
  const { source: kind, path } = dictOf(source)
  const isHere = kind === 'directory' || kind === 'file'
  const at = isHere ? path : installLocation
  if (!isPath(at)) return { plugins: [], tops: [], isHere }
  const { plugins, metadata } = await jsonIn(kind === 'file' ? at : join(at, MARKET))
  const [top, base] = [kind === 'file' ? dirname(dirname(at)) : at, dictOf(metadata).pluginRoot]
  return { plugins: (Array.isArray(plugins) ? plugins : []).map(dictOf), tops: [top, ...(isPath(base) ? [join(top, base)] : [])], isHere }
}

/** The folders the plugins of marketplaces may run from. Of a plugin's install records Claude Code takes the first that is for every project
 *  or for this one and whose files are there. One with no record runs from its marketplace, or from a copy left in the cache. One that the
 *  settings turn on and nothing shows gets a folder that isn't there. */
async function installed({ plugins, near, main }: Place, settings: Dict, spend: Spend): Promise<Root[]> {
  const [held, known] = await Promise.all(['installed_plugins.json', 'known_marketplaces.json'].map(name => jsonIn(join(plugins, name)))) as [Dict, Dict]
  const records = dictOf(held.plugins)
  const tops = await Promise.all([near.at(-1)!, ...(main ? [main] : [])].map(real))
  const isOurs = async (path: string): Promise<boolean> => { const at = await real(path); return tops.some(top => isWithin(top, at)) }
  const { policy } = settings
  const isFree = isDict(policy) && !['strictKnownMarketplaces', 'allowedMarketplaces', 'blockedMarketplaces'].some(key => policy[key])
  const markets = new Map<string, Promise<Market>>()
  const named = Object.values(settings).flatMap(one => Object.keys(dictOf(dictOf(one).enabledPlugins))).filter(id => !id.endsWith(BESIDE))
  return (await each([...new Set([...Object.keys(records), ...named])], spend, async (id): Promise<Root[]> => {
    const [entry = '', market = ''] = id.split('@')
    if (!markets.has(market)) markets.set(market, marketOf(known[market]))
    const { plugins: entries, tops: from, isHere } = await markets.get(market)!
    const told = entries.filter(one => one.name === entry)
    const copies = (Array.isArray(records[id]) ? records[id] as unknown[] : []).map(dictOf)
    const isUsed = async ({ installPath, projectPath }: Dict): Promise<boolean> =>
      isPath(installPath) && await isFolder(installPath) && (!isPath(projectPath) || await isOurs(projectPath))
    const at = (await Promise.all(copies.map(isUsed))).indexOf(true)
    const copy = copies[at]
    // One behind a record for another project may be new: where more than the project's settings turn the plugin on, Claude Code adds it once
    // the session has passed the plugin over (measured).
    const isLate = at > 0 && [policy, settings.local, settings.user].some(one => dictOf(dictOf(one).enabledPlugins)[id] === true)
    const sources = isHere || !copies.length ? told.map(({ source }) => source).filter(isPath).flatMap(source => from.map(top => resolve(top, source))) : []
    const areThere = await Promise.all(sources.map(isFolder))
    const lying = sources.filter((_, n) => areThere[n])
    const cache = join(plugins, 'cache', market, entry)
    const kept = copies.length ? [] : (await readdir(cache).catch(() => [])).map(name => join(cache, name))
    const paths = isHere && lying.length ? lying : copy ? [copy.installPath as string] : [...lying, ...kept]
    // Claude Code passes over a word that is no `true`, `false` or list, and a list turns nothing on.
    const word = wordOf(settings, ({ enabledPlugins }) => [dictOf(enabledPlugins)[id]].find(one => typeof one === 'boolean' || Array.isArray(one)))
    const isOn = !paths.length || word === undefined ? undefined : word === true
    return Promise.all((paths.length ? paths : [cache]).map(async (path): Promise<Root> => {
      const text = await wholeOf(join(path, MANIFEST))
      const manifest = parsed(text)
      const isAlone = ((!!copy && !isLate) || isHere) && paths.length === 1
      const isSure = isFree && isAlone && told.length > 0 && (text === null || isTaken(manifest)) && !await isOurs(path)
      const says = [...told, ...copies.map(one => dictOf(one.entryDeclarations))]
      return { path: resolve(path), name: isPath(manifest.name) ? manifest.name : entry, manifest, told: says, rank: 0, isOn, isSure }
    }))
  })).flat()
}

/** Whether the organization keeps out the plugins that lie in a folder of skills, as any lock does, and a list of marketplaces without them. */
function shutsBeside(policy: Dict): boolean {
  const has = (list: unknown): boolean => Array.isArray(list) && list.some(one => dictOf(one).source === 'skills-dir')
  const allowed = policy.strictKnownMarketplaces ?? policy.allowedMarketplaces
  return locks(policy) || (!!allowed && !has(allowed)) || has(policy.blockedMarketplaces)
}

/** The plugins that a variable gives for the session, each a folder it names or one in there, and those in the folders of skills. One of the
 *  session's that is off keeps no other of its name out. */
async function beside({ env, home }: Host, { config, near, main }: Place, settings: Dict, spend: Spend): Promise<Root[]> {
  const given = (env.CLAUDE_CODE_PLUGIN_DIRS ?? '').split(delimiter).map(path => fromHome(path.trim(), home)).filter(isAbsolute).map(path => resolve(path))
  const folders = [...new Set([config, ...[...near, ...(main ? [main] : [])].map(folder => join(folder, '.claude'))])].map(folder => join(folder, 'skills'))
  const listed = await Promise.all([...given, ...folders].map(folder => readdir(folder).then(names => names.map(name => join(folder, name)), () => [])))
  const isShut = shutsBeside(dictOf(settings.policy))
  return (await each([...given, ...listed.flat()], spend, async (path): Promise<Root[]> => {
    const text = await wholeOf(join(path, MANIFEST))
    spend(0)
    if (text === null && !(given.includes(path) && (await readdir(path).catch(() => [])).some(name => /^(?:skills|commands|agents|SKILL\.md)$/i.test(name)))) return []
    const manifest = parsed(text)
    const name = isPath(manifest.name) ? manifest.name : basename(path)
    const rank = [path, dirname(path)].some(one => given.includes(one)) ? 0 : dirname(path) === folders[0] ? 1 : 2
    const word = wordOf(settings, ({ enabledPlugins }) => dictOf(enabledPlugins)[name + (rank ? BESIDE : '@inline')])
    const isOn = !(rank && isShut) && (word ?? manifest.defaultEnabled ?? true) === true
    return [{ path, name, manifest, told: [], rank, isOn: isOn || undefined, isSure: rank === 1 && isDict(settings.policy) && isTaken(manifest) }]
  })).flat()
}

/** Each folder a plugin of this session may run from. Of two plugins with one name Claude Code loads the one of the lower rank, and one of a
 *  marketplace that is turned off still keeps the others out. Where none of a name is on, all are here: `--settings`, which no hook sees, may
 *  turn one on. The router itself runs from where this hook does. */
export async function rootsOf(host: Host, place: Place, settings: Dict, spend = budgetOf(host)): Promise<Root[]> {
  const found = (await Promise.all([installed(place, settings, spend), beside(host, place, settings, spend)])).flat()
  const own = await real(host.plugin)
  const ours = new Set((await each(found.filter(({ name }) => name === OWN), spend, async root => (await real(root.path) === own ? [root] : []))).flat())
  const all: Root[] = ours.size ? found.map(root => (ours.has(root) ? { ...root, isOn: true, isSure: true } : root)) : [...found.filter(({ name }) => name !== OWN),
    { path: host.plugin, name: OWN, manifest: await jsonIn(join(host.plugin, MANIFEST)), told: [], rank: 0, isOn: true, isSure: true }]
  // What the plugins of one name have in common, since a repository's settings can name thousands.
  const off = new Set(all.filter(({ rank, isOn }) => !rank && isOn === false).map(({ name }) => name))
  const now = all.map(root => (root.rank > 0 && off.has(root.name) ? { ...root, isOn: false } : root))
  const on = new Set(now.filter(({ isOn }) => isOn).map(({ name }) => name))
  const least = new Map<string, number>() // the lowest rank of those that are surely loaded
  for (const { name, rank, isOn, isSure } of now) if (isOn && isSure) least.set(name, Math.min(rank, least.get(name) ?? rank))
  return now.filter(({ name, rank, isOn }) => (isOn ? (least.get(name) ?? rank) >= rank : !on.has(name)))
}

/** A file or a folder of a plugin's. A command that its manifest or its marketplace describes has the `name` given there, and may have its
 *  text there in place of a file, and a model that goes before the file's. `isUsual` marks the folder with the kind's own name, and
 *  `isUnsure` one that Claude Code may pass over. */
export type Part = { path: string; isUsual?: boolean; isUnsure?: boolean; name?: string; text?: string; model?: unknown }

/** Where a plugin keeps what it has of one kind: the folder of that name, and what its manifest and its marketplace list. The manifest's own
 *  list takes the folder's place, but for skills. So may a marketplace's list of skills, for a plugin that is the marketplace itself. A path
 *  that leads out of the plugin counts for nothing, nor does one with a backslash but on Windows. */
export function partsOf({ path: root, manifest, told }: Root, kind: 'agents' | 'skills' | 'commands' | 'workflows'): Part[] {
  const listed = [manifest, ...told].map(one => one[kind]).flatMap((value): Dict[] => (isDict(value)
    ? Object.entries(value).map(([name, one]) => ({ ...(isDict(one) ? one : { source: one }), name })) : [value].flat().map(source => ({ source }))))
  const isMarket = told.some(({ skills, source, relativeSource }) => skills !== undefined && /^\.\/?$/.test(String(source ?? relativeSource)))
  const usual = kind === 'skills' || manifest[kind] === undefined ? [{ path: join(root, kind), isUsual: true, isUnsure: kind === 'skills' && isMarket }] : []
  return [...usual, ...listed.flatMap(({ source, name, content, model }): Part[] => {
    const own = typeof name === 'string' ? { name, model } : {}
    if (typeof content === 'string') return [{ ...own, path: join(root, MANIFEST), text: content }]
    const path = isPath(source) && !(sep === '/' && source.includes('\\')) ? resolve(join(root, source)) : ''
    return isWithin(root, path) ? [{ ...own, path }] : []
  })]
}
