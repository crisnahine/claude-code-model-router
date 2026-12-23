// What the person reads: the session check's question, how the routing stands, the policy, a dry run and the models table.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import type { Raw } from '../../plugins/model-router/hooks/core/world.ts'

const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { atLevel, explainData, explainText, modelsData, modelsText, policyText, statusText, switchedText } = await import('../../plugins/model-router/hooks/core/report.ts')
const { question, running, startEffort } = await import('../../plugins/model-router/hooks/core/session.ts')
const { definitionOf } = await import('../../plugins/model-router/hooks/core/agents.ts')

const NOW = 1_790_000_000_000
type More = { switched?: string; user?: object; project?: object; env?: Record<string, string>; settings?: Raw['settings'] }
const setup = (options: object = {}, model = 'claude-opus-5-6', { switched, user, project, env = {}, settings = {} }: More = {}) =>
  new Setup(worldOf({ files: { shipped, user, project }, options: { ...options }, env: new Map(Object.entries(env)), switched, marks: {}, now: NOW,
    settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...settings } }).from({ parent: model, nested: false, sessionModel: model }))
const call = (agent: string, toolInput: object = {}) => ({ agent, toolInput: { ...toolInput }, definition: definitionOf(agent, { source: 'built-in', description: '' }, []), kind: 'subagent' as const, sessionEffort: null, spawnerEffort: null,
  turnEffort: null, managed: new Set<string>(), policyUnread: false, projectPins: new Set<string>(), asked: null, last: null, start: null, unread: [] })

test('a session on Haiku is asked once which model to plan on, with the way to stop the question', () => {
  const made = setup({}, 'claude-haiku-5-5')
  const asked = question(made, 'claude-haiku-5-5', startEffort(made, 'claude-haiku-5-5'))!
  assert.equal(asked.question, 'Model Router works best with a strong session to plan and delegate. This session is on Haiku at medium. Which model should it run on?')
  assert.deepEqual(asked.options.map(o => o.label), ['Opus (Recommended)', 'Fable (the strongest model)', 'Sonnet (at high effort or higher)', 'Stay on Haiku at medium'])
  assert.deepEqual(asked.options[0]!.then!.options.map(o => [o.label, o.effort]), [["medium (Recommended, Claude Code's default)", undefined], ['high', 'high'],
    ['xhigh', 'xhigh'], ['max (this session only)', 'max']])
  assert.equal(asked.options.at(-1)!.then!.options[1]!.check, 'off')
  assert.equal(question(made, 'claude-haiku-5-5', 'medium', { locked: true })!.options.at(-1)!.then, undefined)
})

test('a session on a recommended setup, or on a model no family places, is asked nothing', () => {
  assert.equal(question(setup(), 'claude-opus-5-6', 'medium'), null)
  assert.equal(question(setup({}, 'my-deployment'), 'my-deployment', null), null)
  assert.deepEqual(running(setup(), 'claude-opus-5-6', 'low'), { model: 'opus', effort: 'low', recommended: false })
  assert.deepEqual(running(setup(), 'claude-opus-5-5', 'high'), { model: 'opus', effort: 'high', recommended: !question(setup(), 'claude-opus-5-5', 'high') })
})

test('how the routing stands: the limits, what the session runs on, and the calls, with what was changed and tried again only where something was', () => {
  const { options } = setup({ max_tier: 'opus', min_tier: 'sonnet' }).input
  const session = { model: 'sonnet', effort: 'medium', recommended: false }
  assert.equal(statusText(options, { calls: 1, changed: 0, redos: 0 }, session, false),
    '**Routing is on**. Each agent runs on the model that fits its work, no higher than **opus** and no lower than **sonnet**.\n\n'
    + 'This session runs on **sonnet** at medium effort, estimated before the first request, below the recommended setups.\nSo far: 1 agent call.\n\n'
    + '`/model-router off` turns it off for this session, and Routing mode in `/config` for good. `/model-router help` lists the rest.')
  assert.match(statusText(options, { calls: 3, changed: 2, redos: 1 }, null, true), /\n\nSo far: 3 agent calls, 2 changed, 1 second try\.\n/)
  assert.match(statusText(options, { calls: 3, changed: 2, redos: 2 }, null, true), /, 2 second tries\.\n/)
  const off = statusText(setup({}, undefined, { switched: 'off' }).input.options, { calls: 0, changed: 0, redos: 0 }, { model: 'opus', effort: null, recommended: true }, true)
  assert.match(off, /^\*\*Routing is off\*\* for this session\.\n\nThis session runs on \*\*opus\*\*\.\nSo far: 0 agent calls\.\n\n`\/model-router on` turns it on /)
})

