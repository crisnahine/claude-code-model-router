// What /model-router answers, and what the session shows of its routing.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import { host, person } from './host.ts'
import type { Desk } from '../../plugins/model-router/hooks/mod/board.ts'

const { ARGUMENTS, runCommand } = await import('../../plugins/model-router/hooks/mod/command.ts')
const { refresh, routeFacts } = await import('../../plugins/model-router/hooks/mod/status.ts')
const { begin } = await import('../../plugins/model-router/hooks/mod/live.ts')
const { bookIn } = await import('../../plugins/model-router/hooks/core/book.ts')
const { called, finished, NO_DAY } = await import('../../plugins/model-router/hooks/core/usage.ts')

const DAY = 86_400_000
const dayOf = (at: number): string => `usage:${new Date(at).toISOString().slice(0, 10)}`

function session({ options = {}, model, ...more }: { options?: Record<string, string>; model?: string } & Parameters<typeof host>[0] = {}) {
  const { $, store } = host(more)
  const did = person($, { model })
  const live = begin(options)
  live.isInteractive = true
  const desk: Desk = { routes: new Map(), calls: new Map(), seen: new Map(), gauge: () => undefined, routing: () => true, sent: {} }
  const run = async (args = ''): Promise<string> => (await runCommand($, live, desk, args)).text
  return { $, store, did, live, desk, run }
}
const settled = (): Promise<void> => new Promise(resolve => setTimeout(resolve, 60))

test('with no words it says what the routing is and what the session runs on', async () => {
  const { run, live } = session({ options: { max_tier: 'opus' } })
  assert.match(await run(), /^\*\*Routing is on\*\*\. .*, no higher than \*\*opus\*\*\.\n\nThis session runs on \*\*opus\*\* at medium effort, estimated before the first request\.\nSo far: 0 agent calls\.\n/)
  Object.assign(live, { effort: 'low', count: 4 })
  assert.match(await run('  '), /\nThis session runs on \*\*opus\*\* at low effort, below the recommended setups\.\n/)
})

test('on and off switch this session, kept with the conversation, and say whether it lasts', async () => {
  const { $, live, desk, run } = session()
  assert.deepEqual(await runCommand($, live, desk, 'OFF'), { text: 'Routing is off for this session. To keep it off, set Routing mode in /config.', isSwitched: true })
  await live.saving
  assert.equal(bookIn((await $.state.get({ key: 'book' })).value).switched, 'off')
  assert.match(await run(), /^\*\*Routing is off\*\* for this session\.\n/)
  assert.equal(await run('on'), 'Routing is on, as Routing mode in /config sets it.')
  assert.match(await run(), /^\*\*Routing is on\*\*\. /)
  assert.equal(await session({ options: { routing_mode: 'off' } }).run('on'), 'Routing is on for this session. To keep it on, set Routing mode in /config.')
})

test('check on and off write the option, and view opens the view', async () => {
  const { run, did } = session()
  assert.match(await run('check off'), /^Session check is off\./)
  assert.match(await run('Check ON'), /^Session check is on:/)
  assert.deepEqual(did.set, ['off', 'ask'])
  assert.match(await run('view'), /^The view is open\. `\/model-router view` closes it\.$/)
})

test('words it does not take get the list of those it does', async () => {
  const { run, did } = session()
  for (const words of ['help', 'check', 'check maybe', 'on now', 'policy --json']) assert.match(await run(words), /^`\/model-router` alone says how the routing stands\./, words)
  for (const word of ARGUMENTS.slice(1, -1).split(' | ')) assert.ok((await run('help')).includes(word), word)
  assert.deepEqual(did.set, [])
})

