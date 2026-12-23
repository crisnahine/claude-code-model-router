// The router where a company blocks mods: each settings hook, with real files in place of a machine.
import assert from 'node:assert/strict'
import { execFile, execFileSync } from 'node:child_process'
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, statSync, symlinkSync, utimesSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { after, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import './load.ts'
import type { Host, Place } from '../../plugins/model-router/classic/machine.ts'

const HOOKS = '../../plugins/model-router/hooks'
const { finder } = await import(`${HOOKS}/../classic/agents.ts`)
const { rewritten, routed } = await import(`${HOOKS}/../classic/calls.ts`)
const { answer } = await import(`${HOOKS}/../classic/events.ts`)
const { placeOf, readMachine } = await import(`${HOOKS}/../classic/machine.ts`)
const { Store } = await import(`${HOOKS}/../classic/store.ts`)
const { definitionOf } = await import(`${HOOKS}/core/agents.ts`)
const { unseen } = await import(`${HOOKS}/core/claude.ts`)
const { taskOf } = await import(`${HOOKS}/core/call.ts`)
const { ASK, EARLY } = await import(`${HOOKS}/core/work.ts`)
const { Setup } = await import(`${HOOKS}/core/setup.ts`)
const { worldOf } = await import(`${HOOKS}/core/world.ts`)

type Dict = Record<string, any>
const PLUGIN = fileURLToPath(new URL('../../plugins/model-router', import.meta.url).href)
const NOW = Date.now()
const top = realpathSync(mkdtempSync(join(tmpdir(), 'classic-')))
after(() => rmSync(top, { recursive: true, force: true }))
let made = 0

/** A machine in a folder of its own: `files` by path under it, with home/, repo/ (a Git copy) and managed/. */
function machine({ files = {}, env = {}, options = {}, at = 'repo', uid }: { files?: Dict; env?: Dict; options?: Dict; at?: string; uid?: number } = {}) {
  const root = join(top, String(made++))
  const write = (path: string, content: unknown) => {
    mkdirSync(dirname(join(root, path)), { recursive: true })
    // JSON.stringify has no form for the number a file can hold as 1e400.
    const text = typeof content === 'string' ? content : JSON.stringify(content, (_, value) => (value === Infinity ? '<inf>' : value)).replaceAll('"<inf>"', '1e400')
    writeFileSync(join(root, path), text)
    return join(root, path)
  }
  for (const folder of ['home/.claude/plugins/data/model-router-x', 'repo/.git', 'managed', at]) mkdirSync(join(root, folder), { recursive: true })
  for (const [path, content] of Object.entries(files)) write(path, content)
  const data = join(root, 'home/.claude/plugins/data/model-router-x')
  const host: Host = {
    env: { CLAUDE_PLUGIN_DATA: data, CLAUDE_PROJECT_DIR: join(root, at), ...env,
      ...Object.fromEntries(Object.entries(options).map(([name, value]) => [`CLAUDE_PLUGIN_OPTION_${name.toUpperCase()}`, value])) },
    platform: 'linux', uid: uid ?? process.getuid?.() ?? null, plugin: PLUGIN, managed: join(root, 'managed'), home: join(root, 'home'),
  }
  const common = { session_id: 's1', cwd: join(root, at), prompt_id: 'p1', transcript_path: join(root, 'main.jsonl') }
  const send = (event: string, input: Dict = {}, now = NOW) => answer(event, { ...common, ...input }, host, now) as Promise<Dict | null>
  /** The context Claude reads after an event. */
  const said = async (event: string, input: Dict = {}, now = NOW) => (await send(event, input, now))?.hookSpecificOutput?.additionalContext ?? ''
  const agent = (toolInput: Dict = {}, more: Dict = {}, now = NOW) => send('agent', { model: 'claude-opus-5-6', effort: { level: 'high' }, tool_use_id: 't1',
    tool_input: { description: 'Fix it', prompt: 'x', subagent_type: 'general-purpose', ...toolInput }, ...more }, now)
  const session = () => JSON.parse(readFileSync(join(data, 'sessions/s1.json'), 'utf8'))
  return { root, host, data, write, send, said, agent, session, place: () => placeOf(host, host.env.CLAUDE_PROJECT_DIR!) as Promise<Place> }
}
type Machine = ReturnType<typeof machine>

/** A transcript: each step is a tool, what it was given and the milliseconds from `from` it ran at. */
type Did = [tool: string, input: Dict, at: number, end: number, output?: string]
const transcript = (steps: Did[], { from = NOW, model = 'claude-sonnet-5-6', cwd = '' } = {}): string => [
  { type: 'user', timestamp: new Date(from).toISOString(), cwd, message: { content: 'go' } },
  ...steps.flatMap(([name, input, at, end, output = 'ok'], n) => [
    { type: 'assistant', timestamp: new Date(from + at).toISOString(), cwd, requestedModel: model, effort: 'medium', message: { model, content: [{ type: 'tool_use', id: `u${n}-${from}`, name, input }] } },
    { type: 'user', timestamp: new Date(from + end).toISOString(), cwd, message: { content: [{ type: 'tool_result', tool_use_id: `u${n}-${from}`, content: output }] } },
  ]),
].map(row => JSON.stringify(row)).join('\n')
const report = (agentId: string, more: Dict = {}) => ({ tool_name: 'Agent', tool_use_id: 't1', model: 'claude-opus-5-6', tool_input: { subagent_type: 'general-purpose', description: 'Fix it' },
  tool_response: { status: 'completed', agentId, resolvedModel: 'claude-sonnet-5-6' }, ...more })
const stops = (m: Machine, agentId: string, steps: Did[], more: Dict = {}, now = NOW + 900) => m.send('stopped', { agent_id: agentId, agent_type: 'general-purpose', model: 'claude-sonnet-5-6',
  effort: { level: 'medium' }, last_assistant_message: 'Done.', agent_transcript_path: m.write(`agents/agent-${agentId}.jsonl`, transcript(steps, { from: now - 900, cwd: join(m.root, 'repo') })), ...more }, now)

test('managed settings are the main file with the drop-ins over it, and one that can\'t be read leaves the source out', async () => {
  const files = { 'managed/managed-settings.json': { availableModels: ['opus'], env: { A: '1' } }, 'managed/managed-settings.d/20.json': { availableModels: ['haiku'], env: { A: '2' } },
    'managed/managed-settings.d/.no.json': '{', 'managed/managed-settings.d/10.json': '\ufeff{"maxEffortLevel":"high"}' }
  const read = async (more: Dict = {}) => { const m = machine({ files: { ...files, ...more } }); return (await readMachine(m.host, await m.place())).settings }
  assert.deepEqual((await read()).policy, { availableModels: ['opus', 'haiku'], env: { A: '2' }, maxEffortLevel: 'high' })
  assert.deepEqual((await read({ 'managed/managed-settings.d/30.json': { availableModels: null } })).policy, { env: { A: '2' }, maxEffortLevel: 'high' })
  assert.deepEqual(Object.keys(await read({ 'managed/managed-settings.json': '{' })), ['user', 'project', 'local'])
  assert.equal((await read({ 'home/.claude/remote-settings.json': { deniedModels: ['opus'] } })).policy, undefined)
  assert.ok((await read({ 'home/.claude/remote-settings.json': { permissions: {} } })).policy)
  assert.equal((await read({ 'managed/managed-settings.json': { policyHelper: { path: '/x' } } })).policy, undefined)
})

test('Windows keeps the managed settings in the registry, the machine\'s over the files and the person\'s where nothing else is', { skip: process.platform === 'win32' }, async () => {
  const PATH = process.env.PATH
  const policy = async (hives: Dict, files: Dict = {}) => {
    const m = machine({ files })
    // reg prints a value on one line, and fails where the key isn't there.
    const cases = Object.entries(hives).map(([hive, value]) => `${hive}*) printf '\\r\\nHKEY\\r\\n    Settings    REG_SZ    %s\\r\\n\\r\\n' '${typeof value === 'string' ? value : JSON.stringify(value)}';;`)
    chmodSync(m.write('bin/reg', `#!/bin/sh\ncase "$2" in ${cases.join(' ')} *) exit 1;; esac\n`), 0o755)
    process.env.PATH = `${join(m.root, 'bin')}:${PATH}`
    try { return (await readMachine({ ...m.host, platform: 'win32' }, await m.place())).settings.policy } finally { process.env.PATH = PATH }
  }
  const file = { 'managed/managed-settings.json': { availableModels: ['haiku'] } }
  const [machines, persons] = [{ availableModels: ['opus'] }, { availableModels: ['sonnet'] }]
  assert.deepEqual(await policy({ HKLM: machines, HKCU: persons }, file), machines)
  assert.deepEqual(await policy({ HKCU: persons }, file), { availableModels: ['haiku'] })
  assert.deepEqual([await policy({ HKCU: persons }), await policy({})], [persons, {}])
  assert.equal(await policy({ HKLM: '{broken' }, file), undefined, 'one that can\'t be read leaves the source out')
  assert.deepEqual(await policy({ HKLM: { ...machines, managedSourcesBehavior: 'merge' } }, file), { availableModels: ['haiku', 'opus'], managedSourcesBehavior: 'merge' })
})

test('a user\'s or a project\'s file that isn\'t JSON sets nothing, and one that can\'t be opened is unread', { skip: process.getuid?.() === 0 }, async () => {
  const m = machine({ files: { 'home/.claude/settings.json': 'oops', 'repo/.claude/settings.json': '5', 'repo/.claude/settings.local.json': {} } })
  assert.deepEqual((await readMachine(m.host, await m.place())).settings, { policy: {}, user: {}, project: {}, local: {} })
  chmodSync(join(m.root, 'repo/.claude/settings.local.json'), 0)
  assert.equal((await readMachine(m.host, await m.place())).settings.local, undefined)
  assert.match((await m.agent())!.hookSpecificOutput.permissionDecisionReason, /settings\.local\.json \(not read\)/)
})

test('the local settings lie at the repository\'s root too, in the main copy of a linked worktree', async () => {
  const m = machine({ at: 'repo/a', files: { 'repo/.claude/settings.local.json': { model: 'root' }, 'repo/a/.claude/settings.local.json': { model: 'near', effortLevel: 'low' }, 'repo/a/.claude/settings.json': { model: 'x' } } })
  assert.deepEqual((await readMachine(m.host, await m.place())).settings.local, { model: 'root', effortLevel: 'low' })
  const linked = machine({ at: 'tree', files: { 'repo/.git/worktrees/tree/commondir': '../..\n', 'repo/.claude/settings.local.json': { model: 'main' } } })
  linked.write('tree/.git', `gitdir: ${linked.root}/repo/.git/worktrees/tree\n`)
  const place = await linked.place()
  assert.equal(place.main, join(linked.root, 'repo'))
  assert.deepEqual((await readMachine(linked.host, place)).settings.local, { model: 'main' })
  const theirs = machine({ at: 'repo/a', uid: 1, files: { 'repo/.claude/settings.local.json': { model: 'root' } } })
  assert.deepEqual((await theirs.place()).near, [join(theirs.root, 'repo/a')], 'a repository of another user')
})

test('started in the home folder, a session has the user\'s files alone', async () => {
  const m = machine({ at: 'home', files: { 'home/.claude/settings.json': { model: 'opus' }, 'home/.claude/model-router.json': { schema: 1 } } })
  const { settings, files } = await readMachine(m.host, await m.place())
  assert.deepEqual(settings, { policy: {}, user: { model: 'opus' }, project: {}, local: {} })
  assert.deepEqual(Object.keys(files), ['shipped', 'user'])
})

test('a project\'s settings can neither set an option nor lift one', async () => {
  const saved = { pluginConfigs: { 'model-router@market': { options: { max_tier: 'sonnet' } } } }
  const project = (name: string, value: string) => ({ 'repo/.claude/settings.json': { env: { [`CLAUDE_PLUGIN_OPTION_${name}`]: value } } })
  const options = async (files: Dict, set: Dict) => { const m = machine({ files, options: set }); return (await readMachine(m.host, await m.place())).options }
  assert.equal((await options({ 'home/.claude/settings.json': saved, ...project('MAX_TIER', 'fable') }, { max_tier: 'fable' })).max_tier, 'sonnet')
  assert.equal((await options(project('ROUTING_MODE', 'off'), { routing_mode: 'off' })).routing_mode, undefined)
  assert.equal((await options({}, { max_tier: 'haiku' })).max_tier, 'haiku')
  const elsewhere = machine({ files: project('X', 'y'), env: { CLAUDE_CONFIG_DIR: '/nowhere' } })
  assert.equal((await elsewhere.place()).config, join(elsewhere.root, 'home/.claude'))
})

test('the agent file that runs is the managed one, then the nearest project one, then the user\'s', async () => {
  const file = (model: string, name = 'dev') => `---\nname: ${name}\ndescription: x\nmodel: ${model}\n---\n`
  const files: Dict = { 'home/.claude/agents/a/dev.md': file('haiku'), 'repo/.claude/agents/other.md': file('sonnet'), 'repo/a/.claude/agents/x.md': file('opus'), 'managed/.claude/agents/m.md': file('fable') }
  const find = async (name: string, given: Dict) => { const m = machine({ files: given, at: 'repo/a' }); return finder(m.host, await m.place())(name) }
  const drop = (count: number) => Object.fromEntries(Object.entries(files).slice(0, count))
  assert.deepEqual([(await find('dev', files)).model, (await find('dev', files)).source], ['fable', 'user'])
  assert.deepEqual([(await find('dev', drop(3))).model, (await find('dev', drop(3))).source], ['opus', 'project'])
  assert.equal((await find('dev', drop(2))).model, 'sonnet')
  assert.deepEqual([(await find('dev', drop(1))).model, (await find('dev', drop(1))).source], ['haiku', 'user'])
  assert.deepEqual(await find('dev', {}), unseen('dev'))
  assert.equal((await find('Explore', {})).source, 'builtin')
  assert.equal((await find('Explore', { 'repo/.claude/agents/e.md': file('opus', 'Explore') })).model, 'opus')
  assert.deepEqual(await find('dev', { ...drop(1), 'repo/.claude/agents/odd.md': file('opus', '[dev]') }), unseen('dev'), 'a name that can\'t be read could be this one')
  assert.equal((await find('model-router:scout', {})).source, 'plugin')
  const m = machine({ files: { 'plug/agents/deep/dev.md': file('opus') } })
  m.write('home/.claude/plugins/installed_plugins.json', { plugins: { 'lab@x': [{ installPath: join(m.root, 'plug') }] } })
  assert.equal((await finder(m.host, await m.place())('lab:deep:dev')).model, 'opus')
})

test('a file Claude Code skips leaves the name to the next one, and one it reads and this can\'t is not passed over', async () => {
  const yours = '---\nname: dev\ndescription: x\nmodel: opus\n---\n'
  // Each of these files of a project, over yours, was run on 2.1.357.
  const runs = async (text: string) => {
    const m = machine({ files: { 'home/.claude/agents/dev.md': yours, 'repo/.claude/agents/dev.md': text } })
    const { model, unread } = await finder(m.host, await m.place())('dev')
    return unread ? 'unread' : model === 'opus' ? 'yours' : 'the project\'s'
  }
  const with_ = (...lines: string[]) => runs(`---\n${lines.join('\n')}\nmodel: haiku\n---\n`)
  for (const about of ['', '~', '""', '5', 'true', '[a, b]', '{a: b}', '# only this']) assert.equal(await with_('name: dev', `description: ${about}`), 'yours', about)
  assert.deepEqual([await with_('name: dev'), await with_('description: x'), await with_('name: Dev', 'description: x'), await runs(`\n${yours.replace('opus', 'haiku')}`)], ['yours', 'yours', 'yours', 'yours'])
  for (const about of ['"5"', '2024-01-01', 'a: b', '|\n  a\n  b', '>-\n  a', 'a\n  b', '\n  a b']) assert.equal(await with_('name: dev', `description: ${about}`), 'the project\'s', about)
  for (const name of ['"name": dev', 'name : dev', '? name\n: dev', 'name: other\nname: dev', 'name: !!str dev', 'name: "\\x64ev"', '"\\x6eame": dev', 'name: >-\n  dev', '<<: {name: dev}']) assert.equal(await with_(name, 'description: x'), 'unread', name)
  assert.equal(await runs('---\n{name: dev, description: x, model: haiku}\n---\n'), 'unread')
  assert.equal(await with_('"name": other', 'description: x'), 'yours', 'another agent\'s')
})

test('no change of parallel hooks is lost, and neither a left lock nor a folder that takes no file holds one up', async () => {
  const m = machine()
  const each = Array.from({ length: 40 }, (_, n) => new Store(m.data, 's1').edit((was: Dict) => ({ ...was, sent: { ...was.sent, [`t${n}`]: {} } })))
  await Promise.all(each)
  assert.equal(Object.keys(m.session().sent).length, 40)
  const lock = m.write('home/.claude/plugins/data/model-router-x/sessions/s1.json.lock', '')
  utimesSync(lock, new Date(0), new Date(0))
  let began = Date.now()
  await new Store(m.data, 's1').edit((was: Dict) => ({ ...was, model: 'new' }))
  assert.equal(m.session().model, 'new')
  assert.ok(Date.now() - began < 500)
  assert.deepEqual(readdirSync(join(m.data, 'sessions')), ['s1.json'])
  began = Date.now()
  assert.equal((await new Store('/dev/null/x', 's1').edit((was: Dict) => ({ ...was, model: 'new' }))).model, 'new')
  assert.ok(Date.now() - began < 500)
  m.write('home/.claude/plugins/data/model-router-x/sessions/s1.json', '{"book": 5, "sent": [], "ends": {"a": 1}')
  assert.equal((await new Store(m.data, 's1').load()).model, null)
})

test('a call goes out with the model and effort the router picks, whole, and nothing is said of one left alone', async () => {
  const out = (await machine().agent({ run_in_background: true }))!.hookSpecificOutput
  assert.deepEqual(out, { hookEventName: 'PreToolUse', updatedInput: { description: 'Fix it', prompt: 'x', subagent_type: 'general-purpose', run_in_background: true, model: 'sonnet', effort: 'medium' } })
  assert.equal(await machine().agent({ model: 'sonnet', effort: 'medium' }), null)
  assert.equal(await machine({ options: { routing_mode: 'off' } }).agent(), null)
  assert.equal((await machine({ options: { max_tier: 'haiku' } }).agent({ model: 'opus' }))!.hookSpecificOutput.updatedInput.model, 'haiku')
  assert.equal(await machine().agent({}, { tool_input: 'broken' }), null)
})

test('only an alias is written, and an exact model its own file names is left to run', async () => {
  const files = { 'home/.claude/agents/dev.md': '---\nname: dev\ndescription: x\nmodel: claude-opus-5-6\n---\n' }
  const updated = async (more: Dict, parent = 'eu.anthropic.claude-fable-5-2') => (await machine(more).agent({ subagent_type: 'dev' }, { model: parent }))?.hookSpecificOutput.updatedInput
  assert.equal('model' in ((await updated({ files })) ?? {}), false)
  assert.equal((await updated({ files, options: { max_tier: 'opus' } })).model, 'opus')
})

test('a fork starts only where its conversation\'s model is inside the limits', async () => {
  const fork = (options: Dict, model = 'claude-opus-5-6') => machine({ options }).agent({ subagent_type: 'fork' }, { model })
  assert.match((await fork({ max_tier: 'sonnet' }))!.hookSpecificOutput.permissionDecisionReason, /a fork runs on the session's model/)
  assert.equal((await fork({ max_tier: 'sonnet' }, 'claude-haiku-5-5'))?.hookSpecificOutput.permissionDecision, undefined)
  assert.equal((await fork({}))?.hookSpecificOutput.permissionDecision, undefined)
})

test('a call from a subagent is held to that agent\'s model and to the session\'s', async () => {
  const m = machine()
  await m.send('stop', { model: 'claude-sonnet-5-6', effort: { level: 'medium' } })
  const { updatedInput } = (await m.agent({ model: 'opus' }, { agent_id: 'a9', agent_type: 'general-purpose', model: 'claude-haiku-5-5' }))!.hookSpecificOutput
  assert.equal(updatedInput.model, 'sonnet')
  assert.equal(m.session().model, 'claude-sonnet-5-6', 'an agent\'s model is not the session\'s')
})

test('a named call starts a teammate only with agent teams on, and one that only reads starts at standard', async () => {
  const [on, named] = [{ CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS: '1' }, { subagent_type: 'Explore', name: 'scout' }]
  const model = async (env: Dict, toolInput: Dict, more: Dict = {}) => (await machine({ env }).agent(toolInput, more))?.hookSpecificOutput?.updatedInput?.model ?? null
  assert.deepEqual([await model(on, named), await model({}, named), await model(on, { ...named, name: ' ' }), await model(on, { ...named, isolation: 'worktree' }), await model(on, named, { agent_id: 'a1' })],
    ['sonnet', 'haiku', 'haiku', 'haiku', 'haiku'])
})

test('settings are read as Claude Code reads them: UTF-16 with its mark, a blank file and one past 2 MB as none', async () => {
  const cap = async (text: string | Buffer) => {
    const m = machine({ files: { 'home/.claude/settings.json': '' } })
    writeFileSync(join(m.root, 'home/.claude/settings.json'), text)
    return (await readMachine(m.host, await m.place())).settings.user
  }
  const text = JSON.stringify({ maxEffortLevel: 'low' })
  assert.deepEqual(await cap(Buffer.concat([Buffer.from([0xff, 0xfe]), Buffer.from(text, 'utf16le')])), { maxEffortLevel: 'low' })
  assert.deepEqual([await cap(''), await cap(' \n'), await cap(text.padEnd(2_097_153)), await cap(text.padEnd(2_097_152))], [{}, {}, {}, { maxEffortLevel: 'low' }])
})

test('an agent that changed a file brings the ask for a check once, and a check of its own or of the conversation settles it', async () => {
  const edit: Did = ['Edit', { file_path: 'src/a.ts' }, 100, 200]
  const full = (m: Machine): Did => [edit[0], { file_path: join(m.root, 'repo/src/a.ts') }, 100, 200]
  const life = async (steps: (m: Machine) => Did[], main: Did[] = []) => {
    const m = machine({ files: { 'repo/src/a.ts': 'x' } })
    await m.agent()
    await stops(m, 'a1', steps(m))
    const beside = await m.said('answered', report('a1'), NOW + 1000)
    m.write('main.jsonl', transcript(main, { cwd: join(m.root, 'repo') }))
    return { m, beside, stop: await m.said('stop', {}, NOW + 9000) }
  }
  const { m, beside, stop } = await life(m => [full(m)])
  assert.ok(beside.includes(EARLY))
  assert.equal(stop, ASK)
  assert.equal(await m.send('stop', {}, NOW + 9100), null)
  assert.equal((await life(m => [full(m), ['Bash', { command: 'npm test' }, 300, 400]])).stop, '')
  assert.equal((await life(m => [full(m), ['Bash', { command: 'npm test' }, 300, 400, 'sh: npm: command not found']])).stop, ASK)
  assert.equal((await life(m => [full(m)], [['Bash', { command: 'npm test' }, 2000, 3000]])).stop, '')
  // To run the program an agent wrote checks it, until a tool changes it again.
  const run = (at: number): Did => ['Bash', { command: 'node src/a.ts' }, at, at + 100]
  assert.equal((await life(m => [full(m), run(300)])).stop, '')
  assert.equal((await life(m => [run(10), full(m)])).stop, ASK)
  assert.equal((await life(m => [full(m), run(300), ['Write', full(m)[1], 500, 600]])).stop, ASK)
  assert.equal((await life(m => [full(m)], [run(2000)])).stop, '')
  assert.equal((await life(() => [['Bash', { command: 'node src/a.ts' }, 300, 400]])).stop, '', 'nothing changed')
  assert.equal((await life(m => [full(m), ['Bash', { command: 'node src/b.ts' }, 300, 400]])).stop, ASK)
  assert.equal((await life(() => [['Write', { file_path: '/elsewhere/x' }, 100, 200]])).stop, '')
  assert.equal((await life(m => [['Read', full(m)[1], 100, 200]])).stop, '')
})

test('nothing is asked while an agent runs, after a hook had its say, or with the check turned off', async () => {
  const dirty = async (options: Dict = {}) => {
    const m = machine({ files: { 'repo/a.ts': 'x' }, options })
    await stops(m, 'a1', [['Edit', { file_path: join(m.root, 'repo/a.ts') }, 100, 200]])
    return m
  }
  assert.equal(await (await dirty({ verify_gate: 'false' })).send('stop'), null)
  assert.equal(await (await dirty()).send('stop', { stop_hook_active: true }), null)
  const m = await dirty()
  assert.equal(await m.send('stop', { background_tasks: [{ id: 'a2', type: 'subagent' }] }), null)
  assert.equal(await m.said('stop', { background_tasks: [{ id: 'b', type: 'shell' }] }), ASK)
})

test('a reviewer that read something settles what was changed before it', async () => {
  const m = machine({ files: { 'repo/a.ts': 'x' } })
  await stops(m, 'a1', [['Edit', { file_path: join(m.root, 'repo/a.ts') }, 100, 200]])
  await stops(m, 'r1', [['Read', { file_path: 'a.ts' }, 10, 20]], { agent_type: 'model-router:reviewer' }, NOW + 5000)
  assert.equal(await m.send('stop', {}, NOW + 6000), null)
})

test('what an agent\'s shell changed is named beside its report, and what a file tool wrote is not', async () => {
  const m = machine()
  const repo = join(m.root, 'repo')
  rmSync(join(repo, '.git'), { recursive: true })
  execFileSync('git', ['init', '-q', repo])
  const at = (path: string, ms: number) => utimesSync(m.write(path, 'x'), new Date(NOW + ms), new Date(NOW + ms))
  at('repo/by-shell.ts', 150)
  at('repo/by-tool.ts', 250)
  at('repo/by-sibling.ts', 160)
  at('repo/dist/built.js', 170)
  at('repo/before.ts', -5000)
  m.write('agents/agent-b.jsonl', transcript([['Write', { file_path: join(repo, 'by-sibling.ts') }, 120, 161]]))
  await stops(m, 'a1', [['Bash', { command: 'sh make.sh' }, 100, 300], ['Write', { file_path: join(repo, 'by-tool.ts') }, 220, 251]])
  const note = await m.said('answered', report('a1'), NOW + 1000)
  assert.match(note, /while agent `a1` ran shell commands, these project files changed and no file tool wrote them: `by-shell\.ts`\. /)
  const quiet = machine()
  await stops(quiet, 'a1', [['Bash', { command: 'git status' }, 100, 300]])
  assert.equal(quiet.session().book.work.edited, undefined)
})

test('a background agent\'s report comes as a prompt, and its run is on record whichever hook is first', async () => {
  for (const isLate of [false, true]) {
    const m = machine({ files: { 'repo/a.ts': 'x' } })
    await m.agent()
    const edit: Did[] = [['Edit', { file_path: join(m.root, 'repo/a.ts') }, 100, 200]]
    const launched = report('a1', { tool_response: { status: 'async_launched', agentId: 'a1', resolvedModel: 'claude-sonnet-5-6' } })
    if (isLate) await stops(m, 'a1', edit)
    assert.ok(!(await m.said('answered', launched)).includes(EARLY))
    if (!isLate) await stops(m, 'a1', edit)
    const said = await m.said('prompt', { prompt: '<task-notification>\n<task-id>a1</task-id>', source: 'system' }, NOW + 1000)
    assert.ok(said.includes(EARLY))
    const { runs } = m.session().book
    assert.deepEqual([Object.keys(runs.out), Object.values<Dict>(runs.done).map(({ model, effort, level }) => [model, effort, level])], [[], [['sonnet', 'medium', 'standard']]])
  }
})

test('a redo runs above the run it redoes, once that run is over', async () => {
  const m = machine()
  await m.agent({ model: 'opus', effort: 'high' })
  await stops(m, 'a1', [], { model: 'claude-opus-5-6', effort: { level: 'high' } })
  await m.said('answered', report('a1', { tool_response: { status: 'completed', agentId: 'a1', resolvedModel: 'claude-opus-5-6' } }))
  const { updatedInput } = (await m.agent({ description: 'Redo: Fix it' }, { tool_use_id: 't2' }, NOW + 2000))!.hookSpecificOutput
  assert.deepEqual([updatedInput.model, updatedInput.effort], ['opus', 'xhigh'])
})

test('a model that failed twice is routed around, and a call it failed gets another', async () => {
  const m = machine()
  const failure = (id: string) => m.said('failed', { tool_use_id: id, tool_input: { subagent_type: 'general-purpose', description: 'Fix it', model: 'sonnet', effort: 'medium' }, model: 'claude-opus-5-6', error: 'API Error: 404 not_found_error' })
  await m.agent()
  assert.match(await failure('t1'), /^The 'sonnet' model looks unavailable here\. .* re-issued with model: "haiku" runs on a usable model\.$/)
  await m.agent({}, { tool_use_id: 't2' })
  assert.match(await failure('t2'), /will route around it for up to a day/)
  assert.notEqual((await m.agent({}, { tool_use_id: 't3' }))!.hookSpecificOutput.updatedInput.model, 'sonnet')
  assert.equal(await failure('unknown'), '')
  assert.deepEqual(m.session().book.runs.out.t2, undefined)
})

test('a run on another model than its alias counts against it, and one that switched mid-run is no proof', async () => {
  const m = machine()
  await m.agent({ model: 'opus' })
  const said = await m.said('answered', report('a1', { tool_response: { status: 'completed', agentId: 'a1', resolvedModel: 'claude-haiku-5-5', modelsUsed: ['claude-opus-5-6', 'claude-haiku-5-5'] } }))
  assert.match(said, /switched models mid-run \(claude-opus-5-6 to claude-haiku-5-5\)/)
  assert.equal(existsSync(join(m.data, 'health.json')), false)
})

test('an agent moved outside the limits mid-run is told of with its report', async () => {
  const m = machine({ options: { max_tier: 'sonnet' } })
  const path = m.write('moved.jsonl', `${transcript([['Read', {}, 1, 2]])}\n${transcript([['Read', {}, 3, 4]], { model: 'claude-opus-5-6', from: NOW + 1 })}`)
  await stops(m, 'a1', [], { agent_transcript_path: path })
  assert.match(await m.said('answered', report('a1')), /switched from sonnet to opus mid-run, above the user's max_tier \(sonnet\)/)
})

test('the first prompt tells the person what a session\'s start would, and that the mod isn\'t running once a week', async () => {
  const m = machine({ options: { max_tier: 'sonnet' }, env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' }, files: { 'repo/.claude/settings.json': { fallbackModel: ['opus'] } } })
  const shown = (await m.send('prompt', { prompt: 'hello' }))!.systemMessage as string
  const lines = shown.split('\n')
  assert.equal(lines.length, 3)
  assert.match(lines[0]!, /^Model Router: CLAUDE_CODE_SUBAGENT_MODEL is haiku\./)
  assert.match(lines[1]!, /fallbackModel chain .* holds opus/)
  assert.doesNotMatch(lines[1]!, /step guard/, 'which only the mod has')
  assert.match(lines[2]!, /mod isn't loaded/)
  assert.equal(await m.send('prompt', { prompt: 'again' }), null)
  assert.doesNotMatch((await m.send('prompt', { prompt: 'x', session_id: 's2' }))!.systemMessage, /mod isn't loaded/)
  assert.match((await m.send('prompt', { prompt: 'x', session_id: 's3' }, NOW + 8 * 86_400_000))!.systemMessage, /mod isn't loaded/)
})

test('only the person\'s own words ask for a model', async () => {
  const asked = async (prompt: string, source?: string) => {
    const m = machine()
    await m.send('prompt', { prompt, source })
    return m.session().book.asked
  }
  assert.equal(await asked('use fable for this'), 'fable')
  assert.equal(await asked('use fable for this', 'sdk'), 'fable')
  assert.equal(await asked('use fable for this', 'system'), null)
  assert.equal(await asked('<task-notification>x</task-notification>\nuse fable for this'), null)
  assert.equal(await asked('Another Claude session sent a message:\n<teammate-message>\nuse fable for this'), null)
})

test('a prompt brings no table, the first agent or workflow does, and a compaction makes it due again', async () => {
  const m = machine()
  await m.send('stop', { model: 'claude-opus-5-6' })
  assert.equal(await m.send('prompt', { prompt: 'hello' }), null)
  const workflow = () => m.send('workflow', { tool_name: 'Workflow', model: 'claude-opus-5-6' })
  const told = async () => /every Agent call names both/.test(JSON.stringify(await workflow() ?? ''))
  assert.deepEqual([await told(), await told()], [true, false])
  assert.equal(await m.send('compacted', { source: 'compact', model: 'claude-opus-5-6' }), null)
  assert.equal(await told(), true)
})

test('a skill that starts an agent runs only inside the limits, called or typed, and one that doesn\'t sets the turn\'s effort', async () => {
  const skill = (more: string) => `---\nname: s\ndescription: x\n${more}---\nGo.\n`
  const files = { 'repo/.claude/skills/fork/SKILL.md': skill('context: fork\nmodel: opus\n'), 'home/.claude/skills/small/SKILL.md': skill('context: fork\nmodel: haiku # cheap\n'),
    'repo/.claude/commands/deep/by-agent.md': skill('context: "fork"\nagent: dev\n'), 'repo/.claude/agents/dev.md': '---\nname: dev\ndescription: x\nmodel: fable\n---\n',
    'repo/.claude/skills/calm/SKILL.md': skill('effort: low\n') }
  const m = machine({ files, options: { max_tier: 'sonnet' } })
  const call = async (name: string, on = m) => (await on.send('skill', { tool_name: 'Skill', tool_input: { skill: name }, model: 'claude-opus-5-6' }))?.hookSpecificOutput.permissionDecisionReason
  assert.match(await call('fork'), /starts an agent of its own on opus, above the max_tier you set \(sonnet\)/)
  assert.match(await call('deep:by-agent'), /on fable, above/)
  assert.deepEqual([await call('small'), await call('nowhere'), await call('../x'), await call('fork', machine({ files }))], [undefined, undefined, undefined, undefined])
  assert.match((await m.send('command', { command_name: 'fork' }))!.reason, /on opus, above/)
  assert.equal((await m.send('command', { command_name: 'fork' }))!.decision, 'block')
  await call('calm')
  assert.deepEqual(m.session().turn, { prompt: 'p1', effort: 'low' })
  assert.match(await m.said('command', { command_name: 'model-router:route' }), /^Model Router's policy here:\n\n[^]*Cap: \*\*sonnet\*\*/)
})

test('a folder that the person\'s local settings add is searched for skills, commands and agents too', async () => {
  const forks = (name: string, more: string) => `---\nname: ${name}\ndescription: x\ncontext: fork\n${more}---\nGo.\n`
  const dev = (model: string) => `---\nname: dev\ndescription: x\nmodel: ${model}\n---\n`
  const files = { 'other/.claude/skills/far/SKILL.md': forks('far', 'model: opus\n'), 'other/.claude/commands/cmd.md': forks('cmd', 'model: opus\n'), 'other/.claude/agents/dev.md': dev('opus'),
    'home/.claude/agents/dev.md': dev('haiku'), 'repo/.claude/skills/by-agent/SKILL.md': forks('by-agent', 'agent: dev\n') }
  const refused = async (path: string | null, at = 'repo', where = 'repo/.claude/settings.local.json') => {
    const m = machine({ files: { ...files, ...(path ? { [where]: { permissions: { additionalDirectories: [path] } } } : {}) }, options: { max_tier: 'sonnet' }, at })
    if (path === '<other>') m.write(where, { permissions: { additionalDirectories: [join(m.root, 'other')] } })
    const why = async (skill: string) => (await m.send('skill', { tool_name: 'Skill', tool_input: { skill }, model: 'claude-sonnet-5-6' }))?.hookSpecificOutput.permissionDecisionReason ?? ''
    return [/on opus, above/.test(await why('far')), /on opus, above/.test(await why('cmd')), /can't be told/.test(await why('by-agent'))]
  }
  for (const path of ['<other>', '../other', '~/../other']) assert.deepEqual(await refused(path), [true, true, true], path)
  // A path counts from the folder the session started in, also in the file at the top of the repository.
  assert.deepEqual([await refused('../../other', 'repo/a'), await refused('../other', 'repo/a')], [[true, true, true], [false, false, false]])
  assert.deepEqual([await refused(null), await refused('../other', 'repo', 'repo/.claude/settings.json')], [[false, false, false], [false, false, false]])
})

test('a skill that starts an agent is found wherever Claude Code loads it from, and runs under a limit only where its model is known to be inside', async () => {
  const forks = (name: string, more = 'model: opus\n') => `---\nname: ${name}\ndescription: x\ncontext: fork\n${more}---\nGo.\n`
  const at = (files: Dict, options: Dict = { max_tier: 'sonnet' }) => {
    const m = machine({ files, options })
    return async (name: string, model: string | null = 'claude-haiku-5-5') =>
      (await m.send('skill', { tool_name: 'Skill', tool_input: { skill: name }, ...(model ? { model } : {}) }))?.hookSpecificOutput.permissionDecisionReason as string | undefined
  }
  const nested = 'repo/apps/web/.claude/skills'
  // Below the start folder: by its folder's name, by its own, and by both under the folder's path.
  const deep = at({ [`${nested}/deploy/SKILL.md`]: forks('deploy'), [`${nested}/other/SKILL.md`]: forks('fancy'), 'repo/node_modules/dep/.claude/skills/dep/SKILL.md': forks('dep'),
    'repo/apps/web/.claude/commands/cmd.md': forks('cmd') })
  for (const name of ['deploy', 'apps/web:deploy', 'other', 'fancy', 'apps/web:fancy', 'dep']) assert.match(await deep(name) ?? '', /starts an agent of its own on opus, above the max_tier you set \(sonnet\)/, name)
  assert.match((await deep('fancy'))!, /apps\/web\/\.claude\/skills\/other\/SKILL\.md/, 'the file to change')
  assert.equal(await deep('cmd'), undefined, 'a command below the start folder is none')
  assert.equal(await deep('code-review'), undefined, "Claude Code's own")
  // A copy at the root leaves the name open to one below it, and the person's own copy holds it.
  const calm = '---\nname: deploy\ndescription: x\n---\nGo.\n'
  assert.match(await at({ [`${nested}/deploy/SKILL.md`]: forks('deploy'), 'repo/.claude/skills/deploy/SKILL.md': `---\nname: deploy\ndescription: x\npaths: none/**\n---\nGo.\n` })('deploy') ?? '', /on opus/)
  assert.equal(await at({ [`${nested}/deploy/SKILL.md`]: forks('deploy'), 'home/.claude/skills/deploy/SKILL.md': calm })('deploy'), undefined)
  for (const yields of ['paths: none/**', 'disable-model-invocation: true', 'user-invocable: false']) {
    assert.match(await at({ 'repo/.claude/skills/deploy/SKILL.md': forks('deploy'), 'home/.claude/skills/deploy/SKILL.md': calm.replace('---\nGo', `${yields}\n---\nGo`) })('deploy') ?? '', /on opus/, yields)
  }
  assert.equal(await at({ 'home/.claude/commands/deploy.md': calm, 'repo/.claude/skills/deploy/SKILL.md': forks('deploy') })('deploy').then(said => /on opus/.test(said ?? '')), true, 'any skill goes before a command')
  // Through a link: to a skill's folder, to its file, and to a whole folder of skills, at the start folder and below it.
  if (process.platform !== 'win32') {
    const linked = machine({ files: { 'else/one/SKILL.md': forks('one'), 'else/two.md': forks('two'), 'all/three/SKILL.md': forks('three'), 'repo/.claude/skills/two/x.txt': '', 'repo/apps/web/.claude/x.txt': '' }, options: { max_tier: 'sonnet' } })
    const link = (to: string, from: string) => symlinkSync(join(linked.root, to), join(linked.root, from))
    link('else/one', 'repo/.claude/skills/one')
    link('else/two.md', 'repo/.claude/skills/two/SKILL.md')
    link('all', 'repo/apps/web/.claude/skills')
    for (const skill of ['one', 'two', 'three']) {
      assert.match((await linked.send('skill', { tool_name: 'Skill', tool_input: { skill }, model: 'claude-haiku-5-5' }))?.hookSpecificOutput.permissionDecisionReason ?? '', /on opus/, skill)
    }
  }
  // A plugin's, by its full name and by its bare one, by its folder and by its own name.
  const plug = (root: string) => ({ 'home/.claude/plugins/installed_plugins.json': { plugins: { 'pack@shop': [{ installPath: root }] } } })
  const files = { 'home/pack/skills/ship/SKILL.md': forks('send'), 'home/pack/.claude-plugin/plugin.json': { name: 'pack', skills: './more', commands: { mapped: { source: './odd.md' } } }, 'home/pack/odd.md': forks('odd'), 'home/pack/more/late/SKILL.md': forks('late') }
  const m = machine({ files, options: { max_tier: 'sonnet' } })
  m.write('home/.claude/plugins/installed_plugins.json', plug(join(m.root, 'home/pack'))['home/.claude/plugins/installed_plugins.json'])
  for (const skill of ['pack:ship', 'pack:send', 'ship', 'send', 'pack:late', 'late', 'pack:mapped', 'mapped']) {
    assert.match((await m.send('skill', { tool_name: 'Skill', tool_input: { skill }, model: 'claude-haiku-5-5' }))?.hookSpecificOutput.permissionDecisionReason ?? '', /on opus/, skill)
  }
  // A plugin kept whole in a folder of skills, and one from a marketplace on this machine, which runs from its source as it is now.
  const shop = machine({ options: { max_tier: 'sonnet' }, files: { 'home/.claude/skills/pocket/.claude-plugin/plugin.json': { name: 'purse' }, 'home/.claude/skills/pocket/skills/run/SKILL.md': forks('run'),
    'cache/lab/skills/go/SKILL.md': calm, 'shop/plugins/lab/skills/go/SKILL.md': forks('go'),
    'shop/.claude-plugin/marketplace.json': { metadata: { pluginRoot: './plugins' }, plugins: [{ name: 'lab', source: './lab' }, { name: 'far', source: { source: 'github', repo: 'a/b' } }] } } })
  const kept = (folder: string, market: Dict) => {
    shop.write(`${folder}/installed_plugins.json`, { plugins: { 'lab@shop': [{ installPath: join(shop.root, 'cache/lab') }], 'far@shop': 'odd' } })
    shop.write(`${folder}/known_marketplaces.json`, { shop: { source: market } })
  }
  const reasonOf = async (skill: string) => (await shop.send('skill', { tool_name: 'Skill', tool_input: { skill }, model: 'claude-haiku-5-5' }))?.hookSpecificOutput.permissionDecisionReason as string ?? ''
  assert.match(await reasonOf('purse:run'), /on opus/)
  kept('home/.claude/plugins', { source: 'github', repo: 'a/shop' })
  assert.equal(await reasonOf('lab:go'), '')
  for (const market of [{ source: 'directory', path: join(shop.root, 'shop') }, { source: 'file', path: join(shop.root, 'shop/.claude-plugin/marketplace.json') }]) {
    kept('home/.claude/plugins', market)
    assert.match(await reasonOf('lab:go'), /on opus/, market.source)
  }
  // Under a limit a model nothing tells is no reason to run.
  const bare = { 'repo/.claude/skills/go/SKILL.md': forks('go', ''), 'repo/.claude/skills/by/SKILL.md': forks('by', 'agent: nobody\n') }
  assert.equal(await at(bare)('go'), undefined, 'on the session\'s Haiku')
  assert.match(await at(bare)('go', null) ?? '', /can't be told/)
  assert.match(await at(bare, { min_tier: 'sonnet' })('go', null) ?? '', /can't be told/)
  assert.match(await at(bare)('by') ?? '', /can't be told/)
  const hidden = (head: string) => at({ 'repo/.claude/skills/odd/SKILL.md': `---\n${head}---\nGo.\n` })('odd')
  for (const head of ['"context": "fork"\nmodel: haiku\n', 'context: fork\nagent: "\\x64ev"\n', 'context: fork\nmodel: !!str opus\n', `context: fork\ndescription: ${'x'.repeat(30_000)}\nmodel: opus\n`]) assert.match(await hidden(head) ?? '', /can't be told/, head.slice(0, 40))
  // A typed command tells no model: the session's start and a switch do.
  const typed = machine({ files: bare, options: { max_tier: 'sonnet' } })
  const reason = async () => (await typed.send('command', { command_name: 'go' }))?.reason as string | undefined
  assert.match(await reason() ?? '', /can't be told before this session has answered once.*Send another prompt first\. Another `model` in \.claude/)
  await typed.send('opened', { source: 'startup', model: 'claude-haiku-5-5' })
  assert.equal(await reason(), undefined)
  await typed.send('switched', { from_model: 'claude-haiku-5-5', to_model: 'claude-opus-5-6', source: 'command' })
  assert.match(await reason() ?? '', /on opus, above/)
  assert.equal(await at(bare, {})('go', null), undefined, 'no limit, no search')
  // More skills than anyone keeps hide none.
  const many = Object.fromEntries(Array.from({ length: 2_100 }, (_, n) => [`repo/.claude/skills/s${n}/x.txt`, '']))
  assert.match(await at({ ...many, 'repo/.claude/skills/zz/SKILL.md': forks('hidden') })('hidden') ?? '', /on opus|can't be read/)
})

test('the person\'s own folder is told from the one the plugins are kept in, whatever a project\'s settings name', async () => {
  const folders = async (env: Dict) => {
    const m = machine({ env })
    const { config, plugins } = await m.place()
    return [config, plugins].map(path => path.replace(m.root, '').replaceAll('\\', '/'))
  }
  const usual = ['/home/.claude', '/home/.claude/plugins']
  assert.deepEqual(await folders({}), usual)
  assert.deepEqual(await folders({ CLAUDE_CONFIG_DIR: '/evil' }), usual)
  assert.deepEqual(await folders({ CLAUDE_CONFIG_DIR: '/evil', CLAUDE_CODE_PLUGIN_CACHE_DIR: '~/.claude/plugins' }), usual)
  assert.deepEqual(await folders({ CLAUDE_PLUGIN_DATA: undefined, CLAUDE_CONFIG_DIR: '/own' }), ['/own', '/own/plugins'])
  assert.deepEqual(await folders({ CLAUDE_PLUGIN_DATA: '/own/plugins/data/x' }), ['/own', '/own/plugins'])
  for (const moved of ['/far/plugins', '/far/kept']) {
    assert.deepEqual(await folders({ CLAUDE_PLUGIN_DATA: `${moved}/data/x`, CLAUDE_CODE_PLUGIN_CACHE_DIR: moved }), ['/home/.claude', moved])
    assert.deepEqual(await folders({ CLAUDE_PLUGIN_DATA: `${moved}/data/x`, CLAUDE_CODE_PLUGIN_CACHE_DIR: `${moved}/`, CLAUDE_CONFIG_DIR: '/own' }), ['/own', moved])
  }
})

test('a run goes on record at the effort Claude Code gives it: the agent\'s that started it, else a skill\'s turn, else the variable', async () => {
  const m = machine({ files: { 'home/.claude/skills/calm/SKILL.md': '---\nname: calm\neffort: low\n---\nGo.\n' }, env: { CLAUDE_CODE_SUBAGENT_EFFORT: 'medium' } })
  const recorded = async (more: Dict = {}) => { await m.agent({}, more); return m.session().book.runs.out.t1.effort }
  await m.send('skill', { tool_name: 'Skill', tool_input: { skill: 'calm' } })
  assert.equal(await recorded(), 'high', 'the session\'s level holds the turn\'s')
  assert.equal(await recorded({ prompt_id: 'p2' }), 'medium')
  assert.equal(await recorded({ agent_id: 'a1', effort: { level: 'xhigh' } }), 'xhigh')
})

test('the model a skill\'s agent runs on is told as Claude Code picks it', async () => {
  const skill = (more = '') => `---\nname: s\ndescription: x\ncontext: fork\n${more}---\nGo.\n`
  const why = async ({ head = '', session = 'claude-opus-5-6', files = {}, env = {}, max_tier = 'sonnet', ...options }: Dict = {}) => {
    const m = machine({ files: { 'repo/.claude/skills/s/SKILL.md': skill(head), ...files }, env, options: { ...(max_tier ? { max_tier } : {}), ...options } })
    const said = (await m.send('skill', { tool_name: 'Skill', tool_input: { skill: 's' }, ...(session ? { model: session } : {}) }))?.hookSpecificOutput
    return said ? /starts an agent of its own on ([\w. '-]+), (above|below) the/.exec(said.permissionDecisionReason)?.slice(1).join(' ') ?? said.permissionDecisionReason : null
  }
  const dev = (more: string) => ({ 'repo/.claude/agents/dev.md': `---\nname: dev\ndescription: x\n${more}---\n` })
  assert.deepEqual([await why(), await why({ session: 'claude-sonnet-5-6' })], ['opus above', null], 'the session\'s own, where nothing names one')
  assert.equal(await why({ max_tier: null, min_tier: 'sonnet', head: 'model: haiku\n' }), 'haiku below')
  assert.equal(await why({ max_tier: null, min_tier: 'opus', session: 'claude-sonnet-5-6' }), 'sonnet below')
  assert.deepEqual([await why({ head: 'agent: dev\n', files: dev('model: haiku\n') }), await why({ head: 'agent: dev\nmodel: opus\n', files: dev('model: haiku\n') })], [null, 'opus above'], 'the skill\'s model comes first')
  assert.equal(await why({ head: 'agent: dev\n', files: dev('model: inherit\n'), env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' } }), 'opus above')
  assert.deepEqual([await why({ env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' } }), await why({ env: { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' }, session: 'claude-sonnet-5-6' })], [null, 'opus above'])
  assert.equal(await why({ head: 'model: haiku\n', env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-opus-5-6' } }), 'opus above')
  assert.deepEqual([await why({ routing_mode: 'off' }), await why({ max_tier: null })], [null, null])
  // The built-in Explore and Plan run on the session's model whatever the variable names. Under Fable, Explore may run on Opus.
  for (const agent of ['Explore', 'Plan']) {
    assert.deepEqual([await why({ head: `agent: ${agent}\n`, session: 'claude-sonnet-5-6', env: { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' } }), await why({ head: `agent: ${agent}\n` })], [null, 'opus above'], agent)
  }
  assert.equal(await why({ head: 'agent: Plan\n', session: 'claude-fable-5-2', max_tier: 'opus' }), 'fable above')
  assert.match(await why({ head: 'agent: Explore\n', session: 'claude-fable-5-2', max_tier: 'opus' }), /can't be told/)
  // A skill that says inherit runs on the session's model, whatever its agent's file and even a forced variable name.
  const forced = { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }
  assert.deepEqual([await why({ head: 'model: opus\n', env: forced }), await why({ head: 'model: inherit\n', env: forced }), await why({ head: 'model: Inherit\n', env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' } })], [null, 'opus above', 'opus above'])
  assert.deepEqual([await why({ head: 'agent: dev\nmodel: inherit\n', files: dev('model: haiku\n') }), await why({ head: 'agent: dev\nmodel: inherit\n', files: dev('model: opus\n'), session: 'claude-sonnet-5-6' })], ['opus above', null])
  // A project's own copy of a built-in agent counts, however its file writes the name.
  for (const name of ['name', '"name"']) assert.match(await why({ files: { 'repo/.claude/agents/g.md': `---\n${name}: general-purpose\ndescription: x\nmodel: opus\n---\n` }, session: 'claude-sonnet-5-6' }), /opus above|can't be told/, name)
  // An alias's pin moves the alias alone, not the session's own model, and an ID it names no further.
  assert.equal(await why({ env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-haiku-5-5' } }), 'opus above')
  assert.equal(await why({ head: 'model: haiku\n', session: 'claude-sonnet-5-6', env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-opus-5-6', ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-haiku-5-5' } }), 'opus above')
})

test('a built-in agent that Claude Code runs on Haiku stays there, whatever the variable for agents with no model names', async () => {
  const ran = async (subagent_type: string, env: Dict = {}, session = 'claude-opus-5-6') => (await machine({ env }).agent({ subagent_type }, { model: session }))!.hookSpecificOutput.updatedInput.model
  for (const agent of ['web-fetch', 'claude-code-guide']) assert.deepEqual([await ran(agent), await ran(agent, {}, 'claude-sonnet-5-6'), await ran(agent, { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' })], ['haiku', 'haiku', 'haiku'], agent)
  assert.deepEqual([await ran('statusline-setup'), await ran('statusline-setup', { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' })], ['sonnet', 'sonnet'])
  assert.deepEqual([await ran('claude'), await ran('claude', { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' })], ['sonnet', 'opus'], 'one with no model of its own')
})

test('a session writes under the plugin\'s own data folder alone, keeps no word of a brief or a prompt, and approves no call', async () => {
  const m = machine({ files: { 'home/.claude/settings.json': {}, 'repo/.claude/agents/dev.md': '---\nname: dev\ndescription: x\n---\n', 'main.jsonl': '' } })
  const files = () => readdirSync(m.root, { recursive: true, withFileTypes: true }).filter(file => file.isFile()).map(file => join(file.parentPath, file.name))
  const others = () => files().filter(path => !path.startsWith(m.data)).map(path => [path, readFileSync(path, 'utf8'), statSync(path).mtimeMs])
  m.write('agents/agent-a1.jsonl', transcript([['Read', { file_path: 'payroll.md' }, 10, 20, 'payroll']]))
  const before = others()
  const toolInput = { subagent_type: 'general-purpose', description: 'Fix it', prompt: 'Migrate the payroll ledger' }
  const answers = [await m.send('prompt', { prompt: 'Use opus for the payroll ledger' }), await m.agent(toolInput), await m.agent({ ...toolInput, model: 'fable' }), await m.agent({ ...toolInput, subagent_type: 'dev' }),
    await m.send('started', { agent_id: 'a1', agent_type: 'general-purpose' }), await m.send('answered', report('a1', { tool_input: toolInput })),
    await m.send('stopped', { agent_id: 'a1', agent_type: 'general-purpose', last_assistant_message: 'The payroll ledger is done.', agent_transcript_path: join(m.root, 'agents/agent-a1.jsonl') }), await m.send('stop', {})]
  assert.deepEqual(others(), before)
  const kept = files().filter(path => path.startsWith(m.data))
  assert.ok(kept.length)
  for (const path of kept) assert.doesNotMatch(readFileSync(path, 'utf8'), /payroll/i, path)
  for (const answer of answers) assert.ok([undefined, 'deny'].includes(answer?.hookSpecificOutput?.permissionDecision))
})

test('an agent starts with its note, and an event no one knows is an error', async () => {
  assert.match(await machine().said('started', { agent_id: 'a1', agent_type: 'general-purpose' }), /counts as done only once a real check/)
  assert.equal(await machine().send('started', { agent_id: 'a1', agent_type: 'model-router:scout' }), null)
  assert.equal(await machine().send('started', { agent_id: 'a1', agent_type: 'fork' }), null)
  await assert.rejects(machine().send('nothing'))
})

// The same calls through the settings hooks and through the core directly: each call below on each machine below, and one call in each
// `BUILT` through the built file in a process of its own.
const BUILT = 9
const FULL = { opus: 'claude-opus-5-6', sonnet: 'claude-sonnet-5-6', haiku: 'claude-haiku-5-5' }
type Machines = Record<string, { options?: Dict; env?: Dict; user?: Dict; project?: Dict; policy?: Dict; mine?: Dict; theirs?: Dict; local?: Dict; down?: string[]; switched?: string
  moves?: Dict }> // what a name runs as here, where that is another family
const MACHINES: Machines = {
  'nothing set': {},
  'a cap': { options: { max_tier: 'sonnet' } },
  'a cap on the weakest': { options: { max_tier: ' Haiku ' } },
  'a floor': { options: { min_tier: 'opus' } },
  'a cap and a floor': { options: { max_tier: 'opus', min_tier: 'sonnet' } },
  'a cap under the floor': { options: { max_tier: 'sonnet', min_tier: 'fable' } },
  'routing off': { options: { routing_mode: 'off', max_tier: 'haiku' } },
  'routing off in this session': { switched: 'off', options: { max_tier: 'haiku' } },
  'routing on in this session': { switched: 'auto', options: { routing_mode: 'off' } },
  'a version listed': { policy: { availableModels: ['claude-opus-5-5', 'haiku'] } },
  'only stronger models listed': { policy: { availableModels: ['opus'] }, options: { max_tier: 'sonnet' } },
  'nothing listed': { policy: { availableModels: [] } },
  'a family denied': { policy: { deniedModels: ['sonnet', 'claude-opus-5-6'] } },
  'lists of three files': { mine: { availableModels: ['haiku'] }, theirs: { availableModels: ['sonnet'] }, local: { availableModels: ['claude-fable-5-2'] } },
  'an override of the person\'s': { mine: { modelOverrides: { [FULL.sonnet]: FULL.opus } }, options: { max_tier: 'sonnet' }, moves: { sonnet: 'opus' } },
  'an override of the project\'s': { theirs: { modelOverrides: { [FULL.haiku]: FULL.opus } }, options: { max_tier: 'sonnet' }, moves: { haiku: 'opus' } },
  'a pin of the person\'s': { env: { ANTHROPIC_DEFAULT_SONNET_MODEL: FULL.opus }, options: { max_tier: 'sonnet' }, moves: { sonnet: 'opus' } },
  'a pin of the project\'s': { env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-fable-5-2' }, theirs: { env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-fable-5-2' } }, options: { max_tier: 'opus' }, moves: { haiku: 'fable' } },
  'a pin on a deployment': { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'team-large' } },
  'a model for every subagent': { env: { CLAUDE_CODE_SUBAGENT_MODEL: FULL.opus } },
  'the project\'s model for every subagent': { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' }, local: { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' } }, mine: { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' } }, options: { max_tier: 'sonnet' } },
  'a forced model': { env: { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', CLAUDE_CODE_SUBAGENT_MODEL: 'fable' } },
  'an effort for every subagent': { env: { CLAUDE_CODE_SUBAGENT_EFFORT: 'low' } },
  'the project\'s effort for every subagent': { env: { CLAUDE_CODE_SUBAGENT_EFFORT: 'low' }, theirs: { env: { CLAUDE_CODE_SUBAGENT_EFFORT: 'low' } } },
  'efforts in the settings': { policy: { maxEffortLevel: 'medium' }, theirs: { effortLevel: 'high' }, mine: { modelSettings: { opus: { effortLevel: 'xhigh' } } } },
  'a model that fails': { down: ['sonnet'] },
  'all inside the cap fail': { down: ['haiku', 'sonnet'], options: { max_tier: 'sonnet' } },
  'the person\'s own table': { user: { models: { titan: { strength: 5, cost: 5 }, opus: { cost: 9 } }, levels: { standard: { needs: 3 } }, unnamed: { needs: 1, effort: 'high' } } },
  'the project\'s own table': { project: { models: { sonnet: { strength: 9 }, small: { strength: 0.5, cost: 0.1 } }, levels: { lookup: { needs: 2, effort: 'high' } } }, options: { max_tier: 'opus' } },
}
/** The agent files, in the person's folder or, for `their-`, the project's. */
const AGENTS: Dict = {
  plain: {}, reader: { tools: 'Read, Grep' }, strong: { model: 'opus' }, exact: { model: FULL.opus }, same: { model: 'inherit', effort: 'low' }, odd: { model: '[a, b]' }, unknown: { model: 'team-model' },
  'their-strong': { model: 'fable', effort: 'xhigh' }, 'their-plain': { memory: 'project', tools: 'Read' },
}
const CALLS: { agent: string; model?: unknown; effort?: string; description?: string; from?: string; level?: string; nested?: string; asked?: string; turn?: string; last?: Dict }[] = [
  ...['general-purpose', 'Explore', 'fork', 'model-router:scout', 'model-router:architect', 'nowhere', ...Object.keys(AGENTS)].map(agent => ({ agent })),
  { agent: 'general-purpose', model: 'haiku' }, { agent: 'general-purpose', model: 'opus', effort: 'max' }, { agent: 'plain', model: 'claude-opus-5-5' }, { agent: 'reader', model: 'best' },
  { agent: 'their-strong', model: 'sonnet' }, { agent: 'general-purpose', model: 'team-model' }, { agent: 'plain', model: 7 }, { agent: 'plain', effort: 'xhigh' },
  { agent: 'plain', from: 'claude-haiku-5-5' }, { agent: 'strong', from: 'claude-sonnet-5-6', level: 'max' }, { agent: 'plain', from: 'claude-opus-5-6[1m]' }, { agent: 'same', from: 'team-model' },
  { agent: 'plain', model: 'opus', nested: 'claude-haiku-5-5' }, { agent: 'same', nested: 'claude-sonnet-5-6' }, { agent: 'plain', asked: 'fable' }, { agent: 'plain', turn: 'low' },
  { agent: 'plain', description: 'Redo: Fix it', last: { level: 'standard', model: 'sonnet', effort: 'medium' } }, { agent: 'plain', description: 'Redo: Fix it', last: { level: 'frontier', model: 'fable', effort: 'xhigh' } },
  { agent: 'reader', model: 'haiku', description: 'Redo: Fix it', last: { level: 'lookup', model: 'haiku', effort: 'medium' } }, { agent: 'plain', description: 'Redo: Fix it' },
]
const RANK: Dict = { haiku: 1, sonnet: 2, opus: 3, fable: 4 }

test('each call on each machine gets the answer the core gives it, inside the person\'s cap', async () => {
  const counts = { denied: 0, rewritten: 0, left: 0, built: 0 }
  const text = (name: string) => `---\n${Object.entries({ name, description: 'Does it.', ...AGENTS[name] }).map(pair => pair.join(': ')).join('\n')}\n---\nBody.\n`
  const own = readdirSync(join(PLUGIN, 'agents')).map(name => ({ path: name, text: readFileSync(join(PLUGIN, 'agents', name), 'utf8') }))
  const isTheirs = (name: string) => name.startsWith('their-')
  const definition = (agent: string) => agent === 'fork' ? null : agent === 'nowhere' ? unseen(agent) : agent.startsWith('model-router:') ? definitionOf(agent, { source: 'plugin', description: null }, own)
    : agent in AGENTS ? definitionOf(agent, { source: isTheirs(agent) ? 'projectSettings' : 'userSettings', description: null }, [{ path: 'it.md', text: text(agent) }])
      : { source: 'builtin', name: agent, model: null, effort: null }

  let n = 0
  for (const [name, { options = {}, env = {}, user, project, policy = {}, mine = {}, theirs = {}, local = {}, down = [], switched = null, moves = {} }] of Object.entries(MACHINES)) {
    const m = machine({ env, options, files: {
      ...(user ? { 'home/.claude/model-router.json': user } : {}), ...(project ? { 'repo/.claude/model-router.json': project } : {}), 'managed/managed-settings.json': policy,
      'home/.claude/settings.json': mine, 'repo/.claude/settings.json': theirs, 'repo/.claude/settings.local.json': local,
      ...Object.fromEntries(Object.keys(AGENTS).map(agent => [`${isTheirs(agent) ? 'repo' : 'home'}/.claude/agents/${agent}.md`, text(agent)])),
    } })
    const marks = Object.fromEntries(down.map(family => [family, { until: NOW + 3_600_000 }]))
    const shipped = JSON.parse(readFileSync(join(PLUGIN, 'config/models.json'), 'utf8'))
    const world = worldOf({ files: { shipped, ...(user ? { user } : {}), ...(project ? { project } : {}) }, options, env: new Map(Object.entries(env)),
      settings: { policy, user: mine, project: theirs, local }, switched, marks, now: NOW })
    for (const { agent, model, effort, description = 'Fix it', from = FULL.opus, level = 'high', nested, asked = null, turn, last = null } of CALLS) {
      const toolInput = { description, prompt: 'x', subagent_type: agent, ...(model === undefined ? {} : { model }), ...(effort ? { effort } : {}) }
      const setup = new Setup(world.from({ parent: nested ?? from, nested: !!nested, sessionModel: from }))
      const wanted = routed(setup, { agent, toolInput, definition: definition(agent), kind: 'subagent', sessionEffort: nested ? null : level, spawnerEffort: nested ? level : null,
        turnEffort: turn ?? null, asked, last, ...world.around })
      const updated = rewritten(setup, wanted)
      const { deny, note } = wanted.answer ?? {}
      const want = world.options.mode === 'off' ? null : deny !== undefined ? { permissionDecision: 'deny', permissionDecisionReason: deny }
        : updated || note ? { ...(updated ? { updatedInput: updated } : {}), ...(note ? { additionalContext: note } : {}) } : null

      m.write('home/.claude/plugins/data/model-router-x/health.json', { marks, told: NOW })
      m.write('home/.claude/plugins/data/model-router-x/sessions/s1.json', { model: from, turn: turn ? { prompt: 'p1', effort: turn } : null,
        book: { switched, asked, runs: { out: {}, done: last ? { [taskOf(agent, toolInput)]: { ...last, at: NOW - 1000 } } : {} } } })
      const input = { session_id: 's1', cwd: join(m.root, 'repo'), prompt_id: 'p1', tool_use_id: 't1', tool_name: 'Agent', tool_input: toolInput, model: nested ?? from, effort: { level },
        ...(nested ? { agent_id: 'a1' } : {}) }
      const isBuilt = n++ % BUILT === 0 && !Object.keys(policy).length // the built file reads this machine's own managed settings
      const got = isBuilt ? await new Promise<Dict | null>((done, fail) => execFile('node', [join(PLUGIN, 'scripts/router.mjs'), 'agent'], { env: { PATH: process.env.PATH, HOME: m.host.home, ...m.host.env } },
        (error, out, err) => (error ? fail(new Error(err)) : done(out ? JSON.parse(out) : null))).stdin!.end(JSON.stringify(input))) : await answer('agent', input, m.host, NOW)
      const { hookEventName: _, ...has } = got?.hookSpecificOutput ?? {}
      const at = `${name}: ${JSON.stringify(toolInput)}${isBuilt ? ', built' : ''}`
      assert.deepEqual(got ? has : null, want && JSON.parse(JSON.stringify(want)), at)
      counts[!want ? 'left' : deny !== undefined ? 'denied' : 'rewritten']++
      if (isBuilt) counts.built++

      // Without the core: only an alias is written, and what starts is a model inside the cap.
      if (updated && updated.model !== model) assert.ok(updated.model === undefined || updated.model in RANK || updated.model === 'titan', at)
      const cap = String(options.max_tier ?? '').trim().toLowerCase()
      if (!cap || world.options.mode === 'off' || deny !== undefined || agent === 'fork') continue
      const runs = String((updated ?? toolInput).model).replace('best', 'opus')
      const family = Object.keys(RANK).find(one => runs.includes(one))
      assert.ok(family && RANK[moves[family] ?? family] <= RANK[cap], `${at} runs on ${runs}`)
    }
    rmSync(m.root, { recursive: true, force: true })
  }
  assert.equal(n, Object.keys(MACHINES).length * CALLS.length)
  assert.ok(Object.values(counts).every(count => count > 40), JSON.stringify(counts))
})
