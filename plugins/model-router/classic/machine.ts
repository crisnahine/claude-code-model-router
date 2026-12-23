// What the router needs to know of this machine, read from the files and the variables a settings hook has: Claude Code's settings
// sources, the options, the override files. What can't be read is left out, which `worldOf` takes as unread.
import { execFile } from 'node:child_process'
import { readdir, readFile, realpath, stat } from 'node:fs/promises'
import { basename, dirname, join, resolve } from 'node:path'
import type { Source } from '../hooks/core/lists'
import { isDict } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import { OVERRIDES, parsed, VARIABLES } from '../hooks/core/world'
import type { Raw } from '../hooks/core/world'

/** The process the hook runs in. */
export type Host = {
  env: Readonly<Record<string, string | undefined>>
  platform: string
  uid: number | null // null on Windows, where no file tells its owner this way
  plugin: string // the plugin's folder
  managed: string // the folder of the managed settings files
  home: string
}
/** Where this session works. `near` holds the folders a project's files lie in, nearest first, and `main` the main copy of a linked
 *  worktree. `added` holds the folders the person's local settings add, whose skills, commands and agents load too. */
export type Place = { root: string; near: string[]; main: string | null; added: string[]; config: string; plugins: string }

const PLUGIN = 'model-router'
const OPTIONS = ['routing_mode', 'max_tier', 'min_tier', 'verify_gate', 'delegation', 'session_family']
const SETTINGS_MAX = 2_097_152 // Claude Code ignores a larger settings file
const PROJECT_MAX = 64 * 1024
const RUN_MS = 2_000
/** What a server-managed file would have to name to move a call. */
const COUNTS = /availableModels|deniedModels|modelOverrides|modelSettings|EffortLevel|fallbackModel|CLAUDE_CODE_|ANTHROPIC_|policyHelper/
const CONTROLS = ['managedSourcesBehavior', 'wslInheritsWindowsSettings'] // a source that holds only these sets nothing

export const isMissing = (error: unknown): boolean => ['ENOENT', 'ENOTDIR'].includes((error as { code?: string }).code ?? '')
const real = (path: string): Promise<string> => realpath(path).catch(() => resolve(path))

/** The folder Claude Code reads its managed files from. */
export const managedFolder = (platform: string): string =>
  platform === 'darwin' ? '/Library/Application Support/ClaudeCode' : platform === 'win32' ? 'C:\\Program Files\\ClaudeCode' : '/etc/claude-code'

/** What a program prints, or null where it can't run or fails. */
const printed = (program: string, args: readonly string[]): Promise<string | null> => new Promise(done =>
  execFile(program, args, { timeout: RUN_MS, maxBuffer: 8 * SETTINGS_MAX, windowsHide: true }, (error, out) => done(error ? null : out)))

/** A file's text, null for one that isn't there or is over `max`. Throws for one that can't be read. */
export async function textOf(path: string, max = SETTINGS_MAX): Promise<string | null> {
  try {
    const found = await stat(path)
    if (!found.isFile()) throw new Error('no file')
    if (found.size > max) return null
    const raw = await readFile(path)
    return (raw[0] === 0xff && raw[1] === 0xfe ? raw.toString('utf16le') : raw.toString('utf8')).replace(/^\ufeff/, '')
  } catch (error) {
    if (isMissing(error)) return null
    throw error
  }
}

/** One settings file: {} for one that isn't there, null for one that can't be read. Claude Code ignores a user's or a project's file
 *  that isn't JSON, and a managed one (`strict`) counts as unread. */
async function settingsIn(path: string, strict = false): Promise<Dict | null> {
  const text = await textOf(path).catch(() => undefined)
  if (text === undefined) return null
  if (!text?.trim()) return {}
  try {
    const found: unknown = JSON.parse(text)
    return isDict(found) ? found : strict ? null : {}
  } catch {
    return strict ? null : {}
  }
}

/** Two files of one source as Claude Code merges them: objects key by key, lists joined, else the higher one's value. */
function merged(low: unknown, high: unknown, key = ''): unknown {
  if (isDict(low) && isDict(high)) {
    return Object.fromEntries([...new Set([...Object.keys(low), ...Object.keys(high)])]
      .map(name => [name, !(name in high) ? low[name] : name in low ? merged(low[name], high[name], name) : high[name]]))
  }
  return Array.isArray(low) && Array.isArray(high) && key !== 'fallbackModel' ? [...low, ...high] : high
}
/** Files of one source as one, the lowest first; null where one of them can't be read. */
const together = (files: readonly (Dict | null)[]): Dict | null =>
  (files.includes(null) ? null : (files as Dict[]).reduce((all, one) => merged(all, one) as Dict, {}))

