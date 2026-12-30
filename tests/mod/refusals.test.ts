// A server that refuses an effort in a message, as some gateways do: what the option prompt_effort does there, by the rows of the transcript.
import assert from 'node:assert/strict'
import { appendFileSync, writeFileSync } from 'node:fs'
import { test } from 'node:test'
import './load.ts'
import { play } from './play.ts'

type Dict = Record<string, any>
const [SONNET, OPUS] = ['claude-sonnet-5-6', 'claude-opus-5-6']

/** A session on Opus against a server that takes an effort in a message or `refuses` it. A prompt names its level, as in "medium: list it". `record` is what the plugin's store
 *  had of earlier sessions. */
async function talk(server: 'takes' | 'refuses', { effort = 'xhigh', record, ...how }: Dict = {}) {
  const s = await play({ options: { session_routing: 'off', prompt_effort: 'on' }, effort, isInteractive: true, ...how })
  s.engine.server = server
  if (record) await s.store.set('health', record)
  let asked = 0
  s.engine.sorts = async (e: Dict) => { asked++; return { isAnswered: true, text: /^(\w+):/.exec(e.prompt.split('<request>\n')[1])?.[1] ?? 'no idea', model: SONNET, usage: { input_tokens: 9 } } }
  const went: string[] = []
  /** A turn of so many requests, as the effort of each. */
  const says = async (text: string, requests = 1, reply: Dict = {}): Promise<string[]> => {
    await s.prompt(text)
    s.engine.messages.push({ role: 'user', text, toolUses: [] })
    await s.fire('turn.start', { text, turnId: 't' })
    const efforts: string[] = []
    for (let at = 0; at < requests; at++) efforts.push((await s.step({}, reply)).sent!.effort)
    await s.fire('turn.complete', { turnId: 't', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
    went.push(...efforts)
    return efforts
  }
  const saved = async (): Promise<any> => { await s.rest(); return s.store.get('health') }
  const line = async (): Promise<string | undefined> => /^Prompt effort is .*$/m.exec((await s.fire('command.run', { command: 'model-router', args: '' })).text)?.[0]
  return { ...s, says, saved, line, asks: () => asked, switches: () => went.filter((effort, at) => at && effort !== went[at - 1]).length }
}
const TEN = Array.from({ length: 10 }, (_, at) => (at % 2 ? 'xhigh: design it' : 'medium: list it'))
const LINE = "Prompt effort is `on`, but it leaves the effort of your prompts alone here, since your gateway or provider refuses an effort in a message, so each new one would lose the prompt cache."

test('a server that refuses an effort in a message costs a person one switch at most, and none in the next session', async () => {
  const first = await talk('refuses')
  for (const prompt of TEN) await first.says(prompt)
  assert.deepEqual([first.switches(), first.asks()], [1, 1])
  assert.equal(await first.line(), LINE)
  const record = await first.saved()
  // It shows by the second request, so a longer turn goes back while the conversation is short.
  assert.deepEqual(await (await talk('refuses')).says('medium: list it', 3), ['medium', 'xhigh', 'xhigh'])
  assert.deepEqual(await (await talk('refuses', { effort: 'medium' })).says('xhigh: design it', 3), ['xhigh', 'medium', 'medium'])
  const next = await talk('refuses', { record })
  for (const prompt of TEN) await next.says(prompt)
  assert.deepEqual([next.switches(), next.asks()], [0, 0])
  // After a /clear no row tells it again, whatever another session put in the store meanwhile.
  await next.clear()
  await next.store.set('health', {})
  assert.deepEqual([await next.says('medium: list it'), await next.says('medium: more')], [['xhigh'], ['xhigh']])
})

test('a server that takes it stops nothing, whatever an answer read of the prompt cache', async () => {
  const s = await talk('takes')
  const lost = { usage: { model: OPUS, input_tokens: 3, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 200_000 } }
  for (const prompt of TEN) await s.says(prompt, 1, lost)
  assert.deepEqual([s.switches(), s.asks(), await s.saved()], [9, 10, undefined])
  // Nor does a session that keeps no transcript.
  const none = await talk('takes')
  none.engine.server = undefined
  for (const prompt of TEN) await none.says(prompt)
  assert.equal(none.switches(), 9)
})

test('a server that takes it again gets the option back with the second prompt, and another one was never held', async () => {
  const before = await talk('refuses')
  await before.says('medium: list it', 2)
  const record = await before.saved()
  const s = await talk('takes', { record })
  assert.deepEqual([await s.says('medium: list it'), await s.says('medium: more')], [['xhigh'], ['medium']])
  assert.deepEqual(await (await talk('takes', { record: await s.saved() })).says('medium: list it'), ['medium'])
  assert.deepEqual(await (await talk('takes', { record, env: { ANTHROPIC_BASE_URL: 'https://other.example' } })).says('medium: list it'), ['medium'])
  // A gateway can send a later request on to another server, which refuses it.
  assert.deepEqual([await s.says('xhigh: design it'), (s.engine.server = 'refuses', await s.says('medium: list it', 2)), await s.says('medium: more')], [['xhigh'], ['medium', 'xhigh'], ['xhigh']])
})

test('only a request that went out twice for one answer tells, and only since this process began', async () => {
  const row = (isStated: boolean, more: Dict = {}): Dict => ({ type: 'api-request', timestamp: new Date(Date.now() + 1000).toISOString(), params: { model: OPUS, betas: isStated ? ['per-turn-control-2026-07-01'] : [], output_config: { effort: 'xhigh' } }, ...more })
  const [answer, failure] = [{ parentUuid: null, type: 'assistant' }, { parentUuid: null, type: 'assistant', isApiErrorMessage: true }]
  const old = { timestamp: '2026-01-01T00:00:00.000Z' }
  const cases: [string, Dict[], string][] = [
    ['stated, then not', [row(true), row(false)], 'xhigh'],
    ['with an answer between them, as where the setting changed', [row(true), answer, row(false), answer], 'medium'],
    ['on another model', [row(true), row(false, { params: { ...row(false).params, model: 'claude-opus-4-8' } })], 'medium'],
    ['of an earlier process, perhaps at another server', [row(true, old), row(false, old)], 'medium'],
    ['never stated', [row(false), answer, row(false)], 'medium'],
    ['taken later', [row(true), row(false), answer, row(true), answer], 'medium'],
    ['an error is no answer', [row(true), row(false), answer, row(true), failure], 'xhigh'],
  ]
  for (const [name, rows, effort] of cases) {
    const s = await talk('takes')
    writeFileSync(`${s.base}/s1.jsonl`, rows.map(one => `${JSON.stringify(one)}\n`).join(''))
    assert.deepEqual(await s.says('medium: list it'), [effort], name)
  }
  // A row can be half written at the time of a look, and a file longer than one read is read from where that can begin.
  const s = await talk('takes')
  const [path, whole] = [`${s.base}/s1.jsonl`, [row(true), row(false)].map(one => `${JSON.stringify(one)}\n`).join('')]
  writeFileSync(path, `${'x'.repeat(5 * 1024 ** 2)}\n${whole.slice(0, -40)}`)
  await s.line()
  appendFileSync(path, whole.slice(-40))
  assert.deepEqual(await s.says('medium: list it'), ['xhigh'])
})
