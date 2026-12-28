// Agents that end while the record is slow to write: `edit` runs each change twice, the second time on the record as others left it.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import { host, table } from './host.ts'

const { begin, loopOf } = await import('../../plugins/model-router/hooks/mod/live.ts')
const { reports } = await import('../../plugins/model-router/hooks/mod/ends.ts')
const WRITE = 10 // ms
const sleep = (ms: number): Promise<void> => new Promise(done => setTimeout(done, ms))

/** What Claude is to read of the shells of three agents, of which the last ends `gap` ms after the others. */
async function linesAfter(gap: number): Promise<string[]> {
  const { $ } = host({}) as any
  const state = table()
  const set = async ({ key }: { key: string }, ...rest: [unknown, object]) => { const done = await state.set(key, ...rest); await sleep(WRITE); return done }
  Object.assign($, { state: { get: async ({ key }: { key: string }) => state.get(key, { isVersioned: true }), set }, agent: { list: async () => [] } })
  $.session.model = async () => 'claude-opus-5-6'
  const live = begin({ verify_gate: 'on' })
  for (const agentId of ['a', 'b', 'c']) Object.assign(loopOf(live, agentId), { agent: 'general-purpose', wrote: new Set([`${agentId}.py`]) })
  const ends = (agentId: string) => reports($, live, { agentId, status: 'completed', text: 'done' } as any)
  const first = [ends('a'), ends('b')]
  await sleep(gap)
  await Promise.all([...first, ends('c')])
  await live.saving
  return live.book.lines.filter(line => line.includes('shell commands'))
}

test('three agents whose ends overlap leave Claude one line that names the files of all', async () => {
  for (const [at, lines] of (await Promise.all(Array.from({ length: 21 }, (_, at) => linesAfter(at * 2)))).entries()) {
    assert.deepEqual([lines.length, ['a.py', 'b.py', 'c.py'].filter(file => !lines[0]?.includes(file))], [1, []], `${at * 2} ms: ${lines.join(' | ')}`)
  }
})
