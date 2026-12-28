// The file behind an agent: Claude Code names where the definition it uses comes from, and this reads the files that source may hold.
import type { EngineInterface, FsEntry } from 'claude-code'
import { agentIn, definitionAmong, isOf, LARGEST } from '../core/agents'
import type { AgentFile, Offer } from '../core/agents'
import { unseen } from '../core/claude'
import { ANYTHING, asksIn, together } from '../core/lean'
import type { Asks } from '../core/lean'
import type { Definition } from '../core/types'
import { parsed, slashed } from '../core/world'
import { foldersOf, homes, madeOf, textOf } from './machine'
import type { Seen } from './machine'

const HEAD = 24_000 // how much of an agent file is read
// The entries looked at for one source, and of a project's the folders and the frontmatter in all: a repository can hold any number, and long ones take a moment
// each. So many files are read at once.
const [MOST, PLACES, TEXT, ONCE] = [5_000, 1_000, 4_000_000, 50]
const SAME = 20 // files that may be one agent's, of which more aren't read for what they ask of skills
const OWN = 'model-router'

type File = { path: string; stat: { size: number; mtimeMs: number } }
type Search = { left: number; seen: Set<string> }
/** An agent's file as it was read. `isCut`: it goes on past that. What it asks of Claude Code's own skills is read only for an agent that starts, since a
 *  repository can hold any number of files. */
type Made = AgentFile & { path: string; isCut: boolean; asks?: Promise<Asks> }
export type Found = { folders: Made[][]; isCut: boolean } // `isCut`: there is more than was looked at

/** The Markdown files under `folder`, which lies at `real`. A link is followed, and none leads into a folder a second time. */
async function filesUnder($: EngineInterface, folder: string, real: string, search: Search): Promise<File[]> {
  if (search.left < 0 || search.seen.has(real)) return []
  search.seen.add(real)
  const entries = await $.fs.list(folder).catch(() => [])
  search.left -= entries.length
  if (search.left < 0) return []
  return (await Promise.all(entries.map(async (entry): Promise<File[]> => {
    const path = `${folder}/${entry.name}`
    const { kind, size, mtimeMs, realPath }: FsEntry & { realPath?: string } = entry.isLink ? { ...entry, ...await $.fs.stat(path, { resolve: true }).catch(() => entry) } : entry
    if (kind === 'dir') return entry.name === 'node_modules' ? [] : filesUnder($, path, realPath ? slashed(realPath) : `${real}/${entry.name}`, search)
    return kind === 'file' && entry.name.endsWith('.md') ? [{ path, stat: { size, mtimeMs } }] : []
  }))).flat()
}

/** The Markdown files at `place`, a folder or one file, or null where there are too many to look at. */
async function filesAt($: EngineInterface, place: string, search: Search): Promise<File[] | null> {
  const stat = await $.fs.stat(place, { resolve: true }).catch(() => null)
  if (stat?.kind === 'file') return place.endsWith('.md') ? [{ path: place, stat }] : []
  if (stat?.kind !== 'dir') return []
  const found = await filesUnder($, place, slashed(stat.realPath ?? place), search)
  return search.left < 0 ? null : found
}

/** What the agent files at each of `places` say, as far as they are looked at. One that can't be read or is too large is passed over, as Claude Code does. */
async function agentsAt($: EngineInterface, seen: Seen, places: readonly string[], isProjects: boolean): Promise<Found> {
  const [search, folders]: [Search, Made[][]] = [{ left: MOST, seen: new Set() }, []]
  let text = isProjects ? TEXT : Infinity
  for (const place of isProjects ? places.slice(0, PLACES) : places) {
    const files = await filesAt($, place, search)
    if (!files) return { folders, isCut: true }
    const own: Made[] = []
    for (let at = 0; at < files.length; at += ONCE) {
      if (text < 0) return { folders, isCut: true }
      const some = await Promise.all(files.slice(at, at + ONCE).map(({ path, stat }) => stat.size > LARGEST ? null : madeOf($, seen, path, (text): Made => ({ ...agentIn(path, text), path, isCut: stat.size > HEAD }), { head: HEAD, stat })))
      for (const file of some) if (file) own.push(file), text -= file.length
    }
    folders.push(own) // only whole, since a second file of the same name may be the one that runs
  }
  return { folders, isCut: isProjects && places.length > PLACES }
}

/** The same, as one look for all the agents that start at once. */
function lookAt($: EngineInterface, seen: Seen, places: readonly string[], isProjects: boolean): Promise<Found> {
  const key = places.join('\n')
  const look = seen.looks.get(key) ?? agentsAt($, seen, places, isProjects).finally(() => seen.looks.delete(key))
  seen.looks.set(key, look)
  return look
}

