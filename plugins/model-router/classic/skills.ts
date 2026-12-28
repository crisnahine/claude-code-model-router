// A skill or a command that starts an agent of its own (`context: fork`): no Agent call carries its model, so under a limit it runs only
// where that is known to be inside. Each place Claude Code loads one from was measured on 2.1.357, which runs the hook for a name it
// knows and for no other: a name no file here has is one of its own, or of a folder or plugin the session was started with.
import { readdir, realpath, stat } from 'node:fs/promises'
import { basename, dirname, join, relative, sep } from 'node:path'
import { skillIn } from '../hooks/core/agents'
import type { Skill } from '../hooks/core/agents'
import { routeCall } from '../hooks/core/call'
import type { Call } from '../hooks/core/call'
import { blind, placed, SESSION, surelyDecided, unrankedText } from '../hooks/core/claude'
import { bare, inPlanMode, plainly } from '../hooks/core/ids'
import { isEffort } from '../hooks/core/levels'
import { bounds, byTheirs } from '../hooks/core/limits'
import { LIST, MAPS } from '../hooks/core/lists'
import type { Setup } from '../hooks/core/setup'
import { OPTIONS, OWN_FILE, truthy } from '../hooks/core/text'

import { filesIn, headOf } from './agents'
import { budgetOf, each, Spent } from './budget'
import type { Spend } from './budget'
import { isMissing, mainFor, wordOf } from './machine'
import { isInside, lockOf, partsOf, rootsOf } from './plugins'
import type { Root } from './plugins'
import { aroundOf, look, under } from './scene'
import type { Hook, Look } from './scene'
import { OPUSPLAN } from './store'

const SKILLS = 2_000 // the most skills read in one folder
const MANY = "a folder of skills or commands here can't be read, or holds too many of them"
const LONG = 'the look through the folders and files here took too long, on a busy machine or since there are too many of them'
const FOLDERS = 20_000 // the most of a project's folders searched for skills below the start folder
const LARGEST = 1_000_000 // bytes in the largest file Claude Code loads (measured)
const LAST = ['node_modules', '.git'] // searched after all others: Claude Code loads skills from both, from the first where Git doesn't ignore it

/** Claude Code's own skills that fork, on the conversation's model (each of its skills was started on 2.1.357). */
const BUNDLED = ['code-review', 'review']
const LOOSE = 'review' // of these the one that also gives way to a skill whose text alone gives it the name (measured)
/** Where Claude Code says a typed command comes from (`command_source`), but for its own. */
const SOURCES = ['policySettings', 'userSettings', 'projectSettings', 'plugin']

type File = { path: string | null; skill: Skill; plugin?: string } // no path for one of Claude Code's own, and with the folder of the plugin that has it

const filesAt = async (paths: readonly string[], spend: Spend): Promise<File[]> => (await each(paths, spend, async path => {
  const text = await headOf(path)
  spend(0)
  return text === null ? [] : [{ path, skill: skillIn(text) }]
})).flat()

const isClaudes = (name: string): boolean => name.toLowerCase() === '.claude' // which a disk of macOS or Windows opens in any case
/** Every `.claude/skills` in the project, the start folder's own among them. */
async function skillFolders(top: string, spend: Spend): Promise<string[]> {
  const found: string[] = []
  const last: string[] = []
  let left = FOLDERS
  for (let level = [top]; level.length && left > 0;) {
    const now = level.slice(0, left)
    left -= now.length
    const listed = await each(now, spend, folder => readdir(folder, { withFileTypes: true })
      .then(entries => entries.filter(one => one.isDirectory() || isClaudes(one.name)).map(one => join(folder, one.name)), () => []))
    level = []
    for (const path of listed.flat()) {
      const name = basename(path)
      if (isClaudes(name)) found.push(join(path, 'skills'))
      ;(LAST.includes(name) ? last : level).push(path)
    }
    if (!level.length) level = last.splice(0)
  }
  return found
}

/** The skill files in a folder, or null where it can't be listed or holds too many to read. */
async function skillsIn(folder: string): Promise<string[] | null> {
  const names = await readdir(folder).catch(error => (isMissing(error) ? [] : null))
  return names && names.length <= SKILLS ? [join(folder, 'SKILL.md'), ...names.map(name => join(folder, name, 'SKILL.md'))] : null
}

