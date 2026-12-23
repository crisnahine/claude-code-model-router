// What /model-router answers, and what the session shows of its routing.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { register } from './load.ts'
import { host, person, watched } from './host.ts'
import { play } from './play.ts'
import type { Desk } from '../../plugins/model-router/hooks/mod/board.ts'

const { ARGUMENTS, runCommand } = await import('../../plugins/model-router/hooks/mod/command.ts')
const { refresh } = await import('../../plugins/model-router/hooks/mod/status.ts')
const { beforePrompt } = await import('../../plugins/model-router/hooks/mod/turns.ts')
const { begin } = await import('../../plugins/model-router/hooks/mod/live.ts')
const { count, dayOf: dateOf } = await import('../../plugins/model-router/hooks/mod/storage.ts')
const { bookIn } = await import('../../plugins/model-router/hooks/core/book.ts')
const { called, finished, NO_DAY } = await import('../../plugins/model-router/hooks/core/usage.ts')

const DAY = 86_400_000
const dayOf = (at: number): string => `usage:${dateOf(at)}`

function session({ options = {}, model, ...more }: { options?: Record<string, string>; model?: string } & Parameters<typeof host>[0] = {}) {
  const { $: world, store } = host(more)
  const did = person(world, { model })
  const { $, rest } = watched(world)
  const live = begin(options)
  live.isInteractive = true
  const desk: Desk = { routes: new Map(), calls: new Map(), seen: new Map(), past: [], routing: () => true, asked: () => undefined, sent: {} }
  const run = async (args = ''): Promise<string> => (await runCommand($, live, desk, args)).text
  return { $, rest, store, did, live, desk, run }
}

test('with no words it says what the routing is and what the session runs on', async () => {
  const { run, live } = session({ options: { max_tier: 'opus' } })
  assert.match(await run(), /^\*\*Routing is on\*\*\. .*, no higher than \*\*opus\*\*\.\n\nThis session runs on \*\*opus\*\* at medium effort, estimated until the next request\.\nSo far: 0 calls routed\.\n/)
  Object.assign(live, { effort: 'low', isShown: true })
  assert.match(await run('  '), /\nThis session runs on \*\*opus\*\* at low effort, below the recommended setups \(Opus or Fable at medium effort or higher, Sonnet at high or higher\)\.\n/)
})

test('a gateway\'s own name for the session\'s model is said as it is, with the effort once a request showed it', async () => {
  const { run, live } = session({ model: 'my-gateway-model' })
  assert.match(await run(), /\n\nThis session runs on \*\*my-gateway-model\*\*, estimated until the next request\.\n/)
  Object.assign(live, { effort: 'high', isShown: true })
  assert.match(await run(), /\n\nThis session runs on \*\*my-gateway-model\*\* at high effort\.\n/)
})

test('an effort or a model the person changes shows at once, in the answer and in the pane', async () => {
  const s = await play({ isInteractive: true, settings: { user: { modelSettings: { 'claude-sonnet-5-6': { effortLevel: 'low' } } } } })
  const says = async (): Promise<unknown[]> => {
    const { text } = await s.fire('command.run', { command: 'model-router', args: '' })
    const [, effort] = / at (\w+) effort/.exec(text)!
    await s.rest()
    assert.equal((await s.state.get('model-router.routes') as any).session.effort, effort, 'what the pane shows')
    return [effort, text.includes('estimated until the next request')]
  }
  const logo = (model: string): Promise<unknown> => s.fire('ui.render', { component: 'Welcome', props: { model, agent: null, isLive: true } })
  assert.deepEqual(await says(), ['medium', true])
  await s.step({ effort: 'medium' })
  assert.deepEqual(await says(), ['medium', false])
  // An app draws no logo, so what the person typed is all there is.
  await s.fire('command.run', { command: 'effort', args: ' Max ' })
  assert.deepEqual(await says(), ['max', true])
  await s.step({ effort: 'max' })
  assert.deepEqual(await says(), ['max', false])
  await s.fire('command.run', { command: 'effort', args: 'auto' })
  assert.deepEqual(await says(), ['medium', true])
  // Its own control for the effort changes the settings of this session, which Claude Code then reads again.
  const reread = (flag: object) => s.fire('settings.read', { layers: [{ source: 'user', settings: {} }, { source: 'flag', settings: flag }] })
  await reread({ effortLevel: 'xhigh' })
  assert.deepEqual(await says(), ['xhigh', true])
  await s.step({ effort: 'xhigh' })
  await reread({ effortLevel: 'xhigh', theme: 'dark' })
  assert.deepEqual(await says(), ['xhigh', false], 'another setting changed')
  await s.fire('settings.read', { layers: [{ source: 'user', settings: {} }] }, undefined, { by: 'model-router' })
  assert.deepEqual(await says(), ['xhigh', false], "a mod's own read has no layer of the session's")
  await reread({})
  assert.deepEqual(await says(), ['medium', true])
  // A terminal draws it anew with each change, also with one made on the slider.
  await logo('Opus 5.6 with high effort')
  assert.deepEqual(await says(), ['high', true])
  await s.step({ effort: 'high' })
  await logo('Opus 5.6 with high effort')
  assert.deepEqual(await says(), ['high', false])
  await logo('Opus 5.6')
  s.engine.model = 'claude-sonnet-5-6'
  await s.fire('classic.PostModelSwitch', {})
  assert.deepEqual(await says(), ['low', true])
})

