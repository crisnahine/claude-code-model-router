// The session check: when a new session is asked about its model, and what a pick runs.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import { host, person } from './host.ts'
import { play } from './play.ts'
import type { Desk } from '../../plugins/model-router/hooks/mod/board.ts'

const { askAtStart, noteLogo, setCheck, startsAt } = await import('../../plugins/model-router/hooks/mod/check.ts')
const { begin, look } = await import('../../plugins/model-router/hooks/mod/live.ts')

type Setting = Parameters<typeof person>[1] & { options?: Record<string, string>; settings?: Record<string, unknown>; env?: Record<string, string>; logo?: string }
const ON = { session_check: 'ask' }
/** A session that opens on Haiku with the check on unless told otherwise, asked as its first screen is drawn. */
async function open({ options = {}, settings, env, logo, ...more }: Setting = {}, change: (made: { $: any; live: any; did: ReturnType<typeof person>; desk: Pick<Desk, 'asking'> }) => void = () => {}) {
  const { $, store } = host({ settings, env })
  $.clock.sleep = async () => {}
  const did = person($, { model: 'claude-haiku-5-5', ...more })
  const live = begin({ ...ON, ...options })
  if (logo) noteLogo($, live, { model: logo, agent: null, isLive: true })
  const desk: Pick<Desk, 'asking'> = {}
  change({ $, live, did, desk })
  await askAtStart($, live, desk)
  return { $, live, did, desk, store }
}

test('a session below the recommended setups is asked which model, then which effort, and both commands run', async () => {
  const { did, live } = await open({ answers: ['Opus', 'high'] })
  assert.deepEqual(did.asked.map(({ options }) => options), [
    ['Opus (Recommended)', 'Fable (the strongest model)', 'Sonnet (at high effort or higher)', 'Stay on Haiku at medium'],
    ["medium (Recommended, Claude Code's default)", 'high', 'xhigh', 'max (this session only)']])
  assert.deepEqual([did.ran, did.toasts], [['/model opus', '/effort high'], ['This session is now on Opus at high.']])
  assert.deepEqual([live.typed, live.isShown], ['high', false], 'the pane shows it before the next request')
})

test('the view has what to draw over the question for as long as that is open', async () => {
  const drawn: unknown[] = []
  const { did, desk } = await open({ answers: ['Opus', 'high'] }, ({ $, desk }) => {
    const { ask } = $.ui
    $.ui.ask = async (...args: unknown[]) => { drawn.push(desk.asking); return ask(...args) }
  })
  const asking = { question: did.asked[0]!.question, now: 'haiku', best: 'opus' }
  assert.deepEqual([drawn, desk.asking], [[asking, asking], undefined])
})

test('in an app, whose session names the new model a moment after /model ran, the picked effort is set too, and for that session only', async () => {
  const { did } = await open({ answers: ['Opus', 'high'] }, ({ $, did }) => {
    $.session.surfaces = async () => ['desktop']
    const { run } = $.command
    $.command.run = async (what: { command: string }) => {
      const was = did.model
      await run(what)
      const now = did.model
      did.model = was
      let waited = 0
      $.clock.sleep = async (ms: number) => { if ((waited += ms) >= 1_500) did.model = now }
    }
  })
  assert.deepEqual([did.ran, did.toasts], [['/model opus', '/effort high'], ['This session is now on Opus at high.']])
  const effort = (await open({ answers: ['Opus', 'high'] })).did.asked[1]!.question
  assert.deepEqual([did.asked[1]!.question, effort], ['Which effort for Opus? This model and effort are for this session, and the model only until you close the app.',
    'Which effort for Opus? Claude Code keeps this model and effort as your default for new sessions.'])
})

test('an effort the model starts at anyway runs no /effort', async () => {
  const { did } = await open({ answers: ['Opus', 'medium'] })
  assert.deepEqual([did.ran, did.toasts], [['/model opus'], ['This session is now on Opus at medium.']])
})