// On macOS and Windows a path leads to a file spelled in other letters too, `Go` for `go`, which to Claude Code is another skill. So a name
// counts only as the listing of its folder has it.
const namesIn = (folder: string): Promise<string[]> => readdir(folder).catch(() => [])

/** The files a name can lead to in a folder of commands: one of that name, or a SKILL.md, in either case, in a folder of it. A colon in it
 *  parts two folders or stands in the name of one. A SKILL.md hides the commands beside it, and right in the folder it goes by the folder's
 *  own name. */
async function commandsIn(folder: string, name: string, spend: Spend): Promise<string[]> {
  if (/\.md$/i.test(folder)) return `:${name}`.endsWith(`:${basename(folder).slice(0, -3)}`) ? [folder] : []
  const skillsOf = (of: string, listed: readonly string[]): string[] => listed.filter(one => /^skill\.md$/i.test(one)).map(one => join(of, one))
  const top = skillsOf(folder, await namesIn(folder))
  const found = name === basename(folder) ? top : []
  const search = async (at: string, rest: string): Promise<void> => {
    spend(1)
    const names = await namesIn(at)
    if (names.includes(`${rest}.md`) && !skillsOf(at, names).length) found.push(join(at, `${rest}.md`))
    if (names.includes(rest)) found.push(...skillsOf(join(at, rest), await namesIn(join(at, rest))))
    for (const one of names) if (rest.startsWith(`${one}:`)) await search(join(at, one), rest.slice(one.length + 1))
  }
  await search(folder, name)
  return found
}

/** Whether a file's text gives it the name. One whose name can't be read may have any. */
const isNamed = ({ skill: { name } }: File, wanted: string): boolean => name === undefined || (!!name && alike(name, wanted))
/** The name a skill's folder gives it. */
const folderOf = ({ path }: File): string => basename(dirname(path!))
const dashed = (name: string): string => name.replace(/[^\w-]/g, '-')
/** Whether two names are the same but for their case, in which a file and a call can differ where nothing else has the name. */
const alike = (one: string, other: string): boolean => one.toLowerCase() === other.toLowerCase()
/** What a skill below the start folder may be called without the folders it lies in: `a:b` and `b`. */
const endsOf = (name: string): string[] => name.split(':').map((_, n, parts) => parts.slice(n).join(':'))

const RESERVED = /^(?:claudeapi|workflowauthoring|ship|shiplocal|steward|anthropicskills.*)$/ // the three on shipping go by its docs
/** Whether Claude Code may load no skill from a file, or none by the name of its folder (measured): of the folder it keeps for those from
 *  claude.ai, which it knows in any case and with dots after it, and one whose text gives it a name Claude Code keeps, in whatever letters. */
const isReserved = ({ path, skill: { name } }: File): boolean => /^synced[^\w-]*$/.test(basename(dirname(path!)).toUpperCase().toLowerCase()) ||
  name === undefined || RESERVED.test((name ?? '').normalize('NFKC').toUpperCase().toLowerCase().replace(/[^a-z0-9]/g, ''))

/** Whether Claude Code surely loads the file: none over a size or that isn't a regular one, none a link leads to among the system's own, and
 *  no command in a folder `node_modules` (measured). A path that leads nowhere is of a command whose text its plugin's marketplace holds. */
async function isLoaded(path: string, isSkill: boolean): Promise<boolean> {
  const [at, real] = await Promise.all([stat(path).catch(() => null), realpath(path).catch(() => path)])
  return !at || at.isFile() && at.size <= LARGEST && !/^\/(?:dev|proc|sys)\//.test(real) && (isSkill || !/[\\/]node_modules[^\w-]*[\\/]/i.test(path))
}

/** Whether a file keeps its name at all times. No command waits for its `paths` (measured). */
const keeps = async (file: File, isCalled: boolean, isSkill = true): Promise<boolean> =>
  !(isSkill && (file.skill.waits || isReserved(file))) && !(file.skill.typed && isCalled) && isLoaded(file.path!, isSkill)

/** Whether one of `others` leads to the file as well. Claude Code loads each file once, by the first name that leads to it, so with a link a
 *  name can go to whatever else holds it (measured). */
async function isTwice(path: string, others: readonly string[], spend: Spend): Promise<boolean> {
  const ids = await each([path, ...others], spend, at => stat(at, { bigint: true }).then(({ dev, ino }) => `${dev}:${ino}`, () => ''))
  return ids.lastIndexOf(ids[0]!) > 0
}
/** The name a file in a folder of skills or of commands goes by. */
const nameOf = (folder: string, path: string): string => relative(folder, path).split(sep).join('/').replace(/(\/SKILL)?\.md$/i, '').replaceAll('/', ':')

