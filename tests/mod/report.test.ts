// What the person reads: how the routing stands, the policy, a dry run and the models table.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { SLOWDOWN } from './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import type { Call } from '../../plugins/model-router/hooks/core/call.ts'
import type { Tally } from '../../plugins/model-router/hooks/core/report.ts'
import type { Running } from '../../plugins/model-router/hooks/core/session.ts'
import type { Raw } from '../../plugins/model-router/hooks/core/world.ts'

const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { explainData, explainText, modelsData, modelsText, stagesText, switchedText, ...report } = await import('../../plugins/model-router/hooks/core/report.ts')
const { definitionOf } = await import('../../plugins/model-router/hooks/core/agents.ts')

const NOW = 1_790_000_000_000
type More = { switched?: string; user?: object; project?: object; env?: Record<string, string>; settings?: Raw['settings'] }
const setup = (options: object = {}, model = 'claude-opus-5-6', { switched, user, project, env = {}, settings = {} }: More = {}) =>
  new Setup(worldOf({ files: { shipped, user, project }, options: { ...options }, env: new Map(Object.entries(env)), switched, marks: {}, now: NOW,
    settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...settings } }).from({ parent: model, nested: false, sessionModel: model }))
const call = (agent: string, toolInput: object = {}) => ({ agent, toolInput: { ...toolInput }, definition: definitionOf(agent, { source: 'built-in', description: '' }, []), kind: 'subagent' as const, sessionEffort: null, spawnerEffort: null,
  turnEffort: null, managed: new Set<string>(), policyUnread: false, projectPins: new Set<string>(), asked: [], last: null, unread: [] })
const statusText = (made: InstanceType<typeof Setup>, tally: Tally, running: Running | null, isSeen: boolean, place: Parameters<typeof switchedText>[1] = 'config'): string => report.statusText(made, call(''), tally, running, isSeen, place)
const policyText = (made: InstanceType<typeof Setup>, agents: Call[]): string => report.policyText(made, call(''), agents)

