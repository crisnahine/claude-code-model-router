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

type Played = Awaited<ReturnType<typeof play>>
test('the fake keeps a turn\'s effort where Claude Code does: until something new is said to it, and on the newer models alone', async () => {
  /** What goes out at low and then, after `what`, asks for high twice. */
  const went = async (what: (s: Played) => unknown = () => {}, { model = 'claude-opus-5-6', first = model, reply = {}, meanwhile = () => {}, ...how }: Record<string, any> = {}): Promise<unknown[]> => {
    const s = await play({ options: { session_routing: 'off' }, model, effort: 'medium', ...how })
    await s.fire('turn.start', { text: 'go', turnId: 't' })
    const goes = async (index: number, effort: string, to: string, ...replies: Record<string, any>[]) => (await s.step({ index, effort, model: to }, {}, { replies, waits: async () => { if (!index) await meanwhile(s) } })).sent!.effort
    const at = [await goes(0, 'low', first, reply)]
    await what(s)
    return [...at, await goes(1, 'high', model), await goes(2, 'high', model)]
  }
  const [held, freed] = [['low', 'low', 'low'], ['low', 'high', 'high']]
  for (const [name, what] of Object.entries({
    'a skill with no effort': s => s.loads('tidy'), 'a skill with one': s => s.loads('tidy', { effort: 'xhigh' }), 'a message typed over the turn': s => s.prompt('and this'),
    'a Stop hook that sends Claude on': s => s.fire('classic.Stop', { hook_event_name: 'Stop', stop_hook_active: false, background_tasks: [] }, async () => ({ additionalContext: ['Check it.'] })),
  } as Record<string, (s: Played) => unknown>)) assert.deepEqual(await went(what), freed, name)
  assert.deepEqual(await went(undefined, { meanwhile: (s: Played) => s.prompt('and this') }), freed, 'a message typed while a request has no answer yet')
  assert.deepEqual(await went(s => s.step({ index: 1, effort: 'high', model: 'claude-sonnet-5' }, { answer: 'HALF', stopReason: 'refusal' })), freed, 'a stopped answer of an older model')
  assert.deepEqual(await went(s => s.step({ index: 1, effort: 'high', model: 'claude-sonnet-5' })), held, 'an answer of an older model')
  assert.deepEqual(await went(), held, 'a tool\'s result')
  assert.deepEqual(await went(s => s.loads('tidy', { context: 'fork' })), held, 'a skill that forks')
  for (const kind of ['task-notification', 'peer']) assert.deepEqual(await went(s => s.prompt('done', { kind })), held, `a ${kind} that reaches it at work`)
  assert.deepEqual(await went(s => s.prompt('and this', { drop: true })), held, 'a message that a hook drops')
  assert.deepEqual(await went(undefined, { reply: { answer: 'HALF', stopReason: 'refusal' } }), freed, 'a stopped answer')
  assert.deepEqual(await went(undefined, { reply: { answer: '', stopReason: null, usage: null } }), freed, 'no answer')
  assert.deepEqual(await went(undefined, { env: { CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS: '1' } }), freed, 'experimental betas off')
  assert.deepEqual(await went(undefined, { env: { CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS: '0' } }), held, 'experimental betas left on')
  const moved = (from: string, to: string) => ({ model: from, settings: { user: { modelOverrides: { [from]: to } } } })
  for (const [how, is] of [...['claude-fable-5-1', 'claude-fable-5-2', 'claude-opus-5-5', 'claude-sonnet-5-5', 'claude-haiku-5-5', 'claude-opus-5-6[1m]', 'us.anthropic.claude-opus-5-6-v1:0', 'opus', 'opus[1m]', 'claude-mythos-5-2'].map(model => [{ model }, held] as const),
    ...['claude-fable-5', 'claude-opus-5', 'claude-opus-4-8', 'claude-sonnet-5', 'my-model', 'claude-mythos-5-1'].map(model => [{ model }, freed] as const),
    // Claude Code goes by the name before modelOverrides turns it into another.
    [moved('claude-opus-5-6', 'claude-opus-5'), held], [moved('claude-opus-5', 'claude-opus-5-6'), freed], [moved('claude-opus-5', 'my-model'), freed],
    ...([['claude-opus-5', freed], ['claude-opus-5-5', held], ['my-model', freed]] as const).map(([to, is]) => [{ model: 'opus', env: { ANTHROPIC_DEFAULT_OPUS_MODEL: to } }, is] as const),
    [{ first: 'claude-opus-5' }, freed], [{ first: 'claude-sonnet-5-6' }, held]] as const) assert.deepEqual(await went(undefined, how), is, JSON.stringify(how))
})
