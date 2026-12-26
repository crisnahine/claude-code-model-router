// The user's rule `route: false`: what /model-router and the pane say of an agent it names is what the agent's requests go out on.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { play } from './play.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { explainData, explainText, policyText } = await import('../../plugins/model-router/hooks/core/report.ts')
const { moreOf, runParts } = await import('../../plugins/model-router/hooks/view/facts.ts')
const { callParts } = await import('../../plugins/model-router/hooks/view/parts.ts')
const { textOf } = await import('../../plugins/model-router/hooks/view/marks.ts')

const ALONE = 'a rule in model-router.json leaves this agent alone'
const ruled = (agent = 'mine', more: object = {}, rest: object = {}) => ({ agents: { [agent]: { route: false, ...more } }, ...rest })
const file = (head = ''): string => `---\nname: mine\ndescription: Says done.\n${head}---\nSay done.\n`

/** A session where the person's file has `route: false` for an agent whose own file is theirs or a project's (`whose`). */
async function session({ options = {}, whose = 'home', head = '', rule, agent = 'mine', ...more }: { options?: Record<string, string>; whose?: 'home' | 'repo' | 'nobody'; head?: string; rule?: object; agent?: string } & Parameters<typeof play>[0] = {}) {
  const s = await play({ isInteractive: true, options, files: { 'home/.claude/model-router.json': rule ?? ruled(agent), ...(whose === 'nobody' ? {} : { [`${whose}/.claude/agents/mine.md`]: file(head) }) }, ...more })
  const offer = { agent, description: 'Says done.', source: whose === 'repo' ? 'projectSettings' : 'userSettings', provider: { plugin: 'engine' } }
  const offers = (): Promise<unknown> => s.fire('agent.offer', offer, async () => ({ isOffered: true }))
  const run = async (args: string): Promise<string> => (await s.fire('command.run', { command: 'model-router', args })).text
  const explain = async (input: Record<string, string> = {}): Promise<any> => JSON.parse(await run(`explain --agent ${agent} ${Object.entries(input).map(([key, value]) => `--${key} ${value}`).join(' ')} --json`))
  const start = (input: object = {}, runs?: string) => s.agent({ subagent_type: agent, ...input }, { kind: { offer }, ...(runs ? { runs: () => runs } : {}) })
  return { ...s, offers, run, explain, start }
}
const familyOf = (model: string | undefined): string | null => /haiku|sonnet|opus|fable/.exec(model ?? '')?.[0] ?? null

test('explain names the model that the requests of an agent with route: false go out on, and the limit that holds them there', async () => {
  const [most, least] = [(name: string) => `${ALONE}, and max_tier, ${name}, holds each of its requests.`, (name: string) => `${ALONE}, and min_tier, ${name}, holds each of its requests.`]
  for (const [options, head, input, runs, model, reason] of [
    [{ max_tier: 'haiku' }, '', { model: 'opus' }, 'claude-opus-5-6', 'haiku', most('haiku')],
    [{ min_tier: 'sonnet' }, '', { model: 'haiku' }, 'claude-haiku-5-5', 'sonnet', least('sonnet')],
    [{}, '', { model: 'opus' }, 'claude-opus-5-6', 'opus', `${ALONE}.`],
    [{ max_tier: 'opus', min_tier: 'sonnet' }, '', { model: 'opus' }, 'claude-opus-5-6', 'opus', `${ALONE}.`],
    [{ max_tier: 'opus', min_tier: 'sonnet' }, '', { model: 'haiku' }, 'claude-haiku-5-5', 'sonnet', least('sonnet')],
    [{ max_tier: 'opus', min_tier: 'sonnet' }, '', { model: 'fable' }, 'claude-fable-5-2', 'opus', most('opus')],
    [{ max_tier: 'haiku', min_tier: 'opus' }, '', {}, 'claude-opus-5-6', 'haiku', most('haiku')], // the cap wins
    [{ max_tier: 'sonnet' }, 'model: inherit\n', {}, 'claude-opus-5-6', 'sonnet', most('sonnet')],
    [{ min_tier: 'sonnet' }, 'model: haiku\n', {}, 'claude-haiku-5-5', 'sonnet', least('sonnet')],
    [{ max_tier: 'sonnet' }, 'model: team-large\n', {}, 'team-large', 'sonnet', most('sonnet')],
    [{ min_tier: 'opus' }, 'model: opusplan\n', {}, 'claude-sonnet-5-6', 'opus', least('opus')],
  ] as const) {
    const s = await session({ options, head })
    await s.offers()
    const said = await s.explain(input)
    const { steps: [step] } = await s.start(input, runs)
    assert.deepEqual([said.model, said.action, said.reason], [model, 'keep', reason], JSON.stringify([options, head, input]))
    assert.equal(familyOf(step!.model), said.model, `what goes out: ${JSON.stringify([options, head, input])}`)
    assert.ok((await s.run(`explain --agent mine${input && 'model' in input ? ` --model ${input.model}` : ''}`)).startsWith(`\`mine\` runs on **${model}**, at the effort Claude Code sets. The router leaves the call as it is.\nWhy: ${reason}\n`))
  }
})

