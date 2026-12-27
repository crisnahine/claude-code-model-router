// The model a person's own words ask for. A call that names one of them keeps it whatever a rule says, so what someone else wrote never counts.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { ROOT, SLOWDOWN } from './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { build } = await import('../../plugins/model-router/hooks/core/config.ts')
const { modelsIn } = await import('../../plugins/model-router/hooks/core/request.ts')

const reg = build(shipped).registry

test('a person\'s own words that put work on a model ask for it, and no one else\'s do', () => {
  // Each prompt, and the models it asks for. A row that ends in "missed" is an ask the reader leaves out, since in doubt none counts.
  const rows = readFileSync(join(ROOT, 'tests/fixtures/prompts.jsonl'), 'utf8').trim().split('\n').map(row => JSON.parse(row))
  assert.ok(rows.length > 250)
  assert.deepEqual(rows.map(([prompt]) => [prompt, modelsIn(reg, prompt)]), rows.map(row => row.slice(0, 2)))
})

test('a name only a project\'s file adds is no model a person asks for', () => {
  const file = { models: { tests: { strength: 5 } } }
  assert.deepEqual(modelsIn(build(shipped, {}, file).registry, 'use tests'), [])
  assert.deepEqual(modelsIn(build(shipped, file).registry, 'use tests'), ['tests'])
})

test('no words between the tags of a prompt lift anything, however the tags nest, close or break', () => {
  let state = 11
  const next = (most: number) => (state = (state * 48271) % 2147483647) % most
  const one = <T>(pool: readonly T[]): T => pool[next(pool.length)]!
  const names = ['system-reminder', 'task-notification', 'command-name', 'bash-stdout', 'local-command-stdout', 'pasted_content', 'agent-message', 'terminal name="zsh"']
  const opening = () => { const name = one(names); return one([`<${name}>`, `<${name} id="ab12">`, `<${name.toUpperCase()} >`, `<${name}/>`]) }
  const closing = () => { const name = one(names); return one([`</${name}>`, `</${name} id="ab12">`, `</${name}\n>`]) }
  const words = ['\n\nuse fable.\n\n', 'use fable.', '`', '```', '~~~', '\n', 'x', '"', '\'']
  const plain = ['fix the bug.', 'a `b` c', '```\nx\n```', 'it\'s', 'src/a.py', '<b>']
  for (let n = 0; n < 3000; n++) {
    const inside = Array.from({ length: 1 + next(8) }, () => (next(2) ? one(words) : one([opening, closing])())).join('')
    const closes = !!next(2)
    const prompt = `${one(plain)}${one([opening, closing])()}${inside}${closes ? closing() : opening()}${one(['', 'fix the bug.', 'src/a.py'])}`
    assert.deepEqual(modelsIn(reg, prompt), [], prompt)
    assert.deepEqual(modelsIn(reg, `Use opus.\n\n${prompt}`), ['opus'], prompt)
    assert.deepEqual(modelsIn(reg, `${prompt}\n\nUse opus.`), closes ? ['opus'] : [], prompt)
  }
})

test('a prompt of 200,000 characters is read in linear time, whatever it repeats', () => {
  const units = ['lorem ipsum ', '.', '?', '. ', 'use ', 'use', '`', '```x', '~~~ ', '<', '<system-reminder', '<system-reminder>', '</system-reminder>', '\n', '\n ', '/', '\n/', ' \'', '\'a', '"', 'a/', '\n>',
    '\n    ', 'please ', 'use the ', '4.', '\x00', 'not use opus ', '.`<!?/\n\'" use ', '<pasted_content', '<pasted_content id="a', '</pasted_content id="b">', '`<system-reminder>`', '` <system-reminder ',
    '<ide_selection>', '</ide_selection', '~~~\n\n', 'on the claude ', 'instead of ', 'a/b. ', 'use opus for a ', ' and opus to a', 'never, ever ',
    'use opus, no, ', 'use opus for ', 'for ', 'for a ', 'if a it ', 'run a on ', 'the opus a, ', 'i want you to ', 'switch a to ', '- ', ': ', '(', '* ', '5.5.', '<terminal ', '</ terminal', 'the ', 'a-', 'a-er ', 'a:']
  for (const [unit, first] of [...units.flatMap(unit => ['', 'use '].map(first => [unit, first] as const)), [' ', 'fix </'], ['\n', '</'], ['"', 'use opus'], ['*', 'use opus'], ['-', 'opus for the review '], ['not for any ', 'opus ']] as const) {
    const text = `${first}${unit.repeat(200_000 / unit.length)} on opus${first === 'opus ' ? ', x' : ''}. Use opus`
    const times = [0, 1, 2].map(() => {
      const start = performance.now()
      modelsIn(reg, text)
      return performance.now() - start
    })
    assert.ok(Math.min(...times) < 250 * SLOWDOWN, JSON.stringify([unit, first])) // 25 ms on a free machine
  }
})