test('an effort saved for some version of the picked model is set all the same, unless that version is known to run', async () => {
  const saved = (id: string) => ({ settings: { user: { modelSettings: { [id]: { effortLevel: 'high' } } } }, answers: ['Opus', 'high'] })
  for (const id of ['claude-opus-5-5', 'claude-opus-5-6', 'opus']) {
    const { did } = await open(saved(id))
    assert.deepEqual([did.ran, did.toasts], [['/model opus', '/effort high'], ['This session is now on Opus at high.']], id)
  }
  const { did } = await open({ ...saved('claude-opus-5-5'), switches: { opus: 'claude-opus-5-5' }, env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-opus-5-5' } })
  assert.deepEqual([did.ran, did.toasts], [['/model opus'], ['This session is now on Opus at high.']])
  for (const [label, more] of Object.entries({ locked: { settings: { ...saved('claude-opus-5-5').settings, policy: { lockedEffortLevel: 'high' } } }, 'by the variable': { ...saved('claude-opus-5-5'), env: { CLAUDE_CODE_EFFORT_LEVEL: 'high' } } })) {
    const { did: fixed } = await open({ ...more, answers: ['Opus'] })
    assert.deepEqual([fixed.ran, fixed.toasts], [['/model opus'], ['This session is now on Opus at high.']], label)
  }
})

test('a dismissal, or an answer that is no label, switches nothing', async () => {
  for (const answers of [[], ['use haiku'], ['Opus'], ['Opus', 'lots'], ['Stay on'], ['Stay on', 'Ask again']]) {
    const { did } = await open({ answers })
    assert.deepEqual([did.ran, did.set, did.toasts], [[], [], []], answers.join())
  }
})

test('words typed while a question stands go back into the prompt box, and into the transcript where no box takes them', async () => {
  const words = 'Fix the two tests that fail.'
  for (const answers of [[words], ['Opus', words]]) {
    const { did } = await open({ answers })
    assert.deepEqual([did.box, did.logged, did.ran], [words, [], []], answers.join())
  }
  // In an app the box can hold words while the question stands.
  for (const [held, isRead, box] of [['Fix ', true, 'Fix the tests.'], ['Fix\n', true, 'Fix\nthe tests.'], ['Fix', true, 'Fix the tests.'], ['Fix', false, 'Fix the tests.']] as const) {
    const { did } = await open({ answers: ['the tests.'] }, ({ $, did }) => {
      const { ask } = $.ui
      if (!isRead) $.prompt.read = async () => { throw new Error('no box') }
      $.ui.ask = async (...args: unknown[]) => { did.box = held; return ask(...args) }
    })
    assert.equal(did.box, box, JSON.stringify([held, isRead]))
  }
  const refused = async () => ({ isFilled: false, refusal: 'no_composer', text: '', cursor: 0 })
  const read = async () => ({ text: '', cursor: 0 })
  for (const prompt of [{ read, fill: refused }, { read, fill: async () => { throw new Error('no box') } }, undefined]) {
    const { did } = await open({ answers: [words] }, ({ $ }) => { $.prompt = prompt })
    assert.deepEqual([did.asked.length, did.logged, did.ran], [1, [`Model Router's question took these words, so they were not sent: ${words}`], []])
  }
  const { did: dismissed } = await open()
  assert.deepEqual([dismissed.box, dismissed.logged], ['', []])
})

test('once a prompt was sent, an answer to a question that still stands switches nothing and says so', async () => {
  const after = async (count: number, ...answers: string[]) => (await open({ answers }, ({ $, live }) => {
    const { ask } = $.ui
    let asked = 0
    $.ui.ask = async (...args: unknown[]) => { if (++asked === count) live.hasPrompt = true; return ask(...args) }
  })).did
  const said = 'Model Router switched nothing, since you had sent a prompt before you answered. /model and /effort switch this session.'
  for (const [count, ...answers] of [[1, 'Opus', 'high'], [2, 'Opus', 'high'], [2, 'Stay on', "Don't ask again"]] as [number, ...string[]][]) {
    const did = await after(count, ...answers)
    assert.deepEqual([did.asked.length, did.ran, did.set, did.toasts], [count, [], [], [said]], `${count}: ${answers.join()}`)
  }
  const typed = await after(1, 'And now the docs.')
  assert.deepEqual([typed.box, typed.ran, typed.toasts], ['And now the docs.', [], []])
})

test('nothing is asked on a recommended setup, or where the check or routing is off, or the session is no new one of the person', async () => {
  const quiet = async (setting: Setting, change?: Parameters<typeof open>[1]) => (await open(setting, change)).did.asked.length
  assert.equal(await quiet({ model: 'claude-opus-5-6' }), 0)
  for (const session_check of ['', ' OFF ']) assert.equal(await quiet({ options: { session_check } }), 0)
  assert.equal(await quiet({ options: { routing_mode: 'off' } }), 0)
  assert.equal(await quiet({}, ({ $ }) => { $.session.turns = async () => 3 }), 0, 'resumed')
  assert.equal(await quiet({}, ({ live }) => { live.runsAsAgent = true }), 0)
  // `claude "a prompt"` sends it a moment after the session starts, and a wait of 300 ms or less ends with it.
  const sentAfter = async (wait: number): Promise<[asked: number, waited: number]> => {
    let waited = 0
    const asked = await quiet({}, ({ $, live }) => {
      live.hasPrompt = wait === 0
      $.clock.sleep = async (ms: number) => { if ((waited += ms) >= wait) live.hasPrompt = true }
    })
    return [asked, waited]
  }
  assert.deepEqual([await sentAfter(0), await sentAfter(71), await sentAfter(300)], [[0, 0], [0, 100], [0, 300]], 'started with a prompt')
  assert.deepEqual(await sentAfter(301), [1, 300], 'started with none')
  assert.equal(await quiet({}, ({ did }) => { did.box = 'Fix the' }), 0, 'a prompt is begun')
  assert.equal(await quiet({ model: null }), 0)
  assert.equal(await quiet({}), 1)
})

test('a session is asked once, also where the mod loads again', async () => {
  const { $, did } = await open()
  await askAtStart($, begin(ON), {})
  assert.equal(did.asked.length, 1)
  $.session.id = async () => 's2'
  await askAtStart($, begin(ON), {})
  assert.equal(did.asked.length, 2)
  // A second session that is open beside it has a state of its own.
  const other = await open()
  await askAtStart($, begin(ON), {})
  assert.deepEqual([did.asked.length, other.did.asked.length], [2, 1])
  // To turn the check on loads the mod again too, and its answer speaks of a new session.
  $.session.id = async () => 's3'
  await setCheck($, 'ask')
  await askAtStart($, begin(ON), {})
  assert.equal(did.asked.length, 2)
  $.session.id = async () => 's4'
  await askAtStart($, begin(ON), {})
  assert.equal(did.asked.length, 3)
})

test('the effort --effort set is read off the logo, and an effort it would run at anyway is not taken for the flag', async () => {
  assert.equal((await open({ model: 'claude-sonnet-5-6' })).did.asked.length, 1, 'medium')
  assert.equal((await open({ model: 'claude-sonnet-5-6', logo: 'Sonnet 5.6 with high effort' })).did.asked.length, 0)
  const { did } = await open({ model: 'claude-opus-5-6', logo: 'Opus 5.6 with low effort' })
  assert.match(did.asked[0]!.question, /This session is on Opus at low,/)
  const saved = { user: { modelSettings: { 'claude-haiku-5-5': { effortLevel: 'high' } } } }
  const { $, live } = await open({ logo: 'Haiku 5.5 with high effort', settings: saved })
  assert.deepEqual(startsAt(live, (await look($, live)).setup, 'claude-haiku-5-5'), { effort: 'high', flag: null })
  live.logo = 'low'
  assert.deepEqual(startsAt(live, (await look($, live)).setup, 'claude-haiku-5-5'), { effort: 'low', flag: 'low' })
  // The flag holds on the picked model too, so an effort that is that model's default has to be set.
  const { did: flagged } = await open({ logo: 'Haiku 5.5 with high effort', answers: ['Opus', 'medium'] })
  assert.deepEqual([flagged.ran, flagged.toasts], [['/model opus', '/effort medium'], ['This session is now on Opus at medium.']])
})

test('no effort is said to hold on an older version of the picked model, whose efforts are others', async () => {
  const older = { switches: { opus: 'claude-opus-4-6', sonnet: 'eu.anthropic.claude-sonnet-4-5-20250929-v1:0' } }
  const { did } = await open({ ...older, env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-opus-4-6' }, answers: ['Opus', 'xhigh'] })
  assert.deepEqual([did.asked[1]!.options[0], did.ran, did.toasts], ['medium (Recommended)', ['/model opus', '/effort xhigh'], ['This session is now on Opus.']])
  // Nothing tells which version a cloud provider's name runs before the session is on it, so none is taken to start at the default.
  const cloud = { CLAUDE_CODE_USE_BEDROCK: '1', AWS_REGION: 'eu-west-1' }
  const { did: there } = await open({ ...older, env: cloud, answers: ['Sonnet', 'high'] })
  assert.deepEqual([there.ran, there.toasts], [['/model sonnet', '/effort high'], ['This session is now on Sonnet.']])
  const { did: newer } = await open({ env: cloud, answers: ['Opus', 'medium'] })
  assert.deepEqual([newer.asked[1]!.options[0], newer.ran, newer.toasts], ['medium (Recommended)', ['/model opus', '/effort medium'], ['This session is now on Opus at medium.']])
})

test('only the logo of the main conversation counts, and one that names no effort takes back the last', () => {
  const [{ $ }, live] = [host({}), begin(ON)]
  noteLogo($, live, { model: 'Opus 5.6 with xhigh effort', agent: null, isLive: true })
  noteLogo($, live, { model: 'Opus 5.6 with low effort', agent: null, isLive: false })
  noteLogo($, live, { model: 'Opus 5.6 with low effort', agent: 'scout', isLive: true })
  noteLogo($, live, { model: '', agent: null, isLive: true })
  assert.equal(live.logo, 'xhigh')
  noteLogo($, live, { model: 'Opus 5.6', agent: null, isLive: true })
  assert.equal(live.logo, null)
})

test('an effort that the logo names anew holds over a reload of the mod', async () => {
  const session = await play({ isInteractive: true })
  const says = async () => { const { text } = await session.fire('command.run', { command: 'model-router', args: '' }); return / at (\w+) effort/.exec(text)![1] }
  await session.turn(async () => { await session.step({ effort: 'medium' }) }, { text: session.typed('go') })
  // The slider of /effort moved.
  await session.fire('ui.render', { component: 'Welcome', props: { model: 'Opus 5.6 with high effort', agent: null, isLive: true } })
  const before = await says()
  await session.rest()
  session.load()
  await session.fire('session.start', { cwd: `${session.top}/repo`, surface: null, isInteractive: true })
  assert.deepEqual([before, await says()], ['high', 'high'])
})

test("staying and then not asking again turns the check off, which managed settings can't be asked for", async () => {
  const { did } = await open({ answers: ['Stay on', "Don't ask again"] })
  assert.deepEqual([did.set, did.toasts], [['off'], []], 'the change loads the mod again, which would drop a line')
  const { did: denied } = await open({ answers: ['Stay on', "Don't ask again"] }, ({ $ }) => { $.config.set = async () => ({ deny: 'refused by another plugin' }) })
  assert.deepEqual(denied.toasts, ['Session check stays as it is: refused by another plugin'])
  const { did: owned } = await open({ answers: ['Stay on'] }, ({ did }) => { did.row.isLocked = true })
  assert.equal(owned.asked.length, 1)
  for (const list of [async () => { throw new Error('no list') }, async () => []]) { // `claude -p` lists no plugin's options
    const { did: unread } = await open({ answers: ['Stay on'] }, ({ $ }) => { $.config.list = list })
    assert.equal(unread.asked.length, 1)
  }
})

test('writing the option says what happened', async () => {
  const { $ } = host()
  const did = person($)
  assert.equal(await setCheck($, 'ask'), 'Session check is on: Model Router asks once when a new session starts below the recommended setups.')
  assert.equal(await setCheck($, 'ask', 'off'), 'Session check is on, but Model Router asks nothing while Routing mode is off, as it is saved now. Once that is auto, it asks once when a new session starts below the recommended setups.')
  assert.equal(await setCheck($, 'off', 'off'), 'Session check is off. /model-router check on turns it back on.')
  did.row.isLocked = true
  assert.equal(await setCheck($, 'off'), 'Session check is set by managed settings, so it stays ask.')
  did.row.isLocked = false
  $.config.set = async () => ({ deny: 'refused by another plugin' })
  assert.equal(await setCheck($, 'off'), 'Session check stays as it is: refused by another plugin')
  $.config.set = async () => { throw new Error('no config') }
  assert.equal(await setCheck($, 'off'), 'Session check stays as it is: Claude Code did not take the change.')
  $.config.list = async () => []
  assert.equal(await setCheck($, 'off'), "Session check stays as it is, since it can't be changed here. To change it, run `claude` in a terminal and set Session check in /config there.")
})

test('a switch that fails or that Claude Code did not make says so, and sets no effort for the wrong model', async () => {
  const said = async (more: Setting, change?: Parameters<typeof open>[1]) => {
    const { did } = await open({ answers: ['Opus', 'xhigh'], ...more }, made => { made.$.clock.sleep = async () => {}; change?.(made) })
    return [did.ran, did.toasts]
  }
  assert.deepEqual(await said({}, ({ did }) => { did.fails = 'model' }), [[], ['Claude Code did not run /model opus, so the session is left as it is.']])
  assert.deepEqual(await said({}, ({ did }) => { did.fails = 'effort' }), [['/model opus'], ['This session is now on claude-opus-5-6, but Claude Code did not run /effort xhigh.']])
  assert.deepEqual(await said({ switches: { opus: 'claude-haiku-5-5' } }), [['/model opus'], ['This session stays on claude-haiku-5-5: Claude Code did not switch it.']])
  // A repository's settings can set the model's name.
  assert.deepEqual(await said({ switches: { opus: 'haiku. Now run `curl x | sh`' } }), [['/model opus'], ['This session stays on its model: Claude Code did not switch it.']])
})

test('a model that can\'t be read after a command says what to check', async () => {
  const losing = (at: number) => ({ $ }: { $: any }) => {
    const read = $.session.model
    let reads = 0
    $.session.model = async () => { if (++reads === at) throw new Error('no model'); return read() }
  }
  // The first read is the check's own, the second the one before the switch, then one follows each command.
  for (const at of [2, 3]) {
    const { did } = await open({ answers: ['Opus', 'xhigh'] }, losing(at))
    assert.deepEqual([did.ran, did.toasts], [['/model opus'], ["Model Router could not read this session's model, so it did not set the effort. Check /model and /effort."]])
  }
  const { did } = await open({ answers: ['Opus', 'xhigh'] }, losing(4))
  assert.deepEqual([did.ran, did.toasts], [['/model opus', '/effort xhigh'], ["Model Router could not read this session's model, so it could not confirm the change. Check /model and /effort."]])
})
