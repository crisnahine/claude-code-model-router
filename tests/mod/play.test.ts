import assert from 'node:assert/strict'
import { test } from 'node:test'
import { play } from './play.ts'

type Dict = Record<string, any>

/** A session with a mod that notes each event with its fields, and beside it the session's ID and what of `$.state` stands at that moment. */
async function noted(): Promise<{ s: Awaited<ReturnType<typeof play>>; hears: (does: () => unknown) => Promise<unknown[]> }> {
  const heard: unknown[] = []
  const now = async ($: Dict, what: string) => heard.push([what, await $.session.id(), (await $.state.get({ plugin: 'mine', key: 'lasting' })).value, (await $.state.get({ plugin: 'mine', key: 'plain' })).value])
  const mod = (on: any) => {
    for (const event of ['session.start', 'session.end', 'session.load', 'classic.PostModelSwitch']) on(event, async ($: Dict, e: Dict, next: (e: Dict) => unknown) => {
      heard.push([event, e])
      await now($, 'before')
      const done = await next(e)
      await now($, 'after')
      return done
    })
  }
  const s = await play({ mod, isInteractive: true })
  await s.state.set('mine.lasting', 1, { lasts: 'transcript' })
  await s.state.set('mine.plain', 1)
  await s.state.set('engine.mode', 'plan')
  s.engine.messages.push({ role: 'user', text: 'x', toolUses: [] })
  s.engine.turns = 1
  return { s, hears: async does => { heard.length = 0; await does(); return [...heard] } }
}
const START = { cwd: '/repo', surface: 'terminal', isInteractive: true }
const ends = (id: string, reason: string) => ['session.end', { reason, sessionId: id, resume: { id } }]

test('a clear, a resume and a branch in this fake end the old conversation under its own ID and state, and no session.start follows', async () => {
  const { s, hears } = await noted()
  s.engine.agents.push({ id: 'a1', taskStatus: 'running', usage: { input: 5 }, cost: { usd: 1 } })
  assert.deepEqual(await hears(s.clear), [['session.load', { messages: [] }], ['before', 's1', 1, 1], ends('s1', 'clear'), ['before', 's1', 1, 1], ['after', 's1', 1, 1], ['after', 's1+', undefined, undefined]])
  assert.deepEqual([s.engine.messages, s.engine.turns, [...s.state.held.keys()]], [[], 0, ['engine.mode']])
  assert.deepEqual(s.engine.agents, [{ id: 'a1', taskStatus: 'running', usage: undefined, cost: { usd: 0 } }], 'an agent goes on')
  const switched = { hook_event_name: 'PostModelSwitch', source: 'resume', requested_model: 'claude-sonnet-5-6', from_model: 'claude-opus-5-6', to_model: 'claude-sonnet-5-6' }
  assert.deepEqual(await hears(() => s.resume('s1', { on: 'claude-sonnet-5-6' })), [['session.load', { id: 's1' }], ['before', 's1+', undefined, undefined], ends('s1+', 'resume'), ['before', 's1+', undefined, undefined], ['after', 's1+', undefined, undefined],
    ['classic.PostModelSwitch', switched], ['before', 's1', 1, undefined], ['after', 's1', 1, undefined], ['after', 's1', 1, undefined]])
  assert.deepEqual([s.engine.messages.length, s.engine.turns, s.engine.model], [1, 1, 'claude-sonnet-5-6'])
  await s.state.set('mine.plain', 1)
  assert.deepEqual(await hears(s.branch), [['session.load', { messages: [...s.engine.messages] }], ['before', 's1', 1, 1], ends('s1', 'resume'), ['before', 's1', 1, 1], ['after', 's1', 1, 1], ['after', 's1++', 1, undefined]])
  assert.deepEqual([s.engine.messages.length, s.engine.turns], [1, 1])
})

test('a rewind in this fake ends nothing and takes back what a write said lasts, and a reload brings a session.start and keeps all', async () => {
  const { s, hears } = await noted()
  assert.deepEqual(await hears(() => s.rewind()), [['session.load', { id: 's1', messages: [] }], ['before', 's1', 1, 1], ['after', 's1', undefined, 1]])
  await s.state.set('mine.lasting', 2, { lasts: 'transcript' })
  assert.deepEqual(await hears(() => s.reload()), [['session.start', { ...START, cwd: `${s.top}/repo` }], ['before', 's1', 2, 1], ['after', 's1', 2, 1]])
})

test('a hook of session.end that fails in this fake is told of, and what is cut below it stops no clear', async () => {
  const { s } = await noted()
  await s.clear(() => { throw new Error('cut') })
  assert.equal(s.engine.id, 's1+')
  const failing = await play({ mod: (on: any) => on('session.end', async () => { throw new Error('the mod failed') }) })
  await assert.rejects(failing.clear(), /the mod failed/)
})
