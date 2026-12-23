// The file behind an agent or a skill, found where Claude Code looks for it.
import { open, readdir, stat } from 'node:fs/promises'
import { basename, dirname, join } from 'node:path'
import { definitionOf } from '../hooks/core/agents'
import { unseen } from '../hooks/core/claude'
import { isDict } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import type { Definition } from '../hooks/core/types'
import { parsed } from '../hooks/core/world'
import { isMissing, textOf } from './machine'
import type { Host, Place } from './machine'

const MANIFEST = '.claude-plugin/plugin.json'
const HEAD = 24_000 // how much of a file is read
const MOST = 500 // the files read in one folder; a repository can hold any number
const DEEP = 6
const BUILT_IN = ['general-purpose', 'Explore', 'Plan', 'web-fetch', 'claude', 'claude-code-guide', 'statusline-setup']

export type Found = { path: string; text: string }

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

/** The Markdown files under `folder`, links followed, or null where one can't be listed or there are more than `MOST`. */
async function filesIn(folder: string, depth = 0): Promise<string[] | null> {
  if (/\.md$/i.test(folder)) return [folder]
  const entries = await readdir(folder, { withFileTypes: true }).catch(error => (isMissing(error) ? [] : null))
  if (!entries || entries.length > MOST) return null
  const found = await Promise.all(entries.map(async (entry): Promise<string[] | null> => {
    const path = join(folder, entry.name)
    const kind = entry.isSymbolicLink() ? await stat(path).catch(() => null) : entry
    if (kind?.isDirectory()) return depth < DEEP ? filesIn(path, depth + 1) : []
    return kind?.isFile() && /\.md$/i.test(entry.name) ? [path] : []
  }))
  return found.includes(null) || found.flat().length > MOST ? null : found.flat() as string[]
}

const jsonIn = async (path: string): Promise<Dict> => parsed(await textOf(path).catch(() => null))
const dictOf = (value: unknown): Dict => (isDict(value) ? value : {})
const isPath = (value: unknown): value is string => typeof value === 'string' && !!value

/** Where a plugin lies in a marketplace that is a folder of this machine, which Claude Code runs it from as it is now. */
async function sourceOf(market: unknown, plugin: string): Promise<string[]> {
  const { source: kind, path } = dictOf(dictOf(market).source)
  if (!isPath(path) || (kind !== 'directory' && kind !== 'file')) return []
  const top = kind === 'file' ? dirname(dirname(path)) : path
  const { plugins, metadata } = await jsonIn(kind === 'file' ? path : join(top, '.claude-plugin/marketplace.json'))
  const base = dictOf(metadata).pluginRoot
  return (Array.isArray(plugins) ? plugins : []).filter(one => one?.name === plugin && isPath(one.source)).flatMap(({ source }) => [join(top, source), ...(isPath(base) ? [join(top, base, source)] : [])])
}

/** The folders of skills that hold a whole plugin each, with the name it goes by. */
async function amongSkills(folders: readonly string[]): Promise<{ root: string; name: string }[]> {
  const listed = await Promise.all([...new Set(folders)].map(folder => readdir(join(folder, 'skills')).then(names => names.map(name => join(folder, 'skills', name)), () => [])))
  const held = await Promise.all(listed.flat().map(async root => ({ root, text: await textOf(join(root, MANIFEST)).catch(() => null) })))
  return held.flatMap(({ root, text }) => (text === null ? [] : [{ root, name: String(parsed(text).name ?? basename(root)) }]))
}

