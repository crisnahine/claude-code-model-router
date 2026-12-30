// The effort of the main conversation's prompts with the option prompt_effort: what goes out in a session of Claude Code as play.ts plays it.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import { play } from './play.ts'

const { pickIn } = await import('../../plugins/model-router/hooks/core/ease.ts')

type Dict = Record<string, any>
const [HAIKU, SONNET, OPUS, FABLE] = ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6', 'claude-fable-5-2']
const on = { session_routing: 'off', prompt_effort: 'on' }
const always = { ...on, session_routing: 'always' }
const typedRow = (args: string) => `<command-name>/effort</command-name>\n            <command-message>effort</command-message>\n            <command-args>${args}</command-args>`
const said = (level: string, how = 'this session only') => `<local-command-stdout>Set effort level to ${level} (${how}): Deeper reasoning</local-command-stdout>`

/** A session at `effort` whose prompts name the model that they are sorted to, as in "sonnet: list it". */
async function talk({ options = on, effort = 'xhigh', sorts, ...how }: Dict = {}) {
  const s = await play({ options, effort, ...how })
  const asked: Dict[] = []
  s.engine.sorts = async (e: Dict) => {
    asked.push(e)
    return sorts ? sorts(e) : { isAnswered: true, text: /^(\w+):/.exec(e.prompt.split('<request>\n')[1])?.[1] ?? 'no idea', model: SONNET, usage: { input_tokens: 9 } }
  }
  let turns = 0
  const row = (text: string, more: Dict = {}) => { s.engine.messages.push({ role: 'user', text, toolUses: [], ...more }) }
  const begins = async (text: string, { kind = 'composer', start = text }: Dict = {}): Promise<void> => {
    await s.prompt(text, { kind })
    row(text)
    await s.fire('turn.start', { text: start, turnId: `t${++turns}` })
  }
  /** One request, as what it went out with. */
  const goes = async (e: Dict = {}, ...replies: Dict[]): Promise<[string, string]> => { const { sent } = await s.step(e, {}, { replies }); return [sent!.model, sent!.effort] }
  const ends = () => s.fire('turn.complete', { turnId: `t${turns}`, reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  /** A whole turn of one request, as its effort. */
  const says = async (text: string, e: Dict = {}, how: Dict = {}): Promise<string> => { await begins(text, how); const [, level] = await goes(e); await ends(); return level }
  /** The person types /effort, which Claude Code answers with rows. `-p` keeps the first alone. */
  const types = async (args: string, answer: string | null = said(args)): Promise<void> => {
    await s.fire('command.run', { command: 'effort', args }, async () => ({ text: '' }))
    for (const text of [typedRow(args), ...(answer ? [answer] : [])]) row(text)
  }
  /** What an app's own control for the effort sets, which nothing but the settings tells of. */
  const flags = (effortLevel?: string) => s.fire('settings.read', { layers: [{ source: 'flag', settings: { effortLevel } }] }, async () => ({ value: {} }))
  const line = async (): Promise<string | undefined> => /^Prompt effort is .*$/m.exec((await s.fire('command.run', { command: 'model-router', args: '' })).text)?.[0]
  const logo = (model: string) => s.fire('ui.render', { component: 'Welcome', props: { model, agent: null, isLive: true } })
  return { ...s, asked, row, begins, goes, ends, says, types, flags, line, logo }
}

test('in an Opus session an ordinary prompt runs at medium and any other at xhigh, whatever the session has, each after one question', async () => {
  for (const model of [OPUS, 'opus']) for (const effort of ['low', 'medium', 'high', 'xhigh', 'max']) {
    const s = await talk({ model, effort })
    const hard = effort === 'max' ? 'max' : 'xhigh'
    assert.deepEqual([await s.says('sonnet: list it'), await s.says('fable: design it'), await s.says('haiku: look'), await s.says('fable: ?')], ['medium', hard, 'medium', hard], `${model} ${effort}`)
    assert.equal(s.asked.length, 4)
  }
  const failing: [string, () => Promise<Dict>][] = [['fails', async () => ({ isAnswered: false, reason: 'api-error' })], ['too late', async () => ({ isAnswered: false, reason: 'aborted' })], ['refused', async () => { throw new Error('refused') }], ['unclear', async () => ({ isAnswered: true, text: 'sonnet or opus', model: SONNET, usage: {} })]]
  for (const [name, sorts] of failing) assert.equal(await (await talk({ sorts })).says('sonnet: list it'), 'xhigh', name)
})

test('on another model the option only lowers, and with it off nothing changes', async () => {
  for (const effort of ['low', 'medium', 'high']) {
    const s = await talk({ model: SONNET, effort })
    assert.deepEqual([await s.says('haiku: look'), await s.says('sonnet: list it'), s.asked.length], effort === 'high' ? ['medium', 'high', 2] : [effort, effort, 0])
    const fable = await talk({ model: FABLE, effort })
    assert.deepEqual([await fable.says('sonnet: list it'), await fable.says('fable: design it'), fable.asked.length], effort === 'high' ? ['medium', 'high', 2] : [effort, effort, 0])
    // Session routing took this one from Fable to Opus, where it has no more than the session.
    const moved = await talk({ model: FABLE, effort, options: always })
    await moved.begins('opus: design it')
    assert.deepEqual(await moved.goes(), ['opus', effort === 'high' ? 'medium' : effort])
  }
  for (const effort of ['medium', 'high']) assert.equal(await (await talk({ effort, options: { ...on, prompt_effort: 'off' } })).says('opus: design it'), effort)
  for (const options of [{ session_routing: 'off' }, { ...on, prompt_effort: 'off' }, { ...on, prompt_effort: 'yes' }, { ...on, routing_mode: 'off' }]) {
    const s = await talk({ options })
    assert.deepEqual([await s.says('sonnet: list it'), s.asked.length], ['xhigh', 0], JSON.stringify(options))
  }
})

test('every request of the turn that has its starting effort is lowered, and none that has another', async () => {
  const s = await talk()
  await s.begins('sonnet: list it')
  assert.deepEqual([await s.goes({ index: 0 }), await s.goes({ index: 1 }), await s.goes({ index: 2 })].map(([, level]) => level), ['medium', 'medium', 'medium'])
  // A message typed over it was never sorted, and from it on Claude Code takes a new effort in the same turn.
  await s.begins('sonnet: list it')
  await s.goes({ index: 0 })
  await s.prompt('and this', { kind: 'composer', turnId: 't2' })
  assert.equal((await s.goes({ index: 1 }))[1], 'xhigh')
  assert.equal(s.asked.length, 2)
  await s.ends()
  const low = await talk({ effort: 'medium' })
  await low.begins('sonnet: list it')
  await low.goes({ index: 0 })
  await low.prompt('and this', { kind: 'composer', turnId: 't1' })
  assert.equal((await low.goes({ index: 1 }))[1], 'xhigh', 'nothing sorted it, so it counts as hard')
  await s.begins('sonnet: list it')
  await s.goes({ index: 0 }, { usage: null })
  await s.prompt('<task-notification>done</task-notification>', { kind: 'task-notification', turnId: 't3' })
  assert.equal((await s.goes({ index: 1 }))[1], 'medium', 'an agent\'s report asks for nothing new')
  const other = await talk()
  await other.begins('sonnet: list it')
  await other.goes({ index: 0 }, { stopReason: 'end_turn', usage: null }) // nothing holds the turn's effort yet
  assert.equal((await other.goes({ index: 1, effort: 'high' }))[1], 'high')
  // One of another model, which a switch in mid-turn brings.
  const switched = await talk()
  await switched.begins('sonnet: list it')
  await switched.goes({ index: 0 }, { usage: null })
  switched.engine.model = FABLE
  await switched.fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', source: 'command', requested_model: 'fable', from_model: OPUS, to_model: FABLE }, async () => ({}))
  assert.equal((await switched.goes({ index: 1, model: FABLE, effort: 'high' }))[1], 'high')
})

test('the question that session_routing asks is the only one, and where that asks none the option asks it', async () => {
  const s = await talk({ options: always })
  await s.begins('sonnet: list it')
  assert.deepEqual([await s.goes(), s.asked.length], [['sonnet', 'medium'], 1])
  await s.ends()
  await s.begins('opus: design it')
  assert.deepEqual([await s.goes(), s.asked.length], [[OPUS, 'xhigh'], 2])
  await s.ends()
  // The conversation stays on Opus from here on, so routing asks nothing.
  await s.begins('sonnet: list it')
  assert.deepEqual([await s.goes(), s.asked.length], [[OPUS, 'medium'], 3])
  // Kept on Opus, a Fable session gives routing's question no name for ordinary work.
  const level = { effortLevel: 'xhigh' }
  const fable = await talk({ model: FABLE, options: always, settings: { user: { modelSettings: { [OPUS]: level, [FABLE]: level } } }, sorts: async (e: Dict) => ({ isAnswered: true, text: /design/.test(e.prompt) || !/- sonnet:/.test(e.system) ? 'opus' : 'sonnet', model: SONNET, usage: {} }) })
  assert.deepEqual([await fable.says('list it'), await fable.says('design it'), fable.asked.length], ['medium', 'xhigh', 2])
  await fable.begins('rename it')
  assert.deepEqual([await fable.goes(), fable.asked.length], [['opus', 'medium'], 4])
  // A level saved for Sonnet too would else hold there.
  const saved = await talk({ options: always, settings: { user: { modelSettings: { [SONNET]: { effortLevel: 'high' } } } } })
  assert.equal(await saved.says('sonnet: list it'), 'medium')
  // `auto` leaves the prompts to this option, also in a session at medium, and says nothing of itself there.
  for (const effort of ['medium', 'xhigh']) {
    const auto = await talk({ effort, options: { ...on, session_routing: 'auto' }, isInteractive: true })
    await auto.begins('sonnet: list it')
    assert.deepEqual([await auto.goes(), auto.asked.length], [[OPUS, 'medium'], 1])
    await auto.ends()
    await auto.begins('opus: design it')
    assert.deepEqual([await auto.goes(), auto.asked.length, auto.seen.logs], [[OPUS, 'xhigh'], 2, []], effort)
    assert.match((await auto.fire('command.run', { command: 'model-router', args: '' })).text, /Session routing is `auto`, which leaves your prompts to `prompt_effort`\. `always` would act in this session\./)
  }
  const without = await talk({ effort: 'medium', options: { session_routing: 'auto', prompt_effort: 'off' }, isInteractive: true })
  await without.begins('sonnet: list it')
  assert.deepEqual(await without.goes(), ['sonnet', 'medium'])
  // Where a hard prompt stays on the session's model under `always`, it gets the same, and one that moves gets no more than before.
  const both = await talk({ options: always, effort: 'medium' })
  await both.begins('sonnet: list it')
  assert.deepEqual(await both.goes(), ['sonnet', 'medium'])
  await both.ends()
  await both.begins('opus: design it')
  assert.deepEqual(await both.goes(), [OPUS, 'xhigh'])
})

test('a prompt that names a stronger model, or that a stronger one than the ordinary was found for, keeps the session\'s effort', async () => {
  const s = await talk()
  assert.equal(await s.says('sonnet: list it.\nUse opus for it.'), 'xhigh')
  const fable = await talk({ model: FABLE })
  assert.deepEqual([await fable.says('opus: design it'), await fable.says('sonnet: list it')], ['xhigh', 'medium'])
  const sonnet = await talk({ model: SONNET })
  assert.deepEqual([await sonnet.says('sonnet: list it'), await sonnet.says('haiku: look')], ['xhigh', 'medium'])
  // The words typed after a command name one, and not those of the command's file.
  const command = async (words: string) => {
    const s = await talk({ sorts: async () => ({ isAnswered: true, text: 'sonnet', model: SONNET, usage: {} }) })
    await s.loads('list', {}, { text: 'List it. Use opus where it is hard.' })
    return s.says('/list', {}, { start: s.typed('list', words) })
  }
  assert.deepEqual([await command('it'), await command('it. Use opus for it.')], ['medium', 'xhigh'])
  const haiku = await talk({ model: HAIKU })
  assert.deepEqual([await haiku.says('haiku: look'), haiku.asked.length], ['xhigh', 0], 'no weaker model, so the question has no choice')
  // With Opus as the only weaker one, a Fable session has none for ordinary work.
  const high = await talk({ model: FABLE, options: { ...on, min_tier: 'opus' } })
  assert.deepEqual([await high.says('opus: look'), high.asked.length], ['xhigh', 0])
  // A `haiku` older than 5.5 gets no prompt, and then nothing is ordinary in a Sonnet session.
  const old = await talk({ model: SONNET, env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-haiku-4-5' } })
  assert.deepEqual([await old.says('haiku: look'), old.asked.length], ['xhigh', 0])
  const blocked = await talk({ settings: { policy: { deniedModels: ['sonnet'] } } })
  assert.deepEqual([await blocked.says('haiku: look'), blocked.asked.length], ['xhigh', 0], 'Sonnet, which sorts, is blocked')
})

test('the question tells what the conversation was at, by the last prompt', async () => {
  const s = await talk()
  const at = () => /under way on (\w+)/.exec(s.asked.at(-1)!.system)?.[1]
  const seen = []
  for (const text of ['sonnet: list it', 'sonnet: go on', 'opus: design it', 'sonnet: list it']) { await s.says(text); seen.push(at()) }
  assert.deepEqual(seen, [undefined, 'sonnet', 'sonnet', 'opus'])
  // Work that wasn't sorted counts as hard, and so does what stands before a rewind. An agent's report leaves the work at hand.
  await s.says('opus: design it ultrathink')
  await s.says('sonnet: go on')
  assert.equal(at(), 'opus')
  await s.says('<task-notification>done</task-notification>', {}, { kind: 'task-notification' })
  await s.says('sonnet: go on')
  assert.equal(at(), 'sonnet')
  await s.begins('sonnet: go on')
  for (const index of [0, 1]) await s.goes({ index })
  await s.ends()
  await s.says('sonnet: go on')
  assert.equal(at(), 'sonnet', 'after a turn of two requests')
  await s.rewind({ rows: [...s.engine.messages] }); await s.rest()
  await s.says('sonnet: go on')
  assert.equal(at(), 'opus')
  // A message typed over a turn is never sorted either, nor is a prompt while the routing is off.
  for (const when of ['over a turn', 'as it is sorted', 'while off']) {
    const s: Awaited<ReturnType<typeof talk>> = await talk({ sorts: async () => { if (when === 'as it is sorted' && s.asked.length === 2) await s.prompt('design it', { turnId: 't2' }); return { isAnswered: true, text: 'sonnet', model: SONNET, usage: {} } } })
    await s.says('sonnet: list it')
    if (when === 'while off') {
      await s.fire('command.run', { command: 'model-router', args: 'off' })
      await s.says('opus: design it')
      await s.fire('command.run', { command: 'model-router', args: 'on' })
    } else {
      await s.begins('sonnet: list it')
      await s.goes({ index: 0 }, { usage: null })
      if (when === 'over a turn') await s.prompt('design it', { turnId: 't2' })
      await s.goes({ index: 1 })
      await s.ends()
    }
    await s.says('sonnet: go on')
    assert.match(s.asked.at(-1)!.system, /under way on opus/, when)
  }
  // Nothing tells after a resume, so it counts as hard work.
  const other = await talk()
  other.engine.messages.push({ role: 'user', text: 'x', toolUses: [] }, { role: 'assistant', text: 'y', toolUses: [] })
  await other.says('sonnet: list it')
  assert.match(other.asked[0]!.system, /under way on opus/)
})

test('the rows tell of a level that the person chose in this conversation, and of one they gave back', () => {
  const rows = (...texts: string[]) => texts.map((text, i) => ({ role: 'user', text, uuid: `u${i}` }))
  for (const [is, ...texts] of [
    [true, typedRow('xhigh')], [true, typedRow('XHIGH'), said('xhigh')], [true, typedRow(''), said('high', 'saved as your default for new sessions')], [true, typedRow('auto'), typedRow('max')],
    [true, '<local-command-stdout>Set model to `Opus 5.6 (default)` and saved as your default for new sessions with `high` effort</local-command-stdout>'],
    [false, typedRow('max'), said('max'), typedRow('auto'), '<local-command-stdout>Effort level set to auto</local-command-stdout>'],
    [undefined, typedRow('')], [undefined, typedRow('ultracode off')], [undefined, typedRow('status')], [undefined, `It says ${said('high')}`], [undefined, '<local-command-stdout>Set model to `Opus 5.6` and saved as your default for new sessions</local-command-stdout>'], [undefined],
  ] as [boolean | undefined, ...string[]][]) {
    const level = pickIn(rows(...texts)) // null where they gave it back
    assert.equal(level === undefined ? undefined : level !== null, is, texts.join('|'))
  }
  assert.equal(pickIn(rows(typedRow('max'), typedRow(''), said('high'))), 'high')
  assert.equal(pickIn([{ role: 'assistant', text: typedRow('max') }]), undefined)
})

test('a level typed with /effort stands, at a terminal, in -p, after /clear and after a resume, until they give it back', async () => {
  for (const guard of [false, true]) for (const answer of [undefined, null]) {
    const s = await talk({ guard })
    assert.equal(await s.says('sonnet: list it'), 'medium')
    await s.types('xhigh', answer)
    assert.deepEqual([await s.says('sonnet: list it'), await s.says('sonnet: more')], ['xhigh', 'xhigh'])
    await s.clear(); await s.rest()
    assert.equal(await s.says('sonnet: list it'), 'xhigh', 'after /clear')
    await s.types('auto', null)
    assert.equal(await s.says('sonnet: list it'), 'medium', 'given back')
    assert.equal(s.asked.length, 2)
    // Of the picker of a bare /effort, whose answer no event brings under Claude Code's guard.
    await s.types('')
    assert.equal(await s.says('sonnet: list it'), 'medium', 'closed with no level')
    await s.types('', said('xhigh'))
    assert.equal(await s.says('sonnet: list it'), 'xhigh', 'picked')
    // Of the menu of /model, which the guard hides too.
    const wound = await talk({ guard: true })
    await wound.types('auto', null)
    await wound.rewind({ rows: [...wound.engine.messages] }); await wound.rest()
    assert.equal(await wound.says('sonnet: list it'), 'medium')
    wound.engine.model = FABLE
    wound.row('<local-command-stdout>Set model to `It` for this session only with `xhigh` effort</local-command-stdout>')
    assert.deepEqual([await wound.says('sonnet: list it'), await wound.says('sonnet: list it')], ['xhigh', 'xhigh'], 'after a rewind')
    for (const model of [OPUS, FABLE]) for (const isCleared of [false, true]) {
      const menu = await talk({ guard: true })
      await menu.types('auto', null)
      if (isCleared) { await menu.clear(); await menu.rest() }
      assert.equal(await menu.says('sonnet: list it'), 'medium')
      menu.engine.model = model
      menu.row('<local-command-stdout>Set model to `It` for this session only with `xhigh` effort</local-command-stdout>')
      assert.deepEqual([await menu.says('sonnet: list it'), await menu.says('sonnet: list it')], ['xhigh', 'xhigh'], `${model} ${isCleared}`)
    }
  }
  // A new process has only the rows.
  const next = await talk()
  next.row(typedRow('xhigh')); next.row(said('xhigh'))
  assert.deepEqual([await next.says('sonnet: list it'), next.asked.length], ['xhigh', 0])
  await next.clear(); await next.rest()
  assert.equal(await next.says('sonnet: list it'), 'xhigh', 'also once a /clear took them away')
  // A /clear before the first prompt takes the rows away too.
  const cleared = await talk()
  cleared.row(typedRow('xhigh')); cleared.row(said('xhigh'))
  await cleared.clear(); await cleared.rest()
  assert.equal(await cleared.says('sonnet: list it'), 'xhigh', 'cleared at once')
  // One for that session alone is gone in the next, which is back at the saved one. A list can hold a level lower than the one they chose.
  for (const [chosen, settings, level] of [['high', {}, 'medium'], ['max', {}, 'medium'], ['max', { maxEffortLevel: 'xhigh' }, 'xhigh']] as const) for (const isCleared of [false, true]) {
    const back = await talk({ settings: { user: { modelSettings: { [OPUS]: { effortLevel: 'xhigh' } }, ...settings } } })
    back.row(typedRow('')); back.row(said(chosen))
    if (!isCleared) assert.match(await back.line() ?? '', level === 'medium' ? /an ordinary prompt runs at `medium`/ : /You chose the effort/, chosen)
    if (isCleared) { await back.clear(); await back.rest() }
    assert.equal(await back.says('sonnet: list it'), level, `${chosen}, cleared: ${isCleared}`)
  }
  // One they saved for their own model stands too where a resume put the session on the weaker one that the conversation was on, with an effort of its own.
  for (const options of [always, on]) for (const level of ['low', 'high']) {
    const moved = await talk({ options, begin: false, model: SONNET, effort: 'medium', settings: { user: { modelSettings: { [OPUS]: { effortLevel: level } } } } })
    for (const text of ['x', typedRow(level), said(level, 'saved as your default for new sessions')]) moved.row(text)
    await moved.state.set('model-router.book', { stay: { on: 'sonnet', own: OPUS } })
    await moved.fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', from_model: OPUS, to_model: SONNET, source: 'resume' }, async () => ({}))
    await moved.fire('session.start', { cwd: '/repo', surface: null, isInteractive: false })
    for (const text of ['opus: design it', 'sonnet: list it']) {
      await moved.begins(text)
      assert.deepEqual(await moved.goes(), [OPUS, level], `${options.session_routing}, ${text}`)
      await moved.ends()
    }
  }
  // Where the rows can't be read, nothing tells whose it is.
  const shut = await talk()
  shut.$.session.messages = async () => ({ deny: 'no' })
  assert.deepEqual([await shut.says('sonnet: list it'), shut.asked.length], ['xhigh', 0])
  // Where something fails, the request still goes where session_routing has it.
  const failing = await talk({ options: always, settings: { user: { modelSettings: { [SONNET]: { effortLevel: 'high' } } } } })
  const read = failing.$.session.messages
  failing.$.session.messages = async (e: Dict = {}) => { if (e.as === 'api') throw new Error('no'); return read(e) }
  await failing.begins('sonnet: list it')
  assert.deepEqual(await failing.goes(), ['sonnet', 'high'])
  // Typed over a turn that it leaves at the same level.
  const same = await talk()
  await same.begins('sonnet: list it')
  await same.goes({ index: 0 }, { usage: null })
  await same.types('xhigh')
  assert.equal((await same.goes({ index: 1 }))[1], 'xhigh')
})

test('a level that changed while the session was open is the person\'s, whatever changed it, and one from a setting, a flag or a variable isn\'t', async () => {
  const s = await talk({ effort: 'medium' })
  await s.says('sonnet: list it')
  s.engine.effort = 'xhigh' // a key, an app's control or its picker
  assert.deepEqual([await s.says('sonnet: list it'), await s.says('sonnet: more'), s.asked.length], ['xhigh', 'xhigh', 1])
  // A key before the first prompt shows in the logo alone.
  const key = await talk()
  await key.logo('Opus 5.6')
  await key.logo('Opus 5.6 with xhigh effort')
  assert.equal(await key.says('sonnet: list it'), 'xhigh')
  // A saved level of another model.
  const model = await talk()
  await model.logo('Sonnet 5.6')
  await model.logo('Opus 5.6 with xhigh effort')
  assert.equal(await model.says('sonnet: list it'), 'medium')
  for (const how of [{ settings: { user: { modelSettings: { [OPUS]: { effortLevel: 'xhigh' } } } } }, { settings: { flag: { effortLevel: 'xhigh' } } }, { env: { CLAUDE_CODE_EFFORT_LEVEL: 'xhigh' } }]) assert.equal(await (await talk(how)).says('sonnet: list it'), 'medium', JSON.stringify(how))
})

test('a level that they chose stands through a /clear, a rewind, a resume and a reload of the mod, whatever told of it', async () => {
  const list = 'sonnet: list it'
  const cleared = async (s: Awaited<ReturnType<typeof talk>>) => { await s.clear(); await s.rest() }
  const typed = await talk()
  await typed.says(list)
  await typed.types('xhigh')
  await cleared(typed) // with no prompt since
  assert.equal(await typed.says(list), 'xhigh')
  await typed.types('auto', null)
  await cleared(typed)
  assert.equal(await typed.says(list), 'medium', 'given back just before a /clear')
  // Of the picker of /model, and with a word in the next prompt that sets its effort.
  const picked = await talk()
  await picked.fire('session.append', { door: 'command', uuid: 'u', message: { type: 'user', role: 'user', content: [{ type: 'text', text: '<local-command-stdout>Set model to `Opus 5.6` for this session only with `xhigh` effort</local-command-stdout>' }] } })
  await picked.says(`${list} ultrathink`)
  await cleared(picked)
  assert.equal(await picked.says(list), 'xhigh')
  // An older `auto` that a rewind or /resume brings back gives nothing back.
  const back = await talk()
  await back.types('max'); await back.types('auto', null)
  assert.equal(await back.says(list), 'medium')
  const [rows, id] = [[...back.engine.messages], back.engine.id]
  await back.types('xhigh')
  await back.says(list)
  await back.rewind({ rows }); await back.rest()
  assert.equal(await back.says(list), 'xhigh', 'a rewind')
  await cleared(back)
  await back.resume(id); await back.rest()
  assert.equal(await back.says(list), 'xhigh', 'a resume')
  // An option that changes loads the mod again.
  const key = await talk({ effort: 'high' })
  await key.says(list)
  key.engine.effort = 'xhigh'
  await key.says(list)
  await cleared(key)
  await key.reload(); await key.rest()
  assert.equal(await key.says(list), 'xhigh', 'a reload')
  for (const [first, second] of [[{ ...on, prompt_effort: 'off' }, undefined], [on, 'off']] as const) {
    const s = await talk({ options: first, effort: 'high' })
    if (second) await s.fire('command.run', { command: 'model-router', args: second })
    await s.says(list)
    s.engine.effort = 'xhigh' // which nothing tells of
    await s.says(list)
    if (second) await s.fire('command.run', { command: 'model-router', args: 'on' })
    else { await s.reload(on); await s.rest() }
    assert.equal(await s.says(list), 'xhigh', `changed while the option or the routing was off: ${second}`)
  }
  // Once given back it stays so, also after a rewind to before that.
  const given = await talk()
  await given.types('xhigh')
  const before = [...given.engine.messages]
  await given.types('auto', null)
  await given.rewind({ rows: before }); await given.rest()
  assert.equal(await given.says(list), 'medium')
  // Of the menu of /model, after `auto` and right before the option is on.
  const menu = await talk({ options: { ...on, prompt_effort: 'off' } })
  await menu.types('auto', null)
  const text = '<local-command-stdout>Set model to `Opus 5.6` for this session only with `xhigh` effort</local-command-stdout>'
  menu.row(text, { uuid: 'u' })
  await menu.fire('session.append', { door: 'command', uuid: 'u', message: { type: 'user', role: 'user', content: [{ type: 'text', text }] } })
  await menu.reload(on); await menu.rest()
  assert.equal(await menu.says(list), 'xhigh')
  // By /resume the rows of another conversation come back: they count, but not once `auto` was typed.
  for (const isGiven of [false, true]) {
    const s = await talk()
    const first = s.engine.id
    await cleared(s)
    s.row(typedRow('xhigh'))
    const { id } = s.engine
    await s.resume(first); await s.rest()
    if (isGiven) await s.types('auto', null)
    assert.equal(await s.says(list), 'medium')
    await s.resume(id); await s.rest()
    assert.equal(await s.says(list), isGiven ? 'medium' : 'xhigh')
  }
  // An app's control, set with the option still off, and right after a /clear.
  const control = await talk({ options: { ...on, prompt_effort: 'off' } })
  await control.flags('xhigh')
  await control.says(list)
  await control.flags('max'); await control.flags('xhigh')
  await control.reload(on); await control.rest()
  assert.equal(await control.says(list), 'xhigh')
  const after = await talk()
  await after.flags('xhigh')
  await after.says(list)
  await cleared(after)
  await after.flags('max'); await after.flags('xhigh')
  assert.equal(await after.says(list), 'xhigh')
  // After `auto` and a /clear nothing else tells that the session has begun.
  const cleaned = await talk()
  await cleaned.says(list)
  await cleaned.types('auto', null)
  await cleared(cleaned)
  await cleaned.flags('xhigh')
  assert.equal(await cleaned.says(list), 'xhigh')
  // The control gives it back too, and leaves no row of that.
  const gives = await talk()
  await gives.flags('high')
  await gives.says(list)
  await gives.types('xhigh')
  await gives.flags(undefined)
  assert.equal(await gives.says(list), 'medium')
  // It can also be the one that turns this one on.
  const late = await talk({ options: { ...on, prompt_effort: 'off' }, effort: 'high' })
  await late.logo('Opus 5.6 with high effort')
  await late.logo('Opus 5.6 with xhigh effort')
  late.engine.effort = 'xhigh'
  await late.says(list)
  await late.reload(on); await late.rest()
  assert.equal(await late.says(list), 'xhigh')
})

test('a level that they chose and took back to the one before stands too, and so does one that comes with another model', async () => {
  const list = 'sonnet: list it'
  const key = await talk()
  await key.says(list)
  for (const effort of ['max', 'xhigh']) { key.engine.effort = effort; assert.equal(await key.says(list), effort) }
  assert.equal(await key.says(list), 'xhigh')
  // Before commands alone, whose first can have set it itself.
  const commands = await talk({ effort: 'high', sorts: async () => ({ isAnswered: true, text: 'sonnet', model: SONNET, usage: {} }) })
  await commands.says(list)
  commands.engine.effort = 'xhigh'
  for (const nth of [1, 2]) {
    await commands.loads('fix')
    assert.equal(await commands.says(list, {}, { start: commands.typed('fix') }), 'xhigh', `command ${nth}`)
  }
  assert.equal(await commands.says(list), 'xhigh')
  // Of an app's control, between two prompts.
  const app = await talk()
  await app.flags('xhigh') // as the session began with
  assert.equal(await app.says(list), 'medium')
  await app.flags('max'); await app.flags('xhigh')
  assert.equal(await app.says(list), 'xhigh')
  await app.types('auto')
  await app.flags('max'); await app.flags('xhigh') // before a next prompt shows what `auto` gave
  assert.equal(await app.says(list), 'xhigh')
  const other = await talk({ model: FABLE, effort: 'high' })
  await other.says(list)
  Object.assign(other.engine, { model: OPUS, effort: 'xhigh' })
  await other.fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', source: 'sdk', requested_model: OPUS, from_model: FABLE, to_model: OPUS }, async () => ({}))
  await other.flags('xhigh')
  assert.equal(await other.says(list), 'xhigh')
  // The one that another model has is none of theirs, nor one that a skill or `ultrathink` set for one turn.
  const model = await talk({ sorts: async () => ({ isAnswered: true, text: 'sonnet', model: SONNET, usage: {} }) })
  await model.says(list)
  Object.assign(model.engine, { model: FABLE, effort: 'high' })
  await model.fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', source: 'command', requested_model: 'fable', from_model: OPUS, to_model: FABLE }, async () => ({}))
  await model.loads('fix')
  assert.equal(await model.says(list, {}, { start: model.typed('fix') }), 'medium', 'also in a command')
  assert.equal(await model.says(list), 'medium')
  const own = await talk()
  await own.begins(list)
  await own.goes({ index: 0 }, { usage: null })
  await own.goes({ index: 1, effort: 'max' }) // as with a skill of Claude Code's own
  await own.ends()
  assert.equal(await own.says(list), 'medium')
  const skill = await talk()
  await skill.says(list)
  await skill.loads('deep', { effort: 'max' })
  await skill.says(list, { effort: 'max' }, { start: skill.typed('deep') })
  assert.equal(await skill.says(list), 'medium')
  await skill.loads('own') // one of Claude Code's own that doesn't say so, such as /team-onboarding
  await skill.says(list, { effort: 'low' }, { start: skill.typed('own') })
  assert.equal(await skill.says(list), 'medium')
  await skill.says(`${list} ultrathink`, { effort: 'max' })
  assert.equal(await skill.says(list), 'medium')
  // The logo tells of the level before the next request, and of `auto` while /effort runs.
  const logo = await talk()
  await logo.logo('Opus 5.6 with xhigh effort')
  await logo.begins(list)
  await logo.goes({ index: 0 }, { usage: null })
  await logo.logo('Opus 5.6 with max effort'); await logo.logo('Opus 5.6 with xhigh effort')
  assert.equal((await logo.goes({ index: 1 }))[1], 'xhigh')
  await logo.fire('command.run', { command: 'effort', args: 'auto' }, async () => { await logo.logo('Opus 5.6'); return { text: '' } })
  logo.row(typedRow('auto'))
  assert.equal(await logo.says(list), 'medium')
})

test('what the person does while a prompt is sorted counts for its request', async () => {
  const during = async (does: (s: Dict) => unknown) => {
    const s: Awaited<ReturnType<typeof talk>> = await talk({ sorts: async () => { await does(s); return { isAnswered: true, text: 'sonnet', model: SONNET, usage: {} } } })
    return s.says('sonnet: list it')
  }
  assert.equal(await during(() => {}), 'medium')
  assert.equal(await during(s => s.types('xhigh')), 'xhigh')
  const early = await talk()
  const read = early.$.session.messages
  early.$.session.messages = async (how: Dict = {}) => {
    const rows = await read(how)
    if (how.last) await early.fire('command.run', { command: 'effort', args: 'xhigh' }, async () => ({ text: '' }))
    return rows
  }
  assert.equal(await early.says('sonnet: list it'), 'xhigh', 'while the rows are read')
  assert.equal(await during(s => s.fire('command.run', { command: 'model-router', args: 'off' })), 'xhigh')
  assert.equal(await during(s => s.prompt('and design it', { turnId: 't1' })), 'xhigh')
})

test('a prompt that was stopped before it was sorted has the next one sorted by its own words', async () => {
  const s = await talk()
  await s.begins('opus: design it')
  const read = s.$.session.messages
  let goOn = (): void => {}
  s.$.session.messages = async (how: Dict = {}) => { if (how.last) await new Promise<void>(done => { goOn = done }); return read(how) }
  const old = s.goes()
  await new Promise(done => setTimeout(done, 20))
  s.$.session.messages = read
  await s.begins('sonnet: list it')
  goOn()
  assert.equal((await old)[1], 'xhigh')
  assert.equal(s.asked.length, 0)
  assert.equal((await s.goes())[1], 'medium')
})

test('a session at medium gets xhigh for a plan, for ultracode and for what nobody typed, and never more than a limit on the effort', async () => {
  const at = async (how: Dict, text = 'opus: design it', before: (s: Awaited<ReturnType<typeof talk>>) => unknown = () => {}, more: Dict = {}) => { const s = await talk({ effort: 'medium', ...how }); await before(s); return s.says(text, {}, more) }
  assert.equal(await at({}, 'sonnet: list it', s => s.state.set('engine.mode', 'plan')), 'xhigh')
  assert.equal(await at({}, 'sonnet: list it', s => s.row('<system-reminder>\nUltracode is on: do it well.\n</system-reminder>', { isBeside: true })), 'xhigh')
  assert.equal(await at({}, '<task-notification>done</task-notification>', undefined, { kind: 'task-notification' }), 'xhigh')
  assert.equal(await at({ sorts: async () => ({ isAnswered: false, reason: 'aborted' }) }), 'xhigh')
  for (const [maxEffortLevel, hard, ordinary] of [['high', 'high', 'medium'], ['medium', 'medium', 'medium'], ['low', 'low', 'low']] as const) for (const whose of ['policy', 'user']) {
    const how = { effort: maxEffortLevel === 'low' ? 'low' : 'medium', settings: { [whose]: { maxEffortLevel } } }
    assert.deepEqual([await at(how), await at(how, 'sonnet: list it')], [hard, ordinary], `${whose} ${maxEffortLevel}`)
  }
  // What keeps the option from acting keeps it from this too.
  for (const how of [{ settings: { policy: { effortLevel: 'medium' } } }, { settings: { policy: { lockedEffortLevel: 'medium' } } }, { model: 'claude-opus-5' }, { env: { CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS: '1' } }, { settings: { policy: { deniedModels: ['sonnet'] } } }, { model: FABLE, options: { ...on, min_tier: 'opus' } }]) assert.equal(await at(how), 'medium', JSON.stringify(how))
  assert.equal(await at({}, undefined, s => s.types('medium')), 'medium', 'they chose it')
  assert.equal(await (await talk({ env: { CLAUDE_CODE_EFFORT_LEVEL: 'auto' } })).says('opus: design it', { effort: undefined }), undefined, 'Claude Code sends none')
  // An answer that a safety classifier stopped: the next request goes out as it came.
  const s = await talk({ effort: 'medium' })
  await s.begins('opus: design it')
  assert.equal((await s.goes({ index: 0 }, { stopReason: 'refusal' }))[1], 'xhigh')
  assert.equal((await s.goes({ index: 0 }))[1], 'medium')
})

test('ultrathink, ultracode, a skill with an effort and what an organization set stay as they are', async () => {
  const is = async (how: Dict, text = 'sonnet: list it', before: (s: Awaited<ReturnType<typeof talk>>) => unknown = () => {}) => { const s = await talk(how); await before(s); return [await s.says(text), s.asked.length] }
  const kept = ['xhigh', 0]
  assert.deepEqual(await is({}, 'sonnet: list it ultrathink'), kept)
  assert.deepEqual(await is({}, 'sonnet: list it ultracode'), kept)
  const reminder = (word: string) => (s: Dict) => s.row(`<system-reminder>\nUltracode is ${word}: do it well.\n</system-reminder>`, { isBeside: true })
  assert.deepEqual(await is({}, undefined, reminder('on')), kept)
  assert.deepEqual(await is({}, undefined, s => { reminder('on')(s); reminder('off')(s) }), ['medium', 1])
  const says = (role: string, text: string) => (s: Dict) => s.engine.messages.push({ role, text, toolUses: [], isBeside: true })
  assert.deepEqual(await is({}, undefined, says('user', 'How do I know whether Ultracode is on: by a sign?')), ['medium', 1])
  assert.deepEqual(await is({}, undefined, s => { reminder('on')(s); says('assistant', 'Ultracode is off: by default.')(s) }), kept)
  for (const policy of [{ lockedEffortLevel: 'xhigh' }, { effortLevel: 'xhigh' }, { modelSettings: { [OPUS]: { effortLevel: 'xhigh' } } }, { env: { CLAUDE_CODE_EFFORT_LEVEL: 'xhigh' } }]) assert.deepEqual(await is({ settings: { policy }, env: policy.env ?? {} }), kept, JSON.stringify(policy))
  assert.deepEqual(await is({ settings: { policy: { maxEffortLevel: 'xhigh' } } }), ['medium', 1])
  const skill = await talk()
  await skill.begins('sonnet: list it')
  await skill.goes({ index: 0 })
  await skill.tool('Skill', { skill: 'deep' }, { run: async () => { await skill.loads('deep', { effort: 'max' }) } })
  assert.equal((await skill.goes({ index: 1, effort: 'max' }))[1], 'max')
  const typed = await talk()
  await typed.loads('deep', { effort: 'xhigh' })
  assert.deepEqual([await typed.says('sonnet: list it', {}, { start: typed.typed('deep') }), typed.asked.length], kept)
  const named = await talk()
  await named.loads('deep', { model: 'opus' })
  assert.deepEqual([await named.says('sonnet: list it', {}, { start: named.typed('deep') }), named.asked.length], kept)
})

test('a plan, a turn that nobody typed and an agent\'s own session keep the session\'s effort', async () => {
  const plan = await talk()
  plan.state.set('engine.mode', 'plan')
  assert.deepEqual([await plan.says('sonnet: list it'), plan.asked.length], ['xhigh', 0])
  // Plan mode that begins in mid-turn changes nothing: Claude Code keeps the turn's effort then.
  const later = await talk()
  await later.begins('sonnet: list it')
  await later.goes({ index: 0 })
  later.state.set('engine.mode', 'plan')
  assert.equal((await later.goes({ index: 1 }))[1], 'medium')
  const report = await talk()
  assert.deepEqual([await report.says('<task-notification>done</task-notification>', {}, { kind: 'task-notification' }), report.asked.length], ['xhigh', 0])
  // One that comes after a prompt goes on with its work.
  for (const effort of ['medium', 'xhigh']) for (const [text, level] of [['sonnet: list it', 'medium'], ['opus: design it', 'xhigh']] as const) {
    const s = await talk({ effort })
    await s.says(text)
    const report = () => s.says('<task-notification>done</task-notification>', {}, { kind: 'task-notification' })
    assert.deepEqual([await report(), await report(), s.asked.length], [level, level, 1], `${effort}, ${text}`)
    s.state.set('engine.mode', 'plan')
    assert.equal(await report(), 'xhigh', 'in plan mode')
  }
  const agent = await talk()
  agent.$.session.info = async () => ({ agentType: 'reviewer' })
  await agent.starts()
  assert.deepEqual([await agent.says('sonnet: list it'), agent.asked.length], ['xhigh', 0])
})

test('a model that would lose its prompt cache keeps the session\'s effort', async () => {
  for (const model of ['claude-opus-4-8', 'claude-opus-5', 'my-own-model']) {
    const s = await talk({ model })
    assert.deepEqual([await s.says('sonnet: list it'), s.asked.length], ['xhigh', 0], model)
  }
  const s = await talk({ env: { CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS: '1' } })
  assert.deepEqual([await s.says('sonnet: list it'), s.asked.length], ['xhigh', 0])
  // At a cloud provider only a variable tells which version an alias runs.
  for (const [version, level] of [[{}, 'xhigh'], [{ ANTHROPIC_DEFAULT_OPUS_MODEL: OPUS }, 'medium']] as const) {
    const cloud = await talk({ model: 'opus', env: { CLAUDE_CODE_USE_BEDROCK: '1', ANTHROPIC_DEFAULT_SONNET_MODEL: SONNET, ...version } })
    assert.equal(await cloud.says('sonnet: list it'), level)
  }
  // It goes by the model that the request goes to.
  const older = 'claude-sonnet-5'
  const moved = await talk({ options: always, env: { ANTHROPIC_DEFAULT_SONNET_MODEL: older }, settings: { user: { modelSettings: { [older]: { effortLevel: 'high' } } } }, sorts: async () => ({ isAnswered: true, text: 'sonnet', model: older, usage: {} }) })
  await moved.begins('list it')
  assert.deepEqual(await moved.goes(), ['sonnet', 'high'])
})

test('an organization with a HIPAA configuration keeps the session\'s effort, from the moment that Claude Code knows of it', async () => {
  const under = async (dataRules: string[] | undefined, how: Dict = {}) => { const s = await talk(how); s.engine.dataRules = dataRules; return s }
  for (const options of [on, { ...on, session_routing: 'auto' }]) {
    const s = await under(['zdr', 'hipaa'], { options })
    assert.deepEqual([await s.says('sonnet: list it'), await s.says('opus: design it'), await s.says('sonnet: more'), s.asked.length], ['xhigh', 'xhigh', 'xhigh', 0])
  }
  const low = await under(['hipaa'], { effort: 'medium' })
  assert.deepEqual([await low.says('opus: design it'), low.asked.length], ['medium', 0])
  // Not known is what a gateway and every cloud provider leave it at, and there the cache stays.
  for (const rules of [undefined, [], ['zdr'], ['a new one']]) assert.equal(await (await under(rules)).says('sonnet: list it'), 'medium', JSON.stringify(rules))
  // The policy can come while Sonnet sorts, or once the conversation has begun.
  const late = await talk({ sorts: async () => { late.engine.dataRules = ['hipaa']; return { isAnswered: true, text: 'sonnet', model: SONNET, usage: {} } } })
  late.engine.dataRules = undefined
  assert.equal(await late.says('list it'), 'xhigh')
  const later = await talk()
  await later.begins('sonnet: list it')
  const first = await later.goes({ index: 0 })
  later.engine.dataRules = ['hipaa']
  assert.deepEqual([first[1], (await later.goes({ index: 1 }))[1]], ['medium', 'xhigh'])
  await later.ends()
  assert.deepEqual([await later.says('sonnet: more'), later.asked.length], ['xhigh', 1])
})

test('nothing is set after an answer that was stopped, and the next prompt is lowered again', async () => {
  const s = await talk()
  await s.begins('sonnet: list it')
  assert.equal((await s.goes({ index: 0 }, { stopReason: 'refusal' }))[1], 'medium')
  assert.deepEqual([(await s.goes({ index: 0 }))[1], (await s.goes({ index: 1 }))[1]], ['xhigh', 'xhigh'])
  await s.ends()
  assert.equal(await s.says('sonnet: more'), 'medium')
  const moved = await talk({ options: always, settings: { user: { modelSettings: { [SONNET]: { effortLevel: 'high' } } } } })
  await moved.begins('sonnet: list it')
  assert.deepEqual(await moved.goes({ index: 0 }, { stopReason: 'refusal' }), ['sonnet', 'medium'])
  assert.deepEqual(await moved.goes({ index: 0 }), [OPUS, 'xhigh'])
})

test('/model-router says what the option does with the next prompt, and why where that is nothing', async () => {
  const list = (s: Awaited<ReturnType<typeof talk>>) => s.says('sonnet: list it')
  const line = async (how: Dict = {}, before: (s: Awaited<ReturnType<typeof talk>>) => unknown = list): Promise<string | undefined> => {
    const s = await talk(how)
    await before(s)
    return s.line()
  }
  const acts = 'Prompt effort is `on`. On Opus an ordinary prompt runs at `medium` and any other at `xhigh`, whatever effort your session shows. `ultrathink`, a skill and your own `/effort` stand over that.'
  const saved = { settings: { user: { modelSettings: { [OPUS]: { effortLevel: 'xhigh' } } } } }
  assert.deepEqual([await line(saved, () => {}), await line(), await line({ options: always })], [acts, acts, acts])
  assert.equal(await line({ options: { ...on, prompt_effort: 'off' } }), undefined)
  assert.equal(await line({ options: { ...on, routing_mode: 'off' } }), undefined)
  assert.equal(await line({ effort: 'medium' }), acts)
  assert.equal(await line({ effort: 'max' }), acts.replace('`xhigh`', '`max`'))
  assert.equal(await line({ effort: 'medium', settings: { user: { maxEffortLevel: 'high' } } }), acts.replace('`xhigh`', '`high`'))
  assert.equal(await line({ model: SONNET, effort: 'medium' }), 'Prompt effort is `on`, which acts on Sonnet only above `medium` effort.')
  assert.equal(await line({ model: SONNET, effort: 'high' }), 'Prompt effort is `on`. On Sonnet an ordinary prompt runs at `medium` and any other at `high`. `ultrathink`, a skill and your own `/effort` stand over that.')
  const theirs = 'Prompt effort is `on`. You chose the effort of this conversation yourself, so the option leaves it alone until `/effort auto` or a new session.'
  assert.equal(await line({}, s => s.types('xhigh')), theirs)
  assert.equal(await line({}, async s => { await list(s); await s.types('max'); s.engine.effort = 'max'; await list(s) }), theirs)
  const nothing = (why: string, where = /prompt cache|organization|no effort level/.test(why) ? 'on Opus' : 'here') => `Prompt effort is \`on\`, but it leaves the effort of your prompts alone ${where}, since ${why}.`
  for (const [how, why] of [
    [{ model: 'claude-opus-5' }, 'this model can lose its prompt cache with each new one'], [{ env: { CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS: '1' } }, 'this model can lose its prompt cache with each new one'],
    [{ settings: { policy: { effortLevel: 'xhigh' } } }, 'your organization set it'], [{ settings: { policy: { deniedModels: ['sonnet'] } } }, 'Sonnet, which sorts them, is blocked'],
    [{ model: HAIKU }, 'no model weaker than Haiku is open'], [{ model: FABLE, options: { ...on, min_tier: 'opus' } }, 'no model weaker than Opus is open'], [{ model: 'my-own-model' }, "the name of this session's model doesn't tell which one it is"],
  ] as [Dict, string][]) assert.equal(await line(how), nothing(why), JSON.stringify(how))
  assert.equal(await line({}, async s => { s.engine.dataRules = ['hipaa']; await list(s) }), nothing('your organization has a HIPAA configuration, with which each new one loses the prompt cache', 'here'))
  const reminder = (s: Dict) => s.row('<system-reminder>\nUltracode is on: do it well.\n</system-reminder>', { isBeside: true })
  const hard = (why: string) => `Prompt effort is \`on\`. Each prompt runs at \`xhigh\` here as long as ${why}.`
  assert.equal(await line(saved, reminder), hard('ultracode is on, as it was at the last prompt'))
  assert.equal(await line({ effort: 'medium' }, async s => { await list(s); s.state.set('engine.mode', 'plan') }), hard('plan mode is on'))
  assert.equal(await line({}, async s => { await list(s); s.$.session.messages = async () => ({ deny: 'no' }) }), nothing("this conversation can't be read"))
  assert.equal(await line({}, s => { s.$.session.info = async () => ({ agentType: 'reviewer' }); return s.starts() }), nothing('this session runs as an agent'))
  for (const [word, before] of [['auto', () => {}], ['unset', async (s: Awaited<ReturnType<typeof talk>>) => { await s.says('sonnet: list it', { effort: undefined }) }]] as const) {
    assert.equal(await line({ env: { CLAUDE_CODE_EFFORT_LEVEL: word } }, before), nothing('Claude Code sends no effort level'))
  }
  // Known by an event alone, and by the rows alone.
  assert.equal(await line({}, async s => { await s.types('xhigh'); await s.clear(); await s.rest() }), theirs)
  assert.equal(await line(saved, s => s.row(typedRow('xhigh'))), theirs)
  // An organization's level that the person went above is none that holds them.
  assert.equal(await line({ settings: { policy: { effortLevel: 'high' } } }), acts)
  // What stands over the option on this model comes before their choice, which `/effort auto` couldn't undo.
  assert.equal(await line({ model: 'claude-opus-5' }, s => s.types('xhigh')), nothing('this model can lose its prompt cache with each new one'))
  assert.equal(await line({ model: HAIKU }, s => s.types('xhigh')), nothing('no model weaker than Haiku is open'))
  assert.equal(await line({}, async s => { await list(s); await s.types('status', null) }), acts)
  const other = await talk({ settings: { user: { modelSettings: { [FABLE]: { effortLevel: 'high' } } } } })
  await list(other)
  other.engine.model = FABLE
  await other.fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', source: 'command', requested_model: FABLE, from_model: OPUS, to_model: FABLE }, async () => ({}))
  assert.equal(await other.line(), 'Prompt effort is `on`. On Fable an ordinary prompt runs at `medium` and any other at `high`. `ultrathink`, a skill and your own `/effort` stand over that.')
  // Nobody chose an effort where the model changed and came back.
  const back = await talk()
  await list(back)
  for (const [from, to] of [[OPUS, FABLE], [FABLE, OPUS]]) await back.fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', source: 'sdk', requested_model: to, from_model: from, to_model: to }, async () => ({}))
  assert.notEqual(await back.line(), theirs)
  assert.equal(await back.says('sonnet: more'), 'medium')
  // What the sorting took shows in the usage, also where session routing never acted.
  assert.match((await back.fire('command.run', { command: 'model-router', args: 'usage' })).text, /^\*\*Your conversations over the last 7 days\*\* \(the record starts [\d-]+\)\n\nTheir prompts were sorted by 2 requests, with \d+ tokens on claude-sonnet-5-6\.\n\nThe session's own cost/)
  // The answer changes nothing of what the next prompt gets.
  const s = await talk()
  await s.fire('command.run', { command: 'model-router', args: '' })
  assert.deepEqual([await s.says('sonnet: list it'), await s.says('opus: design it')], ['medium', 'xhigh'])
})