test('the pane and the line under the call name the limit that holds an agent with route: false, and not a move after the call', async () => {
  const shown = async (options: Record<string, string>, input: object, runs: string): Promise<string[]> => {
    const s = await session({ options })
    const { id } = await s.start(input, runs)
    await s.rest()
    const [view, board] = [await s.state.get('model-router.routes') as any, await s.state.get('model-router.board') as any]
    const agent = board.agents.find((one: any) => one.id === id)
    const [line, pane] = [callParts(view.routes[agent.call], 'app'), runParts(agent, { view, look: 'app' } as any)].map(parts => textOf(parts).replaceAll('\u00a0', ' ').split(' · ').slice(0, 2).join(' · '))
    return [line!, pane!, moreOf(agent, { view } as any)[0]!]
  }
  const alone = 'A rule in model-router.json leaves this agent alone'
  assert.deepEqual(await shown({ max_tier: 'haiku' }, { model: 'opus' }, 'claude-opus-5-6'), ['Haiku · from Opus: your limit is Haiku', 'Haiku · from Opus: your limit is Haiku', `${alone}, and max_tier, haiku, holds each of its requests.`])
  assert.deepEqual((await shown({ min_tier: 'sonnet' }, { model: 'haiku' }, 'claude-haiku-5-5'))[0], 'Sonnet · from Haiku: your minimum is Sonnet')
  assert.deepEqual(await shown({ max_tier: 'opus' }, { model: 'opus' }, 'claude-opus-5-6'), ['Opus 5.6 · a rule leaves it alone', 'Opus 5.6 · a rule leaves it alone', `${alone}.`])
})

test('the pane shows an agent that goes by `opusplan` on Sonnet, moved by nobody but min_tier', async () => {
  for (const [rule, options, runs, shown] of [[{}, {}, 'claude-sonnet-5-6', "Sonnet 5.6 · the agent's own model"], [ruled(), {}, 'claude-sonnet-5-6', 'Sonnet 5.6 · a rule leaves it alone'],
    [ruled(), { min_tier: 'opus' }, 'claude-sonnet-5-6', 'Opus · from Sonnet: your minimum is Opus']] as const) {
    const s = await session({ options, rule, head: 'model: opusplan\n' })
    await s.offers()
    const { id } = await s.start({}, runs)
    await s.rest()
    const [view, board] = [await s.state.get('model-router.routes') as any, await s.state.get('model-router.board') as any]
    const route = view.routes[board.agents.find((one: any) => one.id === id).call]
    assert.equal(route.was, 'sonnet')
    assert.equal(textOf(callParts(route, 'app')).replaceAll('\u00a0', ' ').split(' · ').slice(0, 2).join(' · '), shown)
  }
})

