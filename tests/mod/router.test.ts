// The mod as a whole: a session played through it (play.ts), and what reaches Claude Code, Claude and the person.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { play } from './play.ts'

const AGENT = (text: string, front = ''): string => `---\nname: ${text}\ndescription: x\n${front}---\nWork.\n`
const said = (lines: readonly string[], part: string): boolean => lines.some(line => line.includes(part))

test('an Agent call goes out on the model it names, at the effort of the work that model stands for', async () => {
  const { agent } = await play()
  const { sent, steps } = await agent({ model: 'haiku' })
  assert.equal(sent.model, 'haiku')
  assert.equal(steps[0]!.effort, 'medium')
  const judged = await agent({ model: 'opus', description: 'Review the diff' })
  assert.equal(judged.steps[0]!.effort, 'high')
})

test('an effort the call names is kept, and the caller sees no change of its brief but the start note', async () => {
  const { agent } = await play()
  const { sent, steps } = await agent({ model: 'sonnet', effort: 'low', prompt: 'List the files.' })
  assert.equal(steps[0]!.effort, 'low')
  assert.match(sent.prompt, /^List the files\.\n\nA change to code that can be run/)
  const description = 'Finds files, symbols, call sites and config when that takes more than a few searches. Writes nothing.'
  const own = await agent({ subagent_type: 'model-router:scout', prompt: 'Look.' }, { kind: { offer: { source: 'plugin', description, provider: { plugin: 'model-router@inline' } } } })
  assert.equal(own.sent.prompt, 'Look.')
  assert.equal(own.sent.model, 'haiku')
})

test('an agent whose file can\'t be found keeps its author\'s choice, except under a limit or where a project may have written it', async () => {
  const offers = { 'kit:helper': { source: 'plugin', provider: { plugin: 'kit@inline' } }, mine: { source: 'flagSettings', provider: { plugin: 'flag' } }, theirs: { source: 'projectSettings', provider: { plugin: 'project' } } }
  const sent = async (options: Record<string, unknown>) => {
    const { agent } = await play({ options })
    return Promise.all(Object.entries(offers).map(async ([subagent_type, offer]) => {
      const { sent: out, deny } = await agent({ subagent_type }, { kind: { offer } })
      return deny ?? out.model ?? 'as its file says'
    }))
  }
  assert.deepEqual(await sent({}), ['as its file says', 'as its file says', 'sonnet'])
  assert.deepEqual(await sent({ max_tier: 'sonnet' }), ['sonnet', 'sonnet', 'sonnet'])
  assert.deepEqual(await sent({ min_tier: 'opus' }), ['opus', 'opus', 'opus'])
})

test('two agents started at once with one brief never take each other\'s effort', async () => {
  const { agent } = await play()
  const [low, high] = await Promise.all([agent({ model: 'sonnet', effort: 'low' }), agent({ model: 'sonnet', effort: 'xhigh' })])
  assert.deepEqual([low.steps[0]!.effort, high.steps[0]!.effort], ['low', 'xhigh'])
})

test('max_tier lowers a call and min_tier raises one, and each request is held as well', async () => {
  const { agent, step } = await play({ options: { max_tier: 'sonnet' } })
  assert.equal((await agent({ model: 'opus' })).sent.model, 'sonnet')
  const { sent } = await step({ agentId: 'unseen', model: 'claude-opus-5-6' })
  assert.match(sent!.model, /sonnet/)
  const raised = await play({ options: { min_tier: 'sonnet' } })
  assert.equal((await raised.agent({ model: 'haiku' })).sent.model, 'sonnet')
})

