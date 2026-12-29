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
    return sorts ? sorts(e) : { isAnswered: true, text: /^(\w+):/.exec(e.prompt.split('<request>\n')[1])?.[1] ?? 'no idea', model: SONNET, usage: {} }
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
  const logo = (model: string) => s.fire('ui.render', { component: 'Welcome', props: { model, agent: null, isLive: true } })
  return { ...s, asked, row, begins, goes, ends, says, types, logo }
}

test('an ordinary prompt runs at medium and any other at the session\'s own effort, each after one question', async () => {
  for (const effort of ['high', 'xhigh', 'max']) {
    const s = await talk({ effort })
    assert.deepEqual([await s.says('sonnet: list it'), await s.says('opus: design it'), await s.says('haiku: look'), await s.says('fable: ?')], ['medium', effort, 'medium', effort])
    assert.equal(s.asked.length, 4)
  }
  const failing: [string, () => Promise<Dict>][] = [['fails', async () => ({ isAnswered: false, reason: 'api-error' })], ['too late', async () => ({ isAnswered: false, reason: 'aborted' })], ['refused', async () => { throw new Error('refused') }], ['unclear', async () => ({ isAnswered: true, text: 'sonnet or opus', model: SONNET, usage: {} })]]
  for (const [name, sorts] of failing) assert.equal(await (await talk({ sorts })).says('sonnet: list it'), 'xhigh', name)
})

test('a session at medium or low asks nothing and sends what it sent, and so does one with the option off', async () => {
  for (const effort of ['low', 'medium']) {
    const s = await talk({ effort })
    assert.deepEqual([await s.says('sonnet: list it'), await s.says('opus: design it'), s.asked.length], [effort, effort, 0])
  }
  for (const options of [{ session_routing: 'off' }, { ...on, prompt_effort: 'off' }, { ...on, prompt_effort: 'yes' }, { ...on, routing_mode: 'off' }]) {
    const s = await talk({ options })
    assert.deepEqual([await s.says('sonnet: list it'), s.asked.length], ['xhigh', 0], JSON.stringify(options))
  }
})

test('every request of the turn that has its starting effort is lowered, and none that has another', async () => {
  const s = await talk()
  await s.begins('sonnet: list it')
  assert.deepEqual([await s.goes({ index: 0 }), await s.goes({ index: 1 }), await s.goes({ index: 2 })].map(([, level]) => level), ['medium', 'medium', 'medium'])
  // A message typed over it changes nothing.
  await s.begins('sonnet: list it')
  await s.goes({ index: 0 })
  await s.prompt('and this', { kind: 'composer', turnId: 't2' })
  assert.equal((await s.goes({ index: 1 }))[1], 'medium')
  assert.equal(s.asked.length, 2)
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
  // A level saved for Sonnet too would else hold there.
  const saved = await talk({ options: always, settings: { user: { modelSettings: { [SONNET]: { effortLevel: 'high' } } } } })
  assert.equal(await saved.says('sonnet: list it'), 'medium')
  // `auto` leaves a session above medium alone, and says nothing of itself there.
  const auto = await talk({ options: { ...on, session_routing: 'auto' }, isInteractive: true })
  await auto.begins('sonnet: list it')
  assert.deepEqual([await auto.goes(), auto.asked.length], [[OPUS, 'medium'], 1])
  assert.deepEqual(auto.seen.logs, [])
})

test('a prompt that names a stronger model, or that a stronger one than the ordinary was found for, keeps the session\'s effort', async () => {
  const s = await talk()
  assert.equal(await s.says('sonnet: list it.\nUse opus for it.'), 'xhigh')
  const fable = await talk({ model: FABLE })
  assert.deepEqual([await fable.says('opus: design it'), await fable.says('sonnet: list it')], ['xhigh', 'medium'])
  const sonnet = await talk({ model: SONNET })
  assert.deepEqual([await sonnet.says('sonnet: list it'), await sonnet.says('haiku: look')], ['xhigh', 'medium'])
  const haiku = await talk({ model: HAIKU })
  assert.deepEqual([await haiku.says('haiku: look'), haiku.asked.length], ['xhigh', 0], 'no weaker model, so the question has no choice')
  const blocked = await talk({ settings: { policy: { deniedModels: ['sonnet'] } } })
  assert.deepEqual([await blocked.says('haiku: look'), blocked.asked.length], ['xhigh', 0], 'Sonnet, which sorts, is blocked')
})