test('on and off switch this session, kept with the conversation, and say whether it lasts', async () => {
  const { $, live, desk, run } = session()
  assert.deepEqual(await runCommand($, live, desk, 'OFF'), { text: 'Routing is off for this session. To keep it off, set Routing mode in /config.', isSwitched: true })
  await live.saving
  assert.equal(bookIn((await $.state.get({ key: 'book' })).value).switched, 'off')
  assert.match(await run(), /^\*\*Routing is off\*\* for this session\.\n/)
  assert.equal(await run('on'), 'Routing is on, as the option Routing mode sets it.')
  assert.match(await run(), /^\*\*Routing is on\*\*\. /)
  assert.equal(await session({ options: { routing_mode: 'off' } }).run('on'), 'Routing is on for this session. To keep it on, set Routing mode in /config.')
  // An app's /config and that of `claude -p` list no plugin's options.
  $.config.list = async () => [{ key: 'theme' }]
  assert.equal(await run('off'), 'Routing is off for this session. To keep it off, run `claude` in a terminal and set Routing mode in /config there.')
  assert.match(await run(), / To turn it on for good, run `claude` in a terminal and set Routing mode in \/config there\. /)
  // The desktop app and VS Code have a place of their own for them, also where Claude Code lists them.
  for (const rows of [[], [{ key: 'model-router.routing_mode' }]]) {
    $.config.list = async () => rows
    $.session.surfaces = async () => ['desktop', 'mobile']
    assert.equal(await run('off'), "Routing is off for this session. To keep it off, open Plugins in the app's settings, choose Model Router, and set Routing mode under its own Settings.")
    $.session.surfaces = async () => ['terminal', 'desktop']
    assert.ok((await run('off')).endsWith('set Routing mode in /config' + (rows.length ? '.' : ' there.')))
  }
  $.config.list = async () => [{ key: 'theme' }]
  $.session.surfaces = async () => ['vscode']
  assert.equal(await run('off'), "Routing is off for this session. To keep it off, open /plugins, choose Configure options under ⋯ in model-router's row, and set Routing mode there.")
  assert.equal(await run('check on'), "Session check stays as it is, since it can't be changed here. To change it, open /plugins, choose Configure options under ⋯ in model-router's row, and set Session check there.")
  // At a session's first message an app hasn't said yet that it draws.
  $.session.surfaces = async () => []
  const { get } = $.env
  for (const [entrypoint, place] of [['claude-desktop', 'under its own Settings.'], ['claude-desktop-3p', 'under its own Settings.'], ['claude-vscode', 'set Routing mode there.'], ['cli', 'set Routing mode in /config there.']] as const) {
    $.env.get = async (name: string) => (name === 'CLAUDE_CODE_ENTRYPOINT' ? entrypoint : get(name))
    assert.ok((await run('off')).endsWith(place), entrypoint)
  }
  $.env.get = get
  $.session.surfaces = async () => { throw new Error('unknown') }
  assert.match(await run('off'), /^Routing is off for this session\. /, 'answered also where Claude Code can\'t say what draws the session')
})