test('a switch says whether it lasts', () => {
  assert.equal(switchedText(setup({}, undefined, { switched: 'off' }).input.options), 'Routing is off for this session. To keep it off, set Routing mode in /config.')
  assert.equal(switchedText(setup({}, undefined, { switched: 'auto' }).input.options), 'Routing is on, as Routing mode in /config sets it.')
})

test('the policy names each level, what an unnamed call to an agent runs on, and what is not in use', () => {
  const text = policyText(setup({ max_tier: 'opus' }), [call('general-purpose'), call('Explore'), call('odd | name')])
  assert.match(text, /^Routing: \*\*auto\*\*\. Cap: \*\*opus\*\*\. Models in use: haiku, sonnet and opus \(not in use: fable\)\. Delegation: \*\*strict\*\*\./)
  assert.match(text, /\| lookup \| haiku \| medium \|\n\| standard \| sonnet \| medium \|\n\| complex \| opus \| high \|/)
  assert.match(text, /\| general-purpose \| sonnet \| medium \|\n\| Explore \| haiku \| medium \|\n\| not a plain name \|.*$/)
  assert.match(policyText(setup(), []), /Cap: \*\*none\*\*\. Models in use: haiku, sonnet, opus and fable\. Delegation/)
  assert.match(policyText(setup({ max_tier: 'sonnet', min_tier: 'opus' }), []), /Cap: \*\*sonnet\*\*\. Floor \*\*opus\*\* is ignored, because the cap \(sonnet\) is weaker\./)
  assert.match(policyText(setup({ min_tier: 'opus' }), []), /Cap: \*\*none\*\*\. Floor: \*\*opus\*\*\. Models in use: opus and fable \(not in use: haiku and sonnet\)\./)
})

