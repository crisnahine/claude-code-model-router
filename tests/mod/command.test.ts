// What /model-router answers, and what the session shows of its routing.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { register } from './load.ts'
import { host, person, watched } from './host.ts'
import { play, USUAL } from './play.ts'
import type { Desk } from '../../plugins/model-router/hooks/mod/board.ts'

const { ARGUMENTS, runCommand } = await import('../../plugins/model-router/hooks/mod/command.ts')
const { refresh } = await import('../../plugins/model-router/hooks/mod/status.ts')
const { beforePrompt } = await import('../../plugins/model-router/hooks/mod/turns.ts')
const { begin } = await import('../../plugins/model-router/hooks/mod/live.ts')
const { count, dayOf: dateOf } = await import('../../plugins/model-router/hooks/mod/storage.ts')
const { bookIn } = await import('../../plugins/model-router/hooks/core/book.ts')
const { called, finished, NO_DAY } = await import('../../plugins/model-router/hooks/core/usage.ts')

const DAY = 86_400_000
const dayOf = (at: number, back = 0): string => `usage:${dateOf(at, back)}`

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
  const { run, live } = session({ options: { max_tier: 'opus', session_routing: 'off' } })
  assert.match(await run(), /^\*\*Routing is on\*\*\. .*, no higher than \*\*opus\*\*\.\n\nThis session runs on \*\*opus\*\* at medium effort, estimated until the next request\.\nSo far: no agent call went through the router in this conversation\.\n/)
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

test("the drawings are told that Claude Code's own setting asks for less motion, by the highest file that has it", async () => {
  const still = async (settings: Record<string, unknown>): Promise<unknown> => {
    const s = await play({ isInteractive: true, settings })
    await s.fire('command.run', { command: 'model-router', args: '' })
    await s.rest()
    return (await s.state.get('model-router.routes') as any).still
  }
  const [less, more] = [{ prefersReducedMotion: true }, { prefersReducedMotion: false }]
  assert.deepEqual([await still({}), await still({ user: less }), await still({ user: less, local: more }), await still({ user: more, policy: less }), await still({ user: { prefersReducedMotion: 'yes' } })],
    [undefined, true, undefined, true, undefined])
})

test('a setting for less motion that changes while the session is open reaches the pane without a prompt', async () => {
  const user: Record<string, unknown> = {}
  const s = await play({ isInteractive: true, settings: { user } })
  await s.fire('command.run', { command: 'model-router', args: '' })
  await s.rest()
  const told: unknown[] = []
  for (const value of [true, false]) {
    user.prefersReducedMotion = value
    await s.fire('classic.ConfigChange', { hook_event_name: 'ConfigChange', source: 'user_settings' }, async () => ({}))
    await s.rest()
    told.push((await s.state.get('model-router.routes') as any).still)
  }
  assert.deepEqual(told, [true, undefined])
})

test('a session opened again in an app names no effort in the pane until a request or the person shows it, since the app tells of none', async () => {
  const ANSWERED = [{ role: 'user', text: 'hello' }, { role: 'assistant', text: 'ok', toolUses: [] }]
  for (const [surface, rows, before] of [['desktop', ANSWERED, undefined], ['vscode', ANSWERED, undefined], ['terminal', ANSWERED, 'medium'], ['desktop', [], 'medium'], ['vscode', ANSWERED.slice(0, 1), 'medium']] as const) {
    const s = await play({ isInteractive: true })
    s.engine.messages.push(...rows)
    s.$.session.surfaces = async () => [surface]
    const shows = async (): Promise<unknown> => {
      await s.fire('command.run', { command: 'model-router', args: '' })
      await s.fire('session.attach', { surface })
      await s.rest()
      const { model, effort } = (await s.state.get('model-router.routes') as any).session
      assert.equal(model, 'opus')
      return effort ?? undefined
    }
    assert.equal(await shows(), before, `${surface}, ${rows.length}`)
    await s.step({ effort: 'high' })
    assert.equal(await shows(), 'high')
    await s.fire('command.run', { command: 'effort', args: 'low' })
    assert.equal(await shows(), 'low')
  }
})

