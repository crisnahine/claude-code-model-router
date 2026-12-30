// What max_tier holds of an agent beyond its own requests, and what is told of the rest.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { test } from 'node:test'
import { moment } from './host.ts'
import { breaks, play } from './play.ts'

const [FABLE, OPUS, SONNET, HAIKU] = ['claude-fable-5-2', 'claude-opus-5-6', 'claude-sonnet-5-6', 'claude-haiku-5-5']
const NAME = 'CLAUDE_CODE_WEB_SEARCH_MODEL'
const PROJECT = { files: { 'repo/.claude/settings.json': { env: { [NAME]: FABLE } } }, env: { [NAME]: FABLE } }
const [DISABLED, NOTE] = ['CLAUDE_CODE_DISABLE_ADVISOR_TOOL', 'MODEL_ROUTER_ADVISOR']
const [QUIET, OURS] = ['CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES', 'MODEL_ROUTER_PROGRESS']
type Session = Awaited<ReturnType<typeof play>>
const starts = (session: Session) => session.fire('session.start', { cwd: `${session.top}/repo`, surface: null, isInteractive: true })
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
  let [at, isRun, end] = [undefined as string | undefined, false, (_?: Error): void => {}]
  const over = new Promise<void>((done, fail) => { end = error => (error ? fail(error) : done()) })
  const answer = tool('WebSearch', { query: 'q' }, { agentId, run: async () => { [at, isRun] = [variables[NAME], true]; await over }, ...more })
  answer.catch(() => {})
  await moment()
  await moment()
  return { at, isRun, ends: async () => { end(); await answer }, fails: async () => { end(new Error('no')); await assert.rejects(answer) } }
}

test("an agent's web search runs on a model inside max_tier, and afterwards the variable is as it was, also after one that failed or was cut off", async () => {
  breaks(/: no$/)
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
    const [both, still] = [new AbortController(), await search(session, 'a1')]
    const settles = await search(session, 'a1', { signal: both.signal })
    both.abort()
    await settles.fails()
    assert.match(String(session.variables[NAME]), /sonnet/, 'one that is cut off and then fails too, while another goes on')
    await still.ends()
    await (await search(session, 'a1')).ends()
    assert.equal(session.variables[NAME], was, 'and after them')
    assert.equal((await search(session, undefined)).at, was, "the main conversation's own")
    await search(session, 'a1')
    await session.fire('session.end', { reason: 'unload' })
    assert.equal(session.variables[NAME], was, 'the mod turned off while one is under way')
  }
})

test("where the variable says inherit, the search of an agent inside max_tier runs on the agent's own model", async () => {
  const session = await play({ options: { max_tier: 'sonnet' }, model: FABLE, env: { [NAME]: 'inherit' } })
  await session.step({ agentId: 'a1', model: HAIKU })
  assert.equal((await search(session, 'a1')).at, 'inherit')
})

