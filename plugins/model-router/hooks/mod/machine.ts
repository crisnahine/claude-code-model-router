// What the router needs to know of this machine, read through Claude Code: the settings sources, the variables, the override files.
// The mod loader silently drops the whole mod if $ is passed to anything but a function declaration at the top level of a file.
import type { EngineInterface } from 'claude-code'
import { PRECEDENCE } from '../core/lists'
import type { Source } from '../core/lists'
import { awsRegion, needsRegion, OVERRIDES, parsed, slashed, upTo } from '../core/world'
import type { Raw } from '../core/world'

const SETTINGS_MS = 2000
const PROJECT_MAX = 64 * 1024 // a repository's file can be any size
const FILE_MAX = 4 * 1024 * 1024
const KEPT = 600

/** What one load of the mod has read. */
export type Seen = {
  settings: Partial<Record<Source, unknown>> // each source's newest answer
  out: Map<Source, Promise<void>> // the reads not answered yet
  slow: Set<Source> // those that once missed SETTINGS_MS, read without waiting from then on
  files: Map<string, { stamp: string; text: string }>
  folders?: { root: string; near: string[]; main: string | null }
  shipped?: unknown
  version?: string
}
export const nothingSeen = (): Seen => ({ settings: {}, out: new Map(), slow: new Set(), files: new Map() })

/** Whether `wait` settles within `ms`; with no clock, whether it settles at all. Never throws. */
export async function within($: EngineInterface, wait: Promise<unknown>, ms: number): Promise<boolean> {
  let timer: { cancel?: () => void } | undefined
  const late = new Promise<boolean>(resolve => {
    try {
      timer = $.clock.after(ms, () => resolve(false))
    } catch {}
  })
  const settled = await Promise.race([wait.then(() => true, () => true), late])
  try {
    timer?.cancel?.()
  } catch {}
  return settled
}

function readSource($: EngineInterface, seen: Seen, source: Source): Promise<void> {
  const read = $.settings.read({ source }).then(found => { seen.settings[source] = found }, () => { delete seen.settings[source] })
    .finally(() => seen.out.delete(source))
  seen.out.set(source, read)
  return read
}

/** Reads every source again, or waits on a read another call has out. One whose read fails counts as unread, and one still out after
 *  two seconds keeps its last answer. */
async function readSettings($: EngineInterface, seen: Seen): Promise<void> {
  const waited = PRECEDENCE.map(source => ({ source, read: seen.out.get(source) ?? readSource($, seen, source) })).filter(({ source }) => !seen.slow.has(source))
  if (await within($, Promise.all(waited.map(({ read }) => read)), SETTINGS_MS)) return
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
    ANTHROPIC_DEFAULT_HAIKU_MODEL: $.env.get('ANTHROPIC_DEFAULT_HAIKU_MODEL'),
    ANTHROPIC_DEFAULT_SONNET_MODEL: $.env.get('ANTHROPIC_DEFAULT_SONNET_MODEL'),
    ANTHROPIC_DEFAULT_OPUS_MODEL: $.env.get('ANTHROPIC_DEFAULT_OPUS_MODEL'),
    ANTHROPIC_DEFAULT_FABLE_MODEL: $.env.get('ANTHROPIC_DEFAULT_FABLE_MODEL'),
    CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS: $.env.get('CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS'),
    CLAUDE_CODE_USE_BEDROCK: $.env.get('CLAUDE_CODE_USE_BEDROCK'),
    CLAUDE_CODE_USE_VERTEX: $.env.get('CLAUDE_CODE_USE_VERTEX'),
    CLAUDE_CODE_USE_FOUNDRY: $.env.get('CLAUDE_CODE_USE_FOUNDRY'),
    CLAUDE_CODE_USE_ANTHROPIC_AWS: $.env.get('CLAUDE_CODE_USE_ANTHROPIC_AWS'),
    CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD: $.env.get('CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD'),
    CLAUDE_CODE_USE_MANTLE: $.env.get('CLAUDE_CODE_USE_MANTLE'),
    ANTHROPIC_BEDROCK_REGION_PREFIX: $.env.get('ANTHROPIC_BEDROCK_REGION_PREFIX'),
    AWS_REGION: $.env.get('AWS_REGION'),
    AWS_DEFAULT_REGION: $.env.get('AWS_DEFAULT_REGION'),
    AWS_PROFILE: $.env.get('AWS_PROFILE'),
  }).map(async ([name, value]) => [name, await value.catch(() => undefined)] as const)
  return new Map((await Promise.all(read)).flatMap(([name, value]) => (value ? [[name, value] as const] : [])))
}