test('the policy says what a limit, a lock or a forced model leaves of a level', () => {
  assert.match(policyText(setup({}, undefined, { settings: { user: { maxEffortLevel: 'medium' } } }), []), /\| complex \| opus \| medium \(effort held to medium by maxEffortLevel\) \|/)
  assert.deepEqual(atLevel(setup({}, undefined, { settings: { policy: { lockedEffortLevel: 'high' } } }), 'lookup'), { model: 'haiku', effort: 'high', held: 'effort set to high by lockedEffortLevel' })
  assert.equal(atLevel(setup({ max_tier: 'sonnet' }), 'complex').effort, 'xhigh', 'one step more on a model weaker than the level needs')
  // The cap is the one for the version a subagent runs: here the conversation's own older Opus.
  const older = { settings: { user: { modelSettings: { 'claude-opus-4-8': { maxEffortLevel: 'low' } } } } }
  assert.equal(atLevel(setup({}, 'claude-opus-4-8', older), 'complex').effort, 'low')
  const closed = policyText(setup({ max_tier: 'haiku' }, undefined, { settings: { policy: { availableModels: ['opus'] } } }), [call('general-purpose', {})])
  assert.match(closed, /Models in use: none \(not in use: haiku, sonnet, opus and fable\)/)
  assert.match(closed, /\| lookup \| left as it is \| medium \|/)
  assert.match(closed, /\| general-purpose \| refused \|/)
  const forced = policyText(setup({}, undefined, { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', CLAUDE_CODE_EFFORT_LEVEL: 'low' } }), [call('general-purpose')])
  assert.match(forced, /\| general-purpose \| haiku \| as the agent or session sets it \|$/)
})

test('the policy tells where the user\'s own setting for unnamed calls runs them', () => {
  const user = { unnamed: { needs: 2, effort: 'high' } }
  assert.match(policyText(setup({}, undefined, { user }), []), /Your `unnamed` setting runs a subagent call at standard that names no effort either on sonnet at high in a session on a model stronger than sonnet\./)
  assert.match(policyText(setup({ min_tier: 'opus' }, undefined, { user }), []), /Your `unnamed` setting names sonnet, which isn't usable here, so a subagent call that names neither model nor effort runs at standard\./)
  assert.doesNotMatch(policyText(setup(), []), /unnamed/)
})

test('a dry run says what a call would run on and why', () => {
  const text = explainText(setup({ max_tier: 'sonnet' }), call('general-purpose', { model: 'opus', effort: 'high' }))
  assert.match(text, /^Level: \*\*\w+\*\*\.\nModel: \*\*sonnet\*\*, effort: unchanged \(the call is changed\)\.\nWhy: .+[^.]\.\nModels in use: haiku, sonnet\.$/)
  assert.match(explainText(setup(), call('general-purpose', { model: 'haiku', effort: 'high' })), /\nModel: \*\*haiku\*\*, effort: unchanged \(the call is left as it is\)\.\n/)
  assert.match(explainText(setup(), call('general-purpose', { model: 'haiku' })), /\nModel: \*\*haiku\*\*, effort: medium \(the call is changed\)\.\n/)
  const closed = { settings: { policy: { availableModels: ['opus'] } } }
  assert.match(explainText(setup({ max_tier: 'haiku' }, undefined, closed), call('general-purpose')), /\nModel: none, the router refuses the call, so it doesn't start\.\nWhy: .+\nModels in use: none: availableModels and deniedModels leave no registry model open\.$/)
  assert.match(explainText(setup({}, 'my-deployment', { settings: { policy: { deniedModels: ['haiku', 'sonnet', 'opus', 'fable'] } } }), call('fork')), /^Level: none, the model it runs on isn't known\.\nModel: \*\*left as it is\*\*/)
})

test('a dry run for a program names the agent only where its name is plain, and a refused call no model', () => {
  const made = setup({ max_tier: 'sonnet' })
  assert.deepEqual(explainData(made, call('general-purpose', { model: 'opus', effort: 'high' })), { schema: 'model-router.explain/1', agent: 'general-purpose', level: 'complex',
    action: 'rewrite', model: 'sonnet', effort: null, reason: explainData(made, call('general-purpose', { model: 'opus', effort: 'high' })).reason, models_in_use: ['haiku', 'sonnet'] })
  assert.equal(explainData(made, call('x | y')).agent, 'not a plain name')
  const closed = setup({ max_tier: 'haiku' }, undefined, { settings: { policy: { availableModels: ['opus'] } } })
  const { action, model, models_in_use: usable } = explainData(closed, call('general-purpose', { model: 'opus' }))
  assert.deepEqual([action, model, usable], ['deny', null, []])
})

const models = (made: ReturnType<typeof setup>, marks = {}, asks = {}, newer: string[] = []) => modelsData(made, made.input.config, marks, NOW, asks, newer)
const states = (made: ReturnType<typeof setup>) => Object.fromEntries(models(made).models.map(m => [m.model, m.status]))

test('the models table says which model is routed around, and what a project asked for in vain', () => {
  const made = setup({ max_tier: 'opus' }, undefined, { project: { levels: { complex: { effort: 'low' } } } })
  const data = models(made, { haiku: { ranAs: 'claude-haiku-5-5', until: NOW + 1000, why: 'calls failed' }, sonnet: { ranAs: 'claude-sonnet-5-6' } },
    { zed: 'z', 'code-writer': 'level lookup is below standard', b: 'c' }, ['~/.claude/model-router.json'])
  assert.deepEqual(data.models.map(m => [m.status, m.last_ran_as]), [['routed_around', 'claude-haiku-5-5'], ['working', 'claude-sonnet-5-6'], ['not_used', null], ['above_cap', null]])
  const text = modelsText(made.input.options, data)
  assert.match(text, /^Cap: \*\*opus\*\*\. Strongest model in use: \*\*opus\*\*\.\n/)
  assert.match(text, /\| haiku \| claude-haiku-5-5 \| routed around until retried \(calls failed\) \|/)
  assert.match(text, /\| opus \| - \| not used yet \|/)
  assert.match(text, /models reset/)
  assert.match(text, /- level complex: effort low is below high\n- rule b: c\n- rule code-writer: level lookup is below standard\n- rule zed: z/)
  assert.match(text, /Written for a newer Model Router, .*~\/\.claude\/model-router\.json/)
  assert.doesNotMatch(modelsText(setup().input.options, models(setup())), /models reset|did not apply|newer Model Router|Left out|WORKFLOW/)
})

test('each model that is not in use says which limit or list keeps it out', () => {
  const project = { models: { titan: { strength: 9 } } }
  assert.deepEqual(states(setup({ min_tier: 'opus' }, undefined, { project })), { haiku: 'below_floor', sonnet: 'below_floor', opus: 'not_used', fable: 'not_used', titan: 'project_model_under_floor' })
  assert.deepEqual(states(setup({ max_tier: 'fable' }, undefined, { project })), { haiku: 'not_used', sonnet: 'not_used', opus: 'not_used', fable: 'not_used', titan: 'above_cap' })
  assert.equal(states(setup({ max_tier: 'opus' }, undefined, { project: { models: { pebble: { strength: 2 } } } })).pebble, 'project_model_under_cap')
  assert.deepEqual(states(setup({}, undefined, { settings: { user: { availableModels: ['opus', 'haiku'] } } })), { haiku: 'not_used', sonnet: 'not_permitted', opus: 'not_used', fable: 'not_permitted' })
  // Below the floor, but the only one the list leaves: it is what runs.
  assert.equal(states(setup({ min_tier: 'opus' }, undefined, { settings: { user: { availableModels: ['sonnet'] } } })).sonnet, 'not_used')
})

test('the strongest model in use is one the user vouches for, a project\'s own only where it is the only one', () => {
  const project = { models: { titan: { strength: 9 } } }
  assert.equal(models(setup({}, undefined, { project })).strongest_in_use, 'fable')
  assert.equal(models(setup({}, undefined, { project, settings: { user: { availableModels: ['titan'] } } })).strongest_in_use, 'titan')
  const none = setup({ max_tier: 'haiku' }, undefined, { settings: { policy: { availableModels: ['opus'] } } })
  assert.match(modelsText(none.input.options, models(none)), /^Cap: \*\*haiku\*\*\. Strongest model in use: \*\*none\*\*\./)
  assert.match(modelsText(setup().input.options, models(setup())), /^Cap: \*\*none\*\*\./)
})

test('the model a variable pins workflow agents to is named only where its name is plain', () => {
  const pinned = (value: string) => {
    const made = setup({}, undefined, { env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: value } })
    return [models(made).workflow_model, modelsText(made.input.options, models(made))] as const
  }
  assert.match(pinned('haiku')[1], /CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL pins every workflow agent whose script names no model to haiku, so/)
  assert.equal(pinned('x\ny')[0], 'not a plain name')
  assert.equal(models(setup()).workflow_model, null)
})

test('what an override file got wrong is listed', () => {
  const made = setup({}, undefined, { user: { levels: { lookup: { effort: 'fast' } } } })
  assert.match(modelsText(made.input.options, models(made)), /Left out of the override files, so the registry runs without them: .*levels\.lookup\.effort.*\./)
})
