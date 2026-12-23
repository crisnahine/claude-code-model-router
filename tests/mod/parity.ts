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
const { build, isNewer } = await import('../../plugins/model-router/hooks/core/config.ts')
const { Registry } = await import('../../plugins/model-router/hooks/core/registry.ts')

const SETS = ['closed', 'blocked', 'doubtful', 'listed', 'lagging', 'unsure', 'heldOut', 'managed', 'projectPins', 'projectMoves']
const MAPS = ['effortCaps', 'projectLevels', 'runs', 'movedBy']
function revive({ facts, reg, settings }: any) {
  for (const key of SETS) facts[key] = new Set(facts[key])
  for (const key of MAPS) facts[key] = new Map(facts[key])
  for (const key of ['models', 'levels', 'trustedLevels', 'aliases', 'rules']) reg[key] = new Map(reg[key])
  return { facts, reg: new Registry(reg), settings: { ...settings, own: new Map(settings.own) } }
}

/** A config as the Python writes it: maps as pairs, and a rule's missing fields as null. */
function flat(user: unknown, project: unknown) {
  const { registry, held, ...rest } = build(base, user, project)
  const { models, levels, trustedLevels, aliases, rules, unnamed, ownStandard } = registry.data
  const none = { model: null, level: null, route: null, floor: null, suggested: null }
  const plain = (value: any): unknown => (value instanceof Map ? [...value].map(([k, v]) => [k, plain(v)]) : value)
  return { ...Object.fromEntries(Object.entries(rest).map(([k, v]) => [k, plain(v)])), held: held.map(h => [h.kind, h.name, h.reason]),
    newer: [isNewer(user), isNewer(project)], reg: { models: plain(models), levels: plain(levels), trustedLevels: plain(trustedLevels),
      aliases: plain(aliases), rules: [...rules].map(([name, rule]) => [name, { ...none, ...rule }]), unnamed, ownStandard } }
}

let base: unknown
let [total, wrong] = [0, 0]
const actions = new Map<string, number>()
const kinds = new Map<string, number>()
for await (const line of createInterface({ input: createReadStream(process.argv[2]!) })) {
  // Python writes a number JSON has no form for as Infinity, which reads back from 1e400 as a file would hold it.
  const { want, fork, needs, ...raw } = JSON.parse(line.replaceAll('Infinity', '1e400'))
  if (raw.base) {
    base = raw.base
    continue
  }
  total += 1
  if (raw.built) {
    const got: any = flat(raw.user, raw.project)
    const off = Object.keys({ ...got, ...raw.built }).filter(k => !isDeepStrictEqual(got[k], raw.built[k]))
    actions.set('config', (actions.get('config') ?? 0) + 1)
    if (!off.length) continue
    wrong += 1
    kinds.set(off.join(), (kinds.get(off.join()) ?? 0) + 1)
    if (kinds.get(off.join())! <= Number(process.env.SHOW ?? 1)) {
      console.log(`--- ${off}\n  files ${JSON.stringify([raw.user, raw.project])}`)
      for (const k of off) console.log(`  ${k}\n    py ${JSON.stringify(raw.built[k])}\n    ts ${JSON.stringify(got[k])}`)
    }
    continue
  }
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
