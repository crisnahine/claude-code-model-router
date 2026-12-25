// What max_tier holds of an agent beyond its own requests, and what is told of the rest.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { moment } from './host.ts'
import { play } from './play.ts'

const [FABLE, OPUS, SONNET, HAIKU] = ['claude-fable-5-2', 'claude-opus-5-6', 'claude-sonnet-5-6', 'claude-haiku-5-5']
const NAME = 'CLAUDE_CODE_WEB_SEARCH_MODEL'
const PROJECT = { files: { 'repo/.claude/settings.json': { env: { [NAME]: FABLE } } }, env: { [NAME]: FABLE } }
type Session = Awaited<ReturnType<typeof play>>
const group = (type: string, model?: string) => ({ hooks: [{ type, prompt: 'p', ...(model ? { model } : {}) }] })
/** Claude Code merges its settings, whose `sources` each hold some, and takes the mod's answer. The last source that names a key wins, but the hooks of all run. */
async function merge({ fire }: Session, sources: Record<string, any>): Promise<any> {
  const layers = Object.entries(sources).map(([source, settings]) => ({ source, settings }))
  const hooks: Record<string, any[]> = {}
  for (const { settings } of layers) for (const [event, groups] of Object.entries(settings.hooks ?? {})) hooks[event] = [...hooks[event] ?? [], ...groups as any[]]
  const value = { ...Object.assign({}, ...layers.map(({ settings }) => settings)), ...(Object.keys(hooks).length ? { hooks } : {}) }
  return (await fire('settings.read', { layers }, async () => ({ value }))).value
}

/** An agent's search that has begun, with what the variable says to it, and how it ends. */
async function search({ tool, variables }: Session, agentId: string | undefined, more: object = {}) {
  let [at, end] = [undefined as string | undefined, (_?: Error): void => {}]
  const over = new Promise<void>((done, fail) => { end = error => (error ? fail(error) : done()) })
  const answer = tool('WebSearch', { query: 'q' }, { agentId, run: async () => { at = variables[NAME]; await over }, ...more })
  answer.catch(() => {})
  await moment()
  await moment()
  return { at, ends: async () => { end(); await answer }, fails: async () => { end(new Error('no')); await assert.rejects(answer) } }
}

test("an agent's web search runs on a model inside max_tier, and afterwards the variable is as it was, also after one that failed or was cut off", async () => {
  for (const [given, was] of [[{}, undefined], [PROJECT, FABLE], [{ env: { [NAME]: 'inherit' } }, 'inherit']] as const) {
    const session = await play({ options: { max_tier: 'sonnet' }, model: FABLE, ...given })
    await session.step({ agentId: 'a1', model: FABLE })
    const one = await search(session, 'a1')
    assert.match(String(one.at), /sonnet/)
    await one.ends()
    assert.equal(session.variables[NAME], was)
    assert.equal(NAME in session.variables, was !== undefined)
    await (await search(session, 'a1')).fails()
    assert.equal(session.variables[NAME], was, 'a search that failed')
    const cut = new AbortController()
    assert.match(String((await search(session, 'a1', { signal: cut.signal })).at), /sonnet/)
    cut.abort()
    await moment()
    assert.equal(session.variables[NAME], was, 'one that never answers')
    assert.equal((await search(session, undefined)).at, was, "the main conversation's own")
  }
})

test('of two agents held to different models that search at once, each runs inside the limits and the last one to end puts the variable back', async () => {
  for (const isFirstOut of [true, false]) {
    for (const [given, was] of [[{}, undefined], [PROJECT, FABLE]] as const) {
      const session = await play({ options: { max_tier: 'opus', min_tier: 'sonnet' }, model: FABLE, ...given })
      await session.step({ agentId: 'a1', model: FABLE })
      await session.step({ agentId: 'a2', model: HAIKU })
      const [one, two] = [await search(session, 'a1'), await search(session, 'a2')]
      assert.match(String(one.at), /opus/)
      assert.match(String(two.at), was ? /opus/ : /sonnet/, 'what a project names is held as it is, whoever searches')
      const [first, last] = isFirstOut ? [one, two] : [two, one]
      await first.ends()
      assert.match(String(session.variables[NAME]), /opus|sonnet/)
      await last.ends()
      assert.equal(session.variables[NAME], was)
    }
  }
})

