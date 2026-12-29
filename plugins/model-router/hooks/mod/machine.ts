// What the router needs to know of this machine, read through Claude Code: the settings sources, the variables, the override files.
// The mod loader silently drops the whole mod if $ is passed to anything but a function declaration at the top level of a file.
import type { Caught, EngineInterface } from 'claude-code'
import { startedAs } from '../core/book'
import { PRECEDENCE, THEIRS } from '../core/lists'
import type { Source } from '../core/lists'
import { isDict } from '../core/text'
import type { Dict } from '../core/text'
import { folderOf, isSame, isWindows, joined, OVERRIDES, overrideOf, OWN_MAX, PROJECT_MAX, slashed, upTo } from '../core/world'
import type { Raw } from '../core/world'
import type { Found } from './agents'

const SETTINGS_MS = 2000
const FILE_MAX = 4 * 1024 * 1024
const KEPT = 6_000 // files, more than the agent files of one source, or each call would read them all again

/** Writes in the debug log why something here failed, of which Claude Code names the kind alone. It must not fail itself: a `.catch` that throws holds no limit. */
export function noteFailure($: EngineInterface, { kind, message }: Pick<Caught['error'], 'kind' | 'message'>): void {
  try {
    $.ui.log(`Model Router: a hook of the plugin failed (${kind})${message ? `: ${message.replace(/\s+/g, ' ').slice(0, 500)}` : ''}`, { to: 'debug' })
  } catch {}
}

/** The command line that this process was started with, as `startedAs` tells it. */
export async function commandLine($: EngineInterface): Promise<string> {
  const { CLAUDE_PID: own = '' } = await $.process.hookEnv()
  return startedAs(own, argv => $.process.run(argv).then(({ stdout }) => stdout, () => ''))
}

/** Where a project's files are looked for, nearest first. `near` goes from where the session started up to its repository's root: a home
 *  folder kept in Git and a repository of another user's are no project beyond the first. `up` has the folders whose agents Claude Code
 *  loads: up to the repository's root whoever made it, and with none up to the home folder, but for that one. `main` is the root of the
 *  main copy for a linked worktree. */
type Folders = { root: string; near: string[]; up: string[]; main: string | null }
/** What one load of the mod has read. */
export type Seen = {
  settings: Partial<Record<Source, unknown>> // each source's newest answer
  out: Map<Source, Promise<void>> // the reads not answered yet
  slow: Set<Source> // those that once missed SETTINGS_MS, read without waiting from then on
  files: Map<string, { stamp: string; made: unknown }> // what was made of each file's text
  looks: Map<string, Promise<Found>> // the looks at the places of one source's agent files not answered yet
  chain?: string[] | undefined // the models that --fallback-model names, which go before any a settings file does
  folders?: Folders
  shipped?: unknown
}
export const nothingSeen = (): Seen => ({ settings: {}, out: new Map(), slow: new Set(), files: new Map(), looks: new Map() })
/** What `read` finds in the highest settings file where it finds anything. */
export const topmost = <Said>({ settings }: Seen, read: (file: Dict) => Said | undefined): Said | undefined =>
  PRECEDENCE.map(source => settings[source]).map(file => (isDict(file) ? read(file) : undefined)).find(said => said !== undefined)

function readSource($: EngineInterface, seen: Seen, source: Source): Promise<void> {
  const read = $.settings.read({ source }).then(found => { seen.settings[source] = source === 'flag' && seen.chain ? { ...found, fallbackModel: seen.chain } : found }, () => { delete seen.settings[source] })
    .finally(() => seen.out.delete(source))
  seen.out.set(source, read)
  return read
}

/** Waits until all `reads` are done, or for so long. With no time left, that is until the next turn of the clock, which takes no number below zero. */
function within($: EngineInterface, ms: number, reads: readonly Promise<void>[]): Promise<void> {
  return new Promise(resolve => {
    const timer = $.clock.after(Math.max(0, ms), resolve)
    void Promise.all(reads).then(() => { timer.cancel(); resolve() })
  })
}

