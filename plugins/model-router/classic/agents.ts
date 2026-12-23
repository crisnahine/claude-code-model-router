// The file behind an agent or a skill, found where Claude Code looks for it.
import { open, readdir, realpath, stat } from 'node:fs/promises'
import { basename, dirname, join, relative } from 'node:path'
import { setImmediate as turn } from 'node:timers/promises'
import { defines, definitionOf, leafIn, loose, nameIn } from '../hooks/core/agents'
import { unseen } from '../hooks/core/claude'
import { isDict, truthy } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import type { Definition } from '../hooks/core/types'
import { parsed } from '../hooks/core/world'
import { budget, each } from './budget'
import type { Spend } from './budget'
import { textOf } from './machine'
import type { Host, Place } from './machine'

const MANIFEST = '.claude-plugin/plugin.json'
const MARKET = '.claude-plugin/marketplace.json'
const HEAD = 24_000 // how much of a file is read
const MOST = 5_000 // the entries looked at under one folder; a repository can hold any number
const AT_ONCE = 100 // files open at a time
const COMMON = ['general-purpose', 'Explore', 'Plan'] // built-in agents of every session, but for the variables below; the rest are missing in some
const BUILT_IN = [...COMMON, 'web-fetch', 'claude', 'claude-code-guide', 'statusline-setup']
/** Those this session may have: one variable takes two of them away, and another all of them in a `-p` run (env-vars.md). */
const builtIn = ({ env }: Host): readonly string[] =>
  (truthy(env.CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS) && env.CLAUDE_CODE_ENTRYPOINT?.startsWith('sdk') ? []
    : truthy(env.CLAUDE_CODE_DISABLE_EXPLORE_PLAN_AGENTS) ? BUILT_IN.filter(name => name !== 'Explore' && name !== 'Plan') : BUILT_IN)

/** An agent's file. For one that `isAside` below a folder `node_modules`, Claude Code makes a stand-in of its name, which has no tools and
 *  no model of its own (measured). */
type Found = { path: string; text: string; name: string | null | undefined; isAside: boolean }
const isInModules = (path: string): boolean => /[\\/]node_modules[^\w-]*[\\/]/i.test(path)

/** What `read` makes of each file. A repository chose their text, and the hook's own time limit can only end it between two files. */
async function eachOf<T, R>(files: readonly T[], read: (file: T) => R): Promise<R[]> {
  const all: R[] = []
  for (const file of files) {
    await turn()
    all.push(read(file))
  }
  return all
}

/** The first `HEAD` bytes of a file, or null where it can't be read. */
export async function headOf(path: string): Promise<string | null> {
  const file = await open(path).catch(() => null)
  if (!file) return null
  try {
    const { buffer, bytesRead } = await file.read(Buffer.alloc(HEAD), 0, HEAD, 0)
    return buffer.toString('utf8', 0, bytesRead).replaceAll('\r\n', '\n')
  } catch {
    return null
  } finally {
    await file.close()
  }
}

/** The Markdown files under `folder` that Claude Code reads, at any depth and with links followed, or null for more than `MOST` entries.
 *  It passes over what it can't open, and so does this. `again` is told of a link to a folder already looked at, whose files get no second name.
 *  Those below a folder `node_modules` come only where they are asked for. */
export async function filesIn(folder: string, again?: () => void, hasModules = false): Promise<string[] | null> {
  if (folder.endsWith('.md') && (await stat(folder).catch(() => null))?.isFile()) return [folder]
  const [found, folders, seen]: [string[], string[], Set<string>] = [[], [folder], new Set()]
  let count = 0
  for (const at of folders) {
    const own = await realpath(at).catch(() => at)
    if (seen.has(own)) {
      again?.()
      continue
    }
    seen.add(own)
    const entries = await readdir(at, { withFileTypes: true }).catch(() => [])
    count += entries.length
    if (count > MOST) return null
    for (const entry of entries) {
      const path = join(at, entry.name)
      const kind = entry.isSymbolicLink() ? await stat(path).catch(() => null) : entry
      if (kind?.isDirectory() && (hasModules || entry.name !== 'node_modules')) folders.push(path)
      if (kind?.isFile() && entry.name.endsWith('.md')) found.push(path)
    }
  }
  return found
}

