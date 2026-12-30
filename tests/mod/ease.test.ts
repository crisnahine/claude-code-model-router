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

/** Whether a question is the one on the effort, which only an Opus session has, and none on the model. */
const onEffort = ({ system }: Dict): boolean => /^You choose the effort/.test(system)
const answers = (text: string) => ({ isAnswered: true, text, model: SONNET, usage: { input_tokens: 9 } })

/** What Sonnet answers on the effort where a prompt here names a model alone: medium for ordinary work, xhigh for hard work. */
const LEVEL: Record<string, string> = { haiku: 'medium', sonnet: 'medium', opus: 'xhigh', fable: 'xhigh' }

/** A session at `effort`, at a terminal, whose prompts name what they are sorted to: the model as in "sonnet: list it", the level as in "high: mend it", or both as in "opus high: mend it". */
async function talk({ options = on, effort = 'xhigh', sorts, ...how }: Dict = {}) {
  const s = await play({ options, effort, isInteractive: true, ...how })
  const asked: Dict[] = []
  s.engine.sorts = async (e: Dict) => {
    asked.push(e)
    const words = /^([\w ]+):/.exec(e.prompt.split('<request>\n')[1])?.[1]!.split(' ') ?? []
    const said: Dict = sorts ? await sorts(e) : answers((onEffort(e) ? words.at(-1) : words[0]) ?? 'no idea')
    return onEffort(e) && said.isAnswered ? { ...said, text: LEVEL[said.text] ?? said.text } : said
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

test('in an Opus session each prompt runs at the level that Sonnet names, whatever the session has, after one question', async () => {
  const each = ['medium: list it', 'high: mend it', 'xhigh: find out why it hangs', 'medium: look']
  for (const model of [OPUS, 'opus']) for (const effort of ['low', 'medium', 'high', 'xhigh', 'max']) {
    const s = await talk({ model, effort })
    const went = []
    for (const text of each) went.push(await s.says(text))
    assert.deepEqual(went, ['medium', 'high', effort === 'max' ? 'max' : 'xhigh', 'medium'], `${model} ${effort}`)
    assert.deepEqual([s.asked.length, s.asked.every(onEffort)], [4, true])
  }
  // The person's own words name a model, and Sonnet the effort.
  assert.equal(await (await talk()).says('high: list it.\nUse opus for it.'), 'high')
})

test('where the level doesn\'t come, comes too late or is unclear, the prompt runs at the session\'s own', async () => {
  const failing: [string, () => Promise<Dict>][] = [['fails', async () => ({ isAnswered: false, reason: 'api-error' })], ['too late', async () => ({ isAnswered: false, reason: 'aborted' })], ['refused', async () => { throw new Error('refused') }],
    ...['medium or high', 'low', 'max', 'none', '', 'I would say high', 'not medium'].map((text): [string, () => Promise<Dict>] => [text, async () => answers(text)])]
  for (const effort of ['medium', 'high', 'xhigh']) for (const [name, sorts] of failing) {
    const s = await talk({ effort, sorts })
    assert.deepEqual([await s.says('list it'), await s.says('<task-notification>done</task-notification>', {}, { kind: 'task-notification' })], [effort, effort], `${name}, ${effort}`)
  }
  for (const text of ['High', '**high**', ' high.\n', '`high`']) assert.equal(await (await talk({ sorts: async () => answers(text) })).says('mend it'), 'high', text)
})

test('in `claude -p` no prompt gets more than the session\'s own level, on any model, and at `medium` nothing is asked', async () => {
  const each = ['medium: list it', 'high: mend it', 'xhigh: why does it hang']
  for (const [effort, went, count] of [['low', ['low', 'low', 'low'], 0], ['medium', ['medium', 'medium', 'medium'], 0], ['high', ['medium', 'high', 'high'], 3], ['xhigh', ['medium', 'high', 'xhigh'], 3], ['max', ['medium', 'high', 'max'], 3]] as const) {
    const s = await talk({ effort, isInteractive: false, args: 'claude -p' })
    assert.deepEqual([[await s.says(each[0]!), await s.says(each[1]!), await s.says(each[2]!)], s.asked.length], [went, count], effort)
  }
  // An app says of its session that nobody sits at it, and only its variables tell. `session_routing` has no part in that.
  for (const session_routing of ['off', 'auto', 'always']) {
    const app = await talk({ effort: 'medium', isInteractive: false, begin: false, options: { ...on, session_routing }, env: { CLAUDE_CODE_ENTRYPOINT: 'claude-desktop' } })
    app.engine.args = 'claude'
    await app.starts()
    assert.equal(await app.says('opus high: mend it'), 'high', session_routing)
  }
})

test('the question names the three levels by their work, and goes to Sonnet as the one on the model does', async () => {
  const s = await talk({ options: always })
  await s.says('opus high: mend it')
  const [effort, model] = [s.asked.find(onEffort)!, s.asked.find(e => !onEffort(e))!]
  const how = ({ system: _, ...more }: Dict) => more
  assert.deepEqual(how(effort), how(model))
  assert.deepEqual(effort.system.match(/^- \w+(?=: )/gm), ['- medium', '- high', '- xhigh'])
  assert.doesNotMatch(effort.system, /<before>/)
  // The last level counts for a prompt that goes on, and one that says the answer is wrong gets the next. Work that nothing sorted has none.
  const talks = await talk()
  for (const [level, next] of [['medium', 'high'], ['high', 'xhigh'], ['xhigh', 'xhigh']]) {
    await talks.says(`${level}: do it`)
    await talks.says('no: go on')
    assert.match(talks.asked.at(-1)!.system, new RegExp(`its work was ${level}\\.[^]* is at least ${next}\\.$`))
    assert.match(talks.asked.at(-1)!.prompt, /^<before>\nok\n<\/before>/)
    await talks.says('high: mend it, ultrathink') // which nothing sorts
    await talks.says('no: go on')
    assert.match(talks.asked.at(-1)!.system, /<before>[^]* is at least high\.$/)
    assert.doesNotMatch(talks.asked.at(-1)!.system, /its work was/)
  }
})

test('the question on the model is the same to the letter with the option on, and so is where a prompt goes', async () => {
  const words = ['haiku', 'sonnet', 'sonnet', 'opus', 'sonnet']
  for (const [model, effort, session_routing] of [[OPUS, 'medium', 'auto'], [OPUS, 'medium', 'always'], [OPUS, 'xhigh', 'always'], [FABLE, 'high', 'always'], [SONNET, 'medium', 'always']] as const) {
    const went = async (prompt_effort: string) => {
      const s = await talk({ model, effort, options: { session_routing, prompt_effort } })
      const models: string[] = []
      for (const word of words) { await s.begins(`${word}: do it`); models.push((await s.goes())[0]); await s.ends() }
      return [models, s.asked.filter(e => !onEffort(e)).map(({ system, prompt }) => [system, prompt])]
    }
    const [off, now] = [await went('off'), await went('on')]
    assert.deepEqual(now[0], off[0])
    // On Fable and Sonnet it asks for itself what session routing doesn't, by the same text.
    assert.deepEqual(now[1]!.slice(0, off[1]!.length), off[1]!, `${model} ${session_routing}`)
  }
})

test('in a conversation that is resumed on the model it was moved to, a prompt that goes back to Opus gets its level too', async () => {
  const s = await talk({ model: SONNET, effort: 'medium', begin: false, options: { ...on, session_routing: 'auto' } })
  s.engine.messages.push({ role: 'user', text: 'x', toolUses: [] }, { role: 'assistant', text: 'y', toolUses: [] })
  await s.state.set('model-router.book', { stay: { on: 'sonnet', own: OPUS } })
  await s.fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', from_model: OPUS, to_model: SONNET, source: 'resume' }, async () => ({}))
  await s.starts()
  await s.begins('sonnet: list it')
  assert.deepEqual(await s.goes(), ['claude-sonnet-5-6', 'medium'])
  await s.ends()
  await s.begins('opus high: mend it')
  assert.deepEqual(await s.goes(), [OPUS, 'high'])
  // In `claude -p` too, where the level of their own model is above that of the one it is on.
  const print = await talk({ model: SONNET, effort: 'medium', begin: false, isInteractive: false, options: always, settings: { user: { modelSettings: { [OPUS]: { effortLevel: 'xhigh' } } } } })
  print.engine.messages.push({ role: 'user', text: 'x', toolUses: [] }, { role: 'assistant', text: 'y', toolUses: [] })
  await print.state.set('model-router.book', { stay: { on: 'sonnet', own: OPUS } })
  await print.fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', from_model: OPUS, to_model: SONNET, source: 'resume' }, async () => ({}))
  await print.starts()
  await print.begins('opus high: mend it')
  assert.deepEqual(await print.goes(), [OPUS, 'high'])
})

test('both questions go out at once, so a prompt waits no longer than for the slower one', async () => {
  let open = 0, most = 0
  const s = await talk({ options: always, sorts: async (e: Dict) => { most = Math.max(most, ++open); await new Promise(done => setTimeout(done, 20)); open--; return answers(onEffort(e) ? 'high' : 'opus') } })
  await s.begins('mend it')
  assert.deepEqual([await s.goes(), most, s.asked.length], [[OPUS, 'high'], 2, 2])
  // One that goes to Sonnet doesn't wait for a level that can't change anything there.
  const low = await talk({ options: { ...on, session_routing: 'auto' }, effort: 'medium', sorts: (e: Dict) => (onEffort(e) ? new Promise(() => {}) : Promise.resolve(answers('sonnet'))) })
  await low.begins('list it')
  assert.deepEqual(await low.goes(), ['sonnet', 'medium'])
})

test('where Claude Code asks for the line under a commit before the first request, and the prompt is sorted for that, the question on the effort goes out then too', async () => {
  // It asks so before each request where that line isn't off, and waits for the answer (measured on 2.1.358).
  const signs = (s: Awaited<ReturnType<typeof talk>>, how: Dict = {}) => s.fire('attribution.text', { kind: 'commit' }, async () => ({ text: 'Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>' }), how)
  const asks = async (text: string, { effort = 'medium', ...how }: Dict = {}, before: (s: Awaited<ReturnType<typeof talk>>) => unknown = () => {}) => {
    let open = 0, most = 0
    const s: Awaited<ReturnType<typeof talk>> = await talk({ options: always, effort, ...how, sorts: async (e: Dict) => { most = Math.max(most, ++open); await new Promise(done => setTimeout(done, 20)); open--; return answers(onEffort(e) ? 'high' : 'opus') } })
    await before(s)
    await s.begins(text)
    await signs(s)
    const [, level] = await s.goes()
    await signs(s)
    return [level, most, s.asked.filter(onEffort).length, await s.goes({ index: 1 }).then(([, level]) => level)]
  }
  for (const effort of ['medium', 'xhigh']) assert.deepEqual(await asks('mend it', { effort }), ['high', 2, 1, 'high'])
  // One that Sonnet names no level for is asked about once.
  const failing = await talk({ options: always, sorts: async () => ({ isAnswered: false, reason: 'aborted' }) })
  await failing.begins('mend it'); await signs(failing)
  assert.deepEqual([(await failing.goes())[1], failing.asked.filter(onEffort).length], ['xhigh', 1])
  // An agent's request can have had it asked, and the end of that agent isn't the turn's.
  const agent = new AbortController()
  const cut = await talk({ options: always, sorts: async (e: Dict) => (agent.signal.aborted ? answers(onEffort(e) ? 'high' : 'opus') : (agent.abort(), { isAnswered: false, reason: 'aborted' })) })
  await cut.begins('mend it'); await signs(cut, { signal: agent.signal })
  assert.equal((await cut.goes())[1], 'high')
  // What the request comes with is a guess by then: where that leaves nothing to choose, it is asked about once the request tells.
  const guess = await talk({ options: always, isInteractive: false, effort: 'medium', settings: { user: { modelSettings: { [OPUS]: { effortLevel: 'medium' } } } }, sorts: async (e: Dict) => answers(onEffort(e) ? 'high' : 'opus') })
  guess.engine.effort = 'xhigh'
  await guess.begins('mend it'); await signs(guess)
  assert.equal(guess.asked.filter(onEffort).length, 0)
  assert.deepEqual([(await guess.goes())[1], guess.asked.filter(onEffort).length], ['high', 1])
  // Nothing is asked where the prompt keeps its effort, nor ahead where no prompt is sorted.
  for (const [text, how, before] of [['mend it ultrathink', {}, () => {}], ['mend it', { options: { ...always, prompt_effort: 'off' } }, () => {}], ['mend it', { isInteractive: false }, () => {}], ['mend it', {}, (s: Awaited<ReturnType<typeof talk>>) => s.types('medium')]] as const) assert.deepEqual(await asks(text, how, before), ['medium', 1, 0, 'medium'], text)
  assert.deepEqual(await asks('mend it', { options: on }), ['high', 1, 1, 'high'])
  // The level before stands in the question, and an agent's report asks nothing.
  const s = await talk({ options: always })
  await s.says('opus high: mend it')
  await s.begins('opus medium: go on'); await signs(s)
  assert.equal((await s.goes())[1], 'medium')
  assert.match(s.asked.filter(onEffort).at(-1)!.system, /its work was high\./)
  await s.ends()
  await s.begins('<task-notification>done</task-notification>', { kind: 'task-notification' }); await signs(s)
  assert.deepEqual([(await s.goes())[1], s.asked.filter(onEffort).length], ['medium', 2])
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
  for (const options of [{ ...on, prompt_effort: 'off' }, { ...on, prompt_effort: 'yes' }, { ...on, routing_mode: 'off' }]) {
    const s = await talk({ options })
    assert.deepEqual([await s.says('sonnet: list it'), s.asked.length], ['xhigh', 0], JSON.stringify(options))
  }
})

test('the first prompt that gets more effort than the session has says so once, and how to stop it', async () => {
  const LINE = "Model Router gave this prompt xhigh effort, by the work it asks for. Your session has medium. More effort can cost more. To keep your session's effort for each prompt, set prompt_effort to off in /config."
  const lines = (s: Awaited<ReturnType<typeof talk>>) => s.seen.logs.filter((line: string) => line.includes('gave this prompt'))
  const s = await talk({ effort: 'medium' })
  await s.says('medium: list it')
  assert.deepEqual(lines(s), [])
  // Escape before the answer takes the line off the screen, so it comes again.
  await s.begins('xhigh: design it')
  await s.step({}, { answer: '', stopReason: null, usage: null })
  await s.step({}, { answer: '', stopReason: null, usage: null })
  await s.ends()
  assert.deepEqual([lines(s), await s.$.store.get('effort-told')], [[LINE], undefined])
  await s.says('xhigh: design it'); await s.says('high: mend it')
  await s.clear(); await s.rest()
  await s.says('xhigh: design it')
  assert.deepEqual([lines(s), await s.$.store.get('effort-told')], [[LINE, LINE], true])
  const next = await talk({ effort: 'medium' })
  await next.store.set('effort-told', true)
  await next.says('xhigh: design it')
  const high = await talk({ effort: 'xhigh' })
  await high.says('medium: list it'); await high.says('xhigh: design it')
  assert.deepEqual([lines(next), lines(high)], [[], []])
})

test('it is on by default, a misspelled off counts as off, and in the sessions of the round that won it changes no request', async () => {
  const fresh = await talk({ options: { session_routing: 'off' }, effort: 'medium' })
  assert.deepEqual([await fresh.says('high: mend it'), fresh.asked.length], ['high', 1])
  const settings = { user: { pluginConfigs: { 'model-router@market': { options: { prompt_effort: 'Off' } } } } }
  const wrong = await talk({ settings })
  assert.deepEqual([await wrong.says('medium: list it'), wrong.asked.length], ['xhigh', 0])
  // `claude -p` on Opus at medium effort, with session_routing at always.
  const of = async (prompt_effort: string) => {
    const s = await talk({ options: { session_routing: 'always', prompt_effort }, effort: 'medium', isInteractive: false })
    const went = []
    for (const text of ['haiku: look', 'sonnet: list it', 'opus: design it', 'sonnet: list more']) {
      await s.begins(text)
      went.push(await s.goes(), await s.goes())
      await s.ends()
    }
    return [went, s.asked]
  }
  assert.deepEqual(await of('on'), await of('off'))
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
  assert.equal((await low.goes({ index: 1 }))[1], 'medium', 'nothing sorted it, so it has the session\'s own')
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

test('beside session_routing each prompt of an Opus session gets both questions, and elsewhere the one that session_routing asks counts for both', async () => {
  const s = await talk({ options: always })
  await s.begins('sonnet: list it')
  assert.deepEqual([await s.goes(), s.asked.length], [['sonnet', 'medium'], 2])
  await s.ends()
  await s.begins('opus: design it')
  assert.deepEqual([await s.goes(), s.asked.length], [[OPUS, 'xhigh'], 4])
  await s.ends()
  // The conversation stays on Opus from here on, so routing asks nothing.
  await s.begins('sonnet: list it')
  assert.deepEqual([await s.goes(), s.asked.length], [[OPUS, 'medium'], 5])
  // Kept on Opus, a Fable session gives routing's question no name for ordinary work.
  const level = { effortLevel: 'xhigh' }
  const fable = await talk({ model: FABLE, options: always, settings: { user: { modelSettings: { [OPUS]: level, [FABLE]: level } } }, sorts: async (e: Dict) => ({ isAnswered: true, text: /design/.test(e.prompt) || !/- sonnet:/.test(e.system) ? 'opus' : 'sonnet', model: SONNET, usage: {} }) })
  assert.deepEqual([await fable.says('list it'), await fable.says('design it'), fable.asked.length], ['medium', 'xhigh', 2])
  await fable.begins('rename it')
  assert.deepEqual([await fable.goes(), fable.asked.length], [['opus', 'medium'], 4])
  // A level saved for Sonnet too would else hold there.
  const saved = await talk({ options: always, settings: { user: { modelSettings: { [SONNET]: { effortLevel: 'high' } } } } })
  assert.equal(await saved.says('sonnet: list it'), 'medium')
  // `auto` goes on in a session at medium, and one that goes to Opus gets the level that Sonnet named. Above medium it does nothing.
  for (const [effort, first] of [['medium', 'sonnet'], ['xhigh', OPUS]]) {
    const auto = await talk({ effort, options: { ...on, session_routing: 'auto' } })
    const went = []
    for (const text of ['sonnet: list it', 'opus high: mend it', 'sonnet: list it', 'opus: design it']) { await auto.begins(text); went.push(await auto.goes()); await auto.ends() }
    assert.deepEqual(went, [[first, 'medium'], [OPUS, 'high'], [OPUS, 'medium'], [OPUS, 'xhigh']])
    assert.deepEqual([auto.asked.length, auto.asked.filter(onEffort).length], [effort === 'medium' ? 6 : 4, 4])
    const said = (await auto.fire('command.run', { command: 'model-router', args: '' })).text
    assert.match(said, effort === 'medium' ? /Session routing is `auto`\. Sonnet found a prompt too hard/ : /Session routing is `auto`, which acts only up to `medium` effort\./)
    assert.match(said, /Sonnet chooses the effort of each prompt you type/)
  }
  // Where a hard prompt stays on the session's model under `always`, it gets the same, and one that moves gets no more than before.
  const both = await talk({ options: always, effort: 'medium' })
  await both.begins('sonnet: list it')
  assert.deepEqual(await both.goes(), ['sonnet', 'medium'])
  await both.ends()
  await both.begins('opus: design it')
  assert.deepEqual(await both.goes(), [OPUS, 'xhigh'])
})

test('outside an Opus session a prompt that names a stronger model, or that a stronger one than the ordinary was found for, keeps the session\'s effort', async () => {
  const fable = await talk({ model: FABLE })
  assert.equal(await fable.says('sonnet: list it.\nUse opus for it.'), 'xhigh')
  assert.deepEqual([await fable.says('opus: design it'), await fable.says('sonnet: list it')], ['xhigh', 'medium'])
  const sonnet = await talk({ model: SONNET })
  assert.deepEqual([await sonnet.says('sonnet: list it'), await sonnet.says('haiku: look')], ['xhigh', 'medium'])
  // The words typed after a command name one, and not those of the command's file.
  const command = async (words: string) => {
    const s = await talk({ model: FABLE, sorts: async () => ({ isAnswered: true, text: 'sonnet', model: SONNET, usage: {} }) })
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

test('outside an Opus session the question tells what the conversation was at, by the last prompt', async () => {
  const s = await talk({ model: FABLE })
  const at = () => /under way on (\w+)/.exec(s.asked.at(-1)!.system)?.[1]
  const seen = []
  for (const text of ['sonnet: list it', 'sonnet: go on', 'opus: design it', 'sonnet: list it']) { await s.says(text); seen.push(at()) }
  assert.deepEqual(seen, [undefined, 'sonnet', 'sonnet', 'opus'])
  // Work that wasn't sorted counts as hard, and so does what stands before a rewind. An agent's report leaves the work at hand.
  await s.says('opus: design it ultrathink')
  await s.says('sonnet: go on')
  assert.equal(at(), 'fable')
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
  assert.equal(at(), 'fable')
  // A message typed over a turn is never sorted either, nor is a prompt while the routing is off.
  for (const when of ['over a turn', 'as it is sorted', 'while off']) {
    const s: Awaited<ReturnType<typeof talk>> = await talk({ model: FABLE, sorts: async () => { if (when === 'as it is sorted' && s.asked.length === 2) await s.prompt('design it', { turnId: 't2' }); return { isAnswered: true, text: 'sonnet', model: SONNET, usage: {} } } })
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
    assert.match(s.asked.at(-1)!.system, /under way on fable/, when)
  }
  // Nothing tells after a resume, so it counts as hard work.
  const other = await talk({ model: FABLE })
  other.engine.messages.push({ role: 'user', text: 'x', toolUses: [] }, { role: 'assistant', text: 'y', toolUses: [] })
  await other.says('sonnet: list it')
  assert.match(other.asked[0]!.system, /under way on fable/)
})

test('what the last prompt was sorted to on one model says nothing on another', async () => {
  const moves = async (from: string, to: string) => {
    const s = await talk({ model: from, effort: 'high' })
    await s.says('sonnet: list it')
    s.engine.model = to
    await s.fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', source: 'command', requested_model: to, from_model: from, to_model: to }, async () => ({}))
    const report = await s.says('<task-notification>done</task-notification>', {}, { kind: 'task-notification' })
    await s.says('sonnet: go on')
    return [report, s.asked.at(-1)!.system]
  }
  const [fable, opus] = [await moves(OPUS, FABLE), await moves(FABLE, OPUS)]
  assert.deepEqual([fable[0], opus[0]], ['high', 'high'])
  assert.match(fable[1]!, /under way on fable/)
  assert.doesNotMatch(opus[1]!, /its work was/)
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
    if (!isCleared) assert.match(await back.line() ?? '', level === 'medium' ? /Sonnet chooses the effort/ : /You chose the effort/, chosen)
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
  const goOn: (() => void)[] = []
  s.$.session.messages = async (how: Dict = {}) => { if (how.last) await new Promise<void>(done => { goOn.push(done) }); return read(how) }
  const old = s.goes()
  await new Promise(done => setTimeout(done, 20))
  s.$.session.messages = read
  await s.begins('sonnet: list it')
  for (const goes of goOn) goes()
  assert.equal((await old)[1], 'xhigh')
  assert.equal(s.asked.length, 0)
  assert.equal((await s.goes())[1], 'medium')
})

test('in a session at medium only a level that Sonnet names raises a prompt, also in plan mode, and never above a limit on the effort', async () => {
  const at = async (how: Dict, text = 'opus: design it', before: (s: Awaited<ReturnType<typeof talk>>) => unknown = () => {}, more: Dict = {}) => { const s = await talk({ effort: 'medium', ...how }); await before(s); return s.says(text, {}, more) }
  for (const level of ['medium', 'high']) assert.equal(await at({}, `${level}: plan it`, s => s.state.set('engine.mode', 'plan')), level)
  assert.equal(await at({}, 'sonnet: list it', s => s.row('<system-reminder>\nUltracode is on: do it well.\n</system-reminder>', { isBeside: true })), 'medium', 'ultracode is on')
  assert.equal(await at({}, '<task-notification>done</task-notification>', undefined, { kind: 'task-notification' }), 'medium')
  for (const [maxEffortLevel, hard, ordinary] of [['high', 'high', 'medium'], ['medium', 'medium', 'medium'], ['low', 'low', 'low']] as const) for (const whose of ['policy', 'user']) {
    const how = { effort: maxEffortLevel === 'low' ? 'low' : 'medium', settings: { [whose]: { maxEffortLevel } } }
    assert.deepEqual([await at(how), await at(how, 'sonnet: list it')], [hard, ordinary], `${whose} ${maxEffortLevel}`)
    if (maxEffortLevel !== 'high') { const s = await talk({ ...how }); await s.says('opus: design it'); assert.equal(s.asked.length, 0, 'one level is left, so nothing is asked') }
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

test('a turn that nobody typed goes on at the level before it, and a plan outside an Opus session and an agent\'s own session keep the session\'s effort', async () => {
  const plan = await talk({ model: FABLE })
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
  for (const [model, effort] of [[OPUS, 'medium'], [OPUS, 'xhigh'], [FABLE, 'xhigh']] as const) for (const [text, level] of [['sonnet: list it', 'medium'], ...(model === OPUS ? [['high: mend it', 'high']] as const : []), ['fable: design it', 'xhigh']] as const) {
    const s = await talk({ model, effort })
    await s.says(text)
    const report = () => s.says('<task-notification>done</task-notification>', {}, { kind: 'task-notification' })
    assert.deepEqual([await report(), await report(), s.asked.length], [level, level, 1], `${model} ${effort}, ${text}`)
    s.state.set('engine.mode', 'plan')
    assert.equal(await report(), model === OPUS ? level : 'xhigh', 'in plan mode')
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
  const acts = 'Prompt effort is `on`. Sonnet chooses the effort of each prompt you type: on Opus `medium`, `high` or `xhigh`, whatever effort your session shows. `ultrathink`, a skill and your own `/effort` stand over that.'
  const saved = { settings: { user: { modelSettings: { [OPUS]: { effortLevel: 'xhigh' } } } } }
  assert.deepEqual([await line(saved, () => {}), await line(), await line({ options: always })], [acts, acts, acts])
  assert.equal(await line({ options: { ...on, prompt_effort: 'off' } }), undefined)
  assert.equal(await line({ options: { ...on, routing_mode: 'off' } }), undefined)
  assert.equal(await line({ effort: 'medium' }), acts)
  assert.equal(await line({ effort: 'max' }), acts.replace('`xhigh`', '`max`'))
  assert.equal(await line({ effort: 'medium', settings: { user: { maxEffortLevel: 'high' } } }), acts.replace('`medium`, `high` or `xhigh`', '`medium` or `high`'))
  for (const [effort, cap, level] of [['low', 'medium', 'medium'], ['medium', 'medium', 'medium'], ['low', 'low', 'low']]) {
    const how = { effort, settings: { user: { maxEffortLevel: cap } } }
    assert.equal(await line(how), `Prompt effort is \`on\`. Each prompt runs at \`${level}\` on Opus, since a limit on the effort leaves no other level.`)
    assert.equal(await (await talk(how)).says('high: mend it'), level)
  }
  const print = { isInteractive: false }
  assert.equal(await line({ ...print, effort: 'high' }), acts.replace('`medium`, `high` or `xhigh`, whatever effort your session shows', "`medium` or `high`, and in `claude -p` never above your session's own"))
  assert.equal(await line({ ...print, effort: 'medium' }), 'Prompt effort is `on`, which acts on Opus in `claude -p` only above `medium` effort.')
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
  const hard = (why: string, level = 'xhigh') => `Prompt effort is \`on\`. Each prompt runs at \`${level}\` here as long as ${why}.`
  assert.equal(await line(saved, reminder), hard('ultracode is on, as it was at the last prompt'))
  assert.equal(await line({ effort: 'medium' }, reminder), hard('ultracode is on, as it was at the last prompt', 'medium'))
  const plans = async (s: Awaited<ReturnType<typeof talk>>) => { await list(s); s.state.set('engine.mode', 'plan') }
  assert.equal(await line({ effort: 'medium' }, plans), acts, 'Sonnet names the level of a plan too')
  assert.equal(await line({ model: FABLE }, plans), hard('plan mode is on'))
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