/** Asks once more for a project's settings that no read has brought yet, or waits for them, for so long. */
export async function askAgain($: EngineInterface, seen: Seen, ms: number): Promise<void> {
  const missing = THEIRS.filter(source => !seen.settings[source])
  if (missing.length) await within($, ms, missing.map(source => seen.out.get(source) ?? readSource($, seen, source)))
}

/** Reads every source again, or waits on a read another call has out. One whose read fails counts as unread, and one still out after
 *  two seconds keeps its last answer. */
async function readSettings($: EngineInterface, seen: Seen): Promise<void> {
  const waited = PRECEDENCE.map(source => ({ source, read: seen.out.get(source) ?? readSource($, seen, source) })).filter(({ source }) => !seen.slow.has(source))
  await within($, SETTINGS_MS, waited.map(({ read }) => read))
  for (const { source } of waited) if (seen.out.has(source)) seen.slow.add(source)
}

/** The variables the router reads. Each name is spelled out, since the loader refuses one that isn't. */
async function variables($: EngineInterface): Promise<ReadonlyMap<string, string>> {
  const read = Object.entries({
    CLAUDE_CODE_SUBAGENT_MODEL_FORCE: $.env.get('CLAUDE_CODE_SUBAGENT_MODEL_FORCE'),
    CLAUDE_CODE_SUBAGENT_MODEL: $.env.get('CLAUDE_CODE_SUBAGENT_MODEL'),
    CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: $.env.get('CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL'),
    CLAUDE_CODE_SUBAGENT_EFFORT: $.env.get('CLAUDE_CODE_SUBAGENT_EFFORT'),
    CLAUDE_CODE_EFFORT_LEVEL: $.env.get('CLAUDE_CODE_EFFORT_LEVEL'),
    CLAUDE_CODE_WEB_SEARCH_MODEL: $.env.get('CLAUDE_CODE_WEB_SEARCH_MODEL'),
    CLAUDE_CODE_AUTO_MODE_MODEL: $.env.get('CLAUDE_CODE_AUTO_MODE_MODEL'),
    ANTHROPIC_SMALL_FAST_MODEL: $.env.get('ANTHROPIC_SMALL_FAST_MODEL'),
    ANTHROPIC_MODEL: $.env.get('ANTHROPIC_MODEL'),
    ANTHROPIC_DEFAULT_MODEL: $.env.get('ANTHROPIC_DEFAULT_MODEL'),
    ANTHROPIC_DEFAULT_HAIKU_MODEL: $.env.get('ANTHROPIC_DEFAULT_HAIKU_MODEL'),
    ANTHROPIC_DEFAULT_SONNET_MODEL: $.env.get('ANTHROPIC_DEFAULT_SONNET_MODEL'),
    ANTHROPIC_DEFAULT_OPUS_MODEL: $.env.get('ANTHROPIC_DEFAULT_OPUS_MODEL'),
    ANTHROPIC_DEFAULT_FABLE_MODEL: $.env.get('ANTHROPIC_DEFAULT_FABLE_MODEL'),
    CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS: $.env.get('CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS'),
    ANTHROPIC_BEDROCK_REGION_PREFIX: $.env.get('ANTHROPIC_BEDROCK_REGION_PREFIX'),
    ANTHROPIC_BASE_URL: $.env.get('ANTHROPIC_BASE_URL'),
    ANTHROPIC_AWS_BASE_URL: $.env.get('ANTHROPIC_AWS_BASE_URL'),
    ANTHROPIC_BEDROCK_BASE_URL: $.env.get('ANTHROPIC_BEDROCK_BASE_URL'),
    ANTHROPIC_BEDROCK_MANTLE_BASE_URL: $.env.get('ANTHROPIC_BEDROCK_MANTLE_BASE_URL'),
    ANTHROPIC_FOUNDRY_BASE_URL: $.env.get('ANTHROPIC_FOUNDRY_BASE_URL'),
    ANTHROPIC_FOUNDRY_RESOURCE: $.env.get('ANTHROPIC_FOUNDRY_RESOURCE'),
    ANTHROPIC_GOOGLE_CLOUD_BASE_URL: $.env.get('ANTHROPIC_GOOGLE_CLOUD_BASE_URL'),
    ANTHROPIC_GOOGLE_CLOUD_LOCATION: $.env.get('ANTHROPIC_GOOGLE_CLOUD_LOCATION'),
    ANTHROPIC_VERTEX_BASE_URL: $.env.get('ANTHROPIC_VERTEX_BASE_URL'),
    CLOUD_ML_REGION: $.env.get('CLOUD_ML_REGION'),
    AWS_REGION: $.env.get('AWS_REGION'),
    AWS_DEFAULT_REGION: $.env.get('AWS_DEFAULT_REGION'),
    CLAUDE_CODE_USE_ANTHROPIC_AWS: $.env.get('CLAUDE_CODE_USE_ANTHROPIC_AWS'),
    CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD: $.env.get('CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD'),
    CLAUDE_CODE_USE_BEDROCK: $.env.get('CLAUDE_CODE_USE_BEDROCK'),
    CLAUDE_CODE_USE_FOUNDRY: $.env.get('CLAUDE_CODE_USE_FOUNDRY'),
    CLAUDE_CODE_USE_MANTLE: $.env.get('CLAUDE_CODE_USE_MANTLE'),
    CLAUDE_CODE_USE_VERTEX: $.env.get('CLAUDE_CODE_USE_VERTEX'),
  }).map(async ([name, value]) => [name, await value.catch(() => undefined)] as const)
  return new Map((await Promise.all(read)).flatMap(([name, value]) => (value ? [[name, value] as const] : [])))
}

