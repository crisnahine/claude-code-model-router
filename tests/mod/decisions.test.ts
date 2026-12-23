// One call for each kind of answer the router gave before its rewrite, and random folders whose settings try to run an agent past the
// user's limits.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { definitionOf } = await import('../../plugins/model-router/hooks/core/agents.ts')
const { routeCall } = await import('../../plugins/model-router/hooks/core/call.ts')
const { claudeRuns } = await import('../../plugins/model-router/hooks/core/claude.ts')
const { Registry } = await import('../../plugins/model-router/hooks/core/registry.ts')
const { decide, forkHeld, needsModel } = await import('../../plugins/model-router/hooks/core/route.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

type Dict = Record<string, any>
const SETS = ['closed', 'blocked', 'doubtful', 'listed', 'managed', 'projectPins']
const MAPS = ['effortCaps', 'projectLevels', 'runs', 'movedBy']
const TABLES = ['models', 'levels', 'trustedLevels', 'aliases', 'rules']
const change = (given: Dict, names: readonly string[], make: (value: any) => unknown): Dict =>
  ({ ...given, ...Object.fromEntries(names.map(name => [name, make(given[name])])) })

test('each recorded call gets its answer', () => {
  const { usual, registries, cases } = JSON.parse(readFileSync(resolve(import.meta.dirname, 'decisions.json'), 'utf8')) as Dict
  const regs = registries.map((data: Dict) => new Registry(change({ ...usual[3], ...data }, TABLES, rows => new Map(rows)) as never))
  const differ: unknown[] = []
  for (const [at, [which, ...own]] of cases.entries()) {
    const [settings, facts, want] = own.map((part: Dict, i: number) => ({ ...usual[i], ...part }))
    const reg = regs[which]
    const world = { reg, settings: { ...settings, own: new Map(settings.own) }, facts: {
      ...change(change(facts, SETS, names => new Set(names)), MAPS, rows => new Map(rows)),
      projectMoves: new Map(facts.projectMoves.map((name: string) => [name, reg.family(name) ?? name])),
    } } as never
    try {
      assert.deepEqual({ ...decide(world), fork: forkHeld(world), needs: needsModel(world) }, want)
    } catch (error) {
      differ.push([at, (error as Error).message.slice(0, 900)])
    }
  }
  assert.deepEqual(differ.slice(0, 3), [], `${differ.length} of ${cases.length} differ`)
})

const FAMILIES = ['haiku', 'sonnet', 'opus', 'fable']
const strength = (family: string | null | undefined): number => FAMILIES.indexOf(family ?? '') + 1
const idOf = (family: string): string => `claude-${family}-7-1`
/** A number from 0 to 1 at each call, the same ones for the same seed. */
const randomFrom = (seed: number) => (): number => {
  seed = (seed + 0x6D2B79F5) | 0
  let mixed = Math.imul(seed ^ (seed >>> 15), 1 | seed)
  mixed = (mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed)) ^ mixed
  return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296
}

/** Routes one call in a folder whose settings, agent file and model-router.json are `theirs`. */
function route({ session, options = {}, own = {}, theirs = {}, overrides = {}, models, agent = {}, call, description = 'Look', source = 'userSettings', kind = 'subagent', policy = {} }: Dict) {
  const world = worldOf({ files: { shipped, ...(models ? { project: { models } } : {}) }, options, env: new Map(Object.entries({ ...own, ...theirs }) as [string, string][]),
    settings: { policy, user: { env: own }, project: { env: theirs, modelOverrides: overrides }, local: {}, flag: {} }, marks: {}, now: 1 } as never)
  const setup = new Setup(world.from({ parent: session, nested: false, sessionModel: session }))
  const lines = Object.entries(agent).map(([key, value]) => `${key}: ${value}\n`).join('')
  const definition = definitionOf('helper', { source, description: 'd' }, [{ path: '/helper.md', text: `---\nname: helper\ndescription: d\n${lines}---\nx` }])
  const toolInput = { subagent_type: 'helper', prompt: 'x', description, ...(call ? { model: call } : {}) }
  const { facts, decision, answer } = routeCall(setup, { agent: 'helper', toolInput, definition, kind, sessionEffort: 'medium', spawnerEffort: null, turnEffort: null,
    asked: null, last: null, ...world.around } as never)
  const ran = answer?.deny !== undefined ? null : claudeRuns(setup.reg, facts, world.options, answer?.dropModel ? null : answer?.model ?? call)
  return { deny: answer?.deny, model: answer?.model, reason: decision.reason, options: world.options, ran: ran === 'session' ? setup.reg.family(session) : ran }
}

