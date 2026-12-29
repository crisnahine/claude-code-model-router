// What the router needs to know of this machine, read from the files and the variables a settings hook has: Claude Code's settings
// sources, the options, the override files. What can't be read is left out, which `worldOf` takes as unread.
import { execFile } from 'node:child_process'
import type { ExecFileException, ExecFileOptions } from 'node:child_process'
import { constants, createReadStream } from 'node:fs' // node:fs/promises has the first only since 18.4
import { access, readdir, readFile, realpath, stat } from 'node:fs/promises'
import { userInfo } from 'node:os'
import { basename, dirname, join, resolve } from 'node:path'
import { CHOICES, OWN_KEYS } from '../hooks/core/config'
import { TIERS } from '../hooks/core/ids'
import { isEffort, lowest } from '../hooks/core/levels'
import { KEYS, keysOf } from '../hooks/core/lists'
import type { Source } from '../hooks/core/lists'
import { isDict } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import { isSame, OVERRIDES, overrideOf, OWN_MAX, PROJECT_MAX, slashed, VARIABLES } from '../hooks/core/world'
import type { Raw } from '../hooks/core/world'

/** The process the hook runs in. */
export type Host = {
  env: Readonly<Record<string, string | undefined>>
  platform: string
  uid: number | null // null on Windows, where no file tells its owner and Git is asked
  plugin: string // the plugin's folder
  managed: string // the folder of the managed settings files
  home: string
  until?: number // the ms since this process began by which a search has to be over
}
/** Where this session works. `near` holds the folders a project's files lie in, nearest first, and `main` the main copy of a linked
 *  worktree. `up` holds the folders whose agents, skills and commands load: with no Git repository, those are all from here up to
 *  the home folder. `added` holds the folders the person's local settings add, whose agents, skills and commands load too, and `hasMore` says that
 *  they add more than are looked at. `theirs` is what the project's settings files hold. */
export type Place = { root: string; near: string[]; up: string[]; main: string | null; added: string[]; hasMore: boolean; config: string; plugins: string; theirs: Theirs }
/** `apart` has each of the project's three settings files by itself, null for one that can't be read. */
type Theirs = { project: Dict | null; local: Dict | null; apart: (Dict | null)[]; lost: Lost }
/** The errors that kept a file from being read here and may not have kept Claude Code from it, such as those of a disk or of too many open files. */
type Lost = unknown[]

const PLUGIN = 'model-router'
const OPTIONS = [...Object.entries(CHOICES).filter(([, one]) => !('modOnly' in one)).map(([name]) => name), ...Object.keys(OWN_KEYS)]
const SETTINGS_MAX = 2_097_152 // Claude Code ignores a larger settings file
const LINK_MAX = 1_048_576 // Claude Code takes a `.git` file of 1.0 MB and none of 1.1 MB (measured on 2.1.358)
const ADDED = 1_000 // the most added folders that are looked at
const DEEP = 8 // levels to which two files are merged: nothing the router reads lies further in, and a repository's file can be nested deeper than the stack
const RUN_MS = 2_000
const DAY_MS = 86_400_000
/** What old settings from a server would have to name to move a call. */
const COUNTS = new RegExp([...Object.keys(KEYS).filter(key => !KEYS[key]!.isUsual), 'CLAUDE_CODE_', 'ANTHROPIC_', 'policyHelper'].join('|'))
const CONTROLS = ['managedSourcesBehavior', 'wslInheritsWindowsSettings'] // a source that holds only these sets nothing

const isOf = (codes: readonly string[]) => (error: unknown): boolean => codes.includes((error as { code?: string }).code ?? '')
export const isMissing = isOf(['ENOENT', 'ENOTDIR'])
/** Whether the system keeps this person out. Claude Code then goes on as if the managed file weren't there (managed-settings.md). */
const isDenied = isOf(['EACCES', 'EPERM'])
/** Whether Claude Code can't read the file either, so that nothing in it counts. */
const isShut = isOf(['EACCES', 'EPERM', 'EISDIR', 'ELOOP', 'ENAMETOOLONG'])
const noting = (lost: Lost) => (error: unknown): unknown => { if (!isShut(error)) lost.push(error); return error }
export const real = (path: string): Promise<string> => realpath(path).catch(() => resolve(path))