const SYNCED = /^anthropic-skills(?=:|$)/i // starts the names Claude Code gives the skills it keeps from claude.ai, and loads no other file by (measured)
/** The skills it keeps from claude.ai for each account that go by a name, whole as `anthropic-skills:pdf` or as `pdf` alone, as its docs say. */
async function syncedOf({ place }: Hook, name: string, spend: Spend): Promise<File[] | null> {
  const [folder, own] = [join(place.config, 'skills/synced'), name.replace(SYNCED, '').replace(/^:/, '')]
  const paths = await each(await namesIn(folder), spend, account => skillsIn(join(folder, account)))
  if (paths.includes(null)) return null
  const isIt = (file: File): boolean => [folderOf(file), dashed(folderOf(file)), file.skill.name ?? ''].some(one => alike(one, own))
  return (await filesAt(paths.flatMap(found => found ?? []), spend)).filter(isIt)
}

/** The files Claude Code may run for a name, the likeliest first, or why nothing shows them. The first that holds the name runs: a skill in a
 *  folder of it, then a command of it, of the organization's, the person's own and the project's in turn, then Claude Code's own, and then
 *  one below the start folder, of a plugin's, or that only its text gives the name (measured). So the wide search starts only where none of
 *  the first holds it. */
async function filesOf(hook: Hook, found: Look, name: string, isHeld: boolean): Promise<File[] | string> {
  const { host, place, input: { command_source: source, expansion_type: type, tool_input: call } } = hook
  const { settings } = found.machine
  const bundled: File[] = BUNDLED.includes(name) ? [{ path: null, skill: { name, forks: true, waits: false, typed: false, agent: null, model: null, effort: null } }] : []
  if (type === 'mcp_prompt') return []
  if (source === 'bundled' || source === 'builtin') return bundled
  if (truthy(host.env.CLAUDE_CODE_DISABLE_BUNDLED_SKILLS) || wordOf(settings, one => one.disableBundledSkills) === true) bundled.length = 0

  const told = SOURCES.filter(one => one === source)
  // Under the organization's lock no file of the person's or the project's counts, nor any command, and where there may be one, none settles a name.
  const isLocked = told.length || !isHeld ? false : await lockOf(place, settings, 'skills')
  const from = told.length ? told : isLocked ? ['policySettings', 'plugin'] : SOURCES
  const at = (folder: string): string => join(folder, '.claude')
  const own = [...(from.includes('policySettings') ? [at(host.managed)] : []), ...(from.includes('userSettings') ? [place.config] : [])]
  const isProjects = from.includes('projectSettings')
  const [near, added] = isProjects ? [place.up.map(at), place.added.map(at)] : [[], []]
  const mainOf = async (kind: 'skills' | 'commands'): Promise<string[]> => (isProjects ? (await mainFor(place, kind)).map(at) : [])

  const spend = budgetOf(host)
  const pathsIn = async (folder: string, kind: 'skills' | 'commands'): Promise<string[]> => {
    if (kind === 'commands') return commandsIn(join(folder, kind), name, spend)
    return (await namesIn(join(folder, kind))).includes(name) ? [join(folder, kind, name, 'SKILL.md')] : []
  }
  const readIn = async (folders: readonly string[], kind: 'skills' | 'commands'): Promise<File[]> =>
    filesAt((await each(folders, spend, folder => pathsIn(folder, kind))).flat(), spend)
  const everywhere = [host.managed, ...place.up, ...(place.main ? [place.main] : []), ...place.added].map(at)
  /** Whether a file goes by another name too, or may. A command takes none from a skill. */
  const hasOther = async (path: string, isSkill: boolean): Promise<boolean> => {
    const others: string[] = []
    let isLinked = false
    for (const folder of [place.config, ...everywhere]) {
      for (const kind of isSkill ? ['skills'] : ['skills', 'commands']) {
        spend(1)
        const paths = await (kind === 'skills' ? skillsIn(join(folder, kind)) : filesIn(join(folder, kind), () => { isLinked = true }, false, spend))
        if (!paths || isLinked) return true
        others.push(...paths.filter(one => nameOf(join(folder, kind), one) !== name))
      }
    }
    return isTwice(path, others, spend)
  }
  const files: File[] = []
  for (const kind of isLocked ? ['skills'] as const : ['skills', 'commands'] as const) {
    // Which of a project's copies runs hangs on what Claude has read.
    for (const folders of [...own.map(one => [one]), [...near, ...await mainOf(kind)]]) {
      const here = await readIn(folders, kind)
      files.push(...here)
      const isManaged = kind === 'skills' && folders.includes(at(host.managed))
      if (isManaged ? truthy(host.env.CLAUDE_CODE_DISABLE_POLICY_SKILLS) : isLocked === undefined) continue
      for (const file of SYNCED.test(name) ? [] : here) {
        if (await keeps(file, !!call, kind === 'skills') && !(isHeld && await hasOther(file.path!, kind === 'skills'))) return files
      }
    }
  }
  // Claude Code can leave an added folder out.
  files.push(...await readIn(added, 'skills'), ...await readIn(added, 'commands'))
  if (isProjects && place.hasMore) return LONG

  const isBundled = bundled.length > 0 && !told.length
  const sure = [...near, ...await mainOf('skills'), ...own].map(folder => join(folder, 'skills'))
  const below = isHeld && isProjects && !isBundled ? await skillFolders(place.near.at(-1)!, spend) : []
  const others: File[] = []
  for (const folder of new Set([...sure, ...added.map(folder => join(folder, 'skills')), ...below])) {
    const paths = await skillsIn(folder)
    if (!paths) return MANY
    // A skill below the start folder goes by `apps/web:x` where another is called `x`.
    const holder = dirname(dirname(folder)).replaceAll('\\', '/')
    const isLed = (file: File): boolean => alike(folderOf(file), name) ||
      endsOf(name).some(end => alike(folderOf(file), end) && holder.endsWith(`/${name.slice(0, -end.length - 1)}`))
    others.push(...(await filesAt(paths, spend)).filter(file => isNamed(file, name) || (!isBundled && isLed(file))))
  }
  if (isBundled) {
    const given = name === LOOSE ? others.filter(({ path, skill }) => skill.name === name && sure.includes(dirname(dirname(path!)))) : []
    const isGiven = (await Promise.all(given.map(file => keeps(file, true)))).includes(true)
    return [...files, ...others, ...(isGiven ? [] : bundled)]
  }
  const theirs = from.includes('plugin') ? await pluginsOf(hook, await rootsOf(host, place, settings, spend), name, isHeld, spend) : []
  const synced = isHeld && from.includes('userSettings') ? await syncedOf(hook, name, spend) : []
  return !synced ? MANY : typeof theirs === 'string' ? theirs : [...files, ...others, ...theirs, ...synced]
}