test('usage adds up the days asked for, and says when the record starts inside them', async () => {
  const { run, store } = session()
  assert.equal(await run('usage'), 'No activity recorded in the last 7 days.')
  const now = Date.now()
  const day = (agent: string) => finished(called(NO_DAY, { agent, level: 'lookup', changed: true }), agent, 'claude-haiku-5-5', 'medium')
  await store.set(dayOf(now), day('Explore'))
  await store.set(dayOf(now - 6 * DAY), day('Explore'))
  assert.match(await run('usage'), /^\*\*Agents over the last 7 days\*\*\n[^]*\| Explore \| 2 \| 2 \| claude-haiku-5-5 x2 \| - \|/)
  assert.match(await run('usage 3'), /^\*\*Agents over the last 3 days\*\*\n[^]*\| Explore \| 1 \|/)
  await store.set(dayOf(now - 9 * DAY), day('Plan'))
  assert.match(await run('usage 9'), /^\*\*Agents over the last 9 days\*\*\n/, 'the record is older than the days asked for')
  assert.match(await run('usage 30'), new RegExp(`last 30 days\\*\\* \\(the record starts ${dayOf(now - 9 * DAY).slice(6)}\\)[^]*\\| Plan \\| 1 \\|`))
  assert.match(await run('usage 0 weeks'), /last 7 days\*\*\n[^]*Ignored 0 weeks: usage takes only a number of days and --json\.$/)
  const data = JSON.parse(await run('usage --json 30'))
  assert.deepEqual([data.schema, data.days, data.agents.length], ['model-router.usage/2', 30, 2])
})

test('models shows what each last ran as, and reset clears it and names what is used again', async () => {
  const { run, store } = session()
  assert.match(await run('models reset'), /^Nothing to clear: no earlier run has shown anything about a model\.\n\nCap: /)
  await store.set('health', { haiku: { ranAs: 'claude-haiku-5-5' } })
  assert.match(await run('models'), /\| haiku \| claude-haiku-5-5 \| in use \|/)
  assert.match(await run('models reset'), /^Cleared what earlier runs showed about each model\. No model was routed around\.\n[^]*\| haiku \| - \| not used yet \|/)
  const out = { fails: 2, until: Date.now() + DAY / 2, why: 'not_found_error' }
  await store.set('health', { opus: out, 'claude-opus-5-6': out })
  assert.match(await run('models'), /\| opus \| - \| routed around until retried \(not_found_error\) \|[^]*`\/model-router models reset`/)
  assert.deepEqual(JSON.parse(await run('models reset --json')).cleared, 'Cleared what earlier runs showed about each model. opus and claude-opus-5-6 are no longer routed around.')
  assert.equal(JSON.parse(await run('models --json')).cleared, undefined)
})

test('a reset the store did not take says so', async () => {
  const { $, run, store } = session()
  await store.set('health', { haiku: { ranAs: 'claude-haiku-5-5' } })
  $.store = { ...store, set: async () => ({ isSet: false, version: 1 }) }
  assert.match(await run('models reset'), /^What earlier runs showed could not be cleared/)
})

test("models lists what a project's files asked for in vain, and the files a newer release wrote", async () => {
  const { run, store } = session({ files: { 'home/.claude/model-router.json': { schema: 99 }, 'repo/.claude/model-router.json': { schema: 1 } } })
  await store.set(dayOf(Date.now()), called(NO_DAY, { agent: 'lab:one', level: 'lookup', changed: false, held: 'weaker than the call' }))
  await store.set(dayOf(Date.now() - 8 * DAY), called(NO_DAY, { agent: 'lab:old', level: 'lookup', changed: false, held: 'weaker than the call' }))
  const { held_back: held, newer_config: newer } = JSON.parse(await run('models --json'))
  assert.deepEqual(held.map((one: any) => one.name), ['lab:one'])
  assert.deepEqual(newer, ['your model-router.json'])
  assert.match(await run('models twice'), /Ignored twice: models takes only reset and --json\.$/)
})