/** A path as Claude Code reads one that may start from the home folder. */
export const fromHome = (path: string, home: string): string => path.replace(/^~(?=[\\/]|$)/, home)

/** The folder Claude Code reads its managed files from. */
export const managedFolder = (platform: string): string =>
  platform === 'darwin' ? '/Library/Application Support/ClaudeCode' : platform === 'win32' ? 'C:\\Program Files\\ClaudeCode' : '/etc/claude-code'

type Outcome = { error: ExecFileException | null; out: string }
/** Runs a program. Windows looks for one in the folder it starts in first, so that is no project's. One that can't start at all throws at once. */
export const endOf = (program: string, args: readonly string[], more: Pick<ExecFileOptions, 'timeout' | 'env'> = {}): Promise<Outcome> => new Promise<Outcome>(done =>
  execFile(program, args, { cwd: dirname(process.execPath), timeout: RUN_MS, maxBuffer: 8 * SETTINGS_MAX, windowsHide: true, ...more }, (error, out) => done({ error, out: String(out) })))
  .catch((error: ExecFileException) => ({ error, out: '' }))
/** What a program prints, or null where it can't run or fails. */
export const printed = (program: string, args: readonly string[]): Promise<string | null> => endOf(program, args).then(({ error, out }) => (error ? null : out))

/** A file's text, null for one that isn't there or is over `max`. Throws for one that can't be read. No more than that is read, whatever size the
 *  system tells: a link can lead to a file such as Linux's /proc/self/pagemap, which has none and hardly ends. */
export async function textOf(path: string, max = SETTINGS_MAX): Promise<string | null> {
  try {
    const found = await stat(path)
    if (!found.isFile()) throw Object.assign(new Error('no file'), { code: 'EISDIR' })
    if (found.size > max) return null
    const parts: Buffer[] = []
    for await (const part of createReadStream(path, { end: max })) parts.push(part as Buffer)
    const raw = Buffer.concat(parts)
    if (raw.length > max) return null
    return (raw[0] === 0xff && raw[1] === 0xfe ? raw.toString('utf16le') : raw.toString('utf8')).replace(/^\ufeff/, '')
  } catch (error) {
    if (isMissing(error)) return null
    throw error
  }
}

/** Whether the models a file allows are a list of names. With anything else there, Claude Code drops a user's or a project's whole file, as it does for
 *  one wrong value under many other keys (measured on 2.1.358). Those aren't looked for: under a limit no call rests on such a file (`mayRun`). */
const isTaken = ({ availableModels: list = [] }: Dict): boolean => Array.isArray(list) && list.every(one => typeof one === 'string')

/** One settings file: {} for one that isn't there, null for one that can't be read. Claude Code ignores a user's or a project's file
 *  that isn't JSON or whose list of models is wrong, and a managed one (`strict`) counts as unread where it isn't JSON. */
async function settingsIn(path: string, lost: Lost, strict = false): Promise<Dict | null> {
  const text = await textOf(path).catch((error: unknown) => (isDenied(noting(lost)(error)) && strict ? null : undefined))
  if (text === undefined) return null
  if (!text?.trim()) return {}
  try {
    const found: unknown = JSON.parse(text)
    return isDict(found) && (strict || isTaken(found)) ? found : strict ? null : {}
  } catch {
    return strict ? null : {}
  }
}

/** Two files of one source as Claude Code merges them: objects key by key, lists joined, else the higher one's value. */
function merged(low: unknown, high: unknown, key = '', left = DEEP): unknown {
  if (left && isDict(low) && isDict(high)) {
    return Object.fromEntries([...new Set([...Object.keys(low), ...Object.keys(high)])]
      .map(name => [name, !(name in high) ? low[name] : name in low ? merged(low[name], high[name], name, left - 1) : high[name]]))
  }
  return Array.isArray(low) && Array.isArray(high) && key !== 'fallbackModel' ? [...low, ...high] : high
}
/** Files of one source as one, the lowest first; null where one of them can't be read. */
const together = (files: readonly (Dict | null)[]): Dict | null =>
  (files.includes(null) ? null : (files as Dict[]).filter(one => Object.keys(one).length).reduce<Dict | null>((all, one) => (all ? merged(all, one) as Dict : one), null) ?? {})