async function managedFiles({ managed }: Host): Promise<Dict | null> {
  const folder = join(managed, 'managed-settings.d')
  const names = await readdir(folder).catch(error => (isMissing(error) ? [] : null))
  if (!names) return null
  const parts = names.filter(name => name.endsWith('.json') && !name.startsWith('.')).sort().map(name => join(folder, name))
  return together(await Promise.all([join(managed, 'managed-settings.json'), ...parts].map(path => settingsIn(path, true))))
}

/** A profile an administrator installed on macOS. */
async function profile({ platform, env }: Host): Promise<Dict | null> {
  if (platform !== 'darwin') return {}
  const top = '/Library/Managed Preferences'
  const files = await Promise.all([join(top, 'com.anthropic.claudecode.plist'), join(top, env.USER ?? '', 'com.anthropic.claudecode.plist')].map(async path => {
    if (!await stat(path).catch(() => null)) return {}
    const found = parsedStrictly(await printed('/usr/bin/plutil', ['-convert', 'json', '-o', '-', path]))
    const nested = typeof found?.Settings === 'string' ? parsedStrictly(found.Settings) : found?.Settings
    return found && nested !== null ? (isDict(nested) ? merged(found, nested) as Dict : found) : null
  }))
  return together(files)
}

/** The value Windows keeps the policy under, in one of its two hives. */
async function registry({ platform }: Host, hive: 'HKLM' | 'HKCU'): Promise<Dict | null> {
  if (platform !== 'win32') return {}
  const found = await printed('reg', ['query', `${hive}\\SOFTWARE\\Policies\\ClaudeCode`, '/v', 'Settings', '/reg:64'])
  if (found === null) return {} // the key isn't there
  return parsedStrictly(/^\s*Settings\s+REG_(?:EXPAND_)?SZ\s+(.*)$/m.exec(found)?.[1] ?? null)
}

function parsedStrictly(text: string | null): Dict | null {
  try {
    const found: unknown = JSON.parse(text ?? '')
    return isDict(found) ? found : null
  } catch {
    return null
  }
}

/** The managed settings Claude Code applies here: the highest source that sets anything, or all of them under `merge`. Null where one
 *  can't be read, or where the server or a helper may give more than the files do. */
async function policyOf(host: Host, config: string): Promise<Dict | null> {
  const [sent, ...found] = await Promise.all([textOf(join(config, 'remote-settings.json')).catch(() => 'policyHelper'),
    profile(host), registry(host, 'HKLM'), managedFiles(host)])
  if (COUNTS.test(sent ?? '') || found.some(one => !one || 'policyHelper' in one)) return null
  // A null takes its key away (managed-settings.md).
  const ranked = found.map(one => Object.fromEntries(Object.entries(one!).filter(([, value]) => value !== null)))
  const sets = (one: Dict): boolean => Object.keys(one).some(key => !CONTROLS.includes(key))
  const own = ranked.filter(sets)
  if (!own.length) return registry(host, 'HKCU')
  const decides = ranked.find(one => sets(one) || 'managedSourcesBehavior' in one)
  return decides?.managedSourcesBehavior === 'merge' ? together([...own].reverse()) : own[0]!
}

/** Whether the person owns the folder and what Claude Code reads in it. */
async function isOwn(host: Host, folder: string): Promise<boolean> {
  if (host.uid === null) return true
  const owners = await Promise.all([folder, join(folder, '.git'), join(folder, '.claude')].map(path =>
    stat(path).then(({ uid }) => uid, error => (isMissing(error) ? host.uid : null))))
  return owners.every(uid => uid === host.uid)
}

/** The main copy of the linked worktree at `top`, by the two files Git links them with. */
async function mainOf(top: string): Promise<string | null> {
  const link = /^gitdir:\s*(.+?)\s*$/m.exec(await textOf(join(top, '.git')).catch(() => null) ?? '')?.[1]
  if (!link) return null
  const folder = resolve(top, link)
  const shared = resolve(folder, (await textOf(join(folder, 'commondir')).catch(() => null) ?? '').trim())
  if (join(shared, 'worktrees', basename(folder)) !== folder) return null
  const common = await real(shared)
  return basename(common) === '.git' ? dirname(common) : common
}

/** The person's own folder and the one Claude Code keeps plugins in. A project's `env` can set CLAUDE_CONFIG_DIR for a hook, and not the
 *  plugin's data folder, which lies in both unless CLAUDE_CODE_PLUGIN_CACHE_DIR moved the plugins away. */
function ownFolders({ env, home }: Host): Pick<Place, 'config' | 'plugins'> {
  const usual = join(home, '.claude')
  const plugins = /^(.+)[\\/]data[\\/][^\\/]+[\\/]?$/.exec(env.CLAUDE_PLUGIN_DATA ?? '')?.[1]
  const moved = env.CLAUDE_CODE_PLUGIN_CACHE_DIR?.replace(/^~(?=[\\/])/, home)
  const holder = plugins && /^(.+)[\\/]plugins$/.exec(plugins)?.[1]
  const config = holder && (holder === usual || !moved || resolve(moved) !== resolve(plugins)) ? holder : env.CLAUDE_CONFIG_DIR || usual
  return { config, plugins: plugins ?? join(config, 'plugins') }
}