const setup = (options: object, { model = 'claude-opus-5-6', settings = {}, env = {}, isAliasOnly = false, rule = ruled() }: { model?: string; settings?: object; env?: Record<string, string>; isAliasOnly?: boolean; rule?: object } = {}) =>
  new Setup({ ...worldOf({ files: { shipped, user: rule }, options: { ...options }, env: new Map(Object.entries(env)), marks: {}, now: 1_790_000_000_000,
    settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...settings } }).from({ parent: model, nested: false, sessionModel: model }), isAliasOnly })
const call = (agent: string, definition: object, toolInput: object = {}, more: object = {}) => ({ agent, toolInput: { ...toolInput }, definition: { name: agent, ...definition }, kind: 'subagent' as const, sessionEffort: null, spawnerEffort: null, turnEffort: null,
  managed: new Set<string>(), policyUnread: false, projectPins: new Set<string>(), asked: [], last: null, unread: [], ...more })
const user = { source: 'user' }

test('the policy holds an agent with route: false to the limits, but not where the settings hooks run, which hold no request', () => {
  const row = (made: InstanceType<typeof Setup>, one: ReturnType<typeof call>): string => new RegExp(`^\\| ${one.agent} \\| (.*) \\|$`, 'm').exec(policyText(made, call('', {}), [one]))![1]!
  assert.equal(row(setup({ max_tier: 'sonnet' }), call('mine', user)), 'sonnet | as Claude Code sets it')
  assert.equal(row(setup({ max_tier: 'sonnet' }), call('mine', { ...user, model: 'opus', effort: 'low' })), 'sonnet | low', 'the request keeps its effort')
  assert.equal(row(setup({ max_tier: 'sonnet' }, { isAliasOnly: true }), call('mine', user)), 'opus | as Claude Code sets it')
  assert.equal(row(setup({ max_tier: 'sonnet', routing_mode: 'off' }), call('mine', user)), 'opus | as Claude Code sets it')
  const closed = setup({ max_tier: 'haiku' }, { settings: { user: { availableModels: ['opus', 'sonnet'] } } })
  assert.equal(row(closed, call('mine', user)), 'stopped at its first request | as Claude Code sets it')
  assert.match(explainText(closed, call('mine', user)), /^`mine` starts and is stopped before its first request\. The router leaves the call as it is\.\nWhy: a rule .* alone, but no model is sure to run inside max_tier, haiku, here, so the router stops the agent before its first request\.\n/)
  assert.deepEqual([explainData(closed, call('mine', user)).model, explainData(closed, call('mine', user)).action], [null, 'keep'])
})

test('where nothing tells the model of an agent with route: false, explain names one only where the limits leave no other', () => {
  const unread = { ...user, unread: true }
  const says = (options: object, definition: object = unread, agent = 'mine', more = {}): unknown[] => {
    const { model, reason } = explainData(setup(options, { rule: ruled(agent), ...more }), call(agent, definition))
    return [model, reason.replace(`${ALONE}, and `, '')]
  }
  assert.deepEqual(says({ max_tier: 'haiku' }), ['haiku', 'max_tier, haiku, holds each of its requests.'])
  assert.deepEqual(says({ max_tier: 'sonnet', min_tier: 'sonnet' }), ['sonnet', 'max_tier, sonnet, and min_tier, sonnet, hold each of its requests.'])
  assert.deepEqual(says({ max_tier: 'sonnet' }), [null, 'max_tier, sonnet, holds each of its requests.'])
  assert.deepEqual(says({}), [null, `${ALONE}.`])
  // An answer names the session's model without its [1m], and session_family speaks for it all the same.
  assert.deepEqual(says({ max_tier: 'opus', min_tier: 'sonnet', session_family: 'haiku' }, { ...user, model: 'corp-llm' }, 'mine', { model: 'corp-llm[1m]' }), ['sonnet', 'min_tier, sonnet, holds each of its requests.'])
  // Under Fable, Claude Code runs Explore on Opus or on Fable, by how the person connects.
  const [builtin, fable] = [{ source: 'builtin' }, { model: 'claude-fable-5-2' }]
  assert.deepEqual(says({ max_tier: 'sonnet' }, builtin, 'Explore', fable), ['sonnet', 'max_tier, sonnet, holds each of its requests.'])
  assert.equal(says({ max_tier: 'fable' }, builtin, 'Explore', fable)[0], null)
  // A model that managed settings force on agents stands over the limits.
  const env = { CLAUDE_CODE_SUBAGENT_MODEL: 'opus', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }
  const forced = setup({ max_tier: 'sonnet' }, { env })
  assert.equal(explainData(forced, call('mine', user)).model, 'sonnet')
  assert.equal(explainData(forced, call('mine', user, {}, { managed: new Set(Object.keys(env)) })).model, 'opus')
})

