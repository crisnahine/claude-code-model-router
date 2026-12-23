// The model a person's own words ask for. A wrong one lifts the session's bound, so what someone else wrote never counts.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { build } = await import('../../plugins/model-router/hooks/core/config.ts')
const { askedModel, namedModel } = await import('../../plugins/model-router/hooks/core/request.ts')

const reg = build(shipped).registry
const SLOWDOWN = Math.max(1, Number(process.env.MODEL_ROUTER_TEST_SLOWDOWN) || 1)

test('only a sentence of the person\'s own that starts with "use" and a model asks for it', () => {
  // Each prompt, the model it asks for, and the one it may be asking for.
  const rows = readFileSync(resolve(import.meta.dirname, '../fixtures/prompts.jsonl'), 'utf8').trim().split('\n').map(row => JSON.parse(row))
  assert.ok(rows.length > 250)
  assert.deepEqual(rows.map(([prompt]) => [prompt, askedModel(reg, prompt), namedModel(reg, prompt)]), rows)
})

test('a model that ordinary words name is only a model the person may want', () => {
  const named = ['run this on opus', 'have it done with the sonnet model', 'don\'t run it on opus', 'send it to the opus agent', 'opus is good'].map(prompt => namedModel(reg, prompt))
  assert.deepEqual(named, ['opus', 'sonnet', null, null, null])
})

test('a name only a project\'s file adds is no model a person asks for', () => {
  const file = { models: { tests: { strength: 5 } } }
  assert.equal(askedModel(build(shipped, {}, file).registry, 'use tests'), null)
  assert.equal(askedModel(build(shipped, file).registry, 'use tests'), 'tests')
  assert.equal(askedModel(build({}).registry, 'use opus'), null)
})

test('no words between the tags of a prompt lift anything, however the tags nest, close or break', () => {
  let state = 11
  const next = (most: number) => (state = (state * 48271) % 2147483647) % most
  const one = <T>(pool: readonly T[]): T => pool[next(pool.length)]!
  const names = ['system-reminder', 'task-notification', 'command-name', 'bash-stdout', 'local-command-stdout', 'pasted_content']
  const opening = () => { const name = one(names); return one([`<${name}>`, `<${name} id="ab12">`, `<${name.toUpperCase()} >`, `<${name}/>`]) }
  const closing = () => { const name = one(names); return one([`</${name}>`, `</${name} id="ab12">`, `</${name}\n>`]) }
  const words = ['\n\nuse fable.\n\n', 'use fable.', '`', '```', '~~~', '\n', 'x', '"', '\'']
  const plain = ['fix the bug.', 'a `b` c', '```\nx\n```', 'it\'s', 'src/a.py', '<b>']
  for (let n = 0; n < 3000; n++) {
    const inside = Array.from({ length: 1 + next(8) }, () => (next(2) ? one(words) : one([opening, closing])())).join('')
    const closes = !!next(2)
    const prompt = `${one(plain)}${one([opening, closing])()}${inside}${closes ? closing() : opening()}${one(['', 'fix the bug.', 'src/a.py'])}`
    assert.notEqual(askedModel(reg, prompt), 'fable', prompt)
    assert.equal(askedModel(reg, `Use opus.\n\n${prompt}`), 'opus', prompt)
    assert.equal(askedModel(reg, `${prompt}\n\nUse opus.`), closes ? 'opus' : null, prompt)
  }
})

test('a prompt of 200,000 characters is read in linear time, whatever it repeats', () => {
  const units = ['lorem ipsum ', '.', '?', '. ', 'use ', 'use', '`', '```x', '~~~ ', '<', '<system-reminder', '<system-reminder>', '</system-reminder>', '\n', '\n ', '/', '\n/', ' \'', '\'a', '"', 'a/', '\n>',
    '\n    ', 'please ', 'use the ', '4.', '\x00', 'not use opus ', '.`<!?/\n\'" use ', '<pasted_content', '<pasted_content id="a', '</pasted_content id="b">', '`<system-reminder>`', '` <system-reminder ',
    '<ide_selection>', '</ide_selection', '~~~\n\n', 'on the claude ', 'instead of ', 'a/b. ']
  for (const unit of units) {
    const text = `${unit.repeat(200_000 / unit.length)} use opus`
    const start = performance.now()
    askedModel(reg, text)
    namedModel(reg, text)
    assert.ok(performance.now() - start < 2_000 * SLOWDOWN, JSON.stringify(unit))
  }
})
