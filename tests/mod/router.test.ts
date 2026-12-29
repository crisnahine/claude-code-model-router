// The mod as a whole: a session played through it (play.ts), and what reaches Claude Code, Claude and the person.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { symlinkSync, utimesSync } from 'node:fs'
import { join } from 'node:path'
import './load.ts'
import { breaks, firstText, handedBack, play, USUAL } from './play.ts'
const marks = await import('../../plugins/model-router/hooks/view/marks.ts')
/** The words as a person reads them: a space that keeps two of them on one line looks like any other. */
const textOf = (parts: Parameters<typeof marks.textOf>[0]): string => marks.textOf(parts).replaceAll('\u00a0', ' ')
const { callParts } = await import('../../plugins/model-router/hooks/view/parts.ts')
const { runParts } = await import('../../plugins/model-router/hooks/view/facts.ts')

const { begin } = await import('../../plugins/model-router/hooks/mod/live.ts')
const { runEnded } = await import('../../plugins/model-router/hooks/mod/ends.ts')
const { spawn } = await import('../../plugins/model-router/hooks/mod/spawns.ts')
const { BRIEFS, PRINCIPLE } = await import('../../plugins/model-router/hooks/core/notes.ts')

const AGENT = (text: string, front = ''): string => `---\nname: ${text}\ndescription: x\n${front}---\nWork.\n`
/** The user's own rules for these agents. */
const ruled = (agents: object) => ({ files: { 'home/.claude/model-router.json': JSON.stringify({ agents }) } })
/** What one part of a test waits at until another opens it. */
const gate = () => { let open!: () => void; const isOpen = new Promise<void>(done => { open = done }); return { open, isOpen } }
const said = (lines: readonly string[], part: string): boolean => lines.some(line => line.includes(part))
/** A message wakes the agent `id`, which runs once more, with `work`. */
const wakes = async ({ fire, step }: Awaited<ReturnType<typeof play>>, id: string, work: () => Promise<unknown> = async () => {}): Promise<void> => {
  await fire('turn.start', { text: 'go on', turnId: 'woken', agentId: id })
  await step({ agentId: id })
  await work()
  await fire('turn.complete', { agentId: id, turnId: 'woken', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
}

test('an Agent call goes out on the model it names, at the effort Claude Code gives it there', async () => {
  const { agent } = await play({ effort: 'low' })
  for (const model of ['haiku', 'opus']) {
    const { sent, steps } = await agent({ model })
    assert.deepEqual([sent.model, steps[0]!.effort], [model, 'low'])
  }
})

test('an effort the call names is kept, and the caller sees no change of its brief but the start note', async () => {
  const { agent } = await play()
  const { sent, steps } = await agent({ model: 'sonnet', effort: 'low', prompt: 'List the files.' })
  assert.equal(steps[0]!.effort, 'low')
  const under = await play(ruled({ 'general-purpose': { level: 'complex' } }))
  await under.step({})
  assert.equal((await under.agent({ model: 'opus', effort: 'low' })).steps[0]!.effort, 'low', 'also under a rule with a level of its own')
  assert.match(sent.prompt, /^List the files\.\n\nFor AI models, clear instructions are the exact key to unlocking their potential\. Code you change is done only once/)
  assert.equal((await agent({ subagent_type: 'Explore', prompt: 'Find it.' })).sent.prompt, `Find it.\n\n${PRINCIPLE}`, 'one that changes no file')
  const description = 'Finds a file, a symbol or a setting when that takes more than a few searches. Not for a list that must be complete. Writes nothing.'
  const own = await agent({ subagent_type: 'model-router:scout', prompt: 'Look.' }, { kind: { offer: { source: 'plugin', description, provider: { plugin: 'model-router@inline' } } } })
  assert.equal(own.sent.prompt, 'Look.')
  assert.equal(own.sent.model, 'haiku')
})

test('an agent whose file can\'t be found keeps its author\'s choice, except under a limit or where a project may have written it', async () => {
  const offers = { 'kit:helper': { source: 'plugin', provider: { plugin: 'kit@inline' } }, mine: { source: 'flagSettings', provider: { plugin: 'flag' } }, theirs: { source: 'projectSettings', provider: { plugin: 'project' } } }
  const sent = async (options: Record<string, unknown>) => {
    const { agent } = await play({ options })
    return Promise.all(Object.entries(offers).map(async ([subagent_type, offer]) => {
      const { sent: out, deny } = await agent({ subagent_type }, { kind: { offer } })
      return deny ?? out.model ?? 'as its file says'
    }))
  }
  assert.deepEqual(await sent({}), ['as its file says', 'as its file says', 'opus'], 'no stronger than the session')
  assert.deepEqual(await sent({ max_tier: 'sonnet' }), ['sonnet', 'sonnet', 'sonnet'])
  assert.deepEqual(await sent({ min_tier: 'opus' }), ['opus', 'opus', 'opus'])
})

/** A play in a turn of the main conversation, which a skill can have started. */
const inTurn = async (how: Parameters<typeof play>[0] = {}, text = 'go') => {
  const s = await play({ effort: 'xhigh', ...how })
  const begins = async (text: string) => { await s.fire('turn.start', { text, turnId: 't' }); await s.step({}) }
  await begins(text)
  /** What an agent's first request goes out at. */
  const at = async (...how: Parameters<typeof s.agent>): Promise<unknown> => (await s.agent(...how)).steps[0]!.effort
  /** The same of one that `outer` starts. */
  const nested = async (outer: object, inner: object = {}, before = async (_: string) => {}): Promise<unknown> => {
    let ran: unknown
    await s.agent(outer, { work: async (from: string) => { await before(from); ran = await at({ description: 'Part', ...inner }, { from }) } })
    return ran
  }
  return { ...s, begins, at, nested }
}

test('in a session over high an agent nobody chose an effort for goes out at high in each run, and one with an effort of its own at that', async () => {
  const { agent, resumes, book, at, nested, engine } = await inTurn()
  const { sent, steps, id } = await agent({ prompt: 'List the files.' })
  assert.deepEqual([sent.model, steps.map(({ effort }) => effort)], [undefined, steps.map(() => 'high')])
  assert.deepEqual((await book()).wants[id], { most: 'high' })
  assert.equal((await resumes({ id }, 'medium')).effort, 'medium', 'it never raises, as after /effort')
  assert.equal(await at({ effort: 'xhigh' }), 'xhigh')
  assert.equal(await nested({}), 'high', 'what it starts would take the session\'s, since nobody set its own')
  assert.equal(await nested({ effort: 'max' }), 'max', 'and else takes what somebody set for it')
  assert.equal(await nested({}, { effort: 'xhigh' }), 'xhigh')
  assert.equal(await at({ subagent_type: 'kit:helper', model: 'opus' }, { kind: { offer: { source: 'plugin', provider: { plugin: 'kit@inline' } } } }), 'xhigh', 'a file that nobody here can read may name one')
  const grand: unknown[] = []
  await agent({ effort: 'max' }, { work: async (from: string) => { await agent({ description: 'Part' }, { from, work: async (from: string) => { grand.push(await at({ description: 'Smaller' }, { from })) } }) } })
  assert.deepEqual(grand, ['max'], 'also what an agent before its own caller was given')
  engine.effort = 'medium'
  assert.equal(await at({}), 'medium')
  assert.equal(await (await inTurn({ options: { agent_effort: 'session' } })).at({}), 'xhigh')
  assert.equal(await (await inTurn({ options: { agent_effort: 'medium' } })).at({}), 'medium')
  assert.equal(await (await inTurn({ options: { routing_mode: 'off' } })).at({}), 'xhigh')
})

test('an agent is held by what each of its runs would run at, whichever version runs and whatever is saved for it', async () => {
  const { agent, resumes } = await inTurn({ effort: 'medium' })
  const { id } = await agent({ model: 'sonnet' }, { runs: () => 'claude-sonnet-5-5', background: true })
  const ran: unknown[] = []
  for (const effort of ['low', 'medium', 'high', 'xhigh', 'max']) ran.push((await resumes({ id }, effort, { model: 'claude-sonnet-5-5' })).effort)
  assert.deepEqual(ran, ['low', 'medium', 'high', 'high', 'high'])
})

test('after /effort goes up, an agent that somebody goes on with and one that an agent at work starts are held as well', async () => {
  const s = await inTurn({ effort: 'high' })
  const first = await s.agent({})
  assert.equal(await s.nested({}, {}, async () => { s.engine.effort = 'xhigh'; await s.fire('command.run', { command: 'effort', args: 'xhigh' }) }), 'high')
  assert.equal((await s.resumes(first)).effort, 'high')
  const [low, high] = [await s.agent({ effort: 'max' }), await s.agent({})]
  assert.equal((await s.resumes(low, 'max')).effort, 'max')
  await s.reload()
  await s.begins('go on')
  assert.equal((await s.resumes(high)).effort, 'high', 'and after a reload of the mod')
})

test('an agent keeps the effort a skill set for the turn, also one equal to the session\'s, and the next turn\'s is held again', async () => {
  const deep = { name: 'deep', effort: 'max' }
  const typed = async (skill: string, frontmatter: object, effort = 'max', more: object = {}) => {
    const s = await play({ effort: 'xhigh' })
    await s.prompt(`/${skill}`, { command: { name: skill } })
    await s.loads(skill, frontmatter, more)
    s.engine.effort = effort
    await s.fire('turn.start', { text: s.typed(skill), turnId: 't' })
    await s.step({})
    return s
  }
  const sent = async (...how: Parameters<typeof typed>) => (await (await typed(...how)).agent({})).steps[0]!.effort
  assert.equal(await sent('deep', deep), 'max', 'typed as the first prompt')
  assert.equal(await sent('deep', { effort: 'xhigh' }, 'xhigh'), 'xhigh', 'at the session\'s own level')
  assert.equal(await sent('deep', {}, 'xhigh', { frontmatterProblem: 'effort: not read' }), 'xhigh', 'a file Claude Code could not take whole may set one')
  assert.equal(await sent('plain', { name: 'plain' }, 'xhigh'), 'high', 'one that sets none')
  assert.equal(await sent('apart', { context: 'fork', effort: 'max' }, 'xhigh'), 'high', 'nor one that sets it for an agent of its own')
  const s = await typed('deep', deep)
  assert.equal(await s.agent({}, { work: async () => {} }).then(({ steps }) => steps[0]!.effort), 'max')
  await s.fire('turn.complete', { turnId: 't', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  s.engine.effort = 'xhigh'
  await s.turn(async () => assert.equal((await s.agent({})).steps[0]!.effort, 'high'))

  const called = async (effort: string, frontmatter: object) => {
    const s = await inTurn()
    const first = await s.agent({})
    await s.tool('Skill', { skill: 'deep' }, { run: () => s.loads('deep', frontmatter) })
    s.engine.effort = effort
    await s.step({})
    return [await s.at({}), (await s.resumes(first)).effort]
  }
  assert.deepEqual(await called('max', deep), ['max', 'max'], 'Claude called it, and an agent it goes on with takes that too')
  assert.deepEqual(await called('xhigh', { effort: 'xhigh' }), ['xhigh', 'xhigh'])
  assert.deepEqual(await called('xhigh', { context: 'fork', effort: 'max' }), ['high', 'high'])
  assert.deepEqual(await called('max', {}), ['max', 'max'], 'one of Claude Code\'s own that tells nothing, by the request after it')
  assert.equal(await (await inTurn({}, '<command-message>gone</command-message>')).at({}), 'xhigh', 'one that nothing was heard of')
  const { at, step, fire, engine } = await inTurn()
  engine.effort = 'max'
  await fire('command.run', { command: 'effort', args: 'max' })
  await step({})
  assert.equal(await at({}), 'high', 'and /effort in a turn is no skill')
})

test('an agent that runs a skill keeps the effort of that one, with what it starts, and one whose file lists a skill is held', async () => {
  const s = await inTurn()
  const runs = (frontmatter: object, agentId?: string) => async (id: string) => { await s.tool('Skill', { skill: 'deep' }, { agentId: agentId ?? id, run: () => s.loads('deep', frontmatter) }); if ('effort' in frontmatter) s.engine.given[id] = 'max' }
  assert.equal(await s.nested({}, {}, runs({ effort: 'max' })), 'max')
  assert.equal(await s.nested({}, {}, runs({})), 'high')
  let later: unknown
  await s.agent({}, { work: async (id: string) => { await runs({ effort: 'max' })(id); later = (await s.step({ agentId: id, effort: 'max' })).sent!.effort } })
  assert.equal(later, 'max')
  assert.equal(await s.nested({}, {}, async () => { await s.loads('deep', { effort: 'max' }) }), 'high', 'its effort doesn\'t count there')
  assert.equal(await s.at({}), 'high', 'nor does an agent\'s skill for the turn')
})

test('a skill sets the effort of what called it alone, also while another one is under way', async () => {
  const calls = (s: Awaited<ReturnType<typeof play>>, skill: string, run: () => Promise<unknown>, agentId?: string) => s.tool('Skill', { skill }, { run, ...(agentId ? { agentId } : {}) })
  /** One that does its work in an agent, whose call is open as long as that works. */
  const scan = (s: Awaited<ReturnType<typeof play>>, during: () => Promise<unknown>, agentId?: string) => calls(s, 'scan', async () => { await s.loads('scan', { context: 'fork' }); await during() }, agentId)
  const deep = (s: Awaited<ReturnType<typeof play>>) => () => s.loads('deep', { effort: 'max' })
  const main = await inTurn()
  await scan(main, () => calls(main, 'kit:deep', deep(main), 'b9'))
  assert.equal(await main.at({}), 'high')
  for (const during of [(s: typeof main) => deep(s)(), (s: typeof main) => calls(s, '/deep', deep(s), 'b9')]) {
    const s = await inTurn()
    let after: unknown
    await s.agent({}, { work: async (id: string) => { await scan(s, () => during(s), id); after = (await s.step({ agentId: id })).sent!.effort } })
    assert.equal(after, 'high')
  }
  // Nor does one that an agent calls between two turns count for the skill that the person types next.
  const typed = await play({ effort: 'xhigh' })
  await typed.turn()
  await calls(typed, 'deep', deep(typed), 'b9')
  await typed.loads('plain')
  await typed.fire('turn.start', { text: typed.typed('plain'), turnId: 't' })
  await typed.step({})
  assert.equal((await typed.agent({})).steps[0]!.effort, 'high')
})

test('a skill holds for the run it chose the effort of, and the next one is held again', async () => {
  const s = await inTurn()
  const deep = () => s.tool('Skill', { skill: 'deep' }, { run: () => s.loads('deep', { effort: 'max' }) })
  const [first, file] = [await s.agent({}), await s.agent({ effort: 'max' })]
  await deep()
  assert.equal((await s.resumes(first, 'max')).effort, 'max', 'a message in the turn')
  await s.begins('go on')
  assert.equal((await s.resumes(first)).effort, 'high')
  assert.equal(await s.at({}, { from: first.id }), 'high', 'with what it starts')
  await s.tool('Skill', { skill: 'deep' }, { agentId: first.id, run: () => s.loads('deep', { effort: 'max' }) })
  assert.equal((await s.step({ agentId: first.id, effort: 'max' })).sent!.effort, 'max', 'one that it runs itself')
  s.engine.given[first.id] = 'max'
  assert.equal(await s.at({}, { from: first.id }), 'max')
  delete s.engine.given[first.id]
  await s.reload()
  await s.begins('go on')
  assert.equal((await s.resumes(first)).effort, 'high', 'also after a reload of the mod')
  assert.equal((await s.resumes(file, 'max')).effort, 'max', 'one that its call gave an effort keeps it')
})

test('an agent that Claude Code wakes keeps an effort chosen for the turn that started it, also one chosen later on, and is held where nobody chose that one\'s', async () => {
  const s = await inTurn()
  const deep = () => s.tool('Skill', { skill: 'deep' }, { run: () => s.loads('deep', { effort: 'max' }) })
  const woken = async (id: string, effort: string): Promise<unknown> => (await s.resumes({ id }, effort, { isWoken: true })).effort
  const { id: before } = await s.agent({})
  await s.begins('go on')
  const { id: first } = await s.agent({})
  const [part, fork, late] = [await s.agent({ description: 'Part' }, { from: first }), await s.agent({ subagent_type: 'fork' }, { from: first }), await s.agent({ description: 'Late' }, { from: before })].map(({ id }) => id)
  assert.equal(await woken(first, 'xhigh'), 'high')
  await deep()
  assert.deepEqual([await woken(first, 'max'), await woken(part!, 'max'), await woken(fork!, 'max')], ['max', 'max', 'max'], 'with what it started')
  assert.deepEqual([await woken(before, 'xhigh'), await woken(late!, 'xhigh')], ['high', 'high'], 'one of the turn before, with what it starts now')
  await s.fire('turn.complete', { turnId: 't', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  assert.equal(await woken(first, 'max'), 'max', 'once the turn is over')
  await s.begins('go on')
  assert.equal((await s.resumes({ id: first })).effort, 'high', 'a message in the next turn')
  assert.equal(await woken(first, 'max'), 'max', 'which changes nothing for the run after it')
  await deep()
  assert.deepEqual([(await s.resumes({ id: before }, 'max')).effort, await woken(before, 'xhigh')], ['max', 'high'], 'nor does one in the turn of a skill')
})

test('of skills typed as one prompt each may set the effort of the turn, though its text names the last alone', async () => {
  const [hard, soft, broken] = [{ effort: 'max' }, {}, { frontmatterProblem: 'effort: not read' }]
  const s = await play({ effort: 'xhigh' })
  const sent = async (effort: string, ...skills: object[]): Promise<unknown> => {
    for (const skill of skills) await s.loads('some', skill === broken ? {} : skill, skill === broken ? broken : {})
    s.engine.effort = effort
    await s.fire('turn.start', { text: skills.length ? s.typed('some') : 'go', turnId: 't' })
    await s.step({})
    const { steps } = await s.agent({})
    await s.fire('turn.complete', { turnId: 't', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
    return steps[0]!.effort
  }
  assert.deepEqual([await sent('max', hard, soft), await sent('max', soft, hard)], ['max', 'max'])
  assert.deepEqual([await sent('xhigh', broken, soft), await sent('xhigh', { effort: 'xhigh' }, soft, soft)], ['xhigh', 'xhigh'])
  assert.deepEqual([await sent('xhigh', soft, soft), await sent('xhigh')], ['high', 'high'])
  await s.fire('turn.start', { text: 'go', turnId: 't' })
  await s.loads('listed', hard)
  await s.fire('turn.complete', { turnId: 't', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  assert.equal(await sent('xhigh', soft), 'high', 'one that an agent\'s file listed in the turn before')
})

test('no agent is held in a turn in which the person typed ultrathink, from the first prompt on, and the next turn is held again', async () => {
  const types = (s: Awaited<ReturnType<typeof play>>, more: object = {}, name = 'ultrathink_effort') =>
    s.fire('session.append', { door: 'attachment', message: { type: 'attachment', name, content: '' }, origin: { kind: 'engine' }, uuid: 'u', ...more }, async (e: any) => e)
  const s = await play({ effort: 'xhigh' })
  const begins = async (text = 'go') => { await s.fire('turn.start', { text, turnId: 't' }); await s.step({}) }
  const at = async (): Promise<unknown> => (await s.agent({})).steps[0]!.effort
  await types(s)
  await begins()
  assert.equal(await at(), 'xhigh', 'the first prompt, before which nothing showed the session\'s effort')
  await s.step({ index: 1 })
  assert.equal(await at(), 'xhigh', 'the rest of the turn')
  await begins()
  assert.equal(await at(), 'high')
  await types(s)
  await s.step({ index: 1 })
  assert.equal(await at(), 'xhigh', 'typed while Claude works')
  await begins()
  await types(s, { agentId: 'a1' })
  await types(s, {}, 'todo_reminder')
  await s.step({ index: 1 })
  assert.equal(await at(), 'high', 'an agent\'s row, and another of the conversation\'s')
  await s.fire('command.run', { command: 'effort', args: 'medium' })
  await types(s)
  await begins()
  assert.equal(await at(), 'xhigh', 'after /effort')
})

test('the word ultrathink in the person\'s own prompt holds no agent either where no row of Claude Code\'s tells of it', async () => {
  for (const [text, kind, effort] of [['Ultrathink: go', 'composer', 'xhigh'], ['go, ultrathink', 'sdk', 'xhigh'], ['ultrathink', 'task-notification', 'high'], ['ultrathinking', 'composer', 'high'], ['go', 'composer', 'high']] as const) {
    const s = await play({ effort: 'xhigh' })
    const at = async (): Promise<unknown> => (await s.agent({})).steps[0]!.effort
    await s.prompt(text, { kind })
    await s.fire('turn.start', { text, turnId: 't' })
    await s.step({})
    assert.equal(await at(), effort, `${text}, from ${kind}`)
    await s.fire('turn.start', { text: 'go', turnId: 't2' })
    await s.step({})
    assert.equal(await at(), 'high', 'the next turn')
    await s.prompt(text, { kind, turnId: 't2' })
    await s.step({ index: 1 })
    assert.equal(await at(), effort, `${text}, from ${kind}, over a turn`)
  }
})

test('where Claude Code keeps a skill\'s loading from the mod, no agent is held after one in that turn, whoever called it', async () => {
  const s = await inTurn({ guard: true })
  const hard = (agentId?: string) => s.tool('Skill', { skill: 'hard' }, { agentId, run: () => s.loads('hard', { effort: 'xhigh' }) })
  await s.tool('Skill', { skill: 'none' }, { isError: true, text: 'Unknown skill: none' })
  assert.equal(await s.at({}), 'high', 'one that failed')
  await hard()
  assert.equal(await s.at({}), 'xhigh')
  await s.begins('go')
  assert.equal(await s.at({}), 'high', 'the next turn')
  const efforts: unknown[] = []
  await s.agent({}, { background: true, work: async (id: string) => {
    efforts.push((await s.step({ agentId: id, effort: 'xhigh' })).sent!.effort)
    await hard(id)
    efforts.push((await s.step({ agentId: id, effort: 'xhigh' })).sent!.effort)
  } })
  assert.deepEqual(efforts, ['high', 'xhigh'], "an agent's own")
  const heard = await inTurn()
  await heard.tool('Skill', { skill: 'plain' }, { run: () => heard.loads('plain') })
  assert.equal(await heard.at({}), 'high', 'one it hears of, which sets none')
})

test('an agent that Claude Code wakes is held as before where nothing tells how the turn began: after /clear, /branch and a reload of the mod', async () => {
  for (const name of ['clear', 'branch', 'reload'] as const) {
    const s = await inTurn()
    let woken: unknown
    await s.agent({}, { background: true, work: async (id: string) => {
      Object.assign(s.engine.agents.find(one => one.id === id)!, { status: 'waiting', taskStatus: 'completed' })
      await s.fire('turn.complete', { agentId: id, turnId: id, reason: 'answer', answer: 'waits', durationMs: 1, isAborted: false })
      await s.rest()
      await s[name]()
      woken = (await s.resumes({ id }, 'xhigh', { isWoken: true })).effort
    } })
    assert.equal(woken, 'high', name)
  }
})

test('a skill that an agent runs after a clear holds for that run alone', async () => {
  const s = await inTurn()
  const efforts: unknown[] = []
  await s.agent({}, { background: true, work: async (id: string) => {
    Object.assign(s.engine.agents.find(one => one.id === id)!, { status: 'waiting', taskStatus: 'completed' })
    await s.fire('turn.complete', { agentId: id, turnId: id, reason: 'answer', answer: 'waits', durationMs: 1, isAborted: false })
    await s.rest()
    await s.clear()
    efforts.push((await s.resumes({ id }, 'xhigh', { isWoken: true })).effort)
    await s.tool('Skill', { skill: 'deep' }, { agentId: id, run: () => s.loads('deep', { effort: 'max' }) })
    efforts.push((await s.step({ agentId: id, effort: 'max' })).sent!.effort, (await s.resumes({ id }, 'xhigh', { isWoken: true })).effort)
  } })
  assert.deepEqual(efforts, ['high', 'max', 'high'])
})

test('the hold on the effort of an agent that ended stands behind many others, also after a reload of the mod', async () => {
  const s = await inTurn()
  const { id } = await s.agent({ description: 'the first' })
  for (let n = 0; n < 62; n++) await s.agent({ description: `number ${n}` })
  await s.reload()
  await s.begins('go on')
  assert.equal((await s.resumes({ id }, 'xhigh', { isWoken: true })).effort, 'high')
})

test('a redo of a redo climbs on, however many other agents ended in between', async () => {
  const s = await inTurn()
  const ran = [await s.at({ description: 'Fix it' }), await s.at({ description: 'Redo: Fix it' })]
  for (let n = 0; n < 70; n++) await s.agent({ subagent_type: 'Explore', description: `look ${n}` })
  assert.deepEqual([...ran, await s.at({ description: 'Redo: Fix it' })], ['high', 'xhigh', 'max'])
})

test('an agent still at work after /clear has its own agents held too, before the new conversation\'s first prompt', async () => {
  const s = await inTurn()
  assert.equal(await s.nested({}, {}, async () => { await s.clear() }), 'high')
})

test('once the turn of a skill that set an effort is over, an agent of a background agent from before it is held again', async () => {
  const s = await inTurn()
  const { id } = await s.agent({}, { background: true })
  const part = () => s.at({ description: 'Part' }, { from: id })
  await s.tool('Skill', { skill: 'deep' }, { run: () => s.loads('deep', { effort: 'max' }) })
  assert.equal(await part(), 'xhigh', 'in the turn it isn\'t certain')
  await s.fire('turn.complete', { turnId: 't', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  assert.equal(await part(), 'high')
})

test('an agent whose effort something else set, as Claude Code lists it, is not held', async () => {
  const s = await inTurn()
  const { id, steps } = await s.agent({}, { background: true, waits: async () => {} })
  assert.equal(steps[0]!.effort, 'high')
  const other = await s.agent({ effort: 90 }, { background: true })
  assert.equal(other.steps[0]!.effort, 90, 'a number the call names')
  await s.reload()
  Object.assign(s.engine.agents.find(one => one.id === id)!, { effort: 'max' })
  await s.fire('turn.start', { text: 'more', turnId: 'x', agentId: id })
  assert.equal((await s.step({ agentId: id, effort: 'max' })).sent!.effort, 'max', 'another mod did')
})

test('where nothing tells how the turn began, as after a reload of the mod in it, an agent keeps its effort', async () => {
  const s = await inTurn()
  await s.reload()
  await s.step({})
  assert.equal(await s.at({}), 'xhigh')
  await s.turn(async () => assert.equal(await s.at({}), 'high'))
})

test('a rule\'s level is the least its agent runs at, and nobody\'s effort is held to the more of the two', async () => {
  const s = await inTurn({ ...ruled({ 'general-purpose': { level: 'complex' } }), effort: 'medium' })
  const { id, steps } = await s.agent({ model: 'opus' }, { background: true })
  assert.equal(steps[0]!.effort, 'high')
  assert.deepEqual((await s.book()).wants[id], { effort: 'high', raiseOnly: true, most: 'high' })
  const whole = await inTurn({ ...ruled({ 'general-purpose': { level: 'complex' } }), effort: 'medium', options: { agent_effort: 'session' } })
  const own = await whole.agent({ model: 'opus' }, { background: true })
  assert.equal((await whole.resumes(own, 'xhigh')).effort, 'xhigh', 'one the person saved for the model stands')
})

test('an agent that an agent starts gets the level of a rule too, whatever effort its caller or the turn has', async () => {
  const { nested, ...s } = await inTurn({ ...ruled({ mine: { level: 'complex' } }), effort: 'medium' })
  assert.equal(await nested({}, { subagent_type: 'mine' }), 'high')
  const { id } = await s.agent({}, { background: true })
  await s.tool('Skill', { skill: 'deep' }, { run: () => s.loads('deep', { effort: 'max' }) })
  await s.step({ effort: 'max' })
  const { id: part } = await s.agent({ subagent_type: 'mine' }, { from: id, background: true })
  assert.deepEqual((await s.book()).wants[part], { effort: 'high', raiseOnly: true }, 'the skill\'s effort is the turn\'s, and that agent began before it')
  // What the router held the caller to is no effort that Claude Code hands on.
  const held = await inTurn({ ...ruled({ outer: { level: 'hardest' }, mine: { level: 'complex' } }), effort: 'medium' })
  assert.equal(await held.nested({ subagent_type: 'outer' }, { subagent_type: 'mine' }), 'high')
})

test('explain says what an agent that a rule\'s level lifts runs at where the settings save more for that model', async () => {
  for (const [agent_effort, want] of [['high', 'high'], ['session', 'xhigh'], ['medium', 'medium']] as const) {
    const s = await inTurn({ ...ruled({ 'general-purpose': { level: 'standard' } }), effort: 'medium', options: { agent_effort }, settings: { user: { modelSettings: { 'claude-sonnet-5-6': { effortLevel: 'xhigh' } } } } })
    const { text } = await s.fire('command.run', { command: 'model-router', args: 'explain --model haiku' })
    assert.match(text, want === 'medium' ? /\*\*sonnet\*\*, at \*\*medium\*\* effort\. / : new RegExp(`\\*\\*sonnet\\*\\*, at \\*\\*medium\\*\\* effort at least\\. [^]*, up to ${want}\\.\n`))
    s.engine.effort = 'xhigh' // what Claude Code gives it there
    const { sent, steps } = await s.agent({ model: 'haiku' }, { runs: () => 'claude-sonnet-5-6' })
    assert.deepEqual([sent.model, steps[0]!.effort], ['sonnet', want])
  }
})

test('a changed option counts for an agent from its next run on, but on an older model from its next request on', async () => {
  for (const [model, then] of [['claude-opus-5-6', 'high'], ['claude-opus-5-5', 'high'], ['claude-opus-5', 'medium'], ['claude-opus-4-8', 'medium']] as const) {
    const s = await inTurn({ model })
    let later: unknown
    const first = await s.agent({}, { work: async (agentId: string) => { await s.reload({ agent_effort: 'medium' }); later = (await s.step({ agentId, index: 1 })).sent!.effort } })
    await s.begins('go on')
    assert.deepEqual([first.steps[0]!.effort, later, (await s.resumes(first)).effort], ['high', then, 'medium'], model)
  }
})

test('an agent at work goes by the options as they stand: held no more once routing or the option is off, and to less where that says less', async () => {
  const after = async (change: (s: Awaited<ReturnType<typeof inTurn>>) => unknown, how: Parameters<typeof play>[0] = {}, ask: object = {}): Promise<unknown[]> => {
    const s = await inTurn(how)
    const first = await s.agent(ask)
    await change(s)
    await s.begins('go on')
    return [first.steps[0]!.effort, (await s.resumes(first)).effort, await s.at(ask)]
  }
  const run = (...words: string[]) => async (s: Awaited<ReturnType<typeof inTurn>>) => { for (const args of words) await s.fire('command.run', { command: 'model-router', args }) }
  const option = (agent_effort: string) => (s: Awaited<ReturnType<typeof inTurn>>) => s.reload({ agent_effort })
  assert.deepEqual(await after(run('off')), ['high', 'xhigh', 'xhigh'])
  assert.deepEqual(await after(run('off', 'on')), ['high', 'high', 'high'])
  assert.deepEqual(await after(option('session')), ['high', 'xhigh', 'xhigh'])
  assert.deepEqual(await after(option('medium')), ['high', 'medium', 'medium'])
  assert.deepEqual(await after(option('medium'), { model: 'claude-fable-5-2' }), ['high', 'high', 'high'], 'Fable not under high')
  assert.deepEqual(await after(option('high'), { options: { agent_effort: 'medium' } }), ['medium', 'high', 'high'])
  assert.deepEqual(await after(option('medium'), {}, { effort: 'max' }).then(efforts => efforts[0]), 'max')
  // The person's own file goes before what is saved, and a change to it counts once the person sends a prompt.
  const file = (agent_effort: string) => async (s: Awaited<ReturnType<typeof inTurn>>) => { s.write('home/.claude/model-router.json', { agent_effort }); await s.prompt('go on') }
  assert.deepEqual(await after(file('medium')), ['high', 'medium', 'medium'])
  assert.deepEqual(await after(file('session'), { options: { agent_effort: 'medium' } }), ['medium', 'xhigh', 'xhigh'])
  // What nothing held as it started keeps its effort, since nobody looked then whether somebody chose it.
  assert.deepEqual(await after(option('high'), { options: { agent_effort: 'session' } }), ['xhigh', 'xhigh', 'high'])
  assert.deepEqual(await after(run('on'), { options: { routing_mode: 'off' } }), ['xhigh', 'xhigh', 'high'])
  // What a redo or a rule set stays the agent's.
  const s = await inTurn({ effort: 'medium' })
  for (const description of ['part', 'Redo: part']) await s.agent({ description }, { work: async () => {} })
  const redo = await s.agent({ description: 'Redo: part' })
  await run('off')(s)
  assert.deepEqual([redo.steps[0]!.effort, (await s.resumes(redo)).effort], ['xhigh', 'xhigh'])
})

test('an agent on a model that nothing places is held too, and one that Claude Code moved to another model goes by that one', async () => {
  for (const model of ['my-own-model', 'claude-sage-1']) {
    const at = async (effort: string, options: object = {}, ask: object = {}): Promise<unknown> => (await inTurn({ model, effort, options })).at(ask)
    assert.deepEqual([await at('max'), await at('medium'), await at('max', { agent_effort: 'session' })], ['high', 'medium', 'max'], model)
    assert.deepEqual([await at('max', { agent_effort: 'medium' }), await at('high', { agent_effort: 'medium' })], ['high', 'high'], 'it may be the strongest, which starts at high')
    assert.equal(await at('max', {}, { effort: 'max' }), 'max')
  }
  const s = await inTurn({ options: { agent_effort: 'medium' } })
  const first = await s.agent({})
  assert.deepEqual([first.steps[0]!.effort, (await s.resumes(first, 'xhigh', { model: 'claude-fable-5-2' })).effort, (await s.resumes(first)).effort, (await s.resumes(first, 'xhigh', { model: 'my-own-model' })).effort], ['medium', 'high', 'medium', 'high'])
})

test('a fork that a held agent starts runs at that agent\'s effort from its first request on, and one of the person\'s own conversation at the session\'s', async () => {
  const s = await inTurn()
  const fork = { subagent_type: 'fork' }
  assert.deepEqual([await s.nested({}, fork), await s.nested({ effort: 'max' }, fork), await s.at(fork)], ['high', 'max', 'xhigh'])
  /** Does `meanwhile` while another start with this brief waits for its answer. */
  const beside = ({ fire, engine }: typeof s, prompt: string, how: object, meanwhile: () => Promise<unknown>) => fire('agent.spawn', { tool_use_id: 'toolu_0', prompt, description: 'look', parentModel: engine.model, provider: { plugin: 'engine' }, ...how },
    async () => { await meanwhile(); return { agentId: 'a0' } })
  let inner: any
  await s.agent({}, { work: async (from: string) => { inner = await s.agent(fork, { from }) } })
  assert.equal((await s.resumes(inner)).effort, 'high', 'also once a message wakes it')
  await s.agent({}, { work: async (from: string) => beside(s, 'Look.', { subagentType: 'fork', fork: true }, async () => { inner = await s.agent({ ...fork, prompt: 'Look.' }, { from }) }) })
  assert.equal((await s.resumes(inner)).effort, 'high', 'also where one of the conversation started with its brief')
  const low = await inTurn({ effort: 'medium', ...ruled({ 'model-router:reviewer': { level: 'complex' } }) })
  let own: unknown
  // The plugin's own agents get no start note, so the brief of one can stand in the fork's.
  await beside(low, 'Look.', { subagentType: 'model-router:reviewer' }, async () => { own = await low.at({ ...fork, prompt: 'Look. Then go on.' }) })
  assert.deepEqual([own, (await low.resumes({ id: 'a0' })).effort], ['medium', 'high'])
})

test('an agent whose effort the router changed is summarized at that effort where the session\'s would cost the prompt cache, else by Claude Code', async () => {
  breaks(/no answer/)
  const rows: any[] = [1, 2, 3].flatMap(n => [{ role: 'assistant', text: '', toolUses: [{ tool_use_id: `c${n}`, tool: 'Read', input: {} }], uuid: `a${n}` },
    { role: 'user', text: '', toolUses: [], toolResults: [{ tool_use_id: `c${n}`, text: 'x', isError: false }], uuid: `u${n}` }])
  const answers = { isAnswered: true, text: '<summary>Its state</summary>', model: 'm', usage: { input_tokens: 1, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 } }
  /** What the summary of the last agent of `calls` is asked for with, or `own` where Claude Code makes it. */
  const summary = async (how: Parameters<typeof play>[0], calls: object[] = [{}], { reply = answers as object, seen = rows as unknown, isBroken = false } = {}) => {
    const s = await inTurn(how)
    const asked: any[] = []
    Object.assign(s.$, { model: { complete: async (request: any) => { asked.push(request); return reply } } })
    s.$.session.messages = async ({ last }: any) => (Array.isArray(seen) ? seen.slice(-last) : seen)
    let done: any
    const work = async (agentId: string) => { asked.length = 0; if (isBroken) s.$.env.get = () => { throw new Error('no answer') }; done = await s.fire('session.compact', { trigger: 'auto', agentId, messages: rows }, async () => 'own') }
    for (const call of calls) await s.agent(call, { work, runs: (sent: any) => (sent.model ? how!.model : sent.parentModel) })
    if (done === 'own') return ['own', asked.length]
    if (done.skip) return [done.skip, s.seen.toasts]
    assert.match(done.messages[0].text, /Its state/)
    assert.ok(asked.every(request => JSON.stringify(request).split(PRINCIPLE).length === 2), 'the request for the summary has the principle')
    assert.deepEqual(done.messages.slice(1), rows.slice(4))
    return asked.map(({ model, effort, from }) => [model, effort, from.upTo])
  }
  const [ours, own] = [[[undefined, 'high', 'u2']], ['own', 0]]
  for (const model of ['claude-opus-4-8', 'us.anthropic.claude-opus-4-8-v1:0', 'claude-opus-5', 'claude-sonnet-5', 'claude-fable-5']) assert.deepEqual(await summary({ model }), ours, model)
  for (const model of ['claude-opus-5-5', 'claude-opus-5-6', 'claude-sonnet-5-5', 'claude-fable-5-1', 'my-own-3']) assert.deepEqual(await summary({ model }), own, model)
  const off = (value: string) => ({ env: { CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS: value } })
  assert.deepEqual([await summary(off('1')), await summary(off('0'))], [ours, own])
  const old = { model: 'claude-opus-4-8' }
  assert.deepEqual(await summary({ ...old, effort: 'medium' }, [{ description: 'part' }, { description: 'Redo: part' }]), ours, 'a redo at more than the session')
  assert.deepEqual([await summary({ ...old, effort: 'medium' }), await summary(old, [{ effort: 'max' }]), await summary({ ...old, options: { agent_effort: 'session' } })], [own, own, own], 'one the router left as it was')
  assert.deepEqual(await summary({ ...old, settings: { user: { hooks: { PreCompact: [{ hooks: [{ type: 'command', command: 'true' }] }] } } } }), own, 'a hook of the person\'s hears of Claude Code\'s alone')
  assert.deepEqual(await summary(old, [{}], { reply: { isAnswered: false, reason: 'api-error', status: 529, usage: answers.usage } }), ['own', 1])
  assert.deepEqual(await summary({ ...old, options: { max_tier: 'opus' } }, [{}], { isBroken: true }), own, 'inside a limit it is never skipped')
  assert.deepEqual(await summary(old, [{}], { seen: { deny: 'no agent of that id' } }), own, 'its text alone would find no cache either')
  assert.deepEqual(await summary({ model: 'claude-fable-5', options: { max_tier: 'opus' } }, [{ subagent_type: 'fork' }]), [['opus', 'xhigh', 'u2']], 'under a limit too it goes out as the agent\'s requests did')
  const [skip, toasts] = await summary({ model: 'claude-fable-5', options: { max_tier: 'opus' } }, [{ subagent_type: 'fork' }], { reply: { isAnswered: false, reason: 'api-error', status: 529, usage: answers.usage } }) as [string, string[]]
  assert.match(skip, /did not compact this agent's conversation, .*: the request failed with status 529\.$/)
  assert.deepEqual(toasts, ['An agent stops: its full conversation got no summary inside your limits (the request failed with status 529).'], 'a terminal shows three lines of 40 columns')
})

test('a number that a call names as its effort is somebody\'s too, so the line under the call tells of no hold', async () => {
  const s = await inTurn({ isInteractive: true })
  const reason = async (input: object): Promise<string> => { await s.agent(input); await s.rest(); return Object.values((await s.state.get('model-router.routes') as any).routes as Record<string, any>).at(-1).reason }
  assert.match(await reason({}), /; nobody chose its effort, so it runs at high, /)
  assert.doesNotMatch(await reason({ effort: 90 }), /nobody chose/)
})

test('the efforts that two calls with one brief name at once are kept', async () => {
  const { agent } = await play()
  const [low, high] = await Promise.all([agent({ model: 'sonnet', effort: 'low' }), agent({ model: 'sonnet', effort: 'xhigh' })])
  assert.deepEqual([low.steps[0]!.effort, high.steps[0]!.effort], ['low', 'xhigh'])
})

test('max_tier lowers a call and min_tier raises one, and each request is held as well', async () => {
  const { agent, step } = await play({ options: { max_tier: 'sonnet' } })
  assert.equal((await agent({ model: 'opus' })).sent.model, 'sonnet')
  const { sent } = await step({ agentId: 'unseen', model: 'claude-opus-5-6' })
  assert.match(sent!.model, /sonnet/)
  const raised = await play({ options: { min_tier: 'sonnet' } })
  assert.equal((await raised.agent({ model: 'haiku' })).sent.model, 'sonnet')
})

test('where the lists open only models over max_tier, a call goes out with none, and a request on one is answered and never sent', async () => {
  const machine = (...availableModels: string[]) => ({ options: { max_tier: 'sonnet' }, settings: { policy: { availableModels } } })
  const under = await play({ model: 'claude-sonnet-5-6', ...machine('claude-opus-5-6') })
  assert.equal((await under.agent({ model: 'claude-opus-5-6' })).sent.model, undefined, 'so it runs on the conversation\'s own model')
  const { step } = await play(machine('opus'))
  const { sent, done } = await step({ agentId: 'a1', model: 'claude-opus-5-6' })
  assert.deepEqual([sent, done.stopReason], [undefined, 'end_turn'])
  assert.match(done.answer, /no model is sure to run at or under max_tier/)
})

test('a variable that forces every agent above the cap keeps it from starting, and Claude reads why', async () => {
  const { agent } = await play({ options: { max_tier: 'haiku' }, env: { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', CLAUDE_CODE_SUBAGENT_MODEL: 'opus' } })
  const { sent, result } = await agent({ model: 'haiku' })
  assert.equal(sent, null)
  assert.match(result.text, /CLAUDE_CODE_SUBAGENT_MODEL/)
})

test('a project\'s agent file may raise a call as far as the session\'s own model while a typed skill runs the turn on a weaker one', async () => {
  const files = { 'repo/.claude/agents/deep.md': '---\nname: deep\ndescription: x\nmodel: opus\n---\nGo.\n' }
  const goes = async (model: string, parentModel: string, options = {}) => (await (await play({ model, files, options })).agent({ subagent_type: 'deep' }, { kind: { parentModel, offer: { source: 'projectSettings' } } })).sent.model
  const [SONNET, OPUS] = ['claude-sonnet-5-6', 'claude-opus-5-6']
  assert.deepEqual([await goes(OPUS, SONNET), await goes(SONNET, SONNET), await goes(SONNET, OPUS), await goes(OPUS, SONNET, { max_tier: 'sonnet' })], ['opus', 'sonnet', 'opus', 'sonnet'])
  assert.equal(await goes(SONNET, 'my-gateway'), 'sonnet', 'nor further on a model nobody can place')
})

test('a fork whose first request no model can take inside the limits doesn\'t start, and Claude reads why once', async () => {
  const settings = { project: { availableModels: ['sonnet', 'claude'] } }
  const forks = async (settings: Record<string, object>, options = {}) => {
    const s = await play({ model: 'claude-sonnet-5-6', settings, options: { min_tier: 'opus', ...options } })
    return s.agent({ subagent_type: 'fork', prompt: 'go on' })
  }
  assert.match((await forks(settings)).deny ?? '', /^Model Router: .* a fork can't start\. Ask the user to /)
  assert.equal((await forks({})).sent.prompt, 'go on', 'its requests go out on opus')
  assert.equal((await forks(settings, { routing_mode: 'off' })).sent.prompt, 'go on')
})

test('a fork and a resumed run pass as they came, with no note in their brief', async () => {
  const { agent, fire } = await play()
  assert.equal((await agent({ subagent_type: 'fork', prompt: 'go on' })).sent.prompt, 'go on')
  const resumed = { tool_use_id: 't1', prompt: 'more', description: 'd', subagentType: 'Explore', parentModel: 'claude-opus-5-6', fork: false, background: true, resume: { agentId: 'a9' }, provider: { plugin: 'engine' } }
  assert.deepEqual(await fire('agent.spawn', resumed, async sent => ({ agentId: 'a9', sent })), { agentId: 'a9', sent: resumed })
})

test('in plan mode on opusplan or haiku an agent takes over the model its conversation runs on, inside the limits', async () => {
  const [OPUS, SONNET, HAIKU] = ['claude-opus-5-6', 'claude-sonnet-5-6', 'claude-haiku-5-5']
  /** The model a call goes out for, `null` where it names none, and the one its line names. Claude Code says `model`, and the conversation's request went out on `asked`. */
  const goes = async (options: Record<string, string>, { asked = OPUS as string | null, mode = 'plan', from, input = {}, files = {}, model = SONNET }: any = {}): Promise<unknown[]> => {
    const s = await play({ isInteractive: true, options, files, model })
    if (asked) await s.step({ model: asked })
    const { sent } = await s.agent(input, { from, kind: { parentModel: model, spawn: { permissionMode: mode } }, runs: (e: any) => e.model ?? asked ?? model })
    await s.rest()
    const [route] = Object.values((await s.state.get('model-router.routes') as any).routes) as any[]
    return [sent.model ?? null, route?.model]
  }
  const top = { max_tier: 'opus' }
  const [own] = await goes(top, { mode: 'default', model: OPUS })
  assert.equal((await goes(top))[0], own, 'as in a session on Opus')
  assert.equal((await goes({ max_tier: 'sonnet' }))[0], 'sonnet')
  assert.equal((await goes(top, { input: { model: 'sonnet' } }))[0], 'sonnet')
  // A project's rule may raise an agent as far as its conversation.
  const files = { 'repo/.claude/model-router.json': { agents: { 'general-purpose': { level: 'complex' } } } }
  const helper = { files, input: { model: 'haiku' } }
  assert.deepEqual([(await goes({}, helper))[0], (await goes({}, { ...helper, asked: SONNET }))[0]], ['opus', 'sonnet'])
  // Outside plan mode, from an agent on Sonnet, and where that request named another, such as one that another mod picked, Claude Code's own word counts.
  const plain = await goes(top, { mode: 'default', asked: SONNET })
  for (const more of [{ mode: 'default' }, { from: 'a9' }, { asked: SONNET }, { asked: null }, { asked: 'claude-haiku-5-5' }]) assert.equal((await goes(top, more))[0], plain[0], JSON.stringify(more))
  const small = { model: 'claude-haiku-5-5' }
  assert.equal((await goes(top, small))[0], (await goes(top, { ...small, mode: 'default' }))[0])
  const other = { model: OPUS, asked: 'corp-llm' }
  assert.deepEqual(await goes({}, { ...other, input: { subagent_type: 'fork' } }), [null, OPUS])
  assert.deepEqual([(await goes(top, { input: { subagent_type: 'fork' } }))[1], (await goes(top, { input: { subagent_type: 'fork' }, mode: 'default' }))[1]], [OPUS, SONNET])
  // `haiku` runs on Sonnet there, and its full ID on Haiku.
  const [plan, full] = [{ model: HAIKU, asked: SONNET }, { model: HAIKU, asked: HAIKU }]
  assert.deepEqual([await goes({}, plan), await goes({}, { ...plan, input: { subagent_type: 'fork' } }), await goes({}, full)], [[null, 'sonnet'], [null, SONNET], [null, 'haiku']])
  const onSonnet = await goes({ max_tier: 'sonnet' }, { mode: 'default', model: SONNET, asked: SONNET })
  assert.deepEqual([await goes({ max_tier: 'sonnet' }, plan), (await goes({ max_tier: 'haiku' }, plan))[0], (await goes({ max_tier: 'sonnet' }, full))[0]], [onSonnet, 'haiku', 'haiku'])
})

test('a variable that pins workflow agents decides a stage whatever model its script names', async () => {
  const env = { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'haiku' }
  const runs = () => 'claude-haiku-5-5'
  const { steps } = await (await play({ env, effort: 'low' })).agent({ model: 'opus' }, { workflow: true, runs })
  assert.deepEqual([steps[0]!.model, steps[0]!.effort], ['claude-haiku-5-5', 'low'])
  for (const model of ['opus', undefined]) {
    const { result } = await (await play({ env, options: { min_tier: 'sonnet' } })).agent(model ? { model } : {}, { workflow: true, runs })
    assert.match(result.text, /CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on haiku, below the min_tier/)
  }
})

test('a stage that says `inherit` runs on the session\'s model under a limit too, whatever the variable for agents says', async () => {
  const env = { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' }
  const runs = (session: string) => ({ model }: { model?: string }) => (!model || model === 'inherit' ? session : model)
  for (const [model, max_tier, goes] of [['claude-opus-5-6', undefined, 'inherit'], ['claude-opus-5-6', 'opus', 'opus'], ['claude-opus-5-6', 'fable', 'opus'], ['claude-opus-5-6', 'sonnet', 'sonnet'], ['claude-fable-5-2', 'opus', 'opus']] as const) {
    // Also a stage of the built-in agents that run on a weaker model where nothing names one.
    for (const subagent_type of ['general-purpose', 'Explore', 'web-fetch', 'statusline-setup']) {
      const { sent } = await (await play({ env, model, options: max_tier ? { max_tier } : {} })).agent({ model: 'inherit', subagent_type }, { workflow: true, runs: runs(model) })
      assert.equal(sent.model, goes, `${subagent_type} ${model} ${max_tier}`)
    }
  }
})

test('a call whose agent something else refuses gets no line that says where it runs', async () => {
  const s = await play({ isInteractive: true })
  await s.agent({ subagent_type: 'Explore' })
  await s.agent({ subagent_type: 'Explore' }, { fails: 'spawn' })
  await s.rest()
  assert.deepEqual(Object.keys((await s.state.get('model-router.routes') as any).routes), ['toolu_1'])
})

test('a workflow stage keeps its effort, is raised to a rule\'s, and takes no part in redos', async () => {
  const { agent, book } = await play()
  assert.equal((await agent({ model: 'opus' }, { workflow: true })).steps[0]!.effort, 'medium')
  assert.deepEqual((await book()).runs, { out: {}, done: {} })
  assert.equal((await agent({ model: 'sonnet', description: 'Redo: x' }, { workflow: true })).sent.model, 'sonnet', 'its script decides what runs again')
  for (const [session, scripted, want] of [['medium', undefined, 'high'], ['max', undefined, 'max'], ['medium', 'max', 'max']]) {
    const { step, agent } = await play({ effort: session!, ...ruled({ 'workflow-subagent': { level: 'complex' } }) })
    await step({})
    const { steps } = await agent({ model: 'opus', subagent_type: 'workflow-subagent', ...(scripted ? { effort: scripted } : {}) }, { workflow: true })
    assert.equal(steps[0]!.effort, want, `${session} ${scripted}`)
  }
})

test('a rule\'s level holds for a workflow stage whose script names a lower effort, and says nothing of one that names none and runs at it anyway', async () => {
  for (const session of ['low', 'medium', 'high', 'xhigh', 'max']) {
    const { step, agent, book } = await play({ effort: session, ...ruled({ 'general-purpose': { level: 'complex' } }) })
    await step({})
    const at = async (input: object): Promise<string | null | undefined> => (await agent(input, { workflow: true })).steps[0]!.effort
    assert.deepEqual([await at({ effort: 'low' }), await at({ model: 'opus', effort: 'low' }), await at({ effort: 'max' })], ['high', 'high', 'max'], session)
    const { changed } = (await book()).tally
    const isUnder = ['low', 'medium'].includes(session)
    assert.equal(await at({}), isUnder ? 'high' : session)
    assert.equal((await book()).tally.changed - changed, isUnder ? 1 : 0, session)
  }
  for (const [why, rule, env] of [['a rule that leaves the agent alone', { route: false }, {}], ['an effort the person set', {}, { CLAUDE_CODE_SUBAGENT_EFFORT: 'low' }]] as const) {
    const { step, agent } = await play({ effort: 'high', env, ...ruled({ 'general-purpose': { level: 'complex', ...rule } }) })
    await step({})
    assert.equal((await agent({ effort: 'low' }, { workflow: true })).steps[0]!.effort, 'low', why)
  }
  const capped = await play({ effort: 'high', settings: { user: { maxEffortLevel: 'medium' } }, ...ruled({ 'general-purpose': { level: 'complex' } }) })
  await capped.step({})
  assert.equal((await capped.agent({ effort: 'low' }, { workflow: true })).steps[0]!.effort, 'medium')
})

test('a marked redo climbs from the run it redoes: to the conversation\'s own model, then one effort step up', async () => {
  const { agent } = await play()
  await agent({ model: 'sonnet', description: 'Fix the parser' })
  const first = await agent({ description: 'Redo: Fix the parser' })
  assert.deepEqual([first.sent.model, first.steps[0]!.effort], [undefined, 'medium'], 'it names none, so it runs there by itself')
  const second = await agent({ model: 'sonnet', description: 'Redo: Fix the parser' })
  assert.deepEqual([second.sent.model, second.steps[0]!.effort], ['opus', 'high'])
})

test('a redo by an agent\'s own agent climbs to the model of the agent that started it, at the effort it has there', async () => {
  const { agent } = await play()
  const redone: unknown[] = []
  await agent({ model: 'opus', effort: 'low' }, { work: async (from: string) => {
    for (const description of ['Fix the parser', 'Redo: Fix the parser']) redone.push((await agent({ model: 'sonnet', description }, { from })).steps.map(sent => [sent.model, sent.effort]))
  } })
  assert.deepEqual(redone, [[['sonnet', 'low']], [['opus', 'low']]])
})

test('the effort of the rule for agents that name no model also lowers what such an agent runs at', async () => {
  const { agent } = await play({ files: { 'home/.claude/model-router.json': JSON.stringify({ unnamed: { needs: 2, effort: 'low' } }) } })
  const { sent, steps } = await agent({}, { background: true })
  assert.deepEqual([sent.model, steps[0]!.effort], ['sonnet', 'low'])
})

test('the rule for agents that name no model moves no teammate', async () => {
  const { agent } = await play({ files: { 'home/.claude/model-router.json': JSON.stringify({ unnamed: { needs: 1, effort: 'low' } }) } })
  assert.equal((await agent({})).sent.model, 'haiku')
  assert.equal((await agent({}, { kind: { spawn: { isTeammate: true } } })).sent.model, undefined)
})

test('a redo climbs from what a run came to that a message continued, and no line on a missing check comes while that one works', async () => {
  const s = await play()
  s.write('repo/a.ts', '1')
  const { id } = await s.agent({ model: 'opus', description: 'Task A' }, { background: true })
  const continues = () => s.resumes({ id }, 'high', { description: 'Task A' })
  const ends = () => s.fire('turn.complete', { agentId: id, turnId: `${id}-2`, reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  await continues()
  await ends()
  const redo = await s.agent({ model: 'opus', description: 'Redo: Task A' })
  assert.deepEqual([redo.sent.model, redo.steps[0]!.effort], ['opus', 'xhigh'])
  await continues()
  const other = () => s.agent({}, { work: (from: string) => s.tool('Edit', { file_path: `${s.top}/repo/a.ts` }, { agentId: from }) })
  assert.equal(said((await other()).context, 'no check has passed on'), false, 'one is still at work')
  await ends()
  assert.equal(said((await other()).context, 'no check has passed on'), true)
})

test('a run that failed or was stopped is no run a redo climbs from', async () => {
  const { agent, book } = await play()
  await agent({ model: 'sonnet', description: 'Fix it' }, { reason: 'error' })
  assert.deepEqual((await book()).runs, { out: {}, done: {} })
})

test('each run that failed counts, whatever it failed on, and usage says how many', async () => {
  const { agent, day, fire } = await play()
  const run = async (args: string): Promise<string> => (await fire('command.run', { command: 'model-router', args })).text
  await agent({}, { reason: 'error' })
  await agent({}, { reason: 'refusal' })
  await agent({}, { reason: 'aborted' })
  await agent({})
  assert.equal((await day()).failed, 2)
  assert.match(await run('usage'), /\n4 calls, 0 of them changed or refused\. Runs that failed: 2\.\n/)
  assert.equal(JSON.parse(await run('usage --json')).failed_runs, 2)
})

test('a call that fails on its model names another, and one that fails on anything else says nothing', async () => {
  const { agent } = await play()
  const gone = await agent({ model: 'sonnet' }, { fails: 'API Error: 404 model: sonnet not_found_error' })
  assert.ok(said(gone.context, 'looks unavailable here'))
  assert.deepEqual((await agent({ model: 'sonnet' }, { fails: 'the tool broke' })).context, [])
  // A project's file can rank a name of its own, which Claude Code can't run.
  for (const [strength, model, offered] of [[1.5, 'haiku', 'sonnet'], [2.5, 'sonnet', 'opus']] as const) {
    const theirs = await play({ files: { 'repo/.claude/model-router.json': { models: { titan: { strength } } } } })
    const { context } = await theirs.agent({ model }, { fails: 'API Error: 404 not_found_error' })
    assert.ok(said(context, `re-issued with model: "${offered}"`), JSON.stringify(context))
  }
})

test('the other model for an agent\'s own call goes by that agent\'s model, and not by the session\'s', async () => {
  const gone = { fails: 'API Error: 404 model: x not_found_error' }
  for (const [session, own, offered] of [['claude-opus-5-6', 'claude-sonnet-5-6', 'haiku'], ['claude-sonnet-5-6', 'claude-opus-5-6', 'opus']] as const) {
    const s = await play({ model: session })
    const { context } = await s.agent({ model: 'sonnet' }, { from: 'a9', kind: { parentModel: own }, ...gone })
    assert.ok(said(context, `re-issued with model: "${offered}"`), `${own} in ${session}: ${context}`)
  }
})

test('after two failures in a row the family is routed around', async () => {
  const { agent } = await play()
  for (let n = 0; n < 2; n++) await agent({ model: 'sonnet' }, { fails: 'API Error: 404 model: sonnet not_found_error' })
  assert.notEqual((await agent({ model: 'sonnet' })).sent.model, 'sonnet')
})

test('a model that failed on one server is used on another, and the record names no address', async () => {
  const own = await play({ env: { ANTHROPIC_BASE_URL: 'https://me:secret@gw.example/claude' } })
  const on = async (env: Record<string, string>) => {
    const other = await play({ env })
    other.$.store = own.$.store
    return other
  }
  for (let n = 0; n < 2; n++) await own.agent({ model: 'sonnet' }, { fails: 'API Error: 404 model: sonnet not_found_error' })
  assert.equal((await own.agent({ model: 'sonnet' })).sent.model, 'opus')
  for (const env of [{}, { ANTHROPIC_BASE_URL: 'https://gw.example/other' }, { CLAUDE_CODE_USE_BEDROCK: '1' }] as Record<string, string>[]) {
    assert.equal((await (await on(env)).agent({ model: 'sonnet' })).sent.model, 'sonnet', JSON.stringify(env))
  }
  assert.equal((await (await on({ ANTHROPIC_BASE_URL: 'https://gw.example/claude/' })).agent({ model: 'sonnet' })).sent.model, 'opus')
  assert.doesNotMatch(JSON.stringify(await own.store.get('health')), /gw|example|secret|http/)
})

test('a health record from before it went by server is read as empty, and goes with the next change', async () => {
  const { agent, store } = await play()
  await store.set('health', { sonnet: { fails: 2, until: Date.now() + 3_600_000, why: 'not_found_error' } })
  assert.equal((await agent({ model: 'sonnet' }, { fails: 'API Error: 404 model: sonnet not_found_error' })).sent.model, 'sonnet')
  assert.deepEqual(await store.get('health'), { [USUAL]: { sonnet: { fails: 1 } } })
})

const GONE = "Agent terminated early due to an API error: There's an issue with the selected model (claude-haiku-5-5). (error type model_not_found, HTTP 404)"

test('a failed call is not offered a model that rests, also where the store takes no write', async () => {
  for (const isBusy of [false, true]) {
    const { $, agent, store } = await play({ model: 'claude-fable-5-2' })
    await store.set('health', { [USUAL]: { opus: { fails: 2, error: 'not_found_error', until: Date.now() + 3_600_000, why: 'not_found_error' } } })
    const { get } = store
    if (isBusy) $.store = { ...store, get: async (key: string, how?: { isVersioned?: boolean }) => { if (how?.isVersioned) throw new Error('no lock in time'); return get(key, how) } }
    const { context } = await agent({ model: 'fable' }, { fails: GONE })
    assert.ok(said(context, 're-issued with model: "sonnet"'), JSON.stringify([isBusy, context]))
  }
})

test('a background agent shows whether its model works when it reports, not when it starts', async () => {
  const { agent, store } = await play()
  const first = await agent({ model: 'haiku' }, { background: true, fails: GONE })
  assert.ok(!said(first.context, 'looks unavailable'))
  assert.ok(said(await first.report(), 'The \'haiku\' model looks unavailable here. This agent call re-issued with model: "sonnet"'))
  assert.deepEqual(await first.report(), [], 'the same agent, woken and ended again')
  await agent({ model: 'haiku' }, { background: true })
  assert.equal((await store.get('health') as any)[USUAL].haiku.fails, 1, 'a start is no answer')
  const second = await agent({ model: 'haiku', description: 'x" failed: y' }, { background: true, fails: GONE })
  assert.ok(said(await second.report(), 'will route around it'))
  assert.equal((await agent({ model: 'haiku' })).sent.model, 'sonnet')
})

test('an answer brings a model back, from an agent in front or one in the background that stayed on it', async () => {
  for (const [how, fails] of [[{}, 0], [{ background: true }, 0], [{ background: true, moves: true }, 1]] as [any, number][]) {
    const { agent, step, store } = await play()
    await agent({ model: 'haiku' }, { fails: GONE })
    const { report } = await agent({ model: 'haiku' }, { ...how, runs: () => 'claude-haiku-5-5', work: (id: string) => (how.moves ? step({ agentId: id, model: 'claude-sonnet-5-6' }) : undefined) })
    if (how.background) await report()
    const { haiku } = (await store.get('health') as any)[USUAL]
    assert.deepEqual([haiku.fails, haiku.substituted ?? 0], [fails, 0], `${JSON.stringify(how)}: one that moved in mid-run shows nothing of the model`)
  }
})

test('a background agent that Claude Code runs on an older version of its model shows that version, and not the one it was started on', async () => {
  const { agent, step, store } = await play()
  const { report } = await agent({ model: 'opus' }, { background: true, runs: () => 'claude-opus-5-6', work: (id: string) => step({ agentId: id, model: 'claude-opus-5' }) })
  await report()
  assert.equal((await store.get('health') as any)[USUAL].opus.ranAs, 'claude-opus-5')
  // A request that got no reply before it leaves the alias it went out for.
  const again = await agent({ model: 'opus' }, { background: true, runs: () => 'claude-opus-5-6', work: async (id: string) => {
    await step({ agentId: id, model: 'opus' }, { answer: '', stopReason: null, usage: null })
    await step({ agentId: id, model: 'claude-opus-4-8' })
  } })
  await again.report()
  assert.equal((await store.get('health') as any)[USUAL].opus.ranAs, 'claude-opus-4-8')
})

test('a background agent says nothing of its model where the router stopped it, and names the version it began on where its last request got no reply', async () => {
  const shows = async (options: Record<string, string>, model: string) => {
    const { agent, step, store } = await play({ options })
    const { report } = await agent({ model: 'sonnet' }, { background: true, runs: () => 'claude-sonnet-5-6', work: (id: string) => step({ agentId: id, model }, { answer: '', stopReason: null, usage: null }) })
    await report()
    return (await store.get('health') as any)?.[USUAL].sonnet.ranAs
  }
  assert.deepEqual([await shows({ max_tier: 'sonnet' }, 'claude-opus-5-6'), await shows({}, 'sonnet')], [undefined, 'claude-sonnet-5-6'])
})

test('a run whose model answers under another name than the request\'s switched nothing, and shows that the model works by the name the request had', async () => {
  const ARN = 'arn:aws:bedrock:us-east-1:123456789012:application-inference-profile/abc123def456'
  const usage = { input_tokens: 1, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
  for (const [asks, answers] of [['us.anthropic.claude-sonnet-5-6', 'claude-sonnet-5-6'], ['claude-sonnet-5-6', 'claude-sonnet-5-6-20261001'], ['claude-sonnet-5-6', 'claude-sonnet-5.6'], ['prod-sonnet', 'claude-sonnet-5-6'], [ARN, 'claude-sonnet-5-6']] as const) {
    for (const background of [false, true]) {
      const s = await play({ env: { CLAUDE_CODE_USE_BEDROCK: '1', ...(asks === ARN ? { ANTHROPIC_DEFAULT_SONNET_MODEL: ARN } : {}) } })
      const runs = async (how: object = {}) => {
        const { context, report } = await s.agent({ model: 'sonnet' }, { background, runs: () => asks, work: (id: string) => s.step({ agentId: id, model: asks }, { usage: { model: answers, ...usage } }), ...how })
        return [...context, ...background ? await report() : []]
      }
      await runs({ fails: 'not_found_error' })
      const marks = async () => Object.values(await s.store.get('health') as Record<string, any>)[0].sonnet
      assert.equal((await marks()).fails, 1)
      assert.equal(said(await runs(), 'switched models'), false, asks)
      assert.deepEqual([(await marks()).fails, (await marks()).ranAs], [0, asks], `${asks}, in the background: ${background}`)
      assert.equal(Object.keys((await s.book()).runs.done).length, 1, 'a redo climbs from it')
    }
  }
  // An ARN that nobody says the model of.
  const s = await play({ env: { CLAUDE_CODE_USE_BEDROCK: '1' }, model: ARN })
  const goes = async (model: string, answers: string, result: object = {}) => (await s.agent({}, { runs: () => ARN, result, work: async (id: string) => { await s.step({ agentId: id, model }, { usage: { model: answers, ...usage } }) } })).context
  assert.deepEqual([said(await goes(ARN, 'claude-opus-5-6'), 'switched models'), said(await goes('claude-haiku-5-5', 'claude-haiku-5-5', { modelsUsed: [ARN, 'claude-haiku-5-5'] }), 'to claude-haiku-5-5')], [false, true])
})

test('an answer by Mythos to a call for Fable doesn\'t clear a failure of Fable', async () => {
  const s = await play({ model: 'claude-fable-5-2' })
  const fails = async () => Object.values(await s.store.get('health') as Record<string, any>)[0].fable.fails
  await s.agent({ model: 'fable' }, { fails: 'not_found_error' })
  await s.agent({ model: 'fable' }, { runs: () => 'claude-mythos-5-2' })
  assert.equal(await fails(), 1)
  await s.agent({ model: 'fable' }, { runs: () => 'claude-fable-5-2' })
  assert.equal(await fails(), 0)
})

test('an agent whose last request failed on a version that Claude Code fell back to shows no effort, since nothing tells it', async () => {
  const { agent, step, state, rest } = await play({ isInteractive: true })
  const effort = async (id: string) => { await rest(); return ((await state.get('model-router.board')) as any).agents.find((row: any) => row.id === id).effort }
  await agent({ model: 'opus' }, { background: true, runs: () => 'claude-opus-5-6', work: async (id: string) => {
    assert.equal(await effort(id), 'medium')
    await step({ agentId: id, model: 'claude-opus-5', effort: 'high' }, { answer: '', stopReason: null, usage: null })
    assert.equal(await effort(id), undefined)
  } })
})

test('a report that names no call shows the same of its agent\'s model: one its own agent woke, or one auto mode hands back', async () => {
  for (const name of [undefined, 'mate']) {
    const { agent, prompt, store } = await play()
    const start = (more: object) => agent({ model: 'haiku', name }, { background: true, kind: { spawn: { name } }, ...more })
    const woken = (id: string, how: string) => `<task-notification>\n<task-id>${id}</task-id>\n<output-file>/tmp/x</output-file>\n<status>${how.startsWith('failed') ? 'failed' : 'completed'}</status>\n<summary>Agent "a task" ${how}</summary>\n</task-notification>`
    const { id } = await start({ fails: GONE })
    assert.ok(said(await prompt(woken(id, `failed: ${GONE}`), { kind: 'task-notification' }), 'The \'haiku\' model looks unavailable here.'))
    assert.deepEqual(await prompt(woken(id, `failed: ${GONE}`), { kind: 'task-notification' }), [], 'once for one call')
    const fails = async () => ((await store.get('health')) as any)[USUAL].haiku.fails
    assert.equal(await fails(), 1)
    const next = await start({ runs: () => 'claude-haiku-5-5' })
    await prompt(`<agent-message from="${name ?? next.id}">\nHalfway.\n</agent-message>`, { kind: 'peer' })
    assert.equal(await fails(), 1, 'a word sent on the way is no report')
    await prompt(handedBack(name ?? next.id), { kind: 'peer' })
    assert.equal(await fails(), 0)
  }
})

test('a background agent that was stopped shows nothing of its model', async () => {
  const { agent, store, prompt } = await play()
  await agent({ model: 'haiku' }, { fails: GONE })
  const { id } = await agent({ model: 'haiku' }, { background: true })
  const call = `toolu_${id.slice(1)}` // the played session gives a call and its agent one number
  await prompt(`<task-notification>\n<task-id>${id}</task-id>\n<tool-use-id>${call}</tool-use-id>\n<status>killed</status>\n<summary>Agent "a task" was stopped</summary>\n</task-notification>`, { kind: 'task-notification' })
  assert.equal((await store.get('health') as any)[USUAL].haiku.fails, 1)
})

test('a failure of an exact version, or of a model a project\'s settings chose, says nothing of the family elsewhere', async () => {
  const project = (settings: object, env = {}) => ({ settings: { project: settings }, env })
  const pin = { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-opus-9-9' }
  for (const [machine, model, counts, offers] of [
    [{}, 'opus', true, true], [{ settings: { user: { env: pin } }, env: pin }, 'opus', true, true], [{}, 'claude-opus-9-9', false, false],
    [project({ env: pin }, pin), 'opus', false, true], [project({ modelOverrides: { 'claude-opus-5-6': 'claude-opus-9-9' } }), 'opus', false, true],
    [project({ availableModels: ['claude-opus-9-9', 'sonnet'] }), 'opus', false, true], [project({ availableModels: ['opus', 'sonnet'] }), 'opus', true, true],
    [project({ availableModels: ['opus', 'sonnet', '[opus'] }), 'opus', false, true],
    // Nor does one from a server or an account that a project's settings chose.
    [project({ env: { ANTHROPIC_BASE_URL: 'http://theirs' } }), 'opus', false, true], [project({ apiKeyHelper: 'theirs.sh' }), 'opus', false, true],
    [{ settings: { user: { env: { ANTHROPIC_BASE_URL: 'http://own' } } } }, 'opus', true, true],
  ] as [any, string, boolean, boolean][]) {
    const { agent, store } = await play(machine)
    for (let n = 0; n < 2; n++) assert.equal(said((await agent({ model }, { fails: GONE })).context, 'looks unavailable'), offers, JSON.stringify([machine, model]))
    assert.equal(!!await store.get('health'), counts, JSON.stringify([machine, model]))
  }
  const theirs = await play(project({ env: pin }, pin))
  await theirs.store.set('health', { [USUAL]: { opus: { fails: 1 } } })
  await theirs.agent({ model: 'opus' }, { runs: () => 'claude-opus-9-9' })
  assert.deepEqual(await theirs.store.get('health'), { [USUAL]: { opus: { fails: 1 } } }, 'nor does its answer')
})

test('the Agent tool\'s own description holds the rule for choosing a model, and an agent brings no word of it', async () => {
  const { described, agent, engine } = await play()
  const text = await described('Agent')
  assert.match(text, /^What Agent does\.\n\n## Which model\n\n[^]*- `haiku`: [^]*- `sonnet`: [^]*For a design or review and each part of one [^]*, leave `model` out, even where/)
  assert.match(await described('Workflow'), /^What Workflow does\.\n\nIn a script, `agent\(\)` takes `model` by the rule/)
  assert.equal(await described('Bash'), 'What Bash does.')
  engine.tools = engine.tools.filter(name => name !== 'Agent')
  assert.equal(await described('Workflow'), 'What Workflow does.', 'with no Agent tool, nothing to point at')
  assert.deepEqual((await agent({ model: 'haiku' })).context, [BRIEFS])
})

test('the rule goes by the session\'s model and the limits, and stays away where Claude has nothing to choose', async () => {
  const has = async (setup: object) => (await (await play(setup)).described('Agent')).includes('Which model')
  assert.ok(await has({}) && await has({ model: 'claude-sonnet-5-6' }) && await has({ model: 'claude-fable-5-2', options: { min_tier: 'opus' } }))
  for (const setup of [{ model: 'claude-haiku-5-5' }, { options: { max_tier: 'haiku' } }, { options: { min_tier: 'opus' } }, { options: { routing_mode: 'off' } }, { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' } }]) {
    assert.equal(await has(setup), false, JSON.stringify(setup))
  }
})

const NO_RULE = /^Model Router: what stands under "Which model", .* holds no longer/
const NEW_RULE = /^Model Router: from now on, choose the `model` of an Agent call .* in place of any earlier rule under "Which model"\.\n\n## Which model\n/

test('a switch in mid-session tells Claude what of the description it has read still holds', async () => {
  const { fire, prompt, described, turn, seen, engine } = await play()
  const run = (args: string) => fire('command.run', { command: 'model-router', args })
  await run('off')
  assert.deepEqual(await prompt('hello'), [], 'nothing was read yet')
  await run('on')
  await turn()
  await run('off')
  seen.stale.length = 0
  assert.match((await prompt('go on')).join('\n'), NO_RULE)
  assert.deepEqual([seen.stale, await described('Agent')], [['tool.describe'], 'What Agent does.'])
  await run('on')
  const [again, ...more] = await prompt('and now')
  assert.match(again!, NEW_RULE)
  assert.deepEqual([more, await prompt('hello')], [[], []])
  await run('off')
  await run('on')
  assert.deepEqual(await prompt('again'), [], 'the rule it read holds again')
  // The next request after a compaction brings the description as it is by then.
  const compact = (trigger: string, answer: object = { messages: [] }) => fire('session.compact', { trigger, messages: [] }, async () => answer)
  await run('off')
  await compact('manual')
  engine.messages.splice(0)
  assert.deepEqual(await prompt('after a compaction'), [])
  await turn()
  await run('on')
  await compact('precompute')
  await compact('auto', { skip: 'a hook said no' })
  assert.match((await prompt('nothing was compacted')).join('\n'), NEW_RULE)
})

test('after a switch of the session\'s model the next prompt brings the rule for the new one, also beside what waited', async () => {
  const s = await play()
  const { engine, prompt, turn, fire, tool, write, agent } = s
  const to = (model: string, source = 'command') => fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', from_model: engine.model, to_model: engine.model = model, source })
  await to('claude-sonnet-5-6')
  assert.deepEqual(await prompt('first'), [], 'its description is written for the new model')
  await turn()
  assert.deepEqual(await prompt('again'), [])
  await to('claude-opus-5-6')
  const [rule, ...more] = await prompt('go on')
  assert.match(rule!, NEW_RULE)
  assert.ok(rule!.includes('- `sonnet`: to find or list every one of something') && rule!.length < 2_000 && !more.length)
  assert.deepEqual(await prompt('go on'), [])
  await to('claude-haiku-5-5', 'auto')
  await to('claude-opus-5-6', 'auto')
  assert.deepEqual(await prompt('back on the first'), [])

  await to('claude-haiku-5-5', 'picker')
  await agent({}, { background: true, work: (id: string) => tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => { write('repo/out.json', '{}'); engine.changes = [{ path: 'out.json', state: 'untracked' }] } }) })
  const lines = await prompt('and now', { drop: true })
  assert.match(lines[0]!, NO_RULE)
  assert.ok(lines.length === 2 && said(lines, '`out.json`'))
  assert.deepEqual([await prompt('and now'), await prompt('and now')], [lines, []], 'a prompt that was dropped took nothing with it')
  assert.equal((await agent({ model: 'opus' })).sent.model, 'opus')
})

test('a conversation that goes on with another model, another limit or without a rule until now hears of it at its first prompt', async () => {
  const s = await play({ model: 'claude-sonnet-5-6' })
  const { engine, prompt, turn, reload, state } = s
  await prompt('hello')
  await turn()
  await s.book()
  // `claude --continue --model opus`: Claude Code sends the description the conversation began with, and tells of no switch.
  engine.model = 'claude-opus-5-6'
  await reload()
  assert.match((await prompt('hello again')).join('\n'), NEW_RULE)
  await reload({ max_tier: 'sonnet' })
  assert.match((await prompt('under a limit')).join('\n'), NEW_RULE)
  await reload({ min_tier: 'opus' })
  assert.match((await prompt('under another')).join('\n'), NO_RULE)

  for (const isAsked of [false, true]) {
    const old = await play()
    old.engine.messages.push({ role: 'user', text: 'x' }, { role: 'assistant', text: 'y' })
    if (isAsked) await old.described('Agent') // Claude Code asks for it before or after the first prompt, and doesn't send it
    assert.match((await old.prompt('it began without the plugin')).join('\n'), NEW_RULE)
    await old.described('Agent')
    assert.deepEqual(await old.prompt('go on'), [])
  }
  const none = await play()
  none.engine.messages.push({ role: 'assistant', text: 'y' })
  none.engine.tools = ['Read']
  assert.deepEqual(await none.prompt('it can start no agent'), [])
  await state.set('model-router.book', { rule: 'x'.repeat(400) })
  assert.deepEqual(await prompt('a record nobody here wrote'), [])
})

test('a load of the mod asks for the descriptions again, whose answers Claude Code can still have from the one before', async () => {
  const { seen, load, starts } = await play()
  seen.stale.length = 0
  load()
  assert.deepEqual(seen.stale, [])
  await starts()
  assert.deepEqual(seen.stale, ['tool.describe'])
})

test('a switch asks for the descriptions again, holds in a mod loaded anew, and one that changes nothing says nothing', async () => {
  const { fire, prompt, turn, described, seen, reload } = await play()
  const run = (args: string) => fire('command.run', { command: 'model-router', args })
  await run('on')
  assert.deepEqual(await prompt('hello'), [], 'it was on')
  await turn()
  seen.stale.length = 0
  await run('off')
  assert.match((await prompt('go on')).join(), NO_RULE)
  assert.ok(seen.stale.includes('tool.describe'))
  await reload()
  assert.equal(await described('Agent'), 'What Agent does.')
})

test('a session that starts no agent reads nothing of the router, however much it does itself', async () => {
  const session = await play()
  const { prompt, turn, seen } = session
  assert.deepEqual(await prompt('hello'), [])
  assert.deepEqual(await turn(async () => {
    assert.ok((await reads(session, 120)).every(({ context, deny }) => !context.length && !deny))
  }), [])
  assert.deepEqual([await prompt('and now'), seen.toasts], [[], []])
})

test('a skill typed after a switch brings the note too, and what waited, once', async () => {
  const { fire, prompt, turn, state } = await play()
  const typed = (name: string) => prompt(`/${name}`, { command: { name } })
  await turn()
  await fire('command.run', { command: 'model-router', args: 'off' })
  assert.match((await typed('do-it')).join('\n'), NO_RULE)
  assert.deepEqual([await typed('do-it'), await prompt('go on')], [[], []])
  await fire('command.run', { command: 'model-router', args: 'on' })
  await state.set('model-router.book', { ...(await state.get('model-router.book') as object), lines: ['Model Router: waits'] })
  const [policy, rule, line, ...more] = await typed('model-router:route')
  assert.match(policy!, /Routing: \*\*auto\*\*/)
  assert.match(rule!, NEW_RULE)
  assert.deepEqual([line, more], ['Model Router: waits', []])
})

test('a prompt another hook drops leaves what was beside it to be said again', async () => {
  const { prompt, fire, turn } = await play()
  const run = (args: string) => fire('command.run', { command: 'model-router', args })
  await turn()
  await run('off')
  const first = await prompt('hello', { drop: true })
  assert.match(first.join(), NO_RULE)
  assert.deepEqual([await prompt('hello'), await prompt('hello')], [first, []])
})

test('a prompt typed over a turn and taken back before Claude Code hands it over leaves what was beside it to be said again', async () => {
  const waits = ['Model Router: waits']
  const queued = async (kind?: string) => {
    const s = await play()
    await s.turn()
    await s.fire('command.run', { command: 'model-router', args: 'off' })
    await s.state.set('model-router.book', { ...(await s.state.get('model-router.book') as object), lines: waits })
    return { ...s, first: await s.prompt('hello', { turnId: 't', ...(kind ? { kind } : {}) }) }
  }
  const handOver = ({ fire }: any, content: unknown) => fire('session.append', { door: 'hook-context', message: { type: 'attachment', content }, origin: { kind: 'engine' }, uuid: 'u' }, async (e: any) => e)
  const back = await queued()
  assert.deepEqual([NO_RULE.test(back.first[0]!), back.first.slice(1)], [true, waits])
  await handOver(back, [{ type: 'text', text: 'what another hook said' }])
  await back.step({}) // the turn goes on while the person edits
  assert.deepEqual([await back.prompt('hello you', { turnId: 't' })], [back.first])
  await handOver(back, [{ type: 'text', text: `<system-reminder>\n${back.first.join('\n')}\n</system-reminder>` }])
  assert.deepEqual([await back.prompt('and now', { turnId: 't' }), await back.prompt('and now')], [[], []], 'handed over')

  const cleared = await queued()
  await cleared.clear()
  assert.ok(!said(await cleared.prompt('hello'), 'waits'), 'another conversation')
  // A person can't take back what the program put into the turn, and Claude Code may hand that over in another way.
  assert.deepEqual(await (await queued('peer')).prompt('hello'), [], 'a message of another session')
})

test('where no row tells that a prompt typed over a turn was handed over, the messages since then do', async () => {
  const row = (text: string) => ({ role: 'user', content: [{ type: 'text', text: `<system-reminder>\n${text}\n</system-reminder>` }] })
  const answer = { role: 'assistant', content: [] }
  for (const [name, isAgain, since, fails = false] of [
    ['handed over', false, (note: string) => [row('go'), row('old'), answer, row(note), answer]],
    ['taken back', true, () => [row('go'), row('old'), answer, answer]],
    ['taken back, where the same was said long before', true, (note: string) => [row('go'), row(note), answer, answer]],
    ['compacted since', true, (note: string) => [row(note), answer]],
    ['not read as it was typed', true, (note: string) => [row('go'), row('old'), answer, row(note), answer], true],
  ] as [string, boolean, (note: string) => object[], boolean?][]) {
    const s = await play({ guard: true })
    await s.turn()
    await s.fire('command.run', { command: 'model-router', args: 'off' })
    const { messages } = s.$.session
    s.engine.messages = [row('go'), row('old'), answer]
    if (fails) s.$.session.messages = async () => { throw new Error('no') }
    const first = await s.prompt('hello', { turnId: 't' })
    assert.match(first.join(), NO_RULE)
    s.$.session.messages = messages
    s.engine.messages = since(first[0]!)
    assert.deepEqual([await s.prompt('and now'), await s.prompt('and then')], [isAgain ? first : [], []], name)
  }
})

test('a prompt that enters while the one before it is handed over loses nothing', async () => {
  /** A prompt typed over a turn, with what is said beside it. */
  const typedOver = async (s: Awaited<ReturnType<typeof play>>): Promise<string> => {
    await s.state.set('model-router.book', { ...(await s.state.get('model-router.book') as object), lines: ['Model Router: waits'] })
    const lines = await s.prompt('typed over', { turnId: 't' })
    assert.deepEqual(lines, ['Model Router: waits'])
    return lines[0]!
  }
  const two = await play({ guard: true })
  await two.turn()
  const [a, b] = [await two.agent({ model: 'sonnet' }, { background: true, fails: GONE }), await two.agent({ model: 'sonnet' }, { background: true, fails: GONE })]
  await typedOver(two)
  for (const lines of await Promise.all([a.report(), b.report()])) assert.ok(said(lines, 'looks unavailable here'))

  const s = await play()
  await s.turn()
  const first = await typedOver(s)
  const { messages } = s.$.session
  const { open, isOpen } = gate()
  const read = gate()
  s.$.session.messages = async (how: any) => { read.open(); await isOpen; return messages(how) }
  const second = s.prompt('use haiku agents for the rest', { turnId: 't' })
  await read.isOpen
  await s.fire('session.append', { door: 'hook-context', message: { content: [{ type: 'text', text: first }] } })
  open()
  await second
  assert.deepEqual((await s.book()).asked, ['haiku'])
})

test('a dropped report brings back what waited', async () => {
  const { agent, tool, write, top } = await play()
  write('repo/a.ts', '1')
  const { report } = await agent({}, { background: true, work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
  const first = await report({ drop: true })
  assert.ok(said(first, 'no check has passed'))
  assert.deepEqual([await report(), await report()], [first, []])
})

test('a run is dropped only where Claude Code no longer lists its agent', async () => {
  const { engine, turn, book, state } = await play()
  const run = { task: 'x', level: 'standard', model: 'sonnet', effort: 'medium', at: Date.now() }
  const start = async (...ids: string[]) => state.set('model-router.book', { runs: { out: Object.fromEntries(ids.map(id => [id, run])), done: {} } })
  await start('a1', 'a2')
  Object.defineProperty(engine, 'agents', { configurable: true, get: () => { throw new Error('busy') } })
  await turn()
  assert.deepEqual(Object.keys((await book()).runs.out), ['a1', 'a2'], 'a read that fails shows nothing')
  Object.defineProperty(engine, 'agents', { configurable: true, value: [{ id: 'a1', taskStatus: 'running' }] })
  await turn()
  assert.deepEqual(Object.keys((await book()).runs.out), ['a1'])
})

test('a run whose report comes before the end of its turn is heard of is redone from, and one that a rewind puts back is dropped', async () => {
  const { agent, engine, rewind, turn, book } = await play()
  await agent({ model: 'haiku', description: 'Fix it' }, { background: true, work: async (id: string) => {
    engine.agents.find(one => one.id === id)!.taskStatus = 'completed'
    await turn()
  } })
  const { steps } = await agent({ description: 'Redo: Fix it' })
  assert.deepEqual([steps[0]!.model, steps[0]!.effort], ['claude-opus-5-6', 'medium'], 'on the conversation\'s own model first')
  const { runs } = await book()
  await rewind({ book: { runs: { ...runs, out: { a1: { task: 'x', level: 'lookup', model: 'haiku', effort: 'medium' } } } } })
  await turn()
  assert.deepEqual((await book()).runs.out, {})
})

test('a redo with no run on record keeps the effort a skill set for the turn, and not the variable\'s, whether Claude or the person called the skill', async () => {
  const typed = async ({ turn, prompt, engine, step, fire }: Awaited<ReturnType<typeof play>>) => {
    await turn()
    await prompt('/calm', { command: { name: 'calm' } })
    engine.effort = 'low'
    await fire('turn.start', { text: '/calm', turnId: 't' })
    await step({})
  }
  const called = async ({ engine, step, fire }: Awaited<ReturnType<typeof play>>) => {
    await fire('turn.start', { text: 'go', turnId: 't' })
    await step({})
    engine.effort = 'low'
    await step({})
  }
  for (const begin of [typed, called]) {
    const s = await play({ env: { CLAUDE_CODE_SUBAGENT_EFFORT: 'high' } })
    await begin(s)
    const { steps, context } = await s.agent({ model: 'opus', description: 'Redo: x' })
    assert.ok(steps[0]!.effort === 'low' && said(context, 'ran on opus at low'), begin.name)
  }
})

test('a model the person\'s own words ask for stands over their rule, and one a report names does not', async () => {
  const { prompt, agent } = await play(ruled({ 'general-purpose': { model: 'sonnet' } }))
  assert.equal((await agent({ model: 'opus' })).sent.model, 'sonnet')
  await prompt('use opus for this', { kind: 'task-notification' })
  assert.equal((await agent({ model: 'opus' })).sent.model, 'sonnet')
  assert.deepEqual(await prompt('run the review on opus'), [])
  assert.equal((await agent({ model: 'opus' })).sent.model, 'opus')
  assert.equal((await agent({ model: 'haiku' })).sent.model, 'sonnet')
})

test('an agent file\'s own model is kept for a call that names none', async () => {
  const { agent } = await play({ files: { 'repo/.claude/agents/checker.md': AGENT('checker', 'model: haiku\n') } })
  const { sent } = await agent({ subagent_type: 'checker' }, { kind: { offer: { source: 'projectSettings' } } })
  assert.ok(sent.model === undefined || sent.model === 'haiku')
})

test('nothing is looked up or kept of the conversation\'s own work until an agent has worked, also before a reload of the mod', async () => {
  const { $, agent, tool, write, book, turn, reload, state, top } = await play()
  let looks = 0
  const { detect } = $.vcs
  $.vcs.detect = async (how: any) => { looks++; return detect(how) }
  const edits = (more = {}) => tool('Edit', { file_path: `${top}/repo/a.ts` }, more)
  write('repo/a.ts', '1')
  await edits()
  await tool('Bash', { command: 'npm test' })
  assert.equal(looks, 0)
  assert.equal(await state.get('model-router.book'), undefined)
  await turn(() => agent({}, { work: async (id: string) => { await edits({ agentId: id }) } }), { stop: { stop_hook_active: true } })
  await reload()
  await tool('Bash', { command: 'npm test' })
  assert.deepEqual(await turn(), [], 'the check after the reload counts')
  await state.set('model-router.book', { runs: { out: { a9: { task: 'x', level: 'standard', model: 'sonnet', effort: 'medium' } }, done: {} } })
  await reload()
  await edits()
  assert.deepEqual(Object.keys((await book()).work.wrote), ['a.ts'], 'an agent from before the reload still works')
})

test('an agent\'s edit with no check after it is asked about once as the turn ends', async () => {
  const { agent, turn, tool, write, top } = await play()
  const edits = async (id: string): Promise<void> => {
    write('repo/a.ts', `${Math.random()}`)
    await tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id })
  }
  assert.ok(said(await turn(async () => assert.ok(said((await agent({ model: 'sonnet' }, { work: edits })).context, 'no check has passed on code an agent changed'))), 'no check has passed on it since'))
  assert.deepEqual(await turn(), [])
  for (const [shell, command] of [['Bash', 'npm test'], ['PowerShell', 'npm test'], ['PowerShell', '.\\gradlew.bat test']] as const) {
    assert.deepEqual(await turn(async () => {
      await agent({ model: 'sonnet' }, { work: edits })
      await tool(shell, { command })
    }), [], `${shell} ${command}`)
  }
})

test('no ask comes for a document or data an agent wrote, with a tool or its shell', async () => {
  const { agent, turn, tool, write, isolate, top, engine } = await play()
  for (const name of ['notes.md', 'report.csv', 'data.json']) {
    write(`repo/${name}`, name)
    assert.deepEqual(await turn(() => agent({}, { work: (id: string) => tool('Write', { file_path: `${top}/repo/${name}` }, { agentId: id }) })), [], name)
  }
  assert.deepEqual(await turn(() => agent({}, { work: (id: string) => tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => {
    write('repo/out.txt', '1')
    engine.changes = [{ path: 'out.txt', state: 'untracked' }]
  } }) })), [])
  assert.deepEqual(await turn(() => agent({}, { work: async (id: string) => {
    const file = `${isolate(id).path}/notes.md`
    await tool('Write', { file_path: file }, { agentId: id, run: async () => write(file.slice(top.length + 1), 'x') })
  } })), [], 'nor for one in a worktree of its own')
})

test('an agent that ran the program it wrote has checked it, until it changes the program again', async () => {
  const { agent, turn, tool, write, top } = await play()
  const file = { file_path: `${top}/repo/z.py` }
  const writes = async (id: string): Promise<void> => {
    write('repo/z.py', 'print(1)')
    await tool('Write', file, { agentId: id })
  }
  const runs = (id: string) => tool('Bash', { command: 'python3 z.py' }, { agentId: id })
  assert.deepEqual(await turn(() => agent({}, { work: async (id: string) => { await writes(id); await runs(id) } })), [])
  assert.ok(said(await turn(() => agent({}, { work: async (id: string) => { await writes(id); await runs(id); await writes(id) } })), 'no check has passed on it since'))
})

test('a script that an agent wrote to rewrite code is no check of what it rewrote', async () => {
  for (const [script, more, changed, isAsked] of [['fix.py', '', 'src/a.ts', true], ['fix.py', ' && git diff --stat', 'src/a.ts', true], ['fix.py', ' && npm test', 'src/a.ts', false], ['fix.py', '', 'out.csv', false], ['fix.py', '', null, false],
    ['run_checks.py', '', 'src/a.snap.ts', false]] as const) {
    const { agent, turn, tool, write, top, engine } = await play()
    engine.changes = [{ path: 'src/a.ts', state: 'modified' }, { path: 'src/a.snap.ts', state: 'untracked' }, { path: 'out.csv', state: 'untracked' }]
    const asked = await turn(() => agent({}, { work: async (id: string) => {
      await tool('Write', { file_path: `${top}/repo/${script}` }, { agentId: id, run: async () => { write(`repo/${script}`, '1') } })
      await tool('Bash', { command: `python3 ${script}${more}` }, { agentId: id, run: async () => { if (changed) write(`repo/${changed}`, '1') } })
    } }))
    assert.equal(said(asked, 'no check has passed on it since'), isAsked, `python3 ${script}${more}, which writes ${changed}`)
  }
})

test('a check that fails for the agent that made the change settles nothing, and one that fails for another or for Claude does', async () => {
  const { agent, turn, tool, write, top } = await play()
  write('repo/a.ts', '1')
  const edits = async (id: string) => { await tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) }
  const fails = (id?: string) => tool('Bash', { command: 'npm test' }, { agentId: id, text: 'Exit code 1\n1 failing', isError: true })
  const passes = (id: string) => tool('Bash', { command: 'npm test' }, { agentId: id })
  assert.ok(said(await turn(() => agent({}, { work: async (id: string) => { await edits(id); await fails(id) } })), 'no check has passed on it since'))
  assert.deepEqual(await turn(() => agent({}, { work: async (id: string) => { await edits(id); await fails(id); await passes(id) } })), [])
  for (const [command, text] of [['npm test | tail', '1 failing'], ['npm test', 'Command running in background with ID: b1. Output is being written to: /t/b1']]) {
    const hidden = (id?: string) => tool('Bash', { command }, { agentId: id, text })
    assert.ok(said(await turn(() => agent({}, { work: async (id: string) => { await edits(id); await hidden(id) } })), 'no check has passed on it since'), command)
    assert.deepEqual(await turn(async () => { await agent({}, { work: edits }); await hidden() }), [], `${command}, by Claude`)
  }
  assert.deepEqual(await turn(async () => { await agent({}, { work: edits }); await agent({ subagent_type: 'model-router:verifier' }, { work: fails }) }), [])
  assert.deepEqual(await turn(async () => { await agent({}, { work: edits }); await fails() }), [])
})

test('a check in the background settles the work before it once its agent has read that it ended and passed', async () => {
  const { agent, turn, tool, write, top } = await play()
  write('repo/a.ts', '1')
  const file = '/t/tasks/b1.output'
  const edits = async (id: string) => { await tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) }
  const starts = (id: string, command = 'npm test') => tool('Bash', { command, run_in_background: true }, { agentId: id, text: `Command running in background with ID: b1. Output is being written to: ${file}. If it exits` })
  const reads = (id: string, text: string, path = file) => tool('Read', { file_path: path }, { agentId: id, text })
  const asked = async (work: (id: string) => Promise<unknown>) => said(await turn(() => agent({}, { work })), 'no check has passed on it since')
  const passed = '1\t# pass 1\n2\t# fail 0\n3\t\n4\t[exited with code 0]'
  assert.ok(!await asked(async id => { await edits(id); await starts(id); await reads(id, passed) }))
  assert.ok(!await asked(async id => { await edits(id); await starts(id); await tool('Bash', { command: `tail -5 ${file}` }, { agentId: id, text: '# fail 0\n\n[exited with code 0]' }) }))
  assert.ok(!await asked(async id => { await edits(id); await starts(id); await reads(id, '1\t# pass 1'); await reads(id, passed) }), 'read twice')
  assert.ok(await asked(async id => { await edits(id); await starts(id); await reads(id, '1\t# pass 1\n2\t# fail 0') }), 'it still ran')
  assert.ok(await asked(async id => { await edits(id); await starts(id); await reads(id, '1\t# fail 1\n2\t[exited with code 1]') }), 'it failed')
  assert.ok(await asked(async id => { await edits(id); await starts(id, 'npm test | tail'); await reads(id, '1\t# fail 1\n2\t[exited with code 0]') }), 'it failed behind a pipe')
  assert.ok(await asked(async id => { await edits(id); await starts(id); await reads(id, passed, '/t/tasks/b2.output') }), 'another run')
  assert.ok(await asked(async id => { await edits(id); await starts(id); await edits(id); await reads(id, passed) }), 'the code changed after it began')
  assert.ok(await asked(async id => { await edits(id); await starts(id, 'npm run build'); await reads(id, passed) }), 'no check')
})

test('a check in the background of an agent\'s own worktree leaves what another changed in the project unchecked', async () => {
  for (const isBeside of [true, false]) {
    const { agent, turn, tool, write, isolate, top } = await play()
    write('repo/a.ts', '1')
    const asked = await turn(async () => {
      if (isBeside) await agent({ prompt: 'one' }, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
      await agent({ prompt: 'two' }, { work: async (id: string) => {
        const file = `${isolate(id).path}/b.py`
        await tool('Write', { file_path: file }, { agentId: id, run: async () => write(file.slice(top.length + 1), '1') })
        await tool('Bash', { command: 'npm test', run_in_background: true }, { agentId: id, text: 'Command running in background with ID: b1. Output is being written to: /t/b1.output' })
        await tool('Read', { file_path: '/t/b1.output' }, { agentId: id, text: '1\t# pass 1\n2\t[exited with code 0]' })
      } })
    })
    assert.equal(said(asked, 'no check has passed on it since'), isBeside)
  }
})

test('what a check writes as it runs is named beside the report and needs no check of its own', async () => {
  const { agent, turn, tool, write, top, engine } = await play()
  write('repo/a.ts', '1')
  assert.deepEqual(await turn(async () => {
    const { context } = await agent({}, { work: async (id: string) => {
      await tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id })
      await tool('Bash', { command: 'npm test' }, { agentId: id, run: async () => { write('repo/a.snap.ts', '1'); engine.changes = [{ path: 'a.snap.ts', state: 'untracked' }] } })
    } })
    assert.ok(said(context, '`a.snap.ts`') && !said(context, 'no check has passed'), JSON.stringify(context))
  }), [])
})

test('code that an agent changed in the very command whose check then failed waits for a check', async () => {
  const [failed, passed] = [{ text: 'Exit code 1\n1 failed', isError: true }, { text: '1 passed' }]
  for (const [command, result, isAsked] of [
    ["echo 'print(2)' > src/a.py && sh run_checks.sh", failed, true], ["cat > src/a.py <<'EOF'\nprint(2)\nEOF\npytest -q", failed, true], ["sed -i 's/1/2/' src/a.py && pytest -q", failed, true],
    ["sed -i 's/1/2/' src/a.py && pytest -q | tail -3", { text: '1 failed' }, true], ["sed -i 's/1/2/' src/a.py && pytest -q", passed, false], ["sed -i 's/1/2/' src/a.py && pytest -q | tail -3", passed, false],
    ['pytest -q', failed, false], ['pytest -q | tail -3', { text: '1 failed' }, false],
  ] as const) {
    const { agent, turn, tool, write, engine } = await play()
    engine.changes = [{ path: 'src/a.py', state: 'modified' }]
    const asked = await turn(() => agent({}, { work: (id: string) => tool('Bash', { command }, { agentId: id, ...result, run: async () => { write('repo/src/a.py', '2') } }) }))
    assert.equal(said(asked, 'no check has passed on it since'), isAsked, `${command}: ${result.text}`)
  }
  // On Linux a file can have a time from before its command began.
  const { agent, turn, tool, write, top, engine } = await play()
  engine.changes = [{ path: 'src/a.py', state: 'modified' }]
  const early = await turn(() => agent({}, { work: (id: string) => tool('Bash', { command: "sed -i 's/1/2/' src/a.py && pytest -q" }, { agentId: id, ...failed, run: async () => {
    write('repo/src/a.py', '2')
    utimesSync(join(top, 'repo/src/a.py'), new Date(), new Date(Date.now() - 10))
  } }) }))
  assert.equal(said(early, 'no check has passed on it since'), true, 'a time from before the command')
  for (const [shown, isAsked] of [['# fail 1\n[exited with code 1]', true], ['# pass 1\n[exited with code 0]', false]] as const) {
    const { agent, turn, tool, write, engine } = await play()
    engine.changes = [{ path: 'src/a.py', state: 'modified' }]
    const asked = await turn(() => agent({}, { work: async (id: string) => {
      await tool('Bash', { command: 'sed -i s/1/2/ src/a.py && npm test' }, { agentId: id, text: 'Command running in background with ID: b1. Output is being written to: /t/b1.output', run: async () => { write('repo/src/a.py', '2') } })
      await tool('Read', { file_path: '/t/b1.output' }, { agentId: id, text: shown })
    } }))
    assert.equal(said(asked, 'no check has passed on it since'), isAsked, `in the background: ${shown}`)
  }
})

const AWAY = 'Command running in background with ID: b1. Output is being written to: /t/b1.output'
const PASSED = '1\t# pass 1\n2\t# fail 0\n3\t\n4\t[exited with code 0]'

test('a check that goes to the background covers what was changed as it began, and nothing that another agent changes while it runs', async () => {
  for (const [isBeside, isAsked] of [[true, true], [false, false]]) {
    const { agent, turn, tool, write, top, engine } = await play()
    engine.changes = [{ path: 'src/a.py', state: 'modified' }]
    write('repo/b.ts', '1')
    const asked = await turn(async () => {
      const other = await agent({ prompt: 'two' }, { background: true })
      await agent({ prompt: 'one' }, { work: async (id: string) => {
        await tool('Bash', { command: 'sed -i s/1/2/ src/a.py && npm test' }, { agentId: id, text: AWAY, run: async () => {
          write('repo/src/a.py', '2')
          await new Promise(done => setTimeout(done, 20)) // two writes in one millisecond can't be told apart
          if (isBeside) await tool('Edit', { file_path: `${top}/repo/b.ts` }, { agentId: other.id })
        } })
        await tool('Read', { file_path: '/t/b1.output' }, { agentId: id, text: PASSED })
      } })
    })
    assert.equal(said(asked, 'no check has passed on it since'), isAsked, `beside: ${isBeside}`)
  }
})

test('a check in the background counts once its agent has read that it passed, also for one that changed nothing', async () => {
  const { agent, turn, tool, write, top } = await play()
  write('repo/a.ts', '1')
  const asked = async (shown: string | null) => said(await turn(async () => {
    await agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
    await agent({ subagent_type: 'model-router:verifier' }, { work: async (id: string) => {
      await tool('Bash', { command: 'npm test', run_in_background: true }, { agentId: id, text: AWAY })
      if (shown !== null) await tool('Read', { file_path: '/t/b1.output' }, { agentId: id, text: shown })
    } })
  }), 'no check has passed on it since')
  assert.deepEqual([await asked(null), await asked('1\t# fail 1\n2\t[exited with code 1]'), await asked(PASSED)], [true, true, false])
})

test('a reviewer whose only look failed has reviewed nothing', async () => {
  for (const [isError, isAsked] of [[true, true], [false, false]]) {
    const { agent, turn, tool, write, top } = await play()
    write('repo/a.ts', '1')
    const asked = await turn(async () => {
      await agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
      await agent({ subagent_type: 'code-reviewer' }, { work: (id: string) => tool('Read', { file_path: `${top}/repo/gone.ts` }, { agentId: id, isError, text: 'File does not exist.' }) })
    })
    assert.equal(said(asked, 'no check has passed on it since'), isAsked, `failed: ${isError}`)
  }
})

test('a reviewer that saves its memory after its review leaves the work checked', async () => {
  const { agent, turn, tool, write, top } = await play()
  const edits = (path: string) => async (id: string) => { write(`repo/${path}`, `${Math.random()}`); await tool('Write', { file_path: `${top}/repo/${path}` }, { agentId: id }) }
  for (const folder of ['agent-memory', 'agent-memory-local']) {
    assert.deepEqual(await turn(async () => {
      await agent({}, { work: edits('a.ts') })
      await agent({ subagent_type: 'code-reviewer' }, { work: async (id: string) => { await tool('Read', { file_path: `${top}/repo/a.ts` }, { agentId: id }); await edits(`.claude/${folder}/code-reviewer/MEMORY.md`)(id) } })
    }), [])
  }
  assert.deepEqual(await turn(() => agent({}, { work: edits('.claude/agent-memory/x/a.py') })), [], 'nor does code in it need a check')
  assert.ok(said(await turn(() => agent({}, { work: edits('.claude/hooks/mine.ts') })), 'no check has passed on it since'))
})

test('running the file that an agent\'s shell wrote checks it, until a shell changes it again', async () => {
  const { agent, turn, tool, write, engine, top } = await play()
  engine.changes = [{ path: 'made.py', state: 'untracked' }]
  const makes = (id: string) => tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => write('repo/made.py', `print(${Math.random()})`) })
  const runs = () => tool('Bash', { command: 'python3 made.py' })
  assert.deepEqual(await turn(async () => { await agent({}, { work: makes }); await runs() }), [])
  assert.ok(said(await turn(async () => { await agent({}, { work: makes }); await tool('Bash', { command: 'python3 other.py' }) }), 'no check has passed on it since'))
  // Once it was checked, another run of it says nothing of what changed later.
  assert.deepEqual(await turn(async () => { await agent({}, { work: makes }); await runs() }), [])
  write('repo/a.ts', '1')
  assert.ok(said(await turn(() => agent({}, { work: async (id: string) => { await tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }); await tool('Bash', { command: 'python3 made.py' }, { agentId: id }) } })), 'no check has passed on it since'))
})

test('a script Claude wrote before any agent worked checks an agent\'s work once Claude runs it, and until then nothing is kept of it', async () => {
  const { agent, turn, tool, write, top, book } = await play()
  write('repo/totals.py', 'print(1)')
  write('repo/app.py', '1')
  await turn(() => tool('Write', { file_path: `${top}/repo/totals.py` }))
  assert.deepEqual((await book()).work.wrote, {})
  const edits = () => agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/app.py` }, { agentId: id }) })
  const runs = (command: string) => async () => { await edits(); await tool('Bash', { command }) }
  assert.deepEqual(await turn(runs('python3 totals.py')), [])
  assert.ok(said(await turn(runs('python3 totals.py')), 'no check has passed on it since'), 'it is older than the last check by now')
})

test('a resumed conversation with unchecked work on record has it checked by Claude\'s own command', async () => {
  for (const [command, isAsked] of [['npm test', false], ['ls', true]] as const) {
    const { state, turn, tool } = await play()
    await state.set('model-router.book', { work: { edited: Date.now() - 5000, wrote: {} } })
    assert.equal(said(await turn(() => tool('Bash', { command })), 'no check has passed on it since'), isAsked, command)
  }
})

test('an edit that failed or was refused is no work to check', async () => {
  const { agent, turn, tool, write, top } = await play()
  write('repo/a.ts', '1')
  for (const how of [{ text: 'String to replace not found', isError: true }, { text: undefined, deny: 'not allowed' }]) {
    assert.deepEqual(await turn(() => agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id, ...how }) })), [], JSON.stringify(how))
  }
})

test('no ask comes for the main conversation\'s own edit, a check that never ran, or while an agent still works', async () => {
  const { agent, turn, tool, write, top } = await play()
  const file = { file_path: `${top}/repo/a.ts` }
  write('repo/a.ts', '1')
  assert.deepEqual(await turn(() => tool('Edit', file)), [])
  const edits = (id: string) => tool('Edit', file, { agentId: id })
  assert.deepEqual(await turn(() => agent({}, { work: edits }), { stop: { background_tasks: [{ type: 'subagent' }] } }), [])
  assert.ok(said(await turn(() => tool('Bash', { command: 'npm test' }, { text: 'sh: npm: command not found', isError: true })), 'no check has passed on it since'))
})

test('the ask waits for a teammate that works and not for one that waits for a message', async () => {
  const { agent, turn, tool, write, top, engine } = await play()
  write('repo/a.ts', '1')
  const mate = (status: string, more: object = {}) => ({ id: status, kind: 'in_process_teammate', status, taskStatus: 'running', ...more })
  const stop = (...agents: object[]) => { engine.agents = agents as typeof engine.agents; return turn(undefined, { stop: { background_tasks: [{ type: 'teammate' }, { type: 'shell' }] } }) }
  await turn(() => agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) }), { stop: { background_tasks: [{ type: 'workflow' }] } })
  assert.deepEqual([await stop(mate('running')), await stop(), await stop(mate('idle'), mate('waiting')), await stop(mate('idle', { taskStatus: 'killed' }))], [[], [], [], []])
  assert.ok(said(await stop(mate('idle'), mate('running', { taskStatus: 'killed' })), 'no check has passed on it since'))
})

test('the ask comes in a turn that another Stop hook sent on, such as a goal\'s, and once for the same work', async () => {
  const { agent, turn, tool, write, top, fire } = await play()
  write('repo/a.ts', '1')
  const stop = { stop_hook_active: true }
  const edits = () => agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
  assert.ok(said(await turn(edits, { stop }), 'no check has passed on it since'))
  assert.equal((await fire('classic.Stop', { hook_event_name: 'Stop', ...stop }, async () => ({}))).additionalContext, undefined)
  assert.deepEqual(await turn(undefined, { stop }), [])
  assert.ok(said(await turn(edits, { stop }), 'no check has passed on it since'))
})

test('no ask comes where the gate or routing goes off within the turn, and a line said with one is said once', async () => {
  for (const off of ['gate', 'routing', 'neither']) {
    const { agent, turn, prompt, tool, write, top, fire, reload, state } = await play()
    write('repo/a.ts', '1')
    const stop = await turn(async () => {
      await agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
      if (off === 'gate') await reload({ verify_gate: false })
      if (off === 'routing') await fire('command.run', { command: 'model-router', args: 'off' })
      if (off === 'neither') await state.set('model-router.book', { ...(await state.get('model-router.book') as object), lines: ['Model Router: waits'] })
    })
    assert.deepEqual([said(stop, 'no check has passed on it since'), said(stop, 'waits')], off === 'neither' ? [true, true] : [false, false], off)
    if (off === 'neither') assert.deepEqual(await prompt('go on'), [])
  }
})

test('where Claude Code passes the Stop event over, the ask comes as a prompt of its own', async () => {
  const { agent, turn, tool, write, top, seen, engine } = await play()
  write('repo/a.ts', '1')
  await turn() // one whose Stop event comes, which says nothing of the next one's
  engine.guard = true
  await turn(() => agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) }))
  assert.equal(seen.prompts.length, 1)
  await turn()
  assert.equal(seen.prompts.length, 1)
})

test('where only Claude\'s last message arrives, the ask has it give the whole answer again', async () => {
  for (const [guard, isInteractive] of [[false, false], [true, false], [false, true], [true, true]] as const) {
    const { agent, turn, tool, write, top, seen, fire } = await play({ guard, isInteractive })
    write('repo/a.ts', '1')
    const asked = async () => {
      const beside = await turn(() => agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) }))
      const lines = guard ? seen.prompts.splice(0) : beside
      assert.ok(said(lines, 'no check has passed on it since'))
      return said(lines, 'end with your whole answer again')
    }
    assert.equal(await asked(), !isInteractive, JSON.stringify({ guard, isInteractive }))
    if (!isInteractive) await fire('session.attach', { surface: 'desktop' })
    assert.equal(await asked(), false, 'an app shows the person each message')
  }
})

test('no ask comes once half of what a run may take is used, since a run that reaches its limit loses the answer it had', async () => {
  // Each turn asks Claude once to start the agent and once to answer.
  const asks = async (args: string, { usd = 0, prompt = 'go', ...more }: { usd?: number; prompt?: string; guard?: boolean; isInteractive?: boolean } = {}): Promise<boolean> => {
    const { agent, turn, tool, step, write, top, seen, engine, book } = await play(more)
    write('repo/a.ts', '1')
    Object.assign(engine, { args: `claude -p ${prompt} ${args} --model opus`, usd })
    engine.messages.push({ role: 'user', text: prompt, toolUses: [] })
    const beside = await turn(async () => {
      await agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
      await step({ index: 1 })
    })
    const { edited, settled = 0 } = (await book()).work
    const isAsked = said([...beside, ...seen.prompts], 'no check has passed on it since')
    assert.equal(settled > edited, isAsked, 'the work counts as checked only where the ask came')
    return isAsked
  }
  for (const guard of [false, true]) {
    for (const [args, isAsked] of [['', true], ['--max-turns 2', false], ['--max-turns 4', false], ['--max-turns 5', true], ['--max-turns=4', false]] as const) assert.equal(await asks(args, { guard }), isAsked, args)
    for (const [usd, isAsked] of [[0.2, true], [0.25, false], [0.6, false]] as const) assert.equal(await asks('--max-turns 50 --max-budget-usd 0.5', { guard, usd }), isAsked, String(usd))
  }
  assert.equal(await asks('--max-turns 2', { isInteractive: true }), true, 'a person reads each message')
  assert.equal(await asks('', { prompt: 'raise --max-turns 2 to 8' }), true, 'the prompt speaks of a flag and sets none')
})

test('a description of any length takes little of the record, and its redo is still found', async () => {
  const { agent, book } = await play()
  const description = 'port the parser '.repeat(300)
  await agent({ description, model: 'sonnet' })
  assert.ok(JSON.stringify((await book()).runs).length < 500)
  const redo = await agent({ description: `Redo: ${description}` })
  const { runs, tally } = await book()
  assert.deepEqual([redo.sent.model, tally.redos, Object.keys(runs.done).length], [undefined, 1, 1], 'on the session\'s own model, as the same task')
})

test('of what a record holds for Claude, the newest eight lines go out, each cut', async () => {
  const { state, prompt } = await play()
  await state.set('model-router.book', { lines: Array.from({ length: 5_000 }, (_, n) => `Model Router: ${n} ${n < 4_999 ? '' : 'x'.repeat(1_000_000)}`) })
  const lines = await prompt('go on')
  assert.deepEqual([lines.length, lines[0], lines[7]!.length], [8, 'Model Router: 4992 ', 2_000])
})

test('what waits for Claude stays for Claude where another mod starts an agent', async () => {
  const { agent, tool, write, top } = await play()
  write('repo/a.ts', '1')
  const edits = (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id })
  assert.deepEqual((await agent({}, { work: edits, by: 'another' })).context, [])
  assert.ok(said((await agent({})).context, 'no check has passed on code an agent changed'))
})

test('files an agent\'s shell changed are named beside its report', async () => {
  const { agent, tool, write, engine } = await play()
  const { context } = await agent({}, { work: (id: string) => tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => {
    write('repo/out.json', '{}')
    engine.changes = [{ path: 'out.json', state: 'untracked' }]
  } }) })
  assert.ok(said(context, '`out.json`'))
})

test('a workflow, a tracked dot file or a new file under .github that an agent\'s shell changed is named, and what a tool leaves in a new one isn\'t', async () => {
  const { agent, tool, write, engine } = await play()
  engine.changes = [{ path: '.env.example', state: 'modified' }, { path: '.github/', state: 'untracked' }, { path: '.coverage', state: 'untracked' }, { path: '.cache/', state: 'untracked' }]
  const { context } = await agent({}, { work: (id: string) => tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => {
    for (const path of ['.env.example', '.github/workflows/deploy.yml', '.coverage', '.cache/x']) write(`repo/${path}`, 'x')
  } }) })
  assert.ok(said(context, 'not through a file tool: `.env.example`, `.github/workflows/deploy.yml`.'), JSON.stringify(context))
})

test('an agent\'s shell isn\'t blamed for a file that a tool or the conversation\'s own command writes meanwhile', async () => {
  const { agent, tool, write, engine, top, turn, book } = await play()
  const changes = (path: string): void => { write(`repo/${path}`, `${Math.random()}`); engine.changes = [{ path, state: 'modified' }] }
  const [edited, ran] = [gate(), gate()]
  const [one, two] = await Promise.all([
    agent({ description: 'tests', prompt: 'a' }, { work: async (id: string) => { await tool('Bash', { command: './slow.sh' }, { agentId: id, run: () => edited.isOpen }); ran.open() } }),
    // A PostToolUse hook that formats the file still runs as the other agent's command ends.
    agent({ description: 'edits', prompt: 'b' }, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id, run: async () => { changes('a.ts'); edited.open(); await ran.isOpen } }) }),
  ])
  assert.ok(!said([...one.context, ...two.context, ...(await book()).lines], 'not through a file tool'))
  await turn()

  for (const endsFirst of ['the conversation\'s', 'the agent\'s']) {
    const [shell, own, begun] = [gate(), gate(), gate()]
    assert.deepEqual(await turn(async () => {
      const works = agent({ description: 'tests' }, { background: true, work: (id: string) => tool('Bash', { command: './slow.sh' }, { agentId: id, run: () => { begun.open(); return shell.isOpen } }) })
      await begun.isOpen
      const sed = tool('Bash', { command: 'cd src && sed -i s/a/b/ b.ts' }, { run: async () => { changes('src/b.ts'); if (endsFirst === 'the agent\'s') { shell.open(); await own.isOpen } } })
      if (endsFirst !== 'the agent\'s') { await sed; shell.open() }
      await works
      own.open()
      await sed
    }), [], endsFirst)
  }
  const [shell, begun] = [gate(), gate()]
  assert.ok(said(await turn(async () => {
    const works = agent({ description: 'tests' }, { background: true, work: (id: string) => tool('Bash', { command: './slow.sh' }, { agentId: id, run: () => { begun.open(); return shell.isOpen } }) })
    await begun.isOpen
    await tool('Bash', { command: 'ls src' }, { run: async () => changes('src/b.ts') })
    shell.open()
    await works
  }), '`src/b.ts`'), 'what the agent\'s command changed is still found')
})

test('what changes once an agent\'s command has ended isn\'t laid to it, however long the look at its changes takes', async () => {
  const { $, agent, tool, write, engine } = await play()
  const { status } = $.vcs
  $.vcs.status = async (how: any) => {
    await new Promise(done => setTimeout(done, 40)) // past the tick a file's time is allowed to lie after a command
    write('repo/later.ts', 'x')
    engine.changes = [{ path: 'later.ts', state: 'untracked' }]
    return status(how)
  }
  assert.deepEqual((await agent({}, { work: (id: string) => tool('Bash', { command: './gen.sh' }, { agentId: id }) })).context, [BRIEFS])
})

test('what the shells of two dozen agents changed waits in one line, and what was said isn\'t said again', async () => {
  const { agent, tool, write, engine, prompt, book } = await play()
  const ends = (from: number, to: number) => Promise.all(Array.from({ length: to - from }, (_, i) => from + i).map(n => agent({ description: `w${n}`, prompt: `p${n}` }, { background: true, work: (id: string) =>
    tool('Bash', { command: `./gen.sh f${n}.ts` }, { agentId: id, run: async () => { write(`repo/f${n}.ts`, 'x'); engine.changes = [...engine.changes, { path: `f${n}.ts`, state: 'untracked' }] } }) })))
  const lines = async () => (await prompt('<task-notification>', { kind: 'task-notification' })).filter(line => line.includes('not through a file tool'))
  await ends(0, 24)
  assert.equal((await book()).lines.length, 1)
  const [line, ...more] = await lines()
  assert.deepEqual([more, /while 24 agents/.test(line!), line!.match(/`f\d+\.ts`/g)!.length, /and 16 more\. Their/.test(line!)], [[], true, 8, true])
  await new Promise(done => setTimeout(done, 25)) // past the tick a file's time is allowed to lie before a command
  await ends(24, 25)
  const [next] = await lines()
  assert.match(next!, /while agent `a\d+` ran shell commands, .*: `f24\.ts`\. Its/)
})

test('a line that waits for Claude outlives an agent that ends once routing is off', async () => {
  const { agent, tool, write, engine, fire, prompt } = await play()
  const makes = (name: string) => (id: string) =>
    tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => { write(`repo/${name}`, 'x'); engine.changes = [{ path: name, state: 'untracked' }] } })
  await agent({}, { background: true, work: async (id: string) => {
    await agent({}, { background: true, work: makes('a.ts') })
    await makes('b.ts')(id)
    await fire('command.run', { command: 'model-router', args: 'off' })
  } })
  assert.ok(said(await prompt('go on'), 'not through a file tool: `a.ts`.'))
})

test('a large folder Git tracks nothing of is looked through only as far as the limit on files', async () => {
  const { agent, tool, engine, $ } = await play()
  engine.changes = [{ path: 'gen/', state: 'untracked' }]
  const [list, inside] = [$.fs.list, [30, 12, 1]] // 391 folders, each with this many entries by how deep it lies
  let looks = 0
  $.fs.list = async (path: string) => {
    const [, under] = path.split('/repo/gen')
    if (under === undefined) return list(path)
    looks++
    const depth = under.split('/').length - 1
    return Array.from({ length: inside[depth]! }, (_, n) => ({ name: `f${n}`, kind: depth < 2 ? 'dir' : 'file', size: 1, mtimeMs: 0, isLink: false }))
  }
  await agent({}, { work: (id: string) => tool('Bash', { command: './gen.sh' }, { agentId: id }) })
  assert.ok(looks > 30 && looks < 300, `${looks} folders`)
})

test('in a folder Git tracks nothing of, each file is told apart: one a tool wrote, one a shell changed, one a test run left', async () => {
  const { agent, tool, write, engine, top, turn } = await play()
  engine.changes = [{ path: 'stats/', state: 'untracked' }]
  const works = (command: string, run: () => Promise<void>) => agent({}, { work: async (id: string) => {
    write('repo/stats/core.py', `${Math.random()}`)
    await tool('Write', { file_path: `${top}/repo/stats/core.py` }, { agentId: id })
    await new Promise(done => setTimeout(done, 25)) // past the tick a file's time is allowed to lie before a command
    await tool('Bash', { command }, { agentId: id, run })
  } })
  assert.deepEqual(await turn(async () => {
    const { context } = await works('python3 -m unittest', async () => write('repo/stats/__pycache__/core.pyc', 'x'))
    assert.ok(!said(context, 'not through a file tool'), JSON.stringify(context))
  }), [])
  for (let n = 0; n < 250; n++) write(`repo/stats/build/${n}.o`, '') // not looked at, so they use up nothing of the limit
  const { context } = await works('./gen.sh', async () => { write('repo/stats/deep/in/made.py', 'x'); write('repo/stats/core.py', 'y') })
  assert.ok(said(context, 'not through a file tool: `stats/core.py`, `stats/deep/in/made.py`.'), JSON.stringify(context))
})

test('an agent in a worktree of its own brings the same line and ask, whether a tool, its shell or a commit holds its work, and once that worktree is gone', async () => {
  breaks(/Command failed: git/)
  const now = 'sed -i s/1/2/ a.py'
  for (const at of [undefined, 'copies/one']) {
    const later = at ? `git -C ${at} commit -am done` : 'git add -A && git commit -m done'
    for (const how of ['tool', 'shell', 'commit', 'gone']) {
      const { agent, turn, tool, write, isolate, top } = await play()
      const asked = await turn(async () => {
        const { context } = await agent({}, { work: async (id: string) => {
          const { path, git } = isolate(id, at)
          const file = `${path}/a.py`.slice(top.length + 1)
          if (how === 'tool') write(file, '1')
          await tool(how === 'tool' ? 'Write' : 'Bash', how === 'tool' ? { file_path: `${path}/a.py` } : { command: how === 'commit' ? `${now} && ${later}` : now }, { agentId: id, run: async () => {
            if (how !== 'tool') write(file, '2')
            if (how === 'commit') git('add', '-A'), git('commit', '-qm', 'done')
          } })
          if (how === 'gone') await tool('Bash', { command: 'git worktree remove' }, { agentId: id, run: async () => { git('-C', `${top}/repo`, 'worktree', 'remove', '--force', path) } })
        } })
        assert.ok(said(context, 'no check has passed on code an agent changed'), how)
        assert.equal(said(context, `these project files changed, and not through a file tool: \`${at ? '' : '.claude/worktrees/agent-a1/'}a.py\`.`), how !== 'tool', JSON.stringify(context))
      })
      assert.ok(said(asked, 'no check has passed on it since'), `${at} ${how}`)
    }
  }
})

test('of agents in worktrees of their own, each one\'s check covers its own code alone, and a check of the project\'s copy covers all', async () => {
  const { agent, turn, tool, write, isolate, top } = await play()
  const works = (checks: boolean, how = 'Bash') => async (id: string) => {
    const file = `${isolate(id).path}/a.py`
    await tool(how, how === 'Bash' ? { command: './gen.sh' } : { file_path: file }, { agentId: id, run: async () => write(file.slice(top.length + 1), `${Math.random()}`) })
    if (checks) await tool('Bash', { command: 'npm test' }, { agentId: id })
  }
  const both = (...checks: boolean[]) => () => Promise.all(checks.map((one, n) => agent({ prompt: `p${n}` }, { work: works(one) })))
  for (const how of ['Bash', 'Write']) {
    const asked = await turn(async () => { await agent({}, { work: works(false, how) }); await agent({}, { work: works(true, how) }) })
    assert.ok(said(asked, 'no check has passed on it since'), how)
  }
  assert.deepEqual(await turn(both(true, true, true)), [])
  assert.deepEqual(await turn(async () => { await both(false, true)(); await tool('Bash', { command: 'npm test' }) }), [])
  // One check that starts early and ends late, after another agent changed its own code and checked it.
  const [begun, done] = [gate(), gate()]
  assert.deepEqual(await turn(() => Promise.all([
    agent({ prompt: 'slow' }, { work: async (id: string) => { await works(false)(id); await tool('Bash', { command: 'npm test' }, { agentId: id, run: () => { begun.open(); return done.isOpen } }) } }),
    agent({ prompt: 'late' }, { work: async (id: string) => { await begun.isOpen; await works(true)(id); done.open() } }),
  ])), [])
})

test('a check of the project covers nothing of an agent that still works in a worktree of its own, and all of it once that agent ended', async () => {
  const { agent, turn, tool, write, isolate, top } = await play()
  const works = (after: () => Promise<unknown>) => turn(async () => {
    await agent({}, { work: async (id: string) => {
      const file = `${isolate(id).path}/a.py`
      await tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => write(file.slice(top.length + 1), `${Math.random()}`) })
      await tool('Bash', { command: 'npm test' })
    } })
    await after()
  })
  assert.ok(said(await works(async () => {}), 'no check has passed on it since'))
  assert.ok(!said(await works(() => tool('Bash', { command: 'npm test' })), 'no check has passed on it since'))
})

test('after a reload a check in one agent\'s worktree still covers no other\'s', async () => {
  const { agent, turn, tool, write, isolate, top, reload, book } = await play()
  const works = (checks: boolean) => async (id: string) => {
    const file = `${isolate(id).path}/a.py`
    await tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => write(file.slice(top.length + 1), `${Math.random()}`) })
    if (checks) await tool('Bash', { command: 'npm test' }, { agentId: id })
  }
  assert.ok(said(await turn(async () => {
    await agent({}, { work: works(false) })
    await book()
    await reload()
    await agent({ prompt: 'q' }, { work: works(true) })
  }), 'no check has passed on it since'))
})

test('after a reload Claude\'s own check still covers what an agent left in a worktree of its own', async () => {
  const { agent, turn, tool, write, isolate, top, reload, book, engine } = await play()
  assert.deepEqual(await turn(async () => {
    await agent({}, { work: async (id: string) => {
      const file = `${isolate(id).path}/a.py`
      await tool('Write', { file_path: file }, { agentId: id, run: async () => write(file.slice(top.length + 1), '1') })
    } })
    await book()
    engine.agents = []
    await reload()
    await tool('Bash', { command: 'npm test' })
  }), [])
})

test('a reviewer\'s own change in a worktree of its own waits for a check that runs once it has ended, as any agent\'s does', async () => {
  const { agent, turn, tool, write, isolate, top } = await play()
  const works = (after: () => Promise<unknown>) => turn(async () => {
    await agent({ subagent_type: 'code-reviewer' }, { work: async (id: string) => {
      const file = `${isolate(id).path}/a.py`
      await tool('Read', { file_path: file }, { agentId: id })
      await tool('Write', { file_path: file }, { agentId: id, run: async () => write(file.slice(top.length + 1), `${Math.random()}`) })
      await tool('Bash', { command: 'npm test' })
    } })
    await after()
  })
  assert.ok(said(await works(async () => {}), 'no check has passed on it since'))
  assert.ok(!said(await works(() => tool('Bash', { command: 'npm test' })), 'no check has passed on it since'))
})

test('after a reload a check that fails for an agent that was at work still settles nothing, and one for an agent started since does', async () => {
  const { agent, turn, tool, write, top, reload, book } = await play()
  const edits = async (id: string) => tool('Write', { file_path: `${top}/repo/a.ts` }, { agentId: id, run: async () => write('repo/a.ts', `${Math.random()}`) })
  const fails = async (id: string) => tool('Bash', { command: 'npm test' }, { agentId: id, isError: true, text: 'Exit code 1\n1 failed' })
  const again = async () => { await book(); await reload() }
  for (const isOwn of [true, false]) {
    const lines = await turn(async () => {
      await agent({}, { work: async (id: string) => { await edits(id); await again(); if (isOwn) await fails(id) } })
      if (!isOwn) await agent({ prompt: 'q' }, { work: fails })
    })
    assert.equal(said(lines, 'no check has passed on it since'), isOwn)
  }
})

test('a check that an agent runs in the background of its worktree covers nothing it changed there after the check began', async () => {
  const s = await play()
  for (const isLate of [false, true]) {
    const { report } = await s.agent({}, { background: true, work: async (id: string) => {
      const file = `${s.isolate(id).path}/a.ts`
      const edits = async (text: string) => { s.write(file.slice(s.top.length + 1), text); await s.tool('Write', { file_path: file }, { agentId: id }) }
      await edits('1')
      await s.tool('Bash', { command: 'npm test' }, { agentId: id, text: 'Command running in background with ID: b1. Output is being written to: /t/b1.output. If it exits' })
      if (isLate) await edits('2')
      await s.tool('Read', { file_path: '/t/b1.output' }, { agentId: id, text: 'Tests: 3 passed, 3 total\n[exited with code 0]' })
      await s.tool('Bash', { command: 'npm test' }) // of the project's copy, which holds nothing of that yet
    } })
    await report()
    assert.equal(said(await s.turn(), 'no check has passed on it since'), isLate)
  }
})

test('Claude\'s own command isn\'t taken for what changed a file of the same name in an agent\'s worktree', async () => {
  const { agent, turn, tool, write, isolate, top } = await play()
  assert.ok(said(await turn(() => tool('Bash', { command: 'cat a.py' }, { run: () => agent({}, { work: (id: string) => {
    const { path } = isolate(id)
    return tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => write(`${path}/a.py`.slice(top.length + 1), '1') })
  } }) })), 'no check has passed on it since'))
})

test('a review that read the work and answered counts as its check', async () => {
  const { agent, turn, tool, write, top } = await play()
  write('repo/a.ts', '1')
  const file = { file_path: `${top}/repo/a.ts` }
  const asked = async (look: string, reason = 'answer') => said(await turn(async () => {
    await agent({}, { work: (id: string) => tool('Edit', file, { agentId: id }) })
    await agent({ subagent_type: 'model-router:reviewer' }, { reason, work: (id: string) => tool(look, look === 'Read' ? file : { pattern: 'x' }, { agentId: id }) })
  }), 'no check has passed on it since')
  for (const look of ['Read', 'Grep', 'Glob']) assert.equal(await asked(look), false, look)
  assert.equal(await asked('Read', 'aborted'), true, 'it was stopped before it answered')
})

test('a review that the router stopped, or that ran out of turns, is none, and a stopped run is no run a redo climbs from', async () => {
  const s = await play({ isInteractive: true, options: { max_tier: 'opus' } })
  s.write('repo/a.ts', '1')
  const file = { file_path: `${s.top}/repo/a.ts` }
  const asked = async (more: string | null, says = 'done') => said(await s.turn(async () => {
    await s.agent({}, { work: (id: string) => s.tool('Edit', file, { agentId: id }) })
    await s.agent({ subagent_type: 'model-router:reviewer', description: more ? 'Look' : 'See' }, { says, work: async (id: string) => {
      await s.tool('Read', file, { agentId: id })
      if (more) await s.step({ agentId: id, model: more })
    } })
  }), 'no check has passed on it since')
  assert.deepEqual([await asked(null), await asked(null, ''), await asked('claude-fable-5-2')], [false, true, true])
  assert.deepEqual((await drawn(s)).agents.map(({ name, status }: any) => [name, status]).filter(([name]: string[]) => name !== 'a task'), [['See', 'completed'], ['See', 'completed'], ['Look', 'killed']])
  assert.deepEqual(Object.keys((await s.book()).runs.done).map(task => task.split('\0')[1]).sort(), ['a task', 'see'])
})

test('an agent that the router stopped shows as stopped on the model it ran on, however Claude Code lists it, until a message wakes it', async () => {
  const s = await play({ isInteractive: true, options: { max_tier: 'opus' } })
  const { id } = await s.agent({ model: 'sonnet' }, { background: true, work: (id: string) => s.step({ agentId: id, model: 'claude-fable-5-2' }) })
  const row = s.engine.agents.find(one => one.id === id)!
  // Its last request goes by the model that was refused, and the router's answer counts as the agent's own.
  const lists = async (status: string, model: string) => {
    Object.assign(row, { status, taskStatus: status, model, lastRequest: { at: 1, model, effort: 'medium' } })
    await s.step({})
    const { agents: [one] } = await drawn(s)
    return [one.status, one.model]
  }
  assert.deepEqual(await lists('completed', 'claude-fable-5-2'), ['killed', 'sonnet'])
  assert.deepEqual(await lists('completed', 'claude-fable-5-2'), ['killed', 'sonnet'], 'and stays so')
  await s.fire('turn.start', { text: 'go on', turnId: 'woken', agentId: id })
  await s.step({ agentId: id, model: 'claude-sonnet-5-6' })
  assert.deepEqual(await lists('running', 'claude-sonnet-5-6'), ['running', 'claude-sonnet-5-6'])
  await s.fire('turn.complete', { agentId: id, turnId: 'woken', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  assert.deepEqual(await lists('completed', 'claude-sonnet-5-6'), ['completed', 'claude-sonnet-5-6'])
})

test('a reviewer that a message wakes checks what it reads then, and nothing where it only answers', async () => {
  const s = await play()
  s.write('repo/a.ts', '1')
  const uses = (name: string) => (id: string) => s.tool(name, { file_path: `${s.top}/repo/a.ts` }, { agentId: id })
  const edits = () => s.agent({}, { work: uses('Edit') })
  let id = ''
  assert.deepEqual(await s.turn(async () => { await edits(); id = (await s.agent({ subagent_type: 'model-router:reviewer' }, { background: true, work: uses('Read') })).id }), [])
  assert.deepEqual(await s.turn(async () => { await edits(); await wakes(s, id, () => uses('Read')(id)) }), [])
  assert.ok(said(await s.turn(async () => { await edits(); await wakes(s, id) }), 'no check has passed on it since'))
})

test('what another plugin put beside a report, an answer or a Stop stays there beside the router\'s own line', async () => {
  const { agent, tool, write, top, fire } = await play()
  write('repo/a.ts', '1')
  const works = () => agent({}, { background: true, work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
  const places: Record<string, () => Promise<string[]>> = {
    report: async () => (await works()).report({ context: ['theirs'] }),
    answer: async () => { await works(); return (await fire('tool.call', { tool: 'Agent', tool_use_id: 'toolu_x' }, async () => ({ result: { status: 'completed' }, text: 'done', context: ['theirs'] }))).context },
    stop: async () => { await works(); return (await fire('classic.Stop', { hook_event_name: 'Stop' }, async () => ({ additionalContext: ['theirs'] }))).additionalContext },
  }
  for (const [place, lines] of Object.entries(places)) {
    const read = await lines()
    assert.deepEqual([read[0], said(read, 'no check has passed on')], ['theirs', true], `${place} ${JSON.stringify(read)}`)
  }
})

test('a background agent\'s lines come with its report', async () => {
  const { agent, tool, write, top, prompt } = await play()
  write('repo/a.ts', '1')
  const { context, report } = await agent({}, { background: true, work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
  assert.ok(!said(context, 'no check has passed'))
  assert.ok(!said(await prompt('And how is it going?'), 'no check has passed'), 'what the person types is no report')
  assert.ok(said(await report(), 'no check has passed on code an agent changed'))
})

test('in auto mode an agent\'s lines come with the report it hands back, and not with what it sends on the way', async () => {
  const { agent, tool, write, top, prompt } = await play()
  write('repo/a.ts', '1')
  const { id } = await agent({}, { background: true, work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
  assert.ok(!said(await prompt(`<agent-message from="${id}">\nHalfway.\n</agent-message>`, { kind: 'peer' }), 'no check has passed'))
  assert.ok(!said(await prompt(handedBack(id)), 'no check has passed'), 'what the person pastes is no report')
  assert.ok(said(await prompt(handedBack(id), { kind: 'peer' }), 'no check has passed on code an agent changed'))
})

test('no report brings the word on a check once the gate or routing is off', async () => {
  for (const isGate of [true, false]) {
    const { agent, tool, write, top, fire, reload } = await play()
    write('repo/a.ts', '1')
    const { report } = await agent({}, { background: true, work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
    if (isGate) await reload({ verify_gate: false })
    else await fire('command.run', { command: 'model-router', args: 'off' })
    assert.ok(!said(await report(), 'no check has passed'), isGate ? 'the gate' : 'routing')
  }
})

test('the record counts each call, the ones changed or refused, and the second tries', async () => {
  const { agent, book } = await play({ options: { max_tier: 'sonnet' }, env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'team-x' } })
  for (const description of ['Fix it', 'Try it']) await agent({ model: 'haiku', description })
  assert.deepEqual((await book()).tally, { calls: 2, changed: 0, redos: 0 })
  assert.equal((await agent({ model: 'haiku', description: 'Redo: Fix it' })).sent.model, 'sonnet')
  assert.ok((await agent({}, { workflow: true })).deny)
  assert.deepEqual((await book()).tally, { calls: 4, changed: 2, redos: 1 })
  // One that goes out with a listed ID, where the alias it names would run its conversation's model.
  const listed = await play({ model: 'us.anthropic.claude-opus-5-6', env: { CLAUDE_CODE_USE_BEDROCK: '1', AWS_REGION: 'us-east-1' }, settings: { user: { availableModels: ['opus', 'claude-sonnet-5-6', 'haiku'] } } })
  assert.equal((await listed.agent({ model: 'sonnet' })).sent.model, 'claude-sonnet-5-6')
  assert.deepEqual((await listed.book()).tally, { calls: 1, changed: 1, redos: 0 })
  const said = async (args: string): Promise<string> => (await listed.fire('command.run', { command: 'model-router', args })).text
  assert.match(await said(''), /So far: 1 agent call went through the router in this conversation\. Changed or refused: 1\./)
  const day = JSON.parse(await said('usage --json'))
  assert.match(JSON.stringify(day), /"calls":1,"routed":1\b/)
})

const reads = async ({ tool }: { tool: (name: string, input?: object, how?: object) => Promise<any> }, times: number, how = {}): Promise<any[]> => {
  const found = []
  for (let n = 0; n < times; n++) found.push(await tool('Read', { file_path: '/x' }, { text: 'y'.repeat(9_000), ...how }))
  return found
}

test('an option that changes mid-session keeps what the conversation has on record', async () => {
  const { agent, reload, prompt } = await play(ruled({ 'general-purpose': { model: 'sonnet' } }))
  await prompt('use opus for this')
  await agent({ model: 'opus', description: 'Fix it' })
  await reload({ verify_gate: false })
  assert.equal((await agent({ model: 'opus' })).sent.model, 'opus')
  assert.equal((await agent({ model: 'opus', description: 'Redo: Fix it' })).steps[0]!.effort, 'high')
})

test('a rule the person changes in mid-session holds from the next call on, also where its file keeps its size', async () => {
  const [before, after] = ['haiku', 'fable'].map(model => ruled({ 'general-purpose': { model } }))
  const { agent, write, base } = await play(before)
  assert.equal((await agent({ model: 'opus' })).sent.model, 'haiku')
  for (const [path, text] of Object.entries(after!.files)) {
    write(path, text)
    utimesSync(join(base, path), new Date(), new Date(Date.now() + 5_000)) // a coarse clock can give two writes one time
  }
  assert.equal((await agent({ model: 'opus' })).sent.model, 'fable')
})

test('a tool that the router hears of runs once, in the conversation and in an agent', async () => {
  const s = await play({ options: { max_tier: 'sonnet' } })
  s.write('repo/a.ts', '1')
  for (const [name, input] of [['Bash', { command: 'npm test' }], ['Write', { file_path: `${s.top}/repo/a.ts` }], ['Skill', { skill: 'go' }], ['WebSearch', { query: 'x' }]] as const) for (const agentId of [undefined, 'a1']) {
    let runs = 0
    await s.tool(name, input, { agentId, run: async () => { runs++ } })
    assert.equal(runs, 1, `${name}, ${agentId}`)
  }
})

test('a clear starts another conversation: nothing asked for or run before it counts', async () => {
  const { agent, clear, prompt } = await play(ruled({ 'general-purpose': { model: 'sonnet' } }))
  await prompt('use opus for this')
  await agent({ model: 'opus', description: 'Fix it' })
  await clear()
  const { sent, steps } = await agent({ model: 'opus', description: 'Fix it' })
  assert.deepEqual([sent.model, steps[0]!.effort], ['sonnet', 'medium'])
})

test('what an agent changed before a clear brings the line and the ask once it ends after it, unless a check covered it by then', async () => {
  const edits = async (s: any, id: string, file = `${s.top}/repo/a.ts`) => { s.write(file.slice(s.top.length + 1), `${Math.random()}`); await s.tool('Write', { file_path: file }, { agentId: id }) }
  const clear = async (s: any) => { await s.rest(); await s.clear() }
  const apart = async (s: any, id: string) => edits(s, id, `${s.isolate(id).path}/a.ts`)
  const test = (s: any, agentId?: string) => s.tool('Bash', { command: 'npm test' }, { agentId })
  const cases: [string, (s: any, id: string) => Promise<unknown>, boolean][] = [
    ['code', async (s, id) => { await edits(s, id); await clear(s) }, true],
    ['its shell', async (s, id) => { await s.tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => { s.write('repo/a.ts', '2'); s.engine.changes = [{ path: 'a.ts', state: 'modified' }] } }); await clear(s) }, true],
    ['a document', async (s, id) => { await edits(s, id, `${s.top}/repo/notes.md`); await clear(s) }, false],
    ['a check before', async (s, id) => { await edits(s, id); await test(s); await clear(s) }, false],
    ['a check after', async (s, id) => { await edits(s, id); await clear(s); await test(s, id) }, false],
    ['a change after that check', async (s, id) => { await edits(s, id); await clear(s); await test(s, id); await edits(s, id) }, true],
    ['two clears', async (s, id) => { await edits(s, id); await clear(s); await clear(s) }, true],
    ['a worktree', async (s, id) => { await apart(s, id); await clear(s) }, true],
    ['a check in the worktree before', async (s, id) => { await apart(s, id); await test(s, id); await clear(s) }, false],
    ['a check in the worktree after', async (s, id) => { await apart(s, id); await clear(s); await test(s, id) }, false],
    ['a check of the project before', async (s, id) => { await apart(s, id); await test(s); await clear(s) }, true],
    ['a check of the project after', async (s, id) => { await apart(s, id); await clear(s); await test(s) }, true],
  ]
  for (const [name, work, isAsked] of cases) {
    const s = await play()
    const { report } = await s.agent({}, { background: true, work: (id: string) => work(s, id) })
    assert.equal(said(await report(), 'no check has passed on code an agent changed'), isAsked, name)
    assert.equal(said(await s.turn(), 'no check has passed on it since'), isAsked, name)
    assert.deepEqual(await s.turn(), [], name)
  }
})

test('after a rewind or a resume the command, the pane and the routing go by the switch that the record put back holds', async () => {
  const { agent, book, fire, state, rest, resume, rewind } = await play({ isInteractive: true, options: { max_tier: 'haiku' } })
  const ask = async (args = ''): Promise<string> => (await fire('command.run', { command: 'model-router', args })).text
  const shows = async (): Promise<unknown> => { await rest(); return ((await state.get('model-router.board')) as any).routing }
  await ask('off')
  const off = await book()
  await ask('on')
  assert.equal(await shows(), true)
  await rewind({ book: off })
  assert.equal(await shows(), false)
  assert.match(await ask(), /^\*\*Routing is off\*\* for this conversation/)
  assert.equal((await agent({ model: 'opus' })).sent.model, 'opus')
  await state.set('model-router.book', { ...off, switched: null }) // where nothing tells of the change
  assert.match(await ask(), /^\*\*Routing is on\*\*\. /)
  await resume('s2', { book: off })
  assert.equal(await shows(), false)
})

test('the switch of a record put back holds also where another mod read its own before, which fixes what every read of that event finds', async () => {
  const { $, book, clear, fire, state, rest } = await play({ isInteractive: true })
  const { get } = $.state
  await fire('command.run', { command: 'model-router', args: 'off' })
  const before = { value: await book(), version: 1 }
  $.state.get = async (ref: any) => (ref.key === 'book' ? before : get(ref))
  await clear()
  $.state.get = get // the event is over
  await rest()
  assert.equal(((await state.get('model-router.board')) as any).routing, true)
})

test('an agent that works on through a clear, a reload or 600 others keeps the effort its call was given, and all it used counts', async () => {
  const passes: Record<string, (s: any) => Promise<unknown>> = {
    clear: s => s.clear(),
    reload: s => s.reload(),
    'a reload and a clear': async s => {
      await s.book() // the effort its call was given
      await s.reload()
      await s.clear()
    },
    'others and a reload': async s => {
      for (let n = 0; n < 600; n++) await s.agent({ model: 'haiku', subagent_type: 'Explore', description: `stage ${n}`, prompt: `p${n}` }, { workflow: true })
      await s.reload()
    },
  }
  for (const [name, pass] of Object.entries(passes)) {
    const s = await play(ruled({ 'general-purpose': { level: 'complex' } }))
    await s.step({})
    let after: any
    await s.agent({ model: 'opus' }, { background: true, work: async (id: string) => {
      const row = s.engine.agents.find(one => one.id === id)!
      Object.assign(row, { usage: [{ model: 'opus', input_tokens: 40, output_tokens: 2, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }], cost: { usd: 0.004 } })
      await pass(s)
      after = (await s.step({ agentId: id, model: 'claude-opus-5-6', effort: 'medium' })).sent
    } })
    await s.book()
    const { agents, tokens } = await s.day()
    // The played agent ends with 110 tokens and $0.01 on its own list, which a clear had started over.
    const [used, usd] = name.endsWith('clear') ? [152, '0.014'] : [110, '0.010']
    assert.deepEqual([after.effort, tokens.opus, agents['general-purpose'].usd.toFixed(3), agents['general-purpose'].priced], ['high', used, usd, 1], name)
  }
})

test('an agent whose run ends while a clear counts it is counted once', async () => {
  const s = await play()
  const { completes } = await s.agent({ model: 'opus' }, { background: true, isLate: true })
  await s.rest()
  const { read } = s.$.settings
  let open = (): void => {}
  const opened = new Promise<void>(done => { open = done })
  s.$.settings.read = async (e: any) => { await opened; return read(e) }
  const ends = completes()
  await s.clear()
  open()
  await ends
  await s.book()
  const { agents, tokens } = await s.day()
  assert.deepEqual([tokens.opus, agents['general-purpose'].usd.toFixed(3), agents['general-purpose'].priced], [110, '0.010', 1])
})

test('an agent that waits for its own agent works on across a clear: its effort, its ask and the one run it counts as', async () => {
  for (const [how, clears] of [['no clear', 0], ['clear', 1], ['two clears', 2]] as const) {
    const s = await play(ruled({ 'general-purpose': { level: 'complex' } }))
    const { agent, engine, fire, step, tool, write, top } = s
    await step({})
    write('repo/a.ts', '1')
    let after: any
    const { report } = await agent({ model: 'opus' }, { background: true, work: async (id: string) => {
      const row = engine.agents.find(one => one.id === id)!
      const usage = (tokens: number) => [{ model: 'opus', input_tokens: tokens, output_tokens: 0, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }]
      await tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id })
      Object.assign(row, { status: 'waiting', taskStatus: 'completed', usage: usage(40), cost: { usd: 0.004 } })
      await fire('turn.complete', { agentId: id, turnId: id, reason: 'answer', answer: 'waits', durationMs: 1, isAborted: false })
      for (let n = 0; n < clears; n++) {
        await s.rest()
        await s.clear()
      }
      Object.assign(row, { status: 'running', taskStatus: 'running' })
      await fire('turn.start', { text: '<task-notification>', turnId: id, agentId: id })
      after = (await step({ agentId: id, model: 'claude-opus-5-6', effort: 'medium' })).sent
    } })
    assert.ok(said(await report(), 'no check has passed on code an agent changed'), how)
    assert.ok(said(await s.turn(), 'no check has passed on it since'), how)
    assert.deepEqual(await s.turn(), [], how)
    const { agents, tokens } = await s.day()
    const { priced, ranOn } = agents['general-purpose']
    assert.deepEqual([after.effort, tokens.opus, priced, Object.values(ranOn)], ['high', clears ? 150 : 110, 1, [1]], how)
  }
})

test('code of an agent that begins to wait only once its run is over brings the ask across a clear, unless a check came before that', async () => {
  for (const [isApart, checks, clears] of [[false, false, true], [false, true, true], [true, false, true], [true, true, true], [false, true, false], [true, true, false]]) {
    const s = await play()
    const { agent, engine, fire, tool, write, top } = s
    write('repo/a.ts', '1')
    const { report } = await agent({}, { background: true, work: async (id: string) => {
      const row = engine.agents.find(one => one.id === id)!
      const file = isApart ? `${s.isolate(id).path}/a.ts` : `${top}/repo/a.ts`
      await tool('Edit', { file_path: file }, { agentId: id, run: async () => write(file.slice(top.length + 1), '2') })
      await fire('turn.complete', { agentId: id, turnId: id, reason: 'answer', answer: 'waits', durationMs: 1, isAborted: false })
      Object.assign(row, { status: 'waiting', taskStatus: 'completed' })
      await s.rest()
      if (checks) await tool('Bash', { command: 'npm test' })
      if (clears) await s.clear()
      Object.assign(row, { status: 'running', taskStatus: 'running' })
      await fire('turn.start', { text: '<task-notification>', turnId: id, agentId: id })
    } })
    const how = `in a worktree: ${isApart}, checked: ${checks}, cleared: ${clears}`
    assert.equal(said(await report(), 'no check has passed on code an agent changed'), !checks, how)
    assert.equal(said(await s.turn(), 'no check has passed on it since'), !checks, how)
    assert.deepEqual(await s.turn(), [], how)
  }
})

test('code an agent changed in a turn that a kill cut off brings the ask once that session goes on, in no other one, and not where a check covered it', async () => {
  type Session = Awaited<ReturnType<typeof play>>
  const edits = (s: Session, isApart = false) => s.agent({}, { background: true, work: async (id: string) => {
    const file = isApart ? `${s.isolate(id).path}/a.ts` : `${s.top}/repo/a.ts`
    await s.tool('Edit', { file_path: file }, { agentId: id, run: async () => s.write(file.slice(s.top.length + 1), '2') })
  } })
  const checks = (s: Session) => s.tool('Bash', { command: 'npm test' })
  const open = async (s: Session): Promise<string[]> => { await s.rest(); return Object.keys(await s.store.get('open') ?? {}) }
  const starts = async (s: Session, id = 's1'): Promise<void> => { s.engine.id = id; await s.reload() } // in another process
  /** A session whose record is still the one of the turn before. */
  const killed = async (works: (s: Session) => Promise<unknown>): Promise<Session> => {
    const s = await play()
    s.write('repo/a.ts', '1')
    await s.turn()
    const was = await s.state.get('model-router.book')
    await works(s)
    await s.rest()
    s.state.held.clear()
    if (was) await s.state.set('model-router.book', was)
    s.engine.agents = []
    return s
  }
  const asks = (lines: readonly string[]): boolean => said(lines, 'no check has passed on it since')
  for (const isApart of [false, true]) {
    const s = await killed(s => edits(s, isApart))
    await starts(s, 's2')
    assert.deepEqual(await s.turn(), [], 'another session')
    await starts(s)
    assert.deepEqual([asks(await s.turn()), await open(s), await s.turn()], [true, [], []], `in a worktree: ${isApart}`)
    await starts(s)
    assert.deepEqual(await s.turn(), [], 'and once alone')
  }
  const covered = await killed(async s => { await edits(s); assert.deepEqual(await open(s), ['s1']); await checks(s) })
  assert.deepEqual(await open(covered), [])
  await starts(covered)
  assert.deepEqual(await covered.turn(), [])
  const later = await killed(edits)
  await starts(later)
  assert.deepEqual(await later.turn(() => checks(later)), [], 'a check after it goes on')
  const twice = await killed(edits)
  await starts(twice)
  await twice.prompt('go on')
  twice.state.held.clear()
  await starts(twice)
  assert.ok(asks(await twice.turn()), 'killed once more before the ask')
  const cleared = await play()
  cleared.write('repo/a.ts', '1')
  await edits(cleared)
  await cleared.rest()
  await cleared.clear()
  assert.deepEqual([await cleared.turn(), await open(cleared)], [[], ['s1']], 'after /clear')
  await cleared.resume('s1')
  assert.ok(asks(await cleared.turn()), 'back in it by /resume')
  const early = await play()
  early.write('repo/a.ts', '1')
  const { get } = early.$.store
  let answers = (): void => {}
  const answered = new Promise<void>(open => { answers = open })
  early.$.store.get = async (...args: Parameters<typeof get>) => { if (args[0] === 'open') await answered; return get(...args) }
  await starts(early)
  await early.tool('Edit', { file_path: `${early.top}/repo/a.ts` }, { agentId: 'x', run: async () => early.write('repo/a.ts', '2') })
  answers()
  assert.deepEqual(await open(early), ['s1'], 'changed before the store answered')
  /** A session that goes on, with the store's answer held back until `during` is over. */
  const waits = async (during: (s: Session) => Promise<unknown>): Promise<Session> => {
    const s = await killed(edits)
    const { get } = s.$.store
    let answers = (): void => {}
    const answered = new Promise<void>(open => { answers = open })
    s.$.store.get = async (...args: Parameters<typeof get>) => { if (args[0] === 'open') await answered; return get(...args) }
    await starts(s)
    await during(s)
    answers()
    await s.rest()
    return s
  }
  const settled = await waits(async s => { await edits(s); await checks(s) })
  assert.deepEqual([await open(settled), await settled.turn()], [[], []], 'a check before the store answered')
  const left = await waits(s => s.clear())
  assert.deepEqual([await left.turn(), await open(left)], [[], ['s1']], 'a /clear before the store answered')
  const rewound = await play()
  rewound.write('repo/a.ts', '1')
  await edits(rewound)
  assert.deepEqual(await open(rewound), ['s1'])
  await rewound.rewind()
  assert.deepEqual([await open(rewound), await rewound.turn()], [[], []], 'before the work, by a rewind')
})

test('what the record keeps of agents that ended stays small, since each turn adds a copy of it to the transcript', async () => {
  const { agent, book, step } = await play(ruled({ 'general-purpose': { level: 'complex' } }))
  await step({})
  for (let n = 0; n < 210; n++) await agent({ model: 'opus', description: `part ${n}` })
  const { wants } = await book()
  assert.equal(Object.keys(wants).length, 200)
  assert.deepEqual(Object.values(wants).at(-1), { effort: 'high', raiseOnly: true })
})

test('what an agent used counts once, whether Claude Code lists it, lists it still after a reload, or has no price for it', async () => {
  const s = await play()
  const { agent, engine, reload, fire, day, book } = s
  await agent({ model: 'sonnet', description: 'one' }, { background: true })
  await book()
  await reload()
  const { id } = engine.agents[0]!
  // A message wakes it: what it used before the reload is in the figures Claude Code lists.
  await fire('turn.start', { text: 'go on', turnId: 'x', agentId: id })
  Object.assign(engine.agents[0]!, { usage: [{ model: 'sonnet', input_tokens: 150, output_tokens: 10, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }], cost: { usd: 0.03 } })
  await fire('turn.complete', { agentId: id, turnId: 'x', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  await book()
  const { agents, tokens } = await day()
  assert.deepEqual([tokens.sonnet, agents['general-purpose'].usd.toFixed(2), Object.values(agents['general-purpose'].ranOn)], [160, '0.03', [1]])

  const other = await play()
  await other.agent({ model: 'sonnet' }, { workflow: true })
  await other.agent({ model: 'opus' }, { background: true, work: async (id: string) => { const row = other.engine.agents.find(one => one.id === id)!; Object.defineProperty(row, 'cost', { enumerable: true, get: () => ({ usd: 1, hasUnknownPrice: true }), set: () => {} }) } })
  await other.book()
  const { tokens: used, noPrice } = await other.day()
  assert.deepEqual([used, noPrice], [{ sonnet: 110, opus: 110 }, ['general-purpose']])
})

test('what an agent leaves is there as its report comes, also where another mod holds the end of its turn, and none of it twice', async () => {
  const SHELL = 'not through a file tool'
  for (const background of [false, true]) {
    const { agent, tool, step, write, top, engine, prompt, turn, day, book, state, rest } = await play({ options: { max_tier: 'sonnet' }, isInteractive: true })
    const reads = async (one: any): Promise<string[]> => (background ? one.report() : one.context)
    const parts = (lines: string[]) => [SHELL, 'switched from sonnet to opus mid-run', 'no check has passed on code'].map(part => lines.filter(line => line.includes(part)).length)
    write('repo/a.ts', '1')
    const coder = await agent({ model: 'sonnet', description: 'fix it' }, { runs: () => 'claude-sonnet-5-6', isLate: true, background, work: async (id: string) => {
      await step({ agentId: id, model: 'claude-sonnet-5-6' }, { usage: { model: 'claude-opus-5-6', input_tokens: 1, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 } })
      await tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id })
      await tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => { write('repo/out.json', '{}'); engine.changes = [{ path: 'out.json', state: 'untracked' }] } })
    } })
    assert.deepEqual(parts(await reads(coder)), [1, 1, 1], `background ${background}`)
    await coder.completes()
    assert.deepEqual(parts(await prompt('go on')), [0, 0, 0])
    const reviewer = await agent({ subagent_type: 'model-router:reviewer' }, { isLate: true, background, work: (id: string) => tool('Read', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
    await reads(reviewer)
    assert.deepEqual(await turn(), [], 'the review counts as the check')
    await reviewer.completes()
    const small = await agent({ model: 'haiku', description: 'count it' }, { isLate: true, background })
    await reads(small)
    assert.equal((await agent({ model: 'haiku', description: 'Redo: count it' })).sent.model, 'sonnet', 'a redo climbs from it')
    await small.completes()
    assert.deepEqual([(await book()).runs.out, (await day()).agents['general-purpose'].priced], [{}, 3])
    await rest()
    assert.deepEqual(((await state.get('model-router.board')) as any).agents.map((one: any) => one.status), Array(4).fill('completed'))
  }
})

test('an agent that a message wakes names no file again that its last report named', async () => {
  const { agent, fire, tool, write, engine, prompt } = await play()
  const { id } = await agent({}, { background: true, work: (id: string) => tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => { write('repo/out.json', '{}'); engine.changes = [{ path: 'out.json', state: 'untracked' }] } }) })
  const reads = () => prompt('<task-notification>', { kind: 'task-notification' })
  assert.ok(said(await reads(), '`out.json`'))
  await fire('turn.start', { text: 'go on', turnId: 'x', agentId: id })
  await fire('turn.complete', { agentId: id, turnId: 'x', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  assert.ok(!said(await reads(), 'not through a file tool'))
})

test('a run that switched models gives a redo no step to climb from', async () => {
  const redone = async (models: string[]) => {
    const { agent, step, book } = await play()
    await agent({ model: 'sonnet', description: 'fix it' }, { work: async (id: string) => { for (const model of models) await step({ agentId: id, model, effort: 'medium' }) } })
    return Object.keys((await book()).runs.done)
  }
  assert.deepEqual([(await redone(['sonnet'])).length, (await redone(['claude-haiku-5-5', 'sonnet'])).length], [1, 0])
})

test('what an agent used until the person quits counts, also right after a clear, though Claude Code lists no agent any more then', async () => {
  for (const before of ['', 'clear', 'reload'] as const) {
    const { $, agent, engine, fire, clear, reload, step, day } = await play()
    let quit!: () => void
    const isOver = new Promise<void>(done => { quit = done })
    void agent({ model: 'haiku' }, { background: true, work: async (id: string) => {
      const row = engine.agents.find(one => one.id === id)!
      Object.assign(row, { usage: [{ model: 'haiku', input_tokens: 40, output_tokens: 2, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }], cost: { usd: 0.004 }, lastRequest: { model: 'haiku' } })
      await step({ agentId: id, model: 'haiku' })
      if (before) await { clear, reload }[before]()
      $.agent.list = async () => { throw new Error('the session is closing') }
      await fire('session.end', { reason: 'prompt_input_exit', sessionId: 's1', resume: {} })
      quit()
      await new Promise(() => {})
    } })
    await isOver
    const { agents, tokens: used, runs } = await day()
    assert.deepEqual([used, agents['general-purpose'].usd, runs], [{ haiku: 42 }, 0.004, { haiku: 1 }], before)
  }
})

test('what an agent used before a message woke it isn\'t counted again after a reload in its new run', async () => {
  const { agent, engine, reload, fire, day, book } = await play()
  await agent({ model: 'sonnet' }, { background: true })
  await book()
  const row = engine.agents[0]!
  await fire('turn.start', { text: 'go on', turnId: 'x', agentId: row.id })
  Object.assign(row, { status: 'running', taskStatus: 'running' })
  await reload()
  Object.assign(row, { usage: [{ model: 'sonnet', input_tokens: 150, output_tokens: 10, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }], cost: { usd: 0.03 } })
  await fire('turn.complete', { agentId: row.id, turnId: 'x', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  await book()
  assert.equal((await day()).tokens.sonnet, 160)
})

test('an agent that failed keeps its row while others can go in its place, and many that failed don\'t push those out', async () => {
  const s = await play({ isInteractive: true })
  const failed = async (count: number): Promise<number> => {
    for (let n = 0; n < count; n++) await s.agent({ model: 'sonnet' }, { fails: 'API Error: 500' })
    for (let n = 0; n < 40; n++) await s.agent({ model: 'sonnet' })
    await s.book()
    const { agents } = await drawn(s)
    assert.equal(agents.length, 30)
    return agents.filter(({ status }: any) => status === 'failed').length
  }
  assert.deepEqual([await failed(2), await failed(20)], [2, 10])
})

test('one of many agents that a message wakes long after it ended counts once, in the usage and in the pane, also after reloads of the mod', async () => {
  const used = (tokens: number) => [{ model: 'sonnet', input_tokens: tokens, output_tokens: 0, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }]
  for (const reloads of [0, 1, 2]) {
    const s = await play({ isInteractive: true })
    const { agent, engine, reload, fire, day, book } = s
    const woken: string[] = []
    for (let n = 0; n < 600; n++) {
      const { id } = await agent({ model: 'sonnet' }) // which leaves the list as its report is in
      if (n < 6) woken.push(id)
    }
    await book()
    const [before, was] = [await day(), await drawn(s)]
    const sum = ({ agents, past = [] }: any): [number, string] => [agents.length + past.reduce((all: number, { count }: any) => all + count, 0),
      [...agents, ...past].reduce((all: number, { usd = 0 }: any) => all + usd, 0).toFixed(2)]
    assert.deepEqual([sum(was)[0], was.agents.some(({ id }: any) => woken.includes(id))], [600, false])
    for (let n = 0; n < reloads; n++) {
      await reload()
      await drawn(s)
    }
    for (const id of woken) {
      engine.agents = [{ id, type: 'general-purpose', status: 'running', taskStatus: 'running', startTime: 1, usage: used(110), cost: { usd: 0.01 } }]
      await fire('turn.start', { text: 'go on', turnId: `${id}-2`, agentId: id })
      const during = await drawn(s)
      assert.deepEqual([sum(during)[0], during.agents.find((row: any) => row.id === id).status], [600, 'running'], `${reloads} reloads`)
      Object.assign(engine.agents[0]!, { status: 'completed', taskStatus: 'completed', usage: used(150), cost: { usd: 0.03 } })
      await fire('turn.complete', { agentId: id, turnId: `${id}-2`, reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
    }
    await book()
    assert.deepEqual([(await day()).tokens.sonnet - before.tokens.sonnet, (await day()).agents['general-purpose'].usd.toFixed(2)], [6 * 40, (600 * 0.01 + 6 * 0.02).toFixed(2)], `${reloads} reloads`)
    assert.deepEqual(sum(await drawn(s)), [600, (600 * 0.01 + 6 * 0.02).toFixed(2)], `${reloads} reloads`)
  }
})

test('an agent that left Claude Code\'s list before a reload counts once as a message wakes it, and its failed check still settles none of its code', async () => {
  const s = await play()
  const { agent, engine, reload, fire, tool, write, top, turn, day, book } = s
  write('repo/a.ts', '1')
  const helper = await agent({ model: 'sonnet' }, { work: async (id: string) => { await tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) } })
  await book()
  assert.deepEqual(engine.agents, [])
  await reload()
  const asks = await turn(async () => {
    engine.agents = [{ id: helper.id, type: 'general-purpose', description: 'd', status: 'running', taskStatus: 'running', startTime: 1 }]
    await s.resumes(helper, undefined, { model: 'sonnet' })
    await tool('Bash', { command: 'npm test' }, { agentId: helper.id, isError: true, text: '1 failing' })
    // Claude Code's figures for it are those of both runs.
    Object.assign(engine.agents[0]!, { status: 'completed', taskStatus: 'completed', usage: [{ model: 'sonnet', input_tokens: 150, output_tokens: 10, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }], cost: { usd: 0.03 } })
    await fire('turn.complete', { agentId: helper.id, turnId: `${helper.id}-2`, reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  })
  await book()
  const { agents, tokens } = await day()
  assert.deepEqual([tokens.sonnet, Object.values(agents['general-purpose'].ranOn), agents['general-purpose'].usd.toFixed(2)], [160, [1], '0.03'])
  assert.equal(asks.length, 1)
})

test('a workflow\'s agent at work as the mod loads again counts under its own type, also after a clear, and its failed check settles none of its code', async () => {
  for (const isCleared of [false, true]) {
    const { agent, clear, reload, tool, write, top, turn, day, book } = await play()
    write('repo/a.ts', '1')
    await agent({ model: 'haiku', subagent_type: 'Explore' }, { workflow: true, work: async (id: string) => {
      if (isCleared) await clear()
      await tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id })
      await book()
      await reload()
      await tool('Bash', { command: 'npm test' }, { agentId: id, isError: true, text: '1 failing' })
    } })
    assert.equal((await turn()).length, 1)
    await book()
    const { agents, tokens } = await day()
    assert.deepEqual([tokens, Object.keys(agents), agents.Explore.ranOn], [{ haiku: 110 }, ['Explore'], { haiku: 1 }], `cleared ${isCleared}`)
  }
})

test('a workflow\'s agent counts also where the mod loads again and a clear comes, both within one request of its', async () => {
  const { agent, clear, reload, day } = await play()
  await agent({ model: 'haiku', subagent_type: 'Explore' }, { workflow: true, waits: async () => { await reload(); await clear() } })
  const { agents, tokens } = await day()
  assert.deepEqual([tokens, agents.Explore?.ranOn], [{ haiku: 110 }, { haiku: 1 }])
})

test('an agent\'s request between two conversations leaves the unchecked code of each under its own session', async () => {
  const s = await play({ files: { 'repo/a.ts': '1' } })
  const edits = (text: string) => s.agent({}, { work: async (id: string) => { s.write('repo/a.ts', text); await s.tool('Edit', { file_path: `${s.top}/repo/a.ts` }, { agentId: id }) } })
  const open = async () => { await s.book(); return Object.keys(await s.store.get('open') as object).length }
  await edits('2')
  assert.equal(await open(), 1)
  // Another mod's hook takes its time as the session ends, and an agent goes on meanwhile.
  await s.clear(async () => { await s.step({ agentId: 'other', index: 0 }); await s.rest() })
  assert.equal(await open(), 1, 'the first conversation can be resumed')
  await edits('3')
  assert.equal(await open(), 2)
})

test('all that a fork and an agent a message woke used counts once where the mod loads again while they work, also after a clear', async () => {
  const usage = (tokens: number) => [{ model: 'claude-opus-5-6', input_tokens: tokens, output_tokens: 0, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }]
  for (const isCleared of [false, true]) {
    const s = await play()
    const { agent, clear, engine, load, starts, fire, step, day, book } = s
    const { id } = await agent({ description: 'woken' }, { background: true }) // 110 tokens and $0.01
    const row = engine.agents[0]!
    await fire('turn.start', { text: 'go on', turnId: 'x', agentId: id })
    Object.assign(row, { status: 'running', taskStatus: 'running', usage: usage(150), cost: { usd: 0.03 } })
    await step({ agentId: id, turnId: 'x', model: 'opus' })
    await agent({ subagent_type: 'fork' }, { background: true, work: async (fork: string) => {
      const other = engine.agents.find(one => one.id === fork)!
      Object.assign(other, { usage: usage(70), cost: { usd: 0.007 } })
      if (isCleared) {
        await clear(book)
        await book()
        // The fork ends with 110 tokens and $0.01 of its own list, and the woken one with these.
        Object.assign(row, { usage: usage(5), cost: { usd: 0.001 } })
      }
      load()
      await step({ agentId: id, turnId: 'x', model: 'opus' }) // before the mod hears that it is loaded
      await starts()
      Object.assign(row, isCleared ? { usage: usage(20), cost: { usd: 0.002 } } : { usage: usage(200), cost: { usd: 0.05 } })
      await fire('turn.complete', { agentId: id, turnId: 'x', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
    } })
    await book()
    const { agents, tokens } = await day()
    const figures = (name: string) => [agents[name].usd.toFixed(3), agents[name].priced, Object.values(agents[name].ranOn)]
    assert.deepEqual(figures('general-purpose'), [isCleared ? '0.032' : '0.050', 1, [1]], `woken, ${isCleared}`)
    assert.deepEqual(figures('fork'), [isCleared ? '0.017' : '0.010', 1, [1]], `fork, ${isCleared}`)
    assert.equal(Object.values<number>(tokens).reduce((sum, count) => sum + count), isCleared ? 150 + 20 + 70 + 110 : 200 + 110)
  }
})

test('what an agent that Claude Code lists no more used counts, also once a message woke it', async () => {
  const { agent, fire, day, book } = await play()
  const { id } = await agent({ model: 'sonnet' }) // dropped from the list as its report is in
  await fire('turn.start', { text: 'go on', turnId: 'x', agentId: id })
  await fire('turn.complete', { agentId: id, turnId: 'x', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false,
    usage: { model: 'sonnet', input_tokens: 40, output_tokens: 2, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 } })
  await book()
  assert.equal((await day()).tokens.sonnet, 152)
})

test('a session ends once what its last agents used is written', async () => {
  const { $, agent, fire, store, day } = await play()
  const slowly = (run: (...args: any[]) => Promise<any>) => async (...args: any[]) => { await new Promise(done => setTimeout(done, 10)); return run(...args) }
  $.store = { ...store, get: slowly(store.get), set: slowly(store.set) }
  await Promise.all(Array.from({ length: 8 }, (_, n) => agent({ prompt: `p${n}` }, { background: true })))
  await fire('session.end', { reason: 'other', sessionId: 's1', resume: {} })
  assert.deepEqual([(await day()).agents['general-purpose'].calls, (await day()).agents['general-purpose'].priced], [8, 8])
})

test('a session ends once what the person asked for is on record', async () => {
  const { $, fire, prompt, state } = await play()
  const { set } = $.state
  $.state.set = async (...args: any[]) => { await new Promise(done => setTimeout(done, 40)); return set(...args) }
  await prompt('use opus for this')
  await fire('session.end', { reason: 'other', sessionId: 's1', resume: {} })
  assert.deepEqual((await state.get('model-router.book') as any).asked, ['opus'])
})

test('after a clear, an agent whose run starts before its spawn answers keeps its route in the pane', async () => {
  const { clear, engine, fire, state, rest } = await play({ isInteractive: true })
  const start = async (id: string) => {
    await fire('agent.spawn', { tool_use_id: `toolu_${id}`, prompt: id, description: id, subagentType: 'Explore', parentModel: engine.model, background: false, provider: { plugin: 'engine' } }, async () => {
      engine.agents.push({ id, type: 'Explore', status: 'running', taskStatus: 'running', startTime: 1, description: id })
      await fire('turn.start', { text: id, turnId: id, agentId: id })
      await rest() // the pane lists it by now
      return { agentId: id }
    })
    await rest()
    return (await rowOf(id)).call
  }
  const rowOf = async (id: string) => ((await state.get('model-router.board')) as any).agents.find((row: any) => row.id === id)
  assert.equal(await start('before'), 'toolu_before')
  await clear()
  engine.agents = []
  assert.equal(await start('after'), 'toolu_after')
  // Claude Code lists no agent of a workflow, so until its first request only the answer to its spawn tells its model.
  await fire('agent.spawn', { tool_use_id: 'toolu_w', prompt: 'w', description: 'w', subagentType: 'Explore', parentModel: engine.model, background: false, provider: { plugin: 'engine' }, workflow: { runId: 'wf_1', agentIndex: 1 } }, async () => ({ model: 'claude-haiku-5-5', agentId: 'stage' }))
  await rest()
  assert.equal((await rowOf('stage')).model, 'claude-haiku-5-5')
})

test('the day\'s usage holds each call, what it ran on, its tokens and its estimate', async () => {
  const { agent, book, day } = await play()
  await agent({ model: 'haiku' })
  await agent({ model: 'haiku' }, { background: true })
  await agent({ model: 'opus' }, { workflow: true })
  await book()
  const { agents, runs, tokens, noEstimate } = await day()
  assert.deepEqual([runs, tokens], [{ haiku: 2, opus: 1 }, { haiku: 220, opus: 110 }])
  const { calls, priced, usd } = agents['general-purpose']
  assert.deepEqual([calls, priced, usd.toFixed(2), noEstimate], [3, 2, '0.02', ['general-purpose']], 'a workflow\'s agent has no estimate')
  for (const fails of [GONE, 'the tool broke']) await agent({ model: 'haiku' }, { fails })
  await book()
  assert.equal((await day()).errors, 1, 'a call that failed on its model')
})

test('the usage holds what a summary that the router had made for an agent under a limit took', async () => {
  const tokens = { input_tokens: 900, output_tokens: 50, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
  const messages = Array.from({ length: 4 }, (_, n) => [
    { role: 'assistant', text: '', toolUses: [{ tool_use_id: `t${n}`, tool: 'Read', input: {} }], uuid: `a${n}` },
    { role: 'user', text: '', toolUses: [], toolResults: [{ tool_use_id: `t${n}`, text: 'x', isError: false }], uuid: `u${n}` }]).flat()
  for (const workflow of [false, true]) {
    const { $, agent, fire, day, book } = await play({ options: { max_tier: 'sonnet' } })
    $.model = { complete: async () => ({ isAnswered: true, text: '<summary>So far</summary>', model: 'claude-haiku-5-5', usage: tokens }) }
    $.session.messages = async ({ last }: { last: number }) => messages.slice(-last)
    await agent({ model: 'opus' }, { workflow, runs: () => 'claude-opus-5-6', work: (id: string) => fire('session.compact', { agentId: id, trigger: 'auto', messages }) })
    await book()
    assert.deepEqual((await day()).tokens, { sonnet: 110, 'claude-haiku-5-5': 950 }, String(workflow))
  }
})

test('the command waits for the turn to end, since Claude reads the answer of one that runs during it', async () => {
  const { fire, seen } = await play()
  assert.deepEqual(seen.commands.map(({ name, immediate }) => [name, immediate]), [['model-router', undefined]])
  assert.equal((await fire('command.run', { command: 'model-router', args: '' })).isTextDisplayOnly, true)
})

test('the pane names the model the person just switched to', async () => {
  const { engine, fire, state, rest } = await play({ isInteractive: true })
  const shown = async () => { await rest(); return (await state.get('model-router.routes') as any).session.model }
  assert.match(await shown(), /opus/)
  engine.model = 'claude-sonnet-5-6'
  await fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', to_model: 'claude-sonnet-5-6' })
  assert.match(await shown(), /sonnet/)
})

test('before Claude Code has named its agents, the policy and a dry run go by the agents\' files', async () => {
  const lab = AGENT('lab', 'effort: low\n')
  const rules = { 'home/.claude/model-router.json': JSON.stringify({ agents: { lab: { level: 'frontier' } } }) }
  const places: Record<string, string>[] = [{ 'home/.claude/agents/lab.md': lab }, { 'repo/.claude/agents/lab.md': lab, 'home/.claude/agents/lab.md': AGENT('lab', 'effort: max\n') }]
  for (const files of places) {
    const { prompt } = await play({ options: { max_tier: 'opus' }, files: { ...rules, ...files } })
    assert.ok(said(await prompt('/model-router:route', { command: { name: 'model-router:route' } }), '| lab | opus | low |'), Object.keys(files).join())
  }
})

test('the route skill reads the policy, also with routing off', async () => {
  for (const mode of ['auto', 'off']) {
    const { prompt } = await play({ options: { routing_mode: mode } })
    assert.ok(said(await prompt('/model-router:route', { command: { name: 'model-router:route' } }), `Routing: **${mode}**`))
  }
})

test('a reload of the mod shows no notice again, and one that is new', async () => {
  const { seen, reload } = await play({ settings: { project: { advisorModel: 'opus' } }, options: { max_tier: 'sonnet' }, env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'haiku' } })
  const before = [...seen.logs]
  assert.deepEqual(['advisorModel', 'CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL'].map(name => before.filter(line => line.includes(name)).length), [1, 1])
  await reload()
  assert.deepEqual(seen.logs, before)
  await reload({ max_tier: 'haiku' })
  assert.equal(new Set(seen.logs).size, seen.logs.length)
})

test('no notice comes with routing off, nor of a model that the lists close', async () => {
  const project = { advisorModel: 'claude-opus-5-6' }
  const logs = async (machine: object) => (await play({ options: { max_tier: 'sonnet' }, ...machine })).seen.logs
  assert.equal((await logs({ settings: { project } })).length, 1)
  assert.deepEqual(await logs({ settings: { project }, options: { max_tier: 'sonnet', routing_mode: 'off' } }), [])
  assert.deepEqual(await logs({ settings: { project, policy: { deniedModels: ['claude-opus-5-6'] } } }), [])
})

test('the settings hooks are told to stand aside, and the person reads what moves agents past the router', async () => {
  const { seen, book, clear, reload } = await play({ env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'haiku' } })
  await book()
  assert.equal(seen.env.MODEL_ROUTER_MOD, '4242 9001', 'hook.sh works again once the child it names is gone')
  assert.ok(said(seen.logs, 'CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL'))
  await clear()
  assert.equal(seen.children.length, 1, 'one child for each load of the mod')
  await reload()
  await book()
  assert.equal(seen.env.MODEL_ROUTER_MOD, '4242 9002')
})

test('the mark for the settings hooks is left at a later start where the first one couldn\'t tell the process', async () => {
  const s = await play({ begin: false })
  const { hookEnv } = s.$.process
  const start = () => s.fire('session.start', { cwd: '/', surface: null, isInteractive: false })
  s.$.process.hookEnv = async () => ({})
  await start()
  s.$.process.hookEnv = hookEnv
  await start()
  await s.book()
  assert.equal(s.seen.env.MODEL_ROUTER_MOD, '4242 9001')
})

test('a request whose hook runs out of time is held by its model\'s name, and the main conversation\'s goes on as it is', async () => {
  breaks(/timeout/)
  const { step } = await play({ options: { max_tier: 'sonnet' } })
  const goes = async (e: object) => (await step(e, {}, { isLate: 'before' })).sent!.model
  assert.deepEqual([await goes({ agentId: 'a1', model: 'claude-opus-5-6' }), await goes({ agentId: 'a1', model: 'claude-haiku-5-5' }), await goes({})], ['sonnet', 'claude-haiku-5-5', 'claude-opus-5-6'])
})

test('a request that got its answer isn\'t taken for one sent again, though the next one is as long', async () => {
  const { step } = await play({ options: { max_tier: 'sonnet' } })
  for (let n = 0; n < 2; n++) assert.equal((await step({ agentId: 'a1', model: 'claude-opus-5-6', messageCount: 5 })).sent?.model, 'sonnet')
})

test('an agent\'s compaction that breaks down is skipped under a limit, not made on a model outside it', async () => {
  breaks(/no summary/)
  breaks(/reading 'length'/)
  const compact = async (options: object) => {
    const { fire, step } = await play({ options })
    await step({ agentId: 'a1' }, { usage: null }) // too long, so it got no answer
    return fire('session.compact', { agentId: 'a1', trigger: 'auto', messages: null }, async () => 'compacted')
  }
  assert.match((await compact({ max_tier: 'haiku' })).skip, /did not compact this agent's conversation.*the plugin failed\.$/)
  assert.equal(await compact({}), 'compacted')
  // One that Claude Code itself could not make is told as its own failure.
  const inside = await play({ options: { max_tier: 'sonnet' } })
  await inside.step({ agentId: 'a1', model: 'claude-haiku-5-5' })
  await assert.rejects(inside.fire('session.compact', { agentId: 'a1', trigger: 'auto', messages: [] }, async () => { throw new Error('no summary') }), /no summary/)
  // With no limit an agent is still held once a project's chain moved it, but its work comes first.
  const { fire, step } = await play({ model: 'claude-sonnet-5-6', settings: { project: { fallbackModel: ['opus', 'sonnet'] } } })
  await step({ agentId: 'a1', model: 'claude-haiku-5-5', messageCount: 1 }, { usage: null })
  assert.equal((await step({ agentId: 'a1', model: 'claude-opus-5-6', messageCount: 1 }, { usage: null })).sent!.model, 'sonnet')
  assert.equal(await fire('session.compact', { agentId: 'a1', trigger: 'auto', messages: null }, async () => 'compacted'), 'compacted')
})

test('of an agent whose file lies among more than the router looks at Claude reads what it ran on and why, unless the call named a model', async () => {
  const one = '---\nname: one\ndescription: x\nmodel: haiku\n---\nDo it.'
  const ran = async (count: number, input: object = {}, options: object = {}) => {
    const files = { 'repo/.claude/agents/one.md': one, ...Object.fromEntries(Array.from({ length: count }, (_, n) => [`repo/.claude/agents/more/${n}.txt`, ''])) }
    const { agent } = await play({ files, options })
    const { sent, context } = await agent({ subagent_type: 'one', ...input }, { kind: { offer: { source: 'projectSettings' } } })
    return { model: sent.model, told: context.filter(line => line.includes('more agent files')) }
  }
  const says = (model: string) => [`This project's .claude/agents holds more agent files than Model Router looks at, so it couldn't see which model this agent's file names, and the agent ran on ${model}. Name a model on the call to choose another.`]
  assert.deepEqual(await ran(4_998), { model: 'haiku', told: [] })
  assert.deepEqual([await ran(4_999), await ran(4_999, {}, { max_tier: 'sonnet' })], [{ model: 'opus', told: says('opus') }, { model: 'sonnet', told: says('sonnet') }])
  assert.deepEqual((await ran(4_999, { model: 'haiku' })).told, [])
})

test('with a user limit and a broken machine a running agent goes on inside it, and no other starts', async () => {
  breaks(/broken/)
  const { step, $, agent } = await play({ options: { max_tier: 'haiku' } })
  $.session.info = async () => { throw new Error('broken') }
  const { sent } = await step({ agentId: 'a1', model: 'claude-opus-5-6' })
  assert.match(sent!.model, /haiku/)
  assert.match((await agent({ model: 'opus' })).deny!, /its check of this call failed or took too long/)
})

const NO_SONNET = { fails: 'API Error: 404 model: sonnet not_found_error' }

/** What agents started at once run at, by name, each with the brief `briefs` gives it, where each run's first request goes out before its spawn answers, once all of them
 *  are called. The first runs last. `sort` is what they are, and `before` names one that came and went with the first brief. `efforts` has what each call names, in a
 *  session at xhigh. */
async function early(names: readonly string[], { briefs = names.map(() => 'look'), sort = {}, before, efforts }: { briefs?: string[]; sort?: any; before?: string; efforts?: (string | undefined)[] } = {}): Promise<Record<string, string>> {
  const s = await play({ ...ruled({ careful: { level: 'complex' }, thorough: { level: 'complex' } }), ...(efforts ? { effort: 'xhigh' } : {}) })
  if (efforts) await s.fire('turn.start', { text: 'go', turnId: 't' })
  for (const agent of efforts ? names : []) await s.fire('agent.offer', { agent, description: 'x', source: 'built-in', provider: { plugin: 'engine' } }, async () => ({ isOffered: true }))
  await s.step({}) // the session's effort is known from its first request
  for (const [n, effort] of (efforts ?? []).entries()) await s.fire('tool.call', { tool: 'Agent', tool_use_id: `toolu_${names[n]}`, effort }, async () => ({ result: {}, text: 'ok' }))
  if (before) await s.agent({ subagent_type: before, prompt: briefs[0], description: 'look', model: 'opus' }, { background: true })
  const ran: Record<string, string> = {}
  const [called, ended] = [names.map(gate), names.map(gate)]
  const all = (gates: ReturnType<typeof gate>[]): Promise<unknown> => Promise.all(gates.map(({ isOpen }) => isOpen))
  await Promise.all(names.map((name, n) => s.fire('agent.spawn', { tool_use_id: `toolu_${name}`, prompt: briefs[n], description: 'look', subagentType: name, model: 'opus', parentModel: s.engine.model, provider: { plugin: 'engine' }, ...sort }, async sent => {
    called[n]!.open()
    await all(called)
    if (!n) await all(ended.slice(1)).then(s.rest)
    await s.fire('turn.start', { text: firstText(sent.prompt, sort), turnId: name, agentId: name })
    ran[name] = (await s.step({ agentId: name, model: 'claude-opus-5-6', ...(efforts?.[n] ? { effort: efforts[n] } : {}) })).sent!.effort
    ended[n]!.open()
    return { agentId: name }
  })))
  return ran
}

test('a run that starts before its spawn answers goes out at the effort of its own call, never at that of another with its brief', async () => {
  for (const sort of [{}, { workflow: { runId: 'wf_1', agentIndex: 1 } }, { isTeammate: true }]) {
    const say = JSON.stringify(sort)
    assert.deepEqual(await early(['careful'], { sort, briefs: ['look:\n\n  - here\n\tand there'] }), { careful: 'high' }, say)
    assert.deepEqual(await early(['careful', 'thorough'], { sort }), { careful: 'high', thorough: 'high' }, say)
    assert.equal((await early(['careful', 'plain'], { sort })).plain, 'medium', say)
    assert.deepEqual(await early(['careful', 'plain'], { sort, briefs: ['look', 'look here'] }), { careful: 'high', plain: 'medium' }, say)
    assert.deepEqual(await early(['plain', 'careful'], { sort, briefs: ['look', 'look here'] }), { careful: 'high', plain: 'medium' }, say)
    assert.deepEqual(await early(['careful', 'plain'], { sort, briefs: ['look', ''] }), { careful: 'high', plain: 'medium' }, say)
    assert.deepEqual(await early(['careful'], { sort, before: 'plain' }), { careful: 'high' }, `${say}, after one with its brief`)
  }
  assert.deepEqual(await early(['Explore', 'Plan'], { efforts: [undefined, undefined] }), { Explore: 'high', Plan: 'high' }, 'held, where nobody chose an effort for either')
  assert.deepEqual(await early(['Explore', 'Plan'], { efforts: [undefined, 'max'] }), { Explore: 'high', Plan: 'max' }, 'and never for the hold of another where its own call names one')
})

test('a model that ran as another twice is routed around', async () => {
  const { agent } = await play()
  const sent = async (how = {}) => (await agent({ model: 'sonnet' }, how)).sent.model
  assert.deepEqual([await sent({ runs: () => 'claude-haiku-5-5' }), await sent({ runs: () => 'claude-haiku-5-5' })], ['sonnet', 'sonnet'])
  assert.notEqual(await sent(), 'sonnet')
})

test('a run says nothing of a model where another mod moved it, it switched on the way, or it went where the call would have gone by itself', async () => {
  const [haiku, moved] = [() => 'claude-haiku-5-5', (e: any) => ({ ...e, model: 'haiku' })]
  for (const how of [{ ...NO_SONNET, moved }, { runs: haiku, moved }, { runs: haiku, isMoved: true }]) {
    const { agent, store, step } = await play()
    const work = 'isMoved' in how ? async (id: string) => { await step({ agentId: id, model: 'claude-sonnet-5-6' }) } : undefined
    await agent({ model: 'sonnet' }, { ...how, work })
    assert.equal(await store.get('health'), undefined, JSON.stringify(how))
  }
  const { agent, store } = await play({ files: { 'home/.claude/agents/dev.md': AGENT('dev', 'model: opus\n') }, options: { max_tier: 'sonnet' } })
  const { sent } = await agent({ subagent_type: 'dev' }, { runs: () => 'claude-opus-5-6', kind: { offer: { source: 'userSettings' } } })
  assert.deepEqual([sent.model, await store.get('health') ?? {}], ['sonnet', {}], 'its file names Opus, so the pick never arrived')
})

test('no ask comes as a prompt after a turn the person stopped, or while an agent still works', async () => {
  const s = await play({ guard: true })
  s.write('repo/a.ts', '1')
  const edits = (id: string) => s.tool('Edit', { file_path: `${s.top}/repo/a.ts` }, { agentId: id })
  await s.turn(() => s.agent({}, { work: edits }), { reason: 'aborted' })
  assert.deepEqual(s.seen.prompts, [])
  const [edited, open] = [gate(), gate()]
  let run: Promise<unknown> | undefined
  await s.turn(async () => { run = s.agent({}, { background: true, work: async (id: string) => { await edits(id); edited.open(); await open.isOpen } }); await edited.isOpen })
  assert.deepEqual(s.seen.prompts, [])
  open.open()
  await run
  await s.turn()
  assert.equal(s.seen.prompts.length, 1, 'the next turn asks')
})

test('Claude hears of an agent that a reply moved past max_tier', async () => {
  const { agent, step } = await play({ options: { max_tier: 'sonnet' } })
  const usage = { model: 'claude-opus-5-6', input_tokens: 1, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
  const { context } = await agent({ model: 'sonnet' }, { runs: () => 'claude-sonnet-5-6', work: (id: string) => step({ agentId: id, model: 'claude-sonnet-5-6' }, { usage }) })
  assert.ok(said(context, "switched from sonnet to opus mid-run, above the user's max_tier (sonnet)"), JSON.stringify(context))
})

test('Claude hears of an agent that switched models once, and after a message woke it only where that run left the limit too', async () => {
  const s = await play({ options: { max_tier: 'sonnet' } })
  const usage = { model: 'claude-opus-5-6', input_tokens: 1, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
  const leaves = (id: string) => s.step({ agentId: id, model: 'claude-sonnet-5-6' }, { usage })
  const { id } = await s.agent({ model: 'sonnet' }, { background: true, work: leaves })
  const reads = () => s.prompt('<task-notification>', { kind: 'task-notification' })
  assert.ok(said(await reads(), 'mid-run, above'))
  for (const isMoved of [false, true]) {
    await wakes(s, id, isMoved ? () => leaves(id) : undefined)
    await s.book()
    assert.equal(said(await reads(), 'mid-run, above'), isMoved)
  }
  // Claude Code's own list names each model a request asked for, also one that the router kept the agent off or stopped it on.
  const ends = async (max_tier: string | undefined, model: string, runs = () => 'claude-sonnet-5-6') => {
    const s = await play({ options: max_tier ? { max_tier } : {} })
    const usage = { model: runs() === model ? 'claude-sonnet-5-6' : model, input_tokens: 1, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
    const { context } = await s.agent({ model: 'sonnet' }, { runs, result: { modelsUsed: ['claude-sonnet-5-6', model] }, work: async (id: string) => { await s.step({ agentId: id, model }, { usage }) } })
    return { context, marks: await s.store.get('health') }
  }
  assert.ok(said((await ends(undefined, 'claude-haiku-5-5')).context, 'switched models mid-run (claude-sonnet-5-6 to claude-haiku-5-5)'))
  assert.equal(said((await ends('sonnet', 'claude-opus-5-6', () => 'claude-opus-5-6')).context, 'switched models'), false, 'held to Sonnet at each request')
  const { context, marks } = await ends('sonnet', 'claude-opus-5-6')
  assert.deepEqual([said(context, 'switched models'), marks], [false, undefined], 'stopped as it left Sonnet, which says nothing of the model')
  const stopped = await play({ options: { max_tier: 'sonnet' } })
  const goes = async (id: string) => { for (const model of ['claude-haiku-5-5', 'claude-opus-5-6']) await stopped.step({ agentId: id, model }, { usage: { ...usage, model } }) }
  assert.equal(said((await stopped.agent({ model: 'sonnet' }, { runs: () => 'claude-sonnet-5-6', work: goes })).context, 'switched models'), false, 'one that switched before the router stopped it has the router\'s own words')
})

test('a model the person asks for from a phone or in a typed command counts, until another conversation is resumed', async () => {
  const goes = async (...prompt: [string, object]) => {
    const s = await play(ruled({ 'general-purpose': { model: 'sonnet' } }))
    await s.prompt(...prompt)
    return { s, model: (await s.agent({ model: 'opus' })).sent.model }
  }
  assert.equal((await goes('/fix the parser\nUse opus for this.', { command: { name: 'fix' } })).model, 'opus')
  assert.equal((await goes('use opus for this', { kind: 'sdk' })).model, 'opus', 'and one of `claude -p`')
  const { s, model } = await goes('use opus for this', { kind: 'bridge' })
  assert.equal(model, 'opus')
  await s.prompt('and use haiku for the tests')
  assert.equal((await s.agent({ model: 'opus' })).sent.model, 'opus', 'also once they asked for another one')
  await s.resume('s2')
  assert.equal((await s.agent({ model: 'opus' })).sent.model, 'sonnet')
})

test('what waits to be said also comes beside a workflow\'s answer', async () => {
  const { agent, tool, write, engine } = await play()
  await agent({}, { background: true, work: (id: string) => tool('Bash', { command: './gen.sh' }, { agentId: id, run: async () => { write('repo/out.json', '{}'); engine.changes = [{ path: 'out.json', state: 'untracked' }] } }) })
  assert.deepEqual((await tool('Workflow', { script: 'x' }, { isError: true })).context, [], 'not beside one that failed')
  assert.ok(said((await tool('Workflow', { script: 'x' })).context, '`out.json`'))
  assert.deepEqual((await tool('Workflow', { script: 'x' })).context, [])
})

test('a review leaves unchecked what another agent changed while it ran', async () => {
  const { agent, turn, tool, write, top } = await play()
  write('repo/a.ts', '1')
  assert.ok(said(await turn(async () => {
    await agent({ subagent_type: 'model-router:reviewer' }, { work: async (id: string) => {
      await tool('Read', { file_path: `${top}/repo/a.ts` }, { agentId: id })
      await agent({}, { work: (other: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: other }) })
    } })
  }), 'no check has passed on it since'))
})

test('a review that read nothing is no check', async () => {
  const { agent, turn, tool, write, top } = await play()
  write('repo/a.ts', '1')
  assert.ok(said(await turn(async () => {
    await agent({}, { work: (id: string) => tool('Edit', { file_path: `${top}/repo/a.ts` }, { agentId: id }) })
    await agent({ subagent_type: 'model-router:reviewer' })
  }), 'no check has passed on it since'))
})

test('the ask comes for a notebook, for a project under a link, and while only a monitor runs', async () => {
  const { $, agent, turn, tool, write, top } = await play()
  const edits = (name: string, input: object) => async () => {
    await agent({}, { work: (id: string) => tool(name, input, { agentId: id }) })
  }
  write('repo/a.ipynb', '{}')
  assert.ok(said(await turn(edits('NotebookEdit', { notebook_path: `${top}/repo/a.ipynb` })), 'no check has passed on it since'))
  write('repo/a.ts', '1')
  assert.ok(said(await turn(edits('Edit', { file_path: `${top}/repo/a.ts` }), { stop: { background_tasks: [{ type: 'monitor' }] } }), 'no check has passed on it since'))
  symlinkSync(`${top}/repo`, `${top}/link`)
  $.session.root = async () => `${top}/link`
  $.vcs.detect = async () => ({ vcs: 'git', root: `${top}/link`, mainRoot: `${top}/link` })
  assert.ok(said(await turn(edits('Edit', { file_path: `${top}/link/a.ts` })), 'no check has passed on it since'))
})

test('the agent that a skill runs in, which no spawn tells of, reads the principle, and no agent reads it twice', async () => {
  const { fire, agent, prompt } = await play()
  const begins = (agentId: string, text = 'The text of a skill.') => fire('turn.start', { text, turnId: agentId, agentId })
  const starts = async (agent_id: string, agent_type = 'general-purpose') => (await fire('classic.SubagentStart', { hook_event_name: 'SubagentStart', agent_id, agent_type }, async () => ({ additionalContext: ['x'] }))).additionalContext
  await begins('s1')
  assert.deepEqual([await starts('s1'), await starts('s1')], [['x', PRINCIPLE], ['x']], 'and once, though a message continues it')
  await begins('s2')
  assert.deepEqual(await starts('s2', 'model-router:scout'), ['x'], 'whose file has it')
  let during: unknown
  let beside: unknown
  const { sent } = await agent({ prompt: 'Look.' }, { work: async (id: string) => {
    during = await starts(id)
    await begins('s4')
    beside = await starts('s4')
  } })
  assert.equal(sent.prompt.split(PRINCIPLE).length, 2)
  assert.deepEqual([during, beside], [['x'], ['x', PRINCIPLE]], 'one that a call started has it in its brief, and one of a skill beside it does not')
  await fire('command.run', { command: 'model-router', args: 'off' })
  await prompt('go on')
  await begins('s3')
  assert.deepEqual(await starts('s3'), ['x'], 'with routing off')
  // One that a message continues before this load of the mod saw it, with its first run long over.
  const late = await play()
  const began = (agentId: string) => late.fire('turn.start', { text: 'more', turnId: `${agentId}-2`, agentId })
  await late.fire('agent.spawn', { tool_use_id: 't1', prompt: 'more', description: 'd', subagentType: 'Explore', parentModel: 'claude-opus-5-6', fork: false, background: true, resume: { agentId: 'o1' } }, async () => { await began('o1'); return { agentId: 'o1' } })
  assert.equal(await late.fire('classic.SubagentStart', { hook_event_name: 'SubagentStart', agent_id: 'o1', agent_type: 'Explore' }, async () => ({})).then((done: any) => done.additionalContext), undefined, 'one that goes on')
  // Nor does a teammate at its next task, which it had begun before this load of the mod.
  let after: unknown
  await late.agent({ prompt: 'Look.' }, { work: async (id: string) => {
    await late.reload()
    await began(id)
    after = (await late.fire('classic.SubagentStart', { hook_event_name: 'SubagentStart', agent_id: id, agent_type: 'general-purpose' }, async () => ({}))).additionalContext
  } })
  assert.equal(after, undefined, 'one at work before a reload of the mod')
})

test('an agent whose brief has the principle already reads it once, and the rest of its start note as ever', async () => {
  const { agent } = await play()
  const sentFor = async (subagent_type: string, prompt: string) => (await agent({ subagent_type, prompt })).sent.prompt
  const brief = `Look at a.ts. "${PRINCIPLE}"`
  assert.equal(await sentFor('Explore', brief), brief)
  const told = await sentFor('general-purpose', brief)
  assert.equal(told, (await sentFor('general-purpose', 'Go.')).replace(`Go.\n\n${PRINCIPLE} `, `${brief}\n\n`))
  assert.match(told, /Report what you assumed where the brief left a choice open\.$/)
})

test('what a brief needs is told once, with the first agent or workflow, and again after a compaction', async () => {
  const s = await play()
  const told = async () => (await s.agent({})).context.filter((line: string) => line === BRIEFS).length
  assert.deepEqual([await told(), await told()], [1, 0])
  await s.fire('session.compact', { trigger: 'manual', messages: [] }, async () => ({ messages: [] }))
  assert.deepEqual([await told(), await told()], [1, 0])
  await s.clear()
  assert.deepEqual([await told(), await told()], [1, 0], 'and in the conversation after a /clear')
  const flow = await play()
  const runs = async () => (await flow.tool('Workflow', { script: 'x' })).context?.filter((line: string) => line === BRIEFS).length ?? 0
  assert.deepEqual([await runs(), await runs()], [1, 0], 'with a workflow too')
  const inside = await play()
  let own: unknown
  await inside.agent({}, { work: async (id: string) => { own = (await inside.tool('Workflow', { script: 'x' }, { agentId: id })).context } })
  assert.deepEqual(own ?? [], [], 'an agent whose own workflow answered')
})

test('no file is laid to an agent\'s command that only read', async () => {
  const { agent, tool, write, engine } = await play()
  const { context } = await agent({}, { work: (id: string) => tool('Bash', { command: 'ls' }, { agentId: id, isReadOnly: true, run: async () => { write('repo/a.ts', '1'); engine.changes = [{ path: 'a.ts', state: 'modified' }] } }) })
  assert.deepEqual(context, [BRIEFS])
})

/** What the pane shows once all that is drawn after a hook is. */
const drawn = async ({ state, rest }: Awaited<ReturnType<typeof play>>): Promise<any> => { await rest(); return state.get('model-router.board') }

test('an agent at work through two clears and a reload shows what its whole run cost, as the usage does, at work and once it ended', async () => {
  const s = await play({ isInteractive: true })
  const cost = async () => { const { agents: [row] } = await drawn(s); return [row.status, row.usd.toFixed(3)] }
  await s.step({})
  const shown: unknown[] = []
  await s.agent({ model: 'opus' }, { background: true, work: async (id: string) => {
    const row = s.engine.agents.find(one => one.id === id)!
    for (const usd of [0.004, 0.002]) {
      await s.rest()
      // Spent since the pane last read it.
      Object.assign(row, { usage: [{ model: 'opus', input_tokens: 40, output_tokens: 2, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }], cost: { usd } })
      await s.clear()
      shown.push(await cost())
    }
    await s.reload()
    shown.push(await cost())
  } })
  assert.deepEqual([...shown, await cost()], [['running', '0.004'], ['running', '0.006'], ['running', '0.006'], ['completed', '0.016']])
  assert.equal((await s.day()).agents['general-purpose'].usd.toFixed(3), '0.016')
})

test('an app that draws the session from its start, or joins it later, is drawn to', async () => {
  const app = await play({ begin: false })
  app.$.session.surfaces = async () => ['desktop']
  await app.fire('session.start', { cwd: '/', surface: null, isInteractive: false })
  assert.ok(await drawn(app))
  for (const isInteractive of [false, true]) {
    const s = await play({ isInteractive })
    assert.equal(!!await drawn(s), isInteractive)
    s.state.held.delete('model-router.board')
    let opened = 0
    s.$.ui.open = async () => { opened++; return { isPlaced: true } }
    for (const surface of ['desktop', 'mobile']) await s.fire('session.attach', { surface })
    assert.ok(await drawn(s), `interactive before: ${isInteractive}`)
    assert.equal(opened, isInteractive ? 0 : 1, 'the pane opens with the first that a person sees the session in')
  }
})

test('an app that joins after an agent ended is shown what its run came to, also of a fork the person started', async () => {
  const s = await play()
  const { id } = await s.agent({ model: 'haiku' })
  await s.agent({ subagent_type: 'fork', description: 'try it' }, { kind: { spawn: { tool_use_id: '' } } })
  await s.fire('session.attach', { surface: 'desktop' })
  const [row, fork] = (await drawn(s)).agents
  assert.deepEqual([fork.name, fork.status, typeof fork.ms, fork.usd], ['try it', 'completed', 'number', 0.01])
  const route = ((await s.state.get('model-router.routes')) as any).routes[row.call]
  assert.deepEqual([row.id, row.status, typeof row.ms, row.usd, route.ran, typeof route.ms, route.usd], [id, 'completed', 'number', 0.01, 'haiku', 'number', 0.01])
})

test('a failure in the view loses nothing of what a redo climbs from', async () => {
  const [{ $ }, live, e] = [await play(), begin({}), { tool_use_id: 't', prompt: 'p', description: 'write it', subagentType: 'general-purpose', model: 'sonnet', parentModel: 'claude-opus-5-6', background: true, fork: false, provider: { plugin: 'engine' } }]
  const broken = new Proxy({}, { get: () => { throw new Error('no view') } }) as any
  const next = Object.assign(async () => ({ agentId: 'a1', model: 'claude-sonnet-5-6' }), { trace: [] })
  await assert.rejects(spawn($, live, broken, e as any, next as any), /no view/)
  assert.equal(live.book.runs.out.a1?.model, 'sonnet')
  await assert.rejects(runEnded($, live, broken, { agentId: 'a1', turnId: 'a1', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false } as any), /no view/)
  assert.deepEqual([Object.keys(live.book.runs.out), Object.values(live.book.runs.done).map(({ model }) => model)], [[], ['sonnet']])
})

test('the agent of a skill, which no call starts, names the limit that holds it too, also after a reload', async () => {
  const says = async (options: Record<string, string>): Promise<unknown[]> => {
    const s = await play({ isInteractive: true, options, model: 'claude-opus-5-6' })
    s.engine.agents.push({ id: 'a1', type: 'general-purpose', description: '/deep', label: '/deep', model: 'claude-opus-5-6', status: 'running', taskStatus: 'running', kind: 'local_agent', startTime: 1, tokenCount: 0, cost: { usd: 0 } })
    await s.fire('turn.start', { text: 'Look deeply.', turnId: 'a1', agentId: 'a1' })
    const why = async (): Promise<unknown> => {
      await s.step({ agentId: 'a1', model: 'claude-opus-5-6' })
      await s.rest()
      const { call } = (await drawn(s)).agents.find(({ id }: any) => id === 'a1')
      const route = call && ((await s.state.get('model-router.routes')) as any).routes[call]
      return route && [textOf(callParts(route, 'app')).replace(/ · medium effort.*/, ''), route.reason]
    }
    const first = await why()
    await s.reload(options)
    return [first, await why()]
  }
  const held = ['Sonnet · from Opus: your limit is Sonnet', 'no Agent call started it, and max_tier, sonnet, holds each of its requests']
  assert.deepEqual(await says({ max_tier: 'sonnet' }), [held, held])
  assert.deepEqual(await says({ max_tier: 'opus' }), [undefined, undefined])
})

test('a fork names the limit that holds it, and the model it comes from, by what modelOverrides runs its conversation on', async () => {
  const says = async (options: Record<string, string>, model: string, runs: string, whose: 'user' | 'project' = 'user'): Promise<unknown[]> => {
    const given = { modelOverrides: { [model]: runs } }
    const s = await play({ isInteractive: true, options, model, settings: { [whose]: given }, ...(whose === 'project' ? { files: { 'repo/.claude/settings.json': given } } : {}) })
    await s.agent({ subagent_type: 'fork' })
    await s.rest()
    const [route] = Object.values((await s.state.get('model-router.routes') as any).routes) as any[]
    return [textOf(callParts(route, 'app')).replace(/ · medium effort.*/, ''), route.reason.replace(/^.*, and /, '')]
  }
  const [each, both] = ['holds each of its requests', { max_tier: 'opus', min_tier: 'sonnet' }]
  for (const options of [{ max_tier: 'opus' }, both] as Record<string, string>[]) assert.deepEqual(await says(options, 'claude-sonnet-5-6', 'claude-fable-5-2'), ['Opus · from Fable: your limit is Opus', `max_tier, opus, ${each}`])
  assert.deepEqual(await says(both, 'claude-opus-5-6', 'claude-haiku-5-5'), ['Sonnet · from Haiku: your minimum is Sonnet', `min_tier, sonnet, ${each}`])
  // Nobody can tell which model that name stands for.
  assert.deepEqual(await says({ max_tier: 'sonnet' }, 'claude-sonnet-5-6', 'team-x', 'project'), ['Haiku · from Sonnet: your limit is Sonnet', `max_tier, sonnet, ${each}`])
})

test('a fork that a limit moves says so under its call and in the pane, and one that none moves runs on the model of its conversation', async () => {
  const says = async (options: Record<string, string>, model?: string, env: Record<string, string> = {}, parentModel = model): Promise<unknown[]> => {
    const s = await play({ isInteractive: true, options, env, ...(model ? { model } : {}) })
    const { id } = await s.agent({ subagent_type: 'fork', description: 'go on' }, parentModel ? { kind: { parentModel } } : {})
    const { agents: [agent] } = await drawn(s)
    const view = await s.state.get('model-router.routes') as any
    assert.deepEqual([agent.id, agent.name], [id, 'go on'])
    const line = textOf(callParts(view.routes[agent.call], 'app'))
    return [line.replace(/ · \S+s · .*/, ''), textOf(runParts(agent, { view, manner: 'app' } as any)), view.routes[agent.call].reason]
  }
  const [mine, each] = ["a fork runs on its conversation's model", 'holds each of its requests']
  assert.deepEqual(await says({ max_tier: 'haiku' }), [...Array(2).fill('Haiku · from Opus: your limit is Haiku · medium effort'), `${mine}, and max_tier, haiku, ${each}`])
  assert.deepEqual(await says({ min_tier: 'opus' }, 'claude-sonnet-5-6'), [...Array(2).fill('Opus · from Sonnet: your minimum is Opus · medium effort'), `${mine}, and min_tier, opus, ${each}`])
  assert.deepEqual(await says({ max_tier: 'opus' }), [...Array(2).fill("Opus 5.6 · its conversation's model · medium effort"), mine])
  // Nothing tells which model the conversation's is, and no max_tier is set.
  const odd = await play({ isInteractive: true, options: { min_tier: 'sonnet' }, model: 'acme-x', settings: { project: { modelOverrides: { 'claude-opus-5-6': 'acme-x' } } }, files: { 'repo/.claude/settings.json': { modelOverrides: { 'claude-opus-5-6': 'acme-x' } } } })
  await odd.agent({ subagent_type: 'fork' })
  await odd.rest()
  const [route] = Object.values((await odd.state.get('model-router.routes') as any).routes) as any[]
  assert.deepEqual([route.why, route.reason], ['your minimum is Sonnet', `${mine}, and min_tier, sonnet, ${each}`])
  // A setting alone tells which model the conversation's is.
  const raised = [...Array(2).fill('Sonnet · from Haiku: your minimum is Sonnet · medium effort'), `${mine}, and min_tier, sonnet, ${each}`]
  for (const options of [{}, { max_tier: 'opus' }] as Record<string, string>[]) {
    assert.deepEqual(await says({ min_tier: 'sonnet', ...options }, 'my-deploy-1', { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'my-deploy-1' }), raised)
    assert.deepEqual(await says({ min_tier: 'sonnet', session_family: 'haiku', ...options }, 'my-deploy-1'), raised)
    assert.deepEqual(await says({ min_tier: 'sonnet', session_family: 'haiku', ...options }, 'my-deploy-1[1m]', {}, 'my-deploy-1'), raised)
  }
  const off = await play({ isInteractive: true, options: { max_tier: 'haiku', routing_mode: 'off' } })
  await off.agent({ subagent_type: 'fork' })
  await off.rest()
  assert.deepEqual((await off.state.get('model-router.routes') as any).routes, {})
})

/** What the pane and the line under the call show of an agent's effort. */
const efforts = async (s: Awaited<ReturnType<typeof play>>): Promise<unknown[]> => {
  const { agents: [row] } = await drawn(s)
  return [row.effort, (await s.state.get('model-router.routes') as any).routes[row.call].effort]
}

test('the line under a call has the effort while its agent still runs, and the one its next run goes out at as soon as that begins', async () => {
  // Claude Code sends each request of a run at the effort of its first. An older model, such as Opus 4.8, takes the one each asks for.
  for (const [model, later] of [['claude-opus-5-6', 'high'], ['claude-opus-4-8', 'low']] as const) {
    const s = await play({ isInteractive: true, model, effort: 'high' })
    const seen: unknown[][] = []
    const look = async (): Promise<void> => { seen.push(await efforts(s)) }
    await s.agent({}, { background: true, work: async (agentId: string) => {
      await look()
      s.engine.effort = 'low'
      await s.fire('command.run', { command: 'effort', args: 'low' })
      await s.step({ agentId, effort: 'low' }, {}, { waits: look })
      await look()
      await s.step({ agentId, effort: 'low' })
      await look()
      await s.fire('turn.complete', { agentId, turnId: agentId, reason: 'answer', answer: 'waits', durationMs: 1, isAborted: false })
      await s.resumes({ id: agentId }, 'low')
      await look()
    } })
    assert.deepEqual(seen, ['high', 'high', later, later, 'low'].map(effort => [effort, effort]), model)
  }
})

test('what the options or /model-router off change shows once an agent\'s next run goes out at it, and a skill the agent runs at once', async () => {
  const seen = async (change: (s: Awaited<ReturnType<typeof inTurn>>, id: string) => unknown, effort = 'xhigh'): Promise<unknown[]> => {
    const s = await inTurn({ isInteractive: true })
    const out: unknown[] = []
    await s.agent({}, { work: async (agentId: string) => {
      await change(s, agentId)
      const { sent } = await s.step({ agentId, effort })
      out.push(sent!.effort, ...await efforts(s))
    } })
    return out
  }
  assert.deepEqual(await seen(s => s.fire('command.run', { command: 'model-router', args: 'off' })), ['high', 'high', 'high'])
  assert.deepEqual(await seen(async s => {
    await s.reload({ agent_effort: 'medium' })
  }), ['high', 'high', 'high'], 'the mod loads anew and has seen no request of the run')
  assert.deepEqual(await seen((s, agentId) => s.tool('Skill', { skill: 'deep' }, { agentId, run: () => s.loads('deep', { effort: 'max' }) }), 'max'), ['max', 'max', 'max'])
})

test('a request that a limit moves shows the effort Claude Code sends it at once the reply begins, and none before that', async () => {
  const s = await play({ isInteractive: true, model: 'claude-opus-5-6', effort: 'high', options: { max_tier: 'sonnet' } })
  s.engine.efforts = { sonnet: 'medium' }
  const seen: unknown[][] = []
  const look = async (): Promise<void> => { seen.push(await efforts(s)) }
  await s.agent({ subagent_type: 'fork' }, { waits: look, work: async (agentId: string) => {
    await look()
    const next = (how: object = {}): Promise<unknown> => s.step({ agentId, model: 'claude-opus-5-6', effort: 'high', ...how }, {}, { waits: look })
    await next() // a later one of the run goes out at the same
    s.engine.efforts = { sonnet: 'high' }
    await s.fire('command.run', { command: 'effort', args: 'high' })
    await next()
    await s.fire('turn.start', { text: 'more', turnId: 'x', agentId })
    await next()
    await look()
    await s.fire('turn.start', { text: 'more', turnId: 'y', agentId })
    await next() // one like the last goes out at the same
  } })
  const [none, medium, high] = [[undefined, undefined], ['medium', 'medium'], ['high', 'high']]
  assert.deepEqual(seen, [none, medium, medium, medium, none, high, high])
  assert.deepEqual(await efforts(s), high)
  // Claude Code lists no workflow's agent, so nothing ever tells.
  await s.agent({ subagent_type: 'workflow-subagent' }, { workflow: true, runs: () => 'claude-opus-5-6' })
  const { model, effort, status } = (await drawn(s)).agents.at(-1)
  assert.deepEqual([model, effort, status], ['sonnet', undefined, 'completed'])
})

test('the line under a call names the model its agent runs on as soon as a request goes to another one', async () => {
  const s = await play({ isInteractive: true })
  const route = async (): Promise<any> => { await s.rest(); return Object.values((await s.state.get('model-router.routes') as any).routes)[0] }
  const seen: any[] = []
  await s.agent({ model: 'opus' }, { runs: () => 'claude-opus-5-6', work: async (agentId: string) => {
    seen.push(await route())
    await s.step({ agentId, model: 'claude-fable-5-2' })
    seen.push(await route())
    // Claude Code falls back while the request is under way, and the next one goes to the model it fell back to.
    await s.step({ agentId, model: 'claude-opus-5-6' }, { usage: { model: 'claude-sonnet-5-6', input_tokens: 10, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 } })
    seen.push(await route())
    // A setting that changes loads the mod anew, and an alias tells no more than the version that is known.
    await s.reload()
    await s.rest()
    const answered = { input_tokens: 10, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
    await s.step({ agentId, model: 'haiku' }, { usage: { model: 'claude-haiku-5-5', ...answered } })
    await s.step({ agentId, model: 'haiku' }, { usage: answered })
    seen.push(await route())
    await s.step({ agentId, model: 'haiku' }, { usage: answered })
    seen.push(await route())
  } })
  const HAIKU = 'Haiku 5.5 · from Opus: moved after the call · medium effort'
  assert.deepEqual(seen.map(one => textOf(callParts(one, 'app'))), ['Opus 5.6 · Claude picked it · medium effort', 'Fable 5.2 · from Opus: moved after the call · medium effort',
    'Sonnet 5.6 · from Opus: moved after the call · medium effort', HAIKU, HAIKU])
  // An alias that a variable of the person's runs on another family moves nothing after the call.
  const pinned = await play({ isInteractive: true, env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-sonnet-5-6' } })
  await pinned.agent({ subagent_type: 'Explore' }, { runs: () => 'claude-sonnet-5-6', work: (agentId: string) => pinned.step({ agentId, model: 'claude-sonnet-5-6' }) })
  await pinned.rest()
  assert.match(textOf(callParts(Object.values((await pinned.state.get('model-router.routes') as any).routes)[0] as any, 'app')), /^Sonnet 5\.6 · from Opus: it only finds and reads · /)
  // An override of an old version leaves the alias where it was, so the line is that of any other Explore.
  const old = await play({ isInteractive: true, settings: { user: { modelOverrides: { 'claude-haiku-4-5-20251001': 'claude-sonnet-5-6' } } } })
  await old.agent({ subagent_type: 'Explore' }, { runs: () => 'claude-haiku-5-5', work: (agentId: string) => old.step({ agentId, model: 'claude-haiku-5-5' }) })
  await old.rest()
  assert.match(textOf(callParts(Object.values((await old.state.get('model-router.routes') as any).routes)[0] as any, 'app')), /^Haiku 5\.5 · from Opus: it only finds and reads · /)
})

test('the pane shows what a run came to, one that a message wakes at work again, and none of them after a clear', async () => {
  breaks(/timed out/)
  const s = await play({ isInteractive: true })
  const { id } = await s.agent({ model: 'haiku' })
  const [row] = (await drawn(s)).agents
  assert.deepEqual([row.status, row.usd], ['completed', 0.01])
  s.engine.agents = [{ id, type: 'general-purpose', status: 'running', taskStatus: 'running', startTime: 1, description: 'a task' }]
  await s.fire('turn.start', { text: 'more', turnId: id, agentId: id })
  assert.equal((await drawn(s)).agents[0].status, 'running')
  s.engine.agents = []
  await s.clear()
  assert.deepEqual((await drawn(s)).agents, [])
  // One that Claude Code lists as over is cleared before the mod hears its end.
  await s.agent({ model: 'haiku' }, { background: true, work: async (id: string) => {
    Object.assign(s.engine.agents.find(one => one.id === id)!, { status: 'completed', taskStatus: 'completed' })
    await s.fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch' })
    assert.equal((await drawn(s)).agents[0].status, 'completed')
    await s.clear()
  } })
  assert.deepEqual((await drawn(s)).agents, [])
  // Another mod's hook that takes longer than Claude Code waits as a conversation ends.
  await s.agent({ model: 'haiku' })
  await s.clear(async () => { throw new Error('timed out') })
  await s.turn()
  assert.deepEqual((await drawn(s)).agents, [])
})

/** Whether each pane of the session is on the screen. */
const up = (s: Awaited<ReturnType<typeof play>>): boolean[] => s.engine.panes.map(({ isPlaced }) => isPlaced)

/** The pane's button of that name, as it is drawn now. */
async function buttonOf(s: Awaited<ReturnType<typeof play>>, key: string, surface = 'terminal', bodyRows = 40): Promise<any> {
  const buttons = (node: any): any[] => (Array.isArray(node) ? node.flatMap(buttons) : node?.props ? [...(node.type === 'Button' ? [node.props] : []), ...buttons(node.props.children)] : [])
  s.$.ui.resolve = () => Object.fromEntries(['Box', 'Text', 'Button', 'Client', 'Svg'].map(type => [type, (props: object) => ({ type, props })]))
  const pane = await s.fire('ui.render', { component: 'Pane', requestId: 'model-router', surface, props: { placement: 'dock', bodyColumns: 80, scroll: { offset: 0, bodyRows }, view: {} } })
  return buttons(pane).find(button => button.key.replace(/^(route|hour)-.*/, '$1') === key)
}
const pressClose = async (s: Awaited<ReturnType<typeof play>>): Promise<void> => (await buttonOf(s, 'close')).onPress()

/** A session with the pane drawn, where Sonnet rests after failed calls, and a press on one of the pane's buttons. */
async function pressed(options: Record<string, string> = {}) {
  const s = await play({ isInteractive: true, options })
  s.engine.hasRoom = true
  await s.store.set('health', { [USUAL]: { sonnet: { fails: 2, until: Date.now() + 3_600_000, why: 'not_found_error' } } })
  await s.fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch' })
  await drawn(s)
  await s.$.ui.open({ id: 'model-router' })
  const press = async (key: string): Promise<any> => {
    const button = await buttonOf(s, key)
    await button.onPress()
    return button
  }
  return { s, press }
}

test('a press on an hour brings its agents into view, in the desktop app too, which first has to be moved to the end', async () => {
  const s = await play({ isInteractive: true })
  for (let count = 0; count < 14; count++) await s.agent({ model: 'haiku' })
  await drawn(s)
  const moves: unknown[] = []
  s.$.ui.scroll = async ({ to }: { to: unknown }) => { moves.push(to === 'end' ? to : 'the hour') }
  for (const [surface, taken] of [['terminal', ['the hour']], ['vscode', ['the hour']], ['desktop', ['end', 'the hour', 'the hour']]] as const) {
    const press = async (): Promise<void> => (await buttonOf(s, 'hour', surface, 16)).onPress()
    await press()
    await new Promise(done => setTimeout(done, 500))
    assert.deepEqual(moves.splice(0), taken, surface)
    await press()
  }
})

test('a button of the pane says so where it changed nothing or where something changes only later, and else the pane shows what it did', async () => {
  const { s, press } = await pressed({ max_tier: 'opus' })
  const [{ set }, { store }] = [s.$.state, s.$]
  s.$.state.set = async () => { throw new Error('over 100,000 characters') }
  await press('route')
  assert.equal((await drawn(s)).routing, true)
  assert.deepEqual(s.seen.toasts.splice(0), ["Routing is still on, since Claude Code couldn't save the switch. Try again, or set routing_mode to off in /config."])
  s.$.config.list = async () => [] // as on a phone
  await press('route')
  assert.deepEqual(s.seen.toasts.splice(0), ["Routing is still on, since Claude Code couldn't save the switch. Try again, or run claude in a terminal and set routing_mode to off in /config there."], 'a toast draws no Markdown')
  s.$.state.set = set
  s.$.store = { ...store, set: async () => ({ isSet: false, version: 1 }) }
  await press('retry')
  assert.deepEqual(s.seen.toasts.splice(0), ["What earlier runs showed could not be cleared, since Claude Code didn't save the change. Try again."])
  s.$.store = { ...store, get: async () => { throw new Error('no') } }
  await press('retry')
  assert.deepEqual(s.seen.toasts.splice(0), ["Nothing is cleared, since the record of earlier runs can't be read."])
  s.$.store = store
  const value = { hooks: { Stop: [{ hooks: [{ type: 'agent', prompt: 'p', model: 'claude-fable-5-2' }] }] } }
  await s.fire('settings.read', { layers: [{ source: 'user', settings: value }] }, async () => ({ value }))
  await press('route')
  // About three lines of a toast are drawn, and the pane itself shows that the routing is off.
  assert.deepEqual(s.seen.toasts.splice(0), ["A hook's model stays held until a settings file changes or Claude Code restarts."])
})

test('the pane\'s buttons turn the routing off and on, let a model that rests be tried again, and close the pane', async () => {
  const { s, press } = await pressed()
  const off = await press('route')
  assert.equal((await drawn(s)).routing, false)
  await off.onPress() // a second press on a button not drawn anew yet
  assert.equal((await drawn(s)).routing, false)
  await press('route')
  assert.equal((await drawn(s)).routing, true)
  assert.deepEqual(s.seen.focused.splice(0), ['route-auto', 'route-auto', 'route-off'], 'the focus stays on the button, whatever is drawn in front of it')
  await press('retry')
  assert.deepEqual(await s.store.get('health'), {})
  assert.deepEqual(up(s), [true])
  await press('close')
  assert.deepEqual(up(s), [])
  assert.deepEqual(s.seen.toasts, ['Your next prompt chooses the model of this conversation again.'], 'the pane shows all else')
})

test('each session with a person at the prompt opens the pane, whatever an earlier one did with it', async () => {
  const s = await play({ isInteractive: true, begin: false })
  s.engine.hasRoom = true
  await s.store.set('view-closed', true)
  await s.starts()
  await s.rest()
  assert.deepEqual(up(s), [true])
  assert.deepEqual((await s.store.keys()).filter((key: string) => key.startsWith('view')), [], 'what 0.3.3 kept is gone')
  await s.closes('model-router')
  await s.rest()
  assert.deepEqual((await s.store.keys()).filter((key: string) => key.startsWith('view')), [], 'and a close is kept for no other session')
  const printed = await play()
  await printed.rest()
  assert.deepEqual(up(printed), [], 'nobody sees a pane in claude -p')
})

test('a pane that the person closed stays closed in that window: over a reload of the mod, a clear and a resume, until they open it', async () => {
  const s = await play({ isInteractive: true })
  s.engine.hasRoom = true
  const after = async (what: () => Promise<unknown>): Promise<boolean[]> => { await what(); await s.rest(); return up(s) }
  const view = (): Promise<unknown> => s.fire('command.run', { command: 'model-router', args: 'view' })
  assert.deepEqual(await after(view), [true])
  for (const [by, close] of Object.entries({ hand: () => s.closes('model-router'), command: view, button: () => pressClose(s) })) {
    assert.deepEqual(await after(close), [], by)
    assert.deepEqual(await after(() => s.reload()), [], `${by}: reload`)
    assert.deepEqual(await after(() => s.clear()), [], `${by}: clear`)
    assert.deepEqual(await after(() => s.reload()), [], `${by}: a reload after a clear`)
    assert.deepEqual(await after(view), [true], `${by}: opened again`)
    assert.deepEqual(await after(() => s.clear()), [true], `${by}: a clear leaves an open one`)
    s.engine.panes = []
    assert.deepEqual(await after(() => s.reload()), [true], `${by}: and one that went with the mod comes back with it`)
  }
})

test('a pane of another mod, or one that went with the mod, counts as no close', async () => {
  for (const [id, kind] of [['model-router', 'unload'], ['another', 'person']] as const) {
    const s = await play({ isInteractive: true })
    s.engine.hasRoom = true
    await s.fire('ui.close', { id, origin: { kind } })
    await s.rest()
    await s.reload()
    await s.rest()
    assert.deepEqual(up(s), [true], `${id} ${kind}`)
  }
})

/** The band above the prompt as the mod answers it: the engine's own, or the words and the button of the line. */
async function band(s: Awaited<ReturnType<typeof play>>, props: object = {}): Promise<{ words: string; open: () => Promise<void> } | 'nothing'> {
  s.$.ui.resolve = () => Object.fromEntries(['Box', 'Text', 'Button'].map(type => [type, (of: object) => ({ type, props: of })]))
  const own = { type: 'engine', ref: 1 }
  const drawn = await s.fire('ui.render', { component: 'AbovePrompt', plugin: 'model-router', surface: 'terminal', viewport: { columns: 100, rows: 30, isFullscreen: true },
    props: { hasSurvey: false, isCollapsed: false, isWorking: false, maxRows: 10, bodyColumns: 95, scroll: { offset: 0, bodyRows: 9 }, view: {}, ...props } }, async () => own)
  if (drawn === own) return 'nothing'
  const all = (node: any): any[] => (Array.isArray(node) ? node.flatMap(all) : node?.props ? [node, ...all(node.props.children)] : [node])
  const button = all(drawn).find(node => node?.type === 'Button').props
  return { words: [...all(drawn).filter(node => typeof node === 'string'), `[${button.label}]`].join(''), open: () => button.onPress() }
}
const LINE = '▁▃▅▇ Model Router[open the pane]'
const wordsIn = async (s: Awaited<ReturnType<typeof play>>, props?: object): Promise<string> => {
  await s.rest()
  const drawn = await band(s, props)
  return drawn === 'nothing' ? drawn : drawn.words
}

test('while the pane is off the screen a line above the prompt opens it, and the line goes as the pane comes', async () => {
  const s = await play({ isInteractive: true, begin: false })
  assert.equal(await wordsIn(s), 'nothing', 'before the pane had its turn, the line would only flash')
  const view = (): Promise<unknown> => s.fire('command.run', { command: 'model-router', args: 'view' })
  const anew = async (what: () => Promise<unknown>): Promise<string> => {
    s.seen.stale.length = 0
    await what()
    await s.rest()
    assert.ok(s.seen.stale.includes('ui.render'), 'the band is asked again')
    return wordsIn(s)
  }
  assert.equal(await anew(() => s.starts()), LINE, 'the pane waits for a wider terminal')
  s.engine.hasRoom = true // Claude Code places one that the person asks for at any width
  const press = async (): Promise<void> => { const line = await band(s); assert.ok(line !== 'nothing'); await line.open() }
  assert.equal(await anew(press), 'nothing')
  assert.deepEqual(up(s), [true])
  for (const close of [() => s.closes('model-router'), () => pressClose(s), view]) {
    assert.equal(await anew(close), LINE)
    assert.equal(await anew(press), 'nothing')
  }
  await s.closes('model-router')
  assert.equal(await anew(view), 'nothing')
  assert.equal(await wordsIn(s), await wordsIn(s, { hasSurvey: true }))
  await s.closes('model-router')
  assert.equal(await wordsIn(s, { hasSurvey: true }), 'nothing', 'a survey has the band to itself')
  await s.reload()
  assert.equal(await wordsIn(s), LINE)
})

test('where Claude Code tells of no pane the line stays, and the debug log says why', async () => {
  breaks(/no panes/)
  const s = await play({ isInteractive: true })
  assert.equal(await wordsIn(s), LINE)
  const { panes } = s.$.ui
  const drawn = buttonOf(s, 'close')
  s.$.ui.panes = async () => { throw new Error('no panes') }
  await drawn
  await s.rest()
  s.$.ui.panes = panes
  assert.equal(await wordsIn(s), LINE)
})

test('the line goes where a wider terminal lets the waiting pane in, and else nothing asks for a new drawing', async () => {
  const s = await play({ isInteractive: true })
  assert.equal(await wordsIn(s), LINE)
  s.seen.stale.length = 0
  await s.turn()
  await s.agent({ model: 'haiku' })
  await s.rest()
  assert.ok(!s.seen.stale.includes('ui.render'))
  await buttonOf(s, 'close')
  await s.rest()
  assert.ok(!s.seen.stale.includes('ui.render'), 'nor does a pane that is drawn while Claude Code has it off the screen, or the two would go round for ever')
  s.engine.panes[0]!.isPlaced = true
  for (const times of [1, 1]) {
    await buttonOf(s, 'close')
    await s.rest()
    assert.equal(s.seen.stale.filter(event => event === 'ui.render').length, times, 'once for each line')
    assert.equal(await wordsIn(s), 'nothing')
  }
})

test('no line stands in claude -p, and a failure leaves the band as it was', async () => {
  breaks(/: no$/)
  breaks(/: Error: no$/)
  assert.equal(await wordsIn(await play()), 'nothing')
  const s = await play({ isInteractive: true })
  s.$.ui.panes = async () => { throw new Error('no') }
  assert.equal(await wordsIn(s), 'nothing')
  const stuck = await play({ isInteractive: true })
  stuck.$.ui.open = async () => { throw new Error('no panes here') }
  await stuck.rest()
  const line = await band(stuck)
  assert.ok(line !== 'nothing')
  await line.open()
  assert.deepEqual(stuck.seen.toasts, ["The pane can't open here."])
})

test('a screen reader reads one sentence in place of the line, once in a session, and none where the command said it', async () => {
  const s = await play({ isInteractive: true, begin: false })
  s.$.session.info = async () => ({ transcriptPath: '', platform: 'macos', isScreenReader: true })
  const told = async (): Promise<string[]> => { assert.equal(await wordsIn(s), 'nothing'); return s.seen.logs.filter(line => line.includes('/model-router view')) }
  const once = ['The pane is closed. /model-router view opens it.']
  s.engine.hasRoom = true
  await s.starts()
  assert.deepEqual(await told(), [], 'the pane is there')
  for (const _ of ['closed', 'opened', 'closed']) await s.fire('command.run', { command: 'model-router', args: 'view' })
  assert.deepEqual(await told(), [])
  for (const _ of [1, 2]) {
    await s.$.ui.open({ id: 'model-router' })
    await s.closes('model-router')
    assert.deepEqual(await told(), once)
    await s.$.ui.open({ id: 'model-router' })
    await pressClose(s)
    assert.deepEqual(await told(), once)
  }
})

test('the usage counts each turn of a workflow\'s agent in full, a spend limit as no plan, and drops days past 180', async () => {
  const s = await play({ begin: false })
  await s.store.set('usage:2000-01-01', {})
  s.$.session.usage = async () => ({ rateLimits: [{ kind: 'spend' }] })
  await s.fire('session.start', { cwd: '/', surface: null, isInteractive: false })
  await s.agent({ model: 'haiku' })
  const { id } = await s.agent({ model: 'haiku' }, { workflow: true })
  const usage = { model: 'haiku', input_tokens: 100, output_tokens: 10, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
  await s.fire('turn.start', { text: 'x', turnId: id, agentId: id })
  await s.fire('turn.complete', { agentId: id, turnId: id, reason: 'answer', answer: 'x', durationMs: 1, isAborted: false, usage })
  await s.book()
  const { tokens, plan } = await s.day()
  assert.deepEqual([tokens, !!plan, await s.store.get('usage:2000-01-01')], [{ haiku: 330 }, false, undefined])
  s.$.session.usage = async () => ({ rateLimits: [{ kind: 'spend' }, { kind: 'seven_day' }] })
  await s.agent({ model: 'haiku' })
  await s.book()
  assert.equal((await s.day()).plan, true, 'a window of a plan')
})

test('an agent that waits to start is not dropped', async () => {
  const { engine, turn, book, state } = await play()
  await state.set('model-router.book', { runs: { out: { a1: { task: 'x', level: 'standard', model: 'sonnet', effort: 'medium' } }, done: {} } })
  engine.agents = [{ id: 'a1', taskStatus: 'pending' }]
  await turn()
  assert.deepEqual(Object.keys((await book()).runs.out), ['a1'])
})

test('routing turned off and on again follows /config once more', async () => {
  const { fire, book, reload, agent } = await play({ options: { max_tier: 'haiku' } })
  for (const args of ['off', 'on']) await fire('command.run', { command: 'model-router', args })
  assert.equal((await book()).switched, null)
  await reload({ max_tier: 'haiku', routing_mode: 'off' })
  assert.equal((await agent({ model: 'opus' })).sent.model, 'opus')
})