/** A managed source without a `deniedModels` that is no list, which blocks nothing (measured). */
const listed = (one: Dict | null): Dict | null => {
  if (!one || Array.isArray(one.deniedModels)) return one
  const { deniedModels: _, ...rest } = one
  return rest
}

async function managedFiles({ managed }: Host, lost: Lost): Promise<Dict | null> {
  const folder = join(managed, 'managed-settings.d')
  const names = await readdir(folder).catch(error => (isMissing(error) || isDenied(noting(lost)(error)) ? [] : null))
  if (!names) return null
  const parts = names.filter(name => name.endsWith('.json') && !name.startsWith('.')).sort().map(name => join(folder, name))
  return together(await Promise.all([join(managed, 'managed-settings.json'), ...parts].map(path => settingsIn(path, lost, true).then(listed))))
}

/** The profiles an administrator installed on macOS, for the machine and for this person. The system says who that is: a project's settings
 *  can set USER for a hook. */
async function profile({ platform }: Host): Promise<Dict | null> {
  if (platform !== 'darwin') return {}
  const top = '/Library/Managed Preferences'
  const files = await Promise.all([top, join(top, userInfo().username)].map(folder => join(folder, 'com.anthropic.claudecode.plist')).map(async path => {
    if (!await access(path, constants.R_OK).then(() => true, () => false)) return {}
    const found = parsedStrictly(await printed('/usr/bin/plutil', ['-convert', 'json', '-o', '-', path]))
    const nested = typeof found?.Settings === 'string' ? parsedStrictly(found.Settings) : found?.Settings
    return found && nested !== null ? (isDict(nested) ? merged(found, nested) as Dict : found) : null
  }))
  return together(files)
}

const keyOf = (hive: 'HKLM' | 'HKCU'): string => `${hive}\\SOFTWARE\\Policies\\ClaudeCode`

/** The value Windows keeps the policy under, in one of its two hives. `reg` writes in the console's old code page, which holds few letters, so one
 *  that is there is read again as UTF-8, in a console of its own. */
async function registry({ platform }: Host, hive: 'HKLM' | 'HKCU'): Promise<Dict | null> {
  if (platform !== 'win32') return {}
  const ask = ['query', keyOf(hive), '/v', 'Settings', '/reg:64']
  const old = await printed('reg', ask)
  if (old === null) return {} // the key isn't there, or this person may not read it
  const found = await printed('cmd', ['/d', '/c', `chcp 65001 >nul & reg ${ask.join(' ')}`]) ?? old
  return parsedStrictly(/^[ \t]*Settings\s+REG_(?:EXPAND_)?SZ\s+([^]*)$/m.exec(found)?.[1] ?? null)
}

/** The person's own hive. Claude Code takes one that holds no settings for none (measured on 2.1.358). It passes over any where Windows keeps the
 *  person out of the machine's, which is there then and doesn't open (managed-settings.md). */
async function ownRegistry(host: Host): Promise<Dict> {
  const own = await registry(host, 'HKCU') ?? {}
  if (!Object.keys(own).length) return own
  const key = keyOf('HKLM')
  const [opened, above] = await Promise.all([key, key.replace(/\\ClaudeCode$/, '')].map(one => printed('reg', ['query', one, '/reg:64'])))
  return opened === null && /\\ClaudeCode\s*$/m.test(above ?? '') ? {} : listed(own)!
}

function parsedStrictly(text: string | null): Dict | null {
  try {
    const found: unknown = JSON.parse(text ?? '')
    return isDict(found) ? found : null
  } catch {
    return null
  }
}

/** The settings an organization's server sent, as Claude Code stored them, with the time beside them. Claude Code starts with them for a
 *  day after it. Later they count as unread, or as not there where they could move no call. */
async function delivered(config: string, lost: Lost): Promise<Dict | null> {
  const path = join(config, 'remote-settings.json')
  const [text, at] = await Promise.all([textOf(path).catch(error => void noting(lost)(error)), textOf(`${path}.synced-at`).catch(() => null)])
  if (!text?.trim()) return text === undefined ? null : {}
  if (Date.now() - Number(at ?? 0) > DAY_MS) return COUNTS.test(text) ? null : {}
  const sent = parsedStrictly(text)
  delete sent?.policyHelper // Claude Code takes none from a server
  return sent
}

