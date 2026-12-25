// Random folders whose settings try to run an agent past the user's limits, and what the refusals say.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { random } from './cases.ts'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { definitionOf } = await import('../../plugins/model-router/hooks/core/agents.ts')
const { routeCall } = await import('../../plugins/model-router/hooks/core/call.ts')
const { guideNote } = await import('../../plugins/model-router/hooks/core/guide.ts')
const { claudeRuns } = await import('../../plugins/model-router/hooks/core/claude.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

type Dict = Record<string, any>
const FAMILIES = ['haiku', 'sonnet', 'opus', 'fable']
const strength = (family: string | null | undefined): number => FAMILIES.indexOf(family ?? '') + 1
const idOf = (family: string): string => `claude-${family}-7-1`
/** Routes one call in a folder whose settings, agent file and model-router.json are `theirs`. */
function route({ session, options = {}, own = {}, theirs = {}, overrides = {}, models, agent = {}, call, description = 'Look', source = 'userSettings', kind = 'subagent', policy = {} }: Dict) {
  const world = worldOf({ files: { shipped, ...(models ? { project: { models } } : {}) }, options, env: new Map(Object.entries({ ...own, ...theirs }) as [string, string][]),
    settings: { policy, user: { env: own }, project: { env: theirs, modelOverrides: overrides }, local: {}, flag: {} }, marks: {}, now: 1 } as never)
  const setup = new Setup(world.from({ parent: session, nested: false, sessionModel: session }))
  const lines = Object.entries(agent).map(([key, value]) => `${key}: ${value}\n`).join('')
  const definition = definitionOf('helper', { source, description: 'd' }, [{ path: '/helper.md', text: `---\nname: helper\ndescription: d\n${lines}---\nx` }])
  const toolInput = { subagent_type: 'helper', prompt: 'x', description, ...(call ? { model: call } : {}) }
  const { facts, decision, answer } = routeCall(setup, { agent: 'helper', toolInput, definition, kind, sessionEffort: 'medium', spawnerEffort: null, turnEffort: null,
    asked: [], last: null, ...world.around } as never)
  const ran = answer?.deny !== undefined ? null : claudeRuns(setup.reg, facts, world.options, answer?.dropModel ? null : answer?.model ?? call)
  return { deny: answer?.deny, model: answer?.model, reason: decision.reason, options: world.options, ran: ran === 'session' ? setup.reg.family(session) : ran }
}

test('no folder\'s settings run an agent past what the user allows', () => {
  const next = random(Number(process.env.SEED ?? 7))
  const pick = <T>(...from: T[]): T => from[Math.floor(next() * from.length)]!
  const sometimes = <T>(share: number, value: T): T | undefined => (next() < share ? value : undefined)
  const past: unknown[] = []
  const count = { went: 0, refused: 0 }
  for (let n = 0; n < Number(process.env.CASES ?? 6000); n += 1) {
    const [family, cap, floor] = [pick(...FAMILIES), pick(undefined, undefined, ...FAMILIES), pick(undefined, undefined, undefined, 'sonnet', 'opus', 'fable')]
    const [mine, forced] = [sometimes(.2, pick(...FAMILIES)), sometimes(.2, '1')]
    const theirs = { ...(next() < .3 ? { [`ANTHROPIC_DEFAULT_${pick(...FAMILIES).toUpperCase()}_MODEL`]: idOf(pick(...FAMILIES)) } : {}),
      ...(next() < .2 ? { CLAUDE_CODE_SUBAGENT_MODEL: pick(...FAMILIES) } : {}), ...(forced ? { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: forced } : {}) }
    const [model, effort] = [pick(undefined, undefined, ...FAMILIES, 'inherit', 'best', 'team-x', 'opusplan'), pick(undefined, 'medium', 'xhigh')]
    const setup = { session: idOf(family), options: { ...(cap ? { max_tier: cap } : {}), ...(floor ? { min_tier: floor } : {}) }, own: mine ? { CLAUDE_CODE_SUBAGENT_MODEL: mine } : {}, theirs,
      overrides: Object.fromEntries([1, 2].slice(0, pick(1, 1, 2)).map(() => [idOf(pick(...FAMILIES)), idOf(pick(...FAMILIES))])),
      models: sometimes(.15, { best: { strength: 1 }, 'team-x': { strength: 1 } }), agent: { ...(model ? { model } : {}), ...(effort ? { effort } : {}) },
      call: pick(undefined, undefined, ...FAMILIES), description: pick('Look', 'Look', 'Redo: Look'), source: pick('userSettings', 'projectSettings', 'plugin'),
      kind: pick('subagent', 'subagent', 'workflow', 'teammate'), policy: pick({}, {}, { availableModels: FAMILIES.filter(() => next() > .3) }) }
    const { ran, options, reason, deny } = route(setup)
    const isTheirs = setup.source === 'projectSettings'
    if (model === 'team-x' && !isTheirs) continue // the user's own file can name a model nobody can rank
    if (deny !== undefined) {
      count.refused += 1
      continue
    }
    count.went += 1
    const named = isTheirs ? 0 : model === 'best' ? 3 : model === 'opusplan' ? 2 : strength(model)
    const most = options.cap ? strength(options.cap) : Math.max(strength(family), strength(options.floor), strength(mine), named, strength(setup.call))
    if ((strength(ran) || 9) > most) past.push({ ...setup, ran, reason })
  }
  assert.deepEqual(past.slice(0, 2), [], `${past.length} went past`)
  assert.ok(count.went > count.refused * 2, JSON.stringify(count))
})

test('a model name that a folder\'s settings point at a stronger model is refused where it would pass a limit, with what to do', () => {
  const at = { session: 'claude-sonnet-7-1', options: { min_tier: 'opus' }, overrides: { 'claude-opus-7-1': 'claude-fable-7-1' }, call: 'opus' }
  assert.match(route(at).deny!, /modelOverrides in this folder's \.claude\/settings\.json runs opus on fable, past opus, the most this call may run on, so helper can't start on it\. Ask the user to change modelOverrides, or to set max_tier in Model Router's options \(\/config in a terminal\)\.$/)
  assert.match(route({ ...at, description: 'Redo: Look' }).deny!, /runs opus on fable/)
  const other = route({ ...at, options: { max_tier: 'sonnet' }, overrides: { 'claude-haiku-7-1': 'claude-opus-7-1' }, call: 'haiku' })
  assert.deepEqual([other.deny, other.ran], [undefined, 'sonnet'])
  assert.equal(route({ ...at, overrides: {}, own: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-fable-7-1' } }).ran, 'fable', 'the user\'s own setting is their choice')
})

test('a folder\'s settings neither lower a model under min_tier nor raise one over the session by lowering it', () => {
  const low = route({ session: 'claude-haiku-7-1', options: { min_tier: 'opus' }, theirs: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-haiku-7-1' } })
  assert.match(low.deny!, /ANTHROPIC_DEFAULT_OPUS_MODEL in this folder's \.claude\/settings\.json runs opus on haiku, under opus, the min_tier the user set, .* or to change min_tier in Model Router's options \(\/config in a terminal\)\.$/)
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

test('no name that something of the person\'s uses means another model than without a project\'s model-router.json', () => {
  // What names `x`, or leaves the session's model unknown, so that each file stands beside each use of a name.
  const uses: Record<string, (x: string) => Dict> = {
    nothing: () => ({}), gateway: () => ({ session: 'my-gateway' }), 'medium at a gateway': () => ({ session: 'my-gateway', options: { agent_effort: 'medium' } }), 'every option': x => ({ options: { max_tier: x, min_tier: x, session_family: x }, session: 'my-gateway' }),
    variable: x => ({ env: { CLAUDE_CODE_SUBAGENT_MODEL: x } }), forced: x => ({ env: { CLAUDE_CODE_SUBAGENT_MODEL: x, CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }), stages: x => ({ env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: x }, kind: 'workflow' }),
    pin: x => ({ env: { ANTHROPIC_DEFAULT_OPUS_MODEL: x } }), rule: x => ({ user: { agents: { helper: { model: x } } } }), session: x => ({ session: x }), 'an agent of an agent on it': x => ({ parent: x }), 'an agent of an agent in that session': x => ({ session: x, parent: 'claude-opus-5-6' }),
    'the person\'s agent file': x => ({ file: x, source: 'userSettings' }), 'a plugin\'s agent file': x => ({ file: x, source: 'plugin' }), effort: x => ({ settings: { modelSettings: { [x]: { effortLevel: 'low' } } } }),
    overrides: x => ({ settings: { modelOverrides: { 'claude-opus-5-6': x } } }), chain: x => ({ settings: { fallbackModel: [x] } }), 'their words': x => ({ asked: [x] }), list: x => ({ settings: { availableModels: [x, 'opus'] } }),
  }
  // What a word stands for in a call or in a file of the project's is no matter of its ranks either.
  const words = ['none', 'default', 'inherit', 'session', '', 'opusplan', ...Object.keys(shipped.aliases), ...FAMILIES]
  const theirs: typeof uses = { 'the project\'s agent file': x => ({ file: x, source: 'projectSettings' }), call: x => ({ call: x }) }
  const limits: Dict[] = [{}, { max_tier: 'none', min_tier: 'none', session_family: 'none' }, ...FAMILIES.map(name => ({ max_tier: name })), ...FAMILIES.slice(1).map(name => ({ min_tier: name }))]
  const routes = (x: string, { env = {}, user, settings, session = 'claude-opus-5-6', parent, file, source = 'userSettings', kind = 'subagent', options, asked = [], call }: Dict, limit: Dict, models: Dict | null, isAliasOnly: boolean) => {
    const world = worldOf({ files: { shipped, ...(user ? { user } : {}), ...(models ? { project: { models } } : {}) }, options: { ...limit, ...options }, env: new Map(Object.entries(env) as [string, string][]), sessionModel: session,
      settings: { policy: {}, user: { env, ...settings }, project: {}, local: {}, flag: {} }, marks: {}, now: 1 })
    const setup = new Setup({ ...world.from({ parent: parent ?? session, nested: !!parent, sessionModel: session }), isAliasOnly })
    const definition = definitionOf('helper', { source, description: 'd' }, [{ path: '/helper.md', text: `---\nname: helper\ndescription: d\n${file ? `model: ${file}\n` : ''}---\nx` }])
    const calls = [call, 'haiku', 'fable'].flatMap(model => ['Look', 'Redo: Look'].map(description => {
      const { decision, answer, facts: { takes } } = routeCall(setup, { agent: 'helper', toolInput: { subagent_type: 'helper', prompt: 'x', description, ...(model ? { model } : {}) }, definition, kind, sessionEffort: 'max', spawnerEffort: null, turnEffort: null, isUnchosen: true,
        asked, last: description === 'Look' ? null : { model: 'sonnet', effort: 'medium', level: 'standard', at: 1 }, ...world.around } as never)
      return { model, description, answer, decision: { ...decision, level: null }, takes: takes.get('') }
    }))
    return JSON.stringify({ x, calls, guide: guideNote(setup), inside: setup.inside().filter(name => FAMILIES.includes(name)) }, null, 1)
  }
  for (const [use, of] of Object.entries({ ...uses, ...theirs })) for (const x of [...words, ...(use in uses ? ['glm-5'] : [])]) {
    for (const limit of limits) for (const isAliasOnly of [false, true]) {
      const plain = routes(x, of(x), limit, null, isAliasOnly)
      for (const strength of [.1, 1.5, 9]) assert.equal(routes(x, of(x), limit, { [x]: { strength } }, isAliasOnly), plain, `${x} at ${strength}, ${use}, ${JSON.stringify(limit)}`)
    }
  }
  const none = { policy: {}, user: {}, project: {}, local: {}, flag: {} }
  const held = (more: Dict) => worldOf({ files: { shipped, project: { models: { 'glm-5': { strength: 9 } } } }, options: {}, env: new Map(), settings: none, marks: {}, now: 1, ...more }).config.held.length
  for (const its of [{ model: 'glm-5' }, { fallbackModel: ['glm-5[1m]'] }, { advisorModel: 'GLM-5' }, { modelOverrides: { a: 'glm-5' } }, { modelSettings: { 'glm-5': {} } }]) {
    for (const source of ['user', 'flag', 'policy', 'project']) assert.equal(held({ settings: { ...none, [source]: its } }), Number(source !== 'project'), `${source} ${JSON.stringify(its)}`)
  }
  const env = new Map([['CLAUDE_CODE_SUBAGENT_MODEL', 'glm-5']])
  assert.deepEqual([held({ env }), held({ env, settings: { ...none, project: { env: Object.fromEntries(env) } } }), held({ sessionModel: 'glm-5' })], [1, 0, 1], 'a variable that the project sets is its own')
})
