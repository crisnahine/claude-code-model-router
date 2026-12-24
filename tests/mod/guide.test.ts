// What the mod notes of the rule Claude reads, where Claude Code's own answer about the conversation is late, missing or tells of no reply yet.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import { play } from './play.ts'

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

test('a rule noted while the conversation was being read stands', async () => {
  const { described, prompt, engine, fire } = await play()
  let read = (_: unknown): void => {}
  Object.assign(engine, { messages: new Promise(done => { read = done }) })
  const asked = described('Agent')
  await new Promise(done => { setTimeout(done, 20) })
  await fire('session.compact', { trigger: 'manual', messages: [] }, async () => ({ messages: [] }))
  read([{ role: 'assistant', text: 'y' }])
  await asked
  assert.deepEqual(await prompt('go on'), [], 'the compaction brought the description as it is')
})
