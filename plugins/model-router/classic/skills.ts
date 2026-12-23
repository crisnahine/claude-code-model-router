// A skill or a command that starts an agent of its own (`context: fork`): no Agent call carries its model, so under a limit it runs only
// where that is known to be inside. Each place Claude Code loads one from was measured on 2.1.357, which runs the hook for a name it
// knows and for no other: a name no file here has is one of its own, or of a folder or plugin the session was started with.
import { readdir } from 'node:fs/promises'
import { basename, dirname, join, relative } from 'node:path'
import { skillIn } from '../hooks/core/agents'
import type { Skill } from '../hooks/core/agents'
import { routeCall } from '../hooks/core/call'
import { blind } from '../hooks/core/claude'
import { isEffort } from '../hooks/core/levels'
import { headOf, pluginFiles, rootsOf } from './agents'
import { isMissing } from './machine'
import type { Host, Place } from './machine'
import { aroundOf, look } from './scene'
import type { Hook, Look } from './scene'

const SKILLS = 2_000 // the most skills read in one folder
const FOLDERS = 20_000 // the most of a project's folders searched for skills below the start folder
const DEPENDENCIES = 'node_modules' // searched after all others: Claude Code loads skills from it where Git doesn't ignore it

type File = { path: string; skill: Skill }

async function filesAt(paths: readonly string[]): Promise<File[]> {
  const texts = await Promise.all(paths.map(async path => ({ path, text: await headOf(path) })))
  return texts.flatMap(({ path, text }) => (text === null ? [] : [{ path, skill: skillIn(text) }]))
}