/** A file of a plugin's with the name that the place it lies in gives it. `isUnsure` marks one that Claude Code may load by another name, or not. */
type Given = File & { path: string; given: string; isSkill: boolean; isUnsure: boolean }

/** A plugin's skills, null where there are too many to read. A folder with a SKILL.md of its own is one skill, and Claude Code loads none
 *  below it. A marketplace's plugin with no skills besides can be one itself, which goes by the name in its text first (measured). */
async function skillsOf(root: Root, spend: Spend): Promise<Given[] | null> {
  const made: Given[] = []
  const add = (files: readonly File[], isUnsure = false): void => {
    for (const file of files) {
      const text = dirname(file.path!) === root.path ? file.skill.name : null
      made.push({ ...file, path: file.path!, given: text || dashed(folderOf(file)), isSkill: true, isUnsure: isUnsure || text === undefined })
    }
  }
  const parts = partsOf(root, 'skills')
  for (const { path, isUnsure } of parts) {
    const paths = await skillsIn(path)
    if (!paths) return null
    const files = await filesAt(paths, spend)
    const isTop = files[0]?.path === paths[0]
    // In a folder of skills a plugin's own SKILL.md is a skill apart from it.
    if (isTop && await isLoadedIn(root, files[0]!.path!, true)) add([files[0]!], isUnsure || (path === root.path && root.rank > 0))
    else add(isTop ? files.slice(1) : files, isUnsure || (path === root.path && root.rank > 0))
  }
  if (!root.rank && parts.length === 1 && !await stat(parts[0]!.path).catch(() => null)) add(await filesAt([join(root.path, 'SKILL.md')], spend))
  return made
}

