// What a run of an agent leaves is filed with that run, also where its end or its report is heard once the next one began.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { moment } from './host.ts'
import { play } from './play.ts'

const [OPUS, SONNET] = ['claude-opus-5-6', 'claude-sonnet-5-6']
type Session = Awaited<ReturnType<typeof play>>
type Run = { asks?: [model: string, effort: string][]; moved?: (e: Record<string, any>) => Record<string, any>; reads?: boolean; reason?: 'answer' | 'error'; usage?: object }

/** An agent whose own work in the background wakes it, so that no report tells of a run's end, but where `reports` is called. */
async function agent(s: Session, subagentType = 'general-purpose') {
  const [id, row] = ['woken', { id: 'woken', status: 'running', taskStatus: 'running', type: subagentType, startTime: 1 } as Record<string, any>]
  let count = 0
  const begins = async (): Promise<void> => {
    const isFirst = !count++
    await s.fire('agent.spawn', { tool_use_id: isFirst ? 'toolu_a' : '', prompt: 'do it', description: 'task', subagentType, parentModel: OPUS, fork: false, background: true, provider: { plugin: 'engine' }, ...(isFirst ? {} : { resume: { agentId: id } }) }, async () => {
      if (isFirst) s.engine.agents.push(row)
      await s.fire('turn.start', { text: 'do it', turnId: `${id}-${count}`, agentId: id })
      return { agentId: id, model: OPUS }
    })
  }
  const works = async ({ asks = [], moved, reads }: Run): Promise<void> => {
    for (const [model, effort] of asks) await s.step({ agentId: id, turnId: `${id}-${count}`, model, effort }, {}, { moved })
    if (reads) await s.tool('Read', { file_path: `${s.top}/repo/b.ts` }, { agentId: id })
  }
  const ends = (run: number, { reason = 'answer', usage }: Run = {}): Promise<unknown> =>
    s.fire('turn.complete', { agentId: id, turnId: `${id}-${run}`, reason, answer: reason === 'answer' ? 'done' : '', durationMs: 1, isAborted: false, ...(usage ? { usage } : {}) })
  const reports = (): Promise<unknown> => s.fire('agent.report', { agentId: id, subagentType, status: 'completed', text: 'done' }, async e => ({ text: e.text }))
  return { row, begins, works, ends, reports }
}
type Agent = Awaited<ReturnType<typeof agent>>

/** The ways in which the end of the first run and the start of the next can come. Each leaves the agent at work in its last run. */
const ORDERS: Record<string, (its: Agent, over: () => Promise<unknown>, next: Run) => Promise<unknown>> = {
  'in order': async (its, over, next) => { await over(); await its.begins(); await its.works(next) },
  'while the next one starts': async (its, over, next) => { await Promise.all([over(), its.begins()]); await its.works(next) },
  'once two more are at work': async (its, over, next) => { await its.begins(); await its.ends(2, { reason: 'error' }); await its.begins(); await its.works(next); await over() },
  'once the next one is at work': async (its, over, next) => { await its.begins(); await its.works(next); await over() },
  'once three more began': async (its, over, next) => {
    for (const run of [2, 3]) { await its.begins(); await its.ends(run, { reason: 'error' }) }
    await its.begins()
    await its.works(next)
    await over()
  },
}

async function session(files = {}, more = {}): Promise<Session> {
  const s = await play({ isInteractive: true, files, ...more })
  await s.fire('turn.start', { text: 'go', turnId: 't' })
  await s.step({})
  return s
}
const climbs = async (s: Session): Promise<string[]> => Object.values((await s.book()).runs?.done ?? {}).map((run: any) => `${run.model}/${run.effort}`)

for (const [order, happens] of Object.entries(ORDERS)) {
  test(`a redo climbs from the run that answered last, on one model, with the end of the first heard ${order}`, async () => {
    const cases: [first: Run, next: Run, climbs: string[]][] = [
      [{ asks: [[SONNET, 'medium']] }, { asks: [[OPUS, 'high']] }, ['opus/high']],
      [{ asks: [[SONNET, 'medium']] }, { asks: [[OPUS, 'high']], reason: 'error' }, ['sonnet/medium']],
      [{ asks: [[SONNET, 'medium'], [OPUS, 'medium']] }, { asks: [[OPUS, 'high']], reason: 'error' }, []],
      [{ asks: [[SONNET, 'medium']], reason: 'error' }, { asks: [[SONNET, 'medium'], [OPUS, 'medium']] }, []],
    ]
    for (const [first, next, expected] of cases) {
      const s = await session()
      const its = await agent(s)
      await its.begins()
      await its.works(first)
      await happens(its, () => its.ends(1, first), next)
      await its.ends(order.includes('two') ? 3 : order.includes('three') ? 4 : 2, next)
      assert.deepEqual(await climbs(s), expected, JSON.stringify([first, next]))
      assert.deepEqual((await s.book()).runs.out, {})
    }
  })

  test(`a review covers what it began after and answered, with its end heard ${order}`, async () => {
    // Whether the first run looked, whether an agent's edit comes only after it began, and whether the edit still needs a check.
    for (const [reads, isEarlier, isOpen] of [[true, true, false], [false, true, true], [true, false, true]]) {
      const s = await session({ 'repo/a.ts': 'a', 'repo/b.ts': 'b' })
      const edits = () => s.agent({ description: 'edit' }, { background: true, work: (id: string) => s.tool('Edit', { file_path: `${s.top}/repo/a.ts` }, { agentId: id, run: async () => s.write('repo/a.ts', 'a2') }) })
      const its = await agent(s, 'model-router:reviewer')
      if (isEarlier) await edits()
      await moment()
      await its.begins()
      await its.works({ asks: [[OPUS, 'medium']], reads: !!reads })
      if (!isEarlier) await edits()
      await moment()
      await happens(its, () => its.ends(1), { asks: [[OPUS, 'medium']], reads: true })
      const { work } = await s.book()
      assert.equal((work.edited ?? 0) > (work.settled ?? 0), isOpen, JSON.stringify([reads, isEarlier]))
    }
  })
}