test('the question tells what the conversation was at, by the last prompt', async () => {
  const s = await talk()
  const at = () => /under way on (\w+)/.exec(s.asked.at(-1)!.system)?.[1]
  const seen = []
  for (const text of ['sonnet: list it', 'sonnet: go on', 'opus: design it', 'sonnet: list it']) { await s.says(text); seen.push(at()) }
  assert.deepEqual(seen, [undefined, 'sonnet', 'sonnet', 'opus'])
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
  ] as [boolean | undefined, ...string[]][]) assert.equal(pickIn(rows(...texts))?.isLevel, is, texts.join('|'))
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
  }
  // A new process has only the rows.
  const next = await talk()
  next.row(typedRow('xhigh')); next.row(said('xhigh'))
  assert.deepEqual([await next.says('sonnet: list it'), next.asked.length], ['xhigh', 0])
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
  assert.deepEqual([await s.says('sonnet: list it'), await s.says('sonnet: more'), s.asked.length], ['xhigh', 'xhigh', 0])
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

test('ultrathink, ultracode, a skill with an effort and what an organization set stay as they are', async () => {
  const is = async (how: Dict, text = 'sonnet: list it', before: (s: Awaited<ReturnType<typeof talk>>) => unknown = () => {}) => { const s = await talk(how); await before(s); return [await s.says(text), s.asked.length] }
  const kept = ['xhigh', 0]
  assert.deepEqual(await is({}, 'sonnet: list it ultrathink'), kept)
  assert.deepEqual(await is({}, 'sonnet: list it ultracode'), kept)
  const reminder = (word: string) => (s: Dict) => s.row(`<system-reminder>\nUltracode is ${word}: do it well.\n</system-reminder>`, { isBeside: true })
  assert.deepEqual(await is({}, undefined, reminder('on')), kept)
  assert.deepEqual(await is({}, undefined, s => { reminder('on')(s); reminder('off')(s) }), ['medium', 1])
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
    return /^Prompt effort is .*$/m.exec((await s.fire('command.run', { command: 'model-router', args: '' })).text)?.[0]
  }
  const acts = 'Prompt effort is `on`: an ordinary prompt runs at `medium`, and a hard one at `xhigh`.'
  const saved = { settings: { user: { modelSettings: { [OPUS]: { effortLevel: 'xhigh' } } } } }
  assert.deepEqual([await line(saved, () => {}), await line(), await line({ options: always })], [acts, acts, acts])
  assert.equal(await line({ options: { ...on, prompt_effort: 'off' } }), undefined)
  assert.equal(await line({ options: { ...on, routing_mode: 'off' } }), undefined)
  assert.equal(await line({ effort: 'medium' }), 'Prompt effort is `on`, which acts only above `medium` effort.')
  const theirs = 'Prompt effort is `on`. You chose the effort of this conversation yourself, so no prompt changes it. The option acts again in your next session.'
  assert.equal(await line({}, s => s.types('xhigh')), theirs)
  assert.equal(await line({}, async s => { await list(s); await s.types('max'); s.engine.effort = 'max'; await list(s) }), theirs)
  const nothing = (why: string) => `Prompt effort is \`on\`, but no prompt changes the effort here, since ${why}.`
  for (const [how, why] of [
    [{ model: 'claude-opus-5' }, 'this model can lose its prompt cache with each new one'], [{ env: { CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS: '1' } }, 'this model can lose its prompt cache with each new one'],
    [{ settings: { policy: { effortLevel: 'xhigh' } } }, 'your organization set it'], [{ settings: { policy: { deniedModels: ['sonnet'] } } }, 'Sonnet, which sorts them, is blocked'],
    [{ model: HAIKU }, 'no model weaker than Haiku is open'], [{ model: 'my-own-model' }, "the name of this session's model doesn't tell which one it is"],
  ] as [Dict, string][]) assert.equal(await line(how), nothing(why), JSON.stringify(how))
  // The answer changes nothing of what the next prompt gets.
  const s = await talk()
  await s.fire('command.run', { command: 'model-router', args: '' })
  assert.deepEqual([await s.says('sonnet: list it'), await s.says('opus: design it')], ['medium', 'xhigh'])
})