test('how the routing stands: the limits, what the session runs on, and the calls, with what was changed and tried again only where something was', () => {
  const limited = setup({ max_tier: 'opus', min_tier: 'sonnet' })
  const session = { model: 'sonnet', effort: 'medium', recommended: false }
  assert.equal(statusText(limited, { calls: 1, changed: 0, redos: 0 }, session, false),
    '**Routing is on**. Claude picks the model that fits each agent\'s work, no higher than **opus** and no lower than **sonnet**.\n\n'
    + 'This session runs on **sonnet** at medium effort, estimated until the next request, below the recommended setups (Opus or Fable at medium effort or higher, Sonnet at high or higher).\nSo far: 1 agent call went through the router in this conversation.\n\n'
    + '`/model-router off` turns it off until `/clear`. To turn it off for good, set `routing_mode` to `off` in /config. `/model-router help` lists the rest.')
  assert.ok(statusText(limited, { calls: 1, changed: 0, redos: 0 }, session, false, 'terminal').endsWith('To turn it off for good, run `claude` in a terminal and set `routing_mode` to `off` in /config there. `/model-router help` lists the rest.'))
  assert.match(statusText(limited, { calls: 3, changed: 2, redos: 1 }, null, true), /\n\nSo far: 3 agent calls went through the router in this conversation\. Changed or refused: 2\. Second tries: 1\.\n/)
  assert.match(statusText(limited, { calls: 3, changed: 2, redos: 2 }, null, true), /\. Second tries: 2\.\n/)
  const off = statusText(setup({}, undefined, { switched: 'off' }), { calls: 0, changed: 0, redos: 0 }, { model: 'opus', effort: null, recommended: true }, true)
  assert.match(off, /^\*\*Routing is off\*\* for this conversation\.\n\nThis session runs on \*\*opus\*\*\.\nSo far: no agent call went through the router in this conversation\.\n\n`\/model-router on` turns it on until `\/clear`\. `\/model-router help` lists the rest\.$/, 'the saved option is on already')
  for (const limit of ['max_tier', 'min_tier']) assert.match(statusText(setup({ [limit]: 'sonnet', routing_mode: 'off' }), { calls: 0, changed: 0, redos: 0 }, null, true), /^\*\*Routing is off\*\*\. Your limits don't hold until it is on again\.\n/)
  assert.match(statusText(setup({ max_tier: 'sonnet' }, undefined, { switched: 'off' }), { calls: 0, changed: 0, redos: 0 }, null, true), /^\*\*Routing is off\*\* for this conversation\. Your limits don't hold until it is on again\.\n/)
})

test('how the routing stands says which limit holds where the two cross', () => {
  const says = (options: object): string => statusText(setup({ max_tier: 'haiku', min_tier: 'opus', ...options }), { calls: 0, changed: 0, redos: 0 }, null, true).split('\n')[0]!
  assert.match(says({}), /, no higher than \*\*haiku\*\*\. min_tier \(opus\) is stronger than max_tier \(haiku\), so only max_tier holds\. Change one of the two in /)
  assert.doesNotMatch(says({ min_tier: 'haiku' }) + says({ routing_mode: 'off' }), /only max_tier/)
})

test('how the routing stands names the variable that picks the models in Claude\'s place', () => {
  const says = (env: Record<string, string>, options = {}): string =>
    statusText(setup(options, undefined, { env }), { calls: 0, changed: 0, redos: 0 }, null, true).split('\n')[0]!
  const [model, force] = [{ CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet' }, { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }]
  assert.equal(says(model, { max_tier: 'opus' }), '**Routing is on**. An agent that no model is named for runs on **sonnet**, by CLAUDE_CODE_SUBAGENT_MODEL, no higher than **opus**.')
  assert.equal(says({ ...model, ...force }), '**Routing is on**. Every agent runs on **sonnet**, since CLAUDE_CODE_SUBAGENT_MODEL_FORCE is set.')
  assert.equal(says(force), "**Routing is on**. Every agent runs on its conversation's own model, since CLAUDE_CODE_SUBAGENT_MODEL_FORCE is set.")
  assert.equal(says({ CLAUDE_CODE_SUBAGENT_MODEL: 'Inherit' }), "**Routing is on**. Claude picks the model that fits each agent's work.")
  assert.match(says({ CLAUDE_CODE_SUBAGENT_MODEL: 'x | y' }), /runs on \*\*not a plain name\*\*, by /)
  assert.equal(says({ CLAUDE_CODE_SUBAGENT_MODEL: 'opus' }, { max_tier: 'sonnet' }),
    '**Routing is on**. An agent that no model is named for runs on **sonnet**, where CLAUDE_CODE_SUBAGENT_MODEL names `opus`, no higher than **sonnet**.')
})

test('an agent that goes by `opusplan` runs on Sonnet and is said to, but where min_tier asks for more', () => {
  const [name, tally] = ['CLAUDE_CODE_SUBAGENT_MODEL', { calls: 0, changed: 0, redos: 0 }]
  const says = (options: object, { isAliasOnly = false, env = {}, file = 'opusplan', user }: { isAliasOnly?: boolean; env?: Record<string, string>; file?: string | null; user?: object } = {}) => {
    const made = new Setup({ ...setup(options, undefined, { env, user }).input, isAliasOnly })
    const { model, reason } = explainData(made, { ...call('mine'), definition: { source: 'user', name: 'mine', model: file } })
    assert.equal(/nobody chose its effort/.test(reason), model === 'opus', 'the most it takes over is for the session\'s own model')
    return [model, /writes (\w+) on the call/.exec(reason)?.[1] ?? null]
  }
  const [set, forced] = [{ env: { [name]: 'opusplan' }, file: null }, { env: { [name]: 'opusplan', [`${name}_FORCE`]: '1' } }]
  for (const isAliasOnly of [false, true]) {
    assert.deepEqual([says({}, { isAliasOnly }), says({}, { isAliasOnly, ...set }), says({ max_tier: 'sonnet' }, { isAliasOnly, ...forced }), says({}, { isAliasOnly, user: { agents: { mine: { route: false } } } })], Array(4).fill(['sonnet', null]))
    for (const options of [{ max_tier: 'opus' }, { max_tier: 'sonnet' }, { min_tier: 'sonnet' }]) for (const how of [{}, set]) assert.deepEqual(says(options, { isAliasOnly, ...how }), ['sonnet', 'sonnet'])
    assert.deepEqual([says({ min_tier: 'opus' }, { isAliasOnly }), says({ min_tier: 'opus' }, { isAliasOnly, ...forced })], [['opus', null], [null, null]], 'forced, it starts none')
  }
  assert.match(statusText(setup({}, undefined, set), tally, null, true), /An agent that no model is named for runs on \*\*sonnet\*\*, where CLAUDE_CODE_SUBAGENT_MODEL names `opusplan`\./)
  assert.match(statusText(setup({ min_tier: 'opus' }, undefined, set), tally, null, true), /runs on \*\*opus\*\*, where CLAUDE_CODE_SUBAGENT_MODEL names `opusplan`, no lower than \*\*opus\*\*\./)
  assert.match(statusText(setup({}, undefined, forced), tally, null, true), /Every agent runs on \*\*sonnet\*\*, since/)
  assert.match(policyText(setup({}, undefined, set), [call('mine')]), /\| mine \| sonnet \| left to Claude Code \|/)
  assert.match(stagesText(setup({}, undefined, { env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'fable', [name]: 'opusplan' }, settings: { policy: { deniedModels: ['fable'] } } }), call(''))!, /so every workflow agent runs on sonnet,/)
})

test('where the forced model is outside the limits, how the routing stands and the policy say that no agent can start, and why', () => {
  const [force, outside] = [{ CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }, 'A way out is to unset CLAUDE_CODE_SUBAGENT_MODEL_FORCE']
  for (const [options, env, runs] of [[{ max_tier: 'sonnet' }, { ...force, CLAUDE_CODE_SUBAGENT_MODEL: 'opus' }, 'opus, above the max_tier you set (sonnet)'],
    [{ min_tier: 'sonnet' }, { ...force, CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' }, 'haiku, below the min_tier you set (sonnet)'],
    [{ max_tier: 'sonnet' }, force, 'opus, above the max_tier you set (sonnet)']] as const) {
    const [made, why] = [setup(options, undefined, { env }), `no agent can start: CLAUDE_CODE_SUBAGENT_MODEL_FORCE runs every subagent on ${runs}. ${outside}`]
    const [status, policy] = [statusText(made, { calls: 0, changed: 0, redos: 0 }, null, true), policyText(made, [call('general-purpose')])]
    assert.ok(status.startsWith(`**Routing is on**. N${why.slice(1)}`), status)
    assert.ok(policy.includes(`\n\nCLAUDE_CODE_SUBAGENT_MODEL_FORCE is set, and ${why}`), policy)
    for (const text of [status, policy]) assert.doesNotMatch(text, /very agent runs on|no higher than|no lower than|the user\b|\btheir\b|this agent/)
  }
  // One that managed settings set stays, whatever the limits are.
  const kept = report.statusText(setup({ max_tier: 'sonnet' }, undefined, { env: { ...force, CLAUDE_CODE_SUBAGENT_MODEL: 'opus' } }),
    { ...call(''), managed: new Set(['CLAUDE_CODE_SUBAGENT_MODEL_FORCE', 'CLAUDE_CODE_SUBAGENT_MODEL']) }, { calls: 0, changed: 0, redos: 0 }, null, true, 'config')
  assert.match(kept, /^\*\*Routing is on\*\*\. Every agent runs on \*\*opus\*\*, since CLAUDE_CODE_SUBAGENT_MODEL_FORCE is set\.\n/)
})

test('how the routing stands says that no agent can start where a project\'s settings can\'t be read under a limit, or the lists leave no model inside it', () => {
  const says = (options: object, call_: object, more: More = {}): string => report.statusText(setup(options, undefined, more), { ...call(''), ...call_ }, { calls: 0, changed: 0, redos: 0 }, null, true, 'config').split('\n')[0]!
  const [unread, picks] = [{ unread: ['.claude/settings.json (too much in it)'] }, "**Routing is on**. Claude picks the model that fits each agent's work"]
  assert.match(says({ max_tier: 'sonnet' }, unread), /^\*\*Routing is on\*\*\. No agent can start: this folder's \.claude\/settings\.json \(too much in it\) can't be read, so .* you set\. A way out is to look at the file\.$/)
  assert.match(says({ max_tier: 'sonnet' }, {}, { settings: { policy: { availableModels: ['opus'] } } }), /^\*\*Routing is on\*\*\. No agent can start: max_tier is sonnet, and availableModels (?!.*this agent)/)
  assert.equal(says({}, unread), `${picks}.`, 'with no limit every call goes out')
  const closed: More = { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' }, settings: { policy: { availableModels: ['opus'] } }, user: { agents: { mine: { route: false } } } }
  assert.match(says({ max_tier: 'sonnet' }, {}, closed), /^\*\*Routing is on\*\*\. An agent that no model is named for can't start: max_tier is sonnet, and availableModels [^*`]*$/, 'the reason that the refusal gives, and not the variable, which is inside')
  assert.equal(says({ max_tier: 'sonnet' }, unread, { user: { agents: { mine: { route: false } } } }), `${picks}, no higher than **sonnet**.`, 'an agent that a rule leaves alone still starts')
})

test('a managed list of a thousand IDs keeps nobody waiting for the status', () => {
  const allow = Array.from({ length: 1000 }, (_, i) => (i % 2 ? `claude-opus-${i + 10}-1` : `other-${i}`))
  const made = setup({ max_tier: 'sonnet' }, undefined, { settings: { policy: { availableModels: allow } } })
  const start = process.cpuUsage()
  assert.match(report.statusText(made, call(''), { calls: 0, changed: 0, redos: 0 }, null, true, 'config'), /No agent can start: max_tier is sonnet/)
  const took = process.cpuUsage(start).user / 1000
  assert.ok(took < 500 * SLOWDOWN, `${took.toFixed(0)} ms`)
})

test('a switch says whether it lasts', () => {
  assert.equal(switchedText(setup({}, undefined, { switched: 'off' }).input.options, 'config'), 'Routing is off for this conversation, until `/clear`. To keep it off, set `routing_mode` to `off` in /config.')
  for (const limit of ['max_tier', 'min_tier']) assert.equal(switchedText(setup({ [limit]: 'sonnet' }, undefined, { switched: 'off' }).input.options, 'config'), "Routing is off for this conversation, until `/clear`. Your limits don't hold until it is on again. To keep it off, set `routing_mode` to `off` in /config.")
  assert.equal(switchedText(setup({ max_tier: 'sonnet' }, undefined, { switched: 'auto' }).input.options, 'config'), 'Routing is on, as the option `routing_mode` says.')
  assert.equal(switchedText(setup({ max_tier: 'sonnet', routing_mode: 'off' }).input.options, 'config'), "Routing is off, as the option `routing_mode` says. Your limits don't hold until it is on again.")
  assert.equal(switchedText(setup({}, undefined, { switched: 'off' }).input.options, 'terminal'), 'Routing is off for this conversation, until `/clear`. To keep it off, run `claude` in a terminal and set `routing_mode` to `off` in /config there.')
})

test('the policy says what a call to an agent runs on, what each level lifts one to, what Claude reads and what is not in use', () => {
  const text = policyText(setup({ max_tier: 'opus' }), [call('general-purpose'), call('Explore'), call('odd | name')])
  assert.match(text, /^Routing: \*\*auto\*\*\. Strongest model allowed \(`max_tier`\): \*\*opus\*\*\. Models in use: haiku, sonnet and opus \(not in use: fable\)\./)
  assert.match(text, /\| lookup \| haiku \| medium \|\n\| standard \| sonnet \| medium \|\n\| complex \| opus \| high \|/)
  assert.match(text, /\| general-purpose \| opus \| left to Claude Code \|\n\| Explore \| haiku \| left to Claude Code \|\n\| not a plain name \|/)
  assert.match(text, /\nWhat Claude reads as it chooses a model:\n\nIf the user, CLAUDE\.md, a skill or the agent's file names a model, use it\./)
  assert.match(policyText(setup(), []), /Strongest model allowed \(`max_tier`\): \*\*any\*\*\. Models in use: haiku, sonnet, opus and fable\./)
  assert.match(policyText(setup({ max_tier: 'sonnet', min_tier: 'opus' }), []), /Strongest model allowed \(`max_tier`\): \*\*sonnet\*\*\. The weakest one allowed \(`min_tier`\), \*\*opus\*\*, is ignored, because it is stronger than that\./)
  assert.match(policyText(setup({ min_tier: 'opus' }), []), /Strongest model allowed \(`max_tier`\): \*\*any\*\*\. Weakest model allowed \(`min_tier`\): \*\*opus\*\*\. Models in use: opus and fable \(not in use: haiku and sonnet\)\./)
})

test('with routing off no answer states a limit, a rule or an order as one that holds', () => {
  const off = setup({ max_tier: 'opus', min_tier: 'sonnet' }, 'claude-fable-5-2', { switched: 'off', user: { agents: { 'general-purpose': { model: 'haiku' } } } })
  const says = "An agent runs on the model its call names, else on its file's, else on CLAUDE_CODE_SUBAGENT_MODEL, else on its conversation's own."
  const table = '| A call that names no model, to | Runs on | Effort |\n| :- | :- | :- |\n| general-purpose | fable | left to Claude Code |'
  assert.equal(policyText(off, [call('general-purpose')]), `Routing: **off**. Every call is left as it is, and no limit or rule of Model Router holds until it is on again.\n\n${says}\n\n${table}`)
  const forced = setup({ routing_mode: 'off' }, undefined, { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } })
  assert.match(policyText(forced, []), /^Routing: \*\*off\*\*\. .*\n\nCLAUDE_CODE_SUBAGENT_MODEL_FORCE is set, so every agent runs on haiku/)
  // What Claude Code runs all the same: a forced model, and not one that the lists close.
  const runsOn = (made: InstanceType<typeof Setup>, model: string): string => /runs on \*\*(\w+)\*\*/.exec(explainText(made, call('general-purpose', { model })))![1]!
  assert.match(policyText(forced, [call('Explore')]), /\| Explore \| haiku \|/)
  const closes = (settings: object, model = 'claude-opus-5-6') => setup({ routing_mode: 'off' }, model, { settings })
  assert.deepEqual([runsOn(forced, 'opus'), runsOn(closes({ user: { availableModels: ['haiku', 'sonnet'] } }, 'claude-sonnet-5-6'), 'opus'), runsOn(closes({ policy: { deniedModels: ['fable'] } }), 'fable'), runsOn(closes({}), 'fable')], ['haiku', 'sonnet', 'opus', 'fable'])
  assert.equal(explainText(off, call('general-purpose', { model: 'fable' })),
    "`general-purpose` runs on **fable**, at the effort Claude Code sets. The router leaves the call as it is.\nWhy: routing is off.\nYour limits don't hold until it is on again.")
  assert.match(explainText(setup({ routing_mode: 'off' }), call('general-purpose')), /\nWhy: routing is off\.$/)
  assert.match(modelsText(off.input.options, models(off)), /^Routing is off, so every call is left as it is\. This is what holds once it is on again:\n\nStrongest model allowed \(`max_tier`\): \*\*opus\*\*\./)
})

test('the policy names the conversation\'s model only for an agent that runs on it', () => {
  const runsOn = (made: InstanceType<typeof Setup>, one: Call): string => new RegExp(`\\| ${one.agent} \\| ([^|]*) \\|`).exec(policyText(made, [one]))![1]!
  const [gateway, theirs, asIs] = ['my-deployment', "its conversation's model", 'left to Claude Code']
  assert.equal(runsOn(setup({}, gateway), call('general-purpose')), theirs)
  // Under Fable, Explore runs on Opus or on Fable, by how the person connects.
  assert.equal(runsOn(setup({ routing_mode: 'off' }, 'claude-fable-5-2'), call('Explore')), asIs)
  const named = { ...call('mine'), definition: { source: 'user', model: 'team/large' } }
  assert.equal(runsOn(setup(), named), asIs)
  assert.equal(runsOn(setup({}, gateway), named), asIs)
  assert.equal(runsOn(setup({}, undefined, { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'team/large' } }), call('general-purpose')), asIs)
  assert.equal(runsOn(setup({}, gateway), { ...call('mine'), definition: { source: 'user', modelUnread: true } }), asIs, 'its file may name any model')
})

test('explain and the policy name the model that a setting runs an alias on, also where the router writes that alias', () => {
  const pinned = setup({}, undefined, { env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-sonnet-5-6' } })
  assert.equal(explainText(pinned, call('Explore')).split('\nModels in use')[0], '`Explore` runs on **sonnet**, at the effort Claude Code sets. The router changes the call.\n'
    + 'Why: Explore only finds, so it runs on haiku; the call goes out as haiku, which ANTHROPIC_DEFAULT_HAIKU_MODEL runs on sonnet.')
  assert.match(explainText(pinned, call('general-purpose', { model: 'haiku' })), /runs on \*\*sonnet\*\*/)
  assert.match(policyText(pinned, [call('Explore')]), /\| Explore \| sonnet \|/)
  // Both of the policy's tables, for a rule's level too.
  const [opus, user] = [{ ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-sonnet-5-6' }, { agents: { mine: { level: 'complex' } } }]
  const text = policyText(setup({}, 'claude-haiku-5-5', { env: opus, user }), [call('mine')])
  assert.match(text, /\| mine \| sonnet \| high \|/)
  assert.match(text, /\| complex \| sonnet \| high \|/)
  assert.match(policyText(setup({}, 'claude-haiku-5-5', { user }), [call('mine')]), /\| complex \| opus \| high \|/)
  assert.match(explainText(setup(), call('Explore')), /runs on \*\*haiku\*\*[^;]*so it runs on haiku\.\n/)
})

test('where modelOverrides moves one version alone, explain and the policy keep to the family of the alias and say so', () => {
  const at = (modelOverrides: Record<string, string>, model?: string) => setup({}, model, { settings: { user: { modelOverrides } } })
  const old = at({ 'claude-haiku-4-5-20251001': 'claude-sonnet-5-6' })
  assert.match(explainText(old, call('Explore')), /runs on \*\*haiku\*\*[^]*\nWhy: Explore only finds, so it runs on haiku; the call goes out as haiku, and modelOverrides runs one version of haiku on sonnet\.\n/)
  const text = policyText(old, [call('Explore')])
  assert.match(text, /\| Explore \| haiku \|/)
  assert.match(text, /\| lookup \| haiku \|/)
  // The conversation's own version tells which one the alias runs.
  const told = at({ 'claude-opus-5-6': 'claude-sonnet-5-6' })
  assert.match(policyText(told, []), /\| complex \| sonnet \|/)
  assert.match(policyText(at({ 'claude-opus-5-5': 'claude-sonnet-5-6' }), []), /\| complex \| opus \|/)
})

test('explain says that the router changes a call whose own model the lists close, and what it sends', () => {
  const lists = { settings: { user: { availableModels: ['opus', 'claude-sonnet-5-6', 'haiku'] } } }
  const mine = (model: string) => ({ ...call('mine'), definition: { source: 'user', model } })
  assert.match(explainText(setup({}, undefined, lists), mine('claude-sonnet-4-5')), /`mine` runs on \*\*sonnet\*\*.* The router changes the call\.\nWhy: the agent names its own model; availableModels or deniedModels closes claude-sonnet-4-5 here, so the router sends sonnet\.\n/)
  assert.match(explainText(setup({}, undefined, lists), mine('claude-sonnet-5-6')), /The router leaves the call as it is\./)
  assert.match(explainText(setup({}, undefined, lists), call('general-purpose', { model: 'claude-sonnet-4-5' })), /The router changes the call\.\nWhy: the call names a model; availableModels or deniedModels closes claude-sonnet-4-5 here, so the router sends sonnet\.\n/)
  assert.match(explainText(setup(), mine('claude-sonnet-4-5')), /The router leaves the call as it is\./)
  assert.match(explainText(setup({}, 'claude-sonnet-5-6', lists), mine('claude-sonnet-4-5')), /runs on \*\*sonnet\*\*.* The router leaves the call as it is\./, 'as on its conversation\'s model')
  const variable = { ...lists, env: { CLAUDE_CODE_SUBAGENT_MODEL: 'claude-sonnet-5-6' } }
  assert.match(explainText(setup({}, undefined, variable), mine('claude-sonnet-4-5')), /runs on \*\*sonnet\*\*.* The router leaves the call as it is\./, 'as on the variable\'s model')
  // The variable's own version can be closed, and an alias by the version that modelOverrides runs it on.
  const old = { ...lists, env: { CLAUDE_CODE_SUBAGENT_MODEL: 'claude-sonnet-4-5' } }
  assert.match(explainText(setup({}, undefined, old), call('general-purpose')), /runs on \*\*sonnet\*\*.* The router changes the call\.\nWhy: .*; availableModels or deniedModels closes claude-sonnet-4-5 here, so the router sends sonnet\.\n/)
  assert.doesNotMatch(explainText(setup({}, 'claude-sonnet-5-6', old), call('general-purpose')), /changes the call|closes/, 'as on its conversation\'s model')
  assert.match(explainText(setup({}, undefined, { env: old.env }), call('general-purpose')), /The router leaves the call as it is\./, 'no lists')
  const moved = { settings: { user: { availableModels: ['opus', 'sonnet'], modelOverrides: { 'claude-haiku-4-5-20251001': 'claude-sonnet-5-6' } } } }
  assert.match(explainText(setup({}, undefined, moved), call('general-purpose', { model: 'haiku' })), /runs on \*\*sonnet\*\*.* The router changes the call\.\nWhy: .*; availableModels or deniedModels closes haiku here, so the router sends sonnet\.\n/)
})

test('explain says where the router sends a listed ID in place of an alias that the lists don\'t open', () => {
  const lists = (...availableModels: string[]) => setup({}, 'us.anthropic.claude-opus-5-6', { env: { CLAUDE_CODE_USE_BEDROCK: '1', AWS_REGION: 'us-east-1' }, settings: { user: { availableModels } } })
  const named = call('general-purpose', { model: 'sonnet' })
  const sent = lists('opus', 'claude-sonnet-5-6', 'haiku')
  assert.equal(explainText(sent, named).split('\nModels in use')[0], "`general-purpose` runs on **sonnet**, at the effort Claude Code sets. The router changes the call.\n"
    + "Why: the call names a model; availableModels names sonnet in a form that doesn't open it here, so the router sends claude-sonnet-5-6.")
  assert.deepEqual([explainData(sent, named).action, explainData(lists('opus', 'sonnet', 'haiku'), named).action], ['rewrite', 'keep'])
  // One that no form of the list is sure to open may run on the conversation's Opus after all.
  for (const entry of ['eu.anthropic.claude-sonnet-5-6', 'claude-sonnet-5']) {
    const lost = lists('opus', entry, 'haiku')
    assert.equal(explainText(lost, named).split('\nModels in use')[0], "`general-purpose` runs on a model nothing here can tell, at the effort Claude Code sets. The router leaves the call as it is.\n"
      + "Why: the call names a model; availableModels or deniedModels may close the version that sonnet runs here, and Claude Code then runs the agent on its conversation's model.", entry)
    assert.match(modelsText(lost.input.options, models(lost)), /\| sonnet \| [^|]* \| open, but availableModels or deniedModels may close the version it runs here \|/, entry)
    assert.match(explainText(lost, call('general-purpose', { model: 'opus' })), /runs on \*\*opus\*\*/, "the session's own")
  }
  // The version that the person's own variable names can be closed too, where the lists let in every other.
  const pinned = setup({}, 'us.anthropic.claude-opus-5-6', { env: { CLAUDE_CODE_USE_BEDROCK: '1', AWS_REGION: 'us-east-1', ANTHROPIC_DEFAULT_SONNET_MODEL: 'us.anthropic.claude-sonnet-5-5' }, settings: { policy: { deniedModels: ['claude-sonnet-5-5'] } } })
  assert.match(modelsText(pinned.input.options, models(pinned)), /\| sonnet \| [^|]* \| open, but availableModels or deniedModels may close the version it runs here \|/)
})

test('the policy says what a limit, a lock or a forced model leaves of a level', () => {
  assert.match(policyText(setup({}, undefined, { settings: { user: { maxEffortLevel: 'medium' } } }), []), /\| complex \| opus \| medium \(effort held to medium by maxEffortLevel\) \|/)
  assert.match(policyText(setup({}, undefined, { settings: { policy: { lockedEffortLevel: 'high' } } }), []), /\| lookup \| haiku \| high \(effort set to high by lockedEffortLevel\) \|/)
  assert.match(policyText(setup({ max_tier: 'sonnet' }), []), /\| complex \| sonnet \| high \|/)
  assert.match(policyText(setup({}, undefined, { settings: { policy: { deniedModels: ['sonnet'] } } }), []), /\| standard \| opus \| medium \|/, "the conversation's own stands in, as for a call")
  // The cap is the one for the version a subagent runs: here the conversation's own older Opus.
  const older = { settings: { user: { modelSettings: { 'claude-opus-4-8': { maxEffortLevel: 'low' } } } } }
  assert.match(policyText(setup({}, 'claude-opus-4-8', older), []), /\| complex \| opus \| low \(/)
  const closed = policyText(setup({ max_tier: 'haiku' }, undefined, { settings: { policy: { availableModels: ['opus'] } } }), [call('general-purpose', {})])
  assert.match(closed, /Models in use: none \(not in use: haiku, sonnet, opus and fable\)/)
  assert.match(closed, /\| lookup \| nothing here \| medium \|/)
  assert.match(closed, /\| general-purpose \| refused \| - \|/)
  const forced = policyText(setup({}, undefined, { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', CLAUDE_CODE_EFFORT_LEVEL: 'low' } }), [call('general-purpose')])
  assert.match(forced, /\| general-purpose \| haiku \| left to Claude Code \|$/)
  assert.doesNotMatch(forced, /What Claude reads|An agent runs on the model its call names|A rule's level/, 'it has nothing to choose, and no level lifts a call')
  assert.match(forced, /\n\nCLAUDE_CODE_SUBAGENT_MODEL_FORCE is set, so every agent runs on haiku, whatever .*\n\nCLAUDE_CODE_EFFORT_LEVEL is low, and it stands over every effort .*\n\n\| A call/)
  assert.match(policyText(setup({}, undefined, { env: { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }), []), /so every agent runs on its conversation's own model, whatever/)
  const plain = policyText(setup({}, undefined, { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku', CLAUDE_CODE_EFFORT_LEVEL: 'odd' } }), [])
  assert.match(plain, /\nAn agent runs on the model its call names, inside the limits\./)
  assert.doesNotMatch(plain, /_FORCE|_EFFORT_LEVEL/)
  assert.doesNotMatch(policyText(setup({}, undefined, { env: { CLAUDE_CODE_EFFORT_LEVEL: 'low' }, settings: { policy: { lockedEffortLevel: 'high' } } }), []), /_EFFORT_LEVEL/)
})

test('the policy shows where the user\'s own setting for unnamed calls runs them', () => {
  const text = policyText(setup({}, undefined, { user: { unnamed: { needs: 2, effort: 'high' } } }), [call('general-purpose')])
  assert.match(text, /\| general-purpose \| sonnet \| high \|/)
  assert.match(text, /else on CLAUDE_CODE_SUBAGENT_MODEL, else on sonnet at high effort, which your model-router\.json gives where the conversation's own is stronger, else on its conversation's own\./)
  // A standard level the person moved stands in for that setting, and it can leave the effort open.
  assert.match(policyText(setup({}, undefined, { user: { levels: { standard: { needs: 1, effort: null } } } }), []), /, else on haiku, which your model-router\.json gives where /)
  assert.match(text, /\nFor a design [^\n]*, name your own model, /)
})

test('a dry run says what a call would run on and why', () => {
  const text = explainText(setup({ max_tier: 'sonnet' }), call('general-purpose', { model: 'opus', effort: 'high' }))
  assert.match(text, /^`general-purpose` runs on \*\*sonnet\*\*, at the effort the call names\. The router changes the call\.\nWhy: .+[^.]\.\nModels in use: haiku, sonnet\.$/)
  assert.match(explainText(setup(), call('general-purpose', { model: 'haiku', effort: 'high' })), /^`general-purpose` runs on \*\*haiku\*\*, at the effort the call names\. The router leaves the call as it is\.\n/)
  assert.match(explainText(setup({}, undefined, { user: { agents: { 'general-purpose': { level: 'complex' } } } }), call('general-purpose', { model: 'haiku' })), /^`general-purpose` runs on \*\*opus\*\*, at \*\*high\*\* effort\. The router changes the call\.\n/)
  assert.match(explainText(setup(), { ...call('general-purpose', {}), sessionEffort: 'medium' }), /^`general-purpose` runs on \*\*opus\*\*, at the effort Claude Code sets\. The router leaves the call as it is\.\nWhy: [^;]*\.\n/)
  const closed = { settings: { policy: { availableModels: ['opus'] } } }
  assert.match(explainText(setup({ max_tier: 'haiku' }, undefined, closed), call('general-purpose')), /^The router refuses this call of `general-purpose`, so the agent doesn't start\.\nWhy: .+\nModels in use: none: availableModels and deniedModels leave no model open\.$/)
  const moved = { settings: { project: { modelOverrides: { 'claude-haiku-5-5': 'team-small', 'claude-sonnet-5-6': 'claude-opus-5-6' } } } }
  assert.match(explainText(setup({ max_tier: 'sonnet' }, undefined, moved), call('general-purpose')), /\nModels in use: none is sure to run inside the limits\.$/)
  assert.match(explainText(setup({}, 'my-deployment', { settings: { policy: { deniedModels: ['haiku', 'sonnet', 'opus', 'fable'] } } }), call('fork')), /^`fork` runs on a model nothing here can tell, at the effort Claude Code sets\. The router leaves the call as it is\./)
})

test('a dry run gives its reason in words for the person who asked, with the names their options have', () => {
  const why = (options: object, input: object, more: More = {}, agent: Partial<Call> = {}) => /\nWhy: (.*)\n/.exec(explainText(setup(options, undefined, more), { ...call('general-purpose', input), ...agent }))![1]!
  const force = { env: { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', CLAUDE_CODE_SUBAGENT_MODEL: 'opus' } }
  assert.match(why({ max_tier: 'sonnet' }, {}, force), /^CLAUDE_CODE_SUBAGENT_MODEL_FORCE runs every subagent on opus, above the max_tier you set \(sonnet\), so this agent can't start\. A way out is to unset .* or your environment, /)
  assert.match(why({ min_tier: 'opus' }, { model: 'haiku' }), /^the call names a model; raised to the min_tier you set \(opus\)[;.]/)
  assert.match(why({ max_tier: 'sonnet' }, { model: 'fable' }), /; fable is above the max_tier you set \(sonnet\), so it runs on sonnet, the strongest usable model under it\.$/)
  const pin = { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'claude-haiku-5-5' } }
  for (const [options, input, more] of [[{ min_tier: 'opus' }, {}, pin], [{ min_tier: 'sonnet' }, { model: 'haiku' }, { settings: { user: { availableModels: ['opus', 'haiku'] } } }], [{ max_tier: 'sonnet' }, {}, force], [{ min_tier: 'fable' }, { model: 'haiku' }, {}]] as [object, object, More][]) {
    assert.doesNotMatch(why(options, input, more), /the user\b|the floor|the bound|Model Router: |Ask the/, JSON.stringify([options, input, more]))
  }
  const open = explainText(setup({ min_tier: 'opus' }, 'claude-sonnet-5-6', { settings: { user: { availableModels: ['sonnet', 'fable'] } } }), call('general-purpose'))
  assert.match(open, /so general-purpose can't start \(open inside min_tier: fable\)\. A way out is to name a model that is open inside min_tier, or to open one in availableModels or deniedModels, or to change min_tier in /)
  assert.doesNotMatch(open, /the user\b|Call it again/)
  // Claude and a program read it as it was written.
  assert.match(explainData(setup({ min_tier: 'opus' }), call('general-purpose', { model: 'haiku' })).reason, /; raised to the floor the user set \(opus\), inside the bound, opus[;.]/)
})

test('a dry run says what a cap, a managed level or a variable makes of the effort the call names', () => {
  const says = (more: More, input: object = { model: 'opus', effort: 'max' }) => /, (at [^.]+)\. The router /.exec(explainText(setup({}, undefined, more), call('general-purpose', input)))?.[1]
  assert.equal(says({}), 'at the effort the call names')
  assert.equal(says({ settings: { user: { maxEffortLevel: 'medium' } } }), "at **medium** effort, with the call's effort held to medium by maxEffortLevel")
  assert.equal(says({ settings: { user: { maxEffortLevel: 'medium' } } }, { effort: 'low' }), 'at the effort the call names')
  assert.equal(says({ settings: { policy: { lockedEffortLevel: 'low' } } }), "at **low** effort, with the call's effort set to low by lockedEffortLevel")
  for (const CLAUDE_CODE_EFFORT_LEVEL of ['low', 'auto']) assert.equal(says({ env: { CLAUDE_CODE_EFFORT_LEVEL } }), 'at the effort Claude Code sets')
  assert.equal(says({ env: { CLAUDE_CODE_SUBAGENT_EFFORT: 'low' } }), 'at the effort the call names', 'a call comes before that one')
  // The file's effort isn't the one that runs where the call names another.
  const mine = { ...call('mine', { effort: 'low' }), definition: { source: 'user', name: 'mine', model: 'opus', effort: 'high' } }
  assert.match(explainText(setup(), mine), /, at the effort the call names\./)
})

test('an effort held to agent_effort is said in the policy and in a dry run, but not where a managed level or the variable sets each one', () => {
  const held = (options: object = {}, more: More = {}, isAliasOnly = false) => {
    const { input } = setup(options, undefined, more)
    return /by model-router\.json(.*?)\.\n/.exec(policyText(new Setup({ ...input, isAliasOnly }), []))?.[1]
  }
  assert.equal(held(), ', and where nobody chose one, an agent runs at high at most, as agent_effort says')
  assert.equal(held({ agent_effort: 'medium' }), ', and where nobody chose one, an agent runs at medium at most, or high on fable, as agent_effort says')
  assert.equal(held({}, {}, true), ', and where nobody chose one, an agent that the main conversation starts on its own model runs at high at most, as agent_effort says', 'settings hooks hold no other')
  const force = { env: { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', CLAUDE_CODE_SUBAGENT_MODEL: 'opus' } }
  assert.equal(held({}, force), held(), 'also where one model is forced for all')
  const ownId = { env: { ...force.env, CLAUDE_CODE_SUBAGENT_MODEL: 'claude-opus-5-6' } }
  assert.deepEqual([held({}, force, true), held({}, ownId, true)], ['', held({}, {}, true)], 'the hooks hold it where that surely is the session\'s own version')
  assert.doesNotMatch(policyText(setup({}, undefined, { ...force, switched: 'off' }), []), /sets an effort/)
  assert.deepEqual([held({ agent_effort: 'session' }), held({}, { settings: { policy: { lockedEffortLevel: 'xhigh' } } }), held({}, { env: { CLAUDE_CODE_EFFORT_LEVEL: 'max' } })], ['', '', ''])
  const [made, taken] = [setup(), { ...call('general-purpose'), sessionEffort: 'max', isUnchosen: true }]
  assert.match(explainText(made, taken), /^`general-purpose` runs on \*\*opus\*\*, at \*\*high\*\* effort\. The router changes the call\.\nWhy: .*nobody chose its effort, so it runs at high, the most that agent_effort allows, and not at the session's max\.\n/)
  assert.deepEqual([explainData(made, taken).action, explainData(made, taken).effort], ['rewrite', 'high'])
  assert.deepEqual([explainData(setup({ agent_effort: 'session' }), taken).action, explainData(made, { ...taken, isUnchosen: false }).action], ['keep', 'keep'])
  // Where nothing tells yet whether it is held, that is said, and only there.
  const may = (more: object = {}, options: object = {}, rest: More = {}) => /; where nobody chose its effort, it runs at (\S+) at most, as agent_effort says\.\n/.exec(explainText(setup(options, undefined, rest), { ...taken, ...more }))?.[1]
  const file = (more: object) => ({ definition: { source: 'user', name: 'mine', ...more } })
  const saved = (level: string, model = 'sonnet') => ({ settings: { user: { modelSettings: { [model]: { effortLevel: level } } } } })
  assert.deepEqual([may({ sessionEffort: null }), may({ sessionEffort: null }, { agent_effort: 'medium' }), may({ sessionEffort: 'medium' })], ['high', 'medium', undefined], 'before the first request nothing tells the session\'s')
  assert.deepEqual([may(file({ source: 'project', unread: true, isLost: true })), may(file({ source: 'project', unread: true, isLost: true }), { agent_effort: 'session' }), may(file({ model: 'opus', unread: true })), may(file({ effort: 'low' }))], ['high', undefined, undefined, undefined], 'one with a file nobody can read keeps its effort')
  assert.deepEqual([may({ toolInput: { model: 'claude-opus-5-5' } }), may({ toolInput: { model: 'claude-opus-5-5' } }, {}, saved('xhigh', 'claude-opus-5-5')), may({ toolInput: { model: 'sonnet' } }), may({ toolInput: { model: 'sonnet' } }, {}, saved('high')), may({ toolInput: { model: 'sonnet' } }, {}, saved('xhigh'))], [undefined, 'high', undefined, undefined, 'high'], 'another version or model, by what is saved for it')
  assert.deepEqual([may({ sessionEffort: null, toolInput: { effort: 'max' } }), may({ sessionEffort: null, turnEffort: 'max' }), may({ sessionEffort: null }, { routing_mode: 'off' }), may({ sessionEffort: null }, {}, { settings: { user: { maxEffortLevel: 'medium' } } })], [undefined, undefined, undefined, undefined])
  assert.doesNotMatch(explainText(made, { ...taken, sessionEffort: null }), /The router/)
  assert.match(explainText(setup({}, 'my-own-model'), { ...taken, sessionEffort: null }), /; where nobody chose its effort, it runs at high at most, as agent_effort says\.\n/, 'also on a model that nothing places')
})

test('a dry run says that a rule\'s level is the least effort where the agent may take over more, and how much', () => {
  const at = (more: object = {}, options: object = {}, rest: More = {}, isAliasOnly = false) => {
    const { input } = setup(options, undefined, { user: { agents: { mine: { level: 'standard' } } }, ...rest })
    const made = new Setup({ ...input, isAliasOnly })
    const one = { ...call('mine', { model: 'haiku' }), definition: { source: 'user', name: 'mine' }, sessionEffort: 'medium', isUnchosen: true, ...more }
    const [text, { effort, action }] = [explainText(made, one), explainData(made, one)]
    assert.deepEqual([effort, action], ['medium', 'rewrite'])
    return [/, at \*\*(\w+)\*\* effort( at least)?\. /.exec(text)!.slice(1).join(''), /; where it takes over more there, it runs at that, up to (\w+)\.\n/.exec(text)?.[1]]
  }
  const saved = (level: string, more: object = {}) => ({ settings: { user: { modelSettings: { sonnet: { effortLevel: level } }, ...more } } })
  assert.deepEqual(at(), ['medium', undefined], 'nothing is saved for the model')
  assert.deepEqual(at({}, {}, saved('low')), ['medium', undefined])
  assert.deepEqual(at({}, {}, saved('xhigh')), ['medium at least', 'high'])
  assert.deepEqual(at({}, { agent_effort: 'medium' }, saved('xhigh')), ['medium', undefined])
  assert.deepEqual(at({}, { agent_effort: 'session' }, saved('xhigh')), ['medium at least', 'xhigh'])
  assert.deepEqual(at({}, { agent_effort: 'session' }, saved('xhigh', { maxEffortLevel: 'high' })), ['medium at least', 'high'])
  assert.deepEqual(at({ turnEffort: 'max' }), ['medium at least', 'max'], 'what a skill set for the turn')
  const forced = { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }
  assert.deepEqual([at({}, {}, { ...saved('xhigh'), ...forced }), at({}, {}, forced)], [['medium at least', 'high'], ['medium', undefined]], 'also on a model that is forced')
  const locked = { settings: { ...saved('xhigh').settings, policy: { lockedEffortLevel: 'medium' } } }
  assert.deepEqual([at({}, {}, locked), at({ turnEffort: 'max' }, {}, locked)], [['medium', undefined], ['medium', undefined]], 'nor past a managed lock')
  assert.deepEqual(at({}, {}, saved('low'), true), ['medium', undefined], 'the settings hooks write the effort on the call')
  const unnamed = { user: { unnamed: { needs: 2, effort: 'medium' } }, ...saved('xhigh') }
  assert.deepEqual(at({ ...call('mine') }, {}, unnamed), ['medium', undefined], 'an effort that no level gives is what it runs at')
  const [one, lifted] = [{ ...call('mine'), definition: { source: 'user' as const, model: 'sonnet' } }, { user: { agents: { mine: { level: 'complex' } } } }]
  assert.match(policyText(setup({}, undefined, lifted), [one]), /\n\| mine \| opus \| high \|\n/)
  assert.match(policyText(setup({ agent_effort: 'session' }, undefined, lifted), [one]), /\n\| mine \| opus \| high at least \|\n/, 'nothing tells the session\'s effort yet')
})

test('a dry run for a program names the agent only where its name is plain, and a refused call no model', () => {
  const made = setup({ max_tier: 'sonnet' })
  assert.deepEqual(explainData(made, call('general-purpose', { model: 'opus', effort: 'high' })), { schema: 'model-router.explain/1', agent: 'general-purpose', level: 'complex',
    action: 'rewrite', model: 'sonnet', effort: null, reason: explainData(made, call('general-purpose', { model: 'opus', effort: 'high' })).reason, models_in_use: ['haiku', 'sonnet'] })
  assert.equal(explainData(made, call('x | y')).agent, 'not a plain name')
  // A model written down for the record alone is no change, as the text says too.
  const [own, reviewer] = [setup(), { ...call('worker'), sessionEffort: 'medium', definition: { source: 'user' as const, model: 'opus' } }]
  assert.match(explainText(own, reviewer), / The router leaves the call as it is\./)
  assert.equal(explainData(own, reviewer).action, 'keep')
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
  assert.match(text, /^Strongest model allowed \(`max_tier`\): \*\*opus\*\*\. Strongest one in use: \*\*opus\*\*\.\n/)
  assert.match(text, /\| haiku \| claude-haiku-5-5 \| resting until it is tried again: calls failed \|/)
  assert.match(text, /To try it now, press the button "retry Haiku" in the pane, or type `\/model-router models reset`\./)
  assert.match(text, /\| opus \| - \| open, no finished run on record \|/)
  assert.match(text, /models reset/)
  assert.match(text, / no higher than the session's model\):\n- level complex: effort low is below high\n\nIn the last 7 days projects you worked in, this one or another, asked for these, and the limits as they stood then held them back:\n- b: c\n- code-writer: level lookup is below standard\n- zed: z(?:\n|$)/)
  assert.match(text, /Written for a newer Model Router, .*~\/\.claude\/model-router\.json/)
  const out = { until: NOW + 1000, why: 'calls failed' }
  assert.deepEqual(models(made, { haiku: out, opus: out }).models.map(m => m.status), ['routed_around', 'not_used', 'not_used', 'above_cap'], 'the session runs on Opus right now')
  assert.doesNotMatch(modelsText(setup().input.options, models(setup())), /models reset|did not apply|newer Model Router|Mistakes in|WORKFLOW/)
})

test('each model that is not in use says which limit or list keeps it out', () => {
  const project = { models: { titan: { strength: 9 } } }
  assert.deepEqual(states(setup({ min_tier: 'opus' }, undefined, { project })), { haiku: 'below_floor', sonnet: 'below_floor', opus: 'not_used', fable: 'not_used', titan: 'project_model_under_floor' })
  assert.deepEqual(states(setup({ max_tier: 'fable' }, undefined, { project })), { haiku: 'not_used', sonnet: 'not_used', opus: 'not_used', fable: 'not_used', titan: 'project_model_under_cap' })
  assert.equal(states(setup({ max_tier: 'opus' }, undefined, { project: { models: { pebble: { strength: 2 } } } })).pebble, 'project_model_under_cap')
  const [added, inOrder] = [{ models: { pebble: { strength: 2 }, zephyr: { strength: 2.5 }, titan: { strength: 9 } } }, ['haiku', 'pebble', 'sonnet', 'zephyr', 'opus', 'fable', 'titan']]
  for (const options of [{}, { max_tier: 'opus' }, { min_tier: 'sonnet' }]) assert.deepEqual(Object.keys(states(setup(options, undefined, { project: added }))), inOrder, `by strength, used or not: ${JSON.stringify(options)}`)
  assert.deepEqual(states(setup({}, undefined, { settings: { user: { availableModels: ['opus', 'haiku'] } } })), { haiku: 'not_used', sonnet: 'not_permitted', opus: 'not_used', fable: 'not_permitted' })
  // Below the floor, but the only one the list leaves: it is what runs.
  assert.equal(states(setup({ min_tier: 'opus' }, undefined, { settings: { user: { availableModels: ['sonnet'] } } })).sonnet, 'not_used')
})

test('a model that a setting runs as another counts by what it runs, as it does for a call', () => {
  const pin = (name: string, id: string) => ({ env: { [`ANTHROPIC_DEFAULT_${name}_MODEL`]: id } })
  const under = setup({ min_tier: 'sonnet' }, undefined, pin('SONNET', 'claude-haiku-4-5-20251001'))
  assert.deepEqual([states(under), under.usable()], [{ haiku: 'below_floor', sonnet: 'below_floor', opus: 'not_used', fable: 'not_used' }, ['opus', 'fable']])
  const over = setup({ max_tier: 'sonnet' }, undefined, pin('HAIKU', 'claude-opus-5-6'))
  assert.deepEqual([states(over), over.usable()], [{ haiku: 'above_cap', sonnet: 'not_used', opus: 'above_cap', fable: 'above_cap' }, ['sonnet']])
  assert.match(modelsText(over.input.options, models(over)), /\| haiku \| - \| set to another model here, which counts as above your limit \|\n[^]*\| opus \| - \| above your limit \|/)
  const mapped = setup({ max_tier: 'sonnet' }, undefined, { settings: { user: { modelOverrides: { 'claude-sonnet-5-6': 'claude-opus-5-6' } } } })
  assert.deepEqual([states(mapped).sonnet, models(mapped).strongest_in_use], ['above_cap', 'haiku'])
  const inside = setup({ max_tier: 'sonnet' }, 'claude-sonnet-5-6', pin('OPUS', 'claude-haiku-5-5'))
  assert.deepEqual([states(inside).opus, models(inside).strongest_in_use], ['not_used', 'sonnet'])
})

test('the strongest model in use is one the user vouches for, a project\'s own only where it is the only one', () => {
  const project = { models: { titan: { strength: 9 } } }
  assert.equal(models(setup({}, undefined, { project })).strongest_in_use, 'fable')
  assert.equal(models(setup({}, undefined, { project, settings: { user: { availableModels: ['titan'] } } })).strongest_in_use, 'titan')
  const none = setup({ max_tier: 'haiku' }, undefined, { settings: { policy: { availableModels: ['opus'] } } })
  assert.match(modelsText(none.input.options, models(none)), /^Strongest model allowed \(`max_tier`\): \*\*haiku\*\*\. Strongest one in use: \*\*none\*\*\./)
  assert.match(modelsText(setup().input.options, models(setup())), /^Strongest model allowed \(`max_tier`\): \*\*any\*\*\./)
})

test('the model a variable pins workflow agents to is named only where its name is plain', () => {
  const pinned = (value: string) => {
    const made = setup({}, undefined, { env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: value } })
    return [models(made).workflow_model, modelsText(made.input.options, models(made), stagesText(made, call('')))] as const
  }
  assert.match(pinned('haiku')[1], /\n\nCLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL pins every workflow agent to haiku, whatever model its script names\. `\/model-router usage` shows /)
  assert.equal(pinned('x\ny')[0], 'not a plain name')
  assert.match(pinned('x\ny')[1], /pins every workflow agent to not a plain name,/)
  assert.deepEqual([models(setup()).workflow_model, stagesText(setup(), call(''))], [null, null])
})

test('the model that variable names is said to run only where workflow agents run on it', () => {
  const says = (value: string, options: object, { env = {}, ...more }: More = {}, about = call(''), model?: string) =>
    stagesText(setup(options, model, { env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: value, ...env }, ...more }), about)
  const [pins, names] = ['CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL pins every workflow agent to', 'CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL names']
  const always = 'whatever model its script names. `/model-router usage` shows the model each one ran on.'
  assert.equal(says('haiku', { max_tier: 'sonnet' }), `${pins} haiku, ${always}`)
  assert.equal(says('team-large', {}), `${pins} team-large, ${always}`)
  assert.equal(says('opus', { max_tier: 'sonnet' }, {}, { ...call(''), managed: new Set(['CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL']) }), `${pins} opus, ${always}`, 'managed settings set it')
  // Refused.
  assert.match(says('opus', { max_tier: 'sonnet' })!, /^No workflow agent can start: CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on opus, above the max_tier you set \(sonnet\)\. A way out is to unset .* your environment, /)
  assert.match(says('haiku', { min_tier: 'sonnet' })!, /^No workflow agent can start: .* on haiku, below the min_tier you set \(sonnet\)/)
  assert.match(says('team-large', { max_tier: 'sonnet' })!, /^No workflow agent can start: /)
  assert.match(says('opus', { max_tier: 'sonnet', routing_mode: 'off' })!, /^No workflow agent can start: /, 'the answer says what holds once routing is on again')
  // On another model.
  const closed = { settings: { policy: { deniedModels: ['haiku'] } } }
  assert.equal(says('haiku', {}, closed), `${names} haiku, but availableModels or deniedModels closes that, so every workflow agent runs on opus, ${always}`)
  assert.match(says('haiku', { max_tier: 'sonnet' }, { ...closed, env: { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet' } })!, / closes that, so every workflow agent runs on sonnet,/)
  assert.match(says('haiku', {}, closed, undefined, 'my-deployment')!, / closes that, so every workflow agent runs on the session's model,/)
  assert.match(says('haiku', {}, { ...closed, env: { CLAUDE_CODE_SUBAGENT_MODEL: 'team-large' } })!, / closes that, so every workflow agent runs on team-large,/)
  const force = { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' } }
  assert.equal(says('haiku', {}, force), `${names} haiku, but CLAUDE_CODE_SUBAGENT_MODEL_FORCE is set, so every workflow agent runs on sonnet, ${always}`)
  assert.match(says('haiku', {}, { env: { ...force.env, CLAUDE_CODE_SUBAGENT_MODEL: 'team-large' } })!, /_FORCE is set, so every workflow agent runs on team-large,/)
  assert.equal(says('haiku', {}, { env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-opus-5-6' } }), `${names} haiku, but a setting runs that name on another model, so every workflow agent runs on opus, ${always}`)
})

test('what an override file got wrong is listed', () => {
  const made = setup({}, undefined, { user: { levels: { lookup: { effort: 'fast' } } } })
  assert.match(modelsText(made.input.options, models(made)), /Mistakes in a model-router\.json file, left out until they are corrected: .*levels\.lookup\.effort.*\./)
})

test('a rule for a model that nothing here knows is named as a likely mistake, and still holds', () => {
  const ask = (model: string, more: More = {}) => {
    const made = setup({}, undefined, { user: { agents: { Explore: { model } } }, ...more })
    return models(made).likely_mistakes
  }
  const made = setup({}, undefined, { user: { agents: { Explore: { model: 'opuss' } } } })
  assert.deepEqual(ask('opuss'), ['your model-router.json: agents.Explore.model is `opuss`, which counts as opus'])
  assert.match(modelsText(made.input.options, models(made)), /\n\nLikely a typing mistake in a rule, [^\n]*\n- your model-router\.json: agents\.Explore\.model is `opuss`, which counts as opus/)
  assert.deepEqual(models(made).config_problems, [], 'it is not left out')
  assert.match(explainText(made, call('Explore')), /opus/)
  assert.deepEqual(ask('sonnet 5'), ['your model-router.json: agents.Explore.model is `not a plain name`, which counts as sonnet'])
  const right = ['opus', 'Opus', 'opus[1m]', 'opusplan', 'claude-opus-5-6', 'claude-haiku-4-5-20251001', 'us.anthropic.claude-opus-5-5-v1:0', 'claude-haiku-4-5@20251001', 'arn:aws:bedrock:us-east-1:1:inference-profile/us.anthropic.claude-fable-5-2-v1']
  for (const name of right) assert.deepEqual(ask(name), [], name)
  for (const more of [{ env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'team-opus' } }, { settings: { user: { availableModels: ['team-opus'] } } }, { settings: { user: { modelOverrides: { 'claude-opus-5-6': 'team-opus' } } } }, { settings: { user: { model: 'team-opus' } } },
    { user: { models: { 'team-opus': { strength: 3 } }, agents: { Explore: { model: 'team-opus' } } } }]) assert.deepEqual(ask('team-opus', more), [], JSON.stringify(more))
  assert.deepEqual(ask('team-opus').length, 1)
  assert.deepEqual(models(setup({}, undefined, { project: { agents: { Explore: { model: 'opuss' } } } })).likely_mistakes, ["the project's model-router.json: agents.Explore.model is `opuss`, which counts as opus"])
})

test('the effort an agent\'s own file names is shown, and nothing says that a call which names no model names one', () => {
  const [mine, made] = [{ ...call('mine'), definition: { source: 'user', name: 'mine', model: 'opus', effort: 'high' } }, setup({}, 'claude-fable-5-2')]
  assert.match(explainText(made, mine), /^`mine` runs on \*\*opus\*\*, at \*\*high\*\* effort, as its file says\. .*\nWhy: the agent names its own model\.\n/)
  // A limit or a file nobody could read is what makes the name on the call count.
  const says = /^`mine` runs on \*\*opus\*\*, at [^.]+\.\nWhy: .*; the router writes opus on the call\.\n/
  assert.match(explainText(setup({ max_tier: 'opus' }, 'claude-fable-5-2'), mine), says)
  assert.match(explainText(setup(), { ...call('mine'), sessionEffort: 'medium', definition: { source: 'project', name: 'mine', unread: true } }), says)
  assert.match(policyText(made, [mine]), /\| mine \| opus \| high \|/)
  // It is held as Claude Code holds it, and a word that is no effort is none.
  for (const [source, text] of [[{ user: { maxEffortLevel: 'medium' } }, 'medium* effort, with its file\'s effort held to medium by maxEffortLevel'], [{ policy: { lockedEffortLevel: 'low' } }, 'low* effort, with its file\'s effort set to low by lockedEffortLevel']] as const) {
    assert.ok(explainText(setup({}, 'claude-fable-5-2', { settings: source }), mine).includes(text.replace('* ', '** ')), text)
  }
  assert.match(policyText(setup({}, 'claude-fable-5-2', { settings: { user: { maxEffortLevel: 'medium' } } }), [mine]), /\| mine \| opus \| medium \(effort held to medium by maxEffortLevel\) \|/)
  assert.match(explainText(made, { ...mine, definition: { ...mine.definition, effort: 'turbo' } }), /at the effort Claude Code sets/)
  assert.match(explainText(made, { ...mine, definition: { ...mine.definition, effort: 'High' } }), /at \*\*high\*\* effort, as its file says/, 'Claude Code takes it in any case')
  const pinned = setup({}, 'claude-fable-5-2', { env: { CLAUDE_CODE_EFFORT_LEVEL: 'low' } })
  assert.match(policyText(pinned, [mine]), /\| mine \| opus \| left to Claude Code \|/)
  assert.match(explainText(pinned, mine), /at the effort Claude Code sets\./)
})