test('a report that is worked through while the agent wakes, or heard before the next run asks for anything, is of the run before', async () => {
  for (const isDuring of [true, false]) {
    const s = await session()
    const its = await agent(s)
    await its.begins()
    await its.works({ asks: [[SONNET, 'medium'], [OPUS, 'medium']] })
    if (isDuring) await Promise.all([its.reports(), its.begins()])
    else await its.begins().then(its.reports)
    await its.ends(1)
    assert.deepEqual(await climbs(s), [])
    await its.works({ asks: [[OPUS, 'high']] })
    await its.ends(2)
    assert.deepEqual(await climbs(s), ['opus/high'], String(isDuring))
  }
})

test('a report that Claude reads only once the agent was woken shows of the models what the run it is of did', async () => {
  for (const wakes of [0, 1, 2]) for (const isMixed of [true, false]) {
    const s = await session()
    const fails = async () => (Object.values(await s.store.get('health') as Record<string, any>)[0].sonnet.fails)
    await s.agent({ model: 'sonnet', description: 'x' }, { fails: 'not_found_error' })
    assert.equal(await fails(), 1)
    const { id, report } = await s.agent({ model: 'sonnet' }, { background: true, runs: () => SONNET, work: async (agentId: string) => { if (isMixed) await s.step({ agentId, model: OPUS }) } })
    for (let run = 1; run <= wakes; run++) {
      const turnId = `${id}-${run}`
      await s.fire('turn.start', { text: 'more', turnId, agentId: id })
      await s.step({ agentId: id, turnId, model: isMixed ? SONNET : OPUS })
      if (run < wakes) await s.fire('agent.report', { agentId: id, subagentType: 'general-purpose', status: 'completed', text: 'done' }, async e => ({ text: e.text }))
    }
    await report()
    await s.rest()
    assert.equal(await fails(), isMixed ? 1 : 0, `woken ${wakes} times, ${isMixed ? 'two models' : 'Sonnet alone'} before that`)
  }
})

test('the report of a run that the router stopped before any request is not taken for that of the run before', async () => {
  const s = await session({}, { options: { max_tier: 'sonnet' }, settings: { user: { deniedModels: ['sonnet', 'haiku'] } } })
  const its = await agent(s)
  await its.begins()
  await its.works({ asks: [[SONNET, 'medium']] })
  await its.begins()
  await its.works({ asks: [[OPUS, 'medium']] })
  await its.reports()
  await its.ends(1, { reason: 'error' })
  assert.deepEqual(await climbs(s), [])
})

test('a run whose end is heard before the next one asks for anything counts at the effort that Claude Code lists, also where another mod set that', async () => {
  const s = await session()
  const its = await agent(s)
  await its.begins()
  await its.works({ asks: [[SONNET, 'medium']], moved: e => ({ ...e, effort: 'xhigh' }) })
  await its.begins()
  await its.ends(1)
  assert.deepEqual(await climbs(s), ['sonnet/xhigh'])
})

test('the end of a run that has reported leaves what a redo of its task put on record since', async () => {
  const s = await session()
  const its = await agent(s)
  await its.begins()
  await its.works({ asks: [[SONNET, 'medium']] })
  await its.reports()
  assert.deepEqual(await climbs(s), ['sonnet/medium'])
  await its.begins()
  await s.agent({ description: 'task', model: 'opus' }, { background: true })
  await its.ends(1)
  assert.deepEqual(await climbs(s), ['opus/medium'])
})

test('what an agent used counts once and by the model of its first run, whose end is heard late, where the session closes before the end of the next', async () => {
  const s = await session()
  const its = await agent(s)
  await its.begins()
  await its.works({ asks: [[SONNET, 'medium']] })
  await its.begins()
  const usage = { model: OPUS, input_tokens: 100, output_tokens: 10, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
  Object.assign(its.row, { usage: [usage], cost: { usd: 0.01 } })
  await its.works({ asks: [[OPUS, 'medium']] })
  await its.ends(1)
  s.engine.agents = []
  await its.ends(2, { reason: 'error', usage })
  await s.rest()
  const { tokens, runs } = await s.day()
  assert.deepEqual([tokens, runs], [{ [OPUS]: 110 }, { [SONNET]: 1 }])
})