const OPEN = "your rule's route: false leaves this agent alone unless its file is a project's, and nothing here tells yet whose file it is"
const unnamed = { unnamed: { needs: 2, effort: 'medium' } }

test('until a request tells whose file an agent is, explain and the policy say that route: false may not count, and claim nothing that goes by it', async () => {
  const s = await session({ rule: ruled('mine', {}, unnamed) })
  const none = "What this agent's own file names counts here as it stands on disk: no request has gone out since this session opened or an option changed.\n\n"
  assert.equal(await s.run('explain --agent mine'), `${none}Nothing here tells yet what \`mine\` runs on, nor at what effort.\nWhy: ${OPEN}.\nModels in use: haiku, sonnet, opus, fable.`)
  const { action, level, model, effort, reason, agent_known: isKnown } = await s.explain()
  assert.deepEqual([action, level, model, effort, reason, isKnown], [null, null, null, null, `${OPEN}.`, false])
  assert.match(await s.run('policy'), /\n\| mine \| not known yet \| not known yet \|\n/)
  await s.offers()
  assert.match(await s.run('explain --agent mine'), new RegExp(`^\`mine\` runs on \\*\\*opus\\*\\*, at the effort Claude Code sets\\. The router leaves the call as it is\\.\nWhy: ${ALONE}\\.\n`))
  assert.match(await s.run('policy'), /\n\| mine \| opus \| as Claude Code sets it \|\n/)
  assert.equal(familyOf((await s.start({}, 'claude-opus-5-6')).steps[0]!.model), 'opus')
  // An option that changes midway loads the mod again, which then knows of no agent.
  s.load({ max_tier: 'haiku' })
  assert.deepEqual([(await s.explain()).model, (await s.explain()).reason], ['haiku', `${OPEN}; your limits hold it either way.`])
  await s.offers()
  assert.deepEqual([(await s.explain()).model, (await s.explain()).reason], ['haiku', `${ALONE}, and max_tier, haiku, holds each of its requests.`])
})

test('until then the model and the effort that its file names count, and with route: false in the rule nothing that goes by whose file it is', async () => {
  const says = async (whose: 'home' | 'repo', rule: object, names: string) => {
    const s = await session({ whose, rule, head: `${names}\n` })
    const { model, effort } = await s.explain()
    return [model, effort, (await s.run('explain --agent mine')).split(':')[0]]
  }
  const named = "What this agent's own file names counts here as it stands on disk"
  assert.deepEqual(await says('home', {}, 'model: haiku'), ['haiku', null, named])
  assert.deepEqual(await says('home', {}, 'model: fable'), ['fable', null, named])
  assert.deepEqual(await says('repo', {}, 'model: fable'), ['opus', null, named], 'a project\'s goes no higher than the session')
  assert.deepEqual(await says('home', ruled('mine', {}, unnamed), 'model: fable'), [null, null, named])
  assert.deepEqual(await says('repo', ruled('mine', {}, unnamed), 'model: haiku'), ['haiku', null, named], 'it runs so either way')
})