/** The agent files under `folder`, null where there are too many to look at. */
async function agentsIn(folder: string, hasModules: boolean): Promise<Found[] | null> {
  const paths = await filesIn(folder, undefined, hasModules)
  if (!paths) return null
  const all: Found[] = []
  for (let n = 0; n < paths.length; n += AT_ONCE) {
    const texts = await Promise.all(paths.slice(n, n + AT_ONCE).map(async path => {
      const [text, aside] = [await headOf(path), isInModules(path.slice(folder.length))]
      return { path, isAside: aside, text: aside ? text?.replace(/^(?:model|effort):.*$/gm, '') ?? null : text }
    }))
    // Shorter than half of `HEAD`, a text is a whole file, however its lines end.
    all.push(...(await eachOf(texts, ({ path, text, isAside }) => (text === null ? [] : [{ path, text, isAside, name: nameIn(text, text.length < HEAD / 2) }]))).flat())
  }
  return all
}

const jsonIn = async (path: string): Promise<Dict> => parsed(await textOf(path).catch(() => null))
const dictOf = (value: unknown): Dict => (isDict(value) ? value : {})
const isPath = (value: unknown): value is string => typeof value === 'string' && !!value

/** What a marketplace says of a plugin, and where the plugin lies in one that is a folder of this machine, which Claude Code runs it from as
 *  it is now. */
async function inMarket(market: unknown, plugin: string): Promise<{ entries: Dict[]; sources: string[] }> {
  const { source: from, installLocation } = dictOf(market)
  const { source: kind, path } = dictOf(from)
  const isHere = kind === 'directory' || kind === 'file'
  const at = isHere ? path : installLocation
  if (!isPath(at)) return { entries: [], sources: [] }
  const { plugins, metadata } = await jsonIn(kind === 'file' ? at : join(at, MARKET))
  const entries = (Array.isArray(plugins) ? plugins : []).map(dictOf).filter(one => one.name === plugin)
  const top = kind === 'file' ? dirname(dirname(at)) : at
  const base = dictOf(metadata).pluginRoot
  return { entries, sources: !isHere ? [] : entries.map(({ source }) => source).filter(isPath).flatMap(source => [join(top, source), ...(isPath(base) ? [join(top, base, source)] : [])]) }
}

/** The folders of skills that hold a whole plugin each, with the name it goes by. */
async function amongSkills(folders: readonly string[], spend: Spend): Promise<{ root: string; name: string }[]> {
  const listed = await Promise.all([...new Set(folders)].map(folder => readdir(join(folder, 'skills')).then(names => names.map(name => join(folder, 'skills', name)), () => [])))
  return (await each(listed.flat(), spend, async root => {
    const text = await textOf(join(root, MANIFEST)).catch(() => null)
    spend(0)
    return text === null ? [] : [{ root, name: String(parsed(text).name ?? basename(root)) }]
  })).flat()
}

const BESIDE = '@skills-dir' // ends the ID of a plugin that lies in a folder of skills
/** A folder a plugin runs from, with the ID that settings turn the plugin on by, and what its marketplace says it holds, now and as it was
 *  installed. */
export type Root = { id: string; path: string; told: Dict[] }

/** The folders a plugin runs from, or with no name those of every plugin. */
export async function rootsOf(host: Host, { config, plugins, near, main }: Place, plugin: string | null, spend = budget()): Promise<Root[]> {
  if (plugin === 'model-router') return [{ id: plugin + BESIDE, path: host.plugin, told: [] }]
  const projects = [...near, ...(main ? [main] : [])].map(folder => join(folder, '.claude'))
  const [installed, markets, loose] = await Promise.all([jsonIn(join(plugins, 'installed_plugins.json')), jsonIn(join(plugins, 'known_marketplaces.json')), amongSkills([config, ...projects], spend)])
  const roots = await Promise.all(Object.entries(dictOf(installed.plugins)).map(async ([id, copies]): Promise<Root[]> => {
    const [name = '', market = ''] = id.split('@')
    if (plugin !== null && name !== plugin) return []
    const { entries, sources } = await inMarket(markets[market], name)
    const held = (Array.isArray(copies) ? copies : []).map(dictOf)
    const told = [...entries, ...held.map(copy => dictOf(copy.entryDeclarations))]
    return [...new Set([...held.map(copy => copy.installPath), ...sources].filter(isPath))].map(path => ({ id, path, told }))
  }))
  return [...roots.flat(), ...loose.filter(({ name }) => plugin === null || name === plugin).map(({ root, name }) => ({ id: name + BESIDE, path: root, told: [] }))]
}