test('a variable that forces every agent above the cap keeps it from starting, and Claude reads why', async () => {
  const { agent } = await play({ options: { max_tier: 'haiku' }, env: { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', CLAUDE_CODE_SUBAGENT_MODEL: 'opus' } })
  const { sent, result } = await agent({ model: 'haiku' })
  assert.equal(sent, null)
  assert.match(result.text, /CLAUDE_CODE_SUBAGENT_MODEL/)
})

test('a fork and a resumed run pass as they came, with no note in their brief', async () => {
  const { agent, fire } = await play()
  assert.equal((await agent({ subagent_type: 'fork', prompt: 'go on' })).sent.prompt, 'go on')
  const resumed = { tool_use_id: 't1', prompt: 'more', description: 'd', subagentType: 'Explore', parentModel: 'claude-opus-5-6', fork: false, background: true, resume: { agentId: 'a9' }, provider: { plugin: 'engine' } }
  assert.deepEqual(await fire('agent.spawn', resumed, async sent => ({ agentId: 'a9', sent })), { agentId: 'a9', sent: resumed })
})

test('a variable that pins workflow agents decides a stage whatever model its script names', async () => {
  const env = { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'haiku' }
  const runs = () => 'claude-haiku-5-5'
  const { steps } = await (await play({ env, effort: 'low' })).agent({ model: 'opus' }, { workflow: true, runs })
  assert.deepEqual([steps[0]!.model, steps[0]!.effort], ['claude-haiku-5-5', 'medium'])
  for (const model of ['opus', undefined]) {
    const { result } = await (await play({ env, options: { min_tier: 'sonnet' } })).agent(model ? { model } : {}, { workflow: true, runs })
    assert.match(result.text, /CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on haiku, below the min_tier/)
  }
})

test('a workflow stage gets its effort raised, never lowered, and takes no part in redos', async () => {
  const { agent, book } = await play()
  const { steps } = await agent({ model: 'opus' }, { workflow: true })
  assert.equal(steps[0]!.effort, 'high')
  assert.deepEqual((await book()).runs, { out: {}, done: {} })
  const high = await play({ effort: 'max' })
  assert.equal((await high.agent({ model: 'opus' }, { workflow: true })).steps[0]!.effort, 'max')
})

test('a marked redo climbs from the run it redoes: effort first, then the model', async () => {
  const { agent } = await play()
  await agent({ model: 'sonnet', description: 'Fix the parser' })
  const first = await agent({ model: 'sonnet', description: 'Redo: Fix the parser' })
  assert.deepEqual([first.sent.model, first.steps[0]!.effort], ['sonnet', 'high'])
  const second = await agent({ model: 'sonnet', description: 'Redo: Fix the parser' })
  assert.equal(second.sent.model, 'opus')
})

test('a run that failed or was stopped is no run a redo climbs from', async () => {
  const { agent, book } = await play()
  await agent({ model: 'sonnet', description: 'Fix it' }, { reason: 'error' })
  assert.deepEqual((await book()).runs, { out: {}, done: {} })
})

test('a call that fails on its model names another, and one that fails on anything else says nothing', async () => {
  const { agent } = await play()
  const gone = await agent({ model: 'sonnet' }, { fails: 'API Error: 404 model: sonnet not_found_error' })
  assert.ok(said(gone.context, 'looks unavailable here'))
  assert.deepEqual((await agent({ model: 'sonnet' }, { fails: 'the tool broke' })).context, [])
})

test('after two failures in a row the family is routed around, and a run on it brings it back', async () => {
  const { agent, store } = await play()
  for (let n = 0; n < 2; n++) await agent({ model: 'sonnet' }, { fails: 'API Error: 404 model: sonnet not_found_error' })
  assert.notEqual((await agent({ model: 'sonnet' })).sent.model, 'sonnet')
  await store.delete('health')
  assert.equal((await agent({ model: 'sonnet' })).sent.model, 'sonnet')
})

test('the first agent brings the rule on briefs and the table once, and a compaction brings them again', async () => {
  const { agent, turn, step } = await play()
  await turn(async () => {
    const { context } = await agent({ model: 'haiku' })
    assert.ok(said(context, 'an agent starts from its brief alone') && said(context, 'Here every Agent call names both'))
    assert.deepEqual((await agent({ model: 'haiku' })).context, [])
    await step({ messageCount: 400 })
    await step({ messageCount: 3 })
    assert.ok(said((await agent({ model: 'haiku' })).context, 'Here every Agent call names both'))
  })
})

test('a new model of the session brings its own table', async () => {
  const { agent, engine } = await play()
  await agent({ model: 'haiku' })
  engine.model = 'claude-sonnet-5-6'
  assert.ok(said((await agent({ model: 'haiku' })).context, 'up to sonnet'))
})

test('a session that starts no agent reads nothing of the router, however much it does itself', async () => {
  const session = await play()
  const { prompt, turn, seen } = session
  assert.deepEqual(await prompt('hello'), [])
  assert.deepEqual(await turn(async () => {
    assert.ok((await reads(session, 120)).every(({ context, deny }) => !context.length && !deny))
  }), [])
  assert.deepEqual([await prompt('and now'), seen.toasts, seen.asked], [[], [], []])
})

test('a prompt another hook drops leaves what was beside it to be said again', async () => {
  const { prompt } = await play({ model: 'claude-sonnet-5-6' })
  const first = await prompt('use opus for this', { drop: true })
  assert.ok(said(first, 'mentions the opus model'))
  assert.deepEqual(await prompt('use opus for this'), first)
})

test('a dropped prompt brings back what waited, and not the table the agent brought', async () => {
  const { prompt, agent, tool, write, top } = await play()
  write('repo/a.ts', '1')
  const { context } = await agent({}, { background: true, work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
  assert.ok(said(context, 'Here every Agent call names both'))
  const report = (how: object = {}) => prompt('<task-notification>', { kind: 'task-notification', ...how })
  const first = await report({ drop: true })
  assert.ok(said(first, 'no check has run'))
  assert.deepEqual([await report(), await report()], [first, []])
  assert.ok(!said((await agent({ model: 'sonnet' })).context, 'Here every Agent call names both'))
})

test('a rewind to before the table brings it again', async () => {
  const { agent, state, book } = await play()
  const { context } = await agent({ model: 'haiku' })
  await book()
  state.held.delete('model-router.book')
  assert.deepEqual([context.length > 0, (await agent({ model: 'haiku' })).context], [true, context])
})

test('a run is dropped only where Claude Code no longer lists its agent', async () => {
  const { engine, turn, book, state } = await play()
  const run = { task: 'x', level: 'standard', model: 'sonnet', effort: 'medium', at: Date.now() }
  const start = async (...ids: string[]) => state.set('model-router.book', { runs: { out: Object.fromEntries(ids.map(id => [id, run])), done: {} } })
  await start('a1', 'a2')
  Object.defineProperty(engine, 'agents', { configurable: true, get: () => { throw new Error('busy') } })
  await turn()
  assert.deepEqual(Object.keys((await book()).runs.out), ['a1', 'a2'], 'a read that fails shows nothing')
  Object.defineProperty(engine, 'agents', { configurable: true, value: [{ id: 'a1', taskStatus: 'running' }] })
  await turn()
  assert.deepEqual(Object.keys((await book()).runs.out), ['a1'])
})

test('a model the person asks for lifts the bound for the conversation, and one a report names does not', async () => {
  const { prompt, agent } = await play({ model: 'claude-sonnet-5-6' })
  assert.equal((await agent({ model: 'opus' })).sent.model, 'sonnet')
  await prompt('use opus for this', { kind: 'task-notification' })
  assert.equal((await agent({ model: 'opus' })).sent.model, 'sonnet')
  assert.ok(said(await prompt('use opus for this'), 'mentions the opus model'))
  assert.equal((await agent({ model: 'opus' })).sent.model, 'opus')
})

test('an agent file\'s own model is kept for a call that names none', async () => {
  const { agent } = await play({ files: { 'repo/.claude/agents/checker.md': AGENT('checker', 'model: haiku\n') } })
  const { sent } = await agent({ subagent_type: 'checker' }, { kind: { offer: { source: 'projectSettings' } } })
  assert.ok(sent.model === undefined || sent.model === 'haiku')
})

test('an agent\'s edit with no check after it is asked about once as the turn ends', async () => {
  const { agent, turn, tool, write, top } = await play()
  const edits = async (id: string): Promise<void> => {
    write('repo/a.ts', `${Math.random()}`)
    await tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id })
  }
  assert.ok(said(await turn(async () => assert.ok(said((await agent({ model: 'sonnet' }, { work: edits })).context, 'no check has run on what the agent changed'))), 'nothing has checked them yet'))
  assert.deepEqual(await turn(), [])
  assert.deepEqual(await turn(async () => {
    await agent({ model: 'sonnet' }, { work: edits })
    await tool('Bash', { command: 'npm test' })
  }), [])
})

test('an agent that ran the program it wrote has checked it, until it changes the program again', async () => {
  const { agent, turn, tool, write, top } = await play()
  const file = { file_path: `${top}/repo/z.py` }
  // A model's reply stands between two tool calls, so no two share a millisecond.
  const later = () => new Promise(done => setTimeout(done, 3))
  const writes = async (id: string): Promise<void> => {
    await later()
    write('repo/z.py', 'print(1)')
    await tool('Write', file, { agentId: id })
    await later()
  }
  const runs = (id: string) => tool('Bash', { command: 'python3 z.py' }, { agentId: id })
  assert.deepEqual(await turn(() => agent({}, { work: async (id: string) => { await writes(id); await runs(id) } })), [])
  assert.ok(said(await turn(() => agent({}, { work: async (id: string) => { await writes(id); await runs(id); await writes(id) } })), 'nothing has checked them yet'))
})

test('no ask comes for the main conversation\'s own edit, a check that never ran, or while an agent still works', async () => {
  const { agent, turn, tool, write, top } = await play()
  const file = { file_path: `${top}/repo/a.ts` }
  write('repo/a.ts', '1')
  assert.deepEqual(await turn(() => tool('Edit', file)), [])
  const edits = (id: string) => tool('Edit', file, { agentId: id })
  assert.deepEqual(await turn(() => agent({}, { work: edits }), { stop: { background_tasks: [{ type: 'subagent' }] } }), [])
  assert.ok(said(await turn(() => tool('Bash', { command: 'npm test' }, { text: 'sh: npm: command not found', isError: true })), 'nothing has checked them yet'))
})

test('where Claude Code passes the Stop event over, the ask comes as a prompt of its own', async () => {
  const { agent, turn, tool, write, top, seen } = await play({ guard: true })
  write('repo/a.ts', '1')
  await turn(() => agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) }))
  assert.equal(seen.prompts.length, 1)
  await turn()
  assert.equal(seen.prompts.length, 1)
})

