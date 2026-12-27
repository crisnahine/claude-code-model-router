// How long Claude waits for the store, by a clock of the test's own.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import { table } from './host.ts'
import { play, USUAL } from './play.ts'

const { NO_DAY } = await import('../../plugins/model-router/hooks/core/usage.ts')
const { dayOf, sweep, written } = await import('../../plugins/model-router/hooks/mod/storage.ts')

const GONE = 'API Error: 404 {"type":"error","error":{"type":"not_found_error","message":"model: claude-haiku-5-5"}}'
const REFUSES = 670 // ms that Claude Code takes to say a store can't be written (measured on 2.1.358)
const HOLDS = 660 // ms after which it gives up on a lock that other sessions hold (measured on 2.1.355 and 2.1.358)
const QUIET = 500 // turns of the event loop in which work that waits for nothing ends

/** Puts a store under `$` that answers one call after the other, as Claude Code's does. `took` tells how long some work waits: the clock moves
 *  only where nothing else does. */
function timed($: any, { refuses = false, ms = 0, held = 0 } = {}) {
  const [store, how] = [table(), { refuses, ms, held }] // `held`: how many writes find the lock held
  const due: { at: number; open: () => void }[] = []
  let [now, line] = [0, Promise.resolve() as Promise<unknown>]
  const sleep = (ms: number) => new Promise<void>(open => { due.push({ at: now + ms, open }) })
  const inLine = (run: (...args: any[]) => Promise<unknown>, writes = false) => (...args: any[]) => {
    const answer = line.then(async () => {
      if (writes && how.refuses) {
        await sleep(REFUSES)
        throw new Error("$.store.set failed: EACCES: permission denied, mkdir '/home/p/.claude/plugins/store'")
      }
      if (writes && how.held > 0) {
        how.held--
        await sleep(HOLDS)
        throw new Error('$.store.set failed: Lock file is already being held')
      }
      if (how.ms) await sleep(how.ms)
      return run(...args)
    })
    line = answer.catch(() => {})
    return answer
  }
  $.store = { get: inLine(store.get), keys: inLine(store.keys), set: inLine(store.set, true), delete: inLine(store.delete, true) }
  $.clock.sleep = sleep
  const took = async (work: Promise<unknown>): Promise<number> => {
    const from = now
    let isOver = false
    const over = (): void => { isOver = true }
    work.then(over, over)
    for (;;) {
      const until = Date.now() + 5 // a tool call waits for the clock's next millisecond
      for (let turns = 0; !isOver && (turns < QUIET || Date.now() < until); turns++) await new Promise(setImmediate)
      if (isOver) {
        await work
        return now - from
      }
      const next = due.sort((a, b) => a.at - b.at).shift()
      if (!next) throw new Error('the work waits for something else')
      now = next.at
      next.open()
    }
  }
  /** Lets all that waits for the store end. */
  const settles = async (): Promise<void> => { for (let last; last !== line;) await took(last = line) }
  return { store, how, took, settles }
}
const usage = (back = 0): string => `usage:${dayOf(Date.now(), back)}`
const clear = { reason: 'clear', sessionId: 's1', resume: {} }

test('a store that can\'t be written holds up nothing Claude waits for, and what a run showed counts all the same', async () => {
  const { $, agent, fire } = await play()
  const { store, how, took, settles } = timed($, { refuses: true })
  assert.equal(await took(agent({})), 0)
  let report = async (): Promise<unknown> => null
  assert.equal(await took(agent({ model: 'haiku' }, { background: true, fails: GONE }).then(played => { ({ report } = played) })), 0)
  assert.equal(await took(report()), 0)
  assert.equal(await took(agent({ model: 'haiku' }, { fails: GONE })), 0)
  let model: unknown
  assert.equal(await took(agent({ model: 'haiku' }).then(({ sent }) => { ({ model } = sent) })), 0)
  assert.equal(model, 'sonnet', 'after two errors, which only memory holds')
  assert.equal(await took(fire('session.end', clear)), 0)
  await settles()
  await agent({})
  assert.ok(await took(fire('session.end', { ...clear, reason: 'other' })) <= REFUSES, 'the end of a session waits for one refusal at most')
  await settles()
  assert.deepEqual(await store.keys(), [])
  how.refuses = false
  await took(agent({ model: 'opus' }))
  await settles()
  assert.equal((await store.get('health') as any)[USUAL].haiku.fails, 2, 'a store that takes writes again gets what it refused')
  await took(agent({ model: 'haiku' }).then(({ sent }) => { ({ model } = sent) }))
  assert.equal(model, 'sonnet')
  await settles()
})