const isLoadedIn = async (root: Root, path: string, isSkill: boolean): Promise<boolean> => await isLoaded(path, isSkill) && await isInside(root.path, path)
const isHead = (path: string): boolean => /^skill\.md$/i.test(basename(path))
/** A plugin's commands, null where there are too many to read. A SKILL.md hides all others in its folder, however deep, and one that its
 *  manifest or its marketplace describes goes by the name there, with the model there over the one its text names (measured). */
async function commandsOf(root: Root, spend: Spend): Promise<Given[] | null> {
  const made: Given[] = []
  for (const { path: top, name: given, text, model } of partsOf(root, 'commands')) {
    if (given !== undefined) {
      const files = text !== undefined ? [{ skill: skillIn(text) }] : top.endsWith('.md') ? await filesAt([top], spend) : []
      const over = model === undefined ? {} : { model: typeof model === 'string' ? model : undefined }
      made.push(...files.map(({ skill }) => ({ path: top, skill: { ...skill, ...over }, given, isSkill: false, isUnsure: false })))
      continue
    }
    let isUnsure = false
    const paths = await filesIn(top, () => { isUnsure = true }, false, spend, name => name.endsWith('.md') || isHead(name))
    if (!paths) return null
    const isFile = paths[0] === top
    const heads = new Set<string>()
    if (!isFile) for (const path of paths) if (isHead(path) && await isLoadedIn(root, path, false)) heads.add(dirname(path))
    const isHidden = (path: string): boolean => {
      for (let at = isHead(path) ? dirname(dirname(path)) : dirname(path); at.length >= top.length; at = dirname(at)) if (heads.has(at)) return true
      return false
    }
    const calledAt = (path: string): string => (isFile ? basename(top, '.md') : isHead(path) && dirname(path) === top ? basename(top) : nameOf(top, path))
    for (const { path, skill } of await filesAt(isFile ? paths : paths.filter(path => !isHidden(path)), spend)) {
      made.push({ path: path!, skill, given: calledAt(path!), isSkill: false, isUnsure })
    }
  }
  return made
}

/** Whether a plugin has a workflow of that name, which its script gives it. No limit holds one here. */
async function isWorkflow(roots: readonly Root[], name: string, spend: Spend): Promise<boolean> {
  const listed = roots.flatMap(root => partsOf(root, 'workflows'))
  const files = await Promise.all(listed.map(async ({ path }) =>
    (path.endsWith('.js') ? [path] : (await namesIn(path)).slice(0, SKILLS).map(one => join(path, one)))))
  return (await each(files.flat(), spend, path => headOf(path))).some(text => text?.includes(name))
}

/** The files a plugin may run for a name: `lab:go`, or `go` alone where a file's text gives it that name. Such a text can hold the plugin's
 *  name too. In each folder that may be the plugin's, a file that surely goes by the name for where it lies ends the search (measured). */
async function pluginsOf({ input }: Hook, all: readonly Root[], name: string, isHeld: boolean, spend: Spend): Promise<File[] | string> {
  const [plugin, ...rest] = name.split(':')
  const roots = all.filter(root => (rest.length ? root.name === plugin : root.isOn))
  const isCalled = ({ skill: { name: text } }: File): boolean => text === undefined || text === name || (rest.length > 0 && text === rest.join(':'))
  const files: File[] = []
  for (const root of roots) {
    const [skills, commands] = [await skillsOf(root, spend), await commandsOf(root, spend)]
    if (!skills || !commands) return MANY
    const own = [...skills, ...commands].map(file => ({ ...file, plugin: root.path }))
    const given = own.filter(file => rest.length > 0 && file.given === rest.join(':'))
    const others = own.filter(file => !given.includes(file)).map(({ path }) => path)
    const holds = async ({ path, skill: { waits, typed }, isSkill, isUnsure }: Given): Promise<boolean> =>
      !isUnsure && !(isSkill && waits) && !(typed && input.tool_input) && await isLoadedIn(root, path, isSkill) && !(isHeld && await isTwice(path, others, spend))
    files.push(...given)
    if (!(await Promise.all(given.map(holds))).includes(true)) files.push(...own.filter(file => !given.includes(file) && isCalled(file)))
  }
  const isShown = files.length || !rest.length || !roots.length || !isHeld || await isWorkflow(roots, rest.at(-1)!, spend)
  return isShown ? files : "no file of this plugin's shows what this skill does"
}

