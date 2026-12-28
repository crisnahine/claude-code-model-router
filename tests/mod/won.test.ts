// The guard of the design that won the benchmark: each protected part of hooks/core and hooks/mod still does what bench/won.json has on record.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { ROOT } from './load.ts'
import { fingerprint, PARTS } from './won.ts'

type Part = { fingerprint: string; round: string; why?: string }
const { parts } = JSON.parse(readFileSync(join(ROOT, 'bench/won.json'), 'utf8')) as { parts: Record<string, Part> }

/** What somebody reads who changed a part: which one, what won with it, and the ways on. */
const changed = (name: string, now: string, { fingerprint: was, round, why }: Part): string => `The protected part "${name}" isn't what bench/won.json has on record.
On record: ${was}, ${round === 'pending' ? `which still waits for its round (${why})` : round === 'decided' ? `which the maintainer decided (${why})` : `which won in ${round}`}. Now: ${now}.
docs/STRATEGY.md says why this part is protected. Read it before you go on.
- You didn't mean to change what it does: undo that. This prints what is compared, so run it with your change and without, and compare the two:
  node --experimental-strip-types tests/mod/won.ts "${name}"
- You did mean to: first a small trial on new prompts by a rule fixed before, then a round of the benchmark. Only once that is won:
  python3 tools/won.py --renew docs/BENCHMARK_<model>.md
- Until then, on a branch: python3 tools/won.py --pending "what you are trying". No release goes out with that.
- You undid what was tried, or only added a session to tests/mod/won.ts: --renew with the page of the last won round puts back what its build did too.
Never edit bench/won.json by hand. A release compares it with the build that was measured.`

test('the record of what won names each protected part and no other', () => {
  assert.deepEqual(Object.keys(parts), Object.keys(PARTS))
})

for (const [name, part] of Object.entries(parts)) {
  test(`the protected part "${name}" is as it is on record`, async () => {
    const now = await fingerprint(name)
    if (now !== part.fingerprint) assert.fail(changed(name, now, part))
  })
}

test('what is compared holds the sorting, the moves and the guide, so none of it can go missing unseen', async () => {
  const has = async (name: string, ...words: string[]): Promise<void> => {
    const text = JSON.stringify(await PARTS[name]!())
    for (const word of words) assert.ok(text.includes(word), `${name}: ${word}`)
  }
  // No choice of the design itself, so this holds for the next one too.
  await has('sorting text', '- sonnet: ', '- opus: ', '- fable: ', 'characters left out here')
  await has('who sorts', '"model"', '"effort"', '"maxTokens"', '"timeoutMs"')
  await has('which model answers', '["haiku"]', '["sonnet"]', '["opus"]', '["claude-opus-5-6"]', '"a long conversation"', '"plan mode begins in mid-turn"', '"a skill names none"', '"another plugin sends a prompt"', 'CLAUDE_CODE_USE_BEDROCK', 'claude-desktop', '"resumed"')
  await has('effort after a move', '["sonnet","medium"]', '["claude-opus-5-6","high"]')
  await has('option defaults', '["routing_mode","auto"]')
  await has('guide text', '- `haiku`: ', '- `opus`: ')
  await has('guide place', '"the list of agents"', '"the system prompt"', '"other texts"')
})
