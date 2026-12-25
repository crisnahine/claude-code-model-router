// The file behind an agent or a skill, found where Claude Code looks for it.
import { open, readdir, realpath, stat } from 'node:fs/promises'
import { basename, join, relative } from 'node:path'
import { setImmediate as turn } from 'node:timers/promises'
import { defines, definitionOf, leafIn, loose, nameIn } from '../hooks/core/agents'
import { BUILT_IN, COMMON, unseen } from '../hooks/core/claude'
import { lazy } from '../hooks/core/lists'
import { truthy } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import type { Definition } from '../hooks/core/types'
import { budgetOf, each, Spent } from './budget'
import type { Spend } from './budget'
import { mainFor } from './machine'
import type { Host, Place } from './machine'
import { isInside, lockOf, partsOf, rootsOf } from './plugins'
import type { Root } from './plugins'

const HEAD = 24_000 // how much of a file is read
const LARGEST = 1_048_576 // bytes in the largest agent file Claude Code loads (measured)
const MOST = 5_000 // the entries looked at under one folder; a repository can hold any number
const AT_ONCE = 100 // files open at a time
/** Those this session may have: one variable takes two of them away, and another all of them in a `-p` run (env-vars.md). */
const builtIn = ({ env }: Host): readonly string[] =>
  (truthy(env.CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS) && env.CLAUDE_CODE_ENTRYPOINT?.startsWith('sdk') ? []
    : truthy(env.CLAUDE_CODE_DISABLE_EXPLORE_PLAN_AGENTS) ? BUILT_IN.filter(name => name !== 'Explore' && name !== 'Plan') : BUILT_IN)

/** Whether a skill can't count on a built-in agent, in whose place Claude Code runs its general one: `web-fetch` comes with a claude.ai login
 *  alone, and the other was seen in a terminal alone (measured). */
const isRare = (agent: string, { env }: Host): boolean => agent === 'web-fetch' || (agent === 'claude-code-guide' && env.CLAUDE_CODE_ENTRYPOINT !== 'cli')

/** An agent's file. For one that `isAside` below a folder `node_modules`, Claude Code makes a stand-in of its name, which has no tools and
 *  no model of its own (measured). */
type Found = { path: string; text: string; name: string | null | undefined; isAside: boolean }
const OFFER = { source: 'plugin', description: null }
const isInModules = (path: string): boolean => /[\\/]node_modules[^\w-]*[\\/]/i.test(path)

/** What `read` makes of each file. A repository chose their text, and the hook's own time limit can only end it between two files. */
async function eachOf<T, R>(files: readonly T[], spend: Spend, read: (file: T) => R): Promise<R[]> {
  const all: R[] = []
  for (const file of files) {
    await turn()
    spend(0)
    all.push(read(file))
  }
  return all
}

/** The first `HEAD` bytes of a file, or null where it can't be read or is over `most`. */
export async function headOf(path: string, most = Infinity): Promise<string | null> {
  const file = await open(path).catch(() => null)
  if (!file) return null
  try {
    if (most < Infinity && (await file.stat()).size > most) return null
    const { buffer, bytesRead } = await file.read(Buffer.alloc(HEAD), 0, HEAD, 0)
    return buffer.toString('utf8', 0, bytesRead).replaceAll('\r\n', '\n')
  } catch {
    return null
  } finally {
    await file.close()
  }
}

const isMarkdown = (name: string): boolean => name.endsWith('.md')
/** The Markdown files under `folder` that Claude Code reads, at any depth and with links followed, or null for more than `MOST` entries.
 *  It passes over what it can't open, and so does this. `again` is told of a link to a folder already looked at, whose files get no second name.
 *  Those below a folder `node_modules` come only where they are asked for. */
export async function filesIn(folder: string, again?: () => void, hasModules = false, spend: Spend = () => {}, fits = isMarkdown): Promise<string[] | null> {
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
      spend(0)
      const path = join(at, entry.name)
      const kind = entry.isSymbolicLink() ? await stat(path).catch(() => null) : entry
      if (kind?.isDirectory() && (hasModules || entry.name !== 'node_modules')) folders.push(path)
      if (kind?.isFile() && fits(entry.name)) found.push(path)
    }
  }
  return found
}

/** The agent files under `folder`, null where there are too many to look at. */
async function agentsIn(folder: string, hasModules: boolean, spend: Spend): Promise<Found[] | null> {
  const paths = await filesIn(folder, undefined, hasModules, spend)
  if (!paths) return null
  const all: Found[] = []
  for (let n = 0; n < paths.length; n += AT_ONCE) {
    const texts = await Promise.all(paths.slice(n, n + AT_ONCE).map(async path => {
      const [text, aside] = [await headOf(path, LARGEST), isInModules(path.slice(folder.length))]
      return { path, isAside: aside, text: aside ? text?.replace(/^(?:model|effort):.*$/gm, '') ?? null : text }
    }))
    // Shorter than half of `HEAD`, a text is a whole file, however its lines end.
    all.push(...(await eachOf(texts, spend, ({ path, text, isAside }) =>
      (text === null ? [] : [{ path, text, isAside, name: nameIn(text, text.length < HEAD / 2) }]))).flat())
  }
  return all
}