test('in the desktop app, which tells the mod of no typed /model, the open pane names the new one within two seconds and is drawn for nothing else', async () => {
  const s = await play({ effort: 'high', settings: { user: { modelSettings: { 'claude-sonnet-5-6': { effortLevel: 'low' } } } } })
  await s.fire('session.attach', { surface: 'desktop' })
  await s.turn()
  await s.rest()
  const { clock, session, ui, agent } = s.$
  const [{ after }, { model }, { list }] = [clock, session, agent]
  const beats: (() => void)[] = []
  let drawn = 0
  clock.after = (ms: number, run: () => void) => {
    if (ms !== 2000) return after(ms, run)
    beats.push(run)
    return { cancel: () => { beats.splice(beats.indexOf(run), 1) } }
  }
  agent.list = async () => { drawn++; return list() }
  ui.panes = async () => [{ id: 'model-router' }]
  ui.resolve = () => Object.fromEntries(['Box', 'Text', 'Button', 'Client', 'Svg'].map(type => [type, (props: object) => ({ type, props })]))
  const draw = (surface: string): Promise<unknown> => s.fire('ui.render', { component: 'Pane', requestId: 'model-router', surface, props: { placement: 'dock', bodyColumns: 80, scroll: { offset: 0, bodyRows: 40 }, view: {} } })
  const beat = async (): Promise<unknown[]> => {
    for (const run of beats.splice(0)) run()
    await s.rest()
    const { session: { model, effort } } = await s.state.get('model-router.routes') as any
    return [`${model} at ${effort}`, drawn, beats.length]
  }
  for (const surface of ['terminal', 'vscode', 'mobile']) await draw(surface)
  assert.deepEqual(await beat(), ['opus at high', 0, 0], 'the others tell of it')
  await draw('desktop')
  await draw('desktop')
  assert.deepEqual([beats.length, await beat(), await beat()], [1, ['opus at high', 0, 1], ['opus at high', 0, 1]])
  s.engine.model = 'claude-sonnet-5-6'
  assert.deepEqual([await beat(), await beat()], [['sonnet at low', 1, 1], ['sonnet at low', 1, 1]])
  session.model = async () => { throw new Error('no model') }
  assert.deepEqual(await beat(), ['sonnet at low', 1, 1])
  session.model = model
  s.engine.model = 'claude-opus-5-6'
  ui.panes = async () => []
  assert.deepEqual(await beat(), ['sonnet at low', 1, 0], 'nobody sees it')
  // The app shows a pane that it knows from its own memory and asks for no drawing, as where the command opens it again or the mod loads anew.
  const opens = async (...surfaces: string[]): Promise<number> => {
    session.surfaces = async () => surfaces
    ui.panes = async () => []
    ui.open = async () => { ui.panes = async () => [{ id: 'model-router', isPlaced: true }]; return { isPlaced: true } }
    await s.fire('command.run', { command: 'model-router', args: 'view' })
    await s.rest()
    return beats.length
  }
  assert.deepEqual([await opens('terminal'), await opens('vscode'), await opens('desktop')], [0, 0, 1])
  s.engine.model = 'claude-sonnet-5-6'
  assert.deepEqual((await beat())[0], 'sonnet at low')
  beats.splice(0)
  const anew = await play()
  Object.assign(anew.$.session, { surfaces: async () => ['desktop'] })
  const { after: later } = anew.$.clock
  anew.$.clock.after = (ms: number, run: () => void) => (ms === 2000 ? { cancel: () => { beats.splice(beats.indexOf(run), 1) }, at: beats.push(run) } : later(ms, run))
  await anew.fire('session.attach', { surface: 'desktop' })
  await anew.rest()
  assert.equal(beats.length, 1)
})