const HOW = `max_tier or min_tier in ${OPTIONS}`
export const PLAIN = /^[\w@.:/-]{1,100}$/ // a repository names its folders, and one with blanks could read as a sentence of the router's

/** What the agent of a skill may end on that starts by `name`, null for its conversation's model and undefined where nothing tells: each family with the setting
 *  that takes it there, and null where nothing tells that either. An alias in a skill's file doesn't take the conversation's version of its family, as one in an
 *  agent's does (measured on 2.1.358). */
function mayRunOn(setup: Setup, name: string | null | undefined): [family: string | null, by: string, to?: string][] {
  const ends = name === undefined ? new Map() : new Map([true, false].flatMap(isNamed => [...setup.mayRun(name, isNamed)]))
  return !ends.size || (setup.own() === null && ends.size === setup.reg.names.length) ? [[null, '']] : [...ends].map(([family, { by, to }]) => [family, by, to])
}

/** Why the agent a skill starts can't run, or null where it runs inside the limits. With `model: inherit` it runs on the conversation's
 *  model as a fork does, whatever the agent's file or a forced variable names (sub-agents.md, Run every subagent on one model). */
async function outside(hook: Hook, found: Look, file: File, starts = 'starts', where = ''): Promise<string | null> {
  const { path, skill: { agent, model }, plugin = null } = file
  const { setup } = found
  const { reg, input: { options: { cap, floor } } } = setup
  const isParents = model?.toLowerCase() === 'inherit'
  // `agent: fork` names no agent that a skill can start, and Claude Code runs its general one for it (measured).
  const type = isParents ? 'fork' : agent && await found.define(agent, plugin) ? agent : 'general-purpose'
  const toolInput = { subagent_type: type, prompt: '', description: '', ...(model && !isParents ? { model } : {}) }
  const definition = isParents ? null : await found.define(type, plugin)
  const call: Call = { agent: type, toolInput, definition, kind: 'subagent', ...aroundOf(hook, found), last: null }
  const { answer, facts } = routeCall(setup, call)
  const by = isParents ? SESSION : surelyDecided(reg, { ...facts, closed: new Set(), blocked: new Set(), opened: new Map() }, setup.settings(), model ?? null)?.name
  const name = by === SESSION ? null : by
  const ends = mayRunOn(setup, name)
  const under = path && relative(hook.place.near.at(-1)!, path)
  const shown = (under?.startsWith('..') ? path : under)?.replaceAll(sep, '/') ?? null // which Windows, its shells and Claude's tools all take
  const named = shown !== null && PLAIN.test(shown) ? `\`${shown}\`` : "the skill's file"
  const says = `Model Router: this skill${where} ${starts} an agent of its own on`
  const canRun = setup.inside().some(name => mayRunOn(setup, name).every(([end]) => end && !bounds(reg, setup.input.options, end)))
  const change = !canRun ? `Change ${HOW} to run it.` : shown === null ? `Another model for this conversation lets it, or ${HOW}.`
    // A line this reader can't take stays one, whatever model it names.
    : model === undefined || (!isParents && agent === undefined) ? `To run it, write \`context: fork\` and \`model: ...\` in ${named} each on a line of its own, with no quotes, or change ${HOW}.`
      : `${model ? 'Another' : 'A'} \`model\` in ${named} lets it, or ${HOW}.`
  const isHidden = model === undefined || (!isParents && (agent === undefined || (!model && blind(definition))))
  if (isHidden || ends.some(([one]) => one === null)) {
    const isEarly = !isHidden && !setup.input.sessionModel
    return `${says} a model that can't be told${isEarly ? ' before Claude has answered here once' : ''}, so nothing shows it stays inside your `
      + `max_tier and min_tier, and it can't run${isEarly ? ' yet. Ask Claude for it in words, or send another prompt first' : ''}.${isEarly && shown === null ? '' : ` ${change}`}`
      + (isHidden || !setup.input.sessionModel || setup.own() !== null ? '' : ` So may session_family in ${OWN_FILE}, set to the family of this conversation's model.`)
  }
  const [past, below] = [ends.find(([one]) => cap && reg.stronger(one, cap)), ends.find(([one]) => floor && reg.stronger(floor, one))]
  if (past || below) {
    const [one, from, to] = (past ?? below)!
    const limit = past ? `max_tier you set (${cap})` : `min_tier you set (${floor})`
    const own = placed(reg, name ?? null) ?? setup.renamed() ?? facts.parent
    if (to !== undefined) {
      return `Model Router: ${byTheirs(facts, from)} runs ${own} on ${unrankedText(reg, to)}, so nothing shows that the agent this skill starts stays inside the ${limit}, and it can't run. ${change}`
        // Nor does that help where the family the name stands for is itself outside the limits.
        + (plainly(reg, to) || bounds(reg, setup.input.options, own) ? '' : ` So does ${from === MAPS ? `that entry in ${from}` : `${from} set to that name`} in your own settings.json, if the name stands for ${own}.`)
    }
    // Nothing here knows the version that an alias runs, and an entry of modelOverrides moves the one it names. The ID in place of the alias makes that sure.
    const id = !from && name && reg.has(bare(name)) ? setup.lists.idsOf(one!).map(([key]) => key).find(key => PLAIN.test(key) && mayRunOn(setup, key).every(([end]) => end && !bounds(reg, setup.input.options, end))) : undefined
    if (id && shown !== null) {
      return `Model Router: this skill${where} may start an agent of its own on ${one}, ${past ? 'above' : 'below'} the ${limit}. ${MAPS} moves only the versions it names, and nothing shows which one `
        + `\`${bare(name)}\` runs here. So it can't run. \`model: ${id}\` in ${named} lets it, or ${HOW}.`
    }
    const on = !name || placed(reg, name) || setup.placed(name) ? one : `${unrankedText(reg, name)}, counted as ${one}`
    // The same list opens the model as the person's own, where Claude Code may not load the project's. A variable or an override does the same in either's settings.
    const isTheirs = from === LIST && facts.whose.has(from) && !!own && setup.lists.opensAlias(own)
    return `${says} ${on}${facts.whose.has(from) ? ` by ${byTheirs(facts, from)}` : ''}, ${past ? 'above' : 'below'} the ${limit}, so it can't run. ${change}`
      + (isTheirs ? ` So does the same ${from} in your own settings.json, where that is what you want.` : '')
  }
  if (!answer?.deny && definition?.isMaybe) return outside(hook, found, { ...file, skill: { ...file.skill, agent: null } }, starts, ", where Claude Code hasn't loaded its agent,")
  return answer?.deny ?? null
}

