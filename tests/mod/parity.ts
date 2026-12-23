// Repeats decisions the Python router made through the TypeScript core and reports every answer that differs.
// node --experimental-strip-types tests/mod/parity.ts CASES.jsonl
import { createReadStream } from 'node:fs'
import { registerHooks } from 'node:module'
import { createInterface } from 'node:readline'
import { isDeepStrictEqual } from 'node:util'

registerHooks({
  resolve(specifier, context, next) {
    try {
      return next(specifier, context)
    } catch (error) {
      if (!/^\.{1,2}\//.test(specifier)) throw error
      return next(`${specifier}.ts`, context)
    }
  },
})
const { decide, forkHeld, needsModel } = await import('../../plugins/model-router/hooks/core/route.ts')
const { Registry } = await import('../../plugins/model-router/hooks/core/registry.ts')

const SETS = ['closed', 'blocked', 'doubtful', 'listed', 'lagging', 'unsure', 'heldOut', 'managed', 'projectPins', 'projectMoves']
const MAPS = ['effortCaps', 'projectLevels', 'runs', 'movedBy']
function revive({ facts, reg, settings }: any) {
  for (const key of SETS) facts[key] = new Set(facts[key])
  for (const key of MAPS) facts[key] = new Map(facts[key])
  for (const key of ['models', 'levels', 'trustedLevels', 'aliases', 'rules']) reg[key] = new Map(reg[key])
  return { facts, reg: new Registry(reg), settings: { ...settings, own: new Map(settings.own) } }
}

let [total, wrong] = [0, 0]
const actions = new Map<string, number>()
const kinds = new Map<string, number>()
for await (const line of createInterface({ input: createReadStream(process.argv[2]!) })) {
  const { want, fork, needs, ...raw } = JSON.parse(line)
  total += 1
  actions.set(want.action, (actions.get(want.action) ?? 0) + 1)
  let got: any
  try {
    const world = revive(raw)
    got = { want: decide(world), fork: forkHeld(world), needs: needsModel(world) }
  } catch (error) {
    got = { want: { raised: String((error as Error).stack).split('\n').slice(0, 3).join(' ') } }
  }
  if (isDeepStrictEqual(got, { want, fork, needs })) continue
  wrong += 1
  const keys = got.want.raised ? ['raised'] : [...Object.keys(want).filter(k => got.want[k] !== want[k]),
    ...(isDeepStrictEqual(got.fork, fork) ? [] : ['fork']), ...(got.needs === needs ? [] : ['needs'])]
  const kind = keys.join(',')
  kinds.set(kind, (kinds.get(kind) ?? 0) + 1)
  if (kinds.get(kind)! <= Number(process.env.SHOW ?? 1)) {
    console.log(`--- ${kind}\n${keys.map(k => `  ${k}\n    py ${JSON.stringify(want[k])}\n    ts ${JSON.stringify(got.want[k])}`).join('\n')}`)
    if (process.env.CASE) console.log(line)
  }
}
console.log(`${total} decisions, ${wrong} differ`, Object.fromEntries(actions), Object.fromEntries(kinds))
process.exitCode = wrong || !total ? 1 : 0
