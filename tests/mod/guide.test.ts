// Where the rule Claude chooses a model by reaches it, and what the mod notes of that, also where Claude Code's own answer about the conversation is late,
// missing or tells of no reply yet.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import { LIST, play } from './play.ts'

const RULE = /^Available agent types [^]*\n\nModel Router: how to choose the `model` of an Agent call and of a workflow script's `agent\(\)`\.\n\n## Which model\n/
const NEW_RULE = /^Model Router: from now on, choose the `model`/
const NO_RULE = /^Model Router: what stands under "Which model", beside the list of agents or in a later note, holds no longer/
/** A session with no built-in guard, as Claude Code starts it. */
async function open(...how: Parameters<typeof play>) {
  const session = await play(...how)
  await session.unguarded()
  return session
}

test('the rule stands in the Agent tool\'s description also where the conversation can\'t be read', async () => {
  const { described, prompt, engine } = await play()
  Object.defineProperty(engine, 'messages', { get: () => { throw new Error('no transcript') } })
  assert.match(await described('Agent'), /\n\n## Which model\n/)
  assert.deepEqual(await prompt('hello'), [])
  const first = await play()
  Object.defineProperty(first.engine, 'messages', { get: () => { throw new Error('no transcript') } })
  assert.match((await first.prompt('/model-router:route', { command: { name: 'model-router:route' } })).join('\n'), /Routing: /, 'and a prompt keeps what else it brings')
})

test('a conversation that no reply has reached yet did not begin without the rule', async () => {
  const { described, prompt, engine } = await play()
  engine.messages.push({ role: 'user', text: 'x' })
  assert.deepEqual(await prompt('hello'), [])
  await described('Agent')
  assert.deepEqual(await prompt('go on'), [])
})

test('a compaction while the conversation was being read brings the rule all the same', async () => {
  const { listed, prompt, engine, fire } = await open()
  let read = (_: unknown): void => {}
  Object.assign(engine, { messages: new Promise(done => { read = done }) })
  const asked = listed()
  await new Promise(done => { setTimeout(done, 20) })
  await fire('session.compact', { trigger: 'manual', messages: [] }, async () => ({ messages: [] }))
  read([{ role: 'assistant', text: 'y' }])
  assert.equal(await asked, LIST)
  const text = await listed()
  assert.match(text, RULE)
  Object.assign(engine, { messages: [{ role: 'assistant', text: 'y' }, { role: 'user', text }] })
  assert.deepEqual(await prompt('go on'), [])
})

test('the tools and the system prompt stay as they are, so that a session finds them in the prompt cache', async () => {
  for (const options of [{}, { session_routing: 'auto' }]) {
    const { fire, described, listed, engine } = await open({ options })
    assert.match(await listed(), RULE)
    for (const tool of ['Agent', 'Workflow', ...engine.tools]) {
      assert.equal(await described(tool), `What ${tool} does.`)
      assert.deepEqual(await fire('tool.offer', { tool, for: 'list' }, async () => ({ isOffered: true })), { isOffered: true })
    }
    const sections = [{ id: 'lean_body', text: 'x', scope: 'shared' }]
    assert.deepEqual(await fire('prompt.compose', { model: engine.model }, async () => ({ sections })), { sections })
    assert.deepEqual(await fire('prompt.section', { name: 'memory', text: 'x' }, async () => ({ text: 'x' })), { text: 'x' })
  }
})

test('under the built-in guard, where no list reaches the mod, the rule stands in the description, and nowhere twice', async () => {
  const { described, listed } = await play()
  assert.match(await described('Agent'), /\n\n## Which model\n/)
  assert.equal(await listed(), LIST)
})

test('the whole list of agents brings the rule once, to the conversation and to an agent that can start others', async () => {
  const { attached, listed, prompt, turn, engine } = await open()
  for (const text of ['New agent types are now available for the Agent tool:\n- mine: Helps.', 'The following agent types are no longer available:\n- mine']) assert.equal(await attached('agent_listing_delta', text), text)
  assert.deepEqual(await prompt('hello'), [])
  const text = await listed()
  assert.match(text, RULE)
  assert.equal(await attached('agent_listing_delta', text), text, 'Claude Code can ask again about the list as it was kept')
  assert.equal(await listed('a1'), text)
  await turn()
  assert.deepEqual(await prompt('go on'), [])
  Object.defineProperty(engine, 'messages', { get: () => { throw new Error('no transcript') } })
  assert.match(await listed(), RULE, 'also where the conversation can\'t be read')
})

test('the list goes by the session\'s model and the limits, and a change after it comes as a note', async () => {
  for (const setup of [{ model: 'claude-haiku-5-5' }, { options: { max_tier: 'haiku' } }, { options: { routing_mode: 'off' } }, { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' } }]) {
    assert.equal(await (await open(setup)).listed(), LIST, JSON.stringify(setup))
  }
  const { listed, prompt, turn, fire } = await open()
  const run = (args: string) => fire('command.run', { command: 'model-router', args })
  await listed()
  await turn()
  await run('off')
  assert.match((await prompt('go on')).join('\n'), NO_RULE)
  await turn()
  assert.deepEqual(await prompt('and on'), [], 'once')
  assert.equal(await listed('a1'), LIST, 'nor does an agent that starts now read any')
  await run('on')
  assert.match((await prompt('and now')).join('\n'), NEW_RULE)
})

test('a session on a name that tells no family gets the rule of the family that the person says it counts as', async () => {
  const ARN = 'arn:aws:bedrock:us-east-1:123456789012:application-inference-profile/abc123'
  const bedrock = { CLAUDE_CODE_USE_BEDROCK: '1', AWS_REGION: 'us-east-1' }
  for (const [family, plain] of [['haiku', 'claude-haiku-5-5'], ['sonnet', 'claude-sonnet-5-6'], ['opus', 'claude-opus-5-6'], ['fable', 'claude-fable-5-2']] as const) {
    const rule = await (await open({ model: plain })).listed()
    assert.equal(rule === LIST, family === 'haiku')
    assert.equal(await (await open({ model: 'corp-llm', options: { session_family: family } })).listed(), rule, family)
    const usual = await (await open({ model: `us.anthropic.${plain}`, env: bedrock })).listed()
    assert.equal(await (await open({ model: ARN, env: { ...bedrock, [`ANTHROPIC_DEFAULT_${family.toUpperCase()}_MODEL`]: ARN } })).listed(), usual, `${family} by its variable`)
  }
})

test('a project can\'t say what family such a session counts as, so no agent gets above max_tier by it and no reviewer a weaker model', async () => {
  const versions = { haiku: '5-5', sonnet: '5-6', opus: '5-6', fable: '5-2' }
  const families = Object.keys(versions)
  const calls = [{}, { model: 'fable' }, { subagent_type: 'model-router:reviewer' }, { subagent_type: 'model-router:reviewer', model: 'opus' }]
  const at = async (project: { env?: Record<string, string> }) => {
    const { listed, agent } = await open({ model: 'corp-llm', options: { max_tier: 'opus' }, env: project.env ?? {}, settings: { project } })
    const [rule, sent] = [await listed(), [] as unknown[]]
    for (const [n, call] of calls.entries()) sent.push((await agent({ description: `n${n}`, ...call })).sent.model)
    return { rule, sent }
  }
  const usual = await at({})
  assert.deepEqual(usual.sent, ['opus', 'opus', 'opus', 'opus'])
  for (const family of families) assert.deepEqual(await at({ env: { CLAUDE_PLUGIN_OPTION_SESSION_FAMILY: family } }), usual, family)
  const ofFamily = /The built-in `Explore` runs on|If you are an agent on a weaker model/
  assert.match(await (await open({ model: 'corp-llm', options: { max_tier: 'opus', session_family: 'opus' } })).listed(), ofFamily)
  for (const [family, version] of Object.entries(versions)) for (const project of [{ env: { [`ANTHROPIC_DEFAULT_${family.toUpperCase()}_MODEL`]: 'corp-llm' } }, { modelOverrides: { [`claude-${family}-${version}`]: 'corp-llm' } }]) {
    const { rule, sent } = await at(project)
    assert.match(rule, /\n\n## Which model\n/)
    assert.doesNotMatch(rule, ofFamily, JSON.stringify(project))
    // Where it takes Opus itself away, the next one under max_tier stands in, as in any session.
    assert.deepEqual(sent, family === 'opus' ? ['sonnet', 'sonnet', 'sonnet', 'sonnet'] : usual.sent, JSON.stringify(project))
  }
})

test('the list of a conversation that began without the plugin stays as it was sent, and the next prompt brings the rule', async () => {
  const { listed, prompt, engine } = await open()
  engine.messages.push({ role: 'user', text: 'x' }, { role: 'assistant', text: 'y' })
  assert.equal(await listed(), LIST)
  assert.match((await prompt('go on')).join('\n'), NEW_RULE)
  assert.equal(await listed(), LIST)
  assert.deepEqual(await prompt('go on'), [])
})

test('what Claude has read of the rule goes by what stands in the conversation, whatever a rewind took out of it', async () => {
  const { listed, prompt, turn, fire, engine } = await open()
  const run = (args: string) => fire('command.run', { command: 'model-router', args })
  const said = async (text: string): Promise<string> => { const notes = (await prompt(text)).join('\n'); await turn(); return notes }
  await listed()
  await turn()
  // "Summarize up to here" raises no `session.compact`, drops the list and asks for it again, with replies left (seen live on 2.1.358).
  engine.messages.splice(0, Infinity, { role: 'user', text: 'a summary' }, { role: 'assistant', text: 'y' })
  assert.equal(await listed(), LIST)
  assert.match(await said('go on'), NEW_RULE)
  assert.equal(await said('and on'), '')
  // "Summarize from here" takes out the notes that came last.
  const before = engine.messages.length
  await run('off')
  assert.match(await said('without'), NO_RULE)
  const without = engine.messages.length
  await run('on')
  assert.match(await said('with it'), NEW_RULE)
  engine.messages.splice(without)
  assert.match(await said('with it again'), NEW_RULE)
  await run('off')
  engine.messages.splice(before)
  assert.match(await said('without again'), NO_RULE)
  engine.messages.splice(before)
  await run('on')
  assert.equal(await said('as it was'), '')
})

test('a session that ended in its first turn goes on with the rule it was given', async () => {
  const first = await open()
  await first.listed()
  const { prompt, engine } = await open()
  engine.messages.push(...first.engine.messages, { role: 'assistant', text: 'y' })
  assert.deepEqual(await prompt('go on'), [])
})

test('the record says what Claude read of the rule where the conversation doesn\'t tell', async () => {
  const { listed, prompt, turn, fire, engine } = await open()
  const text = await listed()
  await turn()
  const kept = engine.messages.splice(0)
  // Claude Code tells of the newest 4096 messages alone.
  engine.messages.push(...Array.from({ length: 4096 }, (_, n) => ({ role: n % 2 ? 'assistant' : 'user', text: 'x' })))
  assert.deepEqual(await prompt('go on'), [])
  // What a tool found is no rule, be it a file with this text in it.
  engine.messages.splice(0, Infinity, ...kept, { role: 'user', content: [{ type: 'tool_result', content: [{ type: 'text', text: text.replace('how to choose', 'from now on, choose').replaceAll('haiku', 'sonnet') }] }] })
  assert.deepEqual(await prompt('go on'), [])
  // Nor is what Claude itself says, as where it quotes an older one.
  engine.messages.push({ role: 'user', text: 'What were you told?' }, { role: 'assistant', text: text.replace('how to choose', 'from now on, choose').replaceAll('haiku', 'sonnet') })
  assert.deepEqual(await prompt('go on'), [])
  // Nor does Claude Code tell of a note beside a prompt that waits for the end of a turn.
  await turn(async () => {
    await fire('command.run', { command: 'model-router', args: 'off' })
    assert.match((await prompt('a report', { kind: 'task-notification', turnId: 't' })).join('\n'), NO_RULE)
    assert.deepEqual(await prompt('another', { kind: 'task-notification', turnId: 't' }), [])
  })
})

test('under the built-in guard, which keeps a compaction from the mod, no note repeats what the new description says', async () => {
  const { described, prompt, turn, fire, engine } = await play()
  const run = (args: string) => fire('command.run', { command: 'model-router', args })
  // What the summary stands for is still told, but not of the conversation as the model gets it (seen live on 2.1.358).
  const compact = () => { for (const row of engine.messages) row.isPast = true; engine.messages.push({ role: 'user', text: 'a summary' }) }
  await described('Agent')
  await prompt('hello')
  await turn()
  engine.model = 'claude-sonnet-5-6'
  compact()
  assert.deepEqual(await prompt('go on'), [])
  await turn()
  await run('off')
  compact()
  assert.deepEqual(await prompt('without'), [])
  await turn()
  await run('on')
  assert.match((await prompt('with it')).join('\n'), NEW_RULE)

  const cut = await play()
  await cut.described('Agent')
  cut.engine.messages.push({ role: 'user', text: 'a prompt that Esc ended before an answer' })
  await cut.fire('command.run', { command: 'model-router', args: 'off' })
  assert.match((await cut.prompt('go on')).join('\n'), NO_RULE, 'the description it was sent still stands')
})

test('an agent under way keeps the list it was sent, and a new or a compacted one gets the rule with it', async () => {
  const { listed, engine } = await open()
  const [user, reply] = [{ role: 'user', text: 'x' }, { role: 'assistant', text: 'y' }]
  // Claude Code gives a new agent the list after its first reply, and leaves no reply where it compacts (seen live on 2.1.358).
  for (const [of, rows, isTold] of [['new', [user, reply, user], true], ['compacted', [user], true], ['under way', [user, reply, user, reply, user], false]] as const) {
    engine.histories.set('a1', [...rows])
    assert.equal(RULE.test(await listed('a1')), isTold, of)
  }
})

test('after a compaction the list comes with the rule again, also with replies left in the conversation', async () => {
  const { listed, prompt, turn, fire, engine } = await open()
  const compact = async () => {
    await fire('session.compact', { trigger: 'auto', messages: [] }, async () => ({ messages: [] }))
    engine.messages.splice(0, Infinity, { role: 'user', text: 'a summary' }, { role: 'assistant', text: 'y' })
  }
  await listed()
  await turn()
  await compact()
  assert.match(await listed(), RULE)
  assert.deepEqual(await prompt('go on'), [])
  assert.equal(await listed(), LIST, 'asked once more, it is the list of a conversation under way')
  await compact()
  assert.match((await prompt('no list came')).join('\n'), NEW_RULE)
})