/** The folders and files a plugin's agents come from. Claude Code names the plugin with its marketplace, as `kit@market`, or `kit@inline`
 *  for one given with --plugin-dir, whose folder nothing here tells. */
async function pluginPlaces($: EngineInterface, seen: Seen, plugin: string, config: string): Promise<string[]> {
  const root = slashed($.plugin.root)
  if (plugin.split('@')[0] === OWN) return [`${root}/agents`]
  const installs = parsed(await textOf($, seen, `${config}/plugins/installed_plugins.json`)).plugins
  const roots = Object.entries(installs && typeof installs === 'object' ? installs : {}).filter(([id]) => id === plugin)
    .flatMap(([, copies]) => (Array.isArray(copies) ? copies.map(copy => copy?.installPath) : []))
    .filter((path): path is string => typeof path === 'string' && !!path).map(slashed)
  return (await Promise.all([...new Set(roots)].map(async root => {
    const { agents } = parsed(await textOf($, seen, `${root}/.claude-plugin/plugin.json`))
    const named = (Array.isArray(agents) ? agents : [agents]).filter((path): path is string => typeof path === 'string' && !path.includes('..'))
    return [`${root}/agents`, ...named.map(path => `${root}/${path.replace(/^\.\//, '')}`)]
  }))).flat()
}

/** The folders added to the session, by --add-dir, /add-dir or a setting, whose agents may load too. */
async function addedTo($: EngineInterface): Promise<string[]> {
  const rules = await $.state.get({ plugin: 'engine', key: 'rules' } as const).catch(() => undefined)
  return (rules?.value?.directories ?? []).map(({ path }) => slashed(path))
}

/** The files that agents of that source come from, by folder, the nearest first. */
async function filesOf($: EngineInterface, seen: Seen, offer: Offer & { plugin: string }): Promise<Found> {
  const { home, config } = await homes($)
  const isProjects = offer.source === 'projectSettings'
  const placesOf = async (): Promise<string[]> => {
    if (offer.source === 'plugin') return pluginPlaces($, seen, offer.plugin, config)
    if (offer.source === 'userSettings') return [`${config}/agents`]
    if (!isProjects) return []
    const [{ up, main }, added] = await Promise.all([foldersOf($, seen, home), addedTo($)])
    // A worktree with a folder of agents at its top takes none from its main copy (measured, case `worktree-agents`).
    const hasOwn = main && await $.fs.stat(`${up.at(-1)}/.claude/agents`, { resolve: true }).then(({ kind }) => kind === 'dir', () => false)
    return [...new Set([...up, ...(main && !hasOwn ? [main] : []), ...added])].map(folder => `${folder}/.claude/agents`)
  }
  const places = await placesOf()
  const found = await lookAt($, seen, places, isProjects)
  // Of two project folders the nearer one's file runs. Where one has too many files, the agent's own could be among them, so none farther up is taken for
  // it. A plugin's places are one, since nothing here tells which of its copies runs.
  return offer.source !== 'plugin' ? found : { ...found, folders: found.isCut ? [] : [found.folders.flat()] }
}

/** What `agent` runs by, from the offer Claude Code made of it; the stand-in, whose model the router takes as unknown, where no file can
 *  be told to be its own. */
export async function definitionFor($: EngineInterface, seen: Seen, agent: string, offer: Offer & { plugin: string } | undefined): Promise<Definition> {
  if (!offer) return unseen(agent)
  const { folders, isCut } = await filesOf($, seen, offer)
  const found = definitionAmong(agent, offer, folders)
  if (found.unread) return isCut && offer.source === 'projectSettings' ? { ...found, isPast: true } : found
  const own = folders.flat().filter(file => isOf(file, found.name ?? agent, offer.source === 'plugin'))
  return own.length ? { ...found, asks: await asksOf($, own) } : found
}

/** What the files that may be an agent's ask of Claude Code's own skills, but for the model each names, which says nothing of its work. One that isn't read to its end can
 *  ask for any. */
async function asksOf($: EngineInterface, files: readonly Made[]): Promise<Asks> {
  if (files.length > SAME) return ANYTHING
  return together(await Promise.all(files.map(file => file.asks ??= file.isCut ? Promise.resolve(ANYTHING)
    : $.fs.read(file.path, { offset: 0, length: HEAD }).then(text => asksIn(text.replace(/^model[ \t]*:.*$/m, '')), () => ANYTHING))))
}

/** The same where Claude Code has made no offer yet, from the files of `source`: null where none of them may be the agent's. */
export async function likelyFrom($: EngineInterface, seen: Seen, agent: string, source: string): Promise<Definition | null> {
  const offer = { source, description: null, plugin: 'engine' }
  const { folders } = await filesOf($, seen, offer)
  return folders.flat().some(file => isOf(file, agent)) ? definitionAmong(agent, offer, folders) : null
}