test('a switch that could not be saved is not said to hold', async () => {
  const { $, live, run } = session()
  const { set } = $.state
  $.state.set = async () => { throw new Error('over 100,000 characters') }
  assert.equal(await run('off'), "Routing is still on, since Claude Code couldn't save the switch. Run the command again, or set Routing mode in /config.")
  assert.equal(live.book.switched, null)
  $.state.set = set
  await run('off')
  $.state.set = async () => { throw new Error('no') }
  assert.match(await run('on'), /^Routing is still off, /)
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
  const help = await run('help')
  assert.match(help, /^`\/model-router` alone says how the routing stands\./)
  for (const words of ['chekc on', 'check', 'check Maybe', 'on now', 'policy --json']) assert.equal(await run(words), `There is no \`/model-router ${words}\`.\n\n${help}`)
  for (const word of ARGUMENTS.slice(1, -1).split(' | ')) assert.ok(help.includes(word), word)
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

test("a day of the usage is the person's own, from midnight to midnight, also where the clock is set forward or back", async () => {
  const [zone, clock] = [process.env.TZ, Date.now]
  try {
    process.env.TZ = 'America/Los_Angeles'
    const { $, run } = session()
    const at = (text: string): number => new Date(text).getTime()
    await count($, at('2026-12-22T15:59'), day => finished(called(day, { agent: 'late', level: null, changed: false }), 'late', null, null))
    Date.now = () => at('2026-12-22T16:01') // past midnight in UTC
    assert.match(await run('usage 1'), /^\*\*Agents today\*\*\n[^]*\| late \| 1 \|/)
    Date.now = () => at('2026-12-23T00:01')
    assert.equal(await run('usage 1'), 'No activity recorded today.')
    assert.match(await run('usage 2'), /\| late \| 1 \|/)
    assert.deepEqual([dateOf(at('2026-03-09T00:30'), 1), dateOf(at('2026-11-01T23:30'), 1), dateOf(at('2026-03-01T12:00'), 1)], ['2026-03-08', '2026-10-31', '2026-02-28'])
  } finally {
    Date.now = clock
    if (zone === undefined) delete process.env.TZ
    else process.env.TZ = zone
  }
})

test('models shows what each last ran as, and reset clears it and names what is used again', async () => {
  const { run, store } = session()
  assert.match(await run('models reset'), /^Nothing to clear: no earlier run has shown anything about a model\.\n\nStrongest model allowed: /)
  await store.set('health', { haiku: { ranAs: 'claude-haiku-5-5' } })
  assert.match(await run('models'), /\| haiku \| claude-haiku-5-5 \| open, and has run \|/)
  assert.match(await run('models reset'), /^Cleared what earlier runs showed about each model\. No model was resting\.\n[^]*\| haiku \| - \| open, no run seen yet \|/)
  const out = { fails: 2, until: Date.now() + DAY / 2, why: 'not_found_error' }
  await store.set('health', { opus: out, 'claude-opus-5-6': out })
  assert.match(await run('models'), /\| opus \| - \| resting until it is tried again \(not_found_error\) \|[^]*`\/model-router models reset`/)
  assert.deepEqual(JSON.parse(await run('models reset --json')).cleared, 'Cleared what earlier runs showed about each model. opus and claude-opus-5-6 are no longer resting.')
  assert.equal(JSON.parse(await run('models --json')).cleared, undefined)
})

test('a reset reaches the pane at once', async () => {
  const s = await play({ isInteractive: true })
  const resting = async (): Promise<string[]> => { await s.rest(); return (await s.state.get('model-router.routes') as any).rungs.filter((rung: any) => rung.retry).map((rung: any) => rung.name) }
  await s.store.set('health', { opus: { fails: 2, until: Date.now() + DAY / 2, why: 'x' } })
  await s.turn()
  assert.deepEqual(await resting(), ['opus'])
  await s.fire('command.run', { command: 'model-router', args: 'models reset' })
  assert.deepEqual(await resting(), [])
})

test('models names an override file that is no JSON, such as one with a comma too many', async () => {
  const { run } = session({ files: { 'home/.claude/model-router.json': '{ "agents": { "scout": { "model": "opus" }, } }' } })
  assert.match(await run('models'), /Mistakes in a model-router\.json file, left out until they are corrected: your model-router\.json is not a JSON object, so none of it is used\./)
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
  live.offers.set('Plan', { source: 'built-in', description: '', plugin: 'engine' })
  assert.match(await run('explain --agent=Explore'), /^A model in this agent's own file isn't counted here: the latest request offered no agent of this name\.\n\n`Explore` runs on \*\*sonnet\*\*/, 'the first request offered the agents without it')
  live.offers.clear()
  assert.match(await run('explain --agent=Explore'), /^`Explore` runs on \*\*haiku\*\*, at the effort Claude Code sets\. The router changes the call\.[^]*\nModels in use: haiku, sonnet\.$/)
  assert.match(await run('explain --agent mine'), /^A model in this agent's own file isn't counted here: no request has gone out since this session opened or an option changed\.\n\n`mine` runs on /)
  const known = async (agent: string): Promise<boolean> => JSON.parse(await run(`explain --json --agent ${agent}`)).agent_known
  assert.deepEqual([await known('mine'), await known('model-router:scout')], [false, true])
  const named = JSON.parse(await run('explain --model opus --effort high --json'))
  assert.deepEqual([named.schema, named.agent, named.action, named.model, named.effort], ['model-router.explain/1', 'general-purpose', 'rewrite', 'sonnet', null], 'the effort it names stands')
  assert.match(await run('explain why --model'), /Ignored why --model: explain takes only --agent, --model, --effort \(low, medium, high, xhigh, max\) and --json\.$/)
  assert.match(await run('explain --effort hihg'), /^`general-purpose` runs on \*\*sonnet\*\*, at the effort Claude Code sets\.[^]*\n\nIgnored --effort hihg: /)
})

test("the policy has the level table and what an unnamed call to each of Claude Code's agents, the plugin's and each ruled one runs on", async () => {
  const { $, live, run } = session({ files: { 'home/.claude/model-router.json': { agents: { 'lab:one': { model: 'haiku' } } } } })
  const text = await run('policy')
  const { said } = await beforePrompt($, live, { text: '/model-router:route', origin: { kind: 'composer' }, command: { name: 'model-router:route' } } as any)
  assert.deepEqual(said, [`Model Router's policy here:\n\n${text}`])
  const skill = readFileSync(join(import.meta.dirname, '../../plugins/model-router/skills/route/SKILL.md'), 'utf8')
  assert.ok(skill.includes(`under the line "Model Router's policy here"`), 'the route skill looks for that line')
  for (const [agent, model] of [['general-purpose', 'opus'], ['Explore', 'haiku'], ['model-router:scout', 'haiku'], ['model-router:reviewer', 'opus']] as const) assert.match(text, new RegExp(`\\| ${agent} \\| ${model} \\|`), agent)
  assert.match(text, /\| lab:one \| haiku \|/)
})

test('the routes and an app\'s line are drawn after the hook, once for all that asked meanwhile, and a terminal gets no line', async () => {
  const { $, rest, live, desk, did, store } = session({ options: { max_tier: 'opus' } })
  await store.set('health', { sonnet: { fails: 2, until: Date.now() + DAY / 2, why: 'not_found_error' } })
  $.session.surfaces = async () => ['desktop']
  for (let at = 0; at < 60; at++) desk.routes.set(`toolu_${at}`, { model: 'sonnet' })
  refresh($, live, desk)
  refresh($, live, desk)
  assert.deepEqual(did.lines, [])
  await rest()
  assert.deepEqual(did.lines, ['routing on'])
  const { value } = await $.state.get({ key: 'routes' })
  assert.deepEqual([value.cap, value.session, Object.keys(value.routes).length], ['opus', { model: 'opus', effort: 'medium' }, 50])
  assert.deepEqual(value.rungs, [{ name: 'haiku', work: 'finding, listing, running checks' }, { name: 'sonnet', out: 'resting after failed calls', retry: true },
    { name: 'opus', work: 'design, review, research' }, { name: 'fable', out: 'above your limit' }])
  assert.ok(value.routes.toolu_59 && !value.routes.toolu_9)
  desk.routing = () => false
  refresh($, live, desk)
  await rest()
  assert.deepEqual(did.lines, ['routing on', 'routing off'])
  $.session.surfaces = async () => ['terminal', 'mobile']
  refresh($, live, desk)
  await rest()
  assert.deepEqual(did.lines, ['routing on', 'routing off', undefined], 'the terminal draws its own')
  live.isInteractive = false
  $.session.surfaces = async () => ['desktop']
  refresh($, live, desk)
  await rest()
  assert.equal(did.lines.length, 3)
})

test('the first draw in a terminal clears the line that the version before an update left, and later ones leave it alone', async () => {
  const { $, rest, live, desk, did } = session()
  $.session.surfaces = async () => ['terminal']
  for (let draws = 0; draws < 2; draws++) {
    refresh($, live, desk)
    await rest()
  }
  assert.deepEqual(did.lines, [undefined])
})

test('a change while the status is drawn draws it once more, and a failure leaves the next one to run', async () => {
  const { $, rest, live, desk } = session()
  let reads = 0
  $.agent.list = async () => { if (++reads === 1) refresh($, live, desk); return [] }
  refresh($, live, desk)
  await rest()
  assert.equal(reads, 2)
  const model = $.session.model
  $.session.model = async () => { throw new Error('no model here') }
  refresh($, live, desk)
  await rest()
  $.session.model = model
  const before = reads
  refresh($, live, desk)
  await rest()
  assert.equal(reads, before + 1)
})

test("models names a project's file that a newer release wrote", async () => {
  const { run } = session({ files: { 'repo/.claude/model-router.json': { schema: 99 } } })
  assert.deepEqual(JSON.parse(await run('models --json')).newer_config, ["the project's model-router.json"])
})

test('one hook hears /model-router and /effort and lists both names, so Claude Code shows every command with the words typed after it', () => {
  const heard: unknown[] = []
  const on = (event: string, ...rest: unknown[]) => {
    if (event === 'command.run' || event.includes('*')) heard.push(rest.length > 1 ? rest[0] : 'every command')
    return { catch: () => {} }
  }
  register(on as any, {} as any)
  assert.deepEqual(heard, [{ command: ['model-router', 'effort'] }])
})
