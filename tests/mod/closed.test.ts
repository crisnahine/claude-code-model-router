// What max_tier holds of an agent beyond its own requests, and what is told of the rest.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { moment } from './host.ts'
import { play } from './play.ts'

const [FABLE, OPUS, SONNET, HAIKU] = ['claude-fable-5-2', 'claude-opus-5-6', 'claude-sonnet-5-6', 'claude-haiku-5-5']
const NAME = 'CLAUDE_CODE_WEB_SEARCH_MODEL'
const PROJECT = { files: { 'repo/.claude/settings.json': { env: { [NAME]: FABLE } } }, env: { [NAME]: FABLE } }
type Session = Awaited<ReturnType<typeof play>>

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
})
