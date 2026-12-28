// Where a call ends and whether the router changed it, as `routeCall` says it once, and the readers that name that model to Claude or the person.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { cases } from './cases.ts'
import './load.ts'
import { play } from './play.ts'
import type { Call } from '../../plugins/model-router/hooks/core/call.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { routeCall } = await import('../../plugins/model-router/hooks/core/call.ts')
const { SESSION, surelyDecided } = await import('../../plugins/model-router/hooks/core/claude.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { rewritten } = await import('../../plugins/model-router/classic/calls.ts')

const GONE = "Agent terminated early due to an API error: There's an issue with the selected model (x). (error type model_not_found, HTTP 404)"
const ID = { haiku: 'claude-haiku-5-5', sonnet: 'claude-sonnet-5-6', opus: 'claude-opus-5-6', fable: 'claude-fable-5-2' } as Record<string, string>
const COUNT = Number(process.env.SWEEP ?? 6000)
const asked = async (s: Awaited<ReturnType<typeof play>>, args = ''): Promise<string> => (await s.fire('command.run', { command: 'model-router', args })).text
const moves = (from: string, to: string) => ({ settings: { user: { modelOverrides: { [ID[from] ?? from]: ID[to]! } } } })

test('a failed call is offered no model whose alias a setting runs on the one that failed', async () => {
  const env = { ANTHROPIC_DEFAULT_OPUS_MODEL: ID.sonnet! }
  const s = await play({ model: ID.fable!, env })
  const offers: (string | undefined)[] = []
  for (let n = 0; n < 2; n++) offers.push(/model: "(\w+)"/.exec((await s.agent({ model: 'sonnet', description: `Part ${n}` }, { fails: GONE })).context.join('\n'))?.[1])
  assert.deepEqual(offers, ['fable', 'fable'])
  // One ID behind every alias leaves nothing to offer.
  const one = await play({ model: ID.sonnet!, env: Object.fromEntries(['HAIKU', 'SONNET', 'OPUS', 'FABLE'].map(name => [`ANTHROPIC_DEFAULT_${name}_MODEL`, ID.sonnet!])) })
  for (let n = 0; n < 3; n++) assert.deepEqual((await one.agent({ model: 'sonnet', description: `Part ${n}` }, { fails: GONE })).context.filter(text => /re-issued/.test(text)), [])
})

test('the note after a redo names the model that ran', async () => {
  const s = await play({ model: ID.fable!, options: { max_tier: 'opus', min_tier: 'opus' }, env: { ANTHROPIC_DEFAULT_OPUS_MODEL: ID.sonnet! } })
  const said = []
  for (let n = 0; n < 5; n++) said.push(...(await s.agent({ description: `${n ? 'Redo: ' : ''}Fix it` }, { runs: () => ID.sonnet! })).context.filter(text => /This redo/.test(text)))
  assert.equal(said.length, 1, 'the one that got no more effort')
  assert.match(said[0]!, /This redo ran on sonnet at max\. The settings here/)
})

test('an agent left on a conversation whose own ID modelOverrides moves is said to run on what that gives', async () => {
  const s = await play({ model: ID.opus!, ...moves('opus', 'sonnet') })
  assert.match(await asked(s, 'explain'), /^`general-purpose` runs on \*\*sonnet\*\*[^\n]*\nWhy: no model is named, so it runs on its conversation's model, opus; its conversation runs claude-opus-5-6, which modelOverrides runs on sonnet;/)
  assert.match(await asked(s, 'policy'), /\| general-purpose \| sonnet \|/)
  const plain = await play({ model: ID.opus!, ...moves('claude-opus-4-5-20251101', 'sonnet') })
  assert.match(await asked(plain, 'explain'), /runs on \*\*opus\*\*[^\n]*\nWhy: no model is named, so it runs on its conversation's model, opus; where nobody/)
})

test('a refused call is said to run on nothing', async () => {
  const s = await play({ model: ID.opus!, options: { max_tier: 'haiku' }, settings: { user: { availableModels: ['sonnet', 'opus'], modelOverrides: { [ID.opus!]: ID.sonnet! } } } })
  assert.match(await asked(s, 'explain'), /^The router refuses this call [^\n]*\nWhy: max_tier is haiku, [^\n]* in availableModels or deniedModels\.\n/)
})

/** Entries of `modelOverrides`, by family or ID, as the person set them. */
const entries = (moved: Record<string, string>) => ({ settings: { user: { modelOverrides: Object.fromEntries(Object.entries(moved).map(([from, to]) => [ID[from] ?? from, ID[to] ?? to])) } } })

test('a redo climbs from the model that modelOverrides ran the last run on, in a session on an ID that an entry moves', async () => {
  // Only one entry counts for that ID, though the model it gives has one of its own.
  for (const moved of [{ opus: 'sonnet' }, { opus: 'sonnet', sonnet: 'haiku' }] as Record<string, string>[]) {
    const s = await play({ model: ID.opus!, ...entries(moved) })
    const { steps } = await s.agent({ description: 'Fix it' })
    assert.equal(steps[0]!.model, ID.opus, 'the mod is told of the ID as it stood before the entry')
    const [run] = Object.values((await s.book()).runs.done) as { model: string; effort: string }[]
    assert.deepEqual([run?.model, run?.effort], ['sonnet', 'medium'])
  }
  const s = await play({ model: ID.opus!, ...entries({ opus: 'sonnet' }) })
  const got = []
  for (const description of ['Fix it', 'Redo: Fix it', 'Redo: Fix it', 'Redo: Fix it']) {
    const { steps, context } = await s.agent({ description })
    got.push([steps[0]!.effort, context.some(text => /brings nothing new/.test(text))])
  }
  assert.deepEqual(got, [['medium', false], ['high', false], ['xhigh', false], ['max', false]])
})

test('a redo sent to an alias that an entry may run on the model of the last run gets more there, and then the next model up', async () => {
  const redone = async (moved: Record<string, string>, { options = {}, named = [], n = 5, model = ID.fable! }: { options?: object; named?: (string | undefined)[]; n?: number; model?: string } = {}) => {
    const [s, got] = [await play({ model, options, ...entries(moved) }), [] as string[]]
    for (let i = 0; i < n; i++) {
      const { sent, steps, context } = await s.agent({ description: `${i ? 'Redo: ' : ''}Fix it`, ...(named[i] ? { model: named[i] } : {}) })
      const [ran] = Object.values((await s.book()).runs.done) as { model: string }[]
      got.push(`${sent.model ?? 'none'}: ${ran!.model} ${steps[0]!.effort}${context.some(text => /brings nothing new/.test(text)) ? ', no more' : ''}`)
    }
    return got
  }
  const capped = { options: { max_tier: 'opus' } }
  const climbs = ['opus: sonnet medium', 'opus: sonnet high', 'opus: sonnet xhigh', 'opus: sonnet max', 'opus: sonnet max, no more']
  assert.deepEqual(await redone({ opus: 'sonnet' }, capped), climbs)
  assert.deepEqual(await redone({ opus: 'sonnet' }, { ...capped, named: Array(5).fill('opus') }), climbs)
  // Where the entry is for another version than the alias runs, the step to Opus is one.
  assert.deepEqual(await redone({ 'claude-opus-5-5': 'sonnet' }, { ...capped, named: ['sonnet'], n: 6 }),
    ['sonnet: sonnet medium', 'opus: opus high', 'opus: opus xhigh', 'opus: opus max', 'opus: opus max, no more', 'opus: opus max, no more'])
  assert.deepEqual(await redone({ opus: 'sonnet' }, { named: ['sonnet'], n: 6 }),
    ['sonnet: sonnet medium', 'opus: sonnet high', 'fable: fable medium', 'fable: fable high', 'fable: fable xhigh', 'fable: fable max'])
})

test('an agent whose requests a setting alone sends on to another model is not said to have switched, and one that did switch is', async () => {
  const [old, older] = ['claude-opus-5-5', 'claude-sonnet-4-6']
  const fork = { call: { subagent_type: 'fork' }, model: ID.fable!, options: { max_tier: 'opus' } }
  const cases: { when: string; model?: string; options?: object; env?: Record<string, string>; moved: Record<string, string>; call?: object; on?: string; then?: string; told: string | null }[] = [
    { when: 'one entry for the ID of the session', moved: { opus: 'sonnet' }, told: null },
    { when: 'one for the ID in a file', moved: { [old]: 'haiku' }, on: old, told: null },
    { when: 'one from a version to a newer one', moved: { 'claude-sonnet-5': 'claude-sonnet-5-5' }, on: 'claude-sonnet-5', told: null },
    { when: 'a second one for what the alias of the call stands for', model: ID.fable!, moved: { opus: old, [old]: 'sonnet' }, call: { model: 'opus' }, on: old, told: null },
    { when: 'a second one to another version', moved: { sonnet: 'claude-sonnet-5-5', 'claude-sonnet-5-5': older }, call: { model: 'sonnet' }, on: 'claude-sonnet-5-5', told: null },
    { when: 'a fork that max_tier holds to an alias with an entry', ...fork, moved: { opus: 'sonnet' }, told: null },
    { when: 'to one with two', ...fork, moved: { opus: 'sonnet', sonnet: 'haiku' }, told: null },
    { when: 'to one with a variable', ...fork, env: { ANTHROPIC_DEFAULT_OPUS_MODEL: ID.sonnet! }, moved: {}, told: null },
    { when: 'a later request on a third model', moved: { opus: 'sonnet' }, then: ID.haiku!, told: `${ID.sonnet} to ${ID.haiku}` },
    { when: 'a later request on the version before', moved: {}, then: old, told: `${ID.opus} to ${old}` },
  ]
  for (const { when, model = ID.opus!, options = {}, env = {}, moved, call = {}, on, then, told } of cases) {
    const s = await play({ model, options, env, ...entries(moved) })
    const { context } = await s.agent({ description: 'Fix it', ...call }, { ...(on ? { runs: () => on } : {}), work: async (id: string) => { if (then) await s.step({ agentId: id, model: then }) } })
    assert.equal(/switched models mid-run \((.*?)\)/.exec(context.join('\n'))?.[1] ?? null, told, when)
    if (!told) assert.deepEqual(Object.values(await s.store.get('health') ?? {}).flatMap(marks => Object.keys(marks as object)).filter(name => name === 'opus'), [], `${when}: nothing shows that Opus answers`)
  }
})

test('an agent whose first request got no answer and that fell back to another version switched nothing, and shows that the one that answered works', async () => {
  const older = 'claude-sonnet-5-5'
  for (const background of [false, true]) {
    const s = await play()
    const { context, report } = await s.agent({ description: 'Fix it', model: 'sonnet' }, { runs: () => ID.sonnet, fallsTo: older, background })
    await report()
    await s.rest()
    assert.doesNotMatch(context.join('\n'), /switched models/)
    const [marks] = Object.values(await s.store.get('health') ?? {}) as Record<string, { ranAs?: string }>[]
    assert.equal(marks?.sonnet?.ranAs, older, `background: ${background}`)
  }
})

test('one that fell back to another model, or after an answer, is said to have switched', async () => {
  const older = 'claude-sonnet-5-5'
  const other = await (await play()).agent({ model: 'sonnet' }, { runs: () => ID.sonnet, fallsTo: ID.haiku })
  assert.match(other.context.join('\n'), /switched models mid-run \(claude-sonnet-5-6 to claude-haiku-5-5\)/)
  const s = await play()
  const later = await s.agent({ model: 'sonnet' }, { runs: () => ID.sonnet, work: async (agentId: string) => {
    await s.step({ agentId, model: ID.sonnet }, { usage: null }, { isCut: true })
    await s.step({ agentId, model: older })
  } })
  assert.match(later.context.join('\n'), /switched models mid-run \(claude-sonnet-5-6 to claude-sonnet-5-5\)/)
})

test('where modelOverrides may move the alias that goes out, explain says so and the note after a redo names no model', async () => {
  const down = await play({ model: ID.fable!, options: { max_tier: 'opus' }, ...moves('opus', 'sonnet') })
  assert.match(await asked(down, 'explain'), /runs on \*\*opus\*\*[^]*; the call goes out as opus, and modelOverrides runs one version of opus on sonnet\./)
  const said = []
  for (let n = 0; n < 5; n++) said.push(...(await down.agent({ description: `${n ? 'Redo: ' : ''}Fix it` })).context.filter(text => /This redo/.test(text)))
  assert.deepEqual(said.map(text => /This redo ran on its model at max\./.test(text)), [true])
  const up = await play({ model: ID.opus!, ...moves('claude-haiku-4-5-20251001', 'sonnet') })
  assert.match(await asked(up, 'explain --model haiku'), /runs on \*\*haiku\*\*[^]*\nWhy: the call names a model; modelOverrides runs one version of haiku on sonnet\./)
})

test('a redo that goes out at what the call already named counts as no change', async () => {
  const s = await play({ model: ID.opus!, options: { max_tier: 'opus' } })
  for (const description of ['Fix it', 'Redo: Fix it']) {
    const { sent } = await s.agent({ description, model: ID.opus!, effort: 'max' })
    assert.deepEqual([sent.model, sent.effort ?? 'max'], [ID.opus, 'max'])
  }
  assert.match(await asked(s), /So far: 2 agent calls went through the router in this conversation\. Second tries: 1\./)
})

test('a call for a model that the lists close counts as no change where Claude Code runs it on the same model by itself', async () => {
  for (const [model, availableModels, variable, count] of [[ID.opus!, ['opus'], '', ''], [ID.fable!, ['fable', 'opus'], '', '. Changed or refused: 1'], [ID.opus!, ['opus', 'haiku'], 'haiku', '']] as const) {
    const s = await play({ model, settings: { user: { availableModels: [...availableModels] } }, env: variable ? { CLAUDE_CODE_SUBAGENT_MODEL: variable } : {} })
    const said = await asked(s, 'explain --model sonnet')
    assert.equal(/The router changes the call\./.test(said), !!count, said)
    await s.agent({ model: 'sonnet', description: 'Fix it' })
    assert.ok((await asked(s)).includes(`So far: 1 agent call went through the router in this conversation${count}.`), availableModels.join())
  }
})

test('a call whose model the router can\'t place counts as changed where another goes out', async () => {
  const s = await play({ model: ID.opus!, options: { max_tier: 'opus' }, env: { CLAUDE_CODE_SUBAGENT_MODEL: 'my-deployment' } })
  assert.match(await asked(s, 'explain'), /The router changes the call\.\nWhy: [^\n]*the router writes opus on the call/)
  assert.equal((await s.agent({ description: 'Fix it' })).sent.model, 'opus')
  assert.match(await asked(s), /So far: 1 agent call went through the router in this conversation\. Changed or refused: 1\./)
})

test('a workflow\'s agents are said to go by no list where the folder\'s settings can\'t be read', async () => {
  const s = await play({ model: ID.opus!, env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'opus' }, settings: { project: 'no json' as never } })
  assert.match(await asked(s, 'models'), /\nCLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL names opus, but this folder's [^\n]* can't be read, so [^\n]*left as [^\n]*\. `\/model-router usage` shows/)
  assert.doesNotMatch(await asked(s, 'models'), /closes that/)
})

test('how the routing stands and the pane name the model that an agent with none runs on', async () => {
  const s = await play({ model: ID.sonnet!, options: { min_tier: 'opus' }, env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: ID.opus!, CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet' } })
  assert.match(await asked(s, 'explain'), /runs on \*\*opus\*\*/)
  assert.match(await asked(s), /An agent that no model is named for runs on \*\*opus\*\*, where CLAUDE_CODE_SUBAGENT_MODEL names `sonnet`/)
})

test('a workflow\'s agents are said to run on the model that the written alias runs', async () => {
  const s = await play({ model: ID.haiku!, options: { min_tier: 'sonnet' }, env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'haiku' }, settings: { user: { modelOverrides: { [ID.haiku!]: ID.sonnet! } } } })
  assert.match(await asked(s, 'models'), /CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL names haiku, but .*, so every workflow agent runs on sonnet,/)
})

test('on both paths a call that goes out by a name ends where Claude Code runs that name', () => {
  const [wrong, seen]: [unknown[], Record<string, number>] = [[], { calls: 0, moved: 0, unsure: 0, may: 0, refused: 0, noted: 0 }]
  for (const [n, { user, project, options, env, sources, parent, nested, sessionModel, switched, call: drawn }] of cases(COUNT, 63).entries()) for (const isAliasOnly of [false, true]) {
    const world = worldOf({ files: { shipped, user, project }, options, env: new Map(env), settings: sources, switched, now: 1, marks: {} })
    const setup = new Setup({ ...world.from({ parent, nested, sessionModel }), isAliasOnly })
    const call = { ...drawn, kind: 'subagent', ...world.around } as unknown as Call
    const routed = routeCall(setup, call)
    const { facts, decision, answer, ends, orElse, mayStay, isChanged } = routed
    if (world.options.mode !== 'auto') { assert.equal(isChanged, false); continue }
    if (answer?.deny !== undefined) { seen.refused!++; assert.deepEqual([ends, isChanged], [null, true]); continue }
    const said = /^This redo ran on (its model|[\w-]+)/.exec(answer?.note ?? '')?.[1]
    if (said) seen.noted!++
    if (said && said !== ((orElse === undefined && ends) || 'its model')) wrong.push({ n, isAliasOnly, said, ends, orElse })
    const wrote = rewritten(setup, routed)
    const goes = isAliasOnly ? (wrote ?? call.toolInput).model : answer?.dropModel ? null : answer?.model ?? call.toolInput.model
    if (isChanged && (isAliasOnly ? !wrote : !answer?.dropModel && [undefined, call.toolInput.model].includes(answer?.model) && [null, call.toolInput.effort].includes(answer!.effort))) wrong.push({ n, isAliasOnly, what: 'nothing goes out changed', answer })
    const { reg } = setup
    const sure = surelyDecided(reg, facts, setup.settings(), goes)
    if (!goes || !sure || sure.ran === SESSION || !reg.family(sure.ran) || /opusplan/i.test(sure.name) || !ends) continue
    seen.calls!++
    if (mayStay) seen.may!++
    else if (orElse) seen.unsure!++
    if (ends !== (decision.model || decision.was)) seen.moved!++
    if (![ends, orElse].includes(sure.ran)) wrong.push({ n, isAliasOnly, goes, ends, orElse, ran: sure.ran })
  }
  console.log(`# ${JSON.stringify(seen)}`)
  assert.deepEqual(wrong.slice(0, 5), [])
  assert.ok(Object.values(seen).every(count => count > COUNT / 400))
})