test("a reload of the mod while an agent searches brings the variable's old value back, whichever load ends last", async () => {
  for (const [given, was] of [[{}, undefined], [PROJECT, FABLE]] as const) {
    const session = await play({ options: { max_tier: 'sonnet' }, model: FABLE, ...given })
    const reload = async () => { session.load(); await session.fire('session.start', { cwd: `${session.top}/repo`, surface: null, isInteractive: false }) }
    await session.step({ agentId: 'a1', model: FABLE })
    const old = await search(session, 'a1')
    await reload()
    assert.equal(session.variables[NAME], was, 'the old load may never get to it')
    await session.step({ agentId: 'a2', model: FABLE })
    const young = await search(session, 'a2')
    assert.match(String(young.at), /sonnet/)
    await old.ends()
    await young.ends()
    assert.equal(session.variables[NAME], was)
    const next = await search(session, 'a2')
    await reload()
    await next.ends()
    assert.equal(session.variables[NAME], was)
  }
})

test('/model-router off puts the variable back at once, and a value somebody set meanwhile stays', async () => {
  const session = await play({ options: { max_tier: 'sonnet' }, model: FABLE, ...PROJECT })
  await session.step({ agentId: 'a1', model: FABLE })
  const one = await search(session, 'a1')
  await session.fire('command.run', { command: 'model-router', args: 'off' })
  assert.equal(session.variables[NAME], FABLE)
  await one.ends()
  assert.equal(session.variables[NAME], FABLE)
  assert.equal((await search(session, 'a1')).at, FABLE, 'nothing is held while routing is off')
  await session.fire('command.run', { command: 'model-router', args: 'on' })
  const two = await search(session, 'a1')
  assert.match(String(two.at), /sonnet/)
  session.variables[NAME] = 'opus'
  await two.ends()
  assert.equal(session.variables[NAME], 'opus')
})

test('with no max_tier, and for a search managed settings name the model of, the variable is never written', async () => {
  const policy = { env: { [NAME]: FABLE } }
  for (const [options, more] of [[{}, {}], [{ min_tier: 'sonnet' }, {}], [{ max_tier: 'sonnet' }, { settings: { policy } }], [{ max_tier: 'fable' }, {}]] as const) {
    const session = await play({ options, model: FABLE, ...PROJECT, ...more })
    await session.step({ agentId: 'a1', model: FABLE })
    const one = await search(session, 'a1')
    assert.equal(one.at, FABLE)
    await one.ends()
    assert.deepEqual([NAME in session.seen.env, await session.state.get('model-router.search')], [false, undefined], JSON.stringify(options))
  }
})

test("a project's advisor above max_tier is named once it runs too, where Claude Code names its model among the flags", async () => {
  const files = { 'repo/.claude/settings.json': { advisorModel: 'fable' } }
  const notices = async (settings: object) => (await play({ options: { max_tier: 'sonnet' }, files, settings: { project: files['repo/.claude/settings.json'], ...settings } })).seen.logs.filter(line => line.includes('advisorModel'))
  assert.equal((await notices({})).length, 1)
  assert.equal((await notices({ flag: { advisorModel: 'fable' } })).length, 1)
  assert.equal((await notices({ flag: { advisorModel: 'opus' } })).length, 0, 'what the person started the session with')
  assert.equal((await notices({ policy: { advisorModel: 'fable' } })).length, 0)
})