/** Whether a plugin's file gives its agent the name `leaf`, undefined where it may. */
function isNamed({ path, text }: Found, leaf: string): boolean | undefined {
  const stem = basename(path, '.md')
  const own = leafIn(text, stem)
  return own !== undefined ? own === leaf : stem === leaf || defines(text, leaf) !== false ? undefined : false
}

/** The one of `names` that Claude Code takes `written` for: the same to the letter, or else the only one that reads alike. */
function meant(names: readonly string[], written: string): string {
  if (names.includes(written)) return written
  const alike = [...new Set(names)].filter(name => loose(name) === loose(written))
  return alike.length === 1 ? alike[0]! : written
}

const MORE = '' // stands for the added folders that aren't looked at, any of which can hold an agent of any name
/** `given` for a search that took more than it may. A repository can make one so long, and it tells nothing then. */
const ifSpent = <T>(given: T) => (error: unknown): T => {
  if (error instanceof Spent) return given
  throw error
}

/** What `find` gives, looked for once. */
function once<T>(find: () => Promise<T>): () => Promise<T> {
  let found: Promise<T> | undefined
  return () => (found ??= find())
}

/** With `isMaybe`, one that Claude Code may not have loaded. It starts its general agent then. */
type Defined = Definition & { isMaybe?: boolean }
/** What Claude Code starts for the agents of one hook: `nameOf` gives the name of the one it takes a call's for, and `define` the definition
 *  it runs for a name, null for its own fork, which has none. An agent that a skill starts carries no model from the router, so there a
 *  definition is unknown unless a file surely gives it. `by` is then the folder of the plugin whose skill it is, or null. */
