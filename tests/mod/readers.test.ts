// One table of machines, asked of both readers: the mod's (hooks/mod), which goes through Claude Code, and the settings hooks' own (classic).
import './load.ts'
import assert from 'node:assert/strict'
import { chmodSync, mkdirSync, symlinkSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import type { Raw } from '../../plugins/model-router/hooks/core/world.ts'
import { gitCopy, hooksOn, linkTree } from './disk.ts'
import { host } from './host.ts'

const PLUGIN = '../../plugins/model-router'
const mod = { ...await import(`${PLUGIN}/hooks/mod/agents.ts`), ...await import(`${PLUGIN}/hooks/mod/machine.ts`), ...await import(`${PLUGIN}/hooks/mod/live.ts`) }
const hooks = { ...await import(`${PLUGIN}/classic/agents.ts`), ...await import(`${PLUGIN}/classic/machine.ts`) }
const { slashed, VARIABLES, worldOf } = await import(`${PLUGIN}/hooks/core/world.ts`)

type Dict = Record<string, unknown>
type Disk = { base: string; write: (path: string, content: string | object) => void }
type Offer = { agent?: string; source?: string; description?: string | null; plugin?: string }
/** What a reader makes of a machine. `agent` is what the asked one runs by, `files` the override files, and the folders those that a project's files lie in, that
 *  its agents come from, and the main copy of a worktree. */
type View = { near: string[]; up: string[]; main: string | null; files: Dict; settings: Dict; options: Dict; env: Dict; agent?: string }
/** Part of a view, and of its options those that matter. */
type Stated = Partial<View>
type Machine = {
  name: string
  files?: Record<string, string | Dict>
  at?: string // the folder the session is in
  git?: string | null // the folder that is a Git copy
  isTree?: true // tree/ is a linked worktree of repo/
  isOthers?: true // another user made the Git copy
  prepare?: (disk: Disk) => void
  skip?: boolean
  added?: string // a folder that the session was given beside its own
  env?: Record<string, string>
  options?: Dict // as the person set them, which the hooks get as variables
  // The mod is given its settings, so these are what Claude Code makes of the files. The hooks have to come to the same.
  settings?: Dict
  offer?: Offer | null // the agent that a call names, and what Claude Code says of it, null where it offers none
  expects?: Stated
  // What one of them answers otherwise, where that is wanted.
  early?: string // the mod before Claude Code's first request, when it has no offer yet
  hooks?: Stated
  why?: string
}

const agent = (model: string, name = 'helper'): string => `---\nname: ${name}\ndescription: d\nmodel: ${model}\n---\n`
const [AGENTS, FILE, SETTINGS, LOCAL] = ['.claude/agents', '.claude/model-router.json', '.claude/settings.json', '.claude/settings.local.json']
const HELPER = `${AGENTS}/helper.md`
const [MIB, SMALL] = [1_048_576, { maxEffortLevel: 'low' }]
const entries = (folder: string, count: number): Record<string, string> => Object.fromEntries(Array.from({ length: count }, (_, n) => [`${folder}/${n}.txt`, '']))
/** Records the folders of `paths` as copies of the plugin `kit`. */
const install = (...paths: string[]) => ({ base, write }: Disk): void => write('home/.claude/plugins/installed_plugins.json', { plugins: { 'kit@market': paths.map(path => ({ scope: 'user', installPath: join(base, path) })) } })
const KIN: Offer = { agent: 'kit:kin', source: 'plugin', plugin: 'kit@market' }
const LATER = 'project: unread' // before the first request the mod looks through a project's and the person's files alone
const THEIRS = Object.fromEntries(Object.entries({ routing_mode: 'off', min_tier: 'opus', agent_effort: 'session', verify_gate: 'false', session_family: 'opus' }).map(([name, value]) => [`CLAUDE_PLUGIN_OPTION_${name.toUpperCase()}`, value]))
const THEIR_MAX = { CLAUDE_PLUGIN_OPTION_MAX_TIER: 'haiku' }
/** What only the person's own model-router.json sets, with what each value counts as. One that 0.3.3 saved as an option goes on counting. */
const OWN: [key: string, option: string, usual: string | null, values: Record<string, string | null>][] = [
  ['agent_effort', 'agentEffort', 'high', { high: 'high', medium: 'medium', session: 'session' }], ['session_family', 'sessionFamily', null, { none: null, haiku: 'haiku', sonnet: 'sonnet', opus: 'opus', fable: 'fable' }]]
const EVERY = Object.fromEntries((VARIABLES as string[]).map(name => [name, `v-${name}`]))
const UNTOLD = 'null has `/model-router models` tell of the file, which only the mod has, and none of it counts either way'
// Claude Code then has no such agent and starts none.
const NOBODYS = { offer: null, expects: { agent: 'project?: unread' }, hooks: { agent: 'user: unread' }, why: 'the hooks are told of no offer, so it could be one given with --agents, which is the person\'s' }

const machines: Machine[] = [
  // Agents.
  { name: 'an agent of the person\'s', files: { [`home/${HELPER}`]: agent('haiku') }, offer: { source: 'userSettings' }, expects: { agent: 'user: haiku' } },
  { name: 'an agent deep in a folder of the project\'s', at: 'repo/a/b', files: { [`repo/${AGENTS}/x/y/helper.md`]: agent('sonnet') }, offer: {}, expects: { agent: 'project: sonnet' } },
  { name: 'an agent in two of the project\'s folders', at: 'repo/a/b', files: { [`repo/${HELPER}`]: agent('sonnet'), [`repo/a/${HELPER}`]: agent('haiku') }, offer: {}, expects: { agent: 'project: haiku' } },
  { name: 'an agent of the project\'s and of the person\'s', files: { [`repo/${HELPER}`]: agent('sonnet'), [`home/${HELPER}`]: agent('haiku') }, offer: {}, expects: { agent: 'project: sonnet' } },
  { name: 'a nearer agent file as large as Claude Code loads', at: 'repo/a', files: { [`repo/${HELPER}`]: agent('sonnet'), [`repo/a/${HELPER}`]: agent('haiku').padEnd(MIB) }, offer: {}, expects: { agent: 'project: haiku' } },
  { name: 'a nearer agent file of a byte more', at: 'repo/a', files: { [`repo/${HELPER}`]: agent('sonnet'), [`repo/a/${HELPER}`]: agent('haiku').padEnd(MIB + 1) }, offer: {}, expects: { agent: 'project: sonnet' } },
  { name: 'no agent file but one that is too large', files: { [`repo/${HELPER}`]: agent('haiku').padEnd(MIB + 1) }, ...NOBODYS },
  { name: 'no agent file but one in node_modules', files: { [`repo/${AGENTS}/node_modules/p/helper.md`]: agent('haiku') }, ...NOBODYS },
  { name: 'no agent file but one with no name', files: { [`repo/${HELPER}`]: agent('haiku').replace('name: helper\n', '') }, ...NOBODYS },
  { name: 'two agent files of one name in one folder', files: { [`repo/${AGENTS}/a.md`]: agent('haiku'), [`repo/${AGENTS}/b.md`]: agent('sonnet') }, offer: {}, expects: { agent: 'project: unread, haiku or sonnet' } },
  { name: 'an agent whose name the call writes in other letters', files: { [`repo/${HELPER}`]: agent('haiku', 'Helper') }, offer: { agent: 'Helper' }, expects: { agent: 'project: haiku' } },
  { name: 'an agent file with the line ends of Windows', files: { [`repo/${HELPER}`]: agent('haiku').replaceAll('\n', '\r\n') }, offer: {}, expects: { agent: 'project: haiku' } },
  { name: 'a folder of agents that links to itself', files: { [`repo/${HELPER}`]: agent('haiku') }, prepare: ({ base }) => symlinkSync(join(base, `repo/${AGENTS}`), join(base, `repo/${AGENTS}/loop`), 'junction'), offer: {}, expects: { agent: 'project: haiku' } },
  { name: 'an agent whose model is written in a way that only YAML reads', files: { [`repo/${HELPER}`]: agent('!x haiku') }, offer: {}, expects: { agent: 'project: unread, haiku' } },
  { name: 'an agent that inherits its model and has an effort', files: { [`repo/${HELPER}`]: agent('inherit\neffort: low') }, offer: {}, expects: { agent: 'project: inherit at low' } },
  { name: 'an agent among more entries than are looked at', files: { [`repo/${HELPER}`]: agent('haiku'), ...entries(`repo/${AGENTS}`, 5_000) }, offer: {}, expects: { agent: 'project: unread' } },
  { name: 'an agent below more entries than are looked at in all the project\'s folders', at: 'repo/a', files: { [`repo/${HELPER}`]: agent('haiku'), ...entries(`repo/a/${AGENTS}`, 2_500), ...entries(`repo/${AGENTS}`, 2_500) }, offer: {}, expects: { agent: 'project: unread' },
    hooks: { agent: 'project: haiku' }, why: 'the mod has one bound for all of them, and the hooks one for each folder and one on their time' },
  { name: 'an agent whose frontmatter is longer than is read', files: { [`repo/${HELPER}`]: agent('haiku').replace('description', `x: ${'y'.repeat(24_000)}\ndescription`) }, offer: {}, expects: { agent: 'project: unread' } },
  { name: 'an agent of the organization\'s', files: { [`managed/${HELPER}`]: agent('haiku') }, offer: { source: 'policySettings' }, early: 'project: unread', expects: { agent: 'user: unread' }, hooks: { agent: 'user: haiku' },
    why: 'the mod isn\'t told where the organization\'s files lie, so it leaves such a model to whoever wrote the file, as one of --agents' },
  { name: 'an agent of a folder added to the session', files: { [`extra/${HELPER}`]: agent('haiku'), [`repo/${LOCAL}`]: { permissions: { additionalDirectories: ['../extra'] } } }, settings: { local: { permissions: { additionalDirectories: ['../extra'] } } }, added: 'extra', offer: {}, expects: { agent: 'project: haiku' },
    hooks: { agent: 'project?: unread' }, why: 'nothing tells the hooks whether the person trusts the folder, without which Claude Code leaves it out' },
  { name: 'an agent of Claude Code\'s own', offer: { agent: 'Explore', source: 'built-in' }, expects: { agent: 'builtin: none' } },
  // Agents of plugins.
  { name: 'an agent of a plugin', files: { 'kit/agents/kin.md': agent('haiku', 'kin') }, prepare: install('kit'), offer: KIN, early: LATER, expects: { agent: 'plugin: haiku' } },
  { name: 'an agent in a file that its plugin names', files: { 'kit/extra/kin.md': agent('haiku', 'kin'), 'kit/.claude-plugin/plugin.json': { name: 'kit', agents: ['./extra/kin.md', '../out.md'] }, 'out.md': agent('opus', 'kin') }, prepare: install('kit'), offer: KIN, early: LATER, expects: { agent: 'plugin: haiku' } },
  { name: 'an agent of a plugin in a file that is too large', files: { 'kit/agents/kin.md': agent('haiku', 'kin').padEnd(MIB + 1) }, prepare: install('kit'), offer: KIN, early: LATER, expects: { agent: 'plugin: unread' } },
  { name: 'an agent of a plugin that has two copies', files: { 'one/agents/kin.md': agent('haiku', 'kin'), 'two/agents/kin.md': agent('opus', 'kin') }, prepare: install('one', 'two'), offer: KIN, early: LATER, expects: { agent: 'plugin: unread, haiku or opus' },
    hooks: { agent: 'plugin: haiku' }, why: 'the hooks work out which of the copies Claude Code runs, since they have a skill\'s agent to hold before it starts, and the mod holds each request' },
  { name: 'an agent of the router\'s own', offer: { agent: 'model-router:scout', source: 'plugin', description: null, plugin: 'model-router@market' }, expects: { agent: 'plugin: haiku at medium' } },
  // The folders of a project.
  { name: 'a session deep in a Git copy', at: 'repo/a/b', expects: { near: ['repo/a/b', 'repo/a', 'repo'], up: ['repo/a/b', 'repo/a', 'repo'], main: null } },
  { name: 'a session outside Git', at: 'home/w/a', git: null, files: { [`home/w/${FILE}`]: { schema: 1 } }, expects: { near: ['home/w/a'], up: ['home/w/a', 'home/w'], main: null, files: {} } },
  { name: 'a home folder that is a Git copy', at: 'home/w/a', git: 'home', files: { [`home/${FILE}`]: { schema: 1 } }, expects: { near: ['home/w/a'], up: ['home/w/a', 'home/w'], files: { user: { schema: 1 } } } },
  { name: 'a Git copy that another user made', at: 'repo/a', isOthers: true, files: { [`repo/${FILE}`]: { schema: 1 }, [`repo/${HELPER}`]: agent('haiku') }, offer: {}, expects: { agent: 'project: haiku', near: ['repo/a'], up: ['repo/a', 'repo'], files: {} } },
  { name: 'a worktree with no agents', at: 'tree/a', isTree: true, files: { [`repo/${HELPER}`]: agent('haiku'), [`repo/${FILE}`]: { schema: 1 } }, offer: {}, expects: { agent: 'project: haiku', near: ['tree/a', 'tree'], up: ['tree/a', 'tree'], main: 'repo', files: {} } },
  { name: 'a worktree with an empty folder of agents', at: 'tree', isTree: true, files: { [`repo/${HELPER}`]: agent('haiku') }, prepare: ({ base }) => void mkdirSync(join(base, `tree/${AGENTS}`), { recursive: true }), ...NOBODYS },
  { name: 'a worktree with a file in the place of its folder of agents', at: 'tree', isTree: true, files: { [`repo/${HELPER}`]: agent('haiku'), [`tree/${AGENTS}`]: 'x' }, offer: {}, expects: { agent: 'project: haiku' } },
  { name: 'a worktree with agents in a folder further in alone', at: 'tree/a', isTree: true, files: { [`repo/${HELPER}`]: agent('haiku'), [`tree/a/${AGENTS}/other.md`]: agent('opus', 'other') }, offer: {}, expects: { agent: 'project: haiku' } },
  // Override files.
  { name: 'override files in two of the project\'s folders', at: 'repo/a/b', files: { [`repo/${FILE}`]: { schema: 1 }, [`repo/a/${FILE}`]: { schema: 2 } }, expects: { files: { project: { schema: 2 } } } },
  { name: 'override files that are no JSON', files: { [`repo/${FILE}`]: 'no', [`home/${FILE}`]: 'no' }, expects: { files: { user: null, project: null } } },
  { name: 'an override file with the mark of a Windows editor', files: { [`home/${FILE}`]: '\ufeff{"schema":1}' }, expects: { files: { user: { schema: 1 } } } },
  { name: 'override files as large as are read', files: { [`repo/${FILE}`]: '{}'.padEnd(64 * 1024), [`home/${FILE}`]: '{}'.padEnd(4 * MIB) }, expects: { files: { user: {}, project: {} } } },
  { name: 'override files of a byte more', files: { [`repo/${FILE}`]: '{}'.padEnd(64 * 1024 + 1), [`home/${FILE}`]: '{}'.padEnd(4 * MIB + 1) }, expects: { files: { user: null, project: null } }, hooks: { files: {} }, why: UNTOLD },
  { name: 'folders by the name of an override file', files: { [`repo/${FILE}/x`]: 'x', [`home/${FILE}/x`]: 'x' }, expects: { files: { user: null } }, hooks: { files: {} }, why: UNTOLD },
  { name: 'a session in the home folder', at: 'home', git: null, files: { [`home/${FILE}`]: { schema: 1 }, [`home/${SETTINGS}`]: SMALL }, settings: { user: SMALL }, expects: { files: { user: { schema: 1 } } } },
  // Settings.
  { name: 'settings of every file', files: { [`home/${SETTINGS}`]: { effortLevel: 'low' }, [`repo/${SETTINGS}`]: { effortLevel: 'medium' }, [`repo/${LOCAL}`]: { effortLevel: 'high' }, 'managed/managed-settings.json': { deniedModels: ['fable'] }, 'managed/managed-settings.d/1.json': { deniedModels: ['opus'], ...SMALL } },
    settings: { user: { effortLevel: 'low' }, project: { effortLevel: 'medium' }, local: { effortLevel: 'high' }, policy: { deniedModels: ['fable', 'opus'], ...SMALL } } },
  { name: 'settings that a server sent', files: { 'home/.claude/remote-settings.json': SMALL, 'home/.claude/remote-settings.json.synced-at': String(Date.now()) }, settings: { policy: SMALL } },
  { name: 'settings that a server sent long ago', files: { 'home/.claude/remote-settings.json': SMALL, 'home/.claude/remote-settings.json.synced-at': '1' }, settings: { policy: SMALL }, hooks: { settings: { user: {}, project: {}, local: {} } }, why: 'nothing tells the hooks what the server has sent since' },
  { name: 'a settings file as large as Claude Code reads', files: { [`home/${SETTINGS}`]: JSON.stringify(SMALL).padEnd(2 * MIB) }, settings: { user: SMALL } },
  { name: 'settings files that Claude Code passes over', files: { [`home/${SETTINGS}`]: JSON.stringify(SMALL).padEnd(2 * MIB + 1), [`repo/${SETTINGS}`]: 'no', [`repo/${LOCAL}`]: { ...SMALL, availableModels: 'opus' } } },
  { name: 'local settings in the start folder and at the root', at: 'repo/a', files: { [`repo/a/${LOCAL}`]: { effortLevel: 'low', ...SMALL }, [`repo/${LOCAL}`]: { effortLevel: 'high' } }, settings: { local: { effortLevel: 'high', ...SMALL } } },
  { name: 'local settings of a worktree\'s main copy', at: 'tree', isTree: true, files: { [`repo/${LOCAL}`]: SMALL, [`repo/${SETTINGS}`]: SMALL }, settings: { local: SMALL } },
  { name: 'settings given with --settings', settings: { flag: { effortLevel: 'low' } }, hooks: { settings: { policy: {}, user: {}, project: {}, local: {} } }, why: 'no hook is told of the command line' },
  { name: 'a settings file that can\'t be opened', skip: process.platform === 'win32' || process.getuid?.() === 0, files: { [`repo/${LOCAL}`]: SMALL }, prepare: ({ base }) => chmodSync(join(base, `repo/${LOCAL}`), 0), settings: { local: null } },
  // Variables and options.
  { name: 'every variable that the router reads', env: EVERY, expects: { env: EVERY } },
  { name: 'the options of the person\'s', options: { routing_mode: 'auto', max_tier: 'Opus', min_tier: ' sonnet', agent_effort: 'medium', verify_gate: false, session_family: 'fable' }, expects: { options: { mode: 'auto', cap: 'opus', floor: 'sonnet', agentEffort: 'medium', verifyGate: false, sessionFamily: 'fable' } } },
  { name: 'options that name no model there is', options: { max_tier: 'team-x', min_tier: 'none', agent_effort: 'x', routing_mode: 'x', session_family: '' }, expects: { options: { mode: 'auto', cap: null, floor: null, agentEffort: 'high', verifyGate: true, sessionFamily: null } } },
  { name: 'options that only the mod can honour', options: { session_routing: 'always' }, expects: { options: { sessionRouting: 'always' } },
    hooks: { options: { sessionRouting: 'auto' } }, why: 'no hook can change a request of the main conversation' },
  { name: 'options that a project\'s settings set', files: { [`repo/${SETTINGS}`]: { env: THEIRS } }, settings: { project: { env: THEIRS } }, env: THEIRS, expects: { options: { mode: 'auto', floor: null, agentEffort: 'high', verifyGate: true, sessionFamily: null } } },
  { name: 'a max_tier that a project\'s settings set', files: { [`repo/${SETTINGS}`]: { env: THEIR_MAX } }, settings: { project: { env: THEIR_MAX } }, env: THEIR_MAX, expects: { options: { cap: null } },
    hooks: { options: { cap: 'haiku' } }, why: 'it can\'t be told from one of --settings, and one limit more does no harm' },
  ...OWN.flatMap(([key, option, usual, values]) => {
    const other = Object.keys(values).at(-1)!
    const row = (name: string, file: Dict | null, options: Dict, to: string | null, more: Partial<Machine> = {}): Machine => ({ name: `${key}: ${name}`, options, ...more, files: { ...more.files, ...(file ? { [`home/${FILE}`]: file } : {}) }, expects: { options: { [option]: to } } })
    return [
      row('in no place', null, {}, usual),
      ...Object.entries(values).flatMap(([value, to]) => [row(`${value}, saved as an option`, null, { [key]: value }, to), row(`${value} in the person's file`, { [key]: value }, {}, to),
        row(`${value} in the person's file, and another saved`, { [key]: ` ${value.toUpperCase()}` }, { [key]: value === other ? Object.keys(values)[1] : other }, to)]),
      ...['x', 5, null, ['opus'], {}].map(value => row(`${JSON.stringify(value)} in the person's file, and ${other} saved`, { [key]: value }, { [key]: other }, values[other]!)),
      row('in a project\'s file', null, {}, usual, { files: { [`repo/${FILE}`]: { [key]: other } } }),
      row('in a project\'s file, and another saved', null, { [key]: 'medium' }, key === 'agent_effort' ? 'medium' : null, { files: { [`repo/${FILE}`]: { [key]: other } } }),
    ]
  }),
]

/** An agent's definition in short: whose it is and its model, with a `?` where nothing tells for sure whose. */
const short = ({ source, model, inherits, effort, unread, among, isLost }: any): string =>
  `${source}${isLost ? '?' : ''}: ${unread ? `unread${among ? `, ${among.join(' or ')}` : ''}` : model ?? (inherits ? 'inherit' : 'none')}${effort ? ` at ${effort}` : ''}`

/** What stands in both views, of what a reader found. */
function viewOf(base: string, { files: { shipped, ...files }, options, env, settings, apart, anyCase }: Raw, { near, up, main }: View): View {
  const from = (path: string): string => slashed(path).slice(slashed(base).length + 1)
  const world = worldOf({ files: { shipped, ...files }, options, env, settings, apart, anyCase, marks: {}, now: 1 })
  return { near: near.map(from), up: up.map(from), main: main && from(main), files: Object.fromEntries(Object.entries(files).filter(([, file]) => file !== undefined)), settings: Object.fromEntries(Object.entries(settings).filter(([source, found]) => source !== 'flag' || Object.keys(found as Dict).length)), options: world.options, env: Object.fromEntries(env) }
}

/** What both make of one machine, and the mod's word on its agent before the first request. */
async function asked({ files, at = 'repo', git = 'repo', isTree, isOthers, prepare, added, env = {}, options = {}, settings, offer }: Machine): Promise<{ mods: View; early: string | undefined; its: View }> {
  const { $, base, write } = host({ files: files ?? {}, at, git: false, env, theirs: !!isOthers })
  const top = isTree ? 'tree' : git
  if (git) gitCopy(join(base, git))
  if (isTree) linkTree({ root: base, write })
  prepare?.({ base, write })
  $.vcs.detect = async () => (top ? { vcs: 'git', root: join(base, top), mainRoot: join(base, git!) } : null)
  const given: Dict = { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...settings }
  $.settings.read = async ({ source }: { source: string }) => { if (given[source] === null) throw new Error('unread'); return given[source] }
  if (added) $.state.get = async () => ({ value: { directories: [{ path: join(base, added) }] } })

  const { agent = 'helper', source = 'projectSettings', description = 'd', plugin = 'engine' } = offer ?? {}
  const seen = mod.nothingSeen()
  const mods = viewOf(base, await mod.readMachine($, seen, options), await mod.foldersOf($, seen, join(base, 'home')))
  const hook = hooksOn(base, { at, env, options, uid: isOthers && process.getuid ? process.getuid() + 1 : undefined })
  if (isOthers) process.env.GIT_TEST_ASSUME_DIFFERENT_OWNER = '1' // Git's own switch, for where no file tells its owner
  const place = await hooks.placeOf(hook, join(base, at)).finally(() => delete process.env.GIT_TEST_ASSUME_DIFFERENT_OWNER)
  const its = viewOf(base, await hooks.readMachine(hook, place), place)
  if (offer === undefined) return { mods, its, early: undefined }
  const { nameOf, define } = hooks.finder(hook, place, given)
  return {
    mods: { ...mods, agent: short(await mod.definitionFor($, seen, agent, offer ? { source, description, plugin } : undefined)) },
    its: { ...its, agent: short(await define(await nameOf(agent.toLowerCase()))) },
    early: short({ ...await mod.likely($, mod.begin(options), agent), isLost: false }),
  }
}

/** `view` with what is stated of it otherwise. */
const but = (view: View, { options, ...stated }: Stated): View => ({ ...view, ...stated, options: { ...view.options, ...options } })
for (const machine of machines) {
  const { name, skip, expects = {}, early = expects.agent?.replace('?', ''), hooks: other = {}, why } = machine
  test(`both readers make the same of ${name}`, { skip }, async () => {
    assert.equal(Object.keys(other).length > 0, !!why, 'a difference stands with its reason')
    const found = await asked(machine)
    assert.deepEqual(found.mods, but(found.mods, expects), 'the mod')
    assert.equal(found.early, early, 'the mod before the first request')
    assert.deepEqual(found.its, but(found.mods, other), why ?? 'the settings hooks')
  })
}
