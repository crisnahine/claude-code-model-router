// A skill or a command that starts an agent of its own (`context: fork`): no Agent call carries its model, so under a limit it runs only
// where that is known to be inside. Each place Claude Code loads one from was measured on 2.1.357, which runs the hook for a name it
// knows and for no other: a name no file here has is one of its own, or of a folder or plugin the session was started with.
import { readdir, realpath, stat } from 'node:fs/promises'
import { basename, dirname, join, relative } from 'node:path'
import { skillIn } from '../hooks/core/agents'
import type { Skill } from '../hooks/core/agents'
import { routeCall } from '../hooks/core/call'
import { blind, movedKey, placed, ranOn, surelyDecided } from '../hooks/core/claude'
import { isEffort } from '../hooks/core/levels'
import { OPTIONS } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import { filesIn, headOf, pluginFiles, rootsOf } from './agents'
import type { Part, Root } from './agents'
import { budget, each, Spent } from './budget'
import type { Spend } from './budget'
import { isMissing, textOf } from './machine'
import { aroundOf, look } from './scene'
import type { Hook, Look } from './scene'

const SKILLS = 2_000 // the most skills read in one folder
const MANY = "a folder of skills or commands here can't be read, or holds too many of them"
const FOLDERS = 20_000 // the most of a project's folders searched for skills below the start folder
const LARGEST = 1_000_000 // bytes in the largest file Claude Code loads (measured)
const LAST = ['node_modules', '.git'] // searched after all others: Claude Code loads skills from both, from the first where Git doesn't ignore it

/** Claude Code's own skills that fork, on the conversation's model (each of its skills was started on 2.1.357). */
const BUNDLED = ['code-review', 'review']
const LOOSE = 'review' // of these the one that also gives way to a skill whose text alone gives it the name (measured)
const LOCK = 'strictPluginOnlyCustomization'
/** Where Claude Code says a typed command comes from (`command_source`), but for its own. */
const SOURCES = ['policySettings', 'userSettings', 'projectSettings', 'plugin']

type File = { path: string | null; skill: Skill } // no path for one of Claude Code's own

const filesAt = async (paths: readonly string[], spend: Spend): Promise<File[]> => (await each(paths, spend, async path => {
  const text = await headOf(path)
  spend(0)
  return text === null ? [] : [{ path, skill: skillIn(text) }]
})).flat()