export type Agents = { nameOf: (written: string) => Promise<string>; define: (agent: string, by?: string | null) => Promise<Defined | null> }
export function finder(host: Host, place: Place, settings: Dict = { policy: {} }): Agents {
  const spend = lazy(() => budgetOf(host)) // one for all of it, from when it begins
  const read = new Map<string, Promise<Found[] | null>>() // each folder is read once
  const textsIn = (folder: string, hasModules = false): Promise<Found[] | null> => {
    const key = `${hasModules} ${folder}`
    if (!read.has(key)) read.set(key, folder === MORE ? Promise.resolve(null) : agentsIn(folder, hasModules, spend()))
    return read.get(key)!
  }
  const roots = once(() => rootsOf(host, place, settings, spend()))
  const rootsBy = async (plugin: string): Promise<Root[]> => (await roots()).filter(({ name }) => name === plugin)
  /** A plugin's agent files, each with the names of the folders it lies in. Of what a manifest lists, only files count (measured). */
  const inPlugin = async (root: Root): Promise<(Found & { below: string[] })[]> =>
    (await each(partsOf(root, 'agents').filter(({ path, isUsual }) => isUsual || path.endsWith('.md')), spend(), async ({ path: top }) => {
      const files = await textsIn(top) ?? []
      const areInside = await Promise.all(files.map(({ path }) => isInside(root.path, path)))
      return files.filter((_, n) => areInside[n]).map(file => ({ ...file, below: relative(top, file.path).split(/[\\/]/).slice(0, -1) }))
    })).flat()
  const inPlugins = async (plugin: string): Promise<Found[]> => (await Promise.all((await rootsBy(plugin)).map(inPlugin))).flat()
  /** A plugin's agent that a skill starts, by the files that surely give it the name. The plugin whose own skill it is, is loaded. Marketplaces'
   *  plugins of one name all run where they are loaded, and else only one of the name may, so each has to have such a file. */
  const heldBy = async (agent: string, by: string | null): Promise<Defined> => {
    const [plugin, ...rest] = agent.split(':')
    const [leaf, named] = [rest.pop()!, await rootsBy(plugin!)]
    const own = named.find(({ path }) => path === by)
    const roots = own ? named.filter(root => root === own || !(own.rank || root.rank)) : named
    const held = await Promise.all(roots.map(async root => (await inPlugin(root))
      .filter(file => !file.isAside && file.below.join(':') === rest.join(':') && isNamed(file, leaf) !== false)))
    const isSure = roots.every(root => root === own || (root.isOn && root.isSure))
    const isShown = held.every(files => files.length) || (isSure && !roots.some(({ rank }) => rank))
    if (!isShown || held.flat().some(file => isNamed(file, leaf) === undefined)) return unseen(agent)
    return { ...definitionOf(agent, OFFER, held.flat()), isMaybe: !isSure }
  }
  const lock = once(() => lockOf(place, settings, 'agents'))
  // Managed files win, then the project's, the nearest folder first, then the added folders', then the person's own (sub-agents.md).
  const folders = once(async (): Promise<(readonly [string, string | null])[]> => {
    const [own, at] = [join(place.config, 'agents'), (folder: string): string => join(folder, '.claude/agents')]
    return [[at(host.managed), 'policySettings'], ...(await lock() ? [] : [
      ...[...place.up, ...await mainFor(place, 'agents')].map(at).filter(folder => folder !== own).map(folder => [folder, 'projectSettings'] as const),
      ...[...place.added.map(at), ...(place.hasMore ? [MORE] : [])].map(folder => [folder, null] as const),
      [own, 'userSettings'] as const,
    ])]
  })
  /** The names the files outside plugins give their agents. */
  const names = async (): Promise<string[]> => {
    const texts = await Promise.all((await folders()).map(([folder]) => textsIn(folder)))
    return texts.flatMap(found => (found ?? []).flatMap(({ name }) => name ?? []))
  }
  /** Whether a file takes the place of Claude Code's own fork, whose name is in no list: undefined where one may that Claude Code may pass
   *  over. */
  const forked = once(async (): Promise<boolean | undefined> => {
    const isShut = await lock() === undefined
    const found = (await Promise.all((await folders()).map(async ([folder, source]) => {
      const like = (await textsIn(folder))?.filter(({ name }) => name === undefined || (name && loose(name) === 'fork'))
      const mayGo = !source || (isShut && source !== 'policySettings')
      if (!like) return [undefined]
      return eachOf(like, spend(), ({ name, text, isAside }) => {
        const is = defines(text, name ?? 'fork', true)
        return is && (mayGo || isAside) ? undefined : is
      })
    }))).flat()
    return found.includes(true) || (found.includes(undefined) ? undefined : false)
  })

  const define = async (agent: string, by?: string | null): Promise<Defined | null> => {
    const isStarted = by !== undefined
    // The files that may give the name, down to the first folder where one surely does, and the source that is trusted least of theirs.
    const [maybe, held]: [Found[], { from: string }] = [[], { from: '' }]
    const made = (files: Found[]): Definition => definitionOf(agent, { source: held.from, description: null }, files)
    if (agent.includes(':')) return isStarted ? heldBy(agent, by) : definitionOf(agent, OFFER, await inPlugins(agent.split(':')[0]!))
    for (const [folder, source] of await folders()) {
      const texts = await textsIn(folder, isStarted)
      const near = texts?.filter(({ name }) => name === agent || name === undefined) ?? []
      const isOwn = await eachOf(near, spend(), ({ text, isAside }) => defines(text, agent, !isAside))
      const all = near.filter((_, n) => isOwn[n] !== false)
      const fits = all.some(file => !file.isAside) ? all.filter(file => !file.isAside) : all
      if (texts && !fits.length) continue
      // Claude Code leaves an added folder out where the person doesn't trust it or Git has tracked the settings, which nothing here tells.
      if (!source || (isStarted && source !== 'policySettings' && await lock() === undefined)) return unseen(agent)
      const isSure = !isOwn.includes(undefined)
      if (held.from !== 'projectSettings') held.from = source
      if (!texts || (isStarted && !isSure)) return made([])
      maybe.push(...fits)
      if (isSure) return made(maybe)
    }
    if (maybe.length) return made(maybe)
    // Where this session has no such built-in agent, Claude Code runs a file's whose name reads alike.
    const isBuiltIn = builtIn(host).includes(agent)
    if (!(isBuiltIn && COMMON.includes(agent)) && (await names()).some(name => loose(name) === loose(agent))) return unseen(agent)
    if (agent === 'fork') return null
    // No project's file can be the one left: it's an agent given with --agents or of a folder added with --add-dir.
    const found = definitionOf(agent, { source: isBuiltIn ? 'built-in' : 'flagSettings', description: null }, [])
    return isStarted && isRare(agent, host) ? { ...found, isMaybe: true } : found
  }

  const named = async (written: string): Promise<string> => {
    const [first, ...rest] = written.normalize('NFKC').split(':')
    if (!rest.length) return loose(written) === 'fork' && !await forked() ? 'fork' : meant([...await names(), ...builtIn(host)], written)
    const plugin = meant((await roots()).map(({ name }) => name), first!)
    const leaves = (await inPlugins(plugin)).map(({ path, name }) => name ?? basename(path, '.md'))
    return [plugin, ...rest.slice(0, -1), meant(leaves, rest.at(-1)!)].join(':')
  }
  const defined = async (agent: string, by?: string | null): Promise<Defined | null> => {
    const isSure = agent !== 'fork' || by !== undefined || await forked()
    return isSure ? define(agent, by) : await forked() === false ? null : { ...await define(agent) ?? unseen(agent), unread: true }
  }

  return {
    nameOf: written => named(written).catch(ifSpent(written)),
    // One of no plugin may be the project's.
    define: (agent, by) => defined(agent, by).catch(ifSpent(unseen(agent, agent.includes(':') && by === undefined ? 'plugin' : undefined))),
  }
}