/** The person's home folder and Claude Code's config folder, '' where neither can be told. */
export async function homes($: EngineInterface): Promise<{ home: string; config: string }> {
  const [config, home = '', profile = ''] = (await Promise.all([$.env.get('CLAUDE_CONFIG_DIR'), $.env.get('HOME'), $.env.get('USERPROFILE')])).map(value => slashed(value ?? ''))
  // On Windows a HOME, which Git and other tools read, can name another folder, and Claude Code goes by the profile. Under WSL both can be set.
  const own = (home && !isWindows(home) ? home : profile) || home
  return { home: own, config: config || (own && joined(own, '.claude')) }
}

type Reading = { max?: number; head?: number; stat?: { size: number; mtimeMs: number } }

/** What `make` makes of a file's text, of its first `head` bytes with one, or null where the file is missing, is none or is over `max`. Read
 *  again only once it changed; `stat` spares the look at a file a listing told of. */
export async function madeOf<T>($: EngineInterface, seen: Seen, path: string, make: (text: string) => T, { max = FILE_MAX, head, stat }: Reading = {}): Promise<T | null> {
  try {
    const found = stat ?? await $.fs.stat(path)
    if (('kind' in found && found.kind !== 'file') || (found.size > max && !head)) return null
    const stamp = `${found.mtimeMs} ${found.size}`
    const kept = seen.files.get(path)
    if (kept?.stamp === stamp) return kept.made as T
    // A link can lead to a file of the system's that tells no size and hardly ends, such as Linux's /proc/self/pagemap.
    const text = await $.fs.read(path, { offset: 0, length: head ?? Math.min(max + 1, FILE_MAX) })
    if (!head && text.length > max) return null
    const made = make(text)
    seen.files.delete(path)
    seen.files.set(path, { stamp, made })
    if (seen.files.size > KEPT) seen.files.delete(seen.files.keys().next().value!)
    return made
  } catch {
    return null
  }
}