/** Every `.claude/skills` in the project, the start folder's own among them. */
async function skillFolders(top: string, spend: Spend): Promise<string[]> {
  const found: string[] = []
  const last: string[] = []
  let left = FOLDERS
  for (let level = [top]; level.length && left > 0;) {
    const now = level.slice(0, left)
    left -= now.length
    const listed = await each(now, spend, folder => readdir(folder, { withFileTypes: true }).then(entries => entries.filter(one => one.isDirectory() || one.name === '.claude')
      .map(one => join(folder, one.name)), () => []))
    level = []
    for (const path of listed.flat()) {
      const name = basename(path)
      if (name === '.claude') found.push(join(path, 'skills'))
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

/** A command that a plugin's manifest or marketplace describes, its model there over the one its text names. */
async function described({ path, text, model }: Part, spend: Spend): Promise<File[]> {
  const files = text === undefined ? await filesAt([path], spend) : [{ path, skill: skillIn(text) }]
  return files.map(file => (model === undefined ? file : { ...file, skill: { ...file.skill, model: typeof model === 'string' ? model : undefined } }))
}

/** Whether a file's text gives it the name. One whose name can't be read may have any. */
const isNamed = ({ skill: { name } }: File, wanted: string): boolean => name === undefined || (!!name && alike(name, wanted))
/** The names a skill's folder gives it. Claude Code spells a plugin's with dashes. */
const foldersOf = ({ path }: File): string[] => [basename(dirname(path!)), basename(dirname(path!)).replace(/[^\w-]/g, '-')]
/** Whether two names are the same but for their case, in which a file and a call can differ where nothing else has the name. */
const alike = (one: string, other: string): boolean => one.toLowerCase() === other.toLowerCase()
/** The ends of a name that the last folder or the text of a plugin's file can give: `a:b` and `b`. */
const endsOf = (name: string): string[] => name.split(':').map((_, n, parts) => parts.slice(n).join(':'))

/** Whether a plugin has a workflow of that name, which its script gives it. No limit holds one here. */
async function isWorkflow(roots: readonly Root[], name: string, spend: Spend): Promise<boolean> {
  const listed = (await Promise.all(roots.map(root => pluginFiles(root, 'workflows')))).flat()
  const files = await Promise.all(listed.map(({ path }) => (path.endsWith('.js') ? [path] : readdir(path).then(names => names.slice(0, SKILLS).map(one => join(path, one)), () => []))))
  return (await each(files.flat(), spend, headOf)).some(text => text?.includes(name))
}

/** Whether the organization may lock skills to plugins and its own, which leaves out each of the person's and the project's, and all commands. */
async function isLocked({ place }: Hook, { machine: { settings: { policy } } }: Look): Promise<boolean> {
  const sent = await textOf(join(place.config, 'remote-settings.json')).catch(() => LOCK)
  const lock = (policy as Dict | undefined)?.[LOCK]
  return !policy || lock === true || /skills/.test(JSON.stringify(lock ?? '')) || !!sent?.includes(LOCK)
}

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
const nameOf = (folder: string, path: string): string => relative(folder, path).replaceAll('\\', '/').replace(/(\/SKILL)?\.md$/i, '').replaceAll('/', ':')

const SYNCED = /^anthropic-skills(?=:|$)/i // starts the names Claude Code gives the skills it keeps from claude.ai, and loads no other file by (measured)
/** The skills it keeps from claude.ai for each account that go by a name, whole as `anthropic-skills:pdf` or as `pdf` alone, as its docs say. */
async function syncedOf({ place }: Hook, name: string, spend: Spend): Promise<File[] | null> {
  const [folder, own] = [join(place.config, 'skills/synced'), name.replace(SYNCED, '').replace(/^:/, '')]
  const paths = await each(await namesIn(folder), spend, account => skillsIn(join(folder, account)))
  if (paths.includes(null)) return null
  return (await filesAt(paths.flatMap(found => found ?? []), spend)).filter(file => [...foldersOf(file), file.skill.name ?? ''].some(one => alike(one, own)))
}

/** The files Claude Code may run for a name, the likeliest first, or why nothing shows them. The first that holds the name runs: a skill in a
 *  folder of it, then a command of it, of the organization's, the person's own and the project's in turn, then Claude Code's own, and then
 *  one below the start folder, of a plugin's, or that only its text gives the name (measured). So the wide search starts only where none of
 *  the first holds it. */
async function filesOf(hook: Hook, found: Look, name: string, isHeld: boolean): Promise<File[] | string> {
  const { host, place, input: { command_source: source, expansion_type: type, tool_input: call } } = hook
  const bundled: File[] = BUNDLED.includes(name) ? [{ path: null, skill: { name, forks: true, waits: false, typed: false, agent: null, model: null, effort: null } }] : []
  if (type === 'mcp_prompt') return []
  if (source === 'bundled' || source === 'builtin') return bundled

  const told = SOURCES.filter(one => one === source)
  const isShut = !told.length && isHeld && await isLocked(hook, found)
  const from = told.length ? told : isShut ? ['policySettings', 'plugin'] : SOURCES
  const at = (folder: string): string => join(folder, '.claude')
  const own = [...(from.includes('policySettings') ? [at(host.managed)] : []), ...(from.includes('userSettings') ? [place.config] : [])]
  const isProjects = from.includes('projectSettings')
  const [near, added] = isProjects ? [place.up.map(at), place.added.map(at)] : [[], []]
  // A linked worktree takes what it has no folder of from the main copy.
  const mainOf = async (kind: string): Promise<string[]> => (isProjects && place.main && !await stat(join(at(place.near.at(-1)!), kind)).catch(() => null) ? [at(place.main)] : [])

  const spend = budget()
  const readIn = async (folders: readonly string[], kind: 'skills' | 'commands'): Promise<File[]> => filesAt((await each(folders, spend, async (folder): Promise<string[]> => {
    if (kind === 'commands') return commandsIn(join(folder, kind), name, spend)
    return (await namesIn(join(folder, kind))).includes(name) ? [join(folder, kind, name, 'SKILL.md')] : []
  })).flat(), spend)
  const everywhere = [host.managed, ...place.up, ...(place.main ? [place.main] : []), ...place.added].map(at)
  /** Whether a file goes by another name too, or may. A command takes none from a skill. */
  const hasOther = async (path: string, isSkill: boolean): Promise<boolean> => {
    const others: string[] = []
    let isLinked = false
    for (const folder of [place.config, ...everywhere]) {
      for (const kind of isSkill ? ['skills'] : ['skills', 'commands']) {
        spend(1)
        const paths = await (kind === 'skills' ? skillsIn(join(folder, kind)) : filesIn(join(folder, kind), () => { isLinked = true }))
        if (!paths || isLinked) return true
        others.push(...paths.filter(one => nameOf(join(folder, kind), one) !== name))
      }
    }
    return isTwice(path, others, spend)
  }
  const files: File[] = []
  for (const kind of isShut ? ['skills'] as const : ['skills', 'commands'] as const) {
    // Which of a project's copies runs hangs on what Claude has read.
    for (const folders of [...own.map(one => [one]), [...near, ...await mainOf(kind)]]) {
      const here = await readIn(folders, kind)
      files.push(...here)
      for (const file of here) if (!SYNCED.test(name) && await keeps(file, !!call, kind === 'skills') && !(isHeld && await hasOther(file.path!, kind === 'skills'))) return files
    }
  }
  // Claude Code can leave an added folder out.
  files.push(...await readIn(added, 'skills'), ...await readIn(added, 'commands'))

  const isBundled = bundled.length > 0 && !told.length
  const sure = [...near, ...await mainOf('skills'), ...own].map(folder => join(folder, 'skills'))
  const below = isHeld && isProjects && !isBundled ? await skillFolders(place.near.at(-1)!, spend) : []
  const others: File[] = []
  for (const folder of new Set([...sure, ...added.map(folder => join(folder, 'skills')), ...below])) {
    const paths = await skillsIn(folder)
    if (!paths) return MANY
    // A skill below the start folder goes by `apps/web:x` where another is called `x`.
    const holder = dirname(dirname(folder)).replaceAll('\\', '/')
    const isLed = (file: File): boolean => foldersOf(file).some(own => alike(own, name) || endsOf(name).some(end => alike(own, end) && holder.endsWith(`/${name.slice(0, -end.length - 1)}`)))
    others.push(...(await filesAt(paths, spend)).filter(file => isNamed(file, name) || (!isBundled && isLed(file))))
  }
  if (isBundled) {
    const given = name === LOOSE ? others.filter(({ path, skill }) => skill.name === name && sure.includes(dirname(dirname(path!)))) : []
    const isGiven = (await Promise.all(given.map(file => keeps(file, true)))).includes(true)
    return [...files, ...others, ...(isGiven ? [] : bundled)]
  }
  const theirs = from.includes('plugin') ? await pluginsOf(hook, name, isHeld, spend) : []
  const synced = isHeld && from.includes('userSettings') ? await syncedOf(hook, name, spend) : []
  return !synced ? MANY : typeof theirs === 'string' ? theirs : [...files, ...others, ...theirs, ...synced]
}

/** The files a plugin may run for a name: `lab:go`, or `go` alone where a file's text gives it that name. */
async function pluginsOf({ host, place }: Hook, name: string, isHeld: boolean, spend: Spend): Promise<File[] | string> {
  const [plugin, ...rest] = name.split(':')
  const full = rest.join(':') || name
  const ends = endsOf(full)
  const named = rest.length ? await rootsOf(host, place, plugin!, spend) : []
  const roots = named.length ? named : await rootsOf(host, place, null, spend)
  const partsOf = async (kind: 'skills' | 'commands'): Promise<Part[]> => (await each(roots, spend, root => pluginFiles(root, kind))).flat()
  const skills = await filesAt(roots.map(({ path }) => join(path, 'SKILL.md')), spend)
  const alone = skills.length
  for (const { path } of await partsOf('skills')) {
    const paths = await skillsIn(path)
    if (!paths) return MANY
    skills.push(...await filesAt(paths, spend))
  }
  const [listed, plain] = [await partsOf('commands'), []] as [Part[], File[]]
  const paths = listed.filter(part => !part.name).map(({ path }) => path)
  let isLinked = false
  for (const path of paths) {
    const all = await filesIn(path, () => { isLinked = true })
    if (!all) return MANY
    plain.push(...await filesAt(all, spend))
  }
  // A command goes by the name in its manifest too, which another name in its marketplace doesn't lead to.
  const isOurs = (part: Part): boolean => ends.includes(part.name!)
  const mapped = (await each(listed.filter(part => part.name && isOurs(part)), spend, part => described(part, spend))).flat()
  const commands = rest.length ? await filesAt((await each(paths, spend, path => commandsIn(path, full, spend))).flat(), spend) : []
  const inFolder = rest.length ? skills.filter(file => foldersOf(file).includes(full)) : []
  const files = [...commands, ...mapped, ...inFolder]
  const own = [...commands, ...inFolder].map(({ path }) => path)
  const others = [...[...skills, ...plain].map(({ path }) => path!).filter(path => !own.includes(path)),
    ...listed.filter(part => part.name && part.text === undefined && !isOurs(part)).map(({ path }) => path)]
  let isHolder = false
  for (const file of files) isHolder ||= !file.skill.waits && !file.skill.typed && !isLinked && await isLoaded(file.path!, inFolder.includes(file)) && !(isHeld && await isTwice(file.path!, others, spend))
  const isLike = (file: File): boolean => ends.some(end => isNamed(file, end) || (rest.length > 0 && foldersOf(file).some(own => alike(own, end))))
  if (!isHolder) files.push(...skills.filter(isLike), ...plain.filter(file => ends.some(end => isNamed(file, end))))
  if (files.length || !named.length) return files
  // A plugin can be one skill, which goes by the name of a folder that Claude Code made. Any other name of it that leads to no file hides one.
  return alone || !isHeld || await isWorkflow(named, rest.at(-1)!, spend) ? skills.slice(0, alone) : "no file of this plugin's shows what this skill does"
}

const HOW = `max_tier or min_tier in ${OPTIONS}`
const PLAIN = /^[\w@.:/\\-]{1,100}$/ // a repository names its folders, and one with blanks could read as a sentence of the router's

/** Why the agent a skill starts can't run, or null where it runs inside the limits. With `model: inherit` it runs on the conversation's
 *  model as a fork does, whatever the agent's file or a forced variable names (sub-agents.md, Run every subagent on one model). */
async function outside(hook: Hook, found: Look, name: string, { path, skill: { agent, model } }: File): Promise<string | null> {
  const { setup } = found
  const { reg, input: { options: { cap, floor } } } = setup
  const isParents = model?.toLowerCase() === 'inherit'
  // `agent: fork` names no agent that a skill can start, and Claude Code runs its general one for it (measured).
  const type = isParents ? 'fork' : agent && await found.define(agent, name) ? agent : 'general-purpose'
  const toolInput = { subagent_type: type, prompt: '', description: '', ...(model && !isParents ? { model } : {}) }
  const definition = isParents ? null : await found.define(type, name)
  const { answer, decision, facts } = routeCall(setup, { agent: type, toolInput, definition, kind: 'subagent', ...aroundOf(hook, found), last: null })
  const ran = isParents ? facts.parent : decision.was
  const under = path && relative(hook.place.near.at(-1)!, path)
  const file = under?.startsWith('..') ? path : under
  const named = file !== null && PLAIN.test(file) ? `\`${file}\`` : "the skill's file"
  const change = file === null ? `Another model for this conversation lets it, or ${HOW}.`
    // A line this reader can't take stays one, whatever model it names.
    : model === undefined || (!isParents && agent === undefined) ? `To run it, write \`context: fork\` and \`model: ...\` in ${named} each on a line of its own, with no quotes, or change ${HOW}.`
      : `Another \`model\` in ${named} lets it, or ${HOW}.`
  const isHidden = model === undefined || (!isParents && (agent === undefined || (!model && blind(definition))))
  if (isHidden || !reg.has(ran)) {
    const isEarly = !isHidden && !setup.input.sessionModel
    return `Model Router: this skill starts an agent of its own on a model that can't be told${isEarly ? ' before Claude has answered here once' : ''}, so nothing shows it stays inside your `
      + `max_tier and min_tier, and it can't run${isEarly ? ' yet. Ask Claude for it in words, or send another prompt first' : ''}.${isEarly && file === null ? '' : ` ${change}`}`
  }
  const [isPast, isBelow] = [!!cap && reg.stronger(ran, cap), !!floor && reg.stronger(floor, ran)]
  const asked = isParents || setup.settings().force ? null : surelyDecided(reg, facts, setup.settings(), model)?.name
  const key = movedKey(reg, asked)
  if ((isPast || isBelow) && facts.unranked.has(key)) {
    const [own, by] = [placed(reg, asked), facts.movedBy.get(key)]
    const entry = by === 'modelOverrides' ? 'that entry in modelOverrides' : `${by} set to that name`
    return `Model Router: ${by} in this folder's settings runs ${own} on ${ranOn(facts, key)}, so nothing shows that the agent this skill starts stays inside `
      + `the ${isPast ? `max_tier you set (${cap})` : `min_tier you set (${floor})`}, and it can't run. Another \`model\` in ${named} lets it. So does ${entry} in your own settings.json, if the name stands for ${own}.`
  }
  if (isPast) return `Model Router: this skill starts an agent of its own on ${ran}, above the max_tier you set (${cap}), so it can't run. ${change}`
  if (isBelow) return `Model Router: this skill starts an agent of its own on ${ran}, below the min_tier you set (${floor}), so it can't run. ${change}`
  return answer?.deny ?? null
}

/** What a skill's start brings: a refusal, and for one that runs in the conversation the effort it sets for the turn. */
export async function startsSkill(hook: Hook, name: string): Promise<string | null> {
  const found = await look(hook, true)
  const { mode, cap, floor } = found.world.options
  if (mode !== 'auto') return null
  const isHeld = !!cap || !!floor
  const files = await filesOf(hook, found, name, isHeld).catch((error: unknown) => {
    if (error instanceof Spent) return 'there are too many folders and files here to look through in time'
    throw error
  })
  if (isHeld) {
    if (typeof files === 'string') return `Model Router: ${files}, so nothing shows whether this one stays inside your max_tier and min_tier, and it can't run. Change ${HOW} to run it.`
    for (const file of files) {
      const refused = file.skill.forks ? await outside(hook, found, name, file) : null
      if (refused) return refused
    }
  }
  const { forks, effort } = (typeof files === 'string' ? undefined : files[0]?.skill) ?? {}
  const prompt = hook.input.prompt_id
  if (!forks && isEffort(effort) && !hook.agentId && typeof prompt === 'string') await hook.store.edit(was => ({ ...was, turn: { prompt, effort } }))
  return null
}
