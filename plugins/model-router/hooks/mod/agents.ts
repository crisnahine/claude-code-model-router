// The file behind an agent: Claude Code names where the definition it uses comes from, and this reads the files that source may hold.
import type { EngineInterface, FsEntry } from 'claude-code'
import { agentIn, definitionAmong, isOf } from '../core/agents'
import type { AgentFile, Offer } from '../core/agents'
import { unseen } from '../core/claude'
import type { Definition } from '../core/types'
import { parsed, slashed } from '../core/world'
import { foldersOf, homes, madeOf, textOf } from './machine'
import type { Seen } from './machine'

const HEAD = 24_000 // how much of an agent file is read
const MOST = 5_000 // the entries looked at in one place; a repository can hold any number
const OWN = 'model-router'

type File = { path: string; stat: { size: number; mtimeMs: number } }
type Search = { left: number; seen: Set<string> }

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
async function filesAt($: EngineInterface, place: string): Promise<File[] | null> {
  const stat = await $.fs.stat(place, { resolve: true }).catch(() => null)
  if (stat?.kind === 'file') return place.endsWith('.md') ? [{ path: place, stat }] : []
  if (stat?.kind !== 'dir') return []
  const search = { left: MOST, seen: new Set<string>() }
  const found = await filesUnder($, place, slashed(stat.realPath ?? place), search)
  return search.left < 0 ? null : found
}

/** What the agent files at `place` say. One that can't be read is passed over, as Claude Code does. */
async function agentsAt($: EngineInterface, seen: Seen, place: string): Promise<AgentFile[] | null> {
  const files = await filesAt($, place)
  const all = files && await Promise.all(files.map(({ path, stat }) => madeOf($, seen, path, text => agentIn(path, text), { head: HEAD, stat })))
  return all && all.filter(file => file !== null)
}

/** The same, as one look for all the agents that start at once. */
function lookAt($: EngineInterface, seen: Seen, place: string): Promise<AgentFile[] | null> {
  const look = seen.looks.get(place) ?? agentsAt($, seen, place).finally(() => seen.looks.delete(place))
  seen.looks.set(place, look)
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
async function filesOf($: EngineInterface, seen: Seen, offer: Offer & { plugin: string }): Promise<AgentFile[][]> {
  const { home, config } = await homes($)
  // Of two project folders the nearer one's file runs. A plugin's places are one, since nothing here tells which of its copies does.
  const places = async (): Promise<string[][]> => {
    if (offer.source === 'plugin') return [await pluginPlaces($, seen, offer.plugin, config)]
    if (offer.source === 'userSettings') return [[`${config}/agents`]]
    if (offer.source !== 'projectSettings') return []
    const [{ up, main }, added] = await Promise.all([foldersOf($, seen, home), addedTo($)])
    return [...new Set([...up, ...(main ? [main] : []), ...added])].map(folder => [`${folder}/.claude/agents`])
  }
  const found = await Promise.all((await places()).map(async group => {
    const all = await Promise.all(group.map(place => lookAt($, seen, place)))
    return all.includes(null) ? null : (all as AgentFile[][]).flat()
  }))
  // Where a folder has too many files, the agent's own could be among them, so none farther up is taken for it.
  return (found.includes(null) ? found.slice(0, found.indexOf(null)) : found) as AgentFile[][]
}

/** What `agent` runs by, from the offer Claude Code made of it; the stand-in, whose model the router takes as unknown, where no file can
 *  be told to be its own. */
export async function definitionFor($: EngineInterface, seen: Seen, agent: string, offer: Offer & { plugin: string } | undefined): Promise<Definition> {
  return offer ? definitionAmong(agent, offer, await filesOf($, seen, offer)) : unseen(agent)
}

/** The same where Claude Code has made no offer yet, from the files of `source`: null where none of them may be the agent's. */
export async function likelyFrom($: EngineInterface, seen: Seen, agent: string, source: string): Promise<Definition | null> {
  const offer = { source, description: null, plugin: 'engine' }
  const folders = await filesOf($, seen, offer)
  return folders.flat().some(file => isOf(file, agent)) ? definitionAmong(agent, offer, folders) : null
}