/** A file or a folder of a plugin's. A command that its manifest or its marketplace describes has the `name` given there, and may have its
 *  text there in place of a file, and a model that goes before the file's. */
export type Part = { path: string; name?: string; text?: string; model?: unknown }

/** Where a plugin keeps what it has of one kind: the folder of that name, and what its manifest and its marketplace list. */
export async function pluginFiles({ path: root, told }: Root, kind: 'agents' | 'skills' | 'commands' | 'workflows'): Promise<Part[]> {
  const manifest = join(root, MANIFEST)
  const listed = [await jsonIn(manifest), ...told].map(one => one[kind]).flatMap((value): Dict[] => (isDict(value)
    ? Object.entries(value).map(([name, one]) => ({ ...(isDict(one) ? one : { source: one }), name })) : (Array.isArray(value) ? value : [value]).map(source => ({ source }))))
  return [{ path: join(root, kind) }, ...listed.flatMap(({ source, name, content, model }): Part[] => {
    const own = typeof name === 'string' ? { name, model } : {}
    if (typeof content === 'string') return [{ ...own, path: manifest, text: content }]
    return isPath(source) && !source.split(/[\\/]/).includes('..') ? [{ ...own, path: join(root, source) }] : []
  })]
}

/** The one of `names` that Claude Code takes `written` for: the same to the letter, or else the only one that reads alike. */
function meant(names: readonly string[], written: string): string {
  if (names.includes(written)) return written
  const alike = [...new Set(names)].filter(name => loose(name) === loose(written))
  return alike.length === 1 ? alike[0]! : written
}

/** What Claude Code starts for the agents of one hook: `nameOf` gives the name of the one it takes a call's for, and `define` the definition
 *  it runs for a name, null for its own fork, which has none. An agent that a skill starts, whose name is `by`, carries no model from the
 *  router, so there a definition is unknown unless Claude Code surely runs it. */
