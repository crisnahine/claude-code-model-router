// The file behind an agent: Claude Code names where the definition it uses comes from, and this reads the files that source may hold.
import type { EngineInterface } from 'claude-code'
import { definitionOf } from '../core/agents'
import type { Offer } from '../core/agents'
import { unseen } from '../core/claude'
import type { Definition } from '../core/types'
import { parsed, slashed } from '../core/world'
import { foldersOf, homes, textOf } from './machine'
import type { Seen } from './machine'

const HEAD = 24_000 // how much of an agent file is read
const MOST = 500 // the entries looked at in one place; a repository can hold any number, and links that lead back to it
const DEEP = 6
const OWN = 'model-router'

type File = { path: string; stat: { size: number; mtimeMs: number } }

/** The Markdown files under `folder`, or null where it holds more than is `left` to look at. A link is followed. */
async function filesIn($: EngineInterface, folder: string, depth = 0, left = { entries: MOST }): Promise<File[] | null> {
  const entries = left.entries < 0 ? [] : await $.fs.list(folder).catch(() => [])
  left.entries -= entries.length
  if (left.entries < 0) return null
  const found = await Promise.all(entries.map(async (entry): Promise<File[] | null> => {
    const path = `${folder}/${entry.name}`
    const { kind, size, mtimeMs } = entry.isLink ? await $.fs.stat(path).catch(() => entry) : entry
    if (kind === 'dir') return depth < DEEP ? filesIn($, path, depth + 1, left) : []
    return kind === 'file' && /\.md$/i.test(entry.name) ? [{ path, stat: { size, mtimeMs } }] : []
  }))
  return found.includes(null) ? null : (found as File[][]).flat()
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

/** What `agent` runs by, from the offer Claude Code made of it; the stand-in, whose model the router takes as unknown, where no file can
 *  be told to be its own. Never throws. */
export async function definitionFor($: EngineInterface, seen: Seen, agent: string, offer: Offer & { plugin: string } | undefined): Promise<Definition> {
  if (!offer) return unseen(agent)
  try {
    const { home, config } = await homes($)
    const places = async (): Promise<string[]> => {
      if (offer.source === 'plugin') return pluginPlaces($, seen, offer.plugin, config)
      if (offer.source === 'userSettings') return [`${config}/agents`]
      if (offer.source !== 'projectSettings') return []
      const { near, main } = await foldersOf($, seen, home)
      return [...near, ...(main ? [main] : [])].map(folder => `${folder}/.claude/agents`)
    }
    const listed = await Promise.all((await places()).map(async place => {
      if (!/\.md$/i.test(place)) return filesIn($, place)
      const stat = await $.fs.stat(place).catch(() => null)
      return stat?.kind === 'file' ? [{ path: place, stat }] : []
    }))
    const files = listed.includes(null) ? [] : (listed as File[][]).flat()
    const texts = await Promise.all(files.map(async ({ path, stat }) => ({ path, text: await textOf($, seen, path, { head: HEAD, stat }) })))
    // One file that can't be read could be the agent's own.
    if (texts.some(({ text }) => text === null)) return unseen(agent)
    return definitionOf(agent, offer, texts as { path: string; text: string }[])
  } catch {
    return unseen(agent)
  }
}
