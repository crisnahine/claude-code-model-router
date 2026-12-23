// What a session shows and counts after the person changed something in it: the effort, the model, the conversation or the plugin itself.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import { play } from './play.ts'

/** What `/model-router` says the session runs at, and whether that is estimated. */
const says = async ({ fire }: Awaited<ReturnType<typeof play>>): Promise<string> => {
  const { text } = await fire('command.run', { command: 'model-router', args: '' })
  return `${/ at (\w+) effort/.exec(text)?.[1]}${text.includes('estimated until the next request') ? ', estimated' : ''}`
}

test('in an app an effort that /effort set holds until /effort names another', async () => {
  const session = await play({ isInteractive: true })
  const { fire, step, engine } = session
  const effort = (args: string) => fire('command.run', { command: 'effort', args })
  await effort('max')
  await step({ effort: 'max' })
  assert.equal(await says(session), 'max')
  for (const change of [() => effort(''), () => effort('nonsense'), () => { engine.model = 'claude-sonnet-5-6'; return fire('classic.PostModelSwitch', {}) }, () => fire('session.end', { reason: 'clear' })]) {
    await change()
    assert.equal(await says(session), 'max, estimated', change.toString())
    await step({ effort: 'max' })
  }
  await effort('auto')
  assert.equal(await says(session), 'medium, estimated')
})

/** An agent at work: what Claude Code lists of it after each answer, and its last answer. */
async function atWork(session: Awaited<ReturnType<typeof play>>, body: (used: (tokens: number) => void) => Promise<void>): Promise<void> {
  const { $, agent, engine, step, book } = session
  $.agent.list = async () => structuredClone(engine.agents)
  await agent({ model: 'haiku' }, { background: true, work: async (id: string) => {
    const row = engine.agents.find(one => one.id === id)!
    const used = (tokens: number): void => { Object.assign(row, { usage: [{ model: 'haiku', input_tokens: tokens, output_tokens: 0, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }], cost: { usd: tokens / 1e6 }, lastRequest: { model: 'haiku' } }) }
    used(40)
    await step({ agentId: id, model: 'haiku' })
    await body(used)
  } })
  await book()
}

test('an agent whose last answer comes as the session closes counts once', async () => {
  const session = await play()
  await atWork(session, async () => {
    session.$.agent.list = async () => []
    await session.fire('session.end', { reason: 'other', sessionId: 's1', resume: {} })
  })
  const { tokens, runs } = await session.day()
  assert.deepEqual([tokens, runs], [{ haiku: 40 }, { haiku: 1 }])
})

test('an agent on its first run as the plugin is turned off and on again counts once', async () => {
  const session = await play()
  const { load, fire, engine, day } = session
  await atWork(session, async used => {
    await fire('session.end', { reason: 'unload', sessionId: 's1', resume: {} })
    load()
    await fire('session.start', { cwd: '/', surface: null, isInteractive: false })
    used(100)
    const { id } = engine.agents[0]!
    await fire('turn.complete', { agentId: id, turnId: id, reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  })
  const { tokens, runs } = await day()
  assert.deepEqual([tokens, runs], [{ haiku: 110 }, { haiku: 1 }])
})

test('in a terminal the effort the logo shows anew counts from the moment it is drawn', async () => {
  const session = await play({ isInteractive: true })
  const logo = (model: string) => session.fire('ui.render', { component: 'Welcome', props: { model, agent: null, isLive: true } })
  await session.step({ effort: 'medium' })
  await logo('Opus 5.6 with high effort')
  assert.equal(await says(session), 'high, estimated')
  await session.step({ effort: 'high' })
  assert.equal(await says(session), 'high')
  await logo('Opus 5.6')
  assert.equal(await says(session), 'medium, estimated')
})

test('what an agent changes in a copy of another repository is no work on this project', async () => {
  for (const isOther of [true, false]) {
    const { $, agent, turn, tool, write, isolate, top } = await play()
    const { detect } = $.vcs
    const asked = await turn(async () => {
      await agent({}, { work: async (id: string) => {
        const { path } = isolate(id, 'copies/one')
        if (isOther) $.vcs.detect = async (how: { path: string }) => (how.path === path ? { vcs: 'git', root: path, mainRoot: `${top}/other` } : detect(how))
        await tool('Write', { file_path: `${path}/a.py` }, { agentId: id, run: async () => write('copies/one/a.py', '1') })
      } })
    })
    assert.equal(asked.some(line => line.includes('no check has passed on it since')), !isOther, String(isOther))
  }
})