export type Agents = { nameOf: (written: string) => Promise<string>; define: (agent: string, by?: string) => Promise<Definition | null> }
export function finder(host: Host, place: Place, settings: Dict = {}): Agents {
  const read = new Map<string, Promise<Found[] | null>>() // each folder is read once
  const textsIn = (folder: string, hasModules = false): Promise<Found[] | null> => {
    const key = `${hasModules} ${folder}`
    if (!read.has(key)) read.set(key, agentsIn(folder, hasModules))
    return read.get(key)!
  }
  const inPlugin = async (plugin: string): Promise<(Found[] | null)[]> =>
    Promise.all((await Promise.all((await rootsOf(host, place, plugin)).map(root => pluginFiles(root, 'agents')))).flat().map(({ path }) => textsIn(path)))
  /** Whether the settings turn a plugin on, as the strongest that name it say. One in a folder of skills is on where none does. */
  const isOn = ({ id }: Root): boolean => (['policy', 'local', 'project', 'user'].map(source => dictOf(dictOf(settings[source]).enabledPlugins)[id]).find(on => on !== undefined) ?? id.endsWith(BESIDE)) === true
  /** The files that surely give a plugin's agent this name. Each folder that has a plugin of that name has to have one, since only one of
   *  them runs. The name holds the folders below `agents` too, which a manifest's own list takes the place of (measured). */
  const heldBy = async (agent: string, by: string): Promise<Found[]> => {
    const [plugin, ...rest] = agent.split(':')
    const all = await rootsOf(host, place, plugin!)
    const on = all.filter(isOn)
    const held = await Promise.all((on.length || !by.startsWith(`${plugin}:`) ? on : all).map(async root => {
      const [usual, ...listed] = await pluginFiles(root, 'agents')
      const { agents } = await jsonIn(join(root.path, MANIFEST))
      const parts = [...(agents === undefined ? [usual!] : []), ...listed.filter(({ path }) => path.endsWith('.md'))]
      return (await Promise.all(parts.map(async ({ path: top }) => {
        const isNamed = ({ path, text }: Found): boolean => [...relative(top, path).split(/[\\/]/).slice(0, -1), ''].join(':') + (leafIn(text, basename(path, '.md')) ?? ':') === rest.join(':')
        return (await textsIn(top) ?? []).filter(file => !file.isAside && isNamed(file))
      }))).flat()
    }))
    return held.every(files => files.length) ? held.flat() : []
  }
  const own = join(place.config, 'agents')
  // Managed files win, then the project's, the nearest folder first, then the added folders', then the person's own (sub-agents.md).
  const folders: readonly (readonly [string, string | null])[] = [
    [join(host.managed, '.claude/agents'), 'policySettings'],
    ...[...place.up, ...(place.main ? [place.main] : [])].map(folder => [join(folder, '.claude/agents'), 'projectSettings'] as const).filter(([folder]) => folder !== own),
    ...place.added.map(folder => [join(folder, '.claude/agents'), null] as const),
    [own, 'userSettings'],
  ]
  /** The names the files outside plugins give their agents. */
  const names = async (): Promise<string[]> => (await Promise.all(folders.map(([folder]) => textsIn(folder)))).flatMap(texts => (texts ?? []).flatMap(({ name }) => name ?? []))

  return {
    nameOf: async written => {
      const [first, ...rest] = written.normalize('NFKC').split(':')
      if (!rest.length) {
        const known = [...await names(), ...builtIn(host)]
        // Claude Code's own fork stands in no list, so any file whose name reads alike goes before it.
        return meant(known.some(name => loose(name) === 'fork') ? known : [...known, 'fork'], written)
      }
      const plugins = Object.keys(dictOf((await jsonIn(join(place.plugins, 'installed_plugins.json'))).plugins)).map(id => id.split('@')[0]!)
      const plugin = meant([...plugins, 'model-router'], first!)
      const leaves = (await inPlugin(plugin)).flatMap(texts => (texts ?? []).map(({ path, name }) => name ?? basename(path, '.md')))
      return [plugin, ...rest.slice(0, -1), meant(leaves, rest.at(-1)!)].join(':')
    },
    define: async (agent, by) => {
      if (agent.includes(':')) return definitionOf(agent, { source: 'plugin', description: null }, by !== undefined ? await heldBy(agent, by) : (await inPlugin(agent.split(':')[0]!)).flatMap(texts => texts ?? []))
      for (const [folder, source] of folders) {
        const texts = await textsIn(folder, by !== undefined)
        const near = texts?.filter(({ name }) => name === agent || name === undefined) ?? []
        const isOwn = await eachOf(near, ({ text, isAside }) => defines(text, agent, by !== undefined && !isAside))
        const all = near.filter((_, n) => isOwn[n] !== false)
        const fits = all.some(file => !file.isAside) ? all.filter(file => !file.isAside) : all
        if (texts && !fits.length) continue
        // Claude Code leaves an added folder out where the person doesn't trust it or Git has tracked the settings, which nothing here tells.
        return source ? definitionOf(agent, { source, description: null }, isOwn.includes(undefined) ? [] : fits) : unseen(agent)
      }
      // Where this session has no such built-in agent, Claude Code runs a file's whose name reads alike.
      const isBuiltIn = builtIn(host).includes(agent)
      if (!(isBuiltIn && COMMON.includes(agent)) && (await names()).some(name => loose(name) === loose(agent))) return unseen(agent)
      if (agent === 'fork') return null
      // No project's file can be the one left: it's an agent given with --agents or of a folder added with --add-dir.
      return definitionOf(agent, { source: isBuiltIn ? 'built-in' : 'flagSettings', description: null }, [])
    },
  }
}