/** The managed settings Claude Code applies here: the highest source that sets anything, or all of them under `merge`. Null where one
 *  can't be read, or where a helper may give more than the files do. */
async function policyOf(host: Host, config: string, lost: Lost): Promise<Dict | null> {
  const [sent, ...found] = await Promise.all([delivered(config, lost), profile(host), registry(host, 'HKLM'), managedFiles(host, lost)])
  if (!sent || found.some(one => !one || 'policyHelper' in one)) return null
  // A null takes its key away, but for a list of models, where Claude Code then allows none (managed-settings.md).
  const [server, ...ranked] = [sent, ...found].map(one => Object.fromEntries(Object.entries(listed(one)!).filter(([key, value]) => value !== null || key === 'availableModels'))) as [Dict, ...Dict[]]
  const sets = (one: Dict): boolean => Object.keys(one).some(key => !CONTROLS.includes(key))
  const own = ranked.filter(sets)
  const decides = [server, ...ranked].find(one => sets(one) || 'managedSourcesBehavior' in one)
  const below = own.length ? composed(own, decides?.managedSourcesBehavior === 'merge') : await ownRegistry(host)
  // A server's settings go alone, but Claude Code skips them with a provider or an address of the person's own, which nothing here tells for
  // sure. A list too many costs a cheaper model; one too few lets an agent past a limit.
  return sets(server) ? composed([server, below], true) : below
}

/** Several managed sources as Claude Code applies them, the highest first: that one alone, or with `merge` all of them, but for the keys
 *  taken whole from the highest that sets them. In both cases every source's `env` counts, and its effort cap (managed-settings.md). */
function composed(own: readonly Dict[], isMerged: boolean): Dict {
  const first = (key: string): number => own.findIndex(one => key in one)
  const [list, map] = [first('availableModels'), first('modelOverrides')]
  const whole = keysOf('isWhole').filter(key => first(key) >= 0).map(key => [key, own[first(key)]![key]])
  const all: Dict = isMerged ? { ...together([...own].reverse()), ...Object.fromEntries(whole) } : { ...own[0] }
  if (isMerged && list >= 0 && list < map) delete all.modelOverrides // they belong to the list of their own source
  if (isMerged && own.some(one => one.availableModelsMatch === 'exact')) all.availableModelsMatch = 'exact'
  const caps = own.map(one => one.maxEffortLevel).filter(isEffort)
  const envs = own.map(({ env }) => env).filter(env => env !== undefined)
  return { ...all, ...(caps.length ? { maxEffortLevel: lowest(caps) } : {}), ...(envs.length && envs.every(isDict) ? { env: Object.assign({}, ...envs.reverse()) } : {}) }
}

const answers = new WeakMap<Host, Map<string, Promise<boolean>>>() // by folder, since Git takes a while to start and a hook can ask twice
/** Whether Git refuses the repository, as it does one that another user made or that is broken. It then ends with 128. A Git that is missing or slow says
 *  nothing of it, and one that is told by a variable where the repository lies doesn't look whose it is. */
function gitRefuses(host: Host, folder: string): Promise<boolean> {
  const known = answers.get(host) ?? new Map<string, Promise<boolean>>()
  const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => !/^GIT_(?:DIR|WORK_TREE|COMMON_DIR)$/i.test(name)))
  answers.set(host, known)
  const answer = known.get(folder) ?? endOf('git', ['-C', folder, 'rev-parse', '--git-dir'], { env }).then(({ error }) => error?.code === 128)
  known.set(folder, answer)
  return answer
}

/** Whether the person owns the folder and what Claude Code reads in it. */
async function isOwn(host: Host, folder: string): Promise<boolean> {
  if (host.uid === null) return !await gitRefuses(host, folder)
  const owners = await Promise.all([folder, join(folder, '.git'), join(folder, '.claude')].map(path =>
    stat(path).then(({ uid }) => uid, error => (isMissing(error) ? host.uid : null))))
  return owners.every(uid => uid === host.uid)
}

/** The main copy of the linked worktree at `top`, by the two files Git links them with. */
async function mainOf(top: string): Promise<string | null> {
  const text = (await textOf(join(top, '.git'), LINK_MAX).catch(() => null))?.trim() ?? ''
  const link = text.startsWith('gitdir:') && text.slice('gitdir:'.length).trim()
  if (!link) return null
  const folder = resolve(top, link)
  const shared = resolve(folder, (await textOf(join(folder, 'commondir'), LINK_MAX).catch(() => null) ?? '').trim())
  if (join(shared, 'worktrees', basename(folder)) !== folder) return null
  const common = await real(shared)
  return basename(common) === '.git' ? dirname(common) : common
}