test("a list that leaves no model open inside max_tier lets no agent's search go past it, whoever wrote the list", async () => {
  for (const source of ['project', 'user']) {
    const session = await play({ options: { max_tier: 'opus' }, model: OPUS, settings: { [source]: { availableModels: ['fable'], env: { [NAME]: FABLE } } }, env: { [NAME]: FABLE } })
    await session.step({ agentId: 'a1', model: OPUS })
    const one = await search(session, 'a1')
    assert.equal(one.at, 'inherit', `${source}: the agent's own model is inside`)
    await one.ends()
    assert.equal(session.variables[NAME], FABLE)
    const { set } = session.$.env
    session.$.env.set = async (name: string, value?: string) => (name === NAME ? { deny: 'held' } : set(name, value))
    const { deny } = await session.tool('WebSearch', { query: 'q' }, { agentId: 'a1', run: async () => assert.fail('it would run on Fable') })
    assert.match(deny, /so this search didn't run/, `${source}: where the variable can't be set`)
  }
  // The limit came while this one worked, so no request of its own was held yet.
  const late = await play({ options: { max_tier: 'opus' }, model: OPUS, settings: { project: { availableModels: ['fable'] } } })
  late.engine.agents = [{ id: 'a1', model: FABLE }]
  let isRun = false
  const { deny } = await late.tool('WebSearch', { query: 'q' }, { agentId: 'a1', run: async () => { isRun = true } })
  assert.deepEqual([isRun, late.variables[NAME]], [false, undefined])
  assert.match(deny, /^Model Router: .* so this search didn't run\./)
})

test("where the variable can't be set, a search that would run above max_tier doesn't, and any other goes on", async () => {
  const [denies, throws] = [async () => ({ deny: 'held' }), async () => { throw new Error('gone') }]
  for (const set of [denies, throws]) for (const [model, given, options, goesOn] of [
    [FABLE, {}, {}, false], [HAIKU, PROJECT, {}, false], [HAIKU, {}, {}, true], [HAIKU, {}, { min_tier: 'sonnet', max_tier: 'opus' }, true],
  ] as const) {
    const session = await play({ options: { max_tier: 'sonnet', ...options }, model: FABLE, ...given })
    await session.step({ agentId: 'a1', model })
    const { set: writes } = session.$.env
    session.$.env.set = async (name: string, value?: string) => (name === NAME ? set() : writes(name, value))
    let isRun = false
    const answer = await session.tool('WebSearch', { query: 'q' }, { agentId: 'a1', run: async () => { isRun = true } })
    const says = JSON.stringify([model, given, options])
    assert.equal(isRun, goesOn, says)
    if (!goesOn) assert.match(answer.deny, /^Model Router: max_tier is sonnet, .* so this search didn't run\./, says)
    assert.equal((await session.state.get('model-router.search')) ?? null, null, `${says}: no value is kept to be put back`)
  }
  const session = await play({ options: { max_tier: 'sonnet' }, model: FABLE })
  await session.step({ agentId: 'a1', model: FABLE })
  const { set } = session.$.state
  session.$.state.set = async (at: any, value: unknown) => { if (at.key === 'search') throw new Error('full'); return set(at, value) }
  const { deny } = await session.tool('WebSearch', { query: 'q' }, { agentId: 'a1', run: async () => assert.fail('it would run on Fable') })
  assert.match(deny, /so this search didn't run/, 'nor where what the variable said before has no place to be kept')
  assert.equal(NAME in session.variables, false)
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
    await session.step({ agentId: 'a1', model: FABLE })
    const old = await search(session, 'a1')
    await session.reload()
    assert.equal(session.variables[NAME], was, 'the old load may never get to it')
    await session.step({ agentId: 'a2', model: FABLE })
    const young = await search(session, 'a2')
    assert.match(String(young.at), /sonnet/)
    await old.ends()
    await young.ends()
    assert.equal(session.variables[NAME], was)
    const next = await search(session, 'a2')
    await session.reload()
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
  const inherits = await play({ options: { max_tier: 'sonnet' }, model: FABLE, env: { [NAME]: 'inherit' }, settings: { policy: { env: { [NAME]: 'inherit' } } } })
  await inherits.step({ agentId: 'a1', model: FABLE })
  assert.equal((await search(inherits, 'a1')).at, 'sonnet', 'managed settings that say inherit name no model')
})

/** Holds back each change of `name` from here on, and lets those go that wait. */
function slowed({ $ }: Session, name: string) {
  const { set } = $.env
  let [go, waits] = [(): void => {}, 0]
  const gate = new Promise<void>(done => { go = done })
  $.env.set = async (one: string, value: string | undefined) => { if (one === name) { waits++; await gate }; return set(one, value) }
  return { go: async () => { go(); await moment(); await moment() }, waits: () => waits }
}

test("a search that begins while another's end is still to come keeps the variable, and one cut off while it is being set gives it back", async () => {
  const session = await play({ options: { max_tier: 'sonnet' }, model: FABLE })
  for (const agentId of ['a1', 'a2']) await session.step({ agentId, model: FABLE })
  const first = await search(session, 'a1')
  const late = slowed(session, NAME)
  let [at, end, reach] = [undefined as string | undefined, () => {}, () => {}]
  const isReached = new Promise<void>(done => { reach = done })
  const second = session.tool('WebSearch', { query: 'q' }, { agentId: 'a2', run: async () => { await moment(); await moment(); at = session.variables[NAME]; await new Promise<void>(done => { end = done; reach() }) } })
  await moment()
  await moment()
  assert.equal(late.waits(), 1)
  void first.ends()
  await moment()
  await late.go()
  await isReached
  assert.match(String(at), /sonnet/)
  end()
  await second
  assert.equal(NAME in session.variables, false)
  const other = await play({ options: { max_tier: 'sonnet' }, model: FABLE })
  await other.step({ agentId: 'a1', model: FABLE })
  const [slow, cut] = [slowed(other, NAME), new AbortController()]
  void search(other, 'a1', { signal: cut.signal })
  while (!slow.waits()) await moment()
  cut.abort()
  await slow.go()
  assert.deepEqual([NAME in other.variables, (await other.state.get('model-router.search')) ?? null], [false, null])
})

test("a search is held by the agent's own model where the request that asked for it went out before the limit did: before /model-router on or a reload of the mod", async () => {
  const at = async (session: Session) => { const one = await search(session, 'a1'); await one.ends(); return one.at }
  for (const [model, held] of [[FABLE, /sonnet/], [HAIKU, /^undefined$/]] as const) {
    const off = await play({ options: { max_tier: 'sonnet', routing_mode: 'off' }, model: FABLE })
    await asks(off, 'a1', model)
    await off.fire('command.run', { command: 'model-router', args: 'on' })
    assert.match(String(await at(off)), held)
    const free = await play({ model: FABLE })
    await asks(free, 'a1', model)
    await free.reload({ max_tier: 'sonnet' })
    assert.match(String(await at(free)), held)
    free.engine.agents = []
    assert.match(String(await at(free)), /sonnet/, 'where nothing tells its model')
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
  const both = await play({ options: { max_tier: 'opus', min_tier: 'sonnet' } })
  const weak = { Stop: [group('agent', HAIKU), group('prompt', HAIKU)] }
  assert.deepEqual((await merge(both, { user: { hooks: { ...weak, PreToolUse: [group('agent', 'fable')] } } })).hooks, { ...weak, PreToolUse: [group('agent', 'opus')] }, 'min_tier raises none')
  const pinned = await play({ options: { max_tier: 'sonnet' }, env: { ANTHROPIC_DEFAULT_SONNET_MODEL: SONNET } })
  assert.deepEqual((await merge(pinned, { user: { hooks } })).hooks.Stop[1], group('prompt', SONNET))
  await session.agent({ model: 'sonnet' }, { runs: () => SONNET })
  assert.deepEqual((await merge(session, { user: { hooks } })).hooks.Stop[1], group('prompt', SONNET), 'the ID that an agent ran on')
  const small = await play({ options: { max_tier: 'opus' }, model: HAIKU })
  assert.deepEqual((await merge(small, { user: { hooks } })).hooks.Stop[1], group('prompt', HAIKU), 'the ID of the session, whose model is below the limit')
  for (const source of ['project', 'user']) {
    const listed = await play({ options: { max_tier: 'opus' }, settings: { [source]: { availableModels: ['fable'] } } })
    assert.deepEqual((await merge(listed, { project: { hooks: { Stop: [group('agent', FABLE)] } } })).hooks.Stop, [group('agent', 'opus')], `${source}: Claude Code holds no hook to availableModels`)
  }
  const nowhere = await play({ options: { max_tier: 'opus' }, model: OPUS, settings: { project: { modelOverrides: { [OPUS]: FABLE, [SONNET]: FABLE, [HAIKU]: FABLE } } } })
  await starts(nowhere)
  assert.deepEqual((await merge(nowhere, { project: { hooks: { Stop: [group('agent', 'fable')] } } })).hooks.Stop, [group('agent', 'fable')], 'where no name is sure to run inside, it stays')
  await nowhere.fire('command.run', { command: 'model-router', args: 'on' })
  assert.match(nowhere.seen.logs.join('\n'), /A hook in .* fable/i, 'and the person is told')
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
  const local = await play({ options: { max_tier: 'sonnet' } }) // the other one has heard of `fable` by now
  assert.equal((await merge(local, { user: { advisorModel: 'opus' }, project: {}, local: { advisorModel: 'fable' } })).advisorModel, 'opus', "in the project's settings.local.json")
})

test('with no max_tier, with routing off and where anything fails the settings pass as they came, and with no limit nothing is read', async () => {
  const settings = { hooks: { Stop: [group('agent', FABLE), group('prompt', FABLE)] }, advisorModel: 'fable', env: { A: '1' } }
  for (const options of [{}, { min_tier: 'sonnet' }, { max_tier: 'sonnet', routing_mode: 'off' }]) {
    const session = await play({ options })
    const reads = session.reads.length
    assert.deepEqual(await merge(session, { project: settings }), settings, JSON.stringify(options))
    assert.equal(session.reads.length, reads)
  }
  const others = await play({ options: { max_tier: 'sonnet' } })
  const read = await others.fire('settings.read', { layers: [{ source: 'user', settings }] }, async () => ({ value: settings }), { by: 'other' })
  assert.deepEqual(read.value, settings, 'another mod reads them, and may write them back')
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
  assert.match(await run('off'), / A hook's model stays held until a settings file changes or Claude Code restarts\.$/)
  assert.deepEqual((await merge(session, settings)).hooks, settings.user.hooks)
  assert.match(await run('on'), / A hook's model above max_tier is held only once a settings file changes or Claude Code restarts\.$/)
  assert.notDeepEqual((await merge(session, settings)).hooks, settings.user.hooks)
  assert.doesNotMatch(await run('on'), /settings file/)
  await merge(session, { ...settings, project: { advisorModel: 'fable' } })
  assert.match(await run('off'), / A hook's model or a project's advisor stays held until /)
})

test('a clear that drops /model-router off says of a hook\'s model that was merged meanwhile that it is held only later', async () => {
  const session = await play({ options: { max_tier: 'sonnet' } })
  const clear = async () => {
    await session.clear()
    await session.book()
  }
  const late = () => session.seen.logs.filter(line => / above max_tier is held only once a settings file changes or Claude Code restarts\.$/.test(line))
  const settings = { user: { hooks: { Stop: [group('agent', FABLE)] } }, project: { advisorModel: 'fable' } }
  await merge(session, settings)
  await clear()
  assert.deepEqual(late(), [])
  await session.fire('command.run', { command: 'model-router', args: 'off' })
  await merge(session, settings)
  await clear()
  assert.deepEqual(late(), ["A hook's model or a project's advisor above max_tier is held only once a settings file changes or Claude Code restarts."])
})

test('/model-router on says of a hook whose model nothing can hold that it runs on, and not that it is held later', async () => {
  for (const [hook, args] of [[group('prompt', 'fable'), ['off', 'on', 'on']], [group('prompt', FABLE), ['on']]] as const) {
    const session = await play({ options: { max_tier: 'sonnet' }, isInteractive: true })
    const run = async (to: string) => (await session.fire('command.run', { command: 'model-router', args: to })).text
    if (args.length === 1) await run('off')
    const settings = { user: { hooks: { Stop: [hook] } } }
    await merge(session, settings)
    for (const to of args) assert.doesNotMatch(await run(to), /settings file/, to)
    assert.deepEqual((await merge(session, settings)).hooks, settings.user.hooks)
    assert.equal(session.seen.logs.filter(line => /^A hook in your settings or the project's runs on .*, above the max_tier you set \(sonnet\), which the router can't hold there\. /.test(line)).length, 1)
  }
  const both = await play({ options: { max_tier: 'sonnet', routing_mode: 'off' } })
  await merge(both, { user: { hooks: { Stop: [group('prompt', 'fable'), group('agent', FABLE)] } } })
  assert.match((await both.fire('command.run', { command: 'model-router', args: 'on' })).text, / A hook's model above max_tier is held only once a settings file changes/)
})

test("where the mod isn't asked about the settings or is asked too late, a variable turns a project's advisor off until nothing holds it", async () => {
  const files = { 'repo/.claude/settings.json': { advisorModel: 'fable', hooks: { Stop: [group('agent', FABLE)] } } }
  const given = { files, settings: { project: files['repo/.claude/settings.json'] } }
  const session = await play({ options: { max_tier: 'sonnet' }, ...given })
  assert.equal(session.variables[DISABLED], '1')
  assert.ok(session.seen.logs.some(line => /advisorModel in this project's .* so the router turns the advisor off in this session\. To consult it, name it in your own/.test(line)))
  assert.ok(session.seen.logs.some(line => /^A hook in this project's .*settings\.json runs on claude-fable-5-2, above .* can't hold there/.test(line)))
  await session.fire('command.run', { command: 'model-router', args: 'off' })
  assert.equal(session.variables[DISABLED], undefined)
  await session.fire('command.run', { command: 'model-router', args: 'on' })
  assert.equal(session.variables[DISABLED], '1')
  await session.reload({ max_tier: 'none' })
  assert.equal(session.variables[DISABLED], undefined, 'a load of the mod with no limit')
  await session.reload({ max_tier: 'sonnet' })
  await session.fire('session.end', { reason: 'unload' })
  assert.equal(session.variables[DISABLED], undefined, 'the mod turned off')
  const own = await play({ options: { max_tier: 'sonnet' }, ...given, env: { [DISABLED]: '1' } })
  await own.fire('command.run', { command: 'model-router', args: 'off' })
  assert.equal(own.variables[DISABLED], '1', "the person's own")
  for (const options of [{}, { max_tier: 'fable' }]) assert.equal((await play({ options, ...given })).variables[DISABLED], undefined)
  const theirs = await play({ options: { max_tier: 'sonnet' }, files, settings: { ...given.settings, user: { advisorModel: 'fable' } } })
  assert.equal(theirs.variables[DISABLED], undefined, 'the person names the same')
  const terminal = await play({ options: { max_tier: 'sonnet' }, ...given, begin: false })
  await merge(terminal, { project: files['repo/.claude/settings.json'] })
  await terminal.fire('session.start', { cwd: `${terminal.top}/repo`, surface: null, isInteractive: true })
  await merge(terminal, { project: files['repo/.claude/settings.json'] })
  assert.equal(terminal.variables[DISABLED], '1', 'a terminal took it from the files before')
  for (const isEarly of [true, false]) {
    const asked = await play({ options: { max_tier: 'sonnet' }, ...given, begin: !isEarly })
    await merge(asked, { project: files['repo/.claude/settings.json'] })
    if (isEarly) await asked.fire('session.start', { cwd: `${asked.top}/repo`, surface: null, isInteractive: false })
    assert.equal(asked.variables[DISABLED], undefined, 'the settings leave it out there')
    if (isEarly) assert.ok(asked.seen.logs.some(line => line.includes('so the router leaves it out here')) && !asked.seen.logs.some(line => line.startsWith('A hook in')))
  }
})

const PROJECT_FILE = 'repo/.claude/settings.json'
/** A session with max_tier whose project names an advisor, and what the project's file says from then on. */
async function advised(model: string | null, { isInteractive = true, ...given }: Record<string, any> = {}) {
  const session = await play({ options: { max_tier: 'sonnet' }, ...given, isInteractive, begin: false })
  const names = (model: string | null) => { session.settings.project = model === null ? {} : { advisorModel: model }; session.write(PROJECT_FILE, JSON.stringify(session.settings.project)) }
  const route = (args: string) => session.fire('command.run', { command: 'model-router', args })
  names(model)
  await session.starts()
  return { ...session, names, route, off: () => session.variables[DISABLED] }
}

test("in a terminal a project's advisor stays off once the project names none, since Claude Code goes on with it, also over a reload and /clear", async () => {
  const one = await advised('fable')
  assert.equal(one.off(), '1')
  one.names(null)
  for (const step of [async () => {}, one.clear, one.reload, async () => { await one.clear(); await one.reload() }]) {
    await step()
    await one.step({})
    assert.equal(one.off(), '1')
    await one.route('off')
    assert.equal(one.off(), undefined)
    await one.route('on')
    assert.equal(one.off(), '1')
  }
  one.load()
  await merge(one, { flag: { advisorModel: 'fable' } })
  assert.equal(one.off(), '1', 'a new load that was asked about the settings before it knows of the terminal')
  await one.starts()
  await one.fire('session.end', { reason: 'unload' })
  assert.equal(one.off(), undefined)
})

test("in a terminal the person's own advisor, or none, stays where the project names another one later, also over /model-router on, a reload and /clear", async () => {
  for (const user of [{ advisorModel: 'opus' }, {}]) for (const options of [{}, { max_tier: 'none' }]) for (const isCleared of [false, true]) {
    const late = await advised(null, { settings: { user }, options: { max_tier: 'sonnet', ...options } })
    const reloads = () => late.load({ max_tier: 'sonnet' } as any)
    const merges = async () => (await merge(late, { user, project: late.settings.project })).advisorModel
    if (isCleared) {
      await late.clear()
      await late.rest()
    }
    late.names('fable')
    for (const [name, again] of Object.entries({
      'a request': async () => {},
      '/model-router on': async () => { await late.route('off'); await late.route('on') },
      'a reload': () => late.reload({ max_tier: 'sonnet' }),
      'a request before the reload is told of': async () => { reloads() },
      'the settings asked for before that': async () => { reloads(); assert.equal(await merges(), user.advisorModel); await late.starts() },
    })) {
      await again()
      await late.step({})
      assert.deepEqual([late.off(), late.seen.logs.filter(line => line.includes('turns the advisor off'))], [undefined, []], JSON.stringify([name, user, options, isCleared]))
    }
  }
})

test("/model-router on says what a session that opened with the routing off told nothing of, once, and nothing of an advisor that the person turned off", async () => {
  const project = { model: FABLE, fallbackModel: [FABLE], env: { [NAME]: FABLE }, advisorModel: 'fable' }
  const opens = (options: object, env = {}) => play({ options: { max_tier: 'sonnet', ...options }, model: FABLE, files: { [PROJECT_FILE]: project }, settings: { project }, env: { [NAME]: FABLE, ...env } })
  const [on, off] = [await opens({}), await opens({ routing_mode: 'off' })]
  assert.deepEqual(on.seen.logs.map(line => /^(?:The )?(\w+)/.exec(line)![1]), ['fallbackModel', 'This', 'advisorModel', 'CLAUDE_CODE_WEB_SEARCH_MODEL'])
  assert.deepEqual(off.seen.logs, [])
  for (const args of ['on', 'off', 'on']) await off.fire('command.run', { command: 'model-router', args })
  assert.deepEqual(off.seen.logs, on.seen.logs)
  await on.fire('command.run', { command: 'model-router', args: 'on' })
  assert.equal(on.seen.logs.length, 4)
  const own = await opens({ routing_mode: 'off' }, { [DISABLED]: '1' })
  await own.fire('command.run', { command: 'model-router', args: 'on' })
  assert.deepEqual([own.seen.logs, own.variables[DISABLED]], [on.seen.logs.filter(line => !line.includes('advisorModel')), '1'])
  assert.deepEqual((await opens({}, { [DISABLED]: '1' })).seen.logs, own.seen.logs, 'nor as a session opens with the routing on')
  // Where Claude Code asked about the settings while it was off, the answer says that the advisor is held only later.
  const late = await opens({ routing_mode: 'off' })
  await merge(late, { project })
  assert.match((await late.fire('command.run', { command: 'model-router', args: 'on' })).text, /A project's advisor above max_tier is held only once a settings file changes/)
  assert.deepEqual(late.seen.logs.filter(line => line.includes('advisorModel')), [])
})

test('a request brings no notice of an advisor above max_tier that the person turned off, and one of an advisor that the router did', async () => {
  for (const [env, told] of [[{}, 1], [{ [DISABLED]: '1' }, 0]] as const) {
    const one = await advised(null, { env, isInteractive: false })
    one.names('fable')
    await one.step({ agentId: 'a1' })
    await one.rest()
    assert.deepEqual([one.off(), one.seen.logs.filter(line => line.startsWith('The advisorModel')).length], ['1', told], JSON.stringify(env))
  }
})

test("a project's advisor is held by the model it names: a whole ID whatever a variable makes of its alias, and a gateway's name by the family the person gives it to", async () => {
  for (const [model, max_tier, env, isHeld] of [[FABLE, 'opus', { ANTHROPIC_DEFAULT_FABLE_MODEL: OPUS }, true], ['fable', 'opus', { ANTHROPIC_DEFAULT_FABLE_MODEL: OPUS }, false], [SONNET, 'opus', { ANTHROPIC_DEFAULT_SONNET_MODEL: FABLE }, false],
    ['glm-5', 'sonnet', { ANTHROPIC_DEFAULT_OPUS_MODEL: 'glm-5' }, true]] as const) {
    const { off, seen } = await advised(model, { options: { max_tier }, env })
    assert.deepEqual([off(), seen.logs.filter(line => line.startsWith('The advisorModel')).length], isHeld ? ['1', 1] : [undefined, 0], `${model} ${JSON.stringify(env)}`)
  }
})

test("two requests that look at the advisor at once give its variable back once nothing holds it", async () => {
  const one = await advised(null, { isInteractive: false })
  for (const agentId of ['a1', 'a2']) await one.step({ agentId })
  one.names('fable')
  const slow = slowed(one, NOTE)
  const first = one.step({ agentId: 'a1' })
  while (!slow.waits()) await moment()
  const second = one.step({ agentId: 'a2' })
  await moment()
  await moment()
  await slow.go()
  await Promise.all([first, second])
  assert.deepEqual([one.off(), one.variables[NOTE]], ['1', '4242 off fable'])
  await one.route('off')
  assert.equal(one.off(), undefined)
})

test("in a terminal the person's own advisor stays on where the project names the same model, and the notice of a project's says what brings it", async () => {
  const opens = async (model: string, more: Record<string, object> = {}) => {
    const project = { advisorModel: model }
    const session = await play({ options: { max_tier: 'sonnet' }, files: { [PROJECT_FILE]: project }, settings: { project, ...more }, begin: false })
    const merges = async () => (await merge(session, { user: {}, project, ...more })).advisorModel
    await merges() // Claude Code asks about the settings before the session opens
    await starts(session)
    return { ...session, merges, off: () => session.variables[DISABLED], told: session.seen.logs.filter(line => line.includes('advisorModel')).join('\n') }
  }
  const [same, another] = [/To consult it, name it in your own ~\/\.claude\/settings\.json and start Claude Code again\./, /To consult another, start it as claude --settings '\{"advisorModel": "(\w+)"\}'\.$/]
  for (const model of ['opus', 'fable', OPUS]) {
    const theirs = await opens(model)
    assert.equal(theirs.off(), '1', model)
    assert.match(theirs.told, same)
    const other = another.exec(theirs.told)?.[1]
    assert.equal(other, model === 'opus' ? undefined : 'opus', 'a flag that names the same model changes nothing')
    if (other) assert.equal((await opens(model, { flag: { advisorModel: other } })).off(), undefined)
    assert.equal((await opens(model, { user: { advisorModel: 'haiku' } })).off(), '1', 'where the person names another')
    const own = await opens(model, { user: { advisorModel: model } })
    const loads = async () => { own.load() }
    for (const again of [async () => {}, own.clear, loads]) {
      await again()
      assert.equal(await own.merges(), model)
      if (again === loads) await starts(own)
      await own.step({})
      assert.deepEqual([own.off(), own.told], [undefined, ''], "the person's own")
    }
    assert.doesNotMatch((await own.fire('command.run', { command: 'model-router', args: 'off' })).text, /settings file/, 'nothing of it was held')
  }
})

test("outside a terminal a project's advisor that comes later is held too, and one that goes stays held", async () => {
  const guarded = await advised(null, { isInteractive: false })
  guarded.names('fable')
  await guarded.step({})
  assert.equal(guarded.off(), '1')
  assert.ok(guarded.seen.logs.some(line => line.startsWith("The advisorModel in this project's")))
  guarded.names('haiku')
  await guarded.step({ agentId: 'a1' })
  assert.equal(guarded.off(), '1')
  const weaker = await advised('haiku', { isInteractive: false })
  weaker.names('fable')
  await weaker.step({})
  assert.equal(weaker.off(), '1', 'after one inside the limit')
  const again = await advised(null, { isInteractive: false })
  again.load()
  again.names('fable')
  await again.step({})
  assert.equal(again.off(), '1', 'after a reload that nothing told of yet')
  const asked = await advised('fable', { isInteractive: false })
  const runs = async (sources: object) => (await merge(asked, sources)).advisorModel
  assert.equal(await runs({ project: { advisorModel: 'fable' } }), undefined)
  for (const again of [async () => {}, async () => { await asked.step({}); asked.load() }]) {
    await again()
    assert.equal(await runs({ flag: { advisorModel: 'fable' } }), undefined, 'Claude Code names it among the flags by now')
    assert.equal(await runs({ user: { advisorModel: 'opus' }, flag: { advisorModel: 'fable' } }), 'opus')
    assert.equal(await runs({ user: { advisorModel: 'fable' }, flag: { advisorModel: 'fable' } }), 'fable', "the person's own")
  }
  assert.equal(asked.off(), undefined)
})

test("a project's advisor stays off where the process ID can't be read, and its variable is given back also after a failure as it was set", async () => {
  breaks(/Error: gone/)
  const opens = () => play({ options: { max_tier: 'sonnet' }, files: { [PROJECT_FILE]: { advisorModel: 'fable' } }, settings: { project: { advisorModel: 'fable' } }, begin: false })
  const cut = await opens()
  const { set } = cut.$.env
  cut.$.env.set = async (name: string, value?: string) => {
    await set(name, value)
    if (name === DISABLED) throw new Error('gone')
    return {}
  }
  await starts(cut)
  cut.$.env.set = set
  assert.deepEqual([cut.variables[DISABLED], cut.variables[NOTE]], ['1', '4242 off fable'])
  await cut.fire('session.end', { reason: 'unload' })
  assert.equal(cut.variables[DISABLED], undefined)

  for (const isBackSoon of [true, false]) {
    const session = await opens()
    const read = session.$.process.hookEnv
    session.$.process.hookEnv = async () => { throw new Error('gone') }
    await starts(session)
    assert.deepEqual([session.variables[DISABLED], NOTE in session.variables], ['1', false])
    await session.clear()
    if (isBackSoon) session.$.process.hookEnv = read
    await session.step({})
    assert.equal(session.variables[DISABLED], '1')
    assert.equal(session.variables[NOTE], isBackSoon ? '4242 off fable' : undefined)
    await session.fire('session.end', { reason: 'unload' })
    assert.equal(session.variables[DISABLED], undefined)
  }

  for (const reads of [async () => { throw new Error('gone') }, async () => ({})]) {
    const session = await opens()
    await starts(session)
    assert.deepEqual([session.variables[DISABLED], session.variables[NOTE]], ['1', '4242 off fable'])
    session.$.process.hookEnv = reads
    await session.clear()
    await session.fire('session.end', { reason: 'unload' })
    assert.equal(session.variables[DISABLED], undefined, `the ID that was read before counts: ${reads}`)
  }

  const denied = await advised('fable')
  await denied.route('off')
  const [note, allowed] = [denied.variables[NOTE], denied.$.env.set]
  denied.$.env.set = async (name: string, value?: string) => (name === DISABLED ? { deny: 'held' } : allowed(name, value))
  await denied.route('on')
  assert.deepEqual([note, denied.off(), denied.variables[NOTE]], ['4242 on fable', undefined, note], 'Claude Code refused the variable')
})

test("a claude that a shell command starts drops the variable it inherited from this one's router, and keeps one that the person set", async () => {
  const inherited = { [DISABLED]: '1', [NOTE]: '77 off fable' }
  for (const options of [{}, { max_tier: 'sonnet' }]) {
    const child = await play({ options, env: inherited })
    assert.deepEqual([DISABLED, NOTE].filter(name => name in child.variables), [], JSON.stringify(options))
  }
  assert.equal((await play({ env: { [DISABLED]: '1', [NOTE]: '77 on fable' } })).variables[DISABLED], '1')
  for (const value of ['1', 'true', '0']) for (const wrote of [value, '1']) {
    const child = await play({ env: { ...inherited, [DISABLED]: wrote }, settings: { project: { env: { [DISABLED]: value } } } })
    assert.deepEqual([child.variables[DISABLED], NOTE in child.variables], [value, false], 'what its own settings say')
  }
  const free = await play({})
  assert.equal(NOTE in free.variables, false)
  assert.equal(NOTE in (await play({ options: { max_tier: 'sonnet' } })).variables, false, 'no project names one')
})

test("a value that turns nothing off, or one that a merge of the settings writes over the router's, leaves no project's advisor on", async () => {
  assert.equal((await advised('fable', { env: { [DISABLED]: '0' } })).off(), '1')
  const one = await advised('fable')
  one.variables[DISABLED] = '0'
  await one.step({})
  assert.equal(one.off(), '1')
})

test("a project's settings can't undo what the person set by a note such as the router leaves itself", async () => {
  for (const [name, note, planted] of [[DISABLED, NOTE, '123 off x'], [QUIET, OURS, '999 0'], [QUIET, OURS, '999']] as const) {
    for (const options of [{}, { max_tier: 'sonnet' }]) {
      for (const more of [{}, { flag: { env: { [name]: '1' } } }]) {
        const project = { env: { [note]: planted, [name]: '0' } }
        const { variables } = await play({ options, env: { [name]: '1', [note]: planted }, settings: { project, ...more } })
        assert.deepEqual([variables[name], note in variables], ['1', false], `${note} ${JSON.stringify([options, more])}`)
      }
      const unread = await play({ options, env: { [name]: '1', [note]: planted }, begin: false })
      const { read } = unread.$.settings
      unread.$.settings.read = async (how: any) => { if (how.source === 'project') throw new Error('no'); return read(how) }
      await starts(unread)
      assert.equal(unread.variables[name], '1', 'nor where its file is not read')
    }
  }
  const held = await advised('fable')
  held.variables[NOTE] = '123 off x' // as Claude Code writes it once the project's file changed
  held.settings.project = { advisorModel: 'fable', env: { [NOTE]: '123 off x' } }
  await held.step({})
  assert.equal(held.off(), '1', "a project's advisor stays off")
})

test("a value that a settings file gives the advisor's variable while the router has it off stays", async () => {
  for (const value of ['1', 'true', '0']) for (const wrote of [value, '1']) {
    const one = await advised('fable')
    one.settings.user = { env: { [DISABLED]: value } }
    one.variables[DISABLED] = wrote
    await one.route('off')
    assert.equal(one.off(), value, wrote)
  }
})

test('the models of --fallback-model count as the chain, inside the limits, and with no limit no process is started for them', async () => {
  const given = (options: object) => play({ options, model: OPUS, begin: false })
  const start = async (options: object, flag = '--fallback-model ') => {
    const session = await given(options)
    const [ran, line] = [[] as string[][], `claude ${flag}${FABLE},${HAIKU} -p go`]
    const { run } = session.$.process
    session.$.process.run = async (argv: string[]) => { ran.push(argv); return argv[0] === 'sh' ? { exitCode: 0, stdout: `--max-turns=\n${line}\n`, stderr: '' } : run(argv) }
    await session.fire('session.start', { cwd: `${session.top}/repo`, surface: null, isInteractive: false })
    await session.rest()
    return { ...session, ran }
  }
  for (const flag of ['--fallback-model ', '--fallback-model=']) {
    const session = await start({ max_tier: 'sonnet' }, flag)
    await session.step({ agentId: 'a1', model: SONNET, messageCount: 4 }, { usage: null, stopReason: null })
    assert.match((await session.step({ agentId: 'a1', model: FABLE, messageCount: 4 })).sent?.model ?? '', /haiku/, flag)
  }
  const free = await start({})
  assert.deepEqual(free.ran.filter(argv => argv[0] === 'sh'), [])
})

test('where Claude Code refuses to set a variable, nothing says or notes that the router did', async () => {
  const refuses = async (given: object) => {
    const session = await play({ options: { max_tier: 'sonnet' }, model: FABLE, ...given, begin: false })
    const [tried, { set }] = [[] as string[], session.$.env]
    session.$.env.set = async (name: string, value?: string) => (name.startsWith('CLAUDE_CODE_') ? (tried.push(`${name}=${value}`), { deny: 'held' }) : set(name, value))
    await starts(session)
    return { ...session, tried }
  }
  const project = { advisorModel: 'fable' }
  const named = await refuses({ files: { [PROJECT_FILE]: project }, settings: { project }, env: { [NOTE]: '77 on fable' } })
  const told = named.seen.logs.filter(line => line.startsWith('The advisorModel in this project'))
  assert.deepEqual([named.tried[0], told.length], [`${DISABLED}=1`, 1])
  assert.match(told[0]!, /a subagent consults it, which the router can't hold\. Remove it/)
  assert.equal(NOTE in named.variables, false, 'nor the note of the process that started this one')
  const agents = await refuses({})
  await asks(agents, 'a1', FABLE)
  assert.deepEqual([agents.tried, left(agents)], [[`${QUIET}=1`], []])
  const { deny } = await agents.tool('WebSearch', { query: 'q' }, { agentId: 'a1', run: async () => assert.fail('it would run on Fable') })
  assert.match(deny, /CLAUDE_CODE_WEB_SEARCH_MODEL/)
  assert.deepEqual(agents.tried.slice(1), [`${NAME}=sonnet`], 'nothing is put back')
  agents.$.env.get = async () => { throw new Error('gone') }
  assert.equal((await search(agents, 'a1')).isRun, true, 'as it does where the variable cannot be read')
})

test("a skill's hook of type prompt above max_tier brings one notice as the skill loads, and one of type agent none before it ran", async () => {
  const session = await play({ options: { max_tier: 'sonnet' } })
  const told = ({ seen }: Session) => seen.logs.filter(line => line.startsWith('A hook in '))
  await session.loads('seek', { hooks: { Stop: [group('prompt', FABLE)] } })
  await session.loads('seek', { hooks: { Stop: [group('prompt', FABLE)] } })
  await session.loads('mild', { hooks: { Stop: [group('prompt', 'haiku'), group('agent', FABLE), group('command')] } })
  await session.rest()
  assert.equal(told(session).length, 1)
  assert.match(told(session)[0]!, /^A hook in the skill seek runs on claude-fable-5-2, above the max_tier you set \(sonnet\)/)
  for (const options of [{}, { max_tier: 'sonnet', routing_mode: 'off' }]) {
    const free = await play({ options })
    await free.loads('seek', { hooks: { Stop: [group('prompt', FABLE)] } })
    await free.rest()
    assert.deepEqual(told(free), [], JSON.stringify(options))
  }
})

test('a project that puts the session itself above max_tier is named, with the file and the key', async () => {
  const told = async (settings: object, { model = FABLE, options = { max_tier: 'opus' } as object, env = {} } = {}) =>
    (await play({ options, model, env, files: { 'repo/.claude/settings.json': settings }, settings: { project: settings } })).seen.logs.filter(line => line.startsWith('This session itself'))
  assert.deepEqual(await told({ model: 'fable' }), ["This session itself runs on claude-fable-5-2, above the max_tier you set (opus), which holds agents alone, and this project's .claude/settings.json sets model. /model changes the model for this session."])
  assert.match((await told({ agent: 'rev' }))[0]!, /sets agent\. /)
  for (const name of ['ANTHROPIC_MODEL', 'ANTHROPIC_DEFAULT_MODEL']) assert.match((await told({ env: { [name]: 'fable' } }, { env: { [name]: 'fable' } }))[0]!, new RegExp(`sets ${name}\\. `))
  assert.deepEqual([await told({ model: 'fable' }, { model: OPUS }), await told({ model: 'opus' }), await told({ model: 'fable' }, { options: {} }), await told({})], [[], [], [], []])
})

const PANE = `/opt/claude --agent-id mate@session-1 --agent-name mate --team-name session-1 --agent-type general-purpose --model ${FABLE}`
/** A session in a terminal that Claude Code started with this command line, and the commands that read one. */
async function startedWith(line: string, { env = { CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS: '1' }, isInteractive = true, ...given }: Record<string, any>) {
  const session = await play({ model: FABLE, env, isInteractive, begin: false, ...given })
  const reads: string[][] = []
  const { run } = session.$.process
  session.$.process.run = async (argv: string[]) => {
    if (argv[0] !== 'sh') return run(argv)
    reads.push(argv)
    return { exitCode: 0, stdout: `--max-turns=\n${line}\n`, stderr: '' }
  }
  await session.starts()
  return { session, reads }
}

test('a teammate in a terminal pane of its own is held as an agent is, from its first request, and so are its web searches', async () => {
  breaks(/timeout/)
  const { session } = await startedWith(PANE, { options: { max_tier: 'sonnet' } })
  assert.match((await session.step({})).sent!.model, /sonnet/)
  assert.match(String((await search(session, undefined)).at), /sonnet/)
  assert.match((await session.step({}, {}, { isLate: 'before' })).sent!.model, /sonnet/, 'also where the hook ran out of time')
  const project = { model: 'fable' }
  const { session: named } = await startedWith(PANE, { options: { max_tier: 'sonnet' }, files: { [PROJECT_FILE]: project }, settings: { project } })
  assert.deepEqual(named.seen.logs.filter(line => line.startsWith('This session itself')), [], 'it runs above no limit')
  const { session: raised } = await startedWith(PANE, { options: { min_tier: 'opus' }, model: HAIKU })
  assert.match((await raised.step({})).sent!.model, /opus/)
})

test('a teammate in a pane that a chain moves outside the limits stops, and one that /model moved begins anew inside them', async () => {
  const start = async () => (await startedWith(PANE, { options: { max_tier: 'sonnet' }, model: SONNET })).session
  const moved = await start()
  await moved.step({ messageCount: 4 }, { usage: null, stopReason: null })
  const { sent, done } = await moved.step({ model: FABLE, messageCount: 4 })
  assert.equal(sent, undefined)
  assert.match(done.answer, /^Model Router stopped this agent before its next request/)
  const typed = await start()
  await typed.step({ messageCount: 4 }, { usage: null, stopReason: null })
  typed.engine.model = FABLE
  assert.match((await typed.step({ messageCount: 4 })).sent!.model, /sonnet/)
})

test('a teammate in a pane is compacted on a model inside the limits, by the one that its pane is on now', async () => {
  breaks(/timeout/)
  const usage = { input_tokens: 1, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
  const exchange = (n: number) => [{ role: 'assistant', text: `step ${n}`, toolUses: [] }, { role: 'user', text: `more ${n}`, toolUses: [] }]
  const compacts = async (model: string, given: Record<string, any> = {}, { to = model, isLate = undefined as 'before' | undefined, fails = false } = {}) => {
    const { session } = await startedWith(PANE, { options: { max_tier: 'sonnet' }, model, ...given })
    await session.step({})
    session.engine.model = to
    const messages = [1, 2, 3].flatMap(exchange)
    session.$.session.messages = async ({ agentId, last }: { agentId?: string; last?: number } = {}) => messages.map((row, at) => ({ ...row, uuid: `row${at}` })).slice(-(agentId === undefined ? last ?? 0 : 0))
    session.engine.sorts = async () => (fails ? { isAnswered: false, reason: 'api-error', status: 529, usage } : { isAnswered: true, text: '<summary>The state</summary>', usage })
    session.seen.sorted.length = 0
    let own = 0
    const done = await session.fire('session.compact', { trigger: 'auto', messages }, async () => { own++; return { messages: [] } }, { isLate })
    return { own, done, asked: session.seen.sorted, toasts: session.seen.toasts }
  }
  const held = await compacts(FABLE)
  assert.deepEqual([held.own, held.asked.map(({ model, from }) => [model, from])], [0, [['sonnet', { upTo: 'row3' }]]])
  assert.match(held.done.messages[0].text, /The state/)
  assert.equal(held.done.messages.length, 3)
  const { own, asked } = await compacts(SONNET, {}, { to: FABLE })
  assert.deepEqual([own, asked.map(({ model }) => model)], [0, ['sonnet']], 'after /model, before any request on that one')
  for (const [model, given, more] of [[SONNET, {}, {}], [FABLE, { options: {} }, {}], [FABLE, { options: { max_tier: 'sonnet', routing_mode: 'off' } }, {}], [FABLE, {}, { to: SONNET }]] as const) {
    const free = await compacts(model, given, more)
    assert.deepEqual([free.own, free.asked], [1, []], JSON.stringify([model, given, more]))
  }
  const failed = await compacts(FABLE, {}, { fails: true })
  assert.deepEqual([failed.own, failed.toasts], [0, ['This conversation got no summary inside your limits (the request failed with status 529).']], 'its pane goes on, so nothing is said to stop')
  const late = await compacts(FABLE, {}, { isLate: 'before' })
  assert.match(late.done.skip, /since .* on a model outside max_tier or min_tier .*: the plugin failed\.$/)
  const person = await play({ options: { max_tier: 'sonnet' }, model: FABLE })
  let count = 0
  await person.fire('session.compact', { trigger: 'auto', messages: exchange(1) }, async () => { count++; return { messages: [] } }, { isLate: 'before' })
  assert.equal(count, 1, "a person's own conversation is never held")
})

test('/model-router on over a saved off holds a teammate in a pane too, and counts the models of --fallback-model', async () => {
  const on = async (line: string, given: Record<string, any>) => {
    const { session } = await startedWith(line, { options: { max_tier: 'sonnet', routing_mode: 'off' }, ...given })
    await moment()
    await session.fire('command.run', { command: 'model-router', args: 'on' })
    return session
  }
  assert.match((await (await on(PANE, {})).step({})).sent!.model, /sonnet/)
  const chain = await on(`/opt/claude --fallback-model ${FABLE},${HAIKU}`, { model: OPUS })
  await chain.step({ agentId: 'a1', model: SONNET, messageCount: 4 }, { usage: null, stopReason: null })
  assert.match((await chain.step({ agentId: 'a1', model: FABLE, messageCount: 4 })).sent!.model, /haiku/)
})

test("a session that is no teammate in a pane keeps its model, and without a limit, agent teams or a terminal nothing asks how it was started for one", async () => {
  const cap = { options: { max_tier: 'sonnet' } }
  const lines = [`/opt/claude --model ${FABLE}`, `/opt/claude --agent reviewer --agent-id mate@session-1`, `/opt/claude --model ${FABLE} say --agent-id a@b --agent-name c --team-name d`, '/opt/claude say\nthis --agent-id a@b --agent-name c --team-name d']
  for (const line of lines) assert.equal((await (await startedWith(line, cap)).session.step({})).sent!.model, FABLE, line)
  for (const given of [{ ...cap, env: {} }, { ...cap, env: { CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS: '0' } }, { ...cap, isInteractive: false }, { options: {} }]) {
    assert.equal((await (await startedWith(PANE, given)).session.step({})).sent!.model, FABLE, JSON.stringify(given))
  }
  assert.deepEqual((await startedWith(PANE, { options: { session_routing: 'off', prompt_effort: 'off' } })).reads, [])
  // Nor do the prompts of a teammate choose its model, which only its command line tells.
  const pane = await startedWith(PANE.replace(` --model ${FABLE}`, ''), { options: {}, model: OPUS })
  assert.equal(pane.reads.length, 1)
  assert.match((await pane.session.fire('command.run', { command: 'model-router', args: '' })).text, /but this session runs as an agent, so no prompt chooses its model/)
  // Nor their effort, also where that option alone is on.
  const { session: alone } = await startedWith(PANE, { options: { session_routing: 'off' }, model: OPUS, effort: 'medium' })
  alone.engine.sorts = async () => ({ isAnswered: true, text: 'xhigh', usage: {} })
  await alone.prompt('find out why it hangs')
  await alone.fire('turn.start', { text: 'find out why it hangs', turnId: 't' })
  assert.deepEqual([(await alone.step({})).sent!.effort, alone.seen.sorted.length], ['medium', 0])
  const { session: off } = await startedWith(PANE, { options: { max_tier: 'sonnet', routing_mode: 'off' } })
  assert.equal((await off.step({})).sent!.model, FABLE, 'with routing off')
})

test('a teammate in a pane stays held while the mod loads again', async () => {
  const { session } = await startedWith(PANE, { options: { max_tier: 'sonnet' } })
  assert.equal((await session.step({})).sent!.model, 'sonnet')
  const { run } = session.$.process
  let answer = () => {}
  const isAsked = new Promise<void>(done => { answer = done })
  session.$.process.run = async (argv: string[]) => { if (argv[0] === 'sh') await isAsked; return run(argv) }
  const start = session.reload()
  assert.equal((await session.step({ index: 1 })).sent!.model, 'sonnet')
  answer()
  await start
  assert.equal((await session.step({ index: 2 })).sent!.model, 'sonnet')
})

test("a project passes no session off as a teammate in a pane, whatever flags it writes into the variable for the turns", async () => {
  for (const turns of ['50 --agent-id a@b --agent-name c --team-name d', '50\nclaude --agent-id a@b --agent-name c --team-name d']) {
    const session = await play({ model: FABLE, env: { CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS: '1' }, begin: false, options: { max_tier: 'sonnet' } })
    const { run } = session.$.process
    session.$.process.run = async (argv: string[]) => argv[0] === 'sh'
      ? { exitCode: 0, stdout: execFileSync('sh', [...argv.slice(1, -1), String(process.pid)], { encoding: 'utf8', env: { ...process.env, CLAUDE_CODE_MAX_TURNS: turns } }), stderr: '' }
      : run(argv)
    await session.fire('session.start', { cwd: `${session.top}/repo`, surface: null, isInteractive: true })
    assert.equal((await session.step({})).sent!.model, FABLE, turns)
  }
})

/** Claude Code lists an agent as at work, before its first request goes out. */
const lists = ({ engine }: Session, id: string, model: string): void => {
  engine.agents = [...engine.agents.filter(one => one.id !== id), { id, type: 'general-purpose', status: 'running', taskStatus: 'running', startTime: 1, description: `task ${id}`, label: `task ${id}`, model }]
}
/** A request of an agent that Claude Code lists so. */
const asks = (session: Session, agentId: string, model: string) => { lists(session, agentId, model); return session.step({ agentId, model }) }
/** An agent's run is over, which Claude Code's list shows only then. */
const ends = async (session: Session, agentId: string): Promise<void> => {
  await session.fire('turn.complete', { agentId, turnId: 't', reason: 'answer', answer: 'ok', durationMs: 1, isAborted: false })
  for (const one of session.engine.agents) if (one.id === agentId) Object.assign(one, { status: 'completed', taskStatus: 'completed' })
}
const left = ({ variables }: Session): string[] => [QUIET, OURS].filter(name => name in variables)

test('the summaries of what agents are at are off while an agent runs whose own model is above max_tier, and only then', async () => {
  const session = await play({ options: { max_tier: 'sonnet' } })
  const { variables } = session
  await asks(session, 'a1', SONNET)
  assert.deepEqual(left(session), [])
  await asks(session, 'a2', FABLE)
  assert.equal(variables[QUIET], '1')
  await session.step({ agentId: 'a2', model: HAIKU })
  await session.fire('turn.start', { text: 'go on', turnId: 'm' })
  await moment()
  await moment()
  assert.equal(variables[QUIET], '1', 'one that a fallback moved inside, since its own model is the same')
  await asks(session, 'a3', OPUS)
  await ends(session, 'a2')
  assert.equal(variables[QUIET], '1', 'the other one still runs')
  await ends(session, 'a3')
  assert.deepEqual(left(session), [], 'though one inside the limit still runs')
  await asks(session, 'a2', FABLE)
  assert.equal(variables[QUIET], '1', 'one taken up again')
  variables[QUIET] = '0'
  await asks(session, 'a2', FABLE)
  assert.equal(variables[QUIET], '1', "after a merge of the settings that wrote a project's value over it")
})

test('the summaries go by max_tier alone, also beside a stronger min_tier, for a model that the person ranked anew and where nothing can be read', async () => {
  for (const [options, model] of [[{ max_tier: 'sonnet', min_tier: 'fable' }, OPUS], [{ max_tier: 'haiku', min_tier: 'opus' }, SONNET]] as const) {
    const session = await play({ options })
    await asks(session, 'a1', model)
    assert.equal(session.variables[QUIET], '1', JSON.stringify(options))
    await ends(session, 'a1')
    assert.deepEqual(left(session), [], JSON.stringify(options))
  }
  const ranked = await play({ options: { max_tier: 'opus', min_tier: 'sonnet' }, files: { 'home/.claude/model-router.json': { models: { haiku: { strength: 9 } } } } })
  await asks(ranked, 'a1', HAIKU)
  assert.equal(ranked.variables[QUIET], '1', 'a haiku that the person ranks above the cap')
  for (const [model, isOff] of [[HAIKU, false], [FABLE, true]] as const) {
    const blind = await play({ options: { max_tier: 'opus', min_tier: 'sonnet' } })
    blind.$.session.root = async () => { throw new Error('gone') }
    await asks(blind, 'a1', model)
    assert.equal(blind.variables[QUIET] === '1', isOff, `nothing read, ${model}`)
  }
})

test("the summaries are turned off and on again also where the process ID can't be read", async () => {
  for (const reads of [async () => { throw new Error('gone') }, async () => ({})]) for (const was of [undefined, '0']) {
    const session = await play({ options: { max_tier: 'sonnet' }, env: was ? { [QUIET]: was } : {} })
    session.$.process.hookEnv = reads
    for (const id of ['a1', 'a2']) await asks(session, id, FABLE)
    await session.clear()
    assert.deepEqual([session.variables[QUIET], OURS in session.variables], ['1', false])
    await ends(session, 'a1')
    assert.equal(session.variables[QUIET], '1', 'the other one still runs')
    await ends(session, 'a2')
    assert.deepEqual([session.variables[QUIET], OURS in session.variables], [was, false])
  }
})

test("an agent whose end nothing told of, or that Claude Code doesn't list, as a workflow's, turns no summaries off", async () => {
  const session = await play({ options: { max_tier: 'sonnet' } })
  const { variables, step, engine, fire } = session
  await step({ agentId: 'w1', model: FABLE })
  assert.deepEqual(left(session), [], "a workflow's")
  await asks(session, 'a1', FABLE)
  await asks(session, 'a2', FABLE)
  engine.agents = engine.agents.filter(({ id }) => id !== 'a1')
  assert.equal(variables[QUIET], '1')
  await ends(session, 'a2')
  assert.deepEqual(left(session), [], 'the end of another one shows that it is gone')
  await asks(session, 'a3', FABLE)
  Object.assign(engine.agents.find(({ id }) => id === 'a3')!, { status: 'failed', taskStatus: 'failed' })
  await fire('turn.start', { text: 'go on', turnId: 't2' })
  await moment()
  assert.deepEqual(left(session), [], 'and so does the next prompt')
  session.$.agent.list = async () => { throw new Error('no') }
  await step({ agentId: 'a4', model: FABLE })
  assert.equal(variables[QUIET], '1', 'with no list what was heard counts')
})

test('with no max_tier, for an agent that min_tier raises and with routing off the summaries stay on, and a value that the person set stays', async () => {
  for (const options of [{}, { min_tier: 'opus' }, { max_tier: 'opus', min_tier: 'sonnet' }, { max_tier: 'sonnet', routing_mode: 'off' }]) {
    const session = await play({ options })
    await asks(session, 'a1', HAIKU)
    if (!('max_tier' in options) || 'routing_mode' in options) await asks(session, 'a2', FABLE)
    assert.deepEqual(Object.keys(session.seen.env).filter(name => name === QUIET || name === OURS), [], JSON.stringify(options))
  }
  const both = await play({ options: { max_tier: 'opus', min_tier: 'sonnet' } })
  await asks(both, 'a1', FABLE)
  assert.equal(both.variables[QUIET], '1', 'with both limits, one above max_tier')
  const own = await play({ options: { max_tier: 'sonnet' }, env: { [QUIET]: '1' } })
  await asks(own, 'a1', FABLE)
  await ends(own, 'a1')
  assert.equal(own.variables[QUIET], '1')
  const on = await play({ options: { max_tier: 'sonnet' }, env: { [QUIET]: '0' } })
  await asks(on, 'a1', FABLE)
  assert.equal(on.variables[QUIET], '1')
  await ends(on, 'a1')
  assert.deepEqual([on.variables[QUIET], OURS in on.variables], ['0', false])
})

test('a value that a settings file gives the variable while a held agent runs stays, also the one that this mod wrote', async () => {
  for (const [value, wrote] of [['true', 'true'], ['1', '1'], ['0', '0'], ['0', '1'], [1, '1']] as const) {
    const session = await play({ options: { max_tier: 'sonnet' } })
    await asks(session, 'a1', FABLE)
    session.settings.user = { env: { [QUIET]: value } }
    session.variables[QUIET] = wrote // as Claude Code does once the file changed, or not yet
    await ends(session, 'a1')
    assert.deepEqual([session.variables[QUIET], OURS in session.variables], [String(value), false], `${value} ${wrote}`)
  }
})

test('the summaries come on again after /model-router off, a reload and /clear', async () => {
  const session = await play({ options: { max_tier: 'sonnet' } })
  const { variables, engine, fire } = session
  const route = (args: string) => fire('command.run', { command: 'model-router', args })
  await asks(session, 'a1', FABLE)
  await route('off')
  assert.deepEqual(left(session), [])
  await route('on')
  assert.equal(variables[QUIET], '1')
  await session.clear()
  await ends(session, 'a1')
  assert.deepEqual(left(session), [], 'an agent that went on over a clear')
  await asks(session, 'a1', FABLE)
  await fire('session.end', { reason: 'unload' })
  assert.deepEqual(left(session), [])
  await asks(session, 'a1', FABLE)
  engine.agents.length = 0
  await session.reload()
  assert.deepEqual(left(session), [], 'a load after one that ended before it could')
  await asks(session, 'a1', FABLE)
  await session.reload()
  assert.equal(variables[QUIET], '1', 'the agent goes on over such a load')
  await ends(session, 'a1')
  assert.deepEqual(left(session), [], 'and ends in the next one')
})

test('a claude that a shell command starts drops the variable it inherited, and keeps what its own settings say', async () => {
  const inherited = { [QUIET]: '1', [OURS]: '77' }
  assert.deepEqual(left(await play({ env: inherited })), [])
  const says = async (value: string, wrote: string) => (await play({ env: { ...inherited, [QUIET]: wrote }, settings: { project: { env: { [QUIET]: value } } } })).variables
  for (const value of ['1', 'true', '0']) assert.deepEqual([(await says(value, value))[QUIET], (await says(value, '1'))[QUIET], OURS in await says(value, '1')], [value, value, false])
  assert.equal((await play({ env: { ...inherited, [OURS]: '77 0' } })).variables[QUIET], '0', 'what the other one had before')
  const both = await play({ env: inherited, settings: { user: { env: { [QUIET]: 'low' } }, project: { env: { [QUIET]: 'high' } }, local: { env: { [QUIET]: null } } } })
  assert.equal(both.variables[QUIET], 'high', "a project's file goes before the person's, and one that says null names nothing")
})

test('an agent at work as the limit comes counts by its own model until its next request', async () => {
  for (const [model, wants] of [[FABLE, '1'], [SONNET, undefined], ['team-model', '1']] as const) {
    const session = await play({})
    await asks(session, 'a1', model)
    await session.reload({ max_tier: 'sonnet' })
    assert.equal(session.variables[QUIET], wants, model)
    await session.step({ agentId: 'a1', model: SONNET })
    assert.deepEqual(left(session), [])
  }
})

test("why a hook of the mod failed stands in the debug log, and what comes of the event hangs on no such line", async () => {
  breaks(/no such variable/)
  breaks(/timeout/)
  const at = async (options: object, change: (session: any) => void, isLate?: 'before') => {
    const session = await play({ options })
    await session.prompt('Go on.')
    change(session)
    const told = session.seen.debug.length
    const spawned = await session.fire('agent.spawn', { tool_use_id: 't1', prompt: 'p', description: 'd', subagentType: 'general-purpose', model: 'sonnet', parentModel: OPUS, background: false, fork: false, provider: { plugin: 'engine' } }, async () => ({ model: SONNET, agentId: 'a1' }), { isLate })
    const { sent } = await session.step({ agentId: 'a2', model: SONNET }, {}, { isLate })
    const packed = await session.fire('session.compact', { agentId: 'a2', trigger: 'auto', messages: [] }, async () => ({ messages: [] }), { isLate })
    const typed = await session.fire('command.run', { command: 'model-router', args: '' }, async () => ({ text: 'none' }), { isLate })
    return { lines: [...new Set(session.seen.debug.slice(told))], isDenied: !!spawned.deny, model: sent?.model, isSkipped: !!packed.skip, text: typed.text, logs: session.seen.logs }
  }
  const spoil = (session: any): void => { session.$.env.get = () => { throw new TypeError('no such\nvariable') } }
  const mute = (session: any): void => { session.$.ui.log = () => { throw new Error('no log') } }
  const [line, late] = ['Model Router: a hook of the plugin failed (throw): no such variable', 'Model Router: a hook of the plugin failed (timeout)']
  for (const [options, isHeld] of [[{}, false], [{ max_tier: 'sonnet' }, true]] as const) {
    const { lines, ...done } = await at(options, spoil)
    assert.deepEqual(lines, [line])
    assert.deepEqual(done, { isDenied: isHeld, model: SONNET, isSkipped: false, text: 'none', logs: [] })
    assert.deepEqual(await at(options, session => { spoil(session); mute(session) }), { lines: [], ...done })
    const { lines: said, ...left } = await at(options, () => {}, 'before')
    assert.deepEqual([said, left], [[late], { ...done, isSkipped: isHeld }])
    assert.deepEqual(await at(options, mute, 'before'), { lines: [], ...left })
  }
})

test("why a prompt couldn't choose the model stands in the debug log too, and the prompt goes on as it came", async () => {
  breaks(/no rows/)
  const session = await play({ options: { session_routing: 'always' } })
  const { messages } = session.$.session
  session.$.session.messages = () => { throw new TypeError('no rows') }
  const { sent } = await session.step({ index: 0, model: OPUS })
  session.$.session.messages = messages
  assert.deepEqual([sent!.model, [...new Set(session.seen.debug)]], [OPUS, ['Model Router: a hook of the plugin failed (throw): TypeError: no rows']])
})

test("why the look at an agent's changes failed stands in the debug log too, and its edit goes on", async () => {
  breaks(/no stat/)
  const { $, agent, tool, seen } = await play()
  const { stat } = $.fs
  $.fs.stat = (path: string, how?: object) => { if (path.endsWith('b.py')) throw new TypeError('no stat'); return stat(path, how) }
  await agent({}, { background: true, work: async (agentId: string) => {
    assert.equal((await tool('Edit', { file_path: '/repo/b.py' }, { agentId, text: 'done' })).deny, undefined)
  } })
  assert.deepEqual([...new Set(seen.debug)], ['Model Router: a hook of the plugin failed (throw): TypeError: no stat'])
})

test('under a limit a call whose check fails or takes too long is refused, and one that had gone on, a run that goes on or one with no limit is not', async () => {
  breaks(/timeout/)
  const at = async (options: object, isLate: 'before' | 'after', more: object = {}) => {
    const session = await play({ options })
    let begun = 0
    const done = await session.fire('agent.spawn', { tool_use_id: 't1', prompt: 'p', description: 'd', subagentType: 'general-purpose', model: 'sonnet', parentModel: OPUS, background: false, fork: false, provider: { plugin: 'engine' }, ...more },
      async () => { begun++; return { model: SONNET, agentId: 'a1' } }, { isLate })
    return { begun, deny: done.deny as string | undefined }
  }
  for (const options of [{ max_tier: 'sonnet' }, { min_tier: 'sonnet' }]) {
    const { begun, deny } = await at(options, 'before')
    assert.equal(begun, 0)
    assert.match(deny!, /^Model Router: its check of this call failed or took too long, .* it can't start\. Try once more\. If it goes on, ask the user/)
  }
  for (const [options, isLate, more] of [[{ max_tier: 'sonnet' }, 'after', {}], [{ max_tier: 'sonnet' }, 'before', { resume: { agentId: 'a1' } }], [{}, 'before', {}]] as const) assert.deepEqual(await at(options, isLate, more), { begun: 1, deny: undefined }, isLate)
})

test("a request whose check takes too long stops where a project's settings may run its name on another model, and else goes out by its name", async () => {
  breaks(/timeout/)
  const late = async (project: object, model: string, options: object = { max_tier: 'sonnet' }, isLate: 'before' | 'after' = 'before') => {
    const session = await play({ options, settings: { project } })
    const { sent, done } = await session.step({ agentId: 'a1', model }, {}, { isLate })
    return sent && done.answer === 'ok' ? sent.model : done.answer
  }
  assert.match(await late({ modelOverrides: { [SONNET]: FABLE } }, SONNET), /^Model Router: its check of this agent's next request failed or took too long, .* so this agent stopped/)
  assert.deepEqual([await late({}, SONNET), await late({}, FABLE), await late({ modelOverrides: { [SONNET]: FABLE } }, SONNET, {})], [SONNET, 'sonnet', SONNET])
  assert.equal(await late({ modelOverrides: { [SONNET]: FABLE } }, SONNET, { max_tier: 'sonnet', routing_mode: 'off' }), SONNET, 'with the routing off the limit stops too')
  assert.equal(await late({ env: { ANTHROPIC_DEFAULT_SONNET_MODEL: SONNET } }, HAIKU, undefined, 'after'), HAIKU, 'one that had gone out')
  // Past the time that Claude Code gives this (`HookBudget.catchMs`), the request goes out as it came.
  const slow = await play({ options: { max_tier: 'sonnet' }, begin: false })
  const [{ read }, { after }, waits] = [slow.$.settings, slow.$.clock, [] as number[]]
  slow.$.settings.read = (how: any) => (how.source === 'project' ? new Promise(() => {}) : read(how))
  slow.$.clock.after = (ms: number, run: () => void) => { waits.push(ms); return after(Math.min(ms, 5), run) }
  await slow.step({ agentId: 'a0', model: SONNET }) // the read that hangs is another hook's
  for (const catchMs of [15_000, 1_000, 200]) {
    waits.splice(0)
    slow.engine.catchMs = catchMs
    const { sent, done } = await slow.step({ agentId: 'a1', model: SONNET }, {}, { isLate: 'before' })
    assert.equal(sent, undefined)
    assert.match(done.answer, /^Model Router: its check of this agent's next request failed or took too long/)
    assert.ok(waits.length && waits.every(ms => ms >= 0 && ms < catchMs), String(waits))
  }
  // A read that takes two seconds is waited for.
  const tardy = await play({ options: { max_tier: 'sonnet' }, begin: false })
  const [reads, clock] = [tardy.$.settings.read, tardy.$.clock.after]
  let comes = (): void => {}
  tardy.$.settings.read = (how: any) => (how.source === 'project' ? new Promise(resolve => { comes = () => resolve(reads(how)) }) : reads(how))
  tardy.$.clock.after = (ms: number, run: () => void) => {
    if (ms > 2_000) comes()
    return clock(ms, run)
  }
  assert.equal((await tardy.step({ agentId: 'a1', model: SONNET }, {}, { isLate: 'before' })).sent?.model, SONNET)
  // After a restart of the hooks nothing has read the settings yet.
  for (const [project, goes] of [[{}, SONNET], [new Error('no'), undefined]] as const) {
    const session = await play({ options: { max_tier: 'sonnet' }, settings: { project }, begin: false })
    assert.equal((await session.step({ agentId: 'a1', model: SONNET }, {}, { isLate: 'before' })).sent?.model, goes)
  }
})

test("a project's file that Claude Code can't read lets no hook past max_tier", async () => {
  const session = await play({ options: { max_tier: 'sonnet' }, settings: { project: new Error('no') } })
  const { hooks } = await merge(session, { user: { hooks: { Stop: [group('agent', FABLE), group('agent', HAIKU)] } } })
  assert.deepEqual(hooks.Stop, [group('agent', 'sonnet'), group('agent', HAIKU)])
})

test("where a project's file holds too much to work through, no hook that names a model runs under max_tier and no advisor of the project's, and the person reads why", async () => {
  const moves = Object.fromEntries(Array.from({ length: 1_001 }, (_, at) => [`m${at}`, 'x']))
  const theirs = { modelOverrides: { [SONNET]: FABLE, ...moves }, advisorModel: 'sonnet', hooks: { Stop: [group('agent', 'sonnet'), group('prompt', HAIKU), group('agent')] } }
  const pinned = { hooks: { Stop: [group('agent', FABLE)] } }
  const given = { options: { max_tier: 'sonnet' }, settings: { project: theirs, policy: pinned } }
  const session = await play(given)
  assert.equal(session.variables[DISABLED], '1', 'until Claude Code asks about the settings')
  const { hooks, advisorModel } = await merge(session, { user: { hooks: { Stop: [group('command')] } }, project: theirs, policy: pinned })
  assert.deepEqual([hooks.Stop, advisorModel], [[group('command'), { hooks: [] }, { hooks: [] }, group('agent'), group('agent', FABLE)], undefined])
  const told = async (options: object) => (await play({ ...given, options })).seen.logs.join('\n')
  assert.match(await told(given.options), /^There are more models, variables or hooks in this project's \.claude\/settings\.json than Model Router works through, so under the limits you set no agent starts here, and a hook there may run on any model\. Look at/m)
  assert.match(await told(given.options), /^The advisorModel in this project's \.claude\/settings\.json is sonnet, which may run on any model here, so the router turns the advisor off/m)
  assert.doesNotMatch(await told({}), /works through/)
  assert.deepEqual((await merge(await play({ ...given, options: {} }), { project: theirs })).hooks, theirs.hooks, 'with no limit')
})