test('explain and the policy go by the effort the next agent takes over, and not by the last request once another was set', async () => {
  const s = await play({ effort: 'xhigh' })
  const run = async (args: string): Promise<string> => (await s.fire('command.run', { command: 'model-router', args })).text
  const says = async (): Promise<unknown[]> => {
    const { effort, reason } = JSON.parse(await run('explain --json'))
    const [, shown] = / at (\w+) effort/.exec(await run(''))!
    return [effort, /not at the session's (\w+)|runs at (\w+ at most)/.exec(reason)?.slice(1).find(Boolean) ?? null, /\n\| general-purpose \| opus \| ([^|]*) \|/.exec(await run('policy'))![1], shown]
  }
  const sets = async (args: string): Promise<void> => { await s.fire('command.run', { command: 'effort', args }); s.engine.effort = args }
  const next = async (): Promise<unknown> => { let ran; await s.turn(async () => { ran = (await s.agent({})).steps[0]!.effort }); return ran }
  const asSet = 'left to Claude Code'
  assert.equal(await next(), 'high')
  assert.deepEqual(await says(), ['high', 'xhigh', 'high', 'xhigh'])
  await sets('medium')
  assert.deepEqual([await says(), await next()], [[null, null, asSet, 'medium'], 'medium'])
  await sets('max')
  assert.deepEqual([await says(), await next()], [['high', 'max', 'high', 'max'], 'high'])
  // The turn of a skill leaves the session's own effort as it was.
  const skilled = async (own: string, during = async () => {}): Promise<void> => {
    await s.loads('deep', { effort: 'max' })
    s.engine.effort = 'max'
    await s.turn(during, { text: s.typed('deep') })
    s.engine.effort = own
  }
  await s.fire('command.run', { command: 'effort', args: 'auto' })
  s.engine.effort = 'low' // as a flag sets it, which nothing here sees
  await next()
  await skilled('low')
  assert.deepEqual([await says(), await next()], [[null, null, asSet, 'low'], 'low'])
  await skilled('xhigh', async () => { await s.fire('command.run', { command: 'effort', args: 'xhigh' }); await s.step({ effort: 'max' }) })
  assert.deepEqual([await says(), await next()], [['high', 'xhigh', 'high', 'xhigh'], 'high'], 'unless another was set in it')
  // One of Claude Code's own that tells nothing, or a settings file that somebody edited: which of the two isn't known.
  s.engine.effort = 'xhigh'
  await s.fire('command.run', { command: 'effort', args: 'auto' })
  await next()
  s.engine.effort = 'max'
  await s.turn()
  assert.deepEqual((await says()).slice(0, 3), [null, 'high at most', asSet])
  assert.deepEqual([await next(), (await says()).slice(0, 2)], ['high', ['high', 'max']])
  // A terminal's logo names the effort anew, also one that the slider of /effort set.
  const terminal = await play({ effort: 'medium', isInteractive: true })
  const logo = (effort: string) => terminal.fire('ui.render', { component: 'Welcome', props: { model: `Opus 5.6 with ${effort} effort`, agent: null, isLive: true } })
  const reason = async (): Promise<string> => JSON.parse((await terminal.fire('command.run', { command: 'model-router', args: 'explain --json' })).text).reason
  await terminal.turn()
  await terminal.fire('command.run', { command: 'effort', args: 'max' })
  assert.match(await reason(), /not at the session's max/)
  await logo('low')
  assert.doesNotMatch(await reason(), /effort/)
  await terminal.step({ effort: 'low' })
  await terminal.loads('deep', { effort: 'max' })
  await terminal.turn(async () => { await logo('xhigh'); await terminal.step({ effort: 'max' }) }, { text: terminal.typed('deep') })
  assert.match(await reason(), /not at the session's xhigh/)
  // A level that a flag may stand over tells nothing for sure, and neither does one for an older version, which may not have it.
  const fresh = await play({ settings: { user: { modelSettings: { opus: { effortLevel: 'low' } } } } })
  assert.match((await fresh.fire('command.run', { command: 'model-router', args: 'explain' })).text, /; where nobody chose its effort, it runs at high at most, /)
  const older = await play({ model: 'claude-opus-4-8', effort: 'medium', isInteractive: true })
  await older.turn()
  await older.fire('command.run', { command: 'effort', args: 'xhigh' })
  assert.match((await older.fire('command.run', { command: 'model-router', args: 'explain' })).text, /; where nobody chose its effort, it runs at high at most, /)
})

test('on and off switch this session, kept with the conversation, and say whether it lasts', async () => {
  const { $, live, desk, run } = session()
  assert.deepEqual(await runCommand($, live, desk, 'OFF'), { text: 'Routing is off for this conversation, until `/clear`. To keep it off, set `routing_mode` to `off` in /config.', isSwitched: true })
  await live.saving
  assert.equal(bookIn((await $.state.get({ key: 'book' })).value).switched, 'off')
  assert.match(await run(), /^\*\*Routing is off\*\* for this conversation\.\n/)
  assert.equal(await run('on'), 'Routing is on, as the option `routing_mode` says.')
  assert.match(await run(), /^\*\*Routing is on\*\*\. /)
  assert.equal(await session({ options: { routing_mode: 'off' } }).run('on'), 'Routing is on for this conversation, until `/clear`. To keep it on, set `routing_mode` to `auto` in /config.')
  // An app's /config and that of `claude -p` list no plugin's options.
  $.config.list = async () => [{ key: 'theme' }]
  assert.equal(await run('off'), 'Routing is off for this conversation, until `/clear`. To keep it off, run `claude` in a terminal and set `routing_mode` to `off` in /config there.')
  assert.doesNotMatch(await run(), /for good/, 'the saved option is on already')
  await run('on')
  assert.match(await run(), / To turn it off for good, run `claude` in a terminal and set `routing_mode` to `off` in \/config there\. /)
  // The desktop app and VS Code have a place of their own for them, also where Claude Code lists them.
  for (const rows of [[], [{ key: 'model-router.routing_mode' }]]) {
    $.config.list = async () => rows
    $.session.surfaces = async () => ['desktop', 'mobile']
    assert.equal(await run('off'), "Routing is off for this conversation, until `/clear`. To keep it off, open Plugins in the app's settings, choose Model Router, and set `routing_mode` to `off` under its own Settings.")
    $.session.surfaces = async () => ['terminal', 'desktop']
    assert.ok((await run('off')).endsWith('set `routing_mode` to `off` in /config' + (rows.length ? '.' : ' there.')))
  }
  $.config.list = async () => [{ key: 'theme' }]
  $.session.surfaces = async () => ['vscode']
  assert.equal(await run('off'), "Routing is off for this conversation, until `/clear`. To keep it off, open /plugins, choose Configure options in model-router's row (a gear icon, or under ⋯), and set `routing_mode` to `off` there.")
  // At a session's first message an app hasn't said yet that it draws.
  $.session.surfaces = async () => []
  const { get } = $.env
  for (const [entrypoint, place] of [['claude-desktop', 'under its own Settings.'], ['claude-desktop-3p', 'under its own Settings.'], ['claude-vscode', 'set `routing_mode` to `off` there.'], ['cli', 'set `routing_mode` to `off` in /config there.']] as const) {
    $.env.get = async (name: string) => (name === 'CLAUDE_CODE_ENTRYPOINT' ? entrypoint : get(name))
    assert.ok((await run('off')).endsWith(place), entrypoint)
  }
  $.env.get = get
  $.session.surfaces = async () => { throw new Error('unknown') }
  assert.match(await run('off'), /^Routing is off for this conversation, until `\/clear`\. /, 'answered also where Claude Code can\'t say what draws the session')
})

test('a switch that could not be saved is not said to hold', async () => {
  const { $, live, run } = session()
  const { set } = $.state
  $.state.set = async () => { throw new Error('over 100,000 characters') }
  assert.equal(await run('off'), "Routing is still on, since Claude Code couldn't save the switch. Try again, or set `routing_mode` to `off` in /config.")
  assert.equal(live.book.switched, null)
  $.state.set = set
  await run('off')
  $.state.set = async () => { throw new Error('no') }
  assert.match(await run('on'), /^Routing is still off, /)
})

test('view opens the pane, in any case of its letters', async () => {
  const { run } = session()
  assert.match(await run('View'), /^The pane is open\. `\/model-router view` closes it\.$/)
})

test('words it does not take get the list of those it does', async () => {
  const { run } = session()
  const help = await run('help')
  assert.match(help, /^`\/model-router` alone says how the routing stands\./)
  assert.match(help, /\| `view` \| opens or closes the pane \|\n\| `look \[name\]` \| the next look of the pane,/)
  for (const words of ['chekc', 'check on', 'on now', 'policy --json', 'look --json', 'look tide --json', 'why did it use haiku?', 'on now, please', 'co\u00fbt *total* | a/b?']) assert.equal(await run(words), `There is no \`/model-router ${words}\`.\n\n${help}`)
  assert.equal(await run('what `is\u001b[2J` this'), `There is no \`/model-router what 'is' this\`.\n\n${help}`, 'with no mark or control letter that would draw it otherwise')
  assert.match(await run(`tell me ${'more '.repeat(60)}`), /^There is no `\/model-router tell me (?:more )+[mor]*\u2026`\.\n/)
  for (const word of ARGUMENTS.slice(1, -1).split(' | ')) assert.ok(help.includes(word), word)
})

test('usage adds up the days asked for, and says when the record starts inside them', async () => {
  const { run, store } = session()
  assert.equal(await run('usage'), 'No activity recorded in the last 7 days.')
  const now = Date.now()
  const day = (agent: string) => finished(called(NO_DAY, { agent, level: 'lookup', changed: true }), agent, 'claude-haiku-5-5', 'medium')
  await store.set(dayOf(now), day('Explore'))
  await store.set(dayOf(now, 6), day('Explore'))
  assert.match(await run('usage'), /^\*\*Agents over the last 7 days\*\*\n[^]*\| Explore \| 2 \| 2 \| claude-haiku-5-5 x2 \| - \|/)
  assert.match(await run('usage 3'), /^\*\*Agents over the last 3 days\*\*\n[^]*\| Explore \| 1 \|/)
  await store.set(dayOf(now, 9), day('Plan'))
  assert.match(await run('usage 9'), /^\*\*Agents over the last 9 days\*\*\n/, 'the record is older than the days asked for')
  assert.match(await run('usage 30'), new RegExp(`last 30 days\\*\\* \\(the record starts ${dayOf(now, 9).slice(6)}\\)[^]*\\| Plan \\| 1 \\|`))
  assert.match(await run('usage 999999999'), /over the last 180 days\*\* [^]*\| Plan \| 1 \|/, 'no more than the record keeps')
  assert.equal(JSON.parse(await run('usage --json 400')).days, 180)
  assert.match(await run('usage 0 weeks'), /last 7 days\*\*\n[^]*Ignored `0 weeks`: usage takes only a number of days, 1 or more, and --json\.$/)
  assert.match(await run('usage 3 foo?'), /last 3 days\*\*\n[^]*Ignored `foo\?`: usage takes only /)
  const data = JSON.parse(await run('usage --json 30'))
  assert.deepEqual([data.schema, data.days, data.since, data.agents.length], ['model-router.usage/2', 30, dayOf(now, 9).slice(6), 2])
})

test('a damaged row of an agent in the usage stops neither command, and the next count writes over it', async () => {
  const { $, run, store } = session()
  const now = Date.now()
  const { agents: { Explore } } = finished(called(NO_DAY, { agent: 'Explore', level: 'lookup', changed: true }), 'Explore', 'claude-haiku-5-5', 'medium')
  await store.set(dayOf(now), { ...NO_DAY, agents: { Explore, gone: null, cut: { calls: 3, ranOn: 'x' } } })
  assert.match(await run('usage'), /\| cut \| 3 \| 0 \| - \| - \|\n\| Explore \| 1 \| 1 \| claude-haiku-5-5 x1 \| - \|/)
  assert.deepEqual(JSON.parse(await run('usage --json')).agents.map(({ agent }: { agent: string }) => agent), ['cut', 'Explore'])
  assert.match(await run('models'), /\| haiku \|/)
  await count($, now, day => called(day, { agent: 'cut', level: 'lookup', changed: false }))
  assert.deepEqual(Object.keys((await store.get(dayOf(now)) as typeof NO_DAY).agents), ['Explore', 'cut'])
  assert.match(await run('usage'), /\| cut \| 4 \|/)
})

test('usage says that its record can\'t be read, and not that nothing went on', async () => {
  for (const damaged of ['keys', 'get'] as const) {
    const { $, run, store } = session()
    await store.set(dayOf(Date.now()), finished(called(NO_DAY, { agent: 'Explore', level: 'lookup', changed: true }), 'Explore', 'claude-haiku-5-5', 'medium'))
    Object.assign($.store, { [damaged]: async () => { throw new Error('store.json is malformed') } })
    assert.equal(await run('usage'), "The usage record can't be read, and nothing is counted while that lasts: store.json is malformed", damaged)
    assert.deepEqual(JSON.parse(await run('usage --json 3 days')), { schema: 'model-router.usage/2', days: 3, error: 'store.json is malformed', ignored: ['days'] })
    assert.match(await run('usage 3 days'), /: store\.json is malformed\n\nIgnored `days`: usage takes only a number of days, 1 or more, and --json\.$/)
  }
})

test('usage says that its record can\'t be written, also in a session that had nothing to write', async () => {
  const NONE = 'No activity recorded in the last 7 days.'
  const { $, run } = session()
  assert.equal(await run('usage'), NONE)
  Object.assign($.store, { set: async () => { throw new Error('ENOSPC: no space left on device, write') } })
  const says = `${NONE}\n\nClaude Code can't write the usage record, so runs can be missing here: ENOSPC: no space left on device, write`
  assert.equal(await run('usage'), says)
  assert.equal(await run('usage x'), `${says}\n\nIgnored \`x\`: usage takes only a number of days, 1 or more, and --json.`)
  const { schema, unkept, agents } = JSON.parse(await run('usage --json'))
  assert.deepEqual([schema, unkept, agents], ['model-router.usage/2', 'ENOSPC: no space left on device, write', []])
  assert.equal(JSON.parse(await session().run('usage --json')).unkept, undefined, 'a store that takes writes again')
})

test('models says that the record of earlier runs can\'t be read, and a reset not that there is nothing to clear', async () => {
  const { $, run, store } = session({ options: { max_tier: 'opus' } })
  await store.set('health', { [USUAL]: { haiku: { ranAs: 'claude-haiku-5-5' } } })
  assert.equal(JSON.parse(await run('models --json')).error, undefined)
  Object.assign($.store, Object.fromEntries(['keys', 'get', 'set'].map(name => [name, async () => { throw new Error('store.json is malformed') }])))
  const why = "The record of earlier runs can't be read, so neither a resting model nor what projects asked for in vain shows here: store.json is malformed"
  const text = await run('models')
  assert.match(text, /^Strongest model allowed \(`max_tier`\): \*\*opus\*\*\.[^]*\| haiku \| - \| open \|\n[^]*\| fable \| - \| above your limit \|/)
  assert.ok(text.endsWith(`\n\n${why}`), text)
  const data = JSON.parse(await run('models --json x'))
  assert.deepEqual([data.schema, data.error, data.ignored, data.models.length], ['model-router.models/4', 'store.json is malformed', ['x'], 4])
  const cleared = "Nothing is cleared, since the record of earlier runs can't be read."
  assert.ok((await run('models reset')).startsWith(`${cleared}\n\nStrongest model allowed (\`max_tier\`): `))
  assert.equal(JSON.parse(await run('models reset --json')).cleared, cleared)
  assert.equal(JSON.parse(await run('models RESET --JSON')).cleared, cleared, 'in any case, as the words before it')
})

test('no subcommand goes without an answer where the store can\'t be read', async () => {
  const { $, run } = session()
  Object.assign($.store, Object.fromEntries(['keys', 'get', 'set', 'delete'].map(name => [name, async () => { throw new Error('store.json is malformed') }])))
  for (const words of ['', 'on', 'off', 'view', 'models', 'models reset', 'usage', 'explain', 'policy', 'help']) assert.ok(await run(words), words)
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
  assert.match(await run('models reset'), /^Nothing to clear: no earlier run has shown anything about a model\.\n\nStrongest model allowed \(`max_tier`\): /)
  await store.set('health', { [USUAL]: { haiku: { ranAs: 'claude-haiku-5-5' } } })
  assert.match(await run('models'), /\| haiku \| claude-haiku-5-5 \| open, and has run \|/)
  assert.match(await run('models reset'), /^Cleared what earlier runs showed about each model\. No model was resting\.\n[^]*\| haiku \| - \| open, no finished run on record \|/)
  const out = { fails: 2, until: Date.now() + DAY / 2, why: 'not_found_error' }
  await store.set('health', { [USUAL]: { sonnet: out, 'claude-opus-5-6': out }, 'bedrock:x': { haiku: out, sonnet: out } })
  assert.match(await run('models'), /\| sonnet \| - \| resting until it is tried again: it doesn't exist, or your account can't use it \(not_found_error\) \|[^]*`\/model-router models reset`/)
  assert.deepEqual(JSON.parse(await run('models reset --json')).cleared, 'Cleared what earlier runs showed about each model. sonnet, claude-opus-5-6 and haiku are no longer resting.', 'on each server')
  assert.equal(JSON.parse(await run('models --json')).cleared, undefined)
  await store.set('health', { opus: out })
  assert.match(await run('models reset'), /No model was resting/, 'a record from before it went by server')
  assert.deepEqual(await store.get('health'), {})
})

test('a reset reaches the pane at once', async () => {
  const s = await play({ isInteractive: true })
  const resting = async (): Promise<string[]> => { await s.rest(); return (await s.state.get('model-router.routes') as any).rungs.filter((rung: any) => rung.retry).map((rung: any) => rung.name) }
  const out = { fails: 2, until: Date.now() + DAY / 2, why: 'x' }
  await s.store.set('health', { [USUAL]: { sonnet: out, opus: out } })
  await s.turn()
  assert.deepEqual(await resting(), ['sonnet'], 'Opus is what this session runs on')
  await s.fire('command.run', { command: 'model-router', args: 'models reset' })
  assert.deepEqual(await resting(), [])
})

test('models names an override file that is no JSON, such as one with a comma too many, and one that can\'t be read', async () => {
  const says = /Mistakes in a model-router\.json file, left out until they are corrected: your model-router\.json can't be read as a JSON object of at most 4 MiB, so none of it is used\./
  const { run } = session({ files: { 'home/.claude/model-router.json': '{ "agents": { "scout": { "model": "opus" }, } }' } })
  assert.match(await run('models'), says)
  assert.match(await session({ files: { 'home/.claude/model-router.json/a': '' } }).run('models'), says, 'a folder')
  const locked = session({ files: { 'home/.claude/model-router.json': '{}' } })
  locked.$.fs.read = async (path: string) => { if (path.endsWith('model-router.json')) throw new Error('EACCES'); return readFileSync(path, 'utf8') }
  assert.match(await locked.run('models'), says, 'one of another owner')
  assert.doesNotMatch(await session().run('models'), /Mistakes/)
  assert.doesNotMatch(await session({ files: { 'home/.claude/model-router.json': ' \n' } }).run('models'), /Mistakes/)
})

test("models names a project's override file that is over 64 KiB or can't be read, and none that is no file", async () => {
  const problems = async (size: number, change = (_: any): void => {}): Promise<string[]> => {
    const { $, run } = session({ files: { 'repo/.claude/model-router.json': '{"agents":{"scout":{"level":"complex"}}}'.padEnd(size) } })
    change($)
    return JSON.parse(await run('models --json')).config_problems
  }
  const dropped = ["the project's model-router.json can't be read as a JSON object of at most 64 KiB, so none of it is used"]
  assert.deepEqual([await problems(64 * 1024), await problems(64 * 1024 + 1)], [[], dropped])
  assert.deepEqual(await problems(0, $ => { $.fs.read = async (path: string) => { if (path.endsWith('model-router.json')) throw new Error('EACCES'); return readFileSync(path, 'utf8') } }), dropped)
  assert.doesNotMatch(await session({ files: { 'repo/.claude/model-router.json/a': '' } }).run('models'), /Mistakes/)
})

test('models says so where no workflow agent can start on the model a variable gives them', async () => {
  const { run } = session({ options: { max_tier: 'sonnet' }, env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'opus' } })
  assert.match(await run('models'), /\n\nNo workflow agent can start: CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on opus, above the max_tier you set \(sonnet\)/)
  assert.equal(JSON.parse(await run('models --json')).workflow_model, 'opus')
})

test('models names an option with a value Claude Code put the default in place of', async () => {
  // The mod gets the default and not what the person wrote.
  const { run } = session({ options: { max_tier: 'none', min_tier: 'opus' }, settings: { user: { pluginConfigs: { 'model-router@market': { options: { max_tier: 'Sonnet', min_tier: 'opus' } } } } } })
  const wrong = 'max_tier is "Sonnet" and takes only none, haiku, sonnet, opus and fable, so it counts as none'
  assert.ok((await run('models')).endsWith(`\n\nMistakes in Model Router's options: ${wrong}.`))
  assert.deepEqual(JSON.parse(await run('models --json')).option_problems, [wrong])
  // A project can't set one.
  const { run: other } = session({ settings: { project: { pluginConfigs: { 'model-router@market': { options: { max_tier: 'Sonnet' } } } } } })
  assert.doesNotMatch(await other('models'), /Mistakes/)
})

test('a reset the store did not take says so', async () => {
  const { $, run, store } = session()
  await store.set('health', { [USUAL]: { haiku: { ranAs: 'claude-haiku-5-5' } } })
  $.store = { ...store, set: async () => ({ isSet: false, version: 1 }) }
  assert.match(await run('models reset'), /^What earlier runs showed could not be cleared/)
})

test("models lists what a project's files asked for in vain, and the files a newer release wrote", async () => {
  const { run, store } = session({ files: { 'home/.claude/model-router.json': { schema: 99 }, 'repo/.claude/model-router.json': { schema: 1 } } })
  const now = Date.now()
  for (const [back, held] of [[0, { 'lab:one': 'weaker than the call' }], [2, { 'lab:one': 'an older reason', 'lab:two': 'weaker than the call' }], [8, { 'lab:old': 'weaker than the call' }]] as const) {
    await store.set(dayOf(now, back), { ...NO_DAY, held })
  }
  const { held_back: held, newer_config: newer } = JSON.parse(await run('models --json'))
  assert.deepEqual(held.map((one: any) => [one.name, one.reason]), [['lab:one', 'weaker than the call'], ['lab:two', 'weaker than the call']])
  assert.deepEqual(newer, ['your model-router.json'])
  for (const back of [3, 4]) await store.set(dayOf(now, back), { ...NO_DAY, held: Object.fromEntries(Array.from({ length: 60 }, (_, n) => [`many-${back}-${n}`, 'weaker than the call'])) })
  const many = JSON.parse(await run('models --json'))
  assert.deepEqual([many.held_back.length, many.held_back_more, 'held_back_more' in JSON.parse(await session().run('models --json'))], [100, 22, false])
  assert.match(await run('models'), /\n- many-4-\d+: weaker than the call\n- and 22 more(?:\n|$)/)
  assert.match(await run('models twice'), /Ignored `twice`: models takes only reset and --json\.$/)
})

test("before a request names the agents, explain counts a project's file that can't be read as it does once one has", async () => {
  const file = (name: string, body: string): string => `---\nname: ${name}\ndescription: d\n${body}\n---\nHelp.\n`
  const odd = { haik: 'model: haiku', fabl: 'model: fable', nome: 'tools: Read', anyy: 'x: &a fable\nmodel: *a', Explore: 'model: haiku', 'statusline-setup': 'model: haiku' }
  const files = { ...Object.fromEntries(Object.entries(odd).map(([name, body]) => [`repo/.claude/agents/x${name}.md`, file(name, `color: !x red\n${body}`)])),
    'home/.claude/agents/haik.md': file('haik', 'model: fable'), 'home/.claude/model-router.json': { unnamed: { needs: 2, effort: 'medium' } } }
  for (const limit of ['', 'max_tier', 'min_tier']) {
    const { run, live } = session({ options: limit ? { [limit]: 'sonnet' } : {}, files })
    for (const agent of Object.keys(odd)) {
      const says = async (): Promise<object> => JSON.parse(await run(`explain --json --agent ${agent}`))
      const { agent_known: isKnown, ...first } = await says() as { agent_known: boolean }
      live.offers.set(agent, { source: 'projectSettings', description: 'd', plugin: 'engine' })
      assert.deepEqual([{ ...first, agent_known: true }, isKnown], [await says(), false], `${agent} ${limit}`)
      live.offers.clear()
    }
  }
  assert.match(await session({ files }).run('explain --agent haik'), /^A model in this agent's own file isn't counted here: [^]*\. The router leaves the call as it is\./)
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
  assert.match(await run('explain why --model'), /Ignored `why --model`: explain takes only --agent NAME, --model MODEL, --effort EFFORT \(low, medium, high, xhigh, max\) and --json\.$/)
  for (const effort of ['high', 'HIGH']) assert.match(await run(`explain --effort ${effort}`), /, at the effort the call names\.(?![^]*Ignored)/)
  assert.match(await run('explain --effort hihg'), /^`general-purpose` runs on \*\*sonnet\*\*, at the effort Claude Code sets\.[^]*\n\nIgnored `--effort hihg`: /)
})

test('explain takes an agent\'s name with blanks in quotes, and no flag for the value of another', async () => {
  const { run, live } = session({ files: { 'home/.claude/model-router.json': { agents: { 'My Reviewer': { model: 'haiku' } } } } })
  live.offers.set('My Reviewer', { source: 'built-in', description: '', plugin: 'engine' })
  for (const typed of ['--agent "My Reviewer"', "--agent 'My Reviewer'", '--agent="My Reviewer"', '--model fable --agent  "My Reviewer" --effort high']) {
    const { agent_known: isKnown, model, ignored } = JSON.parse(await run(`explain ${typed} --json`))
    assert.deepEqual([isKnown, model, ignored], [true, 'haiku', undefined], typed)
  }
  assert.match(await run('explain --agent --model opus'), /^`general-purpose` runs on \*\*opus\*\*[^]*\n\nIgnored `--agent`: explain takes only /)
  assert.match(await run('explain --agent=--model'), /\n\nIgnored `--agent --model`: explain takes only /)
  assert.match(await run('explain --agent "My Reviewer'), /\n\nIgnored `Reviewer`: /, 'a quote left open is a letter')
})

test('with --json too, a word that is not taken is named, so that a script sees its typing mistake', async () => {
  const { run } = session()
  const ignored = async (words: string): Promise<unknown> => JSON.parse(await run(words)).ignored
  assert.deepEqual([await ignored('usage lots --json'), await ignored('models foo --json'), await ignored('explain --effort hihg what? --json')], [['lots'], ['foo'], ['not a plain name', '--effort', 'hihg']])
  assert.deepEqual([await ignored('usage 7 --json'), await ignored('models reset --json'), await ignored('explain --effort high --json')], [undefined, undefined, undefined])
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
  await store.set('health', { [USUAL]: { sonnet: { fails: 2, until: Date.now() + DAY / 2, why: 'not_found_error' } } })
  $.session.surfaces = async () => ['desktop']
  for (let at = 0; at < 60; at++) desk.routes.set(`toolu_${at}`, { model: 'sonnet' })
  refresh($, live, desk)
  refresh($, live, desk)
  assert.deepEqual(did.lines, [])
  await rest()
  assert.deepEqual(did.lines, ['routing on'])
  const { value } = await $.state.get({ key: 'routes' })
  assert.deepEqual([value.cap, value.session, Object.keys(value.routes).length], ['opus', { model: 'opus', effort: 'medium' }, 50])
  assert.deepEqual(value.rungs, [{ name: 'haiku', work: 'finding one thing, running checks' }, { name: 'sonnet', out: 'resting after failed calls', retry: true },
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