/** The person's home folder and Claude Code's config folder, '' where neither can be told. */
export async function homes($: EngineInterface): Promise<{ home: string; config: string }> {
  const [config, home, profile] = await Promise.all([$.env.get('CLAUDE_CONFIG_DIR'), $.env.get('HOME'), $.env.get('USERPROFILE')])
  const own = slashed(home || profile || '')
  return { home: own, config: config ? slashed(config) : own && `${own}/.claude` }
}

/** The text of a file, its first `head` bytes with one, or null where it is missing, is no file or is over `max`. Read again only once
 *  it changed; `stat` spares the look at a file a listing told of. */
export async function textOf($: EngineInterface, seen: Seen, path: string, { max = FILE_MAX, head, stat }:
  { max?: number; head?: number; stat?: { size: number; mtimeMs: number } } = {}): Promise<string | null> {
  try {
    const found = stat ?? await $.fs.stat(path)
    if (('kind' in found && found.kind !== 'file') || (found.size > max && !head)) return null
    const stamp = `${found.mtimeMs} ${found.size}`
    const kept = seen.files.get(path)
    if (kept?.stamp === stamp) return kept.text
    const text = head ? await $.fs.read(path, { offset: 0, length: head }) : await $.fs.read(path)
    seen.files.delete(path)
    seen.files.set(path, { stamp, text })
    if (seen.files.size > KEPT) seen.files.delete(seen.files.keys().next().value!)
    return text
  } catch {
    return null
  }
}

async function landed($: EngineInterface, path: string): Promise<string> {
  return slashed(await $.fs.stat(path, { resolve: true }).then(({ realPath }) => realPath ?? path, () => path))
}

/** Whether Git takes the repository for the person's own. It refuses one that another user made, as a `.git` planted above the folder
 *  the session started in would be. */
async function isOwn($: EngineInterface, folder: string): Promise<boolean> {
  return $.process.run(['git', '-C', folder, 'rev-parse', '--git-dir'], { timeoutMs: SETTINGS_MS }).then(({ exitCode }) => exitCode === 0, () => false)
}

/** The folders a project's files are looked for in, nearest first: where the session started, up to its repository's root. `main` is the
 *  main copy's root for a linked worktree. A home folder kept in Git is no project. */
export async function foldersOf($: EngineInterface, seen: Seen, home: string): Promise<{ near: string[]; main: string | null }> {
  const root = slashed(await $.session.root())
  if (seen.folders?.root === root) return seen.folders
  const copy = await $.vcs.detect({ path: root }).catch(() => null)
  const top = copy ? slashed(copy.root) : root
  const isAlone = top === root || (home && await landed($, top) === await landed($, home)) || !await isOwn($, root)
  const near = isAlone ? [root] : upTo(root, top) ?? upTo(await landed($, root), await landed($, top)) ?? [root]
  const main = copy?.mainRoot ? slashed(copy.mainRoot) : null
  seen.folders = { root, near, main: main === top ? null : main }
  return seen.folders
}

/** The user's override file and the project's nearest one, `newer` naming those a newer release wrote. */
async function overrides($: EngineInterface, seen: Seen, { home, config }: { home: string; config: string }): Promise<Omit<Raw['files'], 'shipped'>> {
  const own = config && `${config}/${OVERRIDES}`
  const user = own ? parsed(await textOf($, seen, own)) : {}
  for (const folder of (await foldersOf($, seen, home)).near) {
    const path = `${folder}/.claude/${OVERRIDES}`
    const found = await $.fs.stat(path, { resolve: true }).catch(() => null)
    if (found?.kind !== 'file') continue
    // Started in the home folder, the project's file is the user's own.
    if (own && slashed(found.realPath ?? path) === await landed($, own)) return { user }
    return { user, project: parsed(await textOf($, seen, path, { max: PROJECT_MAX, stat: found })) }
  }
  return { user }
}

/** Everything the router decides by that lies outside the conversation. */
export async function readMachine($: EngineInterface, seen: Seen, options: Raw['options']): Promise<Omit<Raw, 'marks' | 'now' | 'switched'>> {
  const [env, where, info, folder] = await Promise.all([variables($), homes($), $.session.info(), $.session.root(), readSettings($, seen)])
  seen.version ??= (await $.session.version().catch(() => ({ version: '' }))).version
  seen.shipped ??= JSON.parse(await $.fs.read(`${$.plugin.root}/config/models.json`))
  const profile = needsRegion(env) ? await $.env.get('AWS_CONFIG_FILE') || `${where.home}/.aws/config` : null
  return {
    files: { shipped: seen.shipped, ...await overrides($, seen, where) }, options, env, settings: { ...seen.settings }, anyCase: info.platform === 'windows',
    version: seen.version, folder: slashed(folder),
    ...(profile ? { awsRegion: awsRegion(await textOf($, seen, profile) ?? '', env.get('AWS_PROFILE') ?? null) } : {}),
  }
}