export async function textOf($: EngineInterface, seen: Seen, path: string, how?: Reading): Promise<string | null> {
  return madeOf($, seen, path, text => text, how)
}

/** Where a path leads with links followed. For one that is gone, that of the nearest folder above it that is still there. */
export async function landed($: EngineInterface, path: string): Promise<string> {
  const [own, folder] = [slashed(path), folderOf(slashed(path))]
  const real = await $.fs.stat(own, { resolve: true }).then(({ realPath }) => realPath, () => undefined)
  return real !== undefined ? slashed(real) : folder === own ? own : joined(await landed($, folder), own.slice(own.lastIndexOf('/') + 1))
}

/** Whether Git takes the repository for the person's own. It refuses one that another user made, as a `.git` planted above the folder
 *  the session started in would be. */
async function isOwn($: EngineInterface, folder: string): Promise<boolean> {
  return $.process.run(['git', '-C', folder, 'rev-parse', '--git-dir'], { timeoutMs: SETTINGS_MS }).then(({ exitCode }) => exitCode === 0, () => false)
}

/** The project's folders, found once for each folder the session is in. */
export async function foldersOf($: EngineInterface, seen: Seen, home: string): Promise<Folders> {
  const root = slashed(await $.session.root())
  if (seen.folders?.root === root) return seen.folders
  const copy = await $.vcs.detect({ path: root }).catch(() => null)
  const [at, top, own] = await Promise.all([root, copy ? slashed(copy.root) : '', home].map(path => path && landed($, path))) as [string, string, string]
  const inside = top ? upTo(at, top) : null
  const all = inside ?? upTo(at, /^[A-Za-z]:\//.exec(at)?.[0] ?? '/') ?? [root]
  const homeAt = all.findIndex(folder => isSame(folder, own))
  const up = homeAt < 0 ? all : all.slice(0, homeAt)
  const isProject = inside !== null && up.length > 1 && up.length === all.length && await isOwn($, root)
  const main = copy?.mainRoot ? slashed(copy.mainRoot) : null
  seen.folders = { root, near: isProject ? up : [root], up: up.length ? up : [root], main: main && isSame(main, slashed(copy!.root)) ? null : main }
  return seen.folders
}

/** The user's override file and the project's nearest one. */
async function overrides($: EngineInterface, seen: Seen, { home, config }: { home: string; config: string }): Promise<Omit<Raw['files'], 'shipped'>> {
  const own = config && `${config}/${OVERRIDES}`
  const there = own ? await $.fs.stat(own).catch(() => null) : null
  // One that is there and can't be read, or is too big, is null, and told of.
  const read = async (path: string, max: number, stat: Reading['stat']): Promise<unknown> => {
    const text = await textOf($, seen, path, { max, stat })
    return text === null ? null : overrideOf(text)
  }
  const user = there ? await read(own, OWN_MAX, there) : undefined
  for (const folder of (await foldersOf($, seen, home)).near) {
    const path = `${folder}/.claude/${OVERRIDES}`
    const found = await $.fs.stat(path, { resolve: true }).catch(() => null)
    if (found?.kind !== 'file') continue
    // Started in the home folder, the project's file is the user's own.
    if (own && isSame(slashed(found.realPath ?? path), await landed($, own))) return { user }
    return { user, project: await read(path, PROJECT_MAX, found) }
  }
  return { user }
}

/** Everything the router decides by that lies outside the conversation. */
export async function readMachine($: EngineInterface, seen: Seen, options: Raw['options']): Promise<Omit<Raw, 'marks' | 'now' | 'switched'>> {
  const [env, where, info] = await Promise.all([variables($), homes($), $.session.info(), readSettings($, seen)])
  seen.shipped ??= JSON.parse(await $.fs.read(`${$.plugin.root}/config/models.json`))
  return {
    files: { shipped: seen.shipped, ...await overrides($, seen, where) }, options, env, settings: { ...seen.settings }, anyCase: info.platform === 'windows',
  }
}