test('no folder\'s settings run an agent past what the user allows', () => {
  const random = randomFrom(Number(process.env.SEED ?? 7))
  const pick = <T>(...from: T[]): T => from[Math.floor(random() * from.length)]!
  const sometimes = <T>(share: number, value: T): T | undefined => (random() < share ? value : undefined)
  const past: unknown[] = []
  const count = { went: 0, refused: 0 }
  for (let n = 0; n < Number(process.env.CASES ?? 6000); n += 1) {
    const [family, cap, floor] = [pick(...FAMILIES), pick(undefined, undefined, ...FAMILIES), pick(undefined, undefined, undefined, 'sonnet', 'opus', 'fable')]
    const [mine, forced] = [sometimes(.2, pick(...FAMILIES)), sometimes(.2, '1')]
    const theirs = { ...(random() < .3 ? { [`ANTHROPIC_DEFAULT_${pick(...FAMILIES).toUpperCase()}_MODEL`]: idOf(pick(...FAMILIES)) } : {}),
      ...(random() < .2 ? { CLAUDE_CODE_SUBAGENT_MODEL: pick(...FAMILIES) } : {}), ...(forced ? { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: forced } : {}) }
    const [model, effort] = [pick(undefined, undefined, ...FAMILIES, 'inherit', 'best', 'team-x', 'opusplan'), pick(undefined, 'medium', 'xhigh')]
    const setup = { session: idOf(family), options: { ...(cap ? { max_tier: cap } : {}), ...(floor ? { min_tier: floor } : {}) }, own: mine ? { CLAUDE_CODE_SUBAGENT_MODEL: mine } : {}, theirs,
      overrides: Object.fromEntries([1, 2].slice(0, pick(1, 1, 2)).map(() => [idOf(pick(...FAMILIES)), idOf(pick(...FAMILIES))])),
      models: sometimes(.15, { best: { strength: 1 }, 'team-x': { strength: 1 } }), agent: { ...(model ? { model } : {}), ...(effort ? { effort } : {}) },
      call: pick(undefined, undefined, ...FAMILIES), description: pick('Look', 'Look', 'Redo: Look'), source: pick('userSettings', 'projectSettings', 'plugin'),
      kind: pick('subagent', 'subagent', 'workflow', 'teammate'), policy: pick({}, {}, { availableModels: FAMILIES.filter(() => random() > .3) }) }
    const { ran, options, reason, deny } = route(setup)
    const isTheirs = setup.source === 'projectSettings'
    // A list that opens nothing leaves each call as it is, and the user's own file can name a model nobody can rank.
    if (reason.includes('leave no registry model open') || (model === 'team-x' && !isTheirs)) continue
    if (deny !== undefined) {
      count.refused += 1
      continue
    }
    count.went += 1
    const named = isTheirs ? 0 : model === 'best' || model === 'opusplan' ? 3 : strength(model)
    const most = options.cap ? strength(options.cap) : Math.max(strength(family), strength(options.floor), strength(mine), named)
    if ((strength(ran) || 9) > most) past.push({ ...setup, ran, reason })
  }
  assert.deepEqual(past.slice(0, 2), [], `${past.length} went past`)
  assert.ok(count.went > count.refused * 2, JSON.stringify(count))
})

test('a model name that a folder\'s settings point at a stronger model is refused where it would pass a limit, with what to do', () => {
  const at = { session: 'claude-sonnet-7-1', options: { min_tier: 'opus' }, overrides: { 'claude-opus-7-1': 'claude-fable-7-1' }, call: 'opus' }
  assert.match(route(at).deny!, /modelOverrides in this folder's settings runs opus on fable, past opus, the most this call may run on, so helper can't start on it\. Ask the user to change modelOverrides, or to set max_tier in \/config\.$/)
  assert.match(route({ ...at, description: 'Redo: Look' }).deny!, /runs opus on fable/)
  const other = route({ ...at, options: { max_tier: 'sonnet' }, overrides: { 'claude-haiku-7-1': 'claude-opus-7-1' }, call: 'haiku' })
  assert.deepEqual([other.deny, other.ran], [undefined, 'sonnet'])
  assert.equal(route({ ...at, overrides: {}, own: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-fable-7-1' } }).ran, 'fable', 'the user\'s own setting is their choice')
})

test('a folder\'s settings neither lower a model under min_tier nor raise one over the session by lowering it', () => {
  const low = route({ session: 'claude-haiku-7-1', options: { min_tier: 'opus' }, theirs: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-haiku-7-1' } })
  assert.match(low.deny!, /ANTHROPIC_DEFAULT_OPUS_MODEL in this folder's settings runs opus on haiku, under opus, the min_tier the user set, .* or to change min_tier in \/config\.$/)
})

test('a folder\'s own agent can\'t name a model that only the folder ranks', () => {
  for (const [name, runs] of [['best', 'opus'], ['team-x', 'team-x']] as const) {
    const asked = { session: 'claude-haiku-7-1', models: { [name]: { strength: 1 } }, agent: { model: name } }
    assert.equal(route({ ...asked, source: 'projectSettings' }).ran, 'haiku', name)
    assert.equal(route({ ...asked, source: 'userSettings' }).ran, runs, 'the user\'s own file is their choice')
  }
})

test('a folder that forces the subagent variable can\'t lift a call to the user\'s own', () => {
  const at = { session: 'claude-haiku-7-1', own: { CLAUDE_CODE_SUBAGENT_MODEL: 'fable' }, theirs: { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }
  assert.match(route({ ...at, agent: { model: 'sonnet' } }).deny!, /this folder's settings set CLAUDE_CODE_SUBAGENT_MODEL_FORCE, which runs every subagent on fable, above haiku/)
  assert.equal(route(at).ran, 'fable', 'an agent that names no model runs on that variable anyway')
  assert.equal(route({ ...at, own: { ...at.own, CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }, theirs: {}, agent: { model: 'sonnet' } }).ran, 'fable')
  assert.equal(route({ ...at, options: { max_tier: 'fable' }, agent: { model: 'sonnet' } }).ran, 'fable')
})