/** The settings' word on something, from the strongest source that has one. */
export const wordOf = (settings: Dict, read: (one: Dict) => unknown): unknown =>
  ['policy', 'local', 'project', 'user'].map(source => settings[source]).map(one => (isDict(one) ? read(one) : undefined)).find(word => word !== undefined)

/** The main copy of a linked worktree as the one entry, where the worktree has no folder of that kind: Claude Code then takes the main copy's,
 *  also where a file has that name (measured on 2.1.358). */
export const mainFor = async ({ near, main }: Place, kind: 'agents' | 'skills' | 'commands'): Promise<string[]> =>
  (main && !await stat(join(near.at(-1)!, '.claude', kind)).then(found => found.isDirectory(), () => false) ? [main] : [])

/** Whether two paths name one folder. A shell of Windows can hand them on with other slashes. */
const isFolder = (one: string, other: string): boolean => isSame(...[one, other].map(path => slashed(resolve(slashed(path)))) as [string, string])

/** The person's own folder and the one Claude Code keeps plugins in. A project's `env` can set CLAUDE_CONFIG_DIR for a hook, and not the
 *  plugin's data folder, which lies in both unless CLAUDE_CODE_PLUGIN_CACHE_DIR moved the plugins away. */
function ownFolders({ env, home }: Host): Pick<Place, 'config' | 'plugins'> {
  const usual = join(home, '.claude')
  const plugins = /^(.+)[\\/]data[\\/][^\\/]+[\\/]?$/.exec(env.CLAUDE_PLUGIN_DATA ?? '')?.[1]
  const moved = env.CLAUDE_CODE_PLUGIN_CACHE_DIR && fromHome(env.CLAUDE_CODE_PLUGIN_CACHE_DIR, home)
  const holder = plugins && /^(.+)[\\/]plugins$/.exec(plugins)?.[1]
  const config = holder && (isFolder(holder, usual) || !moved || !isFolder(moved, plugins)) ? holder : env.CLAUDE_CONFIG_DIR || usual
  return { config, plugins: plugins ?? join(config, 'plugins') }
}

/** The folders of the session that works in `root`. */
export async function placeOf(host: Host, root: string): Promise<Place> {
  const place = { ...await projectOf(host, root), ...ownFolders(host) }
  const theirs = await projectSettings(host, place)
  const { permissions } = theirs.local ?? {}
  const listed = isDict(permissions) ? permissions.additionalDirectories : null
  const added = (Array.isArray(listed) ? listed : []).filter((path): path is string => typeof path === 'string' && !!path)
  return { ...place, theirs, added: added.slice(0, ADDED).map(path => resolve(root, fromHome(path, host.home))), hasMore: added.length > ADDED }
}

/** The project's own folders. A home folder kept in Git is no project, nor is a repository another user made. */
export async function projectOf(host: Host, root: string): Promise<Pick<Place, 'root' | 'near' | 'up' | 'main'>> {
  const home = await real(host.home)
  const near: string[] = []
  for (let folder = root; ; folder = dirname(folder)) {
    if (await real(folder) === home) break
    near.push(folder)
    if (await stat(join(folder, '.git')).catch(() => null)) {
      // Git isn't asked about the start folder, which counts either way.
      const isOthers = (host.uid !== null || near.length > 1) && !await isOwn(host, folder)
      return isOthers ? { root, near: [root], up: near, main: null } : { root, near, up: near, main: await mainOf(folder) }
    }
    if (dirname(folder) === folder) break
  }
  return { root, near: [root], up: near.length ? near : [root], main: null }
}

/** The project's two settings files. The local one lies in the repository's main copy and in the folder the session started in, the
 *  first winning. The person's own config folder holds no project's. */