test('before the first request explain takes a built-in agent for what it is, unless a file of its name stands over it', async () => {
  const says = async (agent: string, files: Record<string, string> = {}, env: Record<string, string> = {}) => {
    const s = await play({ isInteractive: true, env, files: { 'home/.claude/model-router.json': unnamed, ...files } })
    const run = async (args: string): Promise<string> => (await s.fire('command.run', { command: 'model-router', args })).text
    const { model, effort, agent_known: isKnown } = JSON.parse(await run(`explain --agent ${agent} --json`))
    return [model, effort, isKnown]
  }
  assert.deepEqual(await says('Plan'), ['opus', null, true], 'it runs on its conversation\'s model, whatever `unnamed` says')
  assert.deepEqual(await says('Explore'), ['haiku', null, true])
  for (const [agent, model] of [['web-fetch', 'haiku'], ['claude-code-guide', 'haiku'], ['statusline-setup', 'sonnet']]) assert.deepEqual(await says(agent!), [model, null, true], agent)
  for (const agent of ['general-purpose', 'claude']) assert.deepEqual(await says(agent), ['sonnet', 'medium', true], agent)
  const own = (name: string, head = ''): string => `---\nname: ${name}\ndescription: d\n${head}---\nHelp.\n`
  for (const name of ['Plan', 'Explore', 'general-purpose']) assert.deepEqual(await says(name, { [`home/.claude/agents/${name}.md`]: own(name, 'model: haiku\neffort: low\n') }), ['haiku', null, false], name)
  // A file that names no model leaves it to the variable, and the project's comes before the person's own.
  const sonnet = { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet' }
  assert.deepEqual((await says('mine', { 'home/.claude/agents/mine.md': own('mine'), 'home/.claude/model-router.json': '{}' }, sonnet))[0], 'sonnet')
  for (const head of ['', 'model: inherit\n']) assert.deepEqual((await says('mine', { 'repo/.claude/agents/mine.md': own('mine', head), 'home/.claude/agents/mine.md': own('mine', 'model: haiku\n'), 'home/.claude/model-router.json': '{}' }))[0], 'opus', head)
  // One whose model can't be read is left alone, as it is once the request has named it, but for a project's that may name a stronger one.
  assert.deepEqual((await says('mine', { 'home/.claude/agents/mine.md': own('mine', 'model: [haiku]\n') })), [null, null, false])
  assert.deepEqual((await says('mine', { 'repo/.claude/agents/mine.md': own('mine', 'model: [haiku]\n') })), [null, null, false])
  assert.deepEqual((await says('mine', { 'repo/.claude/agents/mine.md': own('mine', 'model: [fable]\n') })), ['opus', null, false])
})

test("a project's own agent is said to be one only once that is known, and a name that no file has never is", async () => {
  const theirs = await session({ whose: 'repo', rule: ruled('mine', {}, unnamed) })
  assert.equal((await theirs.explain()).reason, `${OPEN}.`)
  await theirs.offers()
  const said = await theirs.explain()
  assert.deepEqual([said.model, said.effort, said.action], ['sonnet', 'medium', 'rewrite'])
  assert.match(said.reason, /; your rule's route: false doesn't count for an agent whose file is a project's\.$/)
  assert.equal(familyOf((await theirs.start()).sent.model), 'sonnet')
  const nobody = await session({ whose: 'nobody', rule: ruled('nobody', {}, unnamed), agent: 'nobody' })
  assert.equal((await nobody.explain()).reason, `${OPEN}.`)
  await nobody.fire('agent.offer', { agent: 'Plan', description: 'x', source: 'built-in', provider: { plugin: 'engine' } }, async () => ({ isOffered: true }))
  assert.match(await nobody.run('explain --agent nobody'), /^A model in this agent's own file isn't counted here: the latest request offered no agent of this name\.\n\nNothing here tells yet what `nobody` runs on, nor at what effort\.\n/)
})

test('what holds whether route: false counts or not is still said', () => {
  const lost = { source: 'project', unread: true, isLost: true }
  const says = (options: object, input: object = {}, more: object = {}, rest: object = {}) => {
    const { action, model, effort } = explainData(setup(options, { rule: ruled('mine', more, rest) }), call('mine', lost, input))
    return [action, model, effort]
  }
  assert.deepEqual(says({}, { model: 'opus' }), ['keep', 'opus', null])
  assert.match(explainText(setup({}), call('mine', lost, { model: 'opus' }, { sessionEffort: 'medium' })), /^`mine` runs on \*\*opus\*\*, at the effort Claude Code sets\. The router leaves the call as it is\.\nWhy: your rule's route: false leaves this agent alone unless [^;]*\.\n/)
  assert.match(explainText(setup({}), call('mine', lost, { model: 'opus' })), /^`mine` runs on \*\*opus\*\*, at the effort Claude Code sets\.\nWhy: [^;]*; a project's runs at high at most where nobody chose its effort\.\n/, 'nothing tells yet that the session is at no more')
  assert.deepEqual(says({ max_tier: 'haiku' }, { model: 'opus' }), [null, 'haiku', null], 'the call is changed, or its requests are held')
  assert.match(explainText(setup({ max_tier: 'haiku' }), call('mine', lost, { model: 'opus' })), /^`mine` runs on \*\*haiku\*\*, at the effort Claude Code sets\.\nWhy: .*; your limits hold it either way\.\n/)
  assert.deepEqual(says({}, {}, { model: 'haiku' }), [null, null, null], 'a model beside it counts only where route: false does not')
  assert.deepEqual(says({}, { model: 'opus', effort: 'low' }, { level: 'complex' }), ['keep', 'opus', null], 'the effort a call names stands')
  assert.deepEqual(says({}, { model: 'haiku' }, { level: 'complex' }), [null, null, null])
  assert.deepEqual(says({ routing_mode: 'off' }, { model: 'opus' }), ['keep', 'opus', null])
  assert.doesNotMatch(explainText(setup({ routing_mode: 'off' }), call('mine', lost)), /route: false/)
  // Refused as a project's, and stopped at its first request as the person's own.
  const closed = setup({ max_tier: 'haiku' }, { settings: { user: { availableModels: ['opus', 'sonnet'] } } })
  assert.match(explainText(closed, call('mine', lost)), /^Nothing here tells yet what `mine` runs on\.\n/)
  // The settings hooks take one they can't place for a project's when it starts too.
  assert.equal(explainData(setup({ max_tier: 'sonnet' }, { isAliasOnly: true, rule: ruled('mine', { model: 'haiku' }) }), call('mine', lost)).model, 'haiku')
  // Without the rule nothing goes by whose file it is.
  assert.equal(explainData(setup({}, { rule: unnamed }), call('mine', lost)).model, 'sonnet')
})

test('at xhigh explain says of the effort what the requests go out at: an agent with route: false keeps it, and any other is held where nobody chose one', async () => {
  const asks = async (whose: 'home' | 'repo', rule: object, options = {}) => {
    const s = await session({ whose, rule, options, effort: 'xhigh' })
    const says = async (): Promise<string[]> => [(await s.explain()).effort, /; (?:where nobody|a project's runs).*?(?=\.$)/m.exec(await s.run('explain --agent mine'))?.[0] ?? '']
    const first = await says()
    await s.fire('turn.start', { text: 'go', turnId: 't' })
    await s.step({})
    const known = await says()
    await s.offers()
    return [first, known, await says(), (await s.start()).steps[0]!.effort]
  }
  const [may, theirs] = ['; where nobody chose its effort, it runs at high at most, as the option agent_effort says', "; a project's runs at high at most where nobody chose its effort"]
  assert.deepEqual(await asks('home', {}), [[null, may], ['high', ''], ['high', ''], 'high'], 'its file names no effort')
  assert.deepEqual(await asks('home', ruled()), [[null, theirs], [null, ''], [null, ''], 'xhigh'])
  assert.deepEqual(await asks('repo', ruled()), [[null, theirs], [null, ''], ['high', ''], 'high'], 'the rule doesn\'t count for a project\'s')
  assert.deepEqual(await asks('home', {}, { agent_effort: 'session' }), [[null, ''], [null, ''], [null, ''], 'xhigh'])
})
