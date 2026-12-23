// Repeats what the Python worked out through the TypeScript core and reports every answer that differs.
// node --experimental-strip-types tests/mod/parity.ts CASES.jsonl   (SHOW=n prints up to n of each kind of difference)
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
const after = await import('../../plugins/model-router/hooks/core/after.ts')
const { decide, forkHeld, needsModel } = await import('../../plugins/model-router/hooks/core/route.ts')
const { build, isNewer } = await import('../../plugins/model-router/hooks/core/config.ts')
const { Registry } = await import('../../plugins/model-router/hooks/core/registry.ts')
const { layerOf } = await import('../../plugins/model-router/hooks/core/lists.ts')
const { routeCall, runOf } = await import('../../plugins/model-router/hooks/core/call.ts')
const notes = await import('../../plugins/model-router/hooks/core/notes.ts')
const records = await import('../../plugins/model-router/hooks/core/records.ts')
const { askedModel, namedModel } = await import('../../plugins/model-router/hooks/core/request.ts')
const report = await import('../../plugins/model-router/hooks/core/report.ts')
const { LEVELS } = await import('../../plugins/model-router/hooks/core/levels.ts')
const session = await import('../../plugins/model-router/hooks/core/session.ts')
const { optionsOf, providerOf, Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')

type Answers = Record<string, unknown>
/** Maps as pairs and sets as sorted lists, the way the Python writes them. */
const plain = (value: any): unknown => (value instanceof Map ? [...value].map(([k, v]) => [k, plain(v)])
  : value instanceof Set ? [...value].sort() : value)
const sorted = (value: any): unknown => [...value].sort((a, b) => (JSON.stringify(a) < JSON.stringify(b) ? -1 : 1))

const SETS = ['closed', 'blocked', 'doubtful', 'listed', 'lagging', 'unsure', 'heldOut', 'managed', 'projectPins', 'projectMoves']
const MAPS = ['effortCaps', 'projectLevels', 'runs', 'movedBy']

function call({ facts, reg, settings }: any): Answers {
  for (const key of SETS) facts[key] = new Set(facts[key])
  for (const key of MAPS) facts[key] = new Map(facts[key])
  for (const key of ['models', 'levels', 'trustedLevels', 'aliases', 'rules']) reg[key] = new Map(reg[key])
  const world = { facts, reg: new Registry(reg), settings: { ...settings, own: new Map(settings.own) } }
  return { ...decide(world), fork: forkHeld(world), needs: needsModel(world) }
}

const AGENTS = ['architect', 'implementer', 'reviewer', 'scout', 'verifier'].map(name => `model-router:${name}`)
let base: unknown
function config({ user, project }: any): Answers {
  const { registry, held, ...rest } = build(base, user, project)
  const { rules, unnamed, ownStandard, ...tables } = registry.data
  const none = { model: null, level: null, route: null, floor: null, suggested: null }
  const flat = (table: object): Answers => Object.fromEntries(Object.entries(table).map(([k, v]) => [k, plain(v)]))
  return { ...flat(rest), held: held.map(h => [h.kind, h.name, h.reason]), newer: [isNewer(user), isNewer(project)],
    reg: { ...flat(tables), rules: [...rules].map(([name, rule]) => [name, { ...none, ...rule }]), unnamed, ownStandard } }
}

function setup({ user, project, options, env, own, sources, read, declared, claudeCode, parent, nested, sessionModel, health, region, pins, ownPins, gateway, switched, ask, call }: any): Answers {
  const built = build(base, user, project)
  const variables = new Map<string, string>(env)
  const settings = optionsOf(built.registry, options, variables, new Map(own), providerOf(variables, gateway), switched)
  const layers = Object.fromEntries(Object.entries(sources).map(([source, raw]) => [source, layerOf(raw, source === 'policy')]))
  const made = new Setup({ config: built, options: settings, layers, read, pins: new Map(pins), ownPins: new Map(ownPins), region, claudeCode, parent,
    declared: new Map(declared), nested, sessionModel, health: {
      healthy: name => !health.down.includes(name), ranOlder: name => health.older[name] ?? null, ranBehind: name => health.behind.includes(name) } })
  const { lists } = made
  const names: string[] = built.registry.names
  const each = (check: (name: string, id: string) => unknown): unknown => ask.ids.flatMap((id: string) => names.map(name => check(name, id)))
  const routed = routeCall(made, { ...call, managed: new Set(call.managed), projectPins: new Set(call.projectPins) })
  // What a run of an alias teaches, from marks that say the same as `health`.
  const place = { where: 'w', listed: 'l' }
  const marks = Object.fromEntries(names.map(n => [n, { ...(n in health.older ? { alias: { older: health.older[n], where: 'w', at: 1e6 } } : {}),
    ...(health.behind.includes(n) ? { behind: { l: 1e6 } } : {}) }]))
  const taught = records.learned(marks, made, ask.learn[0], ask.learn[1], 1e6 + 5, place)[ask.learn[0]] ?? {}
  const { agent: _a, toolInput: _t, kind: _k, last: _l, definition, ...around } = { ...call, managed: new Set<string>(call.managed), projectPins: new Set<string>(call.projectPins) }
  const define = () => definition // as the Python's own lookup is stood in for
  const top = notes.firstTop(made, { ...around, define })
  const strict = settings.delegation === 'strict'
  const started = ask.models.map((model: string) => {
    const own = new Setup({ ...made.input, parent: model, nested: false, sessionModel: model })
    const running = session.running(own, model, session.startEffort(own, model, ask.flag, false))
    return { running, old: session.isOld(own, model), ask: running && session.question(own, model, running.effort, ask) }
  })
  const shownMarks = Object.fromEntries([...names, ...health.down].map(n => [n, { ...(health.behind.includes(n) ? { ranAs: n } : {}),
    ...(health.down.includes(n) ? { until: 2e6, why: 'it failed' } : {}) }]))
  const shown = report.modelsData(made, built, shownMarks, 1e6, {}, [])
  return {
    after: { offer: after.offerAfter(made, { ...call, managed: new Set(call.managed), projectPins: new Set(call.projectPins) }, ask.wanted, ask.later),
      moved: after.movedOutside(made, call.agent, ask.ids) },
    session: started,
    report: { strongest: shown.strongest_in_use, models: shown.models.map(m => [m.model, m.last_ran_as, m.status, m.detail]),
      levels: LEVELS.map(level => report.atLevel(made, level)).map(({ model, effort, held }) => [model, held ? `${effort} (${held})` : effort]) },
    notes: nested ? null : { top: [top.top, top.line, top.judged], table: notes.tableOf(made, top), stages: notes.stagesNote(made),
      handOff: [[false, true], [true, true], [false, false], [true, false]].map(([acted, whole]) => notes.handOff(made, top, acted!, whole!)),
      refusal: strict ? [notes.refusal(false), notes.refusal(true)] : [null, null], named: notes.namedNote(made, { ...around, define }, ask.wanted, AGENTS) },
    learned: { ...(taught.alias?.at === 1e6 + 5 ? { alias: taught.alias.older } : {}),
      ...(taught.behind !== (marks[ask.learn[0]] as { behind?: object })?.behind ? { behind: 'l' in (taught.behind ?? {}) } : {}) },
    call: { ...routed, facts: Object.fromEntries(Object.entries(routed.facts).map(([key, value]) => [key, plain(value)])), run: runOf(made, routed) },
    options: { ...settings, own: sorted(settings.own) }, allow: lists.allow, deny: lists.deny, exact: lists.exact, ids: sorted(lists.ids), locked: lists.lockedEffort,
    open: plain(lists.permitted()), permits: each((n, id) => lists.permits(n, id)), permitsId: each((n, id) => lists.permitsId(n, id)),
    mapsOther: each((n, id) => lists.mapsOther(n, id)), permitsAlias: each((n, id) => lists.permitsAlias(n, id, made.near)),
    permitsTarget: each((n, id) => lists.permitsTarget(n, id, ask.given)), permitsStep: each((n, id) => lists.permitsStep(n, id, made.near, ask.given)),
    ownId: each((n, id) => lists.ownId(n, id, made.near)), listRuns: each((n, id) => lists.aliasRuns(n, id, ask.later, made.near)),
    effortCap: each((n, id) => lists.effortCap(n, id)), savedEffort: each((n, id) => lists.savedEffort(n, id)),
    ownEffort: each((n, id) => lists.savedEffort(n, id, ['project', 'local'])),
    older: sorted(made.older()), unsure: plain(made.unsure()), sendable: plain(made.sendable()), lagging: plain(made.lagging()),
    heldOut: plain(made.heldOut()), permitted: plain(made.permitted()), usable: made.usable(), runs: sorted(made.runs()), movedBy: sorted(made.movedBy()),
    projectMoves: plain(made.projectMoves()), nearFamily: made.nearFamily(), placed: [made.placed(parent), made.placed(parent, true)],
    aliasRuns: names.map(n => made.aliasRuns(n)), newestId: names.map(n => [made.newestId(n), made.newestId(n, true)]),
    runsAs: [...names, ...ask.ids].map(n => [made.runsAs(n), made.runsAs(n, { sent: false }), made.runsAs(n, { spawned: true })]),
    stepName: names.map(n => made.stepName(n, ask.cap, ask.floor)),
  }
}

/** The model health record after each of a row of results. */
function health({ steps }: any): Answers {
  let marks: any = {}
  const out = steps.map(({ do: act, name, now, ...step }: any) => {
    if (act === 'failed') marks = records.failed(marks, name, step.error, now, step.isId)
    if (act === 'ran') marks = records.ran(marks, name, step.ranAs, step.family, now, step.was)
    const seen = records.healthOf(marks, now, { where: 'w', listed: 'l' })
    return ['haiku', 'opus', 'claude-opus-5-6'].map(n => [seen.healthy(n), records.whyOut(marks, n, now), marks[n]?.fails ?? 0, marks[n]?.ranAs ?? null])
  })
  return { out }
}

function prompt({ project, text }: any): Answers {
  const { registry } = build(base, {}, project)
  return { asked: askedModel(registry, text), named: namedModel(registry, text) }
}

const REPLAY: Readonly<Record<string, (raw: any) => Answers>> = { call, config, setup, health, prompt }
const [ran, kinds] = [new Map<string, number>(), new Map<string, number>()]
let wrong = 0
for await (const line of createInterface({ input: createReadStream(process.argv[2]!) })) {
  // Python writes a number JSON has no form for as Infinity, which reads back from 1e400 as a file would hold it.
  const { kind, want, ...raw } = JSON.parse(line.replaceAll(/\bInfinity\b/g, '1e400'))
  if (kind === 'base') {
    base = raw.base
    continue
  }
  ran.set(kind, (ran.get(kind) ?? 0) + 1)
  let got: Answers
  try {
    got = REPLAY[kind]!(structuredClone(raw))
  } catch (error) {
    got = { raised: String((error as Error).stack).split('\n').slice(0, 3).join(' ') }
  }
  const off = got.raised ? ['raised'] : [...new Set([...Object.keys(want), ...Object.keys(got)])].filter(key => !isDeepStrictEqual(got[key], want[key]))
  if (!off.length) continue
  wrong += 1
  const label = `${kind}: ${off}`
  kinds.set(label, (kinds.get(label) ?? 0) + 1)
  if (kinds.get(label)! > Number(process.env.SHOW ?? 1)) continue
  console.log(`--- ${label}\n  ${JSON.stringify(raw)}`)
  for (const key of off) console.log(`  ${key}\n    py ${JSON.stringify(want[key])}\n    ts ${JSON.stringify(got[key])}`)
}
const total = [...ran.values()].reduce((a, b) => a + b, 0)
console.log(`${total} cases, ${wrong} differ`, Object.fromEntries(ran), Object.fromEntries(kinds))
process.exitCode = wrong || !total ? 1 : 0