/** Every `.claude/skills` in the project, the start folder's own among them. */
async function skillFolders(top: string): Promise<string[]> {
  const found: string[] = []
  const last: string[] = []
  let left = FOLDERS
  for (let level = [top]; level.length && left > 0;) {
    const now = level.slice(0, left)
    left -= now.length
    const listed = await Promise.all(now.map(folder => readdir(folder, { withFileTypes: true }).then(entries => entries.filter(one => one.isDirectory() || one.name === '.claude')
      .map(one => join(folder, one.name)), () => [])))
    level = []
    for (const path of listed.flat()) {
      const name = basename(path)
      if (name === '.claude') found.push(join(path, 'skills'))
      else if (name !== '.git') (name === DEPENDENCIES ? last : level).push(path)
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

/** The command file a name's parts lead to in a folder of commands. */
const commandIn = (folder: string, parts: readonly string[]): string[] =>
  (/\.md$/i.test(folder) ? (basename(folder).slice(0, -3) === parts.at(-1) ? [folder] : []) : parts.some(part => /[\\/]|^\.\.?$/.test(part)) ? [] : [`${join(folder, ...parts)}.md`])

/** Whether a skill answers to one of the names: by its folder or by its own name. One that can't be read may, where its file holds the name
 *  or hides text. */
const answers = ({ path, skill: { name } }: File, names: readonly string[]): boolean =>
  name === undefined || names.some(one => [basename(dirname(path)), name].some(own => own?.toLowerCase() === one.toLowerCase()))

/** The files Claude Code may run for a name, the likeliest first, or null where a folder of skills can't be read whole. A skill of the
 *  organization's or the person's own runs over a project's and over any command, unless it yields the name. A project's copies all
 *  count: which one holds the name hangs on what Claude has read. Those below the start folder are looked for where `isWide`. */
async function filesOf({ host, place }: Hook, name: string, isWide: boolean): Promise<File[] | null> {
  const parts = name.split(':')
  const names = [name, parts.at(-1)!]
  const own = [join(host.managed, '.claude'), place.config]
  const settled = /[\\/:]|^\.\.?$/.test(name) ? [] : await filesAt(own.map(folder => join(folder, 'skills', name, 'SKILL.md')))
  if (settled[0] && !settled[0].skill.yields) return settled.slice(0, 1)

  const starts = [...place.near, ...(place.main ? [place.main] : []), ...place.added].map(folder => join(folder, '.claude'))
  const named = parts.length > 1 ? await rootsOf(host, place, parts[0]!) : []
  const roots = named.length ? named : await rootsOf(host, place, null)
  const [below, pluginSkills, pluginCommands] = await Promise.all([isWide ? skillFolders(place.near.at(-1)!) : [],
    Promise.all(roots.map(root => pluginFiles(root, 'skills'))), Promise.all(roots.map(root => pluginFiles(root, 'commands')))])
  const folders = [...new Set([...starts.map(folder => join(folder, 'skills')), ...below, ...own.map(folder => join(folder, 'skills')), ...pluginSkills.flat().map(({ path }) => path)])]
  const listed = await Promise.all(folders.map(skillsIn))
  if (listed.includes(null)) return null
  const commands = [...[...own, ...starts].flatMap(folder => commandIn(join(folder, 'commands'), parts)),
    ...pluginCommands.flat().flatMap(({ path, name: own }) => (own === parts.at(-1) ? [path] : commandIn(path, named.length ? parts.slice(1) : parts)))]
  const [skills, typed] = await Promise.all([filesAt((listed as string[][]).flat()), filesAt(commands)])
  return [...skills.filter(file => answers(file, names)), ...typed]
}

const HOW = 'max_tier or min_tier in /config'

/** Why the agent a skill starts can't run, or null where it runs inside the limits. With `model: inherit` it runs on the conversation's
 *  model as a fork does, whatever the agent's file or a forced variable names (sub-agents.md, Run every subagent on one model). */
async function outside(hook: Hook, found: Look, { path, skill: { agent, model } }: File): Promise<string | null> {
  const { setup } = found
  const { reg, input: { options: { cap, floor } } } = setup
  const isParents = model?.toLowerCase() === 'inherit'
  const type = isParents ? 'fork' : agent ?? 'general-purpose'
  const toolInput = { subagent_type: type, prompt: '', description: '', ...(model && !isParents ? { model } : {}) }
  const definition = isParents ? null : await found.define(type)
  const { answer, decision, facts } = routeCall(setup, { agent: type, toolInput, definition, kind: 'subagent', ...aroundOf(hook, found), last: null })
  const ran = isParents ? facts.parent : decision.was
  const under = relative(hook.place.near.at(-1)!, path)
  const file = under.startsWith('..') ? path : under
  const change = `Another \`model\` in ${/^[\w@.:/\\ -]{1,200}$/.test(file) ? file : "the skill's file"} lets it, or ${HOW}.`
  const isHidden = model === undefined || (!isParents && (agent === undefined || (!model && blind(definition))))
  if (isHidden || !reg.has(ran)) {
    const isEarly = !isHidden && !setup.input.sessionModel
    return `Model Router: this skill starts an agent of its own on a model that can't be told${isEarly ? ' before this session has answered once' : ''}, so nothing shows it stays inside your `
      + `max_tier and min_tier, and it can't run${isEarly ? ' yet. Send another prompt first' : ''}. ${change}`
  }
  if (cap && reg.stronger(ran, cap)) return `Model Router: this skill starts an agent of its own on ${ran}, above the max_tier you set (${cap}), so it can't run. ${change}`
  if (floor && reg.stronger(floor, ran)) return `Model Router: this skill starts an agent of its own on ${ran}, below the min_tier you set (${floor}), so it can't run. ${change}`
  return answer?.deny ?? null
}

/** What a skill's start brings: a refusal, and for one that runs in the conversation the effort it sets for the turn. */
export async function startsSkill(hook: Hook, name: string): Promise<string | null> {
  const found = await look(hook)
  const { mode, cap, floor } = found.world.options
  if (mode !== 'auto') return null
  const isHeld = !!cap || !!floor
  const files = await filesOf(hook, name, isHeld)
  if (isHeld) {
    if (!files) return `Model Router: a folder of skills here can't be read, or holds over ${SKILLS} of them, so nothing shows whether this one stays inside your max_tier and min_tier, and it can't run. Change ${HOW} to run it.`
    for (const file of files) {
      const refused = file.skill.forks ? await outside(hook, found, file) : null
      if (refused) return refused
    }
  }
  const { forks, effort } = files?.[0]?.skill ?? {}
  const prompt = hook.input.prompt_id
  if (!forks && isEffort(effort) && !hook.agentId && typeof prompt === 'string') await hook.store.edit(was => ({ ...was, turn: { prompt, effort } }))
  return null
}