/** Another model than the one on record that a conversation may be on as the person types a skill, which names none. */
function mayBeOn({ model, input }: Hook, { setup: { reg, input: { sessionModel } }, session: { other } }: Look): string | null {
  if (model || !sessionModel) return null
  if (other !== OPUSPLAN) return other
  return input.permission_mode === 'plan' ? inPlanMode(reg.family(sessionModel)) : null
}

/** What a skill's start brings: a refusal, for one that forks that its agent comes next, and for one that runs in the conversation the effort it sets for the
 *  turn, null for one that may set another than the levels, or whose file nothing shows. */
export async function startsSkill(hook: Hook, name: string): Promise<string | null> {
  const found = await look(hook, true)
  const { mode, cap, floor } = found.world.options
  if (mode !== 'auto') return null
  const isHeld = !!cap || !!floor
  const other = mayBeOn(hook, found)
  const files = await filesOf(hook, found, name, isHeld).catch((error: unknown) => {
    if (error instanceof Spent) return LONG
    throw error
  })
  if (isHeld) {
    if (typeof files === 'string') return `Model Router: ${files}, so nothing shows whether this one stays inside your max_tier and min_tier, and it can't run. ${files === LONG ? 'Try once more. If it goes on, change' : 'Change'} ${HOW} to run it.`
    for (const file of files) {
      if (!file.skill.forks) continue
      const refused = await outside(hook, found, file) ?? (other ? await outside(hook, { ...found, setup: under(found.setup, other) }, file, 'may start') : null)
      if (refused) return refused
    }
  }
  const skills = typeof files === 'string' ? [] : files.map(({ skill }) => skill)
  if (skills.some(({ forks }) => forks)) await hook.store.edit(was => ({ ...was, forks: true }))
  const [first] = skills
  const isPlain = skills.length > 0 && skills.every(({ forks, effort }) => forks || effort === null)
  const prompt = hook.input.prompt_id
  const effort = first && !first.forks && isEffort(first.effort) ? first.effort : null
  if (!isPlain && !hook.agentId && typeof prompt === 'string') await hook.store.edit(was => ({ ...was, turn: { prompt, effort } }))
  return null
}
