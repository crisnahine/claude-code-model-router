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
  assert.match(await listed(), RULE)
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
  assert.equal(await listed('a1'), LIST, 'nor does an agent that starts now read any')
  await run('on')
  assert.match((await prompt('and now')).join('\n'), NEW_RULE)
})

test('the list of a conversation that began without the plugin stays as it was sent, and the next prompt brings the rule', async () => {
  const { listed, prompt, engine } = await open()
  engine.messages.push({ role: 'user', text: 'x' }, { role: 'assistant', text: 'y' })
  assert.equal(await listed(), LIST)
  assert.match((await prompt('go on')).join('\n'), NEW_RULE)
  assert.equal(await listed(), LIST)
  assert.deepEqual(await prompt('go on'), [])
})

test('after a compaction the list comes with the rule again, also with replies left in the conversation', async () => {
  const { listed, prompt, turn, fire, engine } = await open()
  const compact = () => fire('session.compact', { trigger: 'auto', messages: [] }, async () => ({ messages: [] }))
  await listed()
  await turn()
  engine.messages.push({ role: 'user', text: 'x' }, { role: 'assistant', text: 'y' })
  await compact()
  assert.match(await listed(), RULE)
  assert.deepEqual(await prompt('go on'), [])
  assert.equal(await listed(), LIST, 'asked once more, it is the list of a conversation under way')
  await compact()
  assert.match((await prompt('no list came')).join('\n'), NEW_RULE)
})
