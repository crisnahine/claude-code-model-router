// The families stand in `config/models.json`. Some lists of them are written by hand all the same: the shell scripts and the hold of a request work where
// nothing can be read, and Claude Code loads a mod only where each variable it asks for is spelled out. Each such list has to name every family, by its strength.
import './load.ts'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import { ROOT } from './load.ts'

const { TIERS } = await import('../../plugins/model-router/hooks/core/ids.ts')
const { closedStep } = await import('../../plugins/model-router/hooks/core/steps.ts')
const { familyOf } = await import('../../plugins/model-router/hooks/view/marks.ts')

const read = (path: string): string => readFileSync(join(ROOT, 'plugins/model-router', path), 'utf8')
const models: Readonly<Record<string, { strength: number; twins?: readonly string[] }>> = shipped.models
const families = Object.keys(models).sort((a, b) => models[a]!.strength - models[b]!.strength)
const strongest = families.at(-1)!
const ranked = families.map((name, at) => `${name} ${at + 1}`)
const twins = families.flatMap(name => (models[name]!.twins ?? []).map(twin => [twin, name] as const))
const [guard, hook, machine, settings] = ['scripts/guard.sh', 'scripts/hook.sh', 'hooks/mod/machine.ts', 'hooks/mod/settings.ts'].map(read) as [string, string, string, string]
/** What the first group of `pattern` holds at each place in `text`, or its groups with a blank between them. */
const all = (text: string, pattern: RegExp): string[] => [...text.matchAll(pattern)].map(([, ...groups]) => groups.join(' '))
const words = (text: string, pattern: RegExp): string[] => pattern.exec(text)?.[1]?.split(/[^a-z]+/).filter(Boolean) ?? []
/** The body of the shell function `name`. */
const body = (text: string, name: string): string => new RegExp(`^ *${name}\\(\\) \\{(.*\\}$|\\n[^]*?^ *\\}$)`, 'm').exec(text)?.[1] ?? ''

const lists: Record<string, [found: readonly string[], wanted?: readonly string[]]> = {
  'hooks/core/ids.ts: TIERS': [TIERS],
  'hooks/view/marks.ts: FAMILIES': [all(read('hooks/view/marks.ts'), /^ {2}([a-z]+): \{ name: .* bars: (\d),/gm), ranked],
  'hooks/mod/machine.ts: the variables': [all(machine, /\$\.env\.get\('ANTHROPIC_DEFAULT_([A-Z]+)_MODEL'\)/g).map(name => name.toLowerCase())],
  'hooks/mod/settings.ts: the models tried in place of one above max_tier': [words(settings, /\[to, \.\.\.\[([^\]]+)\]/), families.slice(0, -1).reverse()],
  'scripts/hook.sh: place': [all(body(hook, 'place'), /([a-z]+)\|\1-\*\) at=(\d)/g), ranked],
  'scripts/hook.sh: the ends at once under the strongest max_tier': [all(hook, /step-(?!none)([a-z]+)(?:-\*)?\)/g), [strongest, strongest]],
  'scripts/guard.sh: rank': [all(body(guard, 'rank'), /([a-z]+)\) rank=([1-9])/g), ranked],
  'scripts/guard.sh: the end at once under the strongest max_tier': [all(guard, /case \$cap in 0\|(\d)\) exit 0/g), [String(families.length)]],
  'scripts/guard.sh: family': [words(body(guard, 'family'), /for tier in ([a-z ]+);/)],
  'scripts/guard.sh: sets': [words(guard, /anthropic_default_\(([a-z|]+)\)/)],
  'scripts/guard.sh: gather': [all(body(guard, 'gather'), /"([a-z]+)=\$\{ANTHROPIC_DEFAULT_([A-Z]+)_MODEL-\}"/g), families.map(name => `${name} ${name.toUpperCase()}`)],
  'scripts/guard.sh: the names that odd takes for sure': [words(body(guard, 'odd'), /\)\?\|([a-z|]+)\)\$'/)],
  'scripts/guard.sh: the models that a refused call may name': [words(guard, /inside=\n +for tier in ([a-z ]+);/)],
  'scripts/guard.sh: the alias of a call': [all(guard, /alias=\$\{ANTHROPIC_DEFAULT_([A-Z]+)_MODEL-\}/g).map(name => name.toLowerCase())],
}
for (const [name, [found, wanted = families]] of Object.entries(lists)) test(`by hand, and as config/models.json has it: ${name}`, () => assert.deepEqual(found, wanted, name))

test('where nothing can be read, each other name of a model counts as the family it belongs to', () => {
  for (const [twin, name] of twins) {
    const [id, below] = [`claude-${twin}-5-2`, families[families.indexOf(name) - 1]!]
    assert.deepEqual([closedStep(id, name, null), closedStep(id, below, null)], [null, { model: below, isOver: true }], `hooks/core/steps.ts: closedStep, ${twin}`)
    assert.equal(familyOf(id), name, `hooks/view/marks.ts: familyOf, ${twin}`)
  }
  assert.deepEqual(all(body(guard, 'family'), /\*([a-z]+)\*\) family=([a-z]+)/g), twins.map(names => names.join(' ')), 'scripts/guard.sh: family')
})