test('explain says what a call would run on, by its agent, model and effort', async () => {
  const { run, live } = session({ options: { max_tier: 'sonnet' } })
  assert.match(await run('explain --agent=Explore'), /^Level: \*\*standard\*\*\.[^]*\n\nClaude Code names its agents [^]* Explore isn't among those so far/)
  live.offers.set('Explore', { source: 'built-in', description: '', plugin: 'engine' })
  assert.match(await run('explain --agent=Explore'), /^Level: \*\*lookup\*\*\.\nModel: \*\*haiku\*\*, effort: medium[^]*\nModels in use: haiku, sonnet\.$/)
  const named = JSON.parse(await run('explain --model opus --effort high --json'))
  assert.deepEqual([named.schema, named.agent, named.action, named.model, named.effort], ['model-router.explain/1', 'general-purpose', 'rewrite', 'sonnet', null], 'the effort it names stands')
  assert.match(await run('explain why --model'), /Ignored why --model: explain takes only --agent, --model, --effort and --json\.$/)
})

test("the policy has the level table and what an unnamed call to each of the plugin's agents and each ruled one runs on", async () => {
  const { $, live, run } = session({ files: { 'home/.claude/model-router.json': { agents: { 'lab:one': { model: 'haiku' } } } } })
  const text = await run('policy')
  assert.equal(await routeFacts($, live), `Model Router's policy here:\n\n${text}`)
  const skill = readFileSync(join(import.meta.dirname, '../../plugins/model-router/skills/route/SKILL.md'), 'utf8')
  assert.ok(skill.includes(`under the line "Model Router's policy here"`), 'the route skill looks for that line')
  for (const agent of ['general-purpose', 'model-router:scout', 'model-router:reviewer']) assert.match(text, new RegExp(`\\| ${agent} \\| (haiku|sonnet|opus) \\|`), agent)
  assert.match(text, /\| lab:one \| haiku \|/)
})

test('the routes and an app\'s line are drawn after the hook, once for all that asked meanwhile, and a terminal gets no line', async () => {
  const { $, live, desk, did, store } = session({ options: { max_tier: 'opus' } })
  await store.set('health', { sonnet: { fails: 2, until: Date.now() + DAY / 2, why: 'not_found_error' } })
  $.session.surfaces = async () => ['desktop']
  for (let at = 0; at < 60; at++) desk.routes.set(`toolu_${at}`, { model: 'sonnet' })
  refresh($, live, desk)
  refresh($, live, desk)
  assert.deepEqual(did.lines, [])
  await settled()
  assert.deepEqual(did.lines, ['routing on'])
  const { value } = await $.state.get({ key: 'routes' })
  assert.deepEqual([value.cap, value.session, Object.keys(value.routes).length], ['opus', { model: 'opus', effort: 'medium' }, 50])
  assert.deepEqual(value.rungs, [{ name: 'haiku', work: 'finding and reading' }, { name: 'sonnet', out: 'resting after failed calls', retry: true },
    { name: 'opus', work: 'work that needs judgment' }, { name: 'fable', out: 'above your limit' }])
  assert.ok(value.routes.toolu_59 && !value.routes.toolu_9)
  desk.routing = () => false
  refresh($, live, desk)
  await settled()
  assert.deepEqual(did.lines, ['routing on', 'routing off'])
  $.session.surfaces = async () => ['terminal', 'mobile']
  refresh($, live, desk)
  await settled()
  assert.deepEqual(did.lines, ['routing on', 'routing off', undefined], 'the terminal draws its own')
  live.isInteractive = false
  $.session.surfaces = async () => ['desktop']
  refresh($, live, desk)
  await settled()
  assert.equal(did.lines.length, 3)
})

test('a change while the status is drawn draws it once more, and a failure leaves the next one to run', async () => {
  const { $, live, desk } = session()
  let reads = 0
  $.agent.list = async () => { if (++reads === 1) refresh($, live, desk); return [] }
  refresh($, live, desk)
  await settled()
  assert.equal(reads, 2)
  const model = $.session.model
  $.session.model = async () => { throw new Error('no model here') }
  refresh($, live, desk)
  await settled()
  $.session.model = model
  const before = reads
  refresh($, live, desk)
  await settled()
  assert.equal(reads, before + 1)
})