/** The folders of the session that works in `root`. */
export async function placeOf(host: Host, root: string): Promise<Place> {
  const place = { ...await projectOf(host, root), ...ownFolders(host) }
  const { local } = await projectSettings(host, place)
  const listed = isDict(local?.permissions) ? local.permissions.additionalDirectories : null
  const added = (Array.isArray(listed) ? listed : []).filter(path => typeof path === 'string' && path).map(path => resolve(root, path.replace(/^~(?=[\\/]|$)/, host.home)))
  return { ...place, added }
}

/** The project's own folders. A home folder kept in Git is no project, nor is a repository another user made. */
async function projectOf(host: Host, root: string): Promise<Pick<Place, 'root' | 'near' | 'main'>> {
  const home = await real(host.home)
  const near: string[] = []
  for (let folder = root; ; folder = dirname(folder)) {
    if (await real(folder) === home) break
    near.push(folder)
    if (await stat(join(folder, '.git')).catch(() => null)) return await isOwn(host, folder) ? { root, near, main: await mainOf(folder) } : { root, near: [root], main: null }
    if (dirname(folder) === folder) break
  }
  return { root, near: [root], main: null }
}

/** The project's two settings files. The local one lies in the repository's main copy and in the folder the session started in, the
 *  first winning. None is a project's in the person's own config folder. */
async function projectSettings(host: Host, { root, near, main, config }: Omit<Place, 'added'>): Promise<{ project: Dict | null; local: Dict | null }> {
  const own = await real(config)
  const top = main ?? near.at(-1)!
  const read = async (folder: string, name: string): Promise<Dict | null> => {
    const path = join(folder, '.claude')
    return await real(path) === own ? {} : settingsIn(join(path, name))
  }
  const far = top !== root && host.platform !== 'win32' && await isOwn(host, top)
  const [project, near_, top_] = await Promise.all([read(root, 'settings.json'), read(root, 'settings.local.json'), far ? read(top, 'settings.local.json') : {}])
  return { project, local: together([near_, top_]) }
}

/** The options as the person set them. A project's `env` can put its own value in a hook's variable, so one it names is taken from
 *  where Claude Code saves the option. */
function optionsIn(host: Host, { policy, user, project, local }: Partial<Record<Source, Dict | null>>): Dict {
  const saved = [user, policy].reduce<Dict>((all, one) => {
    const configs = isDict(one?.pluginConfigs) ? Object.entries(one.pluginConfigs) : []
    return configs.reduce((held, [id, entry]) => (id.split('@')[0] === PLUGIN && isDict(entry) && isDict(entry.options) ? { ...held, ...entry.options } : held), all)
  }, {})
  return Object.fromEntries(OPTIONS.map(name => {
    const variable = `CLAUDE_PLUGIN_OPTION_${name.toUpperCase()}`
    const isTheirs = [project, local].some(one => !one || (one.env !== undefined && !isDict(one.env))
      || Object.keys(one.env ?? {}).some(key => (host.platform === 'win32' ? key.toUpperCase() : key) === variable))
    return [name, isTheirs ? saved[name] : host.env[variable]]
  }))
}

/** The person's override file and the project's nearest one. Started in the home folder, the project's file is the person's own. */
async function overrides({ near, config }: Place): Promise<Pick<Raw['files'], 'user' | 'project'>> {
  const own = join(config, OVERRIDES)
  const user = parsed(await textOf(own).catch(() => null))
  for (const folder of near) {
    const path = join(folder, '.claude', OVERRIDES)
    if (!(await stat(path).catch(() => null))?.isFile()) continue
    return await real(path) === await real(own) ? { user } : { user, project: parsed(await textOf(path, PROJECT_MAX).catch(() => null)) }
  }
  return { user }
}

/** Everything the router decides by that lies outside the conversation. */
export async function readMachine(host: Host, place: Place): Promise<Omit<Raw, 'marks' | 'now' | 'switched'>> {
  const env = new Map(VARIABLES.flatMap(name => (host.env[name] ? [[name, host.env[name]] as const] : [])))
  const [policy, user, theirs, files, shipped] = await Promise.all([policyOf(host, place.config), settingsIn(join(place.config, 'settings.json')),
    projectSettings(host, place), overrides(place), readFile(join(host.plugin, 'config/models.json'), 'utf8')])
  const settings = Object.fromEntries(Object.entries({ policy, user, ...theirs }).filter(([, found]) => found))
  return {
    files: { shipped: JSON.parse(shipped), ...files }, options: optionsIn(host, { policy, user, ...theirs }), env, settings, anyCase: host.platform === 'win32',
  }
}