test('a prompt that `session_routing: auto` sorts waits for no write either, also where the person was told of it before', async () => {
  for (const isTold of [false, true]) for (const how of [{ refuses: true }, { held: 9 }, {}]) {
    const s = await play({ options: { session_routing: 'auto' }, isInteractive: true })
    s.engine.sorts = async () => ({ isAnswered: true, text: 'opus', usage: {} })
    const { store, how: now, took, settles } = timed(s.$)
    if (isTold) await store.set('auto-told', true)
    Object.assign(now, how)
    const waited: number[] = []
    for (const turnId of ['a', 'b', 'c']) {
      if (turnId === 'c') await took(s.fire('session.end', clear))
      await s.prompt('list it')
      await s.fire('turn.start', { text: 'list it', turnId })
      waited.push(await took(s.step({ index: 0, turnId })))
      await took(s.fire('turn.complete', { turnId, reason: 'answer', answer: 'done', durationMs: 1, isAborted: false }))
    }
    assert.deepEqual([waited, s.seen.sorted.length > 0], [[0, 0, 0], true], JSON.stringify([isTold, how]))
    Object.assign(now, { refuses: false, held: 0 })
    await settles()
    await took(written())
  }
})

test('a write that finds the store\'s lock held by other sessions is tried again, also as the session ends', async () => {
  const { $, agent, fire } = await play()
  const { store, took, settles } = timed($, { held: 3 })
  assert.equal(await took(agent({ model: 'sonnet' })), 0, 'Claude waits for none of it')
  const waited = await took(fire('session.end', { ...clear, reason: 'other' }))
  assert.ok(waited >= 3 * HOLDS && waited < 4 * HOLDS, `${waited}`)
  assert.equal((await store.get(usage()) as any).agents['general-purpose'].calls, 1)
  await settles()
})

test('a write that loses to other sessions each time says nothing against the store: the end of the session still waits for the next', async t => {
  const { $, agent, fire } = await play()
  const { store, how, took, settles } = timed($, { held: 8, ms: 500 })
  t.mock.method(Math, 'random', () => 0)
  await took(agent({ model: 'sonnet' }))
  await took($.clock.sleep(8 * (500 + HOLDS) + 100))
  assert.deepEqual([how.held, await store.keys()], [0, []], 'the first is lost, and the next is under way')
  assert.ok(await took(fire('session.end', { ...clear, reason: 'other' })) > 0)
  const { calls, ranOn } = (await store.get(usage()) as any).agents['general-purpose']
  assert.deepEqual([calls, ranOn], [0, { sonnet: 1 }], 'the call is what the first held, and the run the second')
  await settles()
})

test('a reset of what earlier runs showed also drops what the store has refused so far', async () => {
  const { $, agent, fire } = await play()
  const { store, how, took, settles } = timed($, { refuses: true })
  await took(agent({ model: 'haiku' }, { fails: GONE }))
  await settles()
  how.refuses = false
  await took(fire('command.run', { command: 'model-router', args: 'models reset' }))
  await took(agent({ model: 'sonnet' }))
  await settles()
  assert.deepEqual(Object.values(await store.get('health') as object).map(marks => Object.keys(marks)), [['sonnet']])
})

test('a /clear waits for no write: what the old conversation used still lands, and nothing of the new one goes', async () => {
  const { $, agent, fire, prompt, state } = await play()
  const { store, took, settles } = timed($, { ms: 500 })
  await took(Promise.all(['a', 'b', 'c'].map(prompt => agent({ prompt }, { background: true }))))
  assert.equal(await took(fire('session.end', clear)), 0)
  state.held.clear()
  assert.equal(await took(prompt('use opus for this')), 0)
  await settles()
  const { calls, priced } = (await store.get(usage()) as any).agents['general-purpose']
  assert.deepEqual([calls, priced], [3, 3])
  assert.deepEqual((await state.get('model-router.book') as any).asked, ['opus'])
})

test('old days are dropped until the store refuses one', async () => {
  const { $ } = await play()
  const { store, how, took, settles } = timed($)
  for (const back of [200, 201, 202, 0]) await store.set(usage(back), NO_DAY)
  how.refuses = true
  assert.equal(await took(sweep($, Date.now())), REFUSES)
  how.refuses = false
  await took(sweep($, Date.now()))
  await settles()
  assert.deepEqual(await store.keys(), [usage()])
})