test('files an agent\'s shell changed are named beside its report', async () => {
  const { agent, tool, write, engine } = await play()
  const { context } = await agent({}, { work: (id: string) => tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => {
    write('repo/out.json', '{}')
    engine.changes = [{ path: 'out.json', state: 'untracked' }]
  } }) })
  assert.ok(said(context, '`out.json`'))
})

test('a review that read the work and answered counts as its check', async () => {
  const { agent, turn, tool, write, top } = await play()
  write('repo/a.ts', '1')
  assert.deepEqual(await turn(async () => {
    await agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
    await agent({ subagent_type: 'model-router:reviewer' }, { work: (id: string) => tool('Read', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
  }), [])
})

test('a background agent\'s lines come with its report', async () => {
  const { agent, tool, prompt, write, top } = await play()
  write('repo/a.ts', '1')
  const { context } = await agent({}, { background: true, work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
  assert.ok(!said(context, 'no check has run'))
  assert.ok(said(await prompt('<task-notification>', { kind: 'task-notification' }), 'no check has run on what the agent changed'))
})

const reads = async ({ tool }: { tool: (name: string, input?: object, how?: object) => Promise<any> }, times: number, how = {}): Promise<any[]> => {
  const found = []
  for (let n = 0; n < times; n++) found.push(await tool('Read', { file_path: '/x' }, { text: 'y'.repeat(9_000), ...how }))
  return found
}

const NOTE = 'Some of what is left may go better to agents'
const noted = (calls: readonly any[]): number[] => calls.flatMap(({ context }, at) => (said(context, NOTE) ? [at] : []))

test('delegation on: a conversation that keeps much work gets one note, with the table, and nothing is refused', async () => {
  const session = await play({ options: { delegation: 'on' } })
  await session.turn(async () => {
    const calls = await reads(session, 80)
    assert.deepEqual([noted(calls), calls.some(({ deny }) => deny)], [[24], false])
    assert.ok(said(calls[24].context, 'Here every Agent call names both'))
    assert.deepEqual((await session.agent({ model: 'haiku' })).context, [], 'the first agent brings neither again')
  })
  await session.turn(async () => assert.deepEqual(noted(await reads(session, 40)), []))
})

test('delegation on: code that ran raises the bar, a turn or an agent starts the count over, and other agents\' calls count for nothing', async () => {
  const session = await play({ options: { delegation: 'on' } })
  await session.turn(async () => {
    await session.tool('Bash', { command: 'npm test' })
    assert.deepEqual(noted(await reads(session, 40)), [])
  })
  await session.turn(async () => {
    assert.deepEqual(noted(await reads(session, 24)), [])
    assert.deepEqual(noted([...await reads(session, 30, { agentId: 'a1' }), ...await reads(session, 30, { by: 'other' })]), [])
    await session.agent({ model: 'haiku' }, { fails: 'spawn' })
    await session.agent({ model: 'haiku' })
    assert.deepEqual(noted(await reads(session, 24)), [])
    assert.deepEqual(noted(await reads(session, 1)), [0])
  })
})

test('the note stays away while no agent can start, where one model is forced on all, and with routing off', async () => {
  const shut = await play({ options: { delegation: 'on' } })
  shut.engine.tools = ['Read']
  const forced = await play({ options: { delegation: 'on' }, env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } })
  const off = await play({ options: { delegation: 'on', routing_mode: 'off' } })
  for (const session of [shut, forced, off]) await session.turn(async () => assert.deepEqual(noted(await reads(session, 60)), []))
  const { sent, context } = await off.agent({ model: 'opus', prompt: 'x' })
  assert.deepEqual([sent.model, sent.prompt, context], ['opus', 'x', []])
})

test('an option that changes mid-session keeps what the conversation has on record', async () => {
  const { agent, load, prompt } = await play({ model: 'claude-sonnet-5-6' })
  await prompt('use opus for this')
  await agent({ model: 'sonnet', description: 'Fix it' })
  load({ verify_gate: false })
  const { sent, context } = await agent({ model: 'opus' })
  assert.deepEqual([sent.model, context], ['opus', []])
  assert.equal((await agent({ model: 'sonnet', description: 'Redo: Fix it' })).steps[0]!.effort, 'high')
})

test('a clear starts another conversation: nothing asked for, told or run before it counts', async () => {
  const { agent, fire, prompt, state } = await play({ model: 'claude-sonnet-5-6' })
  await prompt('use opus for this')
  await agent({ model: 'opus' })
  await fire('session.end', { reason: 'clear', sessionId: 's1', resume: {} })
  state.held.clear() // Claude Code gives the new conversation a state of its own
  const { sent, context } = await agent({ model: 'opus' })
  assert.equal(sent.model, 'sonnet')
  assert.ok(said(context, 'Here every Agent call names both'))
})

test('after a clear, an agent whose run starts before its spawn answers keeps its route in the pane', async () => {
  const { engine, fire, state } = await play({ isInteractive: true })
  const start = async (id: string) => {
    await fire('agent.spawn', { tool_use_id: `toolu_${id}`, prompt: id, description: id, subagentType: 'Explore', parentModel: engine.model, background: false, provider: { plugin: 'engine' } }, async () => {
      engine.agents.push({ id, type: 'Explore', status: 'running', taskStatus: 'running', startTime: 1, description: id })
      await fire('turn.start', { text: id, turnId: id, agentId: id })
      await new Promise(done => setTimeout(done, 20)) // the pane lists it by now
      return { agentId: id }
    })
    await new Promise(done => setTimeout(done, 20))
    return ((await state.get('model-router.board')) as any).agents.find((row: any) => row.id === id).call
  }
  assert.equal(await start('before'), 'toolu_before')
  await fire('session.end', { reason: 'clear', sessionId: 's1', resume: {} })
  state.held.clear()
  engine.agents = []
  assert.equal(await start('after'), 'toolu_after')
})

test('the day\'s usage holds each call, what it ran on, its tokens and its estimate', async () => {
  const { agent, book, day } = await play()
  await agent({ model: 'haiku' })
  await agent({ model: 'opus' }, { workflow: true })
  await book()
  const { agents, runs, tokens } = await day()
  assert.equal(agents['general-purpose'].calls, 2)
  assert.deepEqual([runs, tokens], [{ haiku: 1, opus: 1 }, { haiku: 110, opus: 110 }])
  assert.equal(agents['general-purpose'].usd.toFixed(2), '0.02')
})

test('the session check stays away once a prompt came, and asks where none did', async () => {
  for (const [isPrompted, asked] of [[true, 0], [false, 1]] as const) {
    const { fire, prompt, seen, top } = await play({ model: 'claude-haiku-5-5', begin: false, options: { session_check: 'ask' } })
    const started = fire('session.start', { cwd: `${top}/repo`, surface: 'terminal', isInteractive: true })
    if (isPrompted) void prompt('hello')
    await started
    await new Promise(done => setTimeout(done, 60))
    assert.equal(seen.asked.length, asked)
  }
})

test('the command waits for the turn to end, since Claude reads the answer of one that runs during it', async () => {
  const { fire, seen } = await play()
  assert.deepEqual(seen.commands.map(({ name, immediate }) => [name, immediate]), [['model-router', undefined]])
  assert.equal((await fire('command.run', { command: 'model-router', args: '' })).isTextDisplayOnly, true)
})

test('the pane names the model the person just switched to', async () => {
  const { engine, fire, state } = await play({ isInteractive: true })
  const shown = async () => { await new Promise(done => setTimeout(done, 30)); return (await state.get('model-router.routes') as any).session.model }
  assert.match(await shown(), /opus/)
  engine.model = 'claude-sonnet-5-6'
  await fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', to_model: 'claude-sonnet-5-6' })
  assert.match(await shown(), /sonnet/)
})

test('the route skill reads the policy, also with routing off', async () => {
  for (const mode of ['auto', 'off']) {
    const { prompt } = await play({ options: { routing_mode: mode } })
    assert.ok(said(await prompt('/model-router:route', { command: { name: 'model-router:route' } }), `Routing: **${mode}**`))
  }
})

test('the settings hooks are told to stand aside, and the person reads what moves agents past the router', async () => {
  const { seen } = await play({ env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'haiku' } })
  assert.equal(seen.env.MODEL_ROUTER_MOD, '4242')
  assert.ok(said(seen.logs, 'CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL'))
})

test('an agent\'s compaction that breaks down is skipped under a limit, not made on a model outside it', async () => {
  const compact = async (options: object) => {
    const { fire, step } = await play({ options })
    await step({ agentId: 'a1' }, { usage: null }) // too long, so it got no answer
    return fire('session.compact', { agentId: 'a1', trigger: 'auto', messages: null }, async () => 'compacted')
  }
  assert.match((await compact({ max_tier: 'haiku' })).skip, /did not compact this agent's conversation.*the plugin failed\.$/)
  assert.equal(await compact({}), 'compacted')
})

test('an agent with a user limit and a broken machine still goes out inside it, and any other call goes on as it came', async () => {
  const { step, $, agent } = await play({ options: { max_tier: 'haiku' } })
  $.session.info = async () => { throw new Error('broken') }
  const { sent } = await step({ agentId: 'a1', model: 'claude-opus-5-6' })
  assert.match(sent!.model, /haiku/)
  assert.match((await agent({ model: 'opus' })).steps[0]!.model, /haiku/)
})