/** The folders a plugin runs from, or with no name those of every plugin. */
export async function rootsOf(host: Host, { config, plugins, near, main }: Place, plugin: string | null): Promise<string[]> {
  if (plugin === 'model-router') return [host.plugin]
  const projects = [...near, ...(main ? [main] : [])].map(folder => join(folder, '.claude'))
  const [installed, markets, loose] = await Promise.all([jsonIn(join(plugins, 'installed_plugins.json')), jsonIn(join(plugins, 'known_marketplaces.json')), amongSkills([config, ...projects])])
  const roots = await Promise.all(Object.entries(dictOf(installed.plugins)).map(async ([id, copies]) => {
    const [name = '', market = ''] = id.split('@')
    if (plugin !== null && name !== plugin) return []
    return [...(Array.isArray(copies) ? copies.map(copy => copy?.installPath) : []), ...await sourceOf(markets[market], name)]
  }))
  return [...new Set([...roots.flat().filter(isPath), ...loose.filter(({ name }) => plugin === null || name === plugin).map(({ root }) => root)])]
}

/** Where a plugin keeps its files of one kind: the folder of that name, and the files and folders its manifest lists, each with the name
 *  a map gives it. */
export async function pluginFiles(root: string, kind: 'agents' | 'skills' | 'commands'): Promise<{ path: string; name?: string }[]> {
  const value = (await jsonIn(join(root, MANIFEST)))[kind]
  const listed: (readonly [unknown, string?])[] = isDict(value) ? Object.entries(value).map(([name, one]) => [isDict(one) ? one.source : one, name])
    : (Array.isArray(value) ? value : [value]).map(one => [one])
  return [{ path: join(root, kind) }, ...listed.flatMap(([path, name]) => (typeof path === 'string' && !path.includes('..') ? [{ path: join(root, path), ...(name ? { name } : {}) }] : []))]
}

/** The name a file gives its agent, or null where this can't tell which it is. */
const nameIn = (text: string): string | null | undefined => {
  const line = /^name:[ \t]*(.*?)[ \t]*$/m.exec(text.split('---')[1] ?? '')?.[1]
  return line === undefined ? undefined : /^(["']?)([\w.:-]+)\1(?:[ \t]+#.*)?$/.exec(line)?.[2] ?? null
}

/** The definitions Claude Code runs for the agents of one hook, null for its own fork, which has none; each folder is read once. */
export function finder(host: Host, place: Place): (agent: string) => Promise<Definition | null> {
  const read = new Map<string, Promise<Found[] | null>>()
  const textsIn = (folder: string): Promise<Found[] | null> => {
    if (!read.has(folder)) {
      read.set(folder, filesIn(folder).then(async paths => {
        const found = paths && await Promise.all(paths.map(async path => ({ path, text: await headOf(path) })))
        return found && found.every(({ text }) => text !== null) ? found as Found[] : null
      }))
    }
    return read.get(folder)!
  }
  // Managed files win, then the project's, the nearest folder first, then the person's own (sub-agents.md).
  const folders = [[join(host.managed, '.claude/agents'), 'policySettings'], ...[...place.near, ...(place.main ? [place.main] : [])]
    .map(folder => [join(folder, '.claude/agents'), 'projectSettings']), [join(place.config, 'agents'), 'userSettings']] as const
  return async agent => {
    const [plugin, leaf] = agent.includes(':') ? [agent.split(':')[0]!, agent.split(':').at(-1)!] : [null, agent]
    if (plugin) {
      const texts = await Promise.all((await Promise.all((await rootsOf(host, place, plugin)).map(root => pluginFiles(root, 'agents')))).flat().map(({ path }) => textsIn(path)))
      return texts.includes(null) ? unseen(agent) : definitionOf(agent, { source: 'plugin', description: null }, texts.flat() as Found[])
    }
    for (const [folder, source] of folders) {
      const texts = await textsIn(folder)
      if (!texts) return unseen(agent)
      const own = texts.filter(({ text }) => nameIn(text) === leaf)
      if (own.length) return definitionOf(agent, { source, description: null }, own)
      if (texts.some(({ text }) => nameIn(text) === null)) return unseen(agent) // it could be this very agent
    }
    if (agent === 'fork') return null
    return BUILT_IN.includes(agent) ? { source: 'builtin', name: agent, model: null, effort: null } : unseen(agent)
  }
}
