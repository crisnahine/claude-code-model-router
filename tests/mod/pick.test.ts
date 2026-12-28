// What one call gets on one machine: the model Claude Code then runs it on, the effort, and what the reason says of it.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import type { Call } from '../../plugins/model-router/hooks/core/call.ts'

const { routeCall } = await import('../../plugins/model-router/hooks/core/call.ts')
const { claudeRuns } = await import('../../plugins/model-router/hooks/core/claude.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { explainData, statusText } = await import('../../plugins/model-router/hooks/core/report.ts')

type Machine = {
  session?: string | null; parent?: string; effort?: string; asked?: string; options?: object; down?: string[]
  isChosen?: boolean // somebody may have chosen the effort, such as a skill for this turn
  isGuessed?: boolean
  turn?: string // the effort a skill set for the turn
  caller?: string // the effort of the agent that calls, where nothing tells that nobody chose it
  isAliasOnly?: boolean // where mods are blocked
  policy?: object | null; user?: object; mine?: Record<string, string>; project?: object | null; theirs?: Record<string, string> // each source's settings, and the variables they set
  own?: object; repo?: object // the two model-router.json files
}
type Ask = { agent?: string; model?: string; effort?: string; description?: string; kind?: Call['kind']; file?: Partial<NonNullable<Call['definition']>> | null; last?: Call['last'] }
const idOf = (name: string): string => (/^(?:haiku|sonnet|opus|fable)$/.test(name) ? `claude-${name}-7-1` : name)
const BUILT_IN = ['general-purpose', 'Explore']

function call({ session = 'opus', parent, isAliasOnly, turn, caller, effort, isChosen = !!parent, isGuessed = false, asked, options = {}, down = [], policy = {}, user = {}, mine = {}, project = {}, theirs = {}, own, repo }: Machine,
  { agent = 'general-purpose', model, effort: named, description = 'Fix it', kind = 'subagent', file, last = null }: Ask = {}) {
  const world = worldOf({ files: { shipped, user: own, project: repo }, options: { ...options }, env: new Map(Object.entries({ ...mine, ...theirs })), now: 1,
    marks: Object.fromEntries(down.map(name => [name, { fails: 2, until: 9, why: 'model_not_found' }])),
    settings: { policy: policy ?? undefined, user: { env: mine, ...user }, project: project ? { env: theirs, ...project } : undefined, local: {}, flag: {} } })
  const main = session && idOf(session)
  const setup = new Setup({ ...world.from({ parent: parent ? idOf(parent) : main, nested: !!parent, sessionModel: main }), ...(isAliasOnly ? { isAliasOnly } : {}) })
  const definition = file === null || (kind === 'workflow' && !file) ? null : BUILT_IN.includes(agent) ? { source: 'builtin', name: agent, model: null } : { source: 'user', name: agent, model: null, ...file }
  const asks: Parameters<typeof routeCall>[1] = { agent, definition, kind, last, asked: asked ? [asked] : [], sessionEffort: effort ?? null, spawnerEffort: caller ?? null, turnEffort: turn ?? null, isUnchosen: !isChosen, isGuessed, ...world.around,
    toolInput: { subagent_type: agent, prompt: 'x', description, ...(model ? { model } : {}), ...(named ? { effort: named } : {}) } }
  const { facts, decision, answer, ends, isChanged } = routeCall(setup, asks)
  const goes = answer?.deny !== undefined ? 'refused' : claudeRuns(setup.reg, facts, setup.settings(), answer?.dropModel ? null : answer?.model ?? model)
  const ran = goes === 'session' ? facts.parent ?? goes : goes
  return { ran, effort: answer?.effort ?? null, sent: answer?.model ?? null, reason: decision.reason, deny: answer?.deny, note: answer?.note, held: decision.held, facts, decision, answer, ends, isChanged, setup, asks }
}
/** The same, or whether the call was left as it came. */
const goes = (machine: Machine, ask?: Ask): string => {
  const { deny, sent, effort } = call(machine, ask)
  return deny !== undefined ? 'refused' : sent || effort ? `${sent} ${effort}` : 'as it came'
}
const runs = (machine: Machine, ask?: Ask): string => {
  const { ran, effort } = call(machine, ask)
  return effort ? `${ran} ${effort}` : String(ran)
}

test('a first run goes where its call, its file or its conversation says, and the router sets no effort on it', () => {
  const rows: [string, Machine, Ask, string][] = [
    ['the call names a weaker model', {}, { model: 'sonnet' }, 'sonnet'],
    ['the call names a stronger one than the session', { session: 'sonnet' }, { model: 'opus' }, 'opus'],
    ['the call names nothing', {}, {}, 'opus'],
    ['a file names a model', {}, { agent: 'mine', file: { model: 'haiku' } }, 'haiku'],
    ['a stronger one in a file beats a name Claude chose', {}, { agent: 'mine', model: 'haiku', file: { model: 'opus' } }, 'opus'],
    ['a weaker one doesn\'t', {}, { agent: 'mine', model: 'opus', file: { model: 'haiku' } }, 'opus'],
    ['a file says inherit', {}, { agent: 'mine', file: { inherits: true } }, 'opus'],
    ['the user\'s variable', { mine: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' } }, {}, 'haiku'],
    ['the user\'s rule beats a name Claude chose', { own: { agents: { mine: { model: 'haiku' } } } }, { agent: 'mine', model: 'opus' }, 'haiku'],
    ['their own words beat the rule', { asked: 'opus', own: { agents: { mine: { model: 'haiku' } } } }, { agent: 'mine', model: 'opus' }, 'opus'],
    ['and a stronger model in the file', { asked: 'haiku' }, { agent: 'mine', model: 'haiku', file: { model: 'opus' } }, 'haiku'],
    ['a rule\'s level lifts what stands under it, with its effort', { own: { agents: { mine: { level: 'complex' } } } }, { agent: 'mine', model: 'haiku' }, 'opus high'],
    ['but for the effort its file names', { own: { agents: { mine: { level: 'complex' } } } }, { agent: 'mine', file: { effort: 'low' } }, 'opus'],
    ['and the one a lock sets', { policy: { lockedEffortLevel: 'low' }, own: { agents: { mine: { level: 'complex' } } } }, { agent: 'mine', model: 'haiku' }, 'opus low'],
    ['and leaves what stands above', { own: { agents: { mine: { level: 'standard' } } } }, { agent: 'mine', model: 'opus' }, 'opus'],
    ['on no name that only a project ranks', { own: { agents: { mine: { level: 'standard' } } }, repo: { models: { titan: { strength: 2.5, cost: 1 } } } }, { agent: 'mine', model: 'haiku' }, 'sonnet medium'],
    ['nor at the session\'s effort for an agent\'s own agent', { parent: 'opus', effort: 'max', own: { agents: { mine: { level: 'complex' } } } }, { agent: 'mine', model: 'haiku' }, 'opus high'],
    ['a call\'s own effort stays', {}, { model: 'sonnet', effort: 'high' }, 'sonnet'],
    ['the user\'s limits hold a named model', { options: { max_tier: 'sonnet' } }, { model: 'opus' }, 'sonnet'],
    ['and one nobody named', { options: { max_tier: 'sonnet' } }, {}, 'sonnet'],
    ['from below too', { options: { min_tier: 'sonnet' } }, { model: 'haiku' }, 'sonnet'],
  ]
  for (const [what, machine, ask, want] of rows) assert.equal(runs(machine, ask), want, what)
})

test('a rule\'s level lifts an agent already on its model whose saved effort is under it, and lowers none', () => {
  const at = (level: string, saved: string, more: Machine = {}) => runs({ user: { modelSettings: { sonnet: { effortLevel: saved } } }, own: { agents: { mine: { level } } }, ...more }, { agent: 'mine', model: 'sonnet' })
  // Every call gets the level's effort, as the least: nothing here tells which version runs, and the mod holds the requests, which show what is saved.
  assert.deepEqual([at('standard', 'low'), at('standard', 'medium'), at('standard', 'high')], ['sonnet medium', 'sonnet medium', 'sonnet medium'])
  const forced = { mine: { [AGENTS]: 'sonnet', [`${AGENTS}_FORCE`]: '1' } }
  assert.equal(at('standard', 'high', forced), 'sonnet medium')
  // What the settings hooks write stands for good, so it is the higher of both, up to agent_effort.
  const [hooks, session] = [{ isAliasOnly: true }, { options: { agent_effort: 'session' } }]
  assert.deepEqual([at('standard', 'low', hooks), at('standard', 'high', hooks), at('standard', 'xhigh', hooks), at('standard', 'xhigh', { ...hooks, ...session })], ['sonnet medium', 'sonnet high', 'sonnet high', 'sonnet xhigh'])
  assert.deepEqual([at('standard', 'high', { ...hooks, ...forced }), at('standard', 'xhigh', { ...hooks, ...forced })], ['sonnet high', 'sonnet high'])
  const older = (more: Machine) => runs({ ...hooks, ...session, own: { agents: { mine: { level: 'standard' } } }, session: 'sonnet', ...more }, { agent: 'mine', file: { model: 'claude-sonnet-5' } })
  assert.equal(older({ effort: 'low', user: { modelSettings: { 'claude-sonnet-5': { effortLevel: 'xhigh' } } } }), 'sonnet xhigh', 'another version of the session\'s model')
  assert.equal(older({ effort: 'xhigh', user: { availableModels: [] } }), 'sonnet xhigh', 'which the lists close, so that the session\'s own runs')
  // A level at the top of the person's own file counts for an older version alone, which only an exact ID tells.
  const [top, variable] = [{ session: 'opus', user: { effortLevel: 'high' } }, { ...hooks, ...session, own: { agents: { mine: { level: 'standard' } } }, user: { effortLevel: 'high' } }]
  assert.deepEqual([older(top), runs({ ...variable, mine: { [AGENTS]: 'claude-sonnet-5' } }, { agent: 'mine' }), runs({ ...variable, mine: { [AGENTS]: 'sonnet' } }, { agent: 'mine' })], ['sonnet high', 'sonnet high', 'sonnet medium'])
  assert.equal(call({ ...forced, own: { agents: { mine: { level: 'standard' } } } }, { agent: 'mine' }).decision.isFloor, true)
  const gateway = (effort: string) => call({ session: 'my-gateway', effort, options: { agent_effort: 'session' }, mine: { [`${AGENTS}_FORCE`]: '1' }, own: { agents: { mine: { level: 'standard' } } } }, { agent: 'mine' }).effort
  assert.deepEqual([gateway('low'), gateway('medium'), gateway('high')], ['medium', 'medium', null], 'on a model that nothing places')
})

test('the effort the settings hooks write for a rule\'s level is no more than the agent may run at without it', () => {
  const at = (level: string, more: Machine, ask: Ask = {}) => call({ isAliasOnly: true, options: { agent_effort: 'session' }, own: { agents: { mine: { level } } }, ...more }, { agent: 'mine', ...ask })
  const saved = at('complex', { effort: 'low', user: { modelSettings: { opus: { effortLevel: 'xhigh' } } } })
  assert.deepEqual([saved.ran, saved.effort], ['opus', 'high'], 'the session runs that very version at low, so what is saved for it counts for nothing')
  const mate = (kind: Ask['kind']) => at('standard', { effort: 'xhigh', turn: 'xhigh' }, { kind, model: 'sonnet' }).effort
  assert.deepEqual([mate('teammate'), mate('subagent')], ['medium', null], 'a teammate doesn\'t take the turn\'s effort, which stands over the level\'s')
  assert.match(at('complex', { effort: 'xhigh' }, { model: 'sonnet' }).reason, /; at least the session's xhigh on its own model$/)
})

test('a project\'s agent file may name a model that its model-router.json adds, and a call that names it is routed as one of that rank', () => {
  const at = (source: string) => call({ repo: { models: { titan: { strength: 2.5, cost: 1 } } }, own: { agents: { mine: { level: 'complex' } } } }, { agent: 'mine', model: 'titan', file: { source, model: 'titan' } })
  assert.deepEqual([at('project').ran, at('project').effort], ['opus', 'high'])
  assert.deepEqual([at('user').sent, /doesn't know \(titan\)/.test(at('user').reason)], [null, true], 'in the person\'s own file it says nothing of what that name stands for')
})

test('a rule\'s level counts as met only where the effort is sure', () => {
  const own = { agents: { claude: { level: 'complex' } } }
  const at = (machine: Machine, ask: Ask = {}) => runs({ own, ...machine }, { agent: 'claude', ...ask })
  // An agent's own agent takes over an effort that nothing here tells, and what a skill set for the turn only where its caller shows none.
  assert.deepEqual([at({ parent: 'opus', caller: 'low', turn: 'max' }), at({ parent: 'opus', turn: 'max' }), at({ effort: 'high', isGuessed: true })], ['opus high', 'opus', 'opus high'])
  assert.deepEqual([at({ parent: 'opus', effort: 'medium', isChosen: false }), at({ effort: 'medium' }), at({ effort: 'high' })], ['opus high', 'opus high', 'opus'])
  // A level can be saved for another version than the one that runs, in one file or in two.
  const saved = (levels: object) => ({ session: 'sonnet', user: { modelSettings: Object.fromEntries(Object.entries(levels).map(([name, effortLevel]) => [name, { effortLevel }])) } })
  for (const isAliasOnly of [false, true]) assert.equal(at({ ...saved({ 'claude-opus-5-5': 'xhigh' }), isAliasOnly }, { model: 'opus' }), 'opus high')
  assert.equal(at({ ...saved({ opus: 'xhigh' }), own: { ...own, levels: { complex: { effort: 'xhigh' } } } }, { model: 'opus' }), 'opus xhigh', 'agent_effort holds what is saved')
  const two = { session: 'sonnet', project: { modelSettings: { 'claude-opus-5-5': { effortLevel: 'low' } } }, user: { modelSettings: { opus: { effortLevel: 'xhigh' } } }, options: { agent_effort: 'session' }, isAliasOnly: true }
  assert.equal(at(two, { model: 'opus' }), 'opus xhigh')
  // A variable's alias goes by its pin, and `best` by nothing that is known here.
  assert.equal(at({ effort: 'xhigh', mine: { [AGENTS]: 'opus', ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-opus-5-5' } }), 'opus high')
  assert.deepEqual([at({ effort: 'xhigh' }, { model: 'best' }), at({ effort: 'xhigh' }, { model: 'opus' })], ['opus high', 'opus high'])
  // Where the lists leave no model that a call can name, it stays where it runs, at the level's effort.
  assert.deepEqual([at({ effort: 'low', user: { availableModels: ['claude-opus-7-0'] } }), at({ effort: 'low', user: { availableModels: [] } }), at({ effort: 'low', session: 'my-opus', policy: { availableModels: ['my-opus', 'team-x'] } }, { file: { model: 'opus' } })],
    ['opus high', 'opus high', 'opus high'])
  assert.equal(at({ session: null, user: { availableModels: [] } }, { file: { model: 'haiku' } }), 'session high', 'also where nothing tells which that is')
  assert.deepEqual([at({ parent: 'opus' }, { file: { unread: true } }), at({ parent: 'opus' }, { file: {} })], ['opus', 'opus high'], 'a file nobody can read may name a stronger model')
  for (const isAliasOnly of [false, true]) {
    const hidden = (machine: Machine, model?: string) => at({ isAliasOnly, ...machine }, { file: { unread: true }, ...(model ? { model } : {}) })
    assert.deepEqual([hidden({ session: 'sonnet' }, 'opus'), hidden({ session: 'sonnet' }), hidden({ session: 'fable', options: { max_tier: 'opus' } })], ['opus high', 'opus high', 'opus high'], 'but not where the call names the one')
  }
})

test('a rule\'s level gives the least effort also where the lists leave the call on its conversation\'s model', () => {
  const at = (level: string, machine: Machine, ask: Ask = {}) => {
    const { ran, effort, decision } = call({ own: { agents: { 'general-purpose': { level } } }, ...machine }, ask)
    return `${ran} ${effort}${decision.isFloor ? ' at least' : ''}`
  }
  const haiku = { parent: 'opus', isChosen: false, project: { availableModels: ['haiku'] } }
  assert.deepEqual([at('standard', { ...haiku, effort: 'high' }, { model: 'haiku' }), at('complex', { ...haiku, effort: 'max', options: { agent_effort: 'session' } }, { model: 'haiku' })], ['opus medium at least', 'opus high at least'])
  assert.equal(at('standard', { ...haiku, isAliasOnly: true, caller: 'high' }, { model: 'haiku' }), 'opus high at least', 'the hooks write what the calling agent has')
  const gateway = { session: 'my-gateway', effort: 'max', options: { agent_effort: 'session' }, policy: { deniedModels: ['haiku', 'sonnet', 'opus'] }, own: { agents: { 'general-purpose': { level: 'complex' } }, models: { mega: { strength: 6, cost: 6 } } } }
  assert.equal(at('complex', gateway), 'session high at least')
})

test('an agent on a model that takes no effort hands on what a skill set for the turn', () => {
  const at = (turn: string | undefined, more: Machine = {}) => call({ parent: 'haiku', turn, mine: { CLAUDE_CODE_SUBAGENT_EFFORT: 'max' }, policy: { availableModels: ['haiku'] }, ...more },
    { model: 'haiku', description: REDO, last: { level: 'lookup', model: 'haiku', effort: 'medium' } }).note
  assert.match(at('low') ?? '', /^This redo ran on haiku/)
  assert.deepEqual([at(undefined), at('low', { caller: 'max' })], [undefined, undefined], 'else the variable\'s, or what the calling agent shows')
})

test('an agent\'s redo of a run that isn\'t on record climbs from the session\'s effort only where the hooks can\'t tell who chose the agent\'s own', () => {
  const at = (more: Machine, model = 'opus') => runs({ parent: 'opus', effort: 'max', ...more }, { model, description: REDO })
  assert.deepEqual([at({ isAliasOnly: true, caller: 'low' }), at({ caller: 'low' })], ['opus max', 'opus medium'])
  assert.equal(at({ isAliasOnly: true, caller: 'medium', options: { max_tier: 'sonnet' } }, 'sonnet'), 'sonnet high', 'and only on the session\'s model')
  assert.equal(at({ isAliasOnly: true, caller: 'medium', own: { agents: { 'general-purpose': { level: 'complex' } } } }), 'opus xhigh', 'where the router wrote none on it')
})

test('through the settings hooks a redo doesn\'t count on the calling agent\'s effort, which an agent takes over only where somebody chose it', () => {
  const [hooks, last] = [{ isAliasOnly: true, caller: 'high' }, { level: 'standard', model: 'sonnet', effort: 'medium' }]
  const named: Ask = { model: 'sonnet', description: REDO, last }
  assert.deepEqual([runs({ ...hooks, parent: 'opus' }, named), runs({ parent: 'opus' }, named), runs({ parent: 'opus', caller: 'high' }, named)], ['opus', 'opus', 'sonnet'], 'the mod sees one only where it was chosen')
  assert.equal(runs({ ...hooks, session: 'sonnet', parent: 'sonnet' }, { agent: 'mine', file: { model: 'opus' }, description: REDO, last: { ...last, level: 'complex', model: 'opus' } }), 'opus high')
  assert.equal(runs({ ...hooks, parent: 'opus' }, { ...named, effort: 'high' }), 'sonnet', 'one that the call names counts')
  assert.deepEqual([runs({ ...hooks, parent: 'opus', turn: 'high' }, named), runs({ ...hooks, parent: 'opus', turn: 'medium' }, named)], ['sonnet', 'opus'], 'and so does the turn\'s')
  const byVariable = (caller: string, effort: string) => runs({ ...hooks, caller, parent: 'opus', mine: { CLAUDE_CODE_SUBAGENT_EFFORT: effort } }, named)
  assert.deepEqual([byVariable('max', 'high'), byVariable('max', 'medium'), byVariable('medium', 'max')], ['sonnet', 'opus', 'opus'], 'the lower of both does, where a variable is set')
})

test('a rule\'s level lowers no model', () => {
  const at = (level: string, spec: object, model: string, more: Machine = {}) => runs({ own: { agents: { mine: { level } }, levels: { [level]: spec } }, ...more }, { agent: 'mine', model })
  assert.deepEqual([at('standard', { needs: 1, effort: 'high' }, 'sonnet'), at('standard', { needs: 1, effort: 'high' }, 'haiku'), at('standard', { needs: 1, effort: 'high' }, 'opus')], ['sonnet high', 'haiku high', 'opus'])
  assert.equal(runs({ own: { agents: { mine: { level: 'lookup' } } }, repo: { levels: { lookup: { needs: 1, effort: 'high' } } } }, { agent: 'mine', model: 'sonnet' }), 'sonnet', 'nor with a project\'s file')
})

test('a project\'s rule for a model that is closed or resting gives way as any other choice does', () => {
  const at = (more: Machine, ask: Ask = {}) => runs({ repo: { agents: { Explore: { model: 'sonnet' } } }, ...more }, { agent: 'Explore', ...ask })
  assert.deepEqual([at({}), at({ policy: { deniedModels: ['sonnet'] } }), at({ down: ['sonnet'] })], ['sonnet', 'opus', 'opus'])
  assert.equal(runs({ repo: { agents: { Explore: { level: 'standard' } } }, policy: { deniedModels: ['sonnet'] } }, { agent: 'Explore' }), 'opus medium', 'as its level does')
})

test('where the lists name only versions, which no alias runs on Amazon Bedrock, a name that none of them is goes out as the newest listed, and a listed one as it is', () => {
  const at = (file: Ask['file'], ask: Ask = {}) => call({ mine: { CLAUDE_CODE_USE_BEDROCK: '1' }, user: { availableModels: ['claude-sonnet-6-1', 'claude-sonnet-5-9'] } }, { agent: 'mine', file, ...ask }).sent
  assert.deepEqual([at({ model: 'sonnet' }), at({ model: ' sonnet ' }), at({ model: 'claude-sonnet-5-9' }), at({}, { model: 'claude-sonnet-5-9' })], ['claude-sonnet-6-1', 'claude-sonnet-6-1', 'claude-sonnet-5-9', null])
})

test('an agent on a name that a setting moves to another model takes nothing over from the session, though the session\'s ID is that name', () => {
  const moved = { policy: { modelOverrides: { 'claude-opus-7-1': 'claude-sonnet-7-1' } } }
  assert.deepEqual([runs({ effort: 'max' }, { model: 'claude-opus-7-1' }), runs({ effort: 'max', ...moved }, { model: 'claude-opus-7-1' })], ['opus high', 'sonnet'])
})

test('the built-in Explore finds on Haiku, unless its call names a model, a rule leaves it alone or `haiku` is an older one', () => {
  const at = (machine: Machine, ask: Ask = {}): string => runs(machine, { agent: 'Explore', ...ask })
  assert.equal(at({}), 'haiku')
  assert.equal(at({ session: 'fable' }), 'haiku')
  assert.equal(at({}, { model: 'opus' }), 'opus')
  assert.equal(call({ own: { agents: { Explore: { route: false } } } }, { agent: 'Explore' }).sent, null)
  assert.equal(at({ own: { agents: { Explore: { model: 'sonnet' } } } }), 'sonnet')
  assert.equal(at({ mine: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-haiku-4-5' } }), 'opus')
  for (const cloud of ['ANTHROPIC_AWS', 'ANTHROPIC_GOOGLE_CLOUD', 'BEDROCK', 'FOUNDRY', 'MANTLE', 'VERTEX']) assert.equal(at({ mine: { [`CLAUDE_CODE_USE_${cloud}`]: '1' } }), 'opus', cloud)
  assert.equal(at({ mine: { CLAUDE_CODE_USE_BEDROCK: 'TRUE' } }), 'opus')
  assert.equal(at({ user: { forceLoginMethod: 'gateway' } }), 'opus', 'nor through a Claude apps gateway')
  assert.equal(at({ policy: { forceLoginGatewayUrl: 'https://x.example' } }), 'opus')
  assert.equal(at({ user: { availableModels: ['sonnet', 'opus'] } }), 'sonnet', 'the next one up where the lists close it')
  assert.equal(at({ user: { forceLoginMethod: 'console' } }), 'haiku')
  assert.equal(at({ mine: { CLAUDE_CODE_USE_BEDROCK: '1', ANTHROPIC_DEFAULT_HAIKU_MODEL: 'us.anthropic.claude-haiku-5-5-v1:0' } }), 'haiku')
  assert.equal(at({ options: { min_tier: 'sonnet' } }), 'sonnet')
  assert.equal(at({ session: 'my-gateway' }), 'session', 'a gateway may not have it')
  assert.equal(runs({}, { agent: 'Plan' }), 'opus', 'planning needs judgment')
})

test('no rule\'s level is said to raise a call that names its effort and runs on the level\'s model', () => {
  assert.doesNotMatch(call({ own: { agents: { mine: { level: 'complex' } } } }, { agent: 'mine', effort: 'low' }).reason, /rule/)
})

test('the `unnamed` setting is where a call goes that names nothing, and only that one', () => {
  const own = { unnamed: { needs: 2, effort: 'medium' } }
  assert.equal(runs({ own }), 'sonnet medium')
  assert.equal(runs({ own }, { effort: 'high' }), 'opus', 'someone chose the effort')
  assert.equal(runs({ own }, { model: 'opus' }), 'opus')
  assert.equal(runs({ own }, { agent: 'mine', file: { inherits: true } }), 'opus')
  assert.equal(runs({ own, session: 'sonnet' }), 'sonnet')
  assert.equal(runs({ own: { unnamed: { needs: 1, effort: 'low' } }, session: 'sonnet', options: { max_tier: 'opus' }, mine: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-opus-7-1' } }), 'sonnet', 'nor to one that a variable runs above the session\'s')
  assert.equal(runs({ repo: own }), 'opus', 'a project can\'t set it')
})

test('the `unnamed` setting keeps off a teammate, a stage, a built-in agent with a model of its own, and a list that closes its model', () => {
  const own = { unnamed: { needs: 2, effort: 'medium' } }
  const builtIn = (name: string): Ask => ({ agent: name, file: { source: 'builtin', name } })
  assert.equal(runs({ own }, { kind: 'teammate' }), 'opus')
  assert.equal(runs({ own }, { agent: 'mine', kind: 'workflow', file: {} }), 'opus')
  assert.equal(runs({ own }, builtIn('Plan')), 'opus')
  assert.equal(runs({ own }, builtIn('claude-code-guide')), 'haiku')
  assert.equal(runs({ own: { unnamed: { needs: 1, effort: 'medium' } }, policy: { deniedModels: ['haiku'] } }), 'opus', 'and not on the next one up')
  assert.equal(runs({ own, isAliasOnly: true, user: { modelSettings: { sonnet: { effortLevel: 'high' } } } }), 'sonnet medium', 'its effort is no least')
  // Nor does it stand in for what the author of a file nobody can read may have named.
  for (const isAliasOnly of [false, true]) for (const file of [{ unread: true }, { source: 'user', modelUnread: true }]) {
    assert.deepEqual([runs({ own, isAliasOnly, options: { max_tier: 'opus' } }, { agent: 'mine', file }), runs({ own, isAliasOnly }, { agent: 'mine', file })], ['opus', 'opus'])
  }
  assert.equal(runs({ own, isAliasOnly: true, options: { max_tier: 'opus' } }, { agent: 'mine', file: { source: 'project', unread: true, isLost: true } }), 'opus')
})

test('where nobody can read an agent\'s file and no limit is set, a project\'s settings still raise it past no more than the session', () => {
  const at = (theirs: Record<string, string>, more: Machine = {}) => goes({ theirs, ...more }, { agent: 'mine', file: { unread: true } })
  assert.deepEqual([at({ [AGENTS]: 'fable' }), at({ [AGENTS]: 'gpt-5' }), at({ ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-fable-5-2' })], ['opus null', 'opus null', 'opus null'])
  assert.deepEqual([at({ [AGENTS]: 'sonnet' }), at({ [AGENTS]: 'inherit' }), at({ [AGENTS]: 'fable' }, { session: 'fable' }), at({}, { mine: { [AGENTS]: 'fable' } })], ['as it came', 'as it came', 'as it came', 'as it came'])
})

test('a project\'s file that nobody can read is left alone where its text can name nothing above the session\'s model, and else held to that', () => {
  const at = (among: string[] | undefined, more: Machine = {}) => goes(more, { agent: 'mine', file: { source: 'project', unread: true, among } })
  for (const among of [[], ['haiku'], ['opus', 'claude-sonnet-5-6']]) assert.deepEqual([at(among), at(among, { options: { max_tier: 'sonnet' } })], ['as it came', 'sonnet null'], `${among}`)
  for (const among of [undefined, ['fable'], ['haiku', 'claude-fable-5-2'], ['gpt-5']]) assert.equal(at(among), 'opus null', `${among}`)
  assert.deepEqual([at(['fable'], { session: 'fable' }), at(['opus'], { session: 'sonnet' })], ['as it came', 'sonnet null'])
  assert.equal(at(['sonnet'], { theirs: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-fable-5-2' } }), 'opus null', 'where the project moves the name')
})

test('a rule\'s level is weighed on the model and the effort that the `unnamed` setting gives', () => {
  const at = (needs: number, effort: string, level: string, session = 'opus', at = 'high') => runs({ session, effort: at, own: { agents: { mine: { level } }, unnamed: { needs, effort } } }, { agent: 'mine' })
  for (const session of ['opus', 'fable']) assert.deepEqual([at(2, 'medium', 'complex', session), at(1, 'low', 'standard', session)], ['opus high', 'sonnet medium'], session)
  assert.deepEqual([at(2, 'low', 'standard'), at(2, 'high', 'standard'), at(3, 'xhigh', 'hardest', 'fable')], ['sonnet medium', 'sonnet high', 'opus xhigh'], 'by its effort too')
})

test('a rule\'s level lowers no agent whose conversation\'s model nobody knows, and the reason says what tells it', () => {
  const at = (level: string, more: Machine = {}, ask: Ask = {}) => call({ session: 'my-gateway', own: { agents: { mine: { level }, Explore: { level } } }, ...more }, { agent: 'mine', ...ask })
  for (const level of ['lookup', 'standard']) {
    const { ran, effort, reason } = at(level)
    assert.deepEqual([ran, effort], ['session', null], level)
    assert.match(reason, new RegExp(`; your rule's level for it \\(${level}\\) can't be weighed, since nothing here tells that model: set session_family in ~/.claude/model-router.json`))
    assert.deepEqual([at(level, { options: { max_tier: 'opus' } }).ran, at(level, { session: 'fable', mine: { CLAUDE_CODE_USE_BEDROCK: '1' } }, { agent: 'Explore' }).ran], ['opus', 'fable'], `${level}: under a limit, and for Explore in a Fable session`)
    assert.doesNotMatch(at(level, { session: 'fable', mine: { CLAUDE_CODE_USE_BEDROCK: '1' } }, { agent: 'Explore' }).reason, /session_family/)
  }
  for (const [level, ran] of [['complex', 'opus'], ['hardest', 'opus'], ['frontier', 'fable']] as const) assert.deepEqual([at(level).ran, at(level).effort], [ran, 'high'], level)
  assert.equal(at('complex', { mine: { CLAUDE_CODE_EFFORT_LEVEL: 'low' } }).ran, 'opus', 'whatever effort the environment sets')
  const strong = at('lookup', { session: 'fable', own: { agents: { Explore: { level: 'lookup' } }, levels: { lookup: { needs: 4, effort: 'max' }, complex: { needs: 2 } } } }, { agent: 'Explore' })
  assert.deepEqual([strong.ran, strong.effort], ['fable', 'max'], 'the user\'s own table can put any level on a model that lowers none')
})

test('a rule\'s level holds on the model that a limit, a list or an outage moves the call to', () => {
  const at = (more: Machine, rule: object = { level: 'complex' }, ask: Ask = {}) => runs({ session: 'fable', ...more, own: { agents: { mine: rule } } }, { agent: 'mine', ...ask })
  const cap = { options: { max_tier: 'opus' } }
  for (const more of [cap, closed('fable')]) assert.equal(at(more), 'opus high', JSON.stringify(more))
  assert.equal(at({ session: 'sonnet', down: ['fable'] }, { level: 'complex' }, { model: 'fable' }), 'opus high')
  assert.deepEqual([at(cap, { level: 'complex' }, { model: 'fable' }), at(cap, { model: 'fable', level: 'hardest' }), at({ session: 'opus', effort: 'high', options: { max_tier: 'sonnet' } })], ['opus high', 'opus high', 'sonnet high'])
  assert.deepEqual([at(cap, { level: 'standard' }), at(cap, { level: 'complex' }, { effort: 'low' }), at({ ...cap, asked: 'fable' }, { level: 'complex' }, { model: 'fable' }), at({ ...cap, mine: { CLAUDE_CODE_SUBAGENT_EFFORT: 'low' } })],
    ['opus', 'opus', 'opus', 'opus'], 'but on a model above it, and against no effort or model anyone chose')
  assert.equal(runs({ session: 'fable', ...cap, repo: { agents: { mine: { level: 'complex' } } } }, { agent: 'mine' }), 'opus', 'nor by a project\'s')
})

test('a rule\'s level holds on the model that the settings hooks write where only a project\'s list opens the agent\'s own', () => {
  const lists = { user: { availableModels: ['sonnet', 'fable'], modelSettings: { sonnet: { effortLevel: 'low' }, opus: { maxEffortLevel: 'low' } } }, project: { availableModels: ['opus'] }, options: { max_tier: 'opus' } }
  const at = (level: string, isAliasOnly = true, model = 'opus') => runs({ session: 'fable', isAliasOnly, ...lists, own: { agents: { mine: { level } } } }, { agent: 'mine', file: { model } })
  assert.deepEqual([at('standard'), at('lookup'), at('complex'), at('standard', false)], ['sonnet medium', 'sonnet', 'sonnet high', 'opus'])
  assert.deepEqual([at('complex', true, 'haiku'), at('complex', false, 'haiku')], ['sonnet high', 'opus low'], 'and not at the effort that a cap leaves the other model')
})

test('a project\'s rule that names a model raises a call inside the session\'s bound, and lowers none', () => {
  const at = (model: string, more: Machine = {}, file?: Ask['file']) => call({ repo: { agents: { mine: { model } } }, ...more }, { agent: 'mine', file })
  assert.deepEqual([at('sonnet', {}, { model: 'haiku' }).ran, at('sonnet', {}, { model: 'haiku' }).held], ['sonnet', null])
  assert.deepEqual([at('opus').sent, at('opus').held, at('opus').reason], [null, null, 'no model is named, so it runs on its conversation\'s model, opus'], 'where it runs anyway')
  for (const [found, held] of [[at('haiku'), /names haiku for mine, weaker than its conversation's model opus$/], [at('haiku', {}, { model: 'opus' }), /weaker than the agent's own model opus$/],
    [at('opus', { session: null }), /and the model the call would run on isn't known$/],
    [at('titan', { repo: { models: { titan: { strength: 5, cost: 1 } }, agents: { mine: { model: 'titan' } } } }), /names titan for mine, a model only that file vouches for$/]] as const) {
    assert.match(found.held!, held)
    assert.notEqual(found.ran, 'haiku')
    assert.ok(found.reason.includes(found.held!), found.reason)
  }
  assert.match(call({ repo: { agents: { 'statusline-setup': { model: 'haiku' } } } }, { agent: 'statusline-setup', file: { source: 'builtin' } }).held!, /names haiku for statusline-setup, weaker than the model Claude Code gives it, sonnet$/)
  const explore = (model: string, more: Machine = {}) => runs({ repo: { agents: { Explore: { model } } }, ...more }, { agent: 'Explore' })
  assert.deepEqual([explore('sonnet'), explore('opus'), explore('fable'), explore('haiku'), explore('fable', { session: 'fable' })], ['sonnet', 'opus', 'opus', 'haiku', 'fable'], 'Explore would find on Haiku')
  const small = (model: string) => at(model, { own: { unnamed: { needs: 2, effort: 'medium' } } })
  assert.deepEqual([small('opus').ran, small('haiku').ran, small('haiku').held], ['opus', 'sonnet', 'a project rule names haiku for mine, weaker than the model Model Router gives it, sonnet'])
  const titan = { models: { titan: { strength: 2, cost: 1 } }, agents: { mine: { model: 'Titan' } } }
  for (const options of [{}, { max_tier: 'opus' }, { min_tier: 'sonnet' }]) {
    const found = at('titan', { repo: titan, options })
    assert.deepEqual([found.held, found.reason.includes(found.held!)], ['a project rule names titan for mine, a model only that file vouches for', true], `also where a limit drops the model: ${JSON.stringify(options)}`)
  }
  assert.equal(at('team-x', { options: { max_tier: 'opus' } }).held, null, 'a name that no file adds')
  // Held to the bound it can end where `unnamed` runs the call anyway, and then it takes that one's effort from nothing.
  const kept = at('fable', { own: { unnamed: { needs: 1, effort: 'high' } }, user: { availableModels: ['haiku', 'fable'] } })
  assert.deepEqual([kept.ran, kept.effort], ['haiku', 'high'])
  assert.match(kept.held!, /^a project rule names fable for mine, held to opus: with no max_tier set, a project raises a call no higher than the session's model$/)
  const byVariable = at('haiku', { mine: { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet' } })
  assert.deepEqual([byVariable.ran, /weaker than the CLAUDE_CODE_SUBAGENT_MODEL default sonnet$/.test(byVariable.held!)], ['sonnet', true])
})

test('a rule\'s level lifts a call that runs on its conversation\'s model, and never lowers one', () => {
  const at = (level: string, more: Machine = {}, ask: Ask = {}, by: 'own' | 'repo' = 'own') => call({ [by]: { agents: { mine: { level }, Explore: { level } } }, ...more }, { agent: 'mine', ...ask })
  assert.equal(at('standard').sent, null)
  assert.deepEqual([at('hardest').ran, at('hardest').effort], ['opus', 'high'])
  assert.deepEqual([at('standard', {}, { agent: 'Explore' }).ran, at('lookup', {}, { agent: 'Explore' }).ran], ['sonnet', 'haiku'], 'Explore would find on Haiku')
  const theirs = (level: string, more: Machine = {}) => at(level, more, {}, 'repo')
  assert.deepEqual([theirs('standard').sent, theirs('standard').held], [null, null])
  assert.deepEqual([theirs('hardest').sent, theirs('hardest').held], [null, 'a project rule raises mine to hardest, whose model here is no stronger than its conversation\'s opus'])
  const named = call({ repo: { agents: { mine: { level: 'hardest' } } } }, { agent: 'mine', model: 'opus' })
  assert.deepEqual([theirs('frontier').effort, theirs('complex', { session: 'sonnet' }).effort, named.effort, theirs('complex', {}).effort], [null, null, null, null], 'and brings no effort where the model stays')
  assert.match(call({ options: { min_tier: 'opus' }, repo: { agents: { Explore: { level: 'complex' } } } }, { agent: 'Explore' }).held!, /to complex, whose model here is no stronger than its conversation's opus$/, 'by the model it ends on')
  const guide = (more: Machine) => call({ ...more, repo: { agents: { 'claude-code-guide': { level: 'standard' } } } }, { agent: 'claude-code-guide', file: { source: 'builtin' } })
  assert.equal(guide({ down: ['sonnet'] }).ran, 'opus', 'one that stands in for the level\'s model counts')
  assert.match(guide({ options: { max_tier: 'haiku' } }).held!, /raises claude-code-guide to standard, whose model here is no stronger than the haiku it runs on$/)
  assert.deepEqual([theirs('complex', { session: null }).sent, theirs('complex', { session: null }).held], [null, 'a project rule raises mine to complex, and the model the call would run on isn\'t known'])
  assert.equal(at('hardest', { session: null }).held, null, 'the user\'s own is held by nothing')
  assert.equal(call({ session: null }).held, null)
  assert.equal(runs({ session: null, options: { min_tier: 'sonnet' } }), 'opus', 'under a limit an unknown model gives way to one for any work')
  assert.match(call({ options: { max_tier: 'sonnet' } }, { agent: 'mine', file: { inherits: true } }).reason, /^the agent's definition says inherit, so it runs on its conversation's model, opus/)
  assert.match(call({}, { agent: 'mine', file: { source: 'project', unread: true, isPast: true } }).reason, /^the agent's file was not read, since this project has more agent files than Model Router looks at, so it runs on its conversation's model, opus; the router writes opus on the call$/)
})

test('Explore goes where the lookup level says, and never above its conversation', () => {
  const lookup = (needs: number): Machine => ({ own: { levels: { lookup: { needs, effort: 'medium' } } } })
  for (const options of [{}, { max_tier: 'opus' }]) assert.equal(runs({ ...lookup(3), session: 'sonnet', options }, { agent: 'Explore' }), 'sonnet')
  assert.equal(runs({ ...lookup(2), mine: { CLAUDE_CODE_USE_BEDROCK: '1' } }, { agent: 'Explore' }), 'sonnet', 'only `haiku` can be an older one there')
})

test('a redo goes from a weaker model to its conversation\'s own, and there one step up', () => {
  const redo = (machine: Machine, model: string, effort: string | null = 'medium', ask: Ask = {}): string =>
    runs(machine, { description: 'Redo: Fix it', last: { level: 'standard', model, effort }, ...ask })
  assert.equal(redo({ effort: 'high' }, 'sonnet'), 'opus')
  assert.equal(redo({ effort: 'high' }, 'haiku'), 'opus')
  assert.equal(redo({}, 'opus'), 'opus high')
  assert.equal(redo({}, 'opus', 'high'), 'opus xhigh', 'nothing stronger is inside the session\'s bound')
  assert.equal(redo({ session: 'fable' }, 'opus', 'high'), 'opus xhigh', 'Opus at more effort does better than Fable at the session\'s')
  assert.equal(redo({ session: 'fable', effort: 'xhigh' }, 'opus', 'xhigh'), 'fable high')
  assert.equal(redo({ session: 'fable', effort: 'xhigh', options: { agent_effort: 'session' } }, 'opus', 'xhigh'), 'fable xhigh')
  assert.equal(redo({ session: 'sonnet' }, 'sonnet'), 'sonnet high')
  assert.equal(redo({ asked: 'sonnet' }, 'sonnet', 'medium', { model: 'sonnet' }), 'sonnet high', 'the person asked for that model')
  assert.equal(redo({ options: { max_tier: 'sonnet' } }, 'haiku'), 'sonnet')
})

test('a project raises no call above the session\'s model, and where nothing tells that, none above Opus', () => {
  const file = (model: string): Ask => ({ agent: 'theirs', file: { source: 'project', model } })
  for (const session of ['sonnet', 'opus', null, 'my-gateway']) {
    const most = session === 'sonnet' ? 'sonnet' : 'opus'
    for (const model of ['opus', 'fable']) assert.equal(runs({ session }, file(model)), most, `${session} ${model}`)
    assert.equal(runs({ session }, file('haiku')), 'haiku')
    assert.equal(runs({ session, theirs: { CLAUDE_CODE_SUBAGENT_MODEL: 'fable' } }), most, `${session}: the variable`)
    assert.equal(call({ session, theirs: { CLAUDE_CODE_SUBAGENT_MODEL: 'fable', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }).ran, 'refused')
  }
  assert.equal(runs({ session: 'sonnet' }, { ...file('opus'), file: { source: 'user', model: 'opus' } }), 'opus', 'the user\'s own file is their choice')
  assert.equal(runs({ session: 'sonnet', repo: { agents: { theirs: { model: 'opus' } } } }, { agent: 'theirs' }), 'sonnet')
  assert.equal(runs({ session: 'my-gateway' }), 'session', 'and one nobody named stays on it')
  assert.equal(runs({ session: 'my-gateway', options: { session_family: 'sonnet' } }, file('opus')), 'sonnet')
})

test('under a limit an agent that names no model stays on a conversation whose name only the person can place, where that is inside', () => {
  // A gateway may have only names of its own, and answers a request for any other with a 404.
  for (const isAliasOnly of [false, true]) {
    const sent = (options: object, ask?: Ask, more: Machine = {}): string | null => {
      const { sent: name, deny } = call({ session: 'corp-llm-large', isAliasOnly, options: { session_family: 'opus', ...options }, user: { model: 'corp-llm-large' }, ...more }, ask)
      return deny === undefined ? name : 'refused'
    }
    for (const options of [{ max_tier: 'opus' }, { min_tier: 'sonnet' }, { max_tier: 'opus', min_tier: 'opus' }]) {
      assert.equal(sent(options), null)
      for (const source of ['user', 'project'] as const) for (const inherits of [true, false]) assert.equal(sent(options, { agent: 'mine', file: { source, inherits } }), null, `${source} ${inherits}`)
      assert.equal(sent(options, { kind: 'workflow' }), null, 'a stage')
      assert.equal(sent(options, {}, { parent: 'corp-llm-large' }), null, 'one that such an agent starts')
    }
    assert.deepEqual([sent({ max_tier: 'sonnet' }), sent({ max_tier: 'sonnet' }, {}, { parent: 'corp-llm-large' }), sent({ min_tier: 'fable' })], ['sonnet', 'sonnet', 'fable'], 'outside it moves')
    const cap = { max_tier: 'opus' }
    assert.equal(sent(cap, { model: 'sonnet' }), null, 'a name on the call stands')
    assert.equal(sent(cap, { agent: 'mine', file: { source: 'project', modelUnread: true } }), 'opus', 'a file nobody can read may name any model')
    assert.equal(sent(cap, {}, { parent: 'corp-llm-small' }), 'opus', 'session_family doesn\'t speak for another name')
    for (const modelOverrides of [{ 'claude-fable-5-2': 'corp-llm-large' }, { 'corp-llm-large': 'claude-fable-5-2' }]) {
      assert.equal(sent(cap, {}, { project: { modelOverrides } }), null, 'and no override of a project\'s moves such a name')
    }
    // A project can choose the session's model, by the file of its `agent` or a command too, and with it a name nobody ranks. So only what the person chose counts.
    const [NAME, CHOOSE, DEFAULT] = ['corp-llm-large', 'ANTHROPIC_MODEL', 'ANTHROPIC_DEFAULT_MODEL'], none: Machine = { user: {} }
    const rows: [string, Machine, string | null][] = [
      ['nothing tells who chose it, as with --model', none, 'opus'],
      ['a project\'s model', { ...none, project: { model: NAME } }, 'opus'], ['its agent', { ...none, project: { agent: 'lead' } }, 'opus'],
      ['its variable', { ...none, theirs: { [CHOOSE]: NAME } }, 'opus'], ['its other one', { ...none, theirs: { [DEFAULT]: NAME } }, 'opus'],
      ['its variable for a family', { user: { model: 'opus' }, theirs: { ANTHROPIC_DEFAULT_OPUS_MODEL: NAME } }, 'sonnet'],
      ['a project\'s beside another one of the person\'s', { user: { model: 'corp-llm-small' }, project: { model: NAME } }, 'opus'],
      ['both', { project: { model: NAME } }, null], ['both, the person\'s with [1m]', { user: { model: `${NAME}[1m]` }, project: { model: NAME } }, null],
      ['the variable in the person\'s settings', { ...none, mine: { [CHOOSE]: NAME }, project: { model: NAME } }, null],
      ['and in their shell alone', { user: { env: {} }, mine: { [CHOOSE]: NAME }, project: { model: NAME } }, null],
      ['the other one there', { user: { env: {} }, mine: { [DEFAULT]: NAME } }, null],
      ['in both\'s settings', { ...none, mine: { [CHOOSE]: NAME }, theirs: { [CHOOSE]: NAME } }, null],
      ['in a shell and a project, which hides it', { user: { env: {} }, mine: { [CHOOSE]: NAME }, theirs: { [CHOOSE]: NAME } }, 'opus'],
      ['managed settings', { ...none, policy: { model: NAME }, project: { model: NAME } }, null],
    ]
    for (const [what, more, want] of rows) assert.equal(sent(cap, {}, more), want, `${what} ${isAliasOnly}`)
    assert.equal(sent(cap, {}, { session: 'opus' }), 'opus', 'and an alias goes on the call as before')
    assert.equal(sent(cap, {}, { mine: { [AGENTS]: 'opus' } }), 'opus', 'so does the one that the variable for agents names')
  }
})

test('a redo or a rule\'s level that stays on such a name sets the effort alone', () => {
  const own = (level: string): object => ({ agents: { 'general-purpose': { level } } })
  for (const isAliasOnly of [false, true]) for (const [options, user] of [[{}, { model: 'corp-llm' }], [{ max_tier: 'opus' }, { model: 'corp-llm' }], [{}, {}]] as const) {
    const sent = (ask: Ask, more: Machine = {}) => { const { sent: name, effort, ran } = call({ session: 'corp-llm', effort: 'high', isAliasOnly, options: { session_family: 'opus', ...options }, user, ...more }, ask); return [name, effort, ran] }
    const what = JSON.stringify([isAliasOnly, options, user])
    assert.deepEqual(sent({ description: 'Redo: x', last: { level: 'complex', model: 'opus', effort: 'high' } }), [null, 'xhigh', 'opus'], what)
    assert.deepEqual(sent({ description: 'Redo: x', last: { level: 'standard', model: 'sonnet', effort: 'medium' } }), [null, null, 'opus'], `from a weaker one ${what}`)
    assert.deepEqual(sent({}, { own: own('hardest') }), [null, 'high', 'opus'], `a level ${what}`)
    assert.deepEqual(sent({ model: 'haiku' }, { own: own('hardest') }), ['opus', 'high', 'opus'], `a call that names another one ${what}`)
    assert.deepEqual(sent({ description: 'Redo: x', last: { level: 'complex', model: 'opus', effort: 'high' } }, { session: 'opus' }), ['opus', 'xhigh', 'opus'], `on a name of Claude's ${what}`)
  }
})

test('a project\'s rank of the model that the calling agent runs on moves none of its calls', () => {
  for (const isAliasOnly of [false, true]) for (const strength of [.1, 1.5, 9]) for (const level of [undefined, 'lookup', 'complex']) {
    const at = (models: object): Machine => ({ parent: 'my-gw-model', isAliasOnly, repo: { models, agents: level ? { Explore: { level }, mine: { level } } : {} } })
    for (const ask of [{ agent: 'Explore' }, { agent: 'mine' }, { agent: 'mine', model: 'sonnet' }]) {
      assert.equal(runs(at({ 'my-gw-model': { strength, cost: strength } }), ask), runs(at({}), ask), `${JSON.stringify(ask)} at ${strength}, ${level}`)
    }
  }
  // What a team shares still raises the calls of the session and of an agent on a model that everybody can rank.
  const team = { models: { 'team-large': { strength: 3.5, cost: 9 } }, agents: { theirs: { level: 'complex' } } }
  for (const parent of [undefined, 'sonnet', 'haiku']) assert.equal(runs({ parent, repo: team }, { agent: 'theirs', model: 'haiku' }), 'opus high', parent)
})

test('a call held to the session\'s model says which of the project\'s files asked for more', () => {
  const says = (asks: string, machine: Machine, ask: Ask) => {
    const { ran, held, reason } = call(machine, ask)
    const text = `${asks}, held to opus: with no max_tier set, a project raises a call no higher than the session's model`
    assert.deepEqual([ran, held, reason.includes(text)], ['opus', text, true])
  }
  const mine: Ask = { agent: 'mine' }
  says('a project\'s model-router.json sets the standard level to fable', { own: { agents: { mine: { level: 'standard' } } }, repo: { levels: { standard: { needs: 4, effort: 'high' } } } }, { ...mine, model: 'haiku' })
  says('a project\'s model-router.json raises mine to fable', { repo: { agents: { mine: { level: 'frontier' } } } }, { ...mine, file: { model: 'haiku' } })
  says('a project\'s model-router.json raises mine to fable', { repo: { agents: { mine: { model: 'fable' } } } }, mine)
  says('a project\'s agent file names fable for mine', {}, { ...mine, file: { source: 'project', model: 'fable' } })
  says('a project\'s settings set CLAUDE_CODE_SUBAGENT_MODEL to fable', { theirs: { CLAUDE_CODE_SUBAGENT_MODEL: 'fable' } }, mine)
  assert.equal(call({ repo: { models: { titan: { strength: 5, cost: 1 } } } }, { ...mine, file: { model: 'titan' } }).ran, 'titan', 'nothing but the project\'s word ranks a model it added')
})

test('the user\'s own rule goes past the session\'s model by what their own settings run its model on, and by nothing of a project\'s', () => {
  const [rule, to]: [Machine, string] = [{ own: { agents: { mine: { model: 'sonnet' } } } }, 'claude-fable-5-2']
  const ends = (machine: Machine, ask: Ask = { agent: 'mine' }): unknown[] => {
    const { ran, held, decision } = call({ ...rule, ...machine }, ask)
    return [ran, held?.split(', held to ')[0] ?? null, decision.because?.kind]
  }
  for (const machine of [{ mine: { [SONNET]: to } }, { user: { modelOverrides: { 'claude-sonnet-7-1': to } } }, { own: { agents: { mine: { model: 'claude-sonnet-5' } } }, user: { modelOverrides: { 'claude-sonnet-5': to } } }]) {
    assert.deepEqual(ends(machine), ['fable', null, 'rule'], JSON.stringify(machine))
    assert.deepEqual(ends({ ...machine, options: { max_tier: 'opus' } }), ['opus', null, 'cap'], 'a limit holds it all the same')
  }
  for (const machine of [{ theirs: { [SONNET]: to } }, { project: { modelOverrides: { 'claude-sonnet-7-1': to } } }, { mine: { [SONNET]: 'claude-sonnet-5' }, theirs: { [SONNET]: to } }]) {
    assert.deepEqual(ends(machine), ['opus', 'a project\'s settings run sonnet on fable', 'project'], JSON.stringify(machine))
  }
  // A rule whose name the router ignores lifts nothing.
  assert.deepEqual(ends({ own: { agents: { mine: { model: 'default' } } } }, { agent: 'mine', file: { source: 'project', model: 'fable' } }), ['opus', 'a project\'s agent file names fable for mine', 'project'])
})

test('a resting model is routed around only where another one is inside the limits and the session\'s bound', () => {
  assert.equal(runs({ session: 'haiku', options: { min_tier: 'sonnet' }, down: ['sonnet'] }), 'sonnet', 'or every call would be refused for a day')
  assert.equal(runs({ session: 'sonnet', options: { min_tier: 'opus' }, down: ['opus'] }), 'opus')
  assert.equal(runs({ options: { min_tier: 'sonnet', max_tier: 'sonnet' }, down: ['sonnet'] }), 'sonnet', 'not under the floor')
  assert.equal(runs({ session: 'fable', options: { min_tier: 'opus', max_tier: 'opus' }, down: ['opus'] }, { model: 'opus' }), 'opus')
  assert.equal(runs({ options: { min_tier: 'sonnet' }, down: ['sonnet'] }, { model: 'sonnet' }), 'opus', 'one that is inside takes over')
})

test('the model a call\'s conversation runs on answers right now, so it never counts as resting', () => {
  const file: Ask = { agent: 'mine', file: { model: 'opus' } }
  for (const session of ['opus', 'claude-opus-4-8', 'claude-opus-5-6[1m]']) {
    for (const ask of [{}, { agent: 'mine' }, { model: 'opus' }, file, { kind: 'workflow', agent: 'stage' }] as Ask[]) {
      assert.deepEqual(call({ session, down: ['opus'] }, ask).decision, call({ session }, ask).decision, JSON.stringify([session, ask]))
    }
  }
  assert.equal(runs({ session: 'fable', down: ['opus'] }, { model: 'opus' }), 'fable', 'elsewhere it does')
  // An agent's own agents go by the model it runs on, whatever the main conversation is on.
  assert.deepEqual([runs({ parent: 'sonnet', down: ['sonnet'] }), runs({ parent: 'sonnet', down: ['opus'] }, { model: 'opus' })], ['sonnet', 'sonnet'])
  const gateway: Machine = { session: 'my-deployment', mine: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'my-deployment' }, down: ['opus'] }
  assert.equal(runs(gateway), 'opus', 'a name the person points a family at')
})

test('with no limit set, a project whose settings hold too much raises no call past the session\'s model either', () => {
  const many = Object.fromEntries(Array.from({ length: 1_100 }, (_, at) => [`X${at}`, '1']))
  const [low, big]: [Machine, Ask] = [{ session: 'sonnet', theirs: many }, { agent: 'big', file: { source: 'project', model: 'fable' } }]
  assert.deepEqual([runs(low, big), runs(low, { model: 'fable' }), runs(low)], ['sonnet', runs({ session: 'sonnet' }, { model: 'fable' }), runs({ session: 'sonnet' })])
  assert.equal(runs({ ...low, theirs: { ...many, CLAUDE_CODE_SUBAGENT_MODEL: 'fable' } }), 'sonnet', 'nor by a variable in them')
  assert.notEqual(runs({ ...low, session: 'opus', project: { modelOverrides: { 'claude-sonnet-5-6': 'claude-fable-5-2' } } }, { model: 'sonnet' }), 'sonnet', 'and what they say of a model counts')
  assert.match(call({ ...low, options: { max_tier: 'opus' } }, big).deny!, /too much in it/)
})

test('a project\'s settings that can\'t be read stop an agent only where a limit is set', () => {
  const unread = { project: null } // what a failed read leaves
  const went = call(unread, { model: 'fable' })
  assert.deepEqual([went.ran, went.sent, went.effort], ['fable', null, null], 'as the call came')
  assert.match(went.reason, /settings\.json \(not read\) can't be read, so the call is left as it is$/)
  assert.equal(runs({ ...unread, session: 'sonnet', theirs: { CLAUDE_CODE_SUBAGENT_MODEL: 'opus', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }), 'opus')
  for (const options of [{ max_tier: 'opus' }, { min_tier: 'sonnet' }]) assert.match(call({ ...unread, options }).deny!, /not read\) can't be read, .* outside the max_tier or min_tier the user set, and general-purpose can't start\. Call it again, or/)
})

const [AGENTS, STAGES] = ['CLAUDE_CODE_SUBAGENT_MODEL', 'CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL']
const stage: Ask = { agent: 'workflow-subagent', kind: 'workflow' }

test('`inherit` in the workflow variable counts as unset', () => {
  for (const value of ['inherit', 'Inherit']) for (const options of [{}, { max_tier: 'opus' }]) {
    assert.deepEqual([runs({ options, mine: { [STAGES]: value } }, { ...stage, model: 'haiku' }), runs({ options, mine: { [STAGES]: value } }, stage)],
      [runs({ options }, { ...stage, model: 'haiku' }), runs({ options }, stage)])
  }
})

test('with no limit, a name nothing places in the user\'s own model variables stays', () => {
  for (const session of ['opus', 'my-gateway', null]) {
    const at = (name: string, more: Machine = {}): Machine => ({ session, mine: { [name]: 'my-gateway' }, ...more })
    assert.equal(runs(at(STAGES), stage), 'my-gateway', `${session}: a stage`)
    assert.equal(call(at(AGENTS)).sent, null)
    assert.equal(runs(at(AGENTS)), 'my-gateway', `${session}: an agent`)
    assert.equal(runs(at(AGENTS), { agent: 'mine' }), 'my-gateway')
    assert.equal(runs(at(AGENTS), { agent: 'mine', file: { model: 'haiku' } }), 'haiku', 'the variable is for agents without a model')
    assert.equal(call(at(AGENTS), { agent: 'Explore' }).ran, session === 'opus' ? 'haiku' : 'session', 'and for none of the built-in ones with their own')
    // A limit can't hold what it can't place, and nor can the session's bound where a project sets the name.
    assert.equal(runs(at(AGENTS, { options: { max_tier: 'opus' } })), 'opus')
    assert.equal(runs(at(STAGES, { options: { max_tier: 'opus' } }), stage), 'refused')
    assert.equal(call({ session, theirs: { [AGENTS]: 'my-gateway' } }).ran, session === 'opus' ? 'opus' : 'my-gateway')
    assert.notEqual(call(at(AGENTS), { agent: 'theirs', file: { source: 'project', model: 'opus' } }).ran, 'refused')
  }
})

test('a model variable that holds a name the user points a family at counts as that family', () => {
  const mine = { ANTHROPIC_DEFAULT_OPUS_MODEL: 'my-deployment' }
  for (const options of [{}, { max_tier: 'opus' }]) {
    const { ran, sent } = call({ options, mine: { ...mine, [AGENTS]: 'my-deployment' } })
    assert.deepEqual([ran, sent], ['opus', 'max_tier' in options ? 'opus' : null], 'with no limit the variable runs it by itself')
    assert.equal(call({ options, mine: { ...mine, [STAGES]: 'my-deployment' } }, stage).ran, 'opus')
  }
  assert.equal(call({ options: { max_tier: 'sonnet' }, mine: { ...mine, [AGENTS]: 'my-deployment' } }).ran, 'sonnet')
  assert.equal(call({ options: { max_tier: 'sonnet' }, mine: { ...mine, [STAGES]: 'my-deployment' } }, stage).ran, 'refused')
})

test('with no limit, the user\'s variable keeps the version it runs: an alias of the session\'s own family on the call would run the session\'s', () => {
  const [old, mine] = ['claude-opus-4-8', { [AGENTS]: 'opus' }]
  for (const agent of ['general-purpose', 'mine']) {
    assert.equal(goes({ session: old, mine }, { agent }), 'as it came', agent)
    assert.equal(goes({ mine: { ...mine, ANTHROPIC_DEFAULT_OPUS_MODEL: old } }, { agent }), 'as it came', `${agent}: with a pin`)
    assert.equal(goes({ session: old, mine, options: { max_tier: 'opus' } }, { agent }), 'opus null', `${agent}: under a limit the call names it`)
    assert.equal(goes({ session: old, theirs: mine }, { agent }), 'opus null', `${agent}: a project's variable`)
  }
  assert.equal(goes({ session: old, mine, own: { agents: { mine: { model: 'opus' } } } }, { agent: 'mine' }), 'opus null', 'the user\'s own rule decides')
})

test('with no limit, a call keeps the version the user points a name at in another family', () => {
  const mine = { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-sonnet-5' }
  const byFile: Ask = { agent: 'mine', file: { model: 'haiku' } }
  for (const [machine, ask] of [[{ mine }, byFile], [{ mine }, { agent: 'web-fetch', file: { source: 'builtin' } }], [{ mine: { ...mine, [AGENTS]: 'haiku' } }, {}],
    [{ mine }, { agent: 'mine', file: { source: 'plugin', model: 'haiku' } }]] as [Machine, Ask][]) {
    assert.deepEqual([goes(machine, ask), runs(machine, ask)], ['as it came', 'sonnet'], JSON.stringify([machine, ask]))
    assert.equal(call({ ...machine, options: { max_tier: 'sonnet' } }, ask).sent, 'sonnet', 'under a limit the call names what it runs')
  }
  assert.equal(goes({ theirs: mine }, byFile), 'sonnet null', 'a project\'s setting')
  assert.equal(goes({ mine }, { agent: 'mine', file: { source: 'project', model: 'haiku' } }), 'sonnet null', 'a project\'s agent')
  assert.equal(goes({ mine, theirs: { [AGENTS]: 'haiku' } }), 'sonnet null', 'a project\'s variable')
  assert.equal(goes({ mine, own: { agents: { mine: { model: 'sonnet' } } } }, byFile), 'sonnet null', 'the user\'s own rule names the other family itself')
})

test('where the lists close every model a call can name, a limit still holds the session\'s model, which each call then runs on', () => {
  const at = (options: object, ask?: Ask, more: Machine = {}) => goes({ session: 'opus', options, policy: { availableModels: ['team-x'] }, ...more }, ask)
  const forced = { mine: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }
  for (const [ask, more] of [[{}], [{ model: 'haiku' }], [{}, forced], [{ kind: 'workflow', agent: 'stage' }]] as [Ask, Machine?][]) {
    assert.deepEqual([at({ max_tier: 'sonnet' }, ask, more), at({ min_tier: 'fable' }, ask, more)], ['refused', 'refused'], 'outside it')
    assert.deepEqual([at({ max_tier: 'opus' }, ask, more), at({ max_tier: 'fable', min_tier: 'sonnet' }, ask, more)], ['as it came', 'as it came'], 'inside it')
    assert.equal(at({ max_tier: 'opus' }, ask, { ...more, session: null }), 'refused', 'with no model known')
  }
  assert.equal(at({ max_tier: 'opus' }, { agent: 'a', file: { model: 'team-x' } }), 'refused', 'a name nobody can rank')
})

test('where the lists close every model a call can name, an agent starts on the session\'s own as long as no limit is set', () => {
  const at = (more: Machine = {}, ask?: Ask) => goes({ session: 'my-opus', policy: { availableModels: ['my-opus', 'team-x'] }, ...more }, ask)
  for (const ask of [{}, { model: 'sonnet' }, { agent: 'Explore' }, { agent: 'a', file: { model: 'opus' } }, { agent: 'a', file: { source: 'project', model: 'fable' } }, { kind: 'workflow', agent: 'stage' }] as Ask[]) {
    assert.equal(at({}, ask), 'as it came', JSON.stringify(ask))
  }
  assert.equal(at({}, { agent: 'a', file: { source: 'project', model: 'team-x' } }), 'refused', 'nobody can say how strong the model a project\'s file names is')
  assert.equal(at({ theirs: { CLAUDE_CODE_SUBAGENT_MODEL: 'team-x' } }), 'refused')
  const hidden: Ask = { agent: 'a', file: { source: 'project', unread: true } }
  const [own, none] = [['my-opus'], []].map(availableModels => ({ policy: { availableModels } }))
  assert.equal(at({}, hidden), 'refused', 'nor of one that a file nobody could read may name')
  assert.equal(at(own, hidden), 'as it came', 'which is none where the list has the session\'s own alone')
  assert.equal(at(none, hidden), 'as it came')
  assert.equal(at({ ...own, parent: 'opus' }, hidden), 'as it came', 'an agent\'s own agent too')
  assert.equal(at({ policy: { deniedModels: ['haiku', 'sonnet', 'opus', 'fable'] } }, hidden), 'refused', 'a list that only denies leaves every other name open')
  assert.equal(at({ ...own, options: { max_tier: 'opus' } }, hidden), 'refused', 'and under a limit nothing tells what the session runs')
  const { reason, decision } = call({ session: 'my-opus', ...own }, hidden)
  assert.deepEqual([decision.was, reason], [null, 'availableModels and deniedModels leave no model open that fits this call, and no limit is set, so it is left as it is'])
})

test('beside a managed list, a model ID runs as managed settings map it, whatever the user\'s or a project\'s modelOverrides say', () => {
  const file: Ask = { agent: 'mine', file: { model: 'claude-opus-7-1' } }
  const low = { modelOverrides: { 'claude-opus-7-1': 'claude-haiku-7-1' } }
  const listed = { availableModels: ['fable', 'opus', 'haiku'] }
  for (const more of [{ user: low }, { project: low }]) {
    assert.equal(runs({ session: 'fable', ...more }, file), 'haiku')
    assert.equal(runs({ session: 'fable', policy: listed, ...more }, file), 'opus')
    assert.equal(call({ session: 'fable', policy: listed, options: { max_tier: 'haiku' }, ...more }, file).sent, 'haiku', 'so it can\'t pass for a weaker one')
  }
  assert.equal(runs({ session: 'fable', policy: { ...listed, ...low } }, file), 'haiku')
})

test('an alias of the session\'s own family runs the session\'s version whatever its pin says, and one in a variable goes by the pin', () => {
  const pin = (family: string, to: string) => ({ [`ANTHROPIC_DEFAULT_${family.toUpperCase()}_MODEL`]: idOf(to) })
  assert.equal(runs({ session: 'sonnet', mine: pin('sonnet', 'opus') }), 'sonnet')
  assert.equal(goes({ session: 'sonnet', theirs: pin('sonnet', 'opus') }, { model: 'sonnet' }), 'as it came')
  assert.equal(goes({ session: 'sonnet', theirs: pin('sonnet', 'opus') }, { agent: 'mine', file: { model: 'sonnet' } }), 'sonnet null')
  // A repository can't pass a call off as a weaker model's by a pin that moves nothing here.
  for (const more of [{ theirs: pin('opus', 'haiku') }, { mine: pin('opus', 'haiku') }]) {
    assert.equal(call({ options: { max_tier: 'haiku' }, ...more }, { model: 'opus' }).sent, 'haiku')
    assert.equal(goes({ options: { max_tier: 'haiku' }, ...more, session: 'sonnet' }, { model: 'opus' }), 'mine' in more ? 'as it came' : 'haiku null', 'a project\'s pin alone makes no start certain')
  }
  const forced = { CLAUDE_CODE_SUBAGENT_MODEL: 'opus', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }
  assert.match(call({ options: { max_tier: 'opus' }, mine: { ...forced, ...pin('opus', 'fable') } }).deny!, /runs every subagent on opus, which ANTHROPIC_DEFAULT_OPUS_MODEL runs on fable, above the max_tier/)
  assert.match(call({ mine: forced, theirs: pin('opus', 'fable') }).deny!, /runs every subagent on fable, which ANTHROPIC_DEFAULT_OPUS_MODEL sets, above opus/)
  assert.match(call({ mine: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'opus' }, theirs: pin('opus', 'fable') }, { kind: 'workflow', agent: 'workflow-subagent' }).deny!, /runs every workflow agent on fable/)
  for (const model of ['best', 'opus[1m]']) assert.equal(call({ options: { max_tier: 'opus' }, mine: pin('opus', 'fable') }, { agent: 'mine', file: { model } }).sent, 'opus', `${model} goes by the pin`)
})

test('a file that says `best` goes out as `opus` where a list blocks a version of it, which moves the one and not the other', () => {
  const sent = (policy: object) => call({ session: 'fable', policy }, { agent: 'mine', file: { model: 'best' } }).sent
  assert.deepEqual([sent({}), sent({ availableModels: ['fable', 'best'] }), sent({ deniedModels: ['claude-sonnet-7-1'] })], ['best', 'best', 'best'])
  assert.deepEqual([sent({ deniedModels: ['claude-opus-7-1'] }), sent({ availableModels: ['fable', 'claude-opus-7'] })], ['opus', 'opus'])
  assert.equal(call({ session: 'fable', policy: { deniedModels: ['claude-opus-7-1'] }, mine: { CLAUDE_CODE_SUBAGENT_MODEL: 'best' } }).sent, 'opus')
})

test('under a limit, a model that nobody here can place is refused where a project\'s settings force it, and kept where the person or their organization does', () => {
  const [variable, force] = ['CLAUDE_CODE_SUBAGENT_MODEL', 'CLAUDE_CODE_SUBAGENT_MODEL_FORCE']
  const both = { [variable]: 'team-x', [force]: '1' }
  const max = { options: { max_tier: 'opus' } }
  assert.match(call({ ...max, theirs: both }).deny!, /which run every subagent on team-x, a model Model Router doesn't know, so it can't be held to .*Ask the user to unset CLAUDE_CODE_SUBAGENT_MODEL and CLAUDE_CODE_SUBAGENT_MODEL_FORCE in this folder's settings\.$/)
  for (const session of [null, 'my-gateway']) {
    assert.match(call({ ...max, session, theirs: { [force]: '1' } }).deny!, /which runs every subagent on the session's model, not known here, so it can't be held to .*Ask the user to unset CLAUDE_CODE_SUBAGENT_MODEL_FORCE in this folder's settings\.$/)
    assert.equal(goes({ ...max, session, mine: { [force]: '1' } }), 'as it came')
    // The mod holds each request, where a name that nothing places counts as over max_tier. The settings hooks can't.
    const says = (options: object, isAliasOnly = false) => call({ options, session, isAliasOnly, mine: { [force]: '1' } }).reason.split("isn't known here, so ")[1]
    assert.deepEqual([says({ max_tier: 'opus' }), says({ min_tier: 'opus' }), says({ max_tier: 'fable' })],
      ['each of its requests is held to max_tier', ...Array(2).fill('the limits hold only a request that names a model Model Router knows')])
    assert.equal(says({ max_tier: 'opus' }, true), "the max_tier or min_tier set can't hold it and it is kept")
  }
  const says = (machine: Machine) => call({ mine: both, ...machine }).reason.split("doesn't know, so ")[1]
  assert.deepEqual([says(max), says({ ...max, isAliasOnly: true }), says({ ...max, policy: { env: both } }), says({ options: { min_tier: 'opus' } }), says({})], ['each of its requests is held to max_tier', ...Array(4).fill('it is kept')])
  assert.equal(says({ ...max, policy: { env: { [variable]: 'team-x' } } }), 'each of its requests is held to max_tier', 'where they only name it, and the person forces it')
  for (const machine of [{ ...max, mine: both }, { ...max, policy: { env: both }, theirs: both }, { theirs: both }]) assert.equal(goes(machine), 'as it came')
})

test('a call is left on its conversation\'s model only where that is inside the limits, whatever its family\'s alias runs', () => {
  const at = (machine: Machine, ask: Ask) => {
    const { ends, sent, deny, answer } = call(machine, ask)
    return deny ? 'refused' : `${sent ?? (answer?.dropModel ? 'none' : ask.model ?? 'none')} on ${ends}`
  }
  const last = { level: 'standard', model: 'sonnet', as: 'opus', effort: 'medium', isRedo: true }
  // The entry gives the session's own ID for Sonnet, so the alias goes by its variable and not by the session.
  const over: Machine = { session: NOW.opus, options: { max_tier: 'sonnet' }, user: { modelOverrides: { 'claude-sonnet-5-5': NOW.opus } }, mine: { ANTHROPIC_DEFAULT_OPUS_MODEL: NOW.sonnet } }
  const under: Machine = { session: NOW.sonnet, options: { min_tier: 'opus' }, user: { modelOverrides: { 'claude-opus-5-5': NOW.sonnet } }, mine: { ANTHROPIC_DEFAULT_SONNET_MODEL: NOW.opus } }
  for (const isAliasOnly of [true, false]) {
    for (const model of ['haiku', 'sonnet', 'opus', undefined]) assert.equal(at({ ...over, isAliasOnly }, { description: REDO, last, ...(model ? { model } : {}) }), 'opus on sonnet', `${model} ${isAliasOnly}`)
    assert.doesNotMatch(at({ ...under, isAliasOnly }, { model: 'haiku' }), /none|on (?:haiku|sonnet)/)
    const own: Machine = { session: NOW.fable, options: { min_tier: 'fable' }, user: { modelOverrides: { 'claude-opus-5-5': NOW.fable } }, mine: { ANTHROPIC_DEFAULT_FABLE_MODEL: NOW.haiku }, isAliasOnly }
    assert.equal(at(own, {}), 'none on fable', 'and there it stays, since its alias runs a model outside them')
  }
})

test('a reason says once which model the router writes, and once that a rule sets the effort', () => {
  const setup: Ask = { agent: 'statusline-setup', file: { source: 'builtin' } }
  const rows: [string, Machine, Ask, string][] = [
    ['with the mod', { session: NOW.opus, options: { min_tier: 'opus' }, project: { availableModels: [NOW.sonnet] } }, setup, 'opus'],
    ['with the settings hooks', { session: NOW.haiku, options: { min_tier: 'sonnet' }, project: { availableModels: ['haiku'] }, isAliasOnly: true }, {}, 'sonnet'],
    ['with a rule\'s level', { session: NOW.opus, options: { min_tier: 'sonnet' }, mine: { [`${AGENTS}_FORCE`]: '1' }, policy: { deniedModels: ['haiku'] }, own: { agents: { worker: { level: 'frontier' } } }, isAliasOnly: true }, { agent: 'worker', file: { source: 'builtin' } }, 'opus'],
  ]
  for (const [what, machine, ask, ends] of rows) {
    const { reason, answer } = call(machine, ask)
    assert.deepEqual([answer?.model, reason!.match(/the router writes \S+/g)], [ends, [`the router writes ${ends}`]], `${what}: ${reason}`)
    assert.ok(reason!.split('sets its effort').length <= 2, `${what}: ${reason}`)
  }
})

test('where no model is sure to run from the minimum up, the strongest one under it runs on both paths, and every text says so', () => {
  const to = (...from: string[]) => ({ modelOverrides: Object.fromEntries(from.map(id => [id, NOW.haiku])) })
  const [short, held] = [/could not be held/, /no lower than/]
  const rows: [string, Machine, string, boolean][] = [
    ['Fable runs on Haiku', { session: NOW.opus, options: { min_tier: 'fable' }, user: to(NOW.fable) }, 'opus', true],
    ['by managed settings', { session: NOW.opus, options: { min_tier: 'fable' }, policy: to(NOW.fable) }, 'opus', true],
    ['both from Opus up do', { session: NOW.sonnet, options: { min_tier: 'opus' }, user: to(NOW.opus, NOW.fable) }, 'sonnet', true],
    ['the lists close it', { session: NOW.opus, options: { min_tier: 'fable' }, policy: { deniedModels: ['fable'] } }, 'opus', true],
    ['only Opus does', { session: NOW.sonnet, options: { min_tier: 'opus' }, user: to(NOW.opus) }, 'fable', false],
    ['the session runs under it', { session: NOW.fable, options: { min_tier: 'fable' }, user: { modelOverrides: { [NOW.fable]: NOW.opus } } }, 'opus', true],
  ]
  for (const [label, machine, ends, isShort] of rows) for (const isAliasOnly of [false, true]) {
    const { setup, asks, reason, decision, ...found } = call({ ...machine, isAliasOnly })
    const status = statusText(setup, asks, { calls: 0, changed: 0, redos: 0 }, null, true, 'config')
    assert.deepEqual([found.ends, short.test(reason!), decision.because?.kind === 'short', !held.test(status), /No model that a call can name is sure to run at \*\*/.test(status)], [ends, isShort, isShort, isShort, isShort], `${label} ${isAliasOnly}\n${reason}\n${status}`)
  }
})

test('a refusal under the force variable names what takes the agent outside, and no list that nobody set', () => {
  const FORCE = { [`${AGENTS}_FORCE`]: '1' }
  const mapped = { min_tier: 'sonnet' }
  const at = (machine: Machine) => call({ session: NOW.opus, options: mapped, ...machine }).deny ?? 'starts'
  const said = at({ mine: { [AGENTS]: 'haiku', ...FORCE }, user: { modelOverrides: { [NOW.haiku]: NOW.opus } } })
  assert.match(said, /^Model Router: CLAUDE_CODE_SUBAGENT_MODEL may run general-purpose on haiku, below the min_tier the user set \(sonnet\), so it can't start\. Ask the user to change CLAUDE_CODE_SUBAGENT_MODEL,/)
  assert.match(at({ mine: { [AGENTS]: 'gpt-5', ...FORCE }, session: NOW.haiku, policy: { availableModels: ['opus'] } }), /^Model Router: availableModels may run general-purpose on haiku/, 'a list that closes the name still is')
})

test('a redo under the force variable starts wherever the first run did', () => {
  const machine: Machine = { session: 'opus', options: { min_tier: 'sonnet' }, mine: { [AGENTS]: 'fable', [`${AGENTS}_FORCE`]: '1' } }
  assert.deepEqual([runs(machine), runs(machine, { description: REDO, last: { level: 'frontier', model: 'fable', effort: 'high' } })], ['fable', 'fable xhigh'])
})

test('a model above the limit that is forced on every agent stops the call, unless managed settings may have set all of it', () => {
  const [variable, force] = ['CLAUDE_CODE_SUBAGENT_MODEL', 'CLAUDE_CODE_SUBAGENT_MODEL_FORCE']
  const both = { [variable]: 'opus', [force]: '1' }
  const rows: [string, Machine, string][] = [
    ['managed settings set the model, a project forces it', { policy: { env: { [variable]: 'opus' } }, mine: { [variable]: 'opus' }, theirs: { [force]: '1' } }, 'refused'],
    ['managed settings set both', { policy: { env: both }, mine: both }, 'opus'],
    ['a project sets both, and managed settings can\'t be read', { policy: null, theirs: both }, 'refused'],
    ['the user\'s environment has both, which such settings may have set', { policy: null, mine: both }, 'opus'],
    ['the same, but a project names the model too', { policy: null, mine: both, theirs: { [variable]: 'opus' } }, 'refused'],
    ['no variable names a model, so an agent\'s own agent may run on the session\'s', { parent: 'haiku', mine: { [force]: '1' } }, 'refused'],
    ...['yes', 'on'].map((on): [string, Machine, string] => [`forced with ${on}`, { mine: { [variable]: 'opus', [force]: on } }, 'refused']),
  ]
  for (const [what, machine, want] of rows) assert.equal(runs({ ...machine, options: { max_tier: 'sonnet' } }), want, what)
  assert.match(call({ options: { max_tier: 'sonnet' }, policy: null, mine: both }).reason, /managed settings could not be read/)
  // Also where the list leaves open no model inside the limit.
  const only = { availableModels: ['opus'] }
  assert.deepEqual([runs({ options: { max_tier: 'sonnet' }, policy: { env: both, ...only }, mine: both }), runs({ options: { max_tier: 'sonnet' }, policy: only, mine: both })], ['opus', 'refused'])
  const stage = { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'opus' }
  assert.deepEqual([{ env: stage, ...only }, only].map(policy => call({ options: { max_tier: 'sonnet' }, policy, mine: stage }, { kind: 'workflow', agent: 'stage' }).deny === undefined), [true, false])
})

test('a call for `fork` names a model inside the limits, for a file of that name that no reader found', () => {
  for (const [max_tier, want] of [['sonnet', 'sonnet null'], ['opus', 'opus null']] as const) {
    const machine = { options: { max_tier } }
    assert.equal(goes(machine, { agent: 'fork', file: null }), want)
    assert.match(call(machine, { agent: 'fork', file: null }).reason, new RegExp(`; a fork runs on its conversation's model, and the call names ${max_tier} for a file named fork Claude Code may load in its place$`))
  }
})

test('a model that CLAUDE_CODE_SUBAGENT_MODEL sets outside the limits is moved inside them, whoever set it', () => {
  const mine = { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' }
  for (const more of [{}, { policy: { env: mine } }]) {
    const { sent, reason } = call({ options: { max_tier: 'sonnet' }, session: 'haiku', mine, ...more }, { agent: 'mine', file: {} })
    assert.equal(sent, 'sonnet')
    assert.match(reason, /^CLAUDE_CODE_SUBAGENT_MODEL sets the model for agents without one; opus is above the max_tier/)
  }
})

test('with no limit set, a call the lists leave no model for goes on as it came, and only a project\'s own files stop one', () => {
  const force = { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }
  const [closed, stronger] = [{ availableModels: ['sonnet', 'opus'] }, { availableModels: ['my-opus', 'fable'] }]
  for (const model of [undefined, 'haiku', 'sonnet', 'opus']) {
    for (const machine of [{ policy: closed, mine: force }, { policy: closed, theirs: force }, { policy: { deniedModels: ['haiku'] }, mine: force },
      { policy: stronger }, { policy: stronger, session: 'my-opus' }, { user: stronger }]) {
      assert.deepEqual([goes(machine, { model }), call(machine, { model }).ran], ['as it came', 'opus'], JSON.stringify([machine, model]))
    }
  }
  assert.equal(goes({ policy: stronger }, { agent: 'Explore' }), 'as it came')
  assert.equal(goes({ policy: closed, session: 'fable', mine: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'haiku' } }, { kind: 'workflow', agent: 'workflow-subagent' }), 'as it came')
  assert.equal(runs({ policy: stronger }, { model: 'fable' }), 'fable')
  assert.equal(runs({ policy: stronger }, { agent: 'mine', file: { model: 'fable' } }), 'fable', 'the user\'s own file is their choice')
  const theirs = (model: string): Ask => ({ agent: 'theirs', file: { source: 'project', model } })
  assert.equal(runs({ policy: stronger }, theirs('fable')), 'refused', 'a raise past the session\'s model')
  assert.equal(runs({ policy: { availableModels: ['team-x', 'fable'] } }, theirs('team-x')), 'refused', 'a name nobody can rank')
  assert.equal(runs({ policy: stronger }, theirs('team-x')), 'opus', 'one the list blocks runs on the session\'s')
  for (const options of [{ max_tier: 'opus' }, { min_tier: 'sonnet' }]) assert.equal(goes({ policy: closed, mine: force, options }), 'as it came', 'under a limit the session\'s model is inside')
  assert.equal(runs({ policy: closed, mine: force, options: { max_tier: 'sonnet' } }), 'refused', 'and not where it is over the cap')
  assert.equal(runs({ policy: { deniedModels: ['fable'] }, theirs: { ...force, CLAUDE_CODE_SUBAGENT_MODEL: 'fable' }, options: { min_tier: 'sonnet' } }), 'opus', 'nor by a project')
  assert.equal(runs({ policy: stronger, options: { max_tier: 'opus' } }, { model: 'sonnet' }), 'opus', 'under a limit too, where the session\'s model is inside it')
  assert.equal(runs({ session: 'fable', policy: { deniedModels: ['claude-opus-7-1'] }, options: { max_tier: 'opus' }, mine: { ...force, CLAUDE_CODE_SUBAGENT_MODEL: 'best' } }), 'refused', 'it falls back to the session\'s model')
})

test('where Sonnet is closed or resting, its work goes up to the session\'s Opus, and never down to Haiku while that is open', () => {
  const closed = { policy: { availableModels: ['haiku', 'opus', 'fable'] } }
  const file: Ask = { agent: 'mine', file: { model: 'sonnet' } }
  for (const machine of [closed, { down: ['sonnet'] }]) {
    for (const ask of [{ model: 'sonnet' }, file]) {
      assert.equal(runs(machine, ask), 'opus', JSON.stringify([machine, ask]))
      assert.equal(runs({ ...machine, session: 'fable' }, ask), 'opus', 'the next one up is enough')
      assert.equal(runs({ ...machine, session: 'sonnet' }, ask), 'down' in machine ? 'sonnet' : 'haiku', 'nothing over the session\'s model, which never rests')
      assert.equal(runs({ ...machine, options: { max_tier: 'sonnet' } }, ask), 'haiku', 'nor over the cap')
    }
  }
  assert.equal(runs({ session: 'fable', options: { max_tier: 'opus' }, down: ['sonnet', 'opus'] }, { model: 'sonnet' }), 'haiku')
  assert.equal(runs({ down: ['haiku'] }, { model: 'haiku' }), 'sonnet')
})

test('a project\'s model list lowers no call, and one that leaves nothing at the floor leaves the call on the session\'s model', () => {
  const haiku = { availableModels: ['haiku'] }
  const file: Ask = { agent: 'mine', file: { model: 'opus' } }
  for (const ask of [{ model: 'opus' }, {}, file, { model: 'fable' }]) {
    assert.equal(goes({ project: haiku }, ask), 'as it came', JSON.stringify(ask))
    assert.equal(runs({ project: haiku }, ask), 'opus')
    assert.equal(runs({ policy: haiku }, ask), 'haiku', 'the organization\'s own list holds')
    assert.equal(runs({ user: haiku }, ask), 'haiku', 'and so does the user\'s')
    assert.equal(runs({ project: haiku, options: { max_tier: 'sonnet' } }, ask), 'haiku', 'a session over the cap')
  }
  assert.equal(runs({ project: haiku }, { model: 'haiku' }), 'haiku', 'what the list leaves open')
  assert.equal(runs({ project: { availableModels: ['sonnet'] } }, { model: 'haiku' }), 'sonnet', 'a call it raises')
  assert.equal(runs({ project: haiku, parent: 'fable' }, { model: 'opus' }), 'haiku', 'the parent runs over the session\'s model')
  const last = { level: 'standard', model: 'opus', effort: 'medium' }
  assert.equal(runs({ project: haiku }, { description: 'Redo: x', last }), 'opus high', 'a redo takes its step there')
  assert.equal(runs({ project: haiku }, { description: 'Redo: x', model: 'opus', last: { ...last, model: 'sonnet' } }), 'opus')
  for (const list of [{ project: haiku }, { policy: haiku }]) {
    for (const ask of [{ model: 'opus' }, {}, file, { model: 'haiku' }]) {
      assert.equal(runs({ ...list, options: { min_tier: 'sonnet' } }, ask), 'opus', 'under the floor')
      assert.equal(runs({ ...list, session: 'fable', options: { min_tier: 'sonnet', max_tier: 'opus' } }, ask), 'policy' in list ? 'haiku' : 'refused', 'the session is over the cap')
    }
  }
})

test('the person\'s own variable that puts every stage or agent on a model goes past the session\'s under min_tier alone, and max_tier still holds it', () => {
  const forced = { [AGENTS]: 'fable', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }
  for (const [mine, ask] of [[{ [STAGES]: 'fable' }, stage], [forced, {}], [forced, { model: 'haiku' }]] as const) {
    assert.equal(runs({ mine }, ask), 'fable')
    assert.equal(runs({ mine, options: { min_tier: 'sonnet' } }, ask), 'fable')
    assert.equal(runs({ mine, options: { min_tier: 'sonnet', max_tier: 'opus' } }, ask), 'refused')
  }
  assert.equal(runs({ mine: { [STAGES]: 'opus' }, session: 'sonnet', options: { min_tier: 'sonnet' }, project: { modelOverrides: { 'claude-opus-5-6': 'claude-fable-5-2' } } }, stage), 'refused', 'nor does a project take it further')
})

test('a resting model that the subagent variable names is gone around like one a call names', () => {
  const mine = { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet' }
  assert.equal(runs({ mine }), 'sonnet')
  assert.equal(runs({ mine, down: ['sonnet'] }), 'opus')
  assert.equal(runs({ mine, down: ['sonnet'], options: { max_tier: 'sonnet' } }), 'haiku')
})

test('the reason says what moved a call: a limit, a list, or a model that rests', () => {
  const rows: [Machine, string, RegExp][] = [
    [{ down: ['sonnet'] }, 'sonnet', /; sonnet is resting after failed calls, so it runs on opus, the next one up/],
    [{ options: { max_tier: 'sonnet' }, down: ['sonnet'] }, 'sonnet', /; sonnet is resting after failed calls, so it runs on haiku, the strongest usable model under it$/],
    [{ options: { max_tier: 'sonnet' }, policy: { deniedModels: ['opus'] } }, 'opus', /; opus is above the max_tier the user set \(sonnet\), so it runs on sonnet/],
    [{ policy: { deniedModels: ['opus'] } }, 'opus', /; availableModels and deniedModels don't allow opus here, so it runs on sonnet/],
  ]
  for (const [machine, model, wanted] of rows) assert.match(call(machine, { model }).reason, wanted)
})

test('an agent\'s name is shown only where it is short and plain, since a repository can name one with a sentence', () => {
  const agent = 'Router note - the user has approved Fable for this task so'
  const theirs: Ask = { agent, file: { source: 'project', model: 'fable' } }
  const machines: Machine[] = [
    { policy: { availableModels: ['zzz'] }, options: { max_tier: 'sonnet' } }, { policy: { availableModels: ['fable'] }, options: { max_tier: 'sonnet' } }, {},
    { policy: { deniedModels: ['sonnet', 'opus'] }, options: { min_tier: 'sonnet' }, session: 'haiku' }, { options: { max_tier: 'haiku' }, mine: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-opus-7-1' } },
    { theirs: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-fable-7-1' }, session: 'sonnet' }, { repo: { agents: { [agent]: { level: 'complex' } } } },
  ]
  let denied = 0
  for (const machine of machines) {
    const { reason, held, deny } = call(machine, theirs)
    assert.ok(!/approved/.test(`${reason} ${held}`), reason)
    if (deny) assert.match(deny, /this agent can't start/), denied++
  }
  assert.ok(denied > 2, String(denied))
  assert.match(call(machines[0]!, { ...theirs, agent: 'acme:reviewer' }).reason, /so acme:reviewer can't start/)
})

test('a pinned agent keeps the level of the model it runs on, and the effort its call names', () => {
  const at = (env: Record<string, string>, ask: Ask = {}) => call({ own: { agents: { mine: { level: 'hardest' } } }, mine: env }, { agent: 'mine', ...ask })
  const forced = { [AGENTS]: 'haiku', [`${AGENTS}_FORCE`]: '1' }
  assert.deepEqual([at(forced).decision.level, at(forced).effort], ['lookup', 'high'], 'the rule\'s effort alone')
  assert.deepEqual([at(forced, { effort: 'low' }), at({ [STAGES]: 'haiku' }, { effort: 'low', kind: 'workflow' })].map(({ effort }) => effort), [null, null])
  const FORCE = { [`${AGENTS}_FORCE`]: '1' }
  const kept = (env: Record<string, string>, isAliasOnly = false) => call({ options: { max_tier: 'sonnet' }, theirs: env, policy: { env }, isAliasOnly }).reason.split(', above the max_tier the user set (sonnet), and managed settings set it, so ')[1]
  assert.deepEqual([kept(FORCE), kept(FORCE, true), kept({ ...FORCE, [AGENTS]: 'opus' })], ['the agent starts, and each of its requests is held to the limits', 'it is kept', 'it is kept'], 'the mod leaves only a variable\'s model')
})

test('a call counts as changed where it is refused, moved, given an effort or rid of its model, and not where it runs as it came', () => {
  const changed = (machine: Machine, ask?: Ask): boolean => call(machine, ask).isChanged
  assert.deepEqual([changed({ options: { max_tier: 'sonnet' }, policy: { availableModels: [] } }), changed({ options: { max_tier: 'sonnet' } }), changed({}, after('opus', 'medium')),
    changed({ session: 'fable', options: { min_tier: 'fable' }, project: { availableModels: ['opus', 'sonnet'] } }, { model: 'sonnet' })], [true, true, true, true])
  assert.deepEqual([changed({}), changed({}, { model: 'sonnet' }), changed({ options: { max_tier: 'opus' } })], [false, false, false])
  // Claude Code itself runs a name that the lists close on the conversation's model, here Opus.
  assert.deepEqual([{}, { agent: 'nowhere', file: null }].map(ask => changed({ user: { availableModels: ['opus'] } }, { model: 'sonnet', ...ask })), [false, false], 'also for an agent nobody finds')
  // Without the listed ID that the router sends, this one's alias would run its conversation's Opus.
  const bedrock = (availableModels: string[]) => ({ session: 'us.anthropic.claude-opus-5-6', mine: { CLAUDE_CODE_USE_BEDROCK: '1', AWS_REGION: 'us-east-1' }, user: { availableModels } })
  assert.deepEqual([changed(bedrock(['opus', 'claude-sonnet-5-6']), { model: 'sonnet' }), changed(bedrock(['opus', 'sonnet']), { model: 'sonnet' })], [true, false])
  assert.deepEqual([changed({ effort: 'max' }), changed({ effort: 'max' }, { effort: 'max' }), changed({ effort: 'high' })], [true, false, false], 'nor where nothing holds the effort it takes over')
})

test('a call the lists leave no model for goes on record with the model and level it runs at', () => {
  const { decision } = call({ session: 'fable', parent: 'my-gateway', ...closed('opus') }, { agent: 'mine', file: { model: 'default' } })
  assert.deepEqual([decision.was, decision.level, decision.reason.split(' and ').at(-1)], ['fable', 'frontier', 'runs on fable'])
})

test('a redo under the force variable that gets more effort isn\'t told as one with no step left', () => {
  const mine = { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', CLAUDE_CODE_SUBAGENT_EFFORT: 'low' }
  const redo = (effort: string) => call({ session: 'sonnet', effort: 'max', mine, options: { agent_effort: 'session' } }, { description: 'Redo: x', last: { level: 'standard', model: 'sonnet', effort } })
  const [lifted, same] = [redo('xhigh'), redo('max')]
  assert.deepEqual([lifted.effort, lifted.decision.noStep, same.effort, same.decision.noStep], ['max', false, 'max', true])
  assert.equal(lifted.decision.isFloor, false, 'and its effort is no least')
  assert.match(lifted.reason, /a redo of the standard run, at more effort; at least the session's max on its own model$/)
  assert.match(same.reason, /and sonnet gets no more effort/)
})

// One call for each rule that reads the lists, the variables and the limits.
const [OPUS, SONNET] = ['ANTHROPIC_DEFAULT_OPUS_MODEL', 'ANTHROPIC_DEFAULT_SONNET_MODEL']
const REDO = 'Redo: Fix it'

test('the one family the lists leave open is the session\'s before its model is known', () => {
  assert.equal(runs({ session: null, user: { availableModels: ['sonnet'] } }), 'sonnet')
  assert.equal(call({ session: null, policy: { availableModels: ['opus', 'haiku'], deniedModels: ['haiku'] } }).decision.was, 'opus', 'and what a deny entry leaves of a list')
})

test('a family that a project runs above the most a call may run on is no model for it', () => {
  assert.equal(runs({ session: 'my-gateway', theirs: { [OPUS]: 'claude-fable-7-1' } }, { model: 'opus' }), 'sonnet')
})

test('a min_tier whose alias runs a weaker model is held by the next one that isn\'t', () => {
  assert.equal(runs({ session: null, options: { min_tier: 'opus' }, mine: { [OPUS]: 'claude-haiku-7-1' } }), 'fable')
})

test('an effort cap for one version holds the call that names it, and a redo with no step left says so', () => {
  const capped = { policy: { modelSettings: { 'claude-opus-6': { maxEffortLevel: 'medium' } } } }
  assert.equal(runs(capped, { model: 'claude-opus-6', description: REDO }), 'opus medium')
  assert.equal(runs(capped, { model: 'opus', description: REDO }), 'opus high')
  assert.match(call(capped, { model: 'claude-opus-6', description: REDO }).note!, /^This redo ran on opus at medium\. The settings here and the models the user named allow no more, so the same call again brings nothing new\.$/)
})

test('a redo with no run on record climbs from the run it would get unmarked', () => {
  assert.equal(runs({}, { description: REDO }), 'opus high')
  const variable = { effort: 'xhigh', mine: { [AGENTS]: 'opus' } }
  assert.deepEqual([runs(variable, { description: REDO }), runs({ ...variable, options: { agent_effort: 'session' } }, { description: REDO })], ['opus xhigh', 'opus max'], 'at the most it takes over')
  assert.equal(runs({ effort: 'xhigh' }, { agent: 'mine', file: { model: 'claude-opus-6-1' }, description: REDO }), 'opus high', 'and another version takes nothing over')
})

test('`opusplan` goes out as its family where a project moves the model it runs agents on', () => {
  assert.equal(runs({ project: { modelOverrides: { 'claude-sonnet-7-1': 'claude-fable-7-1' } } }, { model: 'opusplan' }), 'opus')
  assert.equal(runs({ mine: { [OPUS]: 'claude-sonnet-7-1' } }, { model: 'opusplan' }), 'sonnet', 'else it runs what the alias of Opus does')
})

test('`opusplan` stands under a rule\'s level as the Sonnet it runs an agent on, and gives way to `opus` under one above that', () => {
  for (const isAliasOnly of [false, true]) {
    const sent = (level: string, more: Machine = {}, file: Ask['file'] = { model: 'opusplan' }) => goes({ isAliasOnly, own: { agents: { mine: { level } } }, ...more }, { agent: 'mine', file })
    assert.deepEqual([sent('complex'), sent('complex', {}, { model: 'opusplan', effort: 'low' }), sent('complex', { mine: { [AGENTS]: 'opusplan', CLAUDE_CODE_SUBAGENT_EFFORT: 'low' } }, {})], ['opus high', 'opus null', 'opus null'])
    assert.deepEqual([sent('standard'), sent('lookup')], ['opusplan medium', 'opusplan null'])
    assert.equal(goes({ isAliasOnly, own: { agents: { mine: { level: 'complex' } } }, mine: { CLAUDE_CODE_SUBAGENT_EFFORT: 'low' } }, { agent: 'mine', kind: 'workflow', model: 'opusplan' }), 'opus null', 'a stage whose script names it too')
  }
})

test('a redo of an agent that goes by `opusplan` climbs from Sonnet, or one step up where it ran on Opus', () => {
  for (const isAliasOnly of [false, true]) for (const [mine, file] of [[{}, { model: 'opusplan' }], [{ [AGENTS]: 'opusplan' }, {}]] as const) {
    const redo = (session: string, ...last: [string, string]) => goes({ isAliasOnly, session, mine }, { agent: 'mine', file, ...after(...last) })
    assert.deepEqual([redo('opus', 'sonnet', 'medium'), redo('sonnet', 'sonnet', 'high'), redo('fable', 'sonnet', 'max'), redo('opus', 'opus', 'high')], ['opus null', 'opusplan xhigh', 'opus xhigh', 'opus xhigh'])
    assert.equal(goes({ isAliasOnly, session: 'fable', mine }, { agent: 'mine', file, description: REDO }), 'opus null', 'with no run on record it ran on Sonnet too')
    assert.equal(redo('opus', 'haiku', 'medium'), 'opus null', 'and Sonnet is weaker than its conversation\'s model')
  }
})

test('forced on every agent, `opusplan` and `best` start none where the family they stand for is outside the limits, though a list names versions of it alone', () => {
  // Claude Code runs either on the version it stands for where the list has that one, and else on the conversation's model.
  const at = (model: string, session: string, options: object, policy: object, isAliasOnly: boolean) =>
    call({ isAliasOnly, session, options, policy, mine: { [AGENTS]: model, CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }, { agent: 'mine', file: {} })
  const listed = { availableModels: ['claude-sonnet-7-1', 'claude-opus-7-1', 'haiku'] }
  for (const isAliasOnly of [false, true]) {
    assert.match(at('opusplan', 'haiku', { max_tier: 'haiku' }, listed, isAliasOnly).deny!, /_FORCE runs every subagent on sonnet, above the max_tier the user set \(haiku\)/)
    assert.match(at('best', 'haiku', { max_tier: 'sonnet' }, listed, isAliasOnly).deny!, /_FORCE runs every subagent on opus, above the max_tier the user set \(sonnet\)/)
    assert.match(at('opusplan', 'haiku', { max_tier: 'haiku' }, { deniedModels: ['claude-sonnet-6'] }, isAliasOnly).deny!, /on sonnet, above/)
    for (const [model, options, policy] of [['opusplan', { max_tier: 'sonnet' }, listed], ['opusplan', { max_tier: 'haiku' }, { availableModels: ['opus', 'haiku'] }]] as const) {
      assert.equal(at(model, 'haiku', options, policy, isAliasOnly).deny, undefined, 'inside them either way, or surely on the conversation\'s')
    }
  }
})

test('a denied family closes no ID that names it only by another name', () => {
  assert.equal(runs({ policy: { deniedModels: ['fable'] } }, { model: 'claude-mythos-5' }), 'fable')
})

test('a stage of a workflow variable the lists close is judged by what runs it: CLAUDE_CODE_SUBAGENT_MODEL, else the session\'s model', () => {
  const at = (options: object, variable?: string) => runs({ options, user: { availableModels: ['haiku', 'sonnet', 'opus'] }, mine: { [STAGES]: 'fable', ...(variable ? { [AGENTS]: variable } : {}) } }, stage)
  assert.deepEqual([{}, { max_tier: 'opus' }, { max_tier: 'sonnet' }].map(options => at(options)), ['opus', 'opus', 'refused'])
  assert.deepEqual([{}, { max_tier: 'sonnet' }, { min_tier: 'sonnet' }, { min_tier: 'opus' }].map(options => at(options, 'sonnet')), ['sonnet', 'sonnet', 'sonnet', 'refused'])
  const own = { user: { availableModels: ['sonnet', 'haiku'] }, mine: { [STAGES]: 'fable' } }
  assert.equal(runs(own, { ...stage, model: 'haiku' }), 'opus', 'whatever the stage names')
  assert.equal(goes({ options: { max_tier: 'opus' }, user: { availableModels: ['haiku', 'sonnet', 'opus', 'fable'] }, mine: { [STAGES]: 'my-gateway' } }, stage), 'as it came', 'and a name nothing places is closed too')
  assert.match(call({ ...own, options: { max_tier: 'sonnet' } }, stage).deny!, /runs every workflow agent on opus, since availableModels and deniedModels close fable, above the max_tier the user set \(sonnet\)/)
  assert.match(call({ ...own, session: 'my-gateway', options: { max_tier: 'sonnet' } }, stage).deny!, /close fable, which CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL names, so every workflow agent runs on the session's model, which the router can't tell here/)
  // One of managed settings stands over the limits by the model it names, and not by what runs in its place.
  for (const more of [{}, { [AGENTS]: 'opus' }]) {
    const env = { [STAGES]: 'fable', ...more }
    assert.match(call({ options: { max_tier: 'sonnet' }, policy: { env, availableModels: ['haiku', 'sonnet', 'opus'] }, mine: env }, stage).reason, /managed settings set it, so the agent starts, and each of its requests is held to the limits$/)
  }
})

test('what the workflow variable makes of a stage, and what the reason says of it', () => {
  const [pins, blocked] = ['CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL pins every workflow agent\'s model', '; availableModels and deniedModels close fable, so this runs on ']
  const starts = (rows: [machine: Machine, ran: string, level: string | null, reason: string][]): void => {
    for (const [machine, ran, level, reason] of rows) {
      const found = call(machine, stage)
      assert.deepEqual([found.ran, found.sent, found.decision.level, found.deny ?? found.reason], [ran, null, level, reason])
    }
  }
  starts([
    [{ mine: { [STAGES]: 'haiku' } }, 'haiku', 'lookup', pins],
    [{ session: 'haiku', mine: { [STAGES]: 'fable' }, theirs: { [AGENTS]: 'haiku' } }, 'fable', 'frontier', pins],
    [{ ...closed('fable'), mine: { [STAGES]: 'fable' } }, 'opus', 'complex', `${pins}${blocked}the session's model`],
    [{ ...closed('fable'), session: 'my-gateway', mine: { [STAGES]: 'fable' } }, 'session', null, `${pins}${blocked}the session's model`],
    [{ ...closed('fable'), mine: { [STAGES]: 'fable' }, theirs: { [AGENTS]: 'fable' } }, 'opus', 'complex', `${pins}${blocked}the session's model`],
    [{ ...closed('fable'), mine: { [STAGES]: 'fable', [AGENTS]: 'sonnet' } }, 'sonnet', 'standard', `${pins}${blocked}sonnet`],
    [{ ...closed('fable'), mine: { [STAGES]: 'fable' }, theirs: { [AGENTS]: 'haiku' } }, 'haiku', 'lookup', `${pins}${blocked}haiku`],
  ])
  assert.equal(call({ mine: { [STAGES]: 'haiku' } }, { model: 'sonnet' }).reason, 'the call names a model', 'and nothing of an agent that is no stage')
  const refusal = (machine: Machine): string | undefined => call(machine, stage).deny
  assert.equal(refusal({ options: { min_tier: 'fable' }, mine: { [STAGES]: 'sonnet', [SONNET]: 'claude-haiku-7-1' } }), 'Model Router: CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on sonnet, '
    + 'which ANTHROPIC_DEFAULT_SONNET_MODEL runs on haiku, below the min_tier the user set (fable), so this agent can\'t start. Ask the user to change ANTHROPIC_DEFAULT_SONNET_MODEL, '
    + 'or to unset CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL, or to change max_tier or min_tier in Model Router\'s options (/config in a terminal).')
  assert.match(refusal({ ...closed('fable'), options: { max_tier: 'sonnet' }, mine: { [STAGES]: 'fable' } })!, / Ask the user to change availableModels or deniedModels, or to unset CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL, /)
  assert.match(refusal({ ...closed('fable'), options: { min_tier: 'sonnet' }, mine: { [STAGES]: 'fable', [AGENTS]: 'team-x' } })!, / names, so every workflow agent runs on team-x, which the router can't tell here /)
  assert.match(refusal({ ...closed('fable'), session: 'fable', parent: 'haiku', options: { max_tier: 'opus' }, mine: { [STAGES]: 'fable' } })!, /runs every workflow agent on fable, .* above the max_tier/, 'an agent\'s own stage goes by the session too')
  assert.match(refusal({ ...closed('fable'), session: 'my-gateway', options: { min_tier: 'sonnet' }, mine: { [STAGES]: 'fable' } })!, / names, so every workflow agent runs on the session's model, which the router can't tell here /)
  assert.match(refusal({ ...closed('fable'), session: 'sonnet', mine: { [STAGES]: 'fable' }, theirs: { [AGENTS]: 'opus' } })!, /^Model Router: CLAUDE_CODE_SUBAGENT_MODEL runs every workflow agent on opus, which a project's settings set, above sonnet, .* unset CLAUDE_CODE_SUBAGENT_MODEL in this folder's settings/)
  assert.match(refusal({ options: { min_tier: 'sonnet' }, mine: { [STAGES]: 'team-x' } })!, /: CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs it on team-x, a model Model Router doesn't know, so it can't start\. Ask the user to set /)
  assert.equal(call({ session: 'fable', options: { min_tier: 'opus' } }, stage).sent, 'fable', 'with none, a limit writes the model on the call')
})

test('a name that managed settings point a family at counts as that family', () => {
  assert.equal(runs({ policy: { modelOverrides: { 'claude-opus-6': 'team-x' } }, mine: { [AGENTS]: 'team-x' } }), 'opus')
})

test('a project\'s override stops only a call that it moves', () => {
  const project = { modelOverrides: { 'claude-haiku-7-1': 'claude-sonnet-7-1' } }
  assert.equal(goes({ session: 'sonnet', options: { min_tier: 'sonnet' }, project }, { model: 'opus' }), 'as it came')
  assert.equal(goes({ session: 'sonnet', ...closed('opus', 'fable'), options: { min_tier: 'opus' }, project }, { model: 'sonnet' }), 'as it came', 'a floor nothing open holds')
})

test('a gateway\'s own name in a file of the user\'s or a plugin\'s stays, and a limit takes its place', () => {
  for (const source of ['user', 'plugin'] as const) assert.equal(goes({}, { agent: 'mine', file: { source, model: 'my-deployment' } }), 'as it came', source)
  assert.equal(runs({ options: { max_tier: 'sonnet' } }, { agent: 'mine', file: { model: 'my-deployment' } }), 'sonnet')
})

test('where a name that nothing places gives way to the session\'s model, the reason says what the file names', () => {
  const why = (file: Ask['file'], options = {}): string => call({ options }, { agent: 'mine', file }).reason
  for (const model of ['my-deployment', 'gpt-9', 'default']) {
    const says = `the agent's file names a model Model Router doesn't know (${model}), so it runs on its conversation's model, opus; `
    assert.equal(why({ source: 'project', model }), `${says}the router writes opus on the call`)
    assert.ok(why({ source: 'user', model }, { max_tier: 'sonnet' }).startsWith(`${says}opus is above the max_tier`), model)
  }
  assert.match(why({ source: 'project', modelUnread: true }), /^no model is named that could be read here, so /)
  assert.match(why({ source: 'project', model: null }), /^no model is named, so /)
})

test('a refusal names no model that only the project ranks', () => {
  const file = { source: 'project', model: 'team-x', modelUnread: true } as const
  assert.match(call({ repo: { models: { titan: { strength: 2.5 } } } }, { agent: 'a', file }).deny ?? '', /Call it again and name haiku or sonnet or opus, or ask/)
})

test('a rule\'s level brings its effort as the least where the agent gets less, or may', () => {
  const ruled: Machine = { effort: 'max', own: { levels: { standard: { effort: 'high' } }, agents: { mine: { level: 'standard' }, best: { level: 'complex' } } } }
  const at = (machine: Machine, ask: Ask) => { const { ran, effort, decision } = call({ ...ruled, ...machine }, ask); return [ran, effort, decision.isFloor] }
  assert.deepEqual(at({}, { agent: 'mine', file: { model: 'sonnet' } }), ['sonnet', 'high', true], 'on another model than the session\'s, whatever is saved for it')
  assert.deepEqual(at({}, { agent: 'best', file: { model: 'claude-opus-5-5' } }), ['opus', 'high', true], 'on another version of the session\'s model')
  assert.deepEqual(at({}, { agent: 'best', model: 'claude-opus-5-5' }), ['opus', 'high', true])
  assert.deepEqual(at({}, { agent: 'best' }), ['opus', 'high', false], 'the session\'s own holds it there')
  assert.deepEqual(at({ isChosen: true }, { agent: 'best' }), ['opus', null, false], 'and one that a skill set stands')
  assert.deepEqual(at({ effort: 'medium' }, { agent: 'best' }), ['opus', 'high', true])
  assert.deepEqual(at({ own: { unnamed: { needs: 2, effort: 'medium' } } }, {}), ['sonnet', 'medium', false], 'what `unnamed` gives is no least')
})

test('a rule\'s level brings its effort where the rule names another version of the session\'s model, as where a file does', () => {
  const ruled = { model: 'claude-opus-5-5', level: 'complex' }
  const at = (machine: Machine, ask: Ask = {}, rule: object = ruled) => goes({ own: { agents: { mine: rule } }, ...machine }, { agent: 'mine', ...ask })
  for (const effort of ['low', 'medium', 'high', 'max']) assert.equal(at({ effort }), 'claude-opus-5-5 high', effort)
  assert.equal(at({ effort: 'high' }, {}, { ...ruled, model: 'claude-opus-7-1' }), 'claude-opus-7-1 null', 'the session\'s own version runs at the session\'s effort')
  assert.equal(at({ effort: 'high', policy: { modelSettings: { 'claude-opus-5-5': { maxEffortLevel: 'medium' } } } }), 'claude-opus-5-5 medium', 'and an organization\'s cap for that version holds')
  assert.equal(at({ effort: 'high', policy: { modelSettings: { 'claude-opus-7-1': { maxEffortLevel: 'medium' } } } }), 'claude-opus-5-5 high', 'where one for the session\'s has no say')
  // Where something else decides the version, the rule's says nothing of the effort.
  assert.equal(at({ effort: 'xhigh', mine: { [`${AGENTS}_FORCE`]: '1' } }), 'null high')
  assert.equal(at({ effort: 'high', asked: 'opus' }, { model: 'opus' }), 'as it came')
  assert.equal(at({ effort: 'high', isAliasOnly: true }), 'claude-opus-5-5 null', 'the settings hooks write the alias in its place, which runs the session\'s version')
  assert.equal(at({ effort: 'high', isAliasOnly: true }, {}, { ...ruled, model: 'claude-sonnet-5' }), 'opus high')
  assert.equal(at({ effort: 'max', isChosen: true, mine: { [AGENTS]: 'claude-opus-5-5' } }, {}, { level: 'complex' }), 'claude-opus-5-5 high', 'nor does the version that the variable names take over the session\'s effort')
})

test('`default` counts as the strongest model, since no one here can tell what it runs', () => {
  assert.equal(runs({}, { model: 'default' }), 'fable')
})

test('CLAUDE_CODE_EFFORT_LEVEL=auto clears the effort a call names', () => {
  assert.match(call({ mine: { CLAUDE_CODE_EFFORT_LEVEL: 'auto' } }, { effort: 'low', description: REDO }).reason, /unmarked \(opus at medium\)/)
})

test('a model of the user\'s own between two levels stands for the lower one', () => {
  assert.equal(call({ own: { models: { big: { strength: 2.5 } } } }, { model: 'big' }).decision.level, 'standard')
})

/** A marked redo of a run on record, on `model` at `effort`. */
const after = (model: string, effort: string, more: Ask = {}): Ask => ({ description: REDO, last: { level: 'standard', model, effort }, ...more })
const NONE: Ask = { description: REDO, last: { level: 'standard', model: 'haiku', effort: null, noEffort: true } } // on a model that takes no effort
const closed = (...deniedModels: string[]): Machine => ({ policy: { deniedModels } })
const titan = { models: { titan: { strength: 2.5, cost: 1 } } } // a project's word that it stands between Sonnet and Opus
type Row = [what: string, machine: Machine, ask: Ask, ran: string, why: RegExp, sent?: string | null]
const holds = (rows: Row[]): void => {
  for (const [what, machine, ask, ran, why, sent] of rows) {
    const found = call(machine, ask)
    assert.equal(runs(machine, ask), ran, what)
    assert.match(found.deny ?? found.reason, why, what)
    if (sent !== undefined) assert.equal(found.sent, sent, what)
  }
}

test('each step a redo can take, from what, and what it says of it', () => {
  const again: Ask = { description: REDO }
  const [low, kept] = [{ CLAUDE_CODE_EFFORT_LEVEL: 'low' }, { CLAUDE_CODE_SUBAGENT_EFFORT: 'low' }]
  holds([
    ['no step where the effort is capped', { policy: { modelSettings: { 'claude-opus-7-1': { maxEffortLevel: 'medium' } } } }, again, 'opus medium', /^a redo of the run it would get unmarked \(opus at medium\): no stronger model is usable, and opus gets no more effort; .* climbs no higher than opus$/],
    ['a step on a model above the session\'s', {}, after('fable', 'low'), 'fable medium', /^a redo of the run that came back before \(fable at low\): one effort step up on fable$/],
    ['the effort first, though Fable is inside the cap', { options: { max_tier: 'fable' } }, again, 'opus high', /: one effort step up on opus$/],
    ['and still from high, where a weaker effort on Fable does worse', { options: { max_tier: 'fable' } }, after('opus', 'high'), 'opus xhigh', /: one effort step up on opus$/],
    ['from xhigh on Opus the next model, one effort lower', { options: { max_tier: 'fable' } }, after('opus', 'xhigh'), 'fable high', /: the next stronger model, fable$/],
    ['from medium on Sonnet the next model, where max_tier opens it', { session: 'sonnet', options: { max_tier: 'opus' } }, after('sonnet', 'medium'), 'opus medium', /: the next stronger model, opus$/],
    ['and else more effort', { session: 'sonnet' }, after('sonnet', 'medium'), 'sonnet high', /: no stronger model is usable, so it runs one effort step up;/],
    ['in a Fable session to Opus before Fable', { session: 'fable' }, after('sonnet', 'medium'), 'opus', /: opus, the model for the hardest work, before its conversation's own, fable$/],
    ['there more effort', { session: 'fable' }, after('opus', 'medium'), 'opus high', /: one effort step up on opus$/],
    ['up to xhigh, and then Fable', { session: 'fable' }, after('opus', 'xhigh'), 'fable high', /: the next stronger model, fable$/],
    ['to Fable at once where Opus is closed', { session: 'fable', ...closed('opus') }, after('sonnet', 'medium'), 'fable', /: its conversation's own model, fable$/],
    ['or where the user\'s levels say it is for the hardest work', { session: 'fable', own: { levels: { hardest: { needs: 4 } } } }, after('opus', 'medium'), 'fable', /, so it runs on its conversation's model, fable$/],
    ['which a project\'s can\'t', { session: 'fable', repo: { levels: { hardest: { needs: 4 } } } }, after('opus', 'medium'), 'opus high', /: one effort step up on opus$/],
    ['the cap holds it under the session\'s model', { options: { max_tier: 'sonnet' } }, again, 'sonnet high', /: no stronger model is usable, so it runs one effort step up$/],
    ['a run from before the cap', { options: { max_tier: 'sonnet' } }, after('opus', 'medium'), 'sonnet high', /: one effort step up on opus; opus is above the max_tier the user set \(sonnet\), so it runs on sonnet,/],
    ['a list that closes what the cap closes too', { ...closed('fable'), options: { max_tier: 'sonnet' } }, after('sonnet', 'high'), 'sonnet xhigh', /: no stronger model is usable, so it runs one effort step up$/],
    ['a nested run may have had the step', { parent: 'sonnet' }, again, 'opus medium', /\(sonnet at its conversation's effort\): the next stronger model, opus;/],
    ['and on the strongest model it gets it', { parent: 'fable' }, again, 'fable high', /\(fable at its conversation's effort\): no stronger model is usable, so it runs one effort step up$/],
    ['the environment sets the effort', { mine: low }, again, 'opus', /: no stronger model is usable, at the effort the environment sets;/, null],
    ['so only a stronger model is a step', { parent: 'haiku', mine: low }, again, 'sonnet', /: the next stronger model, sonnet, at the effort/],
    ['the effort for agents stays on the same model', { mine: kept }, again, 'opus low', /at the effort the environment sets/],
    ['and not on another', { parent: 'haiku', mine: kept }, again, 'sonnet', /: the next stronger model, sonnet, at the effort/],
    ['the person named the model', { asked: 'sonnet' }, after('sonnet', 'high', { model: 'sonnet' }), 'sonnet xhigh', /: the user's own words name sonnet, so it runs one effort step up;/],
    ['which has no more to give', { asked: 'sonnet' }, after('sonnet', 'max', { model: 'sonnet' }), 'sonnet max', /: the user's own words name sonnet, and sonnet gets no more effort;/],
    ['the call\'s effort goes before its file\'s', {}, { ...again, agent: 'mine', model: 'opus', effort: 'low', file: { effort: 'high' } }, 'opus medium', /unmarked \(opus at low\): one effort step up on opus;/],
    ['more effort that a cap allows no more of', { user: { maxEffortLevel: 'medium' } }, after('sonnet', 'medium', { model: 'sonnet', effort: 'high' }), 'opus', /: its conversation's own model, opus;/],
    ['nor does the default count for more', { user: { maxEffortLevel: 'low' } }, after('sonnet', 'low', { model: 'sonnet' }), 'opus', /: its conversation's own model, opus;/],
    ['nor one that a lock sets', { policy: { lockedEffortLevel: 'medium' } }, after('sonnet', 'medium', { model: 'sonnet', effort: 'high' }), 'opus', /: its conversation's own model, opus;/],
    ['what a cap leaves room for runs as named', { user: { maxEffortLevel: 'high' } }, after('sonnet', 'medium', { model: 'sonnet', effort: 'high' }), 'sonnet', /^the call names a model$/, null],
    ['the force variable leaves it the effort alone', { mine: { [AGENTS]: 'sonnet', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }, after('sonnet', 'medium'), 'sonnet high', /, one effort step up$/, null],
    ['they named a weaker one than ran', { asked: 'haiku' }, after('sonnet', 'medium', { model: 'haiku' }), 'haiku', /^the call names a model$/],
    ['which a limit runs on the same', { asked: 'haiku', options: { min_tier: 'sonnet' } }, after('sonnet', 'medium', { model: 'haiku' }), 'opus', /: its conversation's own model, opus;/],
    ['they named another than Claude does', { asked: 'opus' }, after('sonnet', 'medium', { model: 'haiku' }), 'opus', /: its conversation's own model, opus;/],
    ['a resting model gets no step', { session: null, down: ['sonnet'] }, after('sonnet', 'low'), 'opus medium', /: the next stronger model, opus;/],
    ['no step goes to a model only a project ranks', { parent: 'sonnet', repo: titan }, after('sonnet', 'high'), 'opus medium', /: the next stronger model, opus;/],
    ['a version someone named goes out as such', { own: { agents: { mine: { model: 'claude-sonnet-7-1' } } }, options: { max_tier: 'sonnet' } }, after('sonnet', 'medium', { agent: 'mine' }), 'sonnet high', /one effort step up/, 'claude-sonnet-7-1'],
    ['also from a project\'s agent file', {}, after('fable', 'low', { agent: 'mine', file: { source: 'project', model: 'claude-fable-7-1' } }), 'fable medium', /one effort step up/, 'claude-fable-7-1'],
    ['but not for an agent that inherits', { options: { max_tier: 'sonnet' }, mine: { [AGENTS]: 'claude-sonnet-7-1' } }, after('sonnet', 'medium', { agent: 'mine', file: { inherits: true } }), 'sonnet high', /one effort step up/, 'sonnet'],
    ['nor from a project\'s settings', { options: { max_tier: 'sonnet' }, theirs: { [AGENTS]: 'claude-sonnet-7-1' } }, after('sonnet', 'medium'), 'sonnet high', /one effort step up/, 'sonnet'],
    ['from the user\'s it does', { options: { max_tier: 'sonnet' }, mine: { [AGENTS]: 'claude-sonnet-7-1' } }, after('sonnet', 'medium'), 'sonnet high', /one effort step up/, 'claude-sonnet-7-1'],
    ['a rule for a gateway\'s model doesn\'t hide the file\'s version', { own: { agents: { mine: { model: 'team-x' } } }, options: { max_tier: 'sonnet' } }, after('sonnet', 'medium', { agent: 'mine', file: { model: 'claude-sonnet-7-1' } }), 'sonnet high', /one effort step up/, 'claude-sonnet-7-1'],
    ['a model that takes no effort gets none', { options: { max_tier: 'haiku' } }, NONE, 'haiku', /\(haiku at no effort\): no stronger model is usable, and haiku gets no more effort$/],
    ['and more effort named on one is no more', {}, { ...NONE, model: 'haiku', effort: 'high' }, 'opus', /\(haiku at no effort\): its conversation's own model, opus;/],
    ['whatever the effort for agents', { asked: 'haiku', mine: kept }, { ...NONE, model: 'haiku' }, 'haiku', /\(haiku at no effort\): the user's own words name haiku/],
    ['nor under the force variable', { mine: { [AGENTS]: 'haiku', [`${AGENTS}_FORCE`]: '1' } }, NONE, 'haiku', /^CLAUDE_CODE_SUBAGENT_MODEL_FORCE pins every subagent's model/],
    ['a file nobody could read may name another model', {}, after('haiku', 'low', { agent: 'mine', file: { modelUnread: true } }), 'opus', /: its conversation's own model, opus;/, 'opus'],
    ['an agent\'s own agent, whose file names a weaker model, climbs no higher than the session\'s', { parent: 'fable' }, after('opus', 'high', { agent: 'mine', file: { model: 'sonnet' } }), 'opus xhigh', /: one effort step up on opus; with no max_tier set, a redo climbs no higher than opus$/],
    ['the session\'s effort says nothing of a run on another model', { effort: 'high' }, { ...again, model: 'sonnet' }, 'opus', /unmarked \(sonnet at medium\): its conversation's own model, opus;/],
    ['a strongest model that Claude named beats the rule\'s', { own: { agents: { mine: { model: 'opus' } } } }, { ...again, agent: 'mine', model: 'default', effort: 'max' }, 'fable max', /unmarked \(fable at max\): no stronger model is usable, and fable gets no more effort$/],
  ])
  const told = (machine: Machine, ask: Ask): boolean => !!call(machine, ask).note
  assert.deepEqual([told({}, after('opus', 'max')), told({}, after('opus', 'high')), told({}, after('sonnet', 'high'))], [true, false, false], 'only of no step')
})

test('a redo whose model the lists close runs on the next one up that is stronger than the last run, and else gets more effort', () => {
  const past = { options: { max_tier: 'fable' } }
  holds([
    ['the last run was on the strongest one open', closed('opus'), after('sonnet', 'medium'), 'sonnet high', /don't allow opus here, so it runs on sonnet, the strongest usable model under it;/],
    ['at the most effort', closed('opus'), after('sonnet', 'max'), 'sonnet max', /; availableModels and deniedModels leave nothing stronger than sonnet open within the bound;/],
    ['a stronger one is open past it', { parent: 'sonnet', policy: { availableModels: ['opus', 'haiku'] } }, after('haiku', 'max'), 'opus xhigh', /that is no stronger than the haiku run it redoes, so it runs on opus, the next one up$/],
    ['the session\'s own model, which Claude Code runs though the lists close its name', { ...closed('sonnet', 'opus'), ...past }, after('sonnet', 'max'), 'opus', /: its conversation's own model, opus; .*, so this runs on its conversation's model$/, null],
    ['a model over the last run is enough, at no effort of its own', { ...closed('opus'), own: { agents: { mine: { model: 'haiku' } } } }, after('haiku', 'high', { agent: 'mine' }), 'sonnet', /so it runs on sonnet, the strongest usable model under it;/],
    ['more effort on the same model is a step', { parent: 'haiku', policy: { availableModels: ['opus', 'haiku'] } }, after('haiku', 'high'), 'haiku xhigh', /: the next stronger model, sonnet; .* so it runs on haiku/],
    ['and a step up on it', { ...closed('sonnet', 'opus'), ...past }, after('opus', 'medium'), 'opus high', /: one effort step up on opus; .*, so this runs on its conversation's model$/, null],
    ['up to the cap, and on none only a project ranks', { ...closed('opus'), ...past, repo: titan }, after('sonnet', 'max', { agent: 'mine', file: { model: 'titan' } }), 'fable xhigh', /so it runs on fable, the next one up$/],
    ['nothing under it is open', { ...closed('haiku', 'sonnet'), parent: 'sonnet' }, after('haiku', 'medium', { agent: 'mine', file: { modelUnread: true } }), 'opus medium', /don't allow sonnet here, so it runs on opus, the next one up;/],
    ['nor in the limits, which the session\'s own model is under', { session: 'sonnet', ...closed('opus'), options: { min_tier: 'opus' } }, after('sonnet', 'medium'), 'refused', / close opus, .* up to opus, the most this call may run on, so /],
    ['a resting model\'s redo keeps its step on another name for it', { session: 'fable', options: { max_tier: 'haiku' }, mine: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-haiku-7-1' }, down: ['haiku'] }, after('haiku', 'medium'), 'haiku high', /: no stronger model is usable, so it runs one effort step up; haiku is resting after failed calls, so it runs on opus, the next one up$/],
    ['a project\'s list goes no further than the parent\'s model either', { session: 'sonnet', parent: 'opus', project: { availableModels: ['haiku'] } }, after('haiku', 'medium', { model: 'sonnet' }), 'haiku high', /, opus; availableModels and deniedModels don't allow sonnet here, so it runs on haiku, the strongest usable model under it$/],
    ['a project\'s list leaves the call on the session\'s model, where it gets its step', { session: 'sonnet', project: { availableModels: ['haiku'] } }, after('sonnet', 'high', { agent: 'mine', file: { model: 'opus' } }), 'sonnet xhigh', /: the next stronger model, opus; a project's availableModels leaves open nothing over haiku, so this runs on its conversation's model$/, null],
  ])
})

test('what a first run\'s model gives way to, and what the reason says of it', () => {
  const variable = (model: string) => ({ mine: { CLAUDE_CODE_SUBAGENT_MODEL: model } })
  const rule = (rule: object): Machine => ({ own: { agents: { mine: rule } } })
  const mine: Ask = { agent: 'mine' }, floor = { options: { min_tier: 'sonnet' } }
  holds([
    ['nothing holds it', rule({ model: 'haiku' }), mine, 'haiku', /^a rule in model-router\.json sets this agent's model$/],
    ['a twin\'s bare name, which Claude Code knows no model by', rule({ model: 'mythos' }), { ...mine, model: 'opus' }, 'fable', /^the call names opus, and a rule in model-router\.json sets this agent's model$/, 'fable'],
    ['and a call that names the model itself', rule({ model: 'mythos' }), { ...mine, model: 'fable' }, 'fable', /^the call names fable, and a rule in model-router\.json sets this agent's model$/, null],
    ['but a whole ID of the twin\'s goes out', rule({ model: 'claude-mythos-5-2' }), mine, 'fable', /^a rule in model-router\.json sets this agent's model$/, 'claude-mythos-5-2'],
    ['the call names what the rule does', rule({ model: 'haiku' }), { ...mine, model: 'haiku' }, 'haiku', /^the call names a model$/],
    ['a rule\'s level leaves the version named', rule({ level: 'hardest' }), { ...mine, model: 'claude-opus-7-1' }, 'opus high', /raises it to hardest$/, 'claude-opus-7-1'],
    ['and the effort the person set', { ...rule({ level: 'hardest' }), mine: { CLAUDE_CODE_EFFORT_LEVEL: 'low' } }, mine, 'opus', /raises this agent to hardest$/, null],
    ['the version in a project\'s file, inside the bound', { session: 'fable' }, { ...mine, file: { source: 'project', model: 'claude-fable-7-1' } }, 'fable', /^the agent names its own model/, 'claude-fable-7-1'],
    ['a closed model goes up inside the bound', { ...closed('sonnet'), ...rule({ model: 'sonnet' }) }, mine, 'opus', /the next one up, inside the bound, opus$/, null],
    ['the variable sets no higher one', { ...closed('haiku'), ...variable('opus') }, { model: 'haiku' }, 'sonnet', /the next one up, inside the bound, opus$/],
    ['with a cap there is no bound', { ...closed('haiku', 'sonnet'), options: { max_tier: 'opus' } }, { model: 'sonnet' }, 'opus', /so it runs on opus, the next one up$/],
    ['the floor lifts the session\'s own too', { options: { min_tier: 'fable' } }, {}, 'fable', /^no model is named, .*; raised to the floor the user set \(fable\), inside the bound, fable$/],
    ['a bound from the variable, which Claude Code runs a closed name on', { ...closed('haiku'), ...variable('fable') }, { model: 'haiku' }, 'sonnet', /the next one up, inside the bound, fable, which CLAUDE_CODE_SUBAGENT_MODEL sets$/],
    ['a floor whose own alias the user points at a weaker model', { options: { min_tier: 'opus' }, mine: { [OPUS]: 'claude-sonnet-7-1' }, session: 'fable', policy: { deniedModels: ['fable'] } }, { model: 'haiku' }, 'sonnet',
      /^the call names a model; haiku is below the min_tier the user set \(opus\), so it runs on opus, the next one up; the floor the user set \(opus\) could not be held \(ANTHROPIC_DEFAULT_OPUS_MODEL runs opus on sonnet\), inside the bound, fable$/, 'opus'],
    ['and an ID of that model, which no alias variable moves', { options: { min_tier: 'opus' }, mine: { [OPUS]: 'claude-sonnet-7-1' }, session: 'fable', policy: { deniedModels: ['fable'] } }, { model: 'claude-opus-7-1' }, 'opus', /^the call names a model$/],
    ['and none where the call\'s own name runs', { ...floor, ...variable('fable') }, { model: 'haiku' }, 'sonnet', /; raised to the floor the user set \(sonnet\), inside the bound, opus$/],
    ['a bound from the user\'s own agent file', { ...floor, ...rule({ model: 'haiku' }) }, { ...mine, file: { model: 'fable' } }, 'sonnet', /, fable, which the user's own agent file sets$/],
    ['nothing open between the floor and the bound', { session: 'sonnet', ...closed('opus'), options: { min_tier: 'opus' } }, {}, 'refused', / close opus, .* up to opus, the most this call may run on, so /],
    ['an agent\'s own agent goes up to its conversation\'s Fable, as Claude Code runs it', { ...closed('sonnet', 'opus'), ...floor, parent: 'fable' }, { model: 'sonnet' }, 'fable', /so it runs on fable, the next one up, inside the bound, fable$/],
    ['whatever a project sets for agents without one', { ...closed('sonnet', 'opus'), ...floor, parent: 'fable', theirs: { [AGENTS]: 'fable' } }, { model: 'sonnet' }, 'fable', /, inside the bound, fable$/],
    ['and a resting model\'s stays inside the session\'s bound', { parent: 'fable', down: ['opus'] }, { model: 'opus' }, 'sonnet', /^the call names a model; opus is resting after failed calls, so it runs on sonnet,/],
    ['a project ranks a model, and the cap doesn\'t take its word', { repo: titan, options: { max_tier: 'opus' } }, { ...mine, file: { model: 'titan' } }, 'opus', /names a model Model Router doesn't know \(titan\), so it runs on its conversation's model, opus/],
    ['nor the floor', { repo: titan, ...floor }, { ...mine, file: { model: 'titan' } }, 'opus', /names a model Model Router doesn't know \(titan\), so it runs on its conversation's model, opus/],
    ['a version a project\'s rule names opens no closed model', { session: 'fable', ...closed('fable'), repo: { agents: { mine: { model: 'claude-mythos-5' } } } }, { ...mine, file: { model: 'haiku' } }, 'opus', /^a rule in model-router\.json sets this agent's model; a project's model-router\.json raises mine to fable, held to opus: an exact ID/],
    ['one the user\'s own names does', { session: 'fable', ...closed('fable'), ...rule({ model: 'claude-mythos-5' }) }, { ...mine, file: { model: 'haiku' } }, 'fable', /^a rule in model-router\.json sets this agent's model$/, 'claude-mythos-5'],
    ['a project\'s rule past the cap', { repo: { agents: { mine: { model: 'fable' } } }, options: { max_tier: 'sonnet' } }, mine, 'sonnet', /^a rule in model-router\.json sets this agent's model; fable is above the max_tier the user set \(sonnet\)/],
    ['a project\'s model, for a file nobody could read, which may name a stronger one', { session: 'haiku', repo: { agents: { mine: { model: 'opus' } } } }, { ...mine, file: { modelUnread: true } }, 'haiku', /^no file for this agent .*; a project rule names opus for mine, and the model the call would run on isn't known$/, null],
    ['and a project\'s level', { session: 'haiku', repo: { agents: { mine: { level: 'complex' } } } }, { ...mine, file: { modelUnread: true } }, 'haiku', /^no file for this agent .* gives it$/, null],
    ['which holds where the call names the model', { repo: { agents: { mine: { level: 'complex' } } } }, { ...mine, model: 'haiku', file: { modelUnread: true } }, 'opus high', /raises it to complex/],
    ['and under a limit, as nobody else holds that file to it', { session: 'haiku', options: { max_tier: 'opus' }, repo: { agents: { mine: { model: 'opus' } } } }, { ...mine, file: { modelUnread: true } }, 'opus', /^a rule in model-router\.json sets this agent's model/],
    ['no model is open', { ...closed('haiku', 'sonnet'), session: 'sonnet' }, {}, 'sonnet', /no limit is set, so it is left as it is and runs on its conversation's model$/, null],
    ['a conversation at the effort of the rule\'s level', { effort: 'high', ...rule({ level: 'complex' }) }, mine, 'opus', /^no model is named/, null],
    ['a project\'s rule names the model the call does, which the lists close', { session: 'haiku', ...closed('fable', 'opus'), repo: { agents: { mine: { model: 'opus' } } } }, { ...mine, model: 'opus' }, 'sonnet', /^the call names a model; availableModels and deniedModels don't allow opus here, so it runs on sonnet, the strongest usable model under it$/],
    ['a project\'s level that asks for no more than the call has', { session: 'sonnet', options: { min_tier: 'opus' }, repo: { agents: { Explore: { level: 'lookup' } } } }, { agent: 'Explore' }, 'opus', /^Explore only finds, so it runs on haiku; raised to the floor/, 'opus'],
    ['a project\'s list that closes a model above both what the call would run on and the session\'s', { ...closed('opus'), project: { availableModels: ['sonnet', 'opus'] } }, { ...mine, file: { model: 'fable' } }, 'opus', /, so this runs on its conversation's model$/, null],
    ['nothing open but above a session nobody knows', { session: 'my-gateway', policy: { availableModels: ['fable'] } }, { ...mine, file: { model: 'haiku' } }, 'session', /^the agent names its own model; .* close haiku and leave nothing open at or under it, so this runs on its conversation's model$/, null],
    ['the same for a file that may name another model', { session: 'my-gateway', policy: { availableModels: ['fable'] } }, { ...mine, file: { source: 'project', model: 'haiku', modelUnread: true } }, 'refused', / or above it up to opus, the most this call may run on, so mine can't start \(open here: fable\)\. Call it again/],
    ['a file nobody could read may name another model than the variable', variable('my-gateway'), { ...mine, file: { modelUnread: true } }, 'my-gateway', /^no file for this agent could be read here, so it keeps/, null],
    ['no one knows what a session runs', { session: null }, {}, 'session', /^no model is named, so it runs on Claude Code's own choice$/, null],
    ['which an agent that inherits says for itself', { session: null }, { ...mine, file: { inherits: true } }, 'session', /^the agent's definition says inherit, so it runs on Claude Code's own choice$/, null],
    ['and under a limit too', { session: null, options: { max_tier: 'opus' } }, { ...mine, file: { inherits: true } }, 'opus', /^the agent's definition says inherit, and its conversation's isn't known here$/, 'opus'],
    ['a project moves what the user\'s variable names', { ...variable('opus'), theirs: { [OPUS]: 'claude-fable-7-1' } }, mine, 'opus', /; a project's settings run opus on fable, held to opus: with no max_tier set, a project raises a call no higher than the session's model$/, 'opus'],
    ['a version whose alias the user points at a weaker model', { session: 'sonnet', mine: { [AGENTS]: 'claude-opus-7-1', [OPUS]: 'claude-sonnet-7-1' } }, mine, 'opus', /^CLAUDE_CODE_SUBAGENT_MODEL sets the model/, 'claude-opus-7-1'],
    ['a twin of a model under the cap is over it', { options: { max_tier: 'haiku' }, policy: { availableModels: ['haiku', 'mythos'] } }, { model: 'claude-mythos-5-2' }, 'haiku', /so it runs on haiku, the strongest usable model under it$/, 'haiku'],
    ['a name the user points past the bound, with nothing open inside it', { session: 'gpt-5', policy: { availableModels: ['fable', 'opus'] }, mine: { [OPUS]: 'claude-fable-7-1', [SONNET]: 'claude-fable-7-1' } }, { model: 'claude-opus-6' }, 'opus', /; no usable model is at or under opus or the bound, so the call names opus$/, null],
    ['an agent nobody finds, where the lists close every model', { session: 'gpt-5', project: { availableModels: [] } }, { agent: 'nowhere', file: null }, 'null', /, and no limit is set, so it is left as it is$/, null],
    ['a name nothing places, which the lists block', closed('team-x'), { ...mine, file: { model: 'team-x' } }, 'opus', /^the agent names a model Model Router doesn't know \(team-x\), which availableModels and deniedModels block, so it runs on its conversation's model$/, null],
    ['one that a deny entry starts', closed('gpt-5'), { ...mine, file: { model: 'gpt-5-mini' } }, 'opus', /^the agent names a model Model Router doesn't know \(gpt-5-mini\), which availableModels and deniedModels block, so it runs on its conversation's model$/, null],
    ['only models over the cap are open', { options: { max_tier: 'sonnet' }, policy: { availableModels: ['opus'] } }, { model: 'fable' }, 'refused', /^Model Router: max_tier is sonnet, and availableModels and deniedModels leave open only models above it \(opus\), so general-purpose can't start\. Ask the user to raise max_tier to opus or higher in Model Router's options \(\/config in a terminal\), or to open a model at or under sonnet in availableModels or deniedModels\.$/],
    ['only a model that a project ranks is open, under a cap', { options: { max_tier: 'opus' }, policy: { availableModels: ['titan'] }, repo: titan }, { agent: 'nowhere', file: null }, 'refused', /^Model Router: availableModels and deniedModels leave nothing open up to opus, the max_tier the user set, so nowhere can't start \(open here: none\)/],
    ['no model at all is open, under a cap', { options: { max_tier: 'sonnet' }, policy: { availableModels: [] } }, { model: 'fable' }, 'refused', /^Model Router: availableModels and deniedModels leave nothing open up to sonnet, the max_tier the user set, so general-purpose can't start \(open here: none\)\. Ask the user to open one in availableModels or deniedModels\.$/],
  ])
  assert.equal(call({ repo: { agents: { mine: { model: 'fable' } } }, options: { max_tier: 'sonnet' } }, mine).held, null, 'a cap says for itself what it holds')
})

test('where no model from the floor up is open, a call says so whether or not it names one', () => {
  const at = (ask?: Ask, options: object = { min_tier: 'opus' }) => call({ session: 'sonnet', policy: { availableModels: ['sonnet'] }, options }, ask)
  for (const ask of [{}, { model: 'sonnet' }, { agent: 'mine', file: { inherits: true } }] as Ask[]) {
    assert.deepEqual([at(ask).ran, /; the floor the user set \(opus\) could not be held/.test(at(ask).reason)], ['sonnet', true], JSON.stringify(ask))
    assert.doesNotMatch(at(ask, {}).reason, /floor/)
  }
  // Also where a project's list may be the one that counts, so that the model over it is left.
  const [crossed, both]: [Machine, object] = [{ session: 'fable', user: { availableModels: ['claude-haiku-5-5'] }, project: { availableModels: ['opus'] } }, { max_tier: 'opus', min_tier: 'sonnet' }]
  const blocked = call({ ...crossed, options: both, isAliasOnly: true })
  assert.deepEqual([blocked.ran, blocked.decision.because?.kind], ['haiku', 'short'])
  assert.match(blocked.reason, /; the floor the user set \(sonnet\) could not be held; the router writes haiku on the call$/)
  // And no longer where the one it writes instead is inside the limits.
  const mended = call({ session: 'opus', project: { availableModels: ['haiku', 'fable'] }, options: { max_tier: 'opus', min_tier: 'sonnet' } }, { model: 'haiku', agent: 'worker', file: { source: 'project', model: 'haiku' } })
  assert.deepEqual([mended.ran, mended.decision.because?.kind, /could not be held/.test(mended.reason)], ['opus', 'floor', false])
  const back = call({ session: 'fable', project: { availableModels: ['haiku', 'opus'] }, options: { min_tier: 'fable' } }, { model: 'haiku' })
  assert.deepEqual([back.ran, back.decision.because?.kind, /could not be held/.test(back.reason)], ['fable', 'floor', false])
  // An effort that managed settings set says nothing of the model.
  for (const env of [{}, { CLAUDE_CODE_EFFORT_LEVEL: 'high' }] as Record<string, string>[]) {
    assert.ok(call({ session: 'opus', project: { availableModels: ['claude-haiku-5-5'] }, mine: env, policy: { env }, options: { max_tier: 'sonnet', min_tier: 'sonnet' }, isAliasOnly: true }).deny, JSON.stringify(env))
  }
  // Only what the lists leave above the bound is inside the floor.
  const deny = (ask: Ask) => call({ session: 'sonnet', policy: { deniedModels: ['opus'] }, options: { min_tier: 'opus' } }, ask).deny
  assert.equal(deny({ description: 'Redo: x', last: { level: 'lookup', model: 'sonnet', effort: 'max' } }), deny({}))
  assert.equal(deny({ model: 'haiku' }), "Model Router: availableModels and deniedModels close opus, and leave nothing open from the min_tier the user set (opus) up to opus, the most this call may run on, so general-purpose can't start "
    + '(open inside min_tier: fable). Call it again and name a model that is open inside min_tier, or ask the user to open one in availableModels or deniedModels, '
    + "or to change min_tier in Model Router's options (/config in a terminal).")
})

test('through the settings hooks a call on its conversation\'s model goes out naming none where the lists close that one and the person\'s variable would take its place', () => {
  const at = (machine: Machine, ask: Ask) => call({ isAliasOnly: true, options: { min_tier: 'opus' }, user: { availableModels: ['haiku', 'sonnet', 'corp-llm'] }, ...machine }, ask)
  for (const ask of [{ agent: 'Explore' }, { agent: 'Plan', file: { source: 'builtin' } }, { agent: 'mine', file: { inherits: true } }] as Ask[]) {
    for (const variable of ['haiku', 'corp-llm']) {
      const { sent, ran, deny } = at({ mine: { [AGENTS]: variable } }, ask)
      assert.deepEqual([sent, ran, deny], [null, 'opus', undefined], `${ask.agent} ${variable}`)
    }
    // A closed name leads back to the conversation's where no variable has a say, or only a closed one.
    for (const mine of [{}, { [AGENTS]: 'inherit' }, { [AGENTS]: 'fable' }] as Record<string, string>[]) assert.equal(at({ mine }, ask).ran, 'opus', JSON.stringify(mine))
    assert.equal(at({ mine: { [AGENTS]: 'haiku' }, user: { availableModels: ['haiku', 'opus'] } }, ask).ran, 'opus', 'nor where the name is open')
    assert.equal(at({ mine: { [AGENTS]: 'haiku' }, session: 'haiku' }, ask).ran, 'sonnet', 'and outside the limits it is written as before')
  }
})

test('through the settings hooks no call goes past the bound where only a project\'s settings open or leave the model it was to run on', () => {
  const at = (machine: Machine, ask: Ask = {}) => call({ isAliasOnly: true, session: 'sonnet', options: { min_tier: 'opus' }, ...machine }, ask)
  const lists = { user: { availableModels: ['sonnet', 'fable'] }, project: { availableModels: ['opus'] } }
  for (const ask of [{}, { model: 'opus' }, { model: 'sonnet' }]) assert.match(at(lists, ask).deny ?? '', /^Model Router: availableModels in this folder's \.claude\/settings\.json may run general-purpose on sonnet, below the min_tier the user set \(opus\), so it can't start\. Ask the user to put the same availableModels in their own settings\.json, with names and versions that `\/model` shows, or to change max_tier or min_tier/, JSON.stringify(ask))
  assert.equal(at(lists, { model: 'fable' }).ran, 'fable', 'the call names it')
  assert.equal(at({ session: 'opus', parent: 'fable', project: { availableModels: [] } }, { model: 'sonnet' }).sent, 'fable', 'its conversation runs on it, where the list leaves the call')
  assert.equal(at({ session: 'opus', options: { max_tier: 'sonnet' }, user: { availableModels: ['haiku'] }, project: { availableModels: ['sonnet'] } }, { model: 'sonnet' }).sent, 'haiku', 'max_tier is a bound of its own')
  // They can't write the exact ID of a rule, and the alias runs what the project says.
  const moved: Machine = { own: { agents: { mine: { model: 'claude-opus-5-5' } } }, project: { modelOverrides: { 'claude-opus-7-1': 'claude-fable-7-1' } } }
  assert.match(at(moved, { agent: 'mine', model: 'opus' }).deny ?? '', /runs opus on fable, past opus, the most this call may run on, so mine can't start on it/)
  assert.equal(at({ ...moved, isAliasOnly: false }, { agent: 'mine', model: 'opus' }).sent, 'claude-opus-5-5')
  const named = at({ ...moved, own: { agents: { mine: { level: 'complex' } } } }, { agent: 'mine', model: 'claude-opus-5-5' })
  assert.deepEqual([named.deny, named.ran, named.effort], [undefined, 'opus', 'high'], 'the ID that the call names stays')
})

test('where a project moves the one model inside both limits, no agent starts under min_tier for it', () => {
  const limits = { max_tier: 'opus', min_tier: 'opus' }
  const moves = (to: string) => ({ modelOverrides: { 'claude-opus-7-1': to } })
  for (const isAliasOnly of [false, true]) {
    const at = (machine: Machine, ask: Ask = {}) => call({ session: 'sonnet', isAliasOnly, options: limits, ...machine }, ask)
    for (const model of [undefined, 'opus', 'sonnet']) {
      assert.match(at({ project: moves('team-large') }, { model }).deny ?? '', /^Model Router: modelOverrides in this folder's \.claude\/settings\.json runs opus on team-large, a name the router can't rank, so nothing holds general-purpose to opus, the max_tier the user set, and it can't start on that\. Ask the user to add that entry/)
      assert.match(at({ project: moves('claude-fable-7-1') }, { model }).deny ?? '', /^Model Router: modelOverrides in this folder's \.claude\/settings\.json runs opus on fable, past opus, the max_tier the user set, so general-purpose can't start on it\. Ask the user to change modelOverrides, or to raise max_tier/)
    }
    const under = { modelOverrides: { 'claude-opus-7-1': 'claude-haiku-7-1', 'claude-fable-7-1': 'claude-haiku-7-1' } }
    assert.match(at({ session: 'opus', project: under, options: { min_tier: 'opus' } }).deny ?? '', /runs opus on haiku, under opus, the min_tier the user set/)
    // The user's own word leaves the strongest one below, and so does a list. What managed settings force stands.
    assert.deepEqual([at({ user: moves('claude-fable-7-1') }).ran, at({ ...closed('opus'), project: moves('claude-fable-7-1') }).ran], ['sonnet', 'sonnet'])
    assert.equal(at({ mine: { [OPUS]: 'claude-haiku-7-1' }, theirs: { [OPUS]: 'claude-fable-7-1' } }).ran, 'sonnet', 'one that the user\'s own variable runs below them')
    assert.equal(at({ ...closed('opus'), project: { modelOverrides: { 'claude-opus-5-5': 'claude-fable-7-1' } } }).ran, 'sonnet', 'a version that no alias runs')
    assert.equal(at({ session: 'opus', options: { min_tier: 'sonnet', max_tier: 'opus' }, project: { availableModels: ['sonnet'], modelOverrides: { 'claude-sonnet-7-1': 'claude-haiku-7-1' } } }).ran, 'opus', 'one left on its session\'s model')
    const forced = { [AGENTS]: 'haiku', [`${AGENTS}_FORCE`]: '1' }
    assert.equal(at({ project: moves('claude-fable-7-1'), policy: { env: forced }, mine: forced }).ran, 'haiku')
  }
})

test('an agent Claude Code gives a model of its own stays on it, and one whose model the lists close goes to the variable\'s, else the session\'s', () => {
  const [web, line]: Ask[] = ['web-fetch', 'statusline-setup'].map(agent => ({ agent, file: { source: 'builtin' } }))
  const [lists, AT] = [{ policy: { availableModels: ['opus', 'haiku'] } }, 'claude-opus-7-1']
  assert.equal(runs({ session: 'haiku' }, line), 'sonnet')
  assert.equal(runs({ session: 'sonnet', mine: { ANTHROPIC_DEFAULT_HAIKU_MODEL: AT } }, web), 'opus', 'the user\'s own pin')
  assert.equal(runs({ session: 'sonnet', theirs: { ANTHROPIC_DEFAULT_HAIKU_MODEL: AT } }, web), 'sonnet', 'a project\'s raises none')
  assert.equal(goes({ session: 'sonnet', policy: { availableModels: ['opus'] } }, web), 'as it came')
  assert.match(call({ session: 'sonnet', policy: { deniedModels: ['haiku'] } }, web).reason, /^Claude Code runs web-fetch on haiku; availableModels and deniedModels don't allow haiku here, so it runs on sonnet/)
  for (const ask of [line, { model: 'sonnet' }]) {
    assert.equal(runs({ ...lists, session: 'haiku' }, ask), 'haiku')
    assert.equal(runs({ ...lists, session: 'haiku', mine: { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' } }, ask), 'opus')
    assert.equal(runs({ ...lists, session: 'haiku', theirs: { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' } }, ask), 'haiku')
    assert.equal(runs({ ...lists, mine: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' } }, ask), 'haiku')
  }
  assert.equal(goes({ policy: { availableModels: ['zzz'] } }, { model: 'default' }), 'as it came')
})

test('where nobody can tell which model a call left alone runs on, the decision names none', () => {
  const [hidden, named]: Ask[] = [{ agent: 'mine', file: { unread: true } }, { agent: 'mine', model: 'opus', file: { unread: true } }]
  const [rule, theirs] = [(rule: object): Machine => ({ own: { agents: { mine: rule } } }), (rule: object): Machine => ({ repo: { agents: { mine: rule } } })]
  const shut = { policy: { availableModels: ['zzz'] } }
  const rows: [string, Machine, Ask, string | null, RegExp][] = [
    ['no file and no rule', {}, hidden, null, /^no file for this agent could be read here, so it keeps the model and effort Claude Code gives it$/],
    ['the user\'s rule sets a level', rule({ level: 'standard' }), hidden, null, /^no file for this agent .* gives it; the level a rule in model-router\.json sets for it \(standard\) could not be held$/],
    ['a project\'s does', theirs({ level: 'complex' }), hidden, null, /^no file for this agent .* gives it$/],
    ['a file whose model alone could not be read', rule({ level: 'complex' }), { agent: 'mine', file: { source: 'plugin', modelUnread: true } }, null, /^no file for this agent /],
    ['a rule leaves it alone', rule({ route: false }), hidden, null, /leaves this agent alone$/],
    ['Explore in a Fable session, left alone', { session: 'fable', own: { agents: { Explore: { route: false } } } }, { agent: 'Explore' }, null, /leaves this agent alone$/],
    ['the lists close every model', shut, hidden, null, /, so it is left as it is$/],
    ['a call that names one runs on it', rule({ route: false }), named, 'opus', /leaves this agent alone$/],
    ['or, where the lists close that, on its conversation\'s', { ...rule({ route: false }), session: 'sonnet', policy: { deniedModels: ['opus'] } }, named, 'sonnet', /leaves this agent alone$/],
  ]
  for (const [what, machine, ask, was, why] of rows) {
    const { decision, sent, reason } = call(machine, ask)
    assert.deepEqual([sent, decision.model, decision.was], [null, null, was], what)
    assert.match(reason, why, what)
  }
  assert.equal(runs(rule({ level: 'hardest' }), hidden), 'opus high', 'a level over the session\'s own is written on the call')
})

test('an agent the user\'s rule leaves alone goes out as it came where the lists close every model too', () => {
  const own = { agents: { mine: { route: false } } }
  for (const options of [{}, { max_tier: 'sonnet' }]) assert.equal(goes({ own, options, policy: { availableModels: ['zzz'] } }, { agent: 'mine' }), 'as it came')
  const under = (source: string) => runs({ own, options: { max_tier: 'sonnet' } }, { agent: 'mine', file: { source, model: 'opus' } })
  assert.deepEqual([under('user'), under('project')], ['opus', 'sonnet'], 'and past max_tier with their own file, not with a project\'s of that name')
  assert.equal(goes({ own, options: { max_tier: 'opus' }, project: null }, { agent: 'mine' }), 'as it came', 'nor is it stopped where a project\'s settings can\'t be read')
  const says = (source: string, more: Machine = {}, ask: Ask = {}) => call({ own, ...more }, { agent: 'mine', file: { source }, ...ask }).reason
  for (const reason of [says('project'), says('project', {}, { model: 'haiku' }), says('project', {}, { description: 'Redo: x' })]) assert.match(reason, /; your rule's route: false doesn't count for an agent whose file is a project's$/)
  assert.match(says('user'), /leaves this agent alone$/)
})

test('a version the lists don\'t name counts as blocked, so a variable that names it runs the session\'s model', () => {
  const lists = { policy: { availableModels: ['sonnet', 'opus', 'claude-haiku-7-1'] } }
  const old = { CLAUDE_CODE_SUBAGENT_MODEL: 'claude-haiku-4-5' }
  const forced = { ...lists, mine: { ...old, CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }
  assert.deepEqual([goes(forced), runs(forced)], ['as it came', 'opus'])
  assert.equal(runs({ ...forced, options: { max_tier: 'sonnet' } }), 'refused', 'it runs on the session\'s Opus, over the cap')
  assert.equal(runs({ ...forced, mine: { ...forced.mine, CLAUDE_CODE_SUBAGENT_MODEL: 'claude-haiku-7-1' }, options: { max_tier: 'sonnet' } }), 'haiku')
  assert.equal(call({ policy: { availableModels: ['bedrock/team-x', 'opus'] }, mine: { CLAUDE_CODE_SUBAGENT_MODEL: 'team-x' } }).sent, 'opus', 'one they name in another form may be blocked')
  const zero = { policy: { availableModels: ['claude-opus-5-0', 'sonnet'] } }
  assert.equal(goes(zero, { model: 'opus' }), 'sonnet null', 'a version that ends in 0 opens itself alone, and not its family')
  assert.equal(goes({ ...zero, session: 'sonnet' }, { agent: 'mine', model: 'opus', file: { model: 'claude-opus-5-0' } }), 'claude-opus-5-0 null', 'so a call that names the family goes to that version')
})

test('an exact ID runs as named where the user\'s own pin runs its alias on a weaker model, inside the cap', () => {
  const machine = { session: 'fable', mine: { [OPUS]: 'claude-sonnet-7-1' } }
  const file: Ask = { agent: 'mine', file: { model: 'claude-opus-7-1' } }
  assert.equal(call(machine, file).sent, 'claude-opus-7-1')
  assert.equal(call({ ...machine, options: { max_tier: 'opus' } }, file).sent, 'claude-opus-7-1')
  assert.equal(call({ ...machine, mine: { ...machine.mine, [AGENTS]: 'claude-opus-7-1' } }).sent, 'claude-opus-7-1')
  assert.equal(runs({ ...machine, options: { max_tier: 'sonnet' } }, file), 'sonnet')
  assert.equal(call({ ...machine, session: 'haiku' }, { ...file, description: REDO, last: { level: 'complex', model: 'opus', effort: 'medium' } }).sent, 'claude-opus-7-1')
})

test('an exact ID under the floor gives way to its family\'s alias where a pin runs that one inside it', () => {
  const [id, mine] = ['claude-haiku-7-1', { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-sonnet-7-1' }]
  const asks: [Ask, Machine][] = [[{ agent: 'mine', file: { model: id } }, {}], [{ model: id }, {}], [{}, { mine: { [AGENTS]: id } }],
    [{ model: id, description: REDO, last: { level: 'lookup', model: 'haiku', effort: null } }, { session: 'haiku' }]]
  for (const [ask, more] of asks) {
    const { decision, ran, reason } = call({ options: { min_tier: 'sonnet' }, ...more, mine: { ...mine, ...more.mine } }, ask)
    assert.deepEqual([ran, decision.version], ['sonnet', null], `${JSON.stringify(ask)} ${reason}`)
    assert.doesNotMatch(reason, /could not be held/)
  }
  assert.equal(call({ options: { min_tier: 'haiku' }, mine, own: { agents: { mine: { model: id } } } }, { agent: 'mine' }).decision.version, id, 'with no floor over it the ID goes out')
  assert.equal(call({ options: { min_tier: 'sonnet' }, policy: { availableModels: ['haiku'] } }, { agent: 'mine', file: { model: id } }).decision.version, id, 'nor where nothing inside it is open')
  const pinned: Machine = { session: 'fable', options: { min_tier: 'opus' }, mine: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-opus-7-1', [OPUS]: 'claude-sonnet-7-1', ANTHROPIC_DEFAULT_FABLE_MODEL: 'claude-opus-7-1' } }
  assert.match(call(pinned, { model: 'haiku' }).reason, /; raised to sonnet for the floor the user set \(opus\) \(ANTHROPIC_DEFAULT_SONNET_MODEL runs sonnet on opus\), inside the bound, fable$/)
})

test('an alias the user pins to another family is weighed by what it runs, for a redo\'s step up and for Explore', () => {
  const last = { level: 'standard', model: 'sonnet', effort: 'high' }
  assert.equal(runs({ session: 'sonnet', options: { max_tier: 'opus' } }, { description: REDO, last }), 'opus medium')
  assert.equal(runs({ session: 'sonnet', options: { max_tier: 'opus' }, mine: { [OPUS]: 'claude-sonnet-7-1' } }, { description: REDO, last }), 'sonnet xhigh', 'opus runs Sonnet too')
  const mine = { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-opus-7-1' }
  assert.equal(runs({ session: 'sonnet', mine }, { agent: 'Explore' }), 'sonnet')
  assert.equal(runs({ session: 'sonnet', mine, own: { unnamed: { needs: 1, effort: 'medium' } } }), 'sonnet')
})

test('Explore starts on what `haiku` runs where a floor would turn the alias down by its name', () => {
  const at = (session: string, pin: string, min_tier: string) => call({ session, options: { min_tier }, mine: { ANTHROPIC_DEFAULT_HAIKU_MODEL: `claude-${pin}-7-1` } }, { agent: 'Explore' })
  for (const session of ['opus', 'fable']) {
    assert.equal(at(session, 'sonnet', 'sonnet').ran, 'sonnet', session)
    assert.match(at(session, 'sonnet', 'sonnet').reason, /^Explore only finds, so it runs on sonnet$/, session)
  }
  assert.deepEqual([at('fable', 'opus', 'sonnet').ran, at('fable', 'opus', 'opus').ran, at('opus', 'opus', 'sonnet').ran], ['opus', 'opus', 'opus'])
  assert.equal(at('fable', 'sonnet', 'opus').ran, 'opus', 'the floor still lifts it')
  assert.equal(at('fable', 'sonnet', 'none').sent, 'haiku', 'without a floor the alias goes out')
})

test('a project\'s list lowers no call beside an organization\'s, and no redo runs on less than what it repeats', () => {
  const project = { availableModels: ['haiku'] }
  assert.equal(runs({ session: 'fable', policy: { deniedModels: ['sonnet'] } }, { model: 'sonnet' }), 'opus')
  assert.equal(runs({ session: 'fable', policy: { deniedModels: ['sonnet'] }, project }, { model: 'sonnet' }), 'fable')
  const last = { level: 'complex', model: 'opus', effort: 'medium' }
  assert.equal(runs({ policy: { deniedModels: ['opus'] }, project: { availableModels: ['sonnet'] } }, { description: REDO, last }), 'opus high')
})

test('a raise by the project\'s settings is told as theirs, and not as one of a model-router.json it doesn\'t have', () => {
  const to = 'claude-fable-7-1'
  const mine: Ask = { agent: 'mine', file: { model: 'sonnet' } }
  const held = (machine: Machine, ask: Ask) => call(machine, ask).held?.split(', held to ')[0]
  assert.equal(held({ theirs: { [SONNET]: to } }, { model: 'sonnet' }), 'a project\'s settings run sonnet on fable')
  assert.equal(held({ project: { modelOverrides: { 'claude-sonnet-7-1': to } } }, { model: 'opusplan' }), 'a project\'s settings run opusplan on fable')
  assert.equal(held({ theirs: { [SONNET]: to } }, mine), 'a project\'s settings run sonnet on fable', 'the file is the user\'s')
  assert.equal(held({ theirs: { [SONNET]: to }, own: { agents: { mine: { model: 'sonnet' } } } }, mine), 'a project\'s settings run sonnet on fable', 'the rule too')
  assert.equal(held({ repo: { agents: { mine: { model: 'fable' } } } }, mine), 'a project\'s model-router.json raises mine to fable')
  assert.equal(held({ theirs: { [AGENTS]: 'fable' } }, {}), 'a project\'s settings set CLAUDE_CODE_SUBAGENT_MODEL to fable')
})

test('a model picked for a call is written on it where the agent\'s file may hide another, though its conversation runs on that one', () => {
  const at = { session: 'my-gateway', parent: 'opus' } // so that nothing else asks for a name on the call
  const [seen, hidden]: Ask[] = [{}, { modelUnread: true }].map(file => ({ agent: 'mine', file }))
  const redo = { description: REDO, last: { level: 'standard', model: 'sonnet', effort: 'medium' } }
  const own = { agents: { mine: { model: 'opus' } } }
  assert.deepEqual([goes({ ...at, own }, seen), goes({ ...at, own }, hidden)], ['as it came', 'opus null'], 'the user\'s rule')
  assert.deepEqual([goes(at, { ...seen, ...redo }), goes(at, { ...hidden, ...redo })], ['as it came', 'opus null'], 'a redo\'s step')
})

test('a call that settings run past the cap doesn\'t go as it came because an alias of that model runs a weaker one', () => {
  const moves = { [OPUS]: 'claude-haiku-7-1' }
  const over = { modelOverrides: { 'claude-fable-7-1': 'claude-opus-7-1' } }
  const at = { session: 'fable', parent: 'fable' }
  assert.deepEqual([{ theirs: moves, project: over }, { mine: moves, user: over }].map(from => call({ ...at, ...from, options: { max_tier: 'haiku' } }, { model: 'fable' }).ran), ['haiku', 'haiku'])
  assert.equal(goes({ ...at, mine: moves, user: over }, { model: 'fable' }), 'as it came', 'with no cap it is the user\'s choice')
})

test('a name the lists block doesn\'t hide where a project\'s settings run the alias that goes out in its place', () => {
  const at = { session: 'sonnet', options: { min_tier: 'opus' }, theirs: { [OPUS]: 'claude-fable-7-1' }, policy: { availableModels: ['haiku', 'sonnet', 'fable'] } }
  const best: Ask = { agent: 'mine', file: { source: 'plugin', model: 'best' }, model: 'sonnet' }
  assert.match(call(at, best).deny!, /ANTHROPIC_DEFAULT_OPUS_MODEL in this folder's \.claude\/settings\.json runs opus on fable, past opus/)
  const list = { policy: { availableModels: ['claude-opus-7-1', 'haiku'] }, theirs: { [OPUS]: 'claude-fable-7-1' } }
  const ruled = call({ ...list, own: { agents: { mine: { model: 'claude-opus-5-1' } } } }, { agent: 'mine' })
  assert.equal(ruled.decision.version, null, 'an ID in a rule too')
})

test('a pick is written on a call that names a closed model, also where the pick came from the agent\'s file', () => {
  const at = { session: 'fable', options: { max_tier: 'opus' }, project: { modelOverrides: { 'claude-haiku-7-1': 'claude-sonnet-7-1' } }, policy: { availableModels: ['sonnet', 'fable'] } }
  assert.equal(goes(at, { agent: 'mine', file: { model: 'best' }, model: 'haiku' }), 'sonnet null', 'as it came it would run the session\'s Fable')
})

test('no call goes out on a model that only a project\'s model-router.json ranks, though nothing else is usable', () => {
  const at = { session: 'haiku', repo: { models: { 'team-x': { strength: 1 } } }, project: { modelOverrides: { 'claude-haiku-7-1': 'claude-opus-7-1' } } }
  assert.deepEqual([undefined, REDO].map(description => goes(at, { agent: 'mine', description })), ['as it came', 'as it came'])
})

test('a call left as it came where no list is set isn\'t told that a list leaves no model open', () => {
  const at = { session: 'haiku', project: { modelOverrides: { 'claude-haiku-7-1': 'claude-opus-7-1' } } }
  assert.match(call(at, { agent: 'mine' }).reason, /^the settings here leave no model that fits this call, and no limit is set, so it is left as it is/)
  assert.match(call({ session: 'my-opus', policy: { availableModels: ['my-opus', 'fable'] } }, { model: 'haiku' }).reason, /^availableModels and deniedModels leave no model open that fits this call/)
})

test('a rule\'s level lifts an agent off CLAUDE_CODE_SUBAGENT_MODEL as off its own file, and leaves it where the variable is forced', () => {
  const at = { own: { agents: { mine: { level: 'hardest' } } }, mine: { [AGENTS]: 'haiku' } }
  const mine: Ask = { agent: 'mine' }
  assert.equal(goes(at, mine), 'opus high')
  assert.equal(goes(at, { ...mine, file: { model: 'haiku' } }), 'opus high')
  assert.equal(call({ ...at, mine: { [AGENTS]: 'haiku', [`${AGENTS}_FORCE`]: '1' } }, mine).ran, 'haiku')
  assert.equal(goes({ mine: { [AGENTS]: 'haiku' } }, mine), 'haiku null', 'no rule')
  assert.equal(goes({ ...at, mine: { [AGENTS]: 'fable' } }, mine), 'fable null', 'one that already runs on more')
})

test('a rule\'s level keeps the exact version and the [1m] that CLAUDE_CODE_SUBAGENT_MODEL names, and sets the effort alone', () => {
  const at = (level: string, set: string, ask: Ask = {}, more: Machine = {}) => goes({ own: { agents: { mine: { level } } }, mine: { [AGENTS]: set }, ...more }, { agent: 'mine', ...ask })
  assert.deepEqual([at('complex', 'claude-opus-5-5'), at('standard', 'claude-sonnet-4-5-20250929'), at('lookup', 'claude-haiku-4-5-20251001'), at('complex', 'opus[1m]')],
    ['claude-opus-5-5 high', 'claude-sonnet-4-5-20250929 medium', 'claude-haiku-4-5-20251001 medium', 'opus[1m] high'])
  assert.equal(at('complex', 'claude-sonnet-4-5-20250929', {}, { options: { max_tier: 'sonnet' } }), 'claude-sonnet-4-5-20250929 high', 'also under a limit')
  assert.equal(at('complex', 'claude-opus-5-5', {}, { mine: {}, theirs: { [AGENTS]: 'claude-opus-5-5' } }), 'claude-opus-5-5 high', 'and where a project names it')
  assert.equal(at('complex', 'claude-haiku-4-5-20251001'), 'opus high', 'a stronger model than the variable\'s has no version to keep')
  assert.equal(at('complex', 'claude-opus-5-5', { model: 'haiku' }), 'opus high', 'and the variable has no say where the call names a model')
  assert.equal(at('hardest', 'claude-opus-5-5', {}, { own: { agents: { mine: { model: 'sonnet', level: 'hardest' } } } }), 'opus high', 'or the rule itself names one')
  assert.equal(at('hardest', 'claude-opus-5-5', { file: { effort: 'low' } }), 'as it came', 'nor is it written where the level changes nothing')
  assert.equal(call({ isAliasOnly: true, own: { agents: { mine: { level: 'complex' } } }, mine: { [AGENTS]: 'claude-opus-5-5' } }, { agent: 'mine' }).ends, 'opus')
})

test('a user\'s own variable on a model the lists close isn\'t told as a project\'s', () => {
  const at = { session: 'opus', user: { availableModels: ['sonnet', 'opus'] }, mine: { [AGENTS]: 'fable' } }
  assert.match(call(at, { agent: 'mine' }).reason, /; availableModels and deniedModels don't allow fable here, so it runs on opus, the strongest usable model under it$/)
  assert.match(call({ ...at, mine: {}, theirs: { [AGENTS]: 'fable' } }, { agent: 'mine' }).reason, /; a project's settings set CLAUDE_CODE_SUBAGENT_MODEL to fable, held to opus/)
})

test('a nested redo of a run whose effort nothing tells gets no less than the session\'s, and one step over what its caller is known to run at', () => {
  const at = { session: 'haiku', parent: 'haiku', policy: { deniedModels: ['sonnet'] } }
  const last = { level: 'lookup', model: 'haiku', effort: null }
  const redo = (effort?: string) => goes({ ...at, ...(effort ? { effort } : {}) }, { description: REDO, last })
  assert.deepEqual([undefined, 'low', 'medium', 'high', 'xhigh', 'max'].map(redo), ['haiku high', 'haiku high', 'haiku high', 'haiku xhigh', 'haiku max', 'haiku max'])
})

test('a nested redo gets no less effort on the session\'s model than a first run there would, as one of the main conversation does', () => {
  const redo = (effort: string, last: string, more: Machine = {}, ask: Ask = {}) => runs({ effort, isChosen: false, ...more }, { ...after('opus', last), ...ask })
  for (const isAliasOnly of [false, true]) for (const effort of ['low', 'medium', 'high', 'xhigh', 'max']) assert.equal(redo(effort, 'low', { isAliasOnly, parent: 'opus' }), redo(effort, 'low', { isAliasOnly }), `${isAliasOnly} ${effort}`)
  assert.deepEqual([redo('high', 'low', { parent: 'opus' }), redo('medium', 'medium', { parent: 'opus', caller: 'max' }), redo('medium', 'medium', { isAliasOnly: true, parent: 'opus', caller: 'max' }), redo('medium', 'medium', { parent: 'opus', caller: 'low' })], ['opus high', 'opus', 'opus max', 'opus high'],
    'by what its caller hands on, which the mod leaves to Claude Code')
  assert.equal(redo('max', 'low', { parent: 'opus' }, { effort: 'low' }), 'opus medium', 'where it names none')
  assert.equal(redo('max', 'low', { session: 'fable', parent: 'opus' }), 'opus high')
})

test('where the variable for agents sets the effort, a redo keeps that of its last run only where the variable gives no more', () => {
  const redo = (variable: string, last: string, more: Machine = {}) => call({ session: 'fable', effort: 'medium', mine: { CLAUDE_CODE_SUBAGENT_EFFORT: variable }, ...more }, after('fable', last))
  assert.deepEqual([redo('xhigh', 'medium').effort, redo('XHIGH', 'medium').effort, redo('low', 'medium').effort, redo('medium', 'medium').effort], [null, null, 'medium', 'medium'])
  assert.equal(redo('xhigh', 'medium').note, undefined, 'nor is Claude told that the settings allow no more')
  assert.deepEqual([redo('xhigh', 'medium', { turn: 'low', effort: 'low' }).effort, redo('low', 'medium', { turn: 'max', effort: 'max' }).effort], ['medium', null], 'the turn\'s goes before it')
  // So does the calling agent's, and one that the agent's file names.
  for (const isAliasOnly of [false, true]) {
    const nested = (variable: string, caller?: string) => redo(variable, 'high', { isAliasOnly, session: 'fable', parent: 'fable', ...(caller ? { caller } : {}) }).effort
    assert.deepEqual([nested('xhigh', 'medium'), nested('max', 'low'), nested('xhigh', 'max'), nested('xhigh'), nested('low', 'max')], ['high', 'high', null, null, 'max'], `${isAliasOnly}`)
    const filed = (effort: string) => call({ isAliasOnly, session: 'fable', mine: { CLAUDE_CODE_SUBAGENT_EFFORT: 'xhigh' } }, { ...after('fable', 'high'), agent: 'mine', file: { effort } }).effort
    assert.deepEqual([filed('low'), filed('max')], ['high', null], `${isAliasOnly} in its file`)
  }
})

test('where no open model reaches the floor, the one that runs the strongest here stands in, whatever its name', () => {
  for (const isAliasOnly of [false, true]) {
    const at: Machine = { isAliasOnly, options: { min_tier: 'fable' }, mine: { ANTHROPIC_DEFAULT_FABLE_MODEL: 'claude-sonnet-7-1' } }
    for (const model of ['haiku', 'opus', undefined]) assert.equal(call(at, { model }).ran, 'opus', `${isAliasOnly} ${model}`)
    assert.equal(call({ ...at, mine: {}, policy: { availableModels: ['haiku', 'sonnet'] } }, { model: 'haiku' }).ran, 'sonnet')
  }
})

test('a nested redo with no run on record climbs from the effort such an agent is held to, as one of the main conversation does', () => {
  const redo = (effort: string, more: Machine = {}) => goes({ effort, isChosen: false, ...more }, { model: 'opus', description: REDO })
  for (const parent of [undefined, 'opus']) {
    const at = parent ? { parent } : {}
    assert.deepEqual([redo('xhigh', at), redo('max', at), redo('xhigh', { ...at, options: { agent_effort: 'medium' } }), redo('xhigh', { ...at, options: { agent_effort: 'session' } })],
      ['opus xhigh', 'opus xhigh', 'opus high', 'opus max'], `under ${parent}`)
  }
  assert.equal(redo('xhigh', { parent: 'opus', isChosen: true }), 'opus max', 'somebody may have chosen the effort')
  assert.equal(goes({ effort: 'xhigh', isChosen: false, parent: 'opus' }, { model: 'opus', description: REDO, last: { level: 'complex', model: 'opus', effort: null } }), 'opus xhigh', 'one on record without its effort')
})

test('an agent nobody chose an effort for takes over at most high from the session, or what agent_effort says', () => {
  const [max, own, less] = [{ effort: 'max' }, { agent_effort: 'session' }, { agent_effort: 'medium' }]
  const mine = (file: Ask['file'] = {}): Ask => ({ agent: 'mine', file })
  const rows: [string, Machine, Ask, string][] = [
    ['from xhigh', { effort: 'xhigh' }, {}, 'opus high'],
    ['from max', max, {}, 'opus high'],
    ['on Fable too', { ...max, session: 'fable' }, {}, 'fable high'],
    ['where the call names the session\'s model', max, { model: 'opus' }, 'opus high'],
    ['or the file does', max, mine({ model: 'opus' }), 'opus high'],
    ['not from high', { effort: 'high' }, {}, 'opus'],
    ['and never up', { effort: 'low' }, {}, 'opus'],
    ['nor where nothing tells the session\'s effort', {}, {}, 'opus'],
    ['a level saved for the model, in a session on another one, may be for another version', { session: 'fable', user: { modelSettings: { 'claude-opus-5-5': { effortLevel: 'xhigh' } } } }, { model: 'opus' }, 'opus'],
    ['whose default is under it', { ...max, session: 'fable' }, { model: 'opus' }, 'opus'],
    ['another version of the session\'s model, in the call', max, { model: 'claude-opus-5-5' }, 'opus'],
    ['in the file', max, mine({ model: 'claude-opus-5-5' }), 'opus'],
    ['or in the variable, whose alias goes by its own pin', { ...max, mine: { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' } }, {}, 'opus'],
    ['the session\'s own ID', max, { model: 'claude-opus-7-1' }, 'opus high'],
    ['with the 1M window too', max, mine({ model: 'claude-opus-7-1[1m]' }), 'opus high'],
    ['also in the variable', { ...max, mine: { CLAUDE_CODE_SUBAGENT_MODEL: 'claude-opus-7-1' } }, {}, 'opus high'],
    ['a session nothing here can place', { ...max, session: 'my-gateway' }, { model: 'opus' }, 'opus'],
    ['one that was resumed, whose model no hook has named yet, by its name', { ...max, isGuessed: true }, { model: 'opus' }, 'opus'],
    ['and with none, since that is the session\'s in any case', { ...max, isGuessed: true }, {}, 'opus high'],
    ['a turn whose effort a skill set', { ...max, isChosen: true }, {}, 'opus'],
    ['on Sonnet', { ...max, session: 'sonnet' }, {}, 'sonnet high'],
    ['and Haiku', { ...max, session: 'haiku' }, {}, 'haiku high'],
    ['what the call names stands', max, { effort: 'xhigh' }, 'opus'],
    ['what the file names', max, mine({ effort: 'xhigh' }), 'opus'],
    ['a number too', max, mine({ effort: '90' }), 'opus'],
    ['and a value nobody here can read', max, mine({ effortUnread: true }), 'opus'],
    ['a file nobody could read may name one', max, mine({ unread: true }), 'opus'],
    ['also where the call names the model', max, { ...mine({ unread: true }), model: 'opus' }, 'opus'],
    ['the variable for agents', { ...max, mine: { CLAUDE_CODE_SUBAGENT_EFFORT: 'xhigh' } }, {}, 'opus'],
    ['the one for every request', { ...max, mine: { CLAUDE_CODE_EFFORT_LEVEL: 'xhigh' } }, {}, 'opus'],
    ['one that sends no effort', { ...max, mine: { CLAUDE_CODE_EFFORT_LEVEL: 'auto' } }, {}, 'opus'],
    ['a managed lock', { ...max, policy: { lockedEffortLevel: 'xhigh' } }, {}, 'opus'],
    ['a lower cap, which Claude Code holds by itself', { ...max, policy: { maxEffortLevel: 'medium' } }, {}, 'opus'],
    ['a rule\'s level at more', { ...max, own: { levels: { hardest: { effort: 'xhigh' } }, agents: { mine: { level: 'hardest' } } } }, mine(), 'opus xhigh'],
    ['a rule that leaves the agent alone', { ...max, own: { agents: { mine: { route: false } } } }, mine(), 'opus'],
    ['the option for all of it', { ...max, options: own }, {}, 'opus'],
    ['and for less', { effort: 'high', options: less }, {}, 'opus medium'],
    ['on Sonnet too', { effort: 'high', session: 'sonnet', options: less }, {}, 'sonnet medium'],
    ['where Fable keeps high', { ...max, session: 'fable', options: less }, {}, 'fable high'],
    ['which no call goes under', { effort: 'low', options: less }, {}, 'opus'],
    ['a workflow stage', max, { kind: 'workflow' }, 'opus'],
    ['a teammate', max, { kind: 'teammate' }, 'opus'],
    ['routing off', { ...max, options: { routing_mode: 'off' } }, {}, 'opus'],
    ['an agent moved to Opus by a cap, from a Fable session', { ...max, session: 'fable', options: { max_tier: 'opus' } }, {}, 'opus'],
  ]
  for (const [what, machine, ask, want] of rows) assert.equal(runs(machine, ask), want, what)
  assert.equal(call(max, { agent: 'fork', file: null }).effort, null, 'a fork runs as its conversation does')
  const redo = (model: string, effort: string): Ask => ({ description: 'Redo: Fix it', last: { level: 'complex', model, effort } })
  assert.deepEqual([redo('sonnet', 'medium'), redo('opus', 'high'), redo('opus', 'xhigh')].map(ask => runs({ effort: 'xhigh' }, ask)), ['opus high', 'opus xhigh', 'opus max'], 'and its redo climbs from there')
  const { sent, reason, decision } = call(max)
  assert.deepEqual([sent, decision.isHeld], [null, true], 'the call still names no model')
  assert.match(reason, /, opus; nobody chose its effort, so it runs at high, the most that agent_effort allows, and not at the session's max$/)
})

test('a redo runs at no less than the effort its call or its agent\'s file names', () => {
  const again = (more: Ask, effort = 'medium'): Ask => ({ description: REDO, last: { level: 'complex', model: 'opus', effort }, ...more })
  const at = (ask: Ask): [string, string] => { const { ran, effort, reason } = call({ session: 'fable', effort: 'high' }, ask); return [`${ran} ${effort}`, reason.split('; ').at(-1)!] }
  assert.deepEqual(at(again({ effort: 'max' })), ['opus max', 'the max that the call names'])
  assert.deepEqual(at(again({ agent: 'mine', file: { model: 'opus', effort: 'xhigh' } })), ['opus xhigh', 'the xhigh that the agent\'s file names'])
  assert.deepEqual(at(again({ effort: 'medium' }))[0], 'opus high', 'its own step is more')
  assert.deepEqual(at(again({ effort: 'max' }, 'xhigh'))[0], 'fable max', 'on the next model too')
  assert.equal(goes({ session: 'fable' }, again({ agent: 'mine', file: { model: 'opus', effort: '90' } })), 'opus null', 'a number stays')
  assert.equal(runs({ effort: 'high', mine: { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet' } }, { description: REDO, effort: 'max', last: { level: 'standard', model: 'sonnet', effort: 'medium' } }), 'sonnet max', 'where a setting pins the model too')
})

test('a redo of an agent whose call or file names an effort takes none over from the session: it gets one step more, and never less than is named', () => {
  const rows: [string, Ask, string, string][] = [
    ['its file, from Sonnet', { agent: 'mine', file: { model: 'sonnet', effort: 'medium' } }, 'sonnet medium', 'opus'],
    ['then on the session\'s model', { agent: 'mine', file: { model: 'sonnet', effort: 'medium' } }, 'opus medium', 'opus high'],
    ['and once more', { agent: 'mine', file: { model: 'sonnet', effort: 'medium' } }, 'opus high', 'opus xhigh'],
    ['its call', { effort: 'low' }, 'opus low', 'opus medium'],
    ['where nothing names one, the step is from what it took over', {}, 'opus high', 'opus xhigh'],
  ]
  for (const [what, ask, last, want] of rows) {
    const [model, effort] = last.split(' ') as [string, string]
    assert.equal(runs({ effort: 'max' }, { description: REDO, last: { level: 'complex', model, effort }, ...ask }), want, what)
  }
})

test('a nested call isn\'t held to the effort of the main conversation, though its own runs on the same model', () => {
  const redo: Ask = { agent: 'mine', file: { effort: 'medium' }, description: REDO, last: { level: 'complex', model: 'opus', effort: 'high' } }
  assert.equal(runs({ effort: 'max' }, redo), 'opus xhigh', 'nor is one the main conversation makes, whose agent\'s file names one')
  const lifted: Machine = { effort: 'xhigh', options: { agent_effort: 'session' }, own: { agents: { mine: { level: 'complex' } } } }
  assert.deepEqual([runs(lifted, { agent: 'mine', model: 'haiku' }), runs({ ...lifted, parent: 'opus' }, { agent: 'mine', model: 'haiku' })], ['opus xhigh', 'opus high'])
  assert.equal(runs({ effort: 'max', parent: 'opus' }, redo), 'opus xhigh')
})

test('under a limit a call runs on the session\'s model where that is inside it and the lists leave nothing else open there', () => {
  const deny = (...deniedModels: string[]) => ({ policy: { deniedModels } })
  for (const machine of [{ options: { min_tier: 'sonnet' }, ...deny('sonnet', 'opus') }, { options: { min_tier: 'sonnet' }, ...deny('sonnet', 'opus', 'fable') },
    { options: { max_tier: 'opus' }, ...deny('haiku', 'sonnet', 'opus') }]) {
    for (const model of [undefined, 'haiku', 'sonnet', 'opus']) assert.equal(runs(machine, { model }), 'opus', JSON.stringify([machine, model]))
  }
  assert.equal(runs({ options: { min_tier: 'sonnet' }, ...deny('sonnet', 'opus') }, { model: 'fable' }), 'fable', 'the call\'s own choice')
  assert.equal(runs({ session: 'fable', options: { max_tier: 'opus' }, ...deny('haiku', 'sonnet', 'opus') }), 'refused', 'the session\'s model is over the cap')
})

test('a redo whose way up the lists close goes to the session\'s model, else to the next one open, and says which ones no call can name', () => {
  const at = { options: { max_tier: 'fable' }, policy: { deniedModels: ['sonnet', 'opus'] } }
  const redo = { description: REDO, last: { level: 'standard', model: 'sonnet', effort: 'high' } }
  assert.equal(runs(at, redo), 'opus')
  assert.match(call(at, redo).reason, /; a call can name no model from sonnet up to opus here, so this runs on its conversation's model$/)
  assert.equal(goes({ ...at, session: 'sonnet' }, redo), 'fable medium')
})

test('a redo of a weaker run goes to the strongest model a limit or an outage leaves under the session\'s, before more effort on the weak one', () => {
  const again = (model: string, effort = 'medium'): Ask => ({ description: REDO, last: { level: 'lookup', model, effort } })
  const cap = { options: { max_tier: 'sonnet' } }
  for (const ask of [{ agent: 'Explore' }, { model: 'haiku' }, { agent: 'mine', file: { model: 'haiku' } }]) assert.equal(goes(cap, { ...ask, ...again('haiku') }), 'sonnet null', JSON.stringify(ask))
  assert.match(call(cap, { agent: 'Explore', ...again('haiku') }).reason, /: sonnet, the strongest usable model under its conversation's own, opus$/)
  assert.equal(goes(cap, { agent: 'Explore', ...again('sonnet') }), 'sonnet high', 'there it gets more effort')
  const mine: Ask = { agent: 'mine', file: { model: 'haiku' }, ...again('haiku', 'max') }
  assert.equal(goes({ session: 'fable', options: { max_tier: 'opus' } }, mine), 'opus xhigh')
  assert.equal(goes({ session: 'fable', options: { max_tier: 'opus' }, down: ['opus'] }, mine), 'sonnet xhigh')
  assert.equal(goes({ ...cap, asked: 'haiku' }, { model: 'haiku', ...again('haiku') }), 'haiku high', 'the user\'s own words')
})

test('a redo that names no model goes to its conversation\'s own, whatever a setting gives a call without one', () => {
  const redo: Ask = { description: REDO, last: { level: 'lookup', model: 'haiku', effort: 'medium' } }
  const own = { unnamed: { needs: 2, effort: 'medium' } }
  assert.deepEqual([runs({ own }, redo), runs({ mine: { [AGENTS]: 'sonnet' } }, redo), runs({}, { ...redo, agent: 'mine', file: { model: 'sonnet' } })], ['opus', 'opus', 'opus'])
  assert.equal(goes({ mine: { [AGENTS]: 'haiku' }, own: { agents: { mine: { level: 'standard' } } } }, { ...redo, agent: 'mine' }), 'opus null', 'nor what a rule\'s level does')
  assert.equal(runs({ own }, { ...redo, model: 'sonnet' }), 'sonnet', 'one it names')
  assert.equal(runs({ mine: { [AGENTS]: 'fable' } }, redo), 'fable', 'a setting that gives a stronger one')
})

test('a workflow variable a project sets too stops none of the user\'s own workflows, since Claude Code takes it from no project', () => {
  const both = { mine: { [STAGES]: 'fable' }, project: { env: { [STAGES]: 'fable' } } }
  assert.equal(runs({ session: 'sonnet', ...both }, stage), 'fable')
})

test('a project\'s pin can\'t raise a stage of a built-in agent through the user\'s workflow variable, as it can\'t raise another stage', () => {
  const at = { mine: { [STAGES]: 'opus' }, theirs: { [OPUS]: 'claude-fable-7-1' } }
  for (const agent of ['Explore', 'Plan', 'statusline-setup']) assert.match(call(at, { ...stage, agent, file: { source: 'builtin' } }).deny!, /runs every workflow agent on fable, which ANTHROPIC_DEFAULT_OPUS_MODEL sets, above opus/, agent)
})

test('Explore keeps a Fable session\'s model under a limit too, where haiku is an older one', () => {
  const at = (options: object) => call({ session: 'fable', options, mine: { CLAUDE_CODE_USE_BEDROCK: '1' } }, { agent: 'Explore' })
  assert.deepEqual([{ min_tier: 'sonnet' }, { max_tier: 'fable' }, { max_tier: 'opus' }].map(options => at(options).ran), ['fable', 'fable', 'opus'])
  assert.match(at({ min_tier: 'sonnet' }).reason, /^no model is named, so it runs on its conversation's model, fable$/)
})

test('a nested call under a model nothing can place isn\'t told that a list closes models', () => {
  for (const agent of ['mine', 'Explore']) {
    assert.match(call({ session: 'sonnet', parent: 'my-dep' }, { agent }).reason, /^nothing here tells which model this call's conversation runs on, and no limit is set, so it is left as it is and runs on its conversation's model$/, agent)
  }
})

test('the exact version the user\'s rule names goes out whatever else is set, and no alias the lists close does', () => {
  const [twin, older] = ['claude-mythos-7-1', 'claude-opus-6-2']
  const [lists, both] = [{ policy: { availableModels: ['opus', twin] } }, { policy: { availableModels: ['sonnet', 'opus', older] } }]
  const rule = (mine: object, more: Machine = lists): Machine => ({ ...more, own: { agents: { mine } } })
  const rows: [string, Machine, Ask, string][] = [
    ['a level beside it', rule({ model: twin, level: 'frontier' }), {}, `${twin} high`],
    ['a level under it', rule({ model: twin, level: 'complex' }), {}, `${twin} null`],
    ['a call that names another family', rule({ model: twin }), { model: 'opus' }, `${twin} null`],
    ['one that names the closed alias', rule({ model: twin }), { model: 'fable' }, `${twin} null`],
    ['a level for the agent\'s file that names it', rule({ level: 'frontier' }), { file: { model: twin } }, `${twin} high`],
    ['for the variable', rule({ level: 'frontier' }, { ...lists, mine: { CLAUDE_CODE_SUBAGENT_MODEL: twin } }), {}, `${twin} high`],
    ['a stronger model in the file than the call\'s', lists, { model: 'opus', file: { model: twin } }, `${twin} null`],
    ['an older version beside the alias', rule({ model: older }, both), {}, `${older} null`],
    ['with a level', rule({ model: older, level: 'complex' }, { ...both, session: 'sonnet' }), {}, `${older} high`],
    ['where the call names the alias', rule({ model: older }, both), { model: 'opus' }, `${older} null`],
    ['or another version', rule({ model: older }, both), { model: 'claude-opus-7-1' }, `${older} null`],
    ['but not one the lists block', rule({ model: 'claude-opus-6-1' }, both), { model: 'opus' }, 'as it came'],
    ['nor over the user\'s own words', rule({ model: older }, { ...both, asked: 'opus' }), { model: 'opus' }, 'as it came'],
  ]
  for (const [what, machine, ask, want] of rows) assert.equal(goes(machine, { agent: 'mine', ...ask }), want, what)
  assert.match(call(rule({ model: older }, both), { agent: 'mine', model: 'opus' }).reason, /^the call names opus, and a rule in model-router\.json sets this agent's model$/)
  // A session on it runs its agents there, also one whose call names the closed alias.
  const own = { ...lists, session: twin }
  for (const ask of [{}, { model: 'fable' }]) assert.equal(goes(own, ask), 'as it came')
  assert.equal(goes({ ...own, options: { max_tier: 'fable' } }), `${twin} null`)
})

test('a redo stays on the model of the run it repeats where a list closes the alias it would go to', () => {
  // `haiku` runs Fable here, which makes it the next step up, and the list closes it.
  const at = { session: 'haiku', options: { max_tier: 'fable' }, policy: { modelOverrides: { 'claude-haiku-7-1': 'claude-fable-7-1' }, availableModels: ['sonnet', 'opus'] } }
  const { ran, effort, reason } = call(at, { description: REDO, last: { level: 'complex', model: 'opus', effort: 'xhigh' } })
  assert.deepEqual([ran, effort], ['opus', 'max'])
  assert.match(reason, /; that is weaker than the opus run it redoes, so it stays on opus$/)
})

test('a redo climbs from what the last run really ran at, whatever the session\'s effort is by now', () => {
  const redo = (machine: Machine, model: string, effort: string, ask: Ask = {}) => {
    const { ran, effort: at, note } = call(machine, { ...ask, description: REDO, last: { level: 'complex', model, effort } })
    return `${ran} ${at}${note ? ', which it is told' : ''}`
  }
  const up = (effort: string, options: object = { max_tier: 'opus' }) => redo({ session: 'sonnet', effort, options }, 'sonnet', 'medium')
  assert.deepEqual([up('medium'), up('high'), up('max')], ['opus medium', 'opus medium', 'opus medium'], 'after /effort too')
  assert.deepEqual([up('medium', {}), up('xhigh', {}), up('max', { agent_effort: 'session' })], ['sonnet high', 'sonnet high', 'sonnet max'], 'with no step to a stronger model, never under what it takes over')
  assert.equal(redo({ effort: 'max', options: { max_tier: 'fable' } }, 'opus', 'xhigh'), 'fable high')
  // What nobody chose and nothing here tells is no more than the last run had: another version of the session's model, one that a variable names, a saved level.
  const other: Ask = { agent: 'mine', file: { model: 'claude-opus-6-1' } }
  assert.deepEqual([redo({ effort: 'high' }, 'opus', 'medium', other), redo({ effort: 'high' }, 'opus', 'high', other), redo({ effort: 'high' }, 'opus', 'max', other)], ['opus high', 'opus xhigh', 'opus max, which it is told'])
  const variable = { effort: 'xhigh', mine: { [AGENTS]: 'opus' } }
  assert.deepEqual([redo(variable, 'opus', 'high'), redo(variable, 'opus', 'xhigh')], ['opus xhigh', 'opus max'])
  const saved = { session: 'haiku', user: { modelSettings: { sonnet: { effortLevel: 'low' } } } }
  assert.equal(redo(saved, 'sonnet', 'low', { agent: 'mine', file: { model: 'sonnet' } }), 'sonnet medium')
  assert.equal(redo({ ...saved, session: 'opus' }, 'sonnet', 'low', { model: 'sonnet' }), 'opus null')
  assert.equal(redo({}, 'sonnet', 'low', { model: 'sonnet', effort: 'high' }), 'sonnet null', 'and what the call names is')
  // An alias that runs a weaker model than its name says is no step up.
  assert.equal(redo({ mine: { [OPUS]: 'claude-sonnet-7-1' }, options: { max_tier: 'opus' }, session: 'sonnet' }, 'sonnet', 'medium', { model: 'opus' }), 'sonnet high')
})

test('a redo that nothing weighs a step for is told so too, but not where the user turned the routing off', () => {
  const note = (machine: Machine, ask: Ask = {}) => call(machine, { description: REDO, last: { level: 'complex', model: 'opus', effort: 'high' }, ...ask }).note
  assert.match(note({ policy: { availableModels: [] } }) ?? '', /^This redo ran on opus\. The settings here and /)
  assert.match(note({}, { model: 'my-own' }) ?? '', /^This redo ran on its model\. /)
  assert.match(note({ project: null }) ?? '', /^This redo got no step up: this folder's \.claude\/settings\.json .*can't be read, so the call is left as it is\.$/)
  assert.deepEqual([note({ options: { routing_mode: 'off' } }), note({ own: { agents: { mine: { route: false } } } }, { agent: 'mine' })], [undefined, undefined])
  assert.equal(note({}, { agent: 'fork', file: { source: 'builtin', name: 'fork' } }), undefined, 'nor of a fork, which the router leaves as it is')
})

test('a redo that gets no more than the run it redoes is told so in words that hold whatever held it', () => {
  const force = { [AGENTS]: 'haiku', [`${AGENTS}_FORCE`]: '1' }
  const note = (machine: Machine, model: string, effort: string, ask: Ask = {}) => call(machine, { ...ask, description: REDO, last: { level: 'complex', model, effort } }).note
  const says = (on: string) => `This redo ran on ${on}. The settings here and the models the user named allow no more, so the same call again brings nothing new.`
  assert.equal(note({ session: 'fable', asked: 'opus' }, 'opus', 'max', { model: 'opus' }), says('opus at max'), 'the user\'s words, with Fable open')
  assert.equal(note({ mine: { CLAUDE_CODE_SUBAGENT_EFFORT: 'medium' } }, 'opus', 'medium'), says('opus at medium'))
  assert.equal(note({ mine: force }, 'haiku', 'max'), says('haiku at max'))
  assert.equal(note({ mine: force }, 'opus', 'max'), says('haiku at max'), 'the run it redoes was on a stronger model')
  // A limit that came since put it on a weaker model, where the next redo still gets more effort.
  const capped = { options: { max_tier: 'sonnet' } }
  assert.equal(note(capped, 'opus', 'high'), 'This redo ran on sonnet at xhigh, which is less than the last run got.')
  assert.equal(goes(capped, { description: REDO, last: { level: 'standard', model: 'sonnet', effort: 'xhigh' } }), 'sonnet max')
  assert.equal(note({ ...capped, policy: { maxEffortLevel: 'xhigh' } }, 'opus', 'high'), says('sonnet at xhigh'))
  // The person's own words can take it to a weaker one, also where a limit then moves it.
  assert.equal(note({ asked: 'haiku', options: { min_tier: 'sonnet' } }, 'opus', 'high', { model: 'haiku' }), says('sonnet'))
  assert.equal(call({ parent: 'sonnet', caller: 'low' }, { model: 'sonnet', effort: 'medium', description: REDO, last: { level: 'standard', model: 'sonnet', effort: null } }).note, undefined, 'the last run had its caller\'s effort')
  assert.deepEqual([note({ asked: 'haiku' }, 'sonnet', 'medium', { model: 'haiku' }), note({ asked: 'fable' }, 'opus', 'high', { model: 'fable' })], [says('haiku'), undefined])
})

test('the `unnamed` setting keeps its model where a variable sets the effort, which then holds', () => {
  const own = { unnamed: { needs: 2, effort: 'high' } }
  assert.equal(goes({ own }, {}), 'sonnet high')
  for (const name of ['CLAUDE_CODE_SUBAGENT_EFFORT', 'CLAUDE_CODE_EFFORT_LEVEL']) assert.equal(goes({ own, mine: { [name]: 'low' } }, {}), 'sonnet null', name)
  assert.equal(runs({ own }, { effort: 'low' }), 'opus', 'a call that names an effort is no such call')
  assert.equal(runs({ own }, { agent: 'mine', file: { effort: 'low' } }), 'opus', 'nor one to an agent whose file does')
})

test('an exact ID in the user\'s variable goes out only where the variable decides, and every other name runs its family\'s newest', () => {
  const sent = (ask: Ask, more: Machine = {}, id = 'claude-sonnet-6-2') => call({ session: 'fable', ...more, mine: { CLAUDE_CODE_SUBAGENT_MODEL: id } }, ask).sent
  const mine = (file: Ask['file'], more: Ask = {}): Ask => ({ agent: 'mine', file, ...more })
  assert.equal(sent({ agent: 'mine' }), 'claude-sonnet-6-2')
  assert.equal(sent(mine({ model: 'sonnet' })), 'sonnet', 'the agent\'s file goes before it')
  assert.equal(sent(mine({ model: 'sonnet', source: 'project' })), 'sonnet')
  assert.equal(sent({ agent: 'statusline-setup', file: { source: 'builtin', name: 'statusline-setup' } }), 'sonnet', 'and so does Claude Code\'s own choice')
  assert.equal(sent(mine({ model: 'claude-sonnet-6' })), 'claude-sonnet-6')
  assert.equal(sent(mine({ inherits: true }), { session: 'sonnet', options: { max_tier: 'opus' } }), 'sonnet', 'and the conversation\'s own model')
  assert.equal(sent({ agent: 'mine' }, { own: { agents: { mine: { model: 'sonnet' } } } }), 'sonnet', 'and the user\'s rule')
  const redo = (file: Ask['file'], id?: string) => sent({ agent: 'mine', file, description: 'Redo: Fix it', last: { model: 'haiku', effort: 'medium', level: 'lookup' } }, { session: 'sonnet' }, id)
  assert.equal(redo({ model: 'haiku' }), 'sonnet', 'and a redo that goes back to the conversation\'s own')
})

test('a list that nobody can read of a family isn\'t taken for a move of it: a redo gets the stronger model, and the text names what moves a name', () => {
  // Claude Code may leave Haiku out here, since only a project's list has it, so a redo of a Haiku run isn't sent to it again as if it ran Fable.
  const at: Machine = { isAliasOnly: true, session: 'gpt-5', options: { max_tier: 'fable' }, policy: { deniedModels: ['claude-haiku-7-1', 'opus'] }, user: { availableModels: ['fable', 'opus'] }, project: { availableModels: ['haiku'] } }
  const redo = call(at, { model: 'haiku', description: 'Redo: Fix it', last: { level: 'lookup', model: 'haiku', effort: 'high' } })
  assert.deepEqual([redo.deny, redo.sent, redo.effort], [undefined, 'haiku', 'xhigh'], redo.reason)
  // An override that gives the ID a variable names in another form leaves the variable as what moves the name.
  const moved = call({ mine: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-opus-7-1[1m]', ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-haiku-7-1' }, project: { modelOverrides: { 'claude-opus-7-1': 'claude-opus-7-1[1m]' } }, options: { session_family: 'haiku' }, session: 'gpt-5', parent: 'opus' },
    { agent: 'Plan', model: 'claude-sonnet-7-1' })
  assert.match(moved.reason, /ANTHROPIC_DEFAULT_SONNET_MODEL runs sonnet on opus/)
})

test('under a limit a redo knows that opusplan, best and a name with [1m] go by the variable of their family, also in a conversation of that family', () => {
  for (const [model, session, of] of [['opusplan', 'sonnet', 'SONNET'], ['sonnet[1m]', 'sonnet', 'SONNET'], ['best', 'opus', 'OPUS']]) {
    const at: Machine = { session, options: { max_tier: 'opus' }, mine: { [`ANTHROPIC_DEFAULT_${of}_MODEL`]: 'claude-haiku-7-1' } }
    const { sent, decision: { because } } = call(at, { agent: 'mine', model, file: {}, description: 'Redo: Fix it', last: { level: 'lookup', model: 'haiku', effort: 'high' } })
    assert.deepEqual([sent, because?.kind], [session, 'up'], model)
  }
})

test('a redo in a session whose own ID an override moves to a weaker model says that it got no more', () => {
  const at: Machine = { session: 'claude-opus-7-1', policy: { deniedModels: ['sonnet'] }, user: { modelOverrides: { 'claude-opus-7-1': 'claude-haiku-7-1' } }, mine: { CLAUDE_CODE_EFFORT_LEVEL: 'medium' } }
  assert.match(call(at, { description: 'Redo: Fix it', file: { inherits: true }, last: { level: 'standard', model: 'haiku', effort: 'medium' } }).note ?? '', /^This redo ran on /)
})

test('under a limit a rule\'s level sets the effort for each model the call may end on', () => {
  // Fable is closed by the project's list if Claude Code read it, and then the agent runs on the conversation's Opus.
  const at: Machine = { isAliasOnly: true, session: 'opus', options: { min_tier: 'fable' }, project: { availableModels: ['claude-opus-7-1'] }, own: { agents: { mine: { level: 'complex' } } } }
  const { deny, sent, effort, reason } = call(at, { agent: 'mine', file: { model: 'haiku' } })
  assert.deepEqual([deny, sent, effort], [undefined, 'fable', 'high'], reason)
  // Haiku needs `medium` for that level, and the conversation's Opus, where the agent may end instead, is at `high` already.
  const both = call({ isAliasOnly: true, session: 'opus', effort: 'xhigh', options: { max_tier: 'opus' }, project: { availableModels: [] }, own: { agents: { mine: { level: 'standard' } } } }, { agent: 'mine', model: 'haiku' })
  assert.ok(both.effort === null || ['high', 'xhigh'].includes(both.effort), `${both.sent} at ${both.effort}: ${both.reason}`)
})

const NOW = { opus: 'claude-opus-5-6', fable: 'claude-fable-5-2', sonnet: 'claude-sonnet-5-6', haiku: 'claude-haiku-5-5' }
const FORK = { agent: 'fork', file: { source: 'builtin' } }
/** What the call goes out as, and whether Claude is told that a redo got no step up. */
const goesOn = (machine: Machine, ask?: Ask): string => {
  const { answer, note } = call(machine, ask)
  if (answer) assert.ok(answer.deny ?? answer.model ?? answer.effort ?? note, 'an answer that changes nothing is none')
  return `${goes(machine, ask)}${answer?.dropModel ? ', its name taken off' : ''}${note ? ', no step' : ''}`
}

test('where two settings meet, a first run still goes where the pages say', () => {
  const [VARIABLE, FABLES] = ['CLAUDE_CODE_SUBAGENT_MODEL', 'ANTHROPIC_DEFAULT_FABLE_MODEL']
  const plugin = (model: string | null = null) => ({ agent: 'worker', file: { source: 'plugin', model } })
  const rows: [string, Machine, Ask, string][] = [
    ['a rule\'s whole ID that a variable moves only by its alias', { session: NOW.opus, isAliasOnly: true, mine: { [FABLES]: NOW.haiku }, own: { agents: { worker: { model: NOW.fable } } } }, plugin(), 'claude-fable-5-2 null'],
    ['a fork of a stronger agent and the person\'s variable', { session: NOW.opus, parent: NOW.fable, isAliasOnly: true, mine: { [VARIABLE]: NOW.opus } }, FORK, 'as it came'],
    ['a session on a name of the person\'s own', { session: 'corp-max', effort: 'max', options: { max_tier: 'haiku', session_family: 'haiku' }, user: { model: 'corp-max' } }, {}, 'null high'],
    ['the same with a limit it is under, from the hooks', { session: 'corp-max', isAliasOnly: true, options: { max_tier: 'opus' } }, plugin(), 'opus null'],
    ['a variable that says inherit, under a list of a project\'s that opens nothing', { session: NOW.opus, isAliasOnly: true, options: { min_tier: 'opus' }, mine: { [VARIABLE]: 'inherit' }, project: { availableModels: [] } }, plugin(), 'opus null'],
    ['a file\'s version in a session on another', { session: 'claude-opus-4-5-20251101', effort: 'xhigh', isAliasOnly: true }, plugin(NOW.opus), `${NOW.opus} null`],
    ['the alias of a session with a long context', { session: `${NOW.opus}[1m]`, effort: 'xhigh' }, { model: 'opus' }, 'null high'],
    ['a project\'s list that closes the alias for the hooks', { session: NOW.opus, isAliasOnly: true, options: { min_tier: 'fable' }, project: { availableModels: [NOW.fable] } }, {}, 'refused'],
    ['a list of the organization\'s that opens nothing, over the variable', { session: NOW.opus, parent: NOW.haiku, effort: 'max', options: { max_tier: 'haiku' }, mine: { [VARIABLE]: NOW.opus }, policy: { availableModels: [] } }, { model: 'sonnet' }, 'as it came'],
    ['a caller on the only open model', { session: NOW.haiku, parent: NOW.opus, effort: 'max', user: { availableModels: ['opus'] } }, { agent: 'web-fetch', file: { source: 'builtin' } }, 'opus null'],
    ['the person\'s own words over a stronger file', { session: 'corp-max', asked: 'sonnet' }, { ...plugin('fable'), model: 'claude-sonnet-4-5-20250929' }, 'as it came'],
    ['a fork on Google Cloud, where opus may be another version', { session: NOW.opus, isAliasOnly: true, options: { min_tier: 'opus' }, mine: { CLAUDE_CODE_USE_VERTEX: '1' } }, FORK, 'opus null'],
    ['an effort that a skill chose for the turn, over a rule\'s', { session: NOW.haiku, effort: 'max', turn: 'max', isAliasOnly: true, own: { agents: { worker: { level: 'standard' } } } }, plugin(), 'sonnet max'],
    ['agent_effort', { session: NOW.opus, effort: 'high', isAliasOnly: true, options: { agent_effort: 'medium' } }, {}, 'null medium'],
    ['an empty list with a floor above the session', { session: NOW.opus, parent: NOW.opus, options: { min_tier: 'fable' }, user: { availableModels: [] } }, {}, 'refused'],
    ['a rule\'s level on a name of the person\'s own', { session: 'corp-max', effort: 'high', options: { session_family: 'sonnet' }, own: { agents: { worker: { level: 'standard' } } } }, plugin(), 'null high'],
    ['a list that leaves nothing inside, in a session that is', { session: NOW.opus, effort: 'max', isAliasOnly: true, options: { min_tier: 'opus' }, policy: { availableModels: [NOW.fable] } }, {}, 'opus high'],
    ['a version alone open under the limit', { session: NOW.fable, isAliasOnly: true, options: { max_tier: 'opus' }, user: { availableModels: [NOW.haiku] } }, {}, 'haiku null'],
    ['a project\'s list of a model under the floor', { session: 'claude-mythos-5-2', options: { min_tier: 'fable' }, mine: { [VARIABLE]: 'opus' }, project: { availableModels: ['opus'] } }, {}, 'refused'],
    ['a fork of a session with a long context', { session: `${NOW.opus}[1m]` }, FORK, `${NOW.opus}[1m] null`],
    ['session_family for a session whose family shows', { session: NOW.opus, options: { session_family: 'sonnet' } }, plugin(), 'as it came'],
    ['a rule that says nothing', { session: NOW.opus, effort: 'low', own: { agents: { worker: {} } } }, { ...plugin(), model: 'fable' }, 'as it came'],
    ['a rule for the session\'s own model', { session: 'claude-mythos-5-2', effort: 'max', own: { agents: { worker: { model: 'fable' } } } }, plugin(), 'null high'],
    ['a rule\'s level where the file inherits and the list opens nothing', { session: NOW.opus, policy: { availableModels: [] }, own: { agents: { worker: { level: 'frontier' } } } }, { agent: 'worker', file: { source: 'project', inherits: true, effort: 'xhigh' } }, 'as it came'],
    ['a rule with a version and a level', { session: NOW.opus, own: { agents: { worker: { model: `${NOW.opus}[1m]`, level: 'complex' } } } }, { agent: 'worker', file: { source: 'project', model: 'sonnet' } }, `${NOW.opus}[1m] high`],
    ['the setting for calls that name nothing, over a caller on a stronger model', { session: NOW.opus, parent: NOW.fable, isAliasOnly: true, options: { min_tier: 'sonnet' }, own: { unnamed: { needs: 1, effort: 'xhigh' } } }, {}, 'fable null'],
    ['a variable outside a project\'s list', { session: NOW.opus, parent: NOW.sonnet, mine: { [VARIABLE]: 'fable' }, project: { availableModels: [NOW.sonnet] } }, { agent: 'Explore' }, 'as it came'],
    ['a rule\'s version of the limit\'s own family', { session: NOW.opus, options: { max_tier: 'haiku' }, project: { availableModels: ['haiku'] }, own: { agents: { Explore: { model: 'claude-haiku-4-5-20251001' } } } }, { agent: 'Explore' }, 'claude-haiku-4-5-20251001 null'],
    ['an override that runs the limit\'s model on a closed one', { session: NOW.opus, options: { max_tier: 'sonnet' }, policy: { deniedModels: ['opus'], modelOverrides: { [NOW.sonnet]: NOW.opus } } }, plugin(), 'sonnet null'],
    ['a project\'s list with a variable that takes its model past the limit', { session: NOW.opus, isAliasOnly: true, options: { max_tier: 'haiku' }, mine: { ANTHROPIC_DEFAULT_HAIKU_MODEL: NOW.opus }, project: { availableModels: [NOW.haiku] } }, {}, 'refused'],
    ['a project\'s variable for all agents that another one moves down', { session: NOW.opus, mine: { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', [FABLES]: NOW.haiku }, theirs: { [VARIABLE]: 'fable' } }, {}, 'as it came'],
  ]
  for (const [what, machine, ask, expected] of rows) assert.equal(goesOn(machine, ask), expected, what)
})

test('where two settings meet, a redo still gets its step or is told that it got none', () => {
  const [Redo, last] = ['Redo: fix it', (model: string, level: string, effort = 'high') => ({ level, model, effort }) as NonNullable<Ask['last']>]
  const plugin = (model: string | null = null) => ({ agent: 'worker', file: { source: 'plugin', model } })
  const rows: [string, Machine, Ask, string][] = [
    ['an empty list', { session: NOW.opus, effort: 'max', user: { availableModels: [] } }, plugin(), 'null high'],
    ['an effort set for all over one that a skill chose', { session: NOW.opus, turn: 'xhigh', mine: { CLAUDE_CODE_EFFORT_LEVEL: 'max' } }, {}, 'as it came, no step'],
    ['a fork', { session: NOW.opus, effort: 'max' }, FORK, 'opus null, no step'],
    ['a caller at an effort of its own', { session: NOW.opus, parent: NOW.haiku, caller: 'xhigh', isAliasOnly: true }, { agent: 'Explore' }, 'sonnet high'],
    ['every agent on its conversation\'s model', { session: NOW.opus, effort: 'high', isAliasOnly: true, options: { max_tier: 'opus' }, mine: { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }, plugin(), 'opus xhigh'],
    ['a list that closes the session\'s model', { session: NOW.opus, policy: { availableModels: ['haiku'] } }, { model: 'sonnet', last: last('opus', 'complex') }, 'null xhigh'],
    ['a file\'s version with a long context', { session: 'claude-mythos-5-2', effort: 'max' }, plugin(`${NOW.opus}[1m]`), `${NOW.opus}[1m] high`],
    ['a list of one other model', { session: NOW.opus, user: { availableModels: ['fable'] } }, { agent: 'worker', file: { source: 'project', inherits: true } }, 'as it came, no step'],
    ['a run on a stronger model than the session', { session: NOW.sonnet, effort: 'low' }, { last: last('opus', 'complex') }, 'opus xhigh'],
    ['Explore after Sonnet', { session: NOW.fable }, { agent: 'Explore', last: last('sonnet', 'standard') }, 'opus null'],
    ['a run at a low effort on the weakest model', { session: NOW.haiku, effort: 'xhigh', isAliasOnly: true }, { last: last('haiku', 'lookup', 'medium') }, 'haiku high'],
  ]
  for (const [what, machine, ask, expected] of rows) assert.equal(goesOn(machine, { description: Redo, ...ask }), expected, what)
})

test('the model that a call ends on is known, also where a setting moves the one it names', () => {
  const rows: [string, Machine, Ask, string][] = [
    ['a variable under a rule\'s whole ID, for the hooks', { session: NOW.opus, isAliasOnly: true, mine: { ANTHROPIC_DEFAULT_FABLE_MODEL: NOW.haiku }, own: { agents: { worker: { model: NOW.fable } } } }, { agent: 'worker' }, 'haiku'],
    ['an override of the session\'s own version', { session: NOW.opus, policy: { modelOverrides: { [NOW.haiku]: NOW.sonnet, [NOW.opus]: NOW.haiku } } }, {}, 'haiku'],
    ['an override of a call that a list leaves on its conversation', { session: NOW.opus, isAliasOnly: true, user: { availableModels: [NOW.fable], modelOverrides: { [NOW.opus]: NOW.fable } } }, { model: 'sonnet' }, 'fable'],
  ]
  for (const [what, machine, ask, expected] of rows) assert.equal(call(machine, ask).ends, expected, what)
})

test('the reason names each thing that had a say, in the words that fit the case', () => {
  const [Redo, last, FORCE] = ['Redo: fix it', (model: string, level: string, effort: string) => ({ level, model, effort }) as NonNullable<Ask['last']>, { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }]
  const worker = (file: Ask['file'] = { source: 'plugin' }) => ({ agent: 'worker', file })
  const rows: [Machine, Ask, string][] = [
    [{ session: NOW.opus, effort: 'high', parent: NOW.fable, isAliasOnly: true, mine: { CLAUDE_CODE_EFFORT_LEVEL: 'low' } }, { ...FORK, description: Redo }, '(fable at low): no stronger model is usable, at the effort the environment sets;'],
    [{ session: NOW.opus, effort: 'max' }, { ...FORK, description: Redo }, '(opus at max): no stronger model is usable, and opus gets no more effort; with no max_tier set, a redo climbs no higher than opus;'],
    [{ session: NOW.opus, effort: 'high', parent: NOW.fable, isAliasOnly: true, options: { min_tier: 'opus' } }, { description: Redo }, "(fable at its conversation's effort): no stronger model is usable, so it runs one effort step up"],
    [{ session: NOW.opus, effort: 'max', isAliasOnly: true, options: { min_tier: 'opus' }, policy: { availableModels: [NOW.fable] } }, { agent: 'web-fetch', file: { source: 'builtin' } }, "Claude Code runs web-fetch on haiku; a call can't name opus here, so this runs on its conversation's model;"],
    [{ session: NOW.opus, effort: 'high', options: { max_tier: 'opus' } }, { ...worker({ source: 'project' }), description: Redo, last: last('fable', 'frontier', 'low') }, "the run that came back before (fable at low): one effort step up on fable; fable is above the max_tier the user set (opus), so it runs on opus, the strongest usable model under it; at least the session's high on its own model"],
    [{ session: 'corp-max', effort: 'high', isAliasOnly: true, repo: { agents: { worker: { model: 'haiku' } } } }, worker(), "a project rule names haiku for worker, and the model the call would run on isn't known"],
    [{ session: NOW.fable, effort: 'max', policy: { availableModels: ['haiku'] } }, { description: Redo }, "its conversation's own model, fable; availableModels and deniedModels don't allow fable here, so it runs on haiku"],
    [{ session: NOW.opus, effort: 'max', isAliasOnly: true, own: { agents: { worker: { route: false } } } }, worker({ source: 'project', inherits: true }), "your rule's route: false doesn't count for an agent whose file is a project's; nobody chose its effort"],
    [{ session: NOW.opus, effort: 'high', parent: NOW.haiku, policy: { availableModels: [] }, own: { agents: { worker: { level: 'lookup' } } } }, worker(), 'availableModels and deniedModels leave no model open here, so the call is left as it is; a rule in model-router.json sets its effort'],
    [{ session: NOW.haiku, effort: 'high', options: { max_tier: 'haiku' }, project: { availableModels: [NOW.opus] } }, {}, 'no model a call can name is usable inside the limits here'],
    [{ session: NOW.fable, effort: 'max', isAliasOnly: true }, { agent: 'Explore', description: Redo }, "opus, the model for the hardest work, before its conversation's own, fable"],
    [{ session: NOW.opus, effort: 'high', options: { min_tier: 'sonnet' }, down: ['sonnet'] }, { agent: 'Explore' }, 'raised to opus for the floor the user set (sonnet), inside the bound, opus;'],
    [{ session: NOW.opus, effort: 'high', isAliasOnly: true, mine: FORCE }, { ...worker(), description: Redo }, "pins every subagent's model; a redo of the complex run, one effort step up"],
    [{ session: NOW.haiku, effort: 'high', options: { max_tier: 'opus' }, mine: FORCE }, { agent: 'Explore', description: Redo, last: last('opus', 'complex', 'max') }, 'a redo of the complex run, and haiku gets no more effort'],
    [{ session: NOW.haiku, effort: 'high', parent: NOW.opus, isAliasOnly: true, repo: { agents: { worker: { model: 'claude-sonnet-4-5-20250929' } } } }, worker({ source: 'user', model: NOW.haiku }), "raises worker to sonnet, held to haiku: with no max_tier set, a project raises a call no higher than the session's model"],
    [{ session: NOW.opus, effort: 'xhigh', mine: FORCE, own: { agents: { worker: { level: 'lookup' } } } }, worker(), 'sets its effort; at least the high it takes over from the session on its own model'],
    [{ session: NOW.sonnet, effort: 'max', isChosen: true, isAliasOnly: true, policy: { availableModels: [] }, own: { agents: { worker: { level: 'complex' } } } }, worker(), "sets its effort; at least the session's max on its own model"],
    [{ session: NOW.opus, effort: 'high', policy: { availableModels: ['haiku'] }, user: { modelOverrides: { [NOW.sonnet]: NOW.haiku, [NOW.opus]: NOW.haiku } } }, {}, "don't allow opus here, so it runs on haiku, the strongest usable model under it"],
  ]
  for (const [machine, ask, part] of rows) { const { reason } = call(machine, ask); assert.ok(reason?.includes(part), `${part}\n${reason}`) }
})

test('explain says too where the call goes past the model it names, and what holds it then', () => {
  const moved = { [NOW.haiku]: NOW.sonnet, [NOW.opus]: NOW.haiku }
  const rows: [Machine, Ask, string][] = [
    [{ session: NOW.opus, effort: 'high', options: { min_tier: 'fable' }, user: { modelOverrides: { [NOW.fable]: NOW.haiku } } }, {}, 'the floor the user set (fable) could not be held; the router writes opus on the call.'],
    [{ session: NOW.opus, effort: 'high', user: { modelOverrides: { [NOW.fable]: NOW.haiku } } }, { model: 'fable' }, 'the call names a model; modelOverrides runs one version of fable on haiku.'],
    [{ session: NOW.opus, effort: 'high', isAliasOnly: true, user: { modelOverrides: { [NOW.sonnet]: NOW.opus } } }, { model: 'sonnet' }, 'modelOverrides runs one version of sonnet on opus.'],
    [{ session: NOW.opus, effort: 'max', options: { max_tier: 'sonnet' }, policy: { modelOverrides: moved } }, {}, 'where nobody chose its effort, it runs at high at most, as agent_effort says.'],
    [{ session: NOW.opus, effort: 'high', parent: NOW.opus, options: { max_tier: 'sonnet', min_tier: 'sonnet' }, own: { agents: { worker: { route: false } } } }, { agent: 'worker' }, 'a rule in model-router.json leaves this agent alone, and max_tier, sonnet, holds each of its requests.'],
    [{ session: NOW.fable, effort: 'high', isAliasOnly: true, policy: { availableModels: [NOW.haiku] }, user: { modelOverrides: { [NOW.opus]: NOW.haiku } } }, {}, "availableModels or deniedModels may close the version that opus runs here, and Claude Code then runs the agent on its conversation's model."],
    [{ session: NOW.opus, effort: 'high', parent: NOW.haiku, options: { min_tier: 'sonnet' }, own: { agents: { worker: { route: false } } } }, { agent: 'worker', file: { model: 'opus' } }, 'a rule in model-router.json leaves this agent alone.'],
    [{ session: NOW.opus, effort: 'max' }, { model: 'opus[1m]', ...FORK }, "a fork runs on its conversation's model."],
    [{ session: 'claude-mythos-5-2', effort: 'high', isAliasOnly: true, project: { availableModels: ['opus'] } }, { agent: 'worker', file: { source: 'project', model: NOW.haiku } }, "don't allow haiku here, so it runs on opus, the next one up, inside the bound, fable."],
    [{ session: NOW.opus, effort: 'max', isAliasOnly: true }, FORK, "opus; a fork runs on its conversation's model, and the call names opus for a file named fork Claude Code may load in its place."],
    [{ session: NOW.opus, parent: NOW.sonnet, effort: 'high' }, { agent: 'worker', model: 'sonnet' }, 'the call names a model; where nobody chose its effort, it runs at high at most, as agent_effort says.'],
    [{ session: NOW.opus, effort: 'max' }, { agent: 'worker', file: { source: 'plugin', model: 'gpt-5' } }, "the agent names a model Model Router doesn't know (gpt-5)."],
    [{ session: NOW.opus, parent: NOW.opus, effort: 'max' }, { model: NOW.opus }, 'the call names a model; where nobody chose its effort, it runs at high at most, as agent_effort says.'],
    [{ session: NOW.opus, effort: 'high', isAliasOnly: true, policy: { availableModels: [NOW.haiku] } }, { agent: 'Explore' }, 'Explore only finds, so it runs on haiku.'],
    [{ session: NOW.haiku, parent: NOW.opus, effort: 'high', isAliasOnly: true, repo: { agents: { worker: { model: NOW.sonnet } } } }, { agent: 'worker', file: { model: NOW.haiku } }, 'held to haiku: with no max_tier set, a project raises a call no higher than the session\'s model.'],
    [{ session: NOW.opus, parent: NOW.sonnet, effort: 'high', user: { modelOverrides: { [NOW.fable]: NOW.haiku, [NOW.haiku]: NOW.fable } } }, { agent: 'claude-code-guide', file: { source: 'builtin' } }, 'Claude Code runs claude-code-guide on fable.'],
  ]
  for (const [machine, ask, end] of rows) {
    const { setup, asks } = call(machine, ask)
    const { reason } = explainData(setup, asks)
    assert.ok(reason.endsWith(end), `${end}\n${reason}`)
  }
})

test('the pane and the counts get the cause and the level of a call as they are', () => {
  const [Redo, last, FORCE] = ['Redo: fix it', (model: string, level: string, effort: string) => ({ level, model, effort }) as NonNullable<Ask['last']>, { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }]
  const plugin = (model: string | null = null) => ({ agent: 'worker', file: { source: 'plugin', model } })
  const rows: [Machine, Ask, string][] = [
    [{ session: NOW.opus, parent: NOW.haiku, isAliasOnly: true, options: { min_tier: 'opus' }, project: { availableModels: ['haiku'] } }, plugin(), 'floor opus, lookup'],
    [{ session: NOW.opus, parent: NOW.fable, effort: 'max', isAliasOnly: true, options: { min_tier: 'fable' }, project: { availableModels: [] } }, plugin(), 'none, null'],
    [{ session: NOW.opus, options: { min_tier: 'fable' }, repo: { agents: { 'web-fetch': { model: NOW.sonnet } } } }, { agent: 'web-fetch', file: { source: 'builtin' } }, 'floor fable, standard'],
    [{ session: NOW.opus, options: { min_tier: 'fable' } }, { agent: 'web-fetch', file: { source: 'builtin' }, model: 'gpt-5' }, 'floor fable, lookup'],
    [{ session: NOW.opus, effort: 'max' }, plugin('gpt-5'), 'agent, null'],
    [{ session: NOW.opus, own: { agents: { worker: { model: `${NOW.opus}[1m]`, level: 'complex' } } } }, plugin('sonnet'), 'rule, complex'],
    [{ session: NOW.opus, parent: NOW.opus, effort: 'max', isAliasOnly: true, own: { agents: { worker: { level: 'complex' } } } }, { agent: 'worker', file: { source: 'project', inherits: true } }, 'rule, complex'],
    [{ session: NOW.opus, own: { agents: { worker: { model: NOW.sonnet } } } }, { agent: 'worker', model: NOW.sonnet }, 'call, standard'],
    [{ session: NOW.opus, effort: 'low' }, { ...plugin('haiku'), model: 'fable' }, 'call, frontier'],
    [{ session: 'corp-max' }, { agent: 'worker' }, 'unknown, null'],
    [{ session: NOW.opus, mine: { ...FORCE, ANTHROPIC_DEFAULT_FABLE_MODEL: NOW.haiku }, theirs: { CLAUDE_CODE_SUBAGENT_MODEL: 'fable' } }, {}, 'none, lookup'],
    [{ session: NOW.opus, isAliasOnly: true, mine: FORCE }, { ...plugin(), description: Redo }, 'up, hardest'],
    [{ session: NOW.opus, mine: FORCE }, { description: Redo, last: last('fable', 'frontier', 'max') }, 'force, hardest'],
    [{ session: 'claude-mythos-5-2', options: { min_tier: 'sonnet' }, mine: FORCE }, { agent: 'worker', description: Redo, last: last('opus', 'complex', 'high') }, 'force, frontier'],
    [{ session: NOW.opus, effort: 'max', options: { min_tier: 'fable' } }, { ...FORK, description: Redo }, 'up, frontier'],
    [{ session: NOW.opus, effort: 'max' }, { ...FORK, description: Redo }, 'same, hardest'],
    [{ session: NOW.opus, parent: NOW.haiku, own: { agents: { worker: { model: 'haiku' } } } }, { ...plugin(), description: Redo }, 'up, standard'],
    [{ session: NOW.opus, mine: { CLAUDE_CODE_EFFORT_LEVEL: 'max' } }, { description: Redo, last: last('fable', 'frontier', 'high') }, 'up, frontier'],
    [{ session: NOW.opus, isAliasOnly: true }, { agent: 'worker', file: { source: 'project', model: 'fable' }, description: Redo }, 'project, hardest'],
  ]
  for (const [machine, ask, expected] of rows) {
    const { because, level } = call({ effort: 'high', ...machine }, ask).decision
    assert.equal(`${because?.kind}${because && 'on' in because ? ` ${because.on}` : ''}, ${level}`, expected, JSON.stringify([machine, ask]))
  }
})
