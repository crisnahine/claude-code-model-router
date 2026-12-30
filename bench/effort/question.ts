// What the plugin asks Sonnet on the effort of a prompt, for ask.py: the source of a mod that puts it to Sonnet for each prompt of stdin and gives the answers back as the
// turn's own, so that no other request goes out. Stdin has lists of {id, run, prompt, before}, each asked one after the other as in a conversation.
import { readFileSync } from 'node:fs'
import '../../tests/mod/load.ts'
import { play } from '../../tests/mod/play.ts'

const { LEVELS, effortText, levelIn } = await import('../../plugins/model-router/hooks/core/ease.ts')
const { toSort } = await import('../../plugins/model-router/hooks/core/conversation.ts')
type Job = { id: string; run: number; prompt: string; before: string }

// The model, the limits and the rest of the request as the plugin sends it.
const s = await play({ options: { session_routing: 'off', prompt_effort: 'on' }, isInteractive: true })
s.engine.sorts = async () => ({ isAnswered: false, reason: 'aborted' })
await s.prompt('do it', { kind: 'composer' })
await s.fire('turn.start', { text: 'do it', turnId: 't1' })
await s.step({})
const { system, prompt: _, ...how } = s.seen.sorted[0]!
if (s.seen.sorted.length !== 1 || system !== effortText(false, null)) throw new Error('the plugin asks something else here')

const lists = (JSON.parse(readFileSync(0, 'utf8')) as Job[][]).map(list => list.map(({ id, run, prompt, before }) => ({ id, run, hasBefore: !!before, prompt: toSort(prompt, before) })))
const texts = { first: system, unknown: effortText(true, null), ...Object.fromEntries(LEVELS.map(level => [level, effortText(true, level)])) }
process.stdout.write(`const [HOW, TEXTS, LISTS, LEVELS] = ${JSON.stringify([how, texts, lists, LEVELS])}
const levelIn = ${levelIn}
async function asks($, list, done) {
  let last = null
  for (const { id, run, hasBefore, prompt } of list) {
    const began = Date.now()
    const reply = await $.model.complete({ ...HOW, system: TEXTS[hasBefore ? last ?? 'unknown' : 'first'], prompt }).catch(() => null)
    const level = reply?.isAnswered ? levelIn(reply.text) : null
    done.push({ id, run, level, text: reply?.isAnswered ? reply.text : null, why: reply?.isAnswered ? null : reply?.reason ?? 'refused', model: reply?.model ?? null, ms: Date.now() - began })
    last = level
  }
}
export const register = on => { on('turn.step', async function* ($, { turnId, index }) {
  const done = []
  await Promise.all(LISTS.map(list => asks($, list, done)))
  const answer = JSON.stringify(done)
  yield { kind: 'text', index: 0, text: answer }
  yield { kind: 'stop', stopReason: 'end_turn', usage: null }
  return { turnId, index, answer, toolUses: [], stopReason: 'end_turn', usage: null }
}) }
`)