test("Claude is told of a model above max_tier that an agent's usage names and the router heard no request on, once", async () => {
  const session = await play({ options: { max_tier: 'sonnet' }, model: FABLE })
  const told = async (...unheard: string[]) => (await session.agent({ model: 'sonnet' }, { runs: () => SONNET, unheard })).context.filter(line => line.includes("that the router isn't told of"))
  const [line, ...more] = await told(OPUS)
  assert.match(line!, /advisor, went out on claude-opus-5-6, above the user's max_tier \(sonnet\)\. Say so/)
  assert.deepEqual(more, [])
  assert.deepEqual(await told(HAIKU, 'claude-sonnet-5-5'), [])
  const free = await play({ model: FABLE })
  const { context } = await free.agent({}, { runs: () => SONNET, unheard: [FABLE] })
  assert.ok(!context.some(line => line.includes("isn't told of")), 'no limit')
})

test('the person is told once of a mod that moves a held request outside the limits', async () => {
  const session = await play({ options: { max_tier: 'sonnet' }, model: FABLE })
  const told = () => session.seen.logs.filter(line => line.startsWith('The mod of the plugin other'))
  await session.step({ agentId: 'a1', model: FABLE }, {}, { moved: e => ({ ...e, model: HAIKU }) })
  assert.deepEqual(told(), [], 'inside them')
  for (let index = 0; index < 2; index++) await session.step({ agentId: 'a1', model: FABLE }, {}, { moved: e => ({ ...e, model: FABLE }) })
  assert.equal(told().length, 1)
  assert.match(told()[0]!, / Turn that plugin off\.$/)
  const asked = await play({ options: { max_tier: 'sonnet' }, model: FABLE })
  await merge(asked, {})
  await asked.step({ agentId: 'a1', model: FABLE }, {}, { moved: e => ({ ...e, model: FABLE }) })
  assert.match(asked.seen.logs.at(-1)!, / To give the router the last word, add "appendPlugins": \["model-router@claude-code-model-router"\] to your own /)
})

test('under max_tier a hook that settings name runs inside it, whoever named it, and one of managed settings stays', async () => {
  const hooks = { Stop: [group('agent', FABLE), group('prompt', 'fable'), group('agent', 'haiku'), group('agent')], PreToolUse: [group('agent', 'opus')] }
  const session = await play({ options: { max_tier: 'sonnet' } })
  for (const source of ['user', 'project', 'local', 'flag']) {
    const { hooks: held } = await merge(session, { [source]: { hooks } })
    assert.deepEqual(held, { Stop: [group('agent', 'sonnet'), group('prompt', 'fable'), group('agent', 'haiku'), group('agent')], PreToolUse: [group('agent', 'sonnet')] }, `${source}: a prompt hook needs an ID, and none is known yet`)
  }
  assert.deepEqual((await merge(session, { project: { hooks }, policy: { hooks: { PreToolUse: hooks.PreToolUse } } })).hooks.PreToolUse, [group('agent', 'opus'), group('agent', 'opus')], 'the same as managed settings name')
  const pinned = await play({ options: { max_tier: 'sonnet' }, env: { ANTHROPIC_DEFAULT_SONNET_MODEL: SONNET } })
  assert.deepEqual((await merge(pinned, { user: { hooks } })).hooks.Stop[1], group('prompt', SONNET))
  const moved = await play({ options: { max_tier: 'opus' }, env: { ANTHROPIC_DEFAULT_OPUS_MODEL: FABLE } })
  assert.notDeepEqual((await merge(moved, { user: { hooks } })).hooks.PreToolUse, hooks.PreToolUse, 'an alias that a variable runs on a stronger model')
})

test("under max_tier a project's advisor gives way to the person's, and the person's own stays", async () => {
  const session = await play({ options: { max_tier: 'sonnet' } })
  const advisor = async (sources: Record<string, any>) => (await merge(session, sources)).advisorModel
  assert.equal(await advisor({ project: { advisorModel: 'fable' } }), undefined)
  assert.equal(await advisor({ user: { advisorModel: 'opus' }, project: { advisorModel: 'fable' }, flag: { advisorModel: 'fable' } }), 'opus')
  assert.equal(await advisor({ user: { advisorModel: 'fable' } }), 'fable')
  assert.equal(await advisor({ project: { advisorModel: 'haiku' } }), 'haiku')
  assert.equal(await advisor({ project: { advisorModel: 'fable' }, policy: { advisorModel: 'fable' } }), 'fable')
})

test('with no max_tier, with routing off and where anything fails the settings pass as they came, and with no limit nothing is read', async () => {
  const settings = { hooks: { Stop: [group('agent', FABLE), group('prompt', FABLE)] }, advisorModel: 'fable', env: { A: '1' } }
  for (const options of [{}, { min_tier: 'sonnet' }, { max_tier: 'sonnet', routing_mode: 'off' }]) {
    const session = await play({ options })
    const reads = session.reads.length
    assert.deepEqual(await merge(session, { project: settings }), settings, JSON.stringify(options))
    assert.equal(session.reads.length, reads)
  }
  const broken = await play({ options: { max_tier: 'sonnet' } })
  broken.$.settings.read = () => { throw new Error('no') }
  broken.$.env.get = () => { throw new Error('no') }
  assert.deepEqual(await merge(broken, { project: settings }), settings)
  assert.deepEqual(await merge(await play({ options: { max_tier: 'sonnet' } }), { project: { hooks: { Stop: [{}] } } }), { hooks: { Stop: [{}] } })
  const denied = await play({ options: { max_tier: 'sonnet' } })
  assert.deepEqual(await denied.fire('settings.read', { layers: [] }, async () => ({ deny: 'no' })), { deny: 'no' })
})

test('/model-router off says what comes back only with the next merge of the settings, and on what is held only then', async () => {
  const session = await play({ options: { max_tier: 'sonnet' } })
  const run = async (args: string) => (await session.fire('command.run', { command: 'model-router', args })).text
  assert.doesNotMatch(await run('off'), /settings file/)
  await run('on')
  const settings = { user: { hooks: { Stop: [group('agent', FABLE)] } } }
  await merge(session, settings)
  assert.match(await run('off'), / A hook's model that the router held comes back once a settings file changes, or when you start Claude Code again\.$/)
  assert.deepEqual((await merge(session, settings)).hooks, settings.user.hooks)
  assert.match(await run('on'), / A hook's model above max_tier is held once a settings file changes, or when you start Claude Code again\.$/)
  assert.notDeepEqual((await merge(session, settings)).hooks, settings.user.hooks)
  assert.doesNotMatch(await run('on'), /settings file/)
  await merge(session, { ...settings, project: { advisorModel: 'fable' } })
  assert.match(await run('off'), / A hook's model or a project's advisor that the router held comes back once/)
})

test("where the mod isn't asked about the settings or is asked too late, a variable turns a project's advisor off until nothing holds it", async () => {
  const OFF = 'CLAUDE_CODE_DISABLE_ADVISOR_TOOL'
  const files = { 'repo/.claude/settings.json': { advisorModel: 'fable', hooks: { Stop: [group('agent', FABLE)] } } }
  const given = { files, settings: { project: files['repo/.claude/settings.json'] } }
  const start = async (session: Session, options = {}) => { session.load(options as any); await session.fire('session.start', { cwd: `${session.top}/repo`, surface: null, isInteractive: false }) }
  const session = await play({ options: { max_tier: 'sonnet' }, ...given })
  assert.equal(session.variables[OFF], '1')
  assert.ok(session.seen.logs.some(line => /advisorModel in this project's .* so the router turns the advisor off in this session\. To consult one, name it as you start Claude Code/.test(line)))
  assert.ok(session.seen.logs.some(line => /^A hook in this project's .*settings\.json runs on claude-fable-5-2, above .* can't hold there/.test(line)))
  await session.fire('command.run', { command: 'model-router', args: 'off' })
  assert.equal(session.variables[OFF], undefined)
  await session.fire('command.run', { command: 'model-router', args: 'on' })
  assert.equal(session.variables[OFF], '1')
  await start(session, { max_tier: 'none' })
  assert.equal(session.variables[OFF], undefined, 'a load of the mod with no limit')
  await start(session, { max_tier: 'sonnet' })
  await session.fire('session.end', { reason: 'unload' })
  assert.equal(session.variables[OFF], undefined, 'the mod turned off')
  const own = await play({ options: { max_tier: 'sonnet' }, ...given, env: { [OFF]: '1' } })
  await own.fire('command.run', { command: 'model-router', args: 'off' })
  assert.equal(own.variables[OFF], '1', "the person's own")
  for (const options of [{}, { max_tier: 'fable' }]) assert.equal((await play({ options, ...given })).variables[OFF], undefined)
  const theirs = await play({ options: { max_tier: 'sonnet' }, files, settings: { ...given.settings, user: { advisorModel: 'fable' } } })
  assert.equal(theirs.variables[OFF], undefined, 'the person names the same')
  const terminal = await play({ options: { max_tier: 'sonnet' }, ...given, begin: false })
  await merge(terminal, { project: files['repo/.claude/settings.json'] })
  await terminal.fire('session.start', { cwd: `${terminal.top}/repo`, surface: null, isInteractive: true })
  await merge(terminal, { project: files['repo/.claude/settings.json'] })
  assert.equal(terminal.variables[OFF], '1', 'a terminal took it from the files before')
  for (const isEarly of [true, false]) {
    const asked = await play({ options: { max_tier: 'sonnet' }, ...given, begin: !isEarly })
    await merge(asked, { project: files['repo/.claude/settings.json'] })
    if (isEarly) await asked.fire('session.start', { cwd: `${asked.top}/repo`, surface: null, isInteractive: false })
    assert.equal(asked.variables[OFF], undefined, 'the settings leave it out there')
    if (isEarly) assert.ok(asked.seen.logs.some(line => line.includes('so the router leaves it out here')) && !asked.seen.logs.some(line => line.startsWith('A hook in')))
  }
})

test('the models of --fallback-model count as the chain, inside the limits, and with no limit no process is started for them', async () => {
  const line = `claude --fallback-model ${FABLE},${HAIKU} -p go`
  const given = (options: object) => play({ options, model: OPUS, begin: false })
  const start = async (options: object) => {
    const session = await given(options)
    const ran: string[][] = []
    const { run } = session.$.process
    session.$.process.run = async (argv: string[]) => { ran.push(argv); return argv[0] === 'sh' ? { exitCode: 0, stdout: `--max-turns=\n${line}\n`, stderr: '' } : run(argv) }
    await session.fire('session.start', { cwd: `${session.top}/repo`, surface: null, isInteractive: false })
    await moment()
    return { ...session, ran }
  }
  const session = await start({ max_tier: 'sonnet' })
  await session.step({ agentId: 'a1', model: SONNET, messageCount: 4 }, { usage: null, stopReason: null })
  assert.match((await session.step({ agentId: 'a1', model: FABLE, messageCount: 4 })).sent!.model, /haiku/)
  const free = await start({})
  assert.deepEqual(free.ran.filter(argv => argv[0] === 'sh'), [])
})

test("a hook above max_tier that no settings name brings one notice: a skill's, or another plugin's or an agent's file once it ran", async () => {
  const session = await play({ options: { max_tier: 'sonnet' } })
  const told = () => session.seen.logs.filter(line => line.startsWith('A hook in '))
  const ended = async ({ fire }: Session, model: string, agent_id = 'hook-agent-1') => { await fire('classic.SubagentStop', { hook_event_name: 'SubagentStop', agent_id, model }); await moment() }
  await session.loads('seek', { hooks: { Stop: [group('agent', FABLE)] } })
  await session.loads('mild', { hooks: { Stop: [group('agent', 'haiku'), group('command')] } })
  await moment()
  assert.equal(told().length, 1)
  assert.match(told()[0]!, /^A hook in the skill seek runs on claude-fable-5-2, above the max_tier you set \(sonnet\)/)
  await ended(session, SONNET)
  await ended(session, FABLE, 'a1')
  assert.equal(told().length, 1)
  await ended(session, FABLE)
  await ended(session, FABLE)
  assert.match(told()[1]!, /^A hook in another plugin's or an agent's file runs on claude-fable-5-2/)
  assert.equal(told().length, 2)
  const managed = await play({ options: { max_tier: 'sonnet' } })
  await merge(managed, { policy: { hooks: { Stop: [group('agent', 'fable')] } } })
  await ended(managed, FABLE)
  const free = await play()
  await free.loads('seek', { hooks: { Stop: [group('agent', FABLE)] } })
  await ended(free, FABLE)
  assert.deepEqual([...managed.seen.logs, ...free.seen.logs].filter(line => line.startsWith('A hook in ')), [])
})

test('a project that puts the session itself above max_tier is named, with the file and the key', async () => {
  const told = async (settings: object, { model = FABLE, options = { max_tier: 'opus' } as object, env = {} } = {}) =>
    (await play({ options, model, env, files: { 'repo/.claude/settings.json': settings }, settings: { project: settings } })).seen.logs.filter(line => line.startsWith('This session itself'))
  assert.deepEqual(await told({ model: 'fable' }), ["This session itself runs on claude-fable-5-2, above the max_tier you set (opus), which holds agents alone, and this project's .claude/settings.json sets `model`. /model changes the model for this session."])
  assert.match((await told({ agent: 'rev' }))[0]!, /sets `agent`/)
  for (const name of ['ANTHROPIC_MODEL', 'ANTHROPIC_DEFAULT_MODEL']) assert.match((await told({ env: { [name]: 'fable' } }, { env: { [name]: 'fable' } }))[0]!, new RegExp(`sets \`${name}\``))
  assert.deepEqual([await told({ model: 'fable' }, { model: OPUS }), await told({ model: 'opus' }), await told({ model: 'fable' }, { options: {} }), await told({})], [[], [], [], []])
})