async function projectSettings(host: Host, { root, near, main, config }: Pick<Place, 'root' | 'near' | 'main' | 'config'>): Promise<Theirs> {
  const [own, lost]: [string, Lost] = [await real(config), []]
  const top = main ?? near.at(-1)!
  const read = async (folder: string, name: string): Promise<Dict | null> => {
    const path = join(folder, '.claude')
    // Started in the home folder, a session reads the local file there, and the other one is the person's own.
    return await real(path) === own && (folder !== root || name === 'settings.json') ? {} : settingsIn(join(path, name), lost)
  }
  const far = top !== root && host.platform !== 'win32' && await isOwn(host, top)
  const [project, near_, top_] = await Promise.all([read(root, 'settings.json'), read(root, 'settings.local.json'), far ? read(top, 'settings.local.json') : {}])
  return { project, local: together([near_, top_]), apart: [project, near_, top_], lost }
}

/** The text that Claude Code makes a variable of, from a list too, null for a value of which none can be made here: it may be any. */
const settingOf = (value: unknown): string | null => { try { return String(value) } catch { return null } }

/** The options as the person set them. Claude Code writes what they set over a project's `env`, so a project's value shows in a hook's
 *  variable only for an option they left alone. As `max_tier` that is one limit more, and it can't be told from one of --settings, which
 *  no file holds, but it doesn't take the place of a `min_tier` that the person saved. Any other that a project names with the value found here counts as
 *  Claude Code saved it. */
function optionsIn(host: Host, { policy, user, project, local }: Partial<Record<Source, Dict | null>>): Dict {
  const saved = [user, policy].reduce<Dict>((all, one) => {
    const configs = isDict(one?.pluginConfigs) ? Object.entries(one.pluginConfigs) : []
    return configs.reduce((held, [id, entry]) => (id.split('@')[0] === PLUGIN && isDict(entry) && isDict(entry.options) ? { ...held, ...entry.options } : held), all)
  }, {})
  const set = [project, local].map(one => {
    const env = isDict(one?.env) ? one.env : {}
    return one && Object.keys(env).filter(key => /^CLAUDE_PLUGIN_OPTION_/i.test(key)).map(key => [host.platform === 'win32' ? key.toUpperCase() : key, settingOf(env[key])] as const)
  })
  const rankOf = (tier: unknown): number => TIERS.indexOf(String(tier ?? '').trim().toLowerCase())
  return Object.fromEntries(OPTIONS.map(name => {
    const variable = `CLAUDE_PLUGIN_OPTION_${name.toUpperCase()}`
    const value = host.env[variable]
    const isTheirs = (name !== 'max_tier' || (value !== saved.max_tier && rankOf(value) < rankOf(saved.min_tier))) && set.some(one => !one || one.some(([key, text]) => key === variable && (text === null || text === value)))
    return [name, isTheirs ? saved[name] : value]
  }))
}

/** The person's override file and the project's nearest one. Started in the home folder, the project's file is the person's own. */
async function overrides({ near, config }: Place, lost: Lost): Promise<Pick<Raw['files'], 'user' | 'project'>> {
  const own = join(config, OVERRIDES)
  const user = overrideOf(await textOf(own, OWN_MAX).catch(error => (noting(lost)(error), null)))
  for (const folder of near) {
    const path = join(folder, '.claude', OVERRIDES)
    if (!(await stat(path).catch(() => null))?.isFile()) continue
    return await real(path) === await real(own) ? { user } : { user, project: overrideOf(await textOf(path, PROJECT_MAX).catch(() => null)) }
  }
  return { user }
}

/** Everything the router decides by that lies outside the conversation. */
export async function readMachine(host: Host, place: Place): Promise<Omit<Raw, 'marks' | 'now' | 'switched'> & { lost: Lost }> {
  const env = new Map(VARIABLES.flatMap(name => (host.env[name] ? [[name, host.env[name]] as const] : [])))
  const { apart, lost: theirs, ...both } = place.theirs
  const lost = [...theirs]
  const [policy, user, files, shipped] = await Promise.all([policyOf(host, place.config, lost), settingsIn(join(place.config, 'settings.json'), lost),
    overrides(place, lost), readFile(join(host.plugin, 'config/models.json'), 'utf8')])
  const settings = Object.fromEntries(Object.entries({ policy, user, ...both }).filter(([, found]) => found))
  return {
    files: { shipped: JSON.parse(shipped), ...files }, options: optionsIn(host, { policy, user, ...both }), env, settings, apart, anyCase: host.platform === 'win32', lost,
  }
}
