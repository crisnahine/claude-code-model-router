// What a person sees of the routing, and the data it is drawn from. hooks/view.test.ts draws the same on each surface with Claude Code's
// own elements.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'
import './load.ts'
import type { Desk, Given } from '../../plugins/model-router/hooks/mod/board.ts'
import type { Shown } from '../../plugins/model-router/hooks/view/facts.ts'
import type { Agent, Board, Gone, Past, Route, Routes } from '../../plugins/model-router/hooks/view/ladder.ts'
import type { Manner, Part } from '../../plugins/model-router/hooks/view/marks.ts'
import { ACTS, all, below, kit, listed, past, plainly, raw, rooms, said, sizeOf, stillOf } from './drawing.ts'
import type { Node } from './drawing.ts'
import { play } from './play.ts'
import type { Marks } from '../../plugins/model-router/hooks/core/records.ts'
import type { Decision } from '../../plugins/model-router/hooks/core/types.ts'
import { cases } from './cases.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { began, boardOf, labelNow, forget, leaveStages, noted, openAtStart, openGroup, PANE, publish, putAway, snapshot, toggle, unfold, woke } = await import('../../plugins/model-router/hooks/mod/board.ts')
const { again } = await import('../../plugins/model-router/hooks/mod/status.ts')
const { terminalAnswer } = await import('../../plugins/model-router/hooks/view/answers.ts')
const { appPane } = await import('../../plugins/model-router/hooks/view/app.ts')
const { CHOICES } = await import('../../plugins/model-router/hooks/core/config.ts')
const draws = await import('../../plugins/model-router/hooks/view/draw.ts')
const { goneRoutes, groupsOf, listOf, sortedOut, whenOf, within } = await import('../../plugins/model-router/hooks/view/list.ts')
const { ALL, counts, moreOf, notices, sessionParts, statusParts, timeOf, total } = await import('../../plugins/model-router/hooks/view/facts.ts')
const { ladderLines, ladderOf, sightOf } = await import('../../plugins/model-router/hooks/view/ladder.ts')
const { cellsOf, chip, clipped, cut, dollars, familyOf, lasted, line, modelName, money, plainName, rowsOf, short, sign, stateMark, stateOf, textOf: written, tidy } = await import('../../plugins/model-router/hooks/view/marks.ts')
const { default: Moving } = await import('../../plugins/model-router/hooks/view/looks/ladder-moving.ts')
const { callParts } = await import('../../plugins/model-router/hooks/view/parts.ts')
const { mapOf, modelIcon, stateIcon } = await import('../../plugins/model-router/hooks/view/svg.ts')
const { figureOf, INK } = await import('../../plugins/model-router/hooks/view/looks/figures.ts')
const { sceneOf } = await import('../../plugins/model-router/hooks/view/looks/scene.ts')
const { lookNamed } = await import('../../plugins/model-router/hooks/view/looks/index.ts')
const { terminalPane } = await import('../../plugins/model-router/hooks/view/terminal.ts')
const { routeCall } = await import('../../plugins/model-router/hooks/core/call.ts')
const { drawAnswer, drawOffer, labelled } = draws
const { runsAs } = await import('../../plugins/model-router/hooks/core/claude.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { tried } = await import('../../plugins/model-router/hooks/core/report.ts')
const { blockOf, rungsOf, whyOf } = await import('../../plugins/model-router/hooks/view/why.ts')
const { aroundOf, begin } = await import('../../plugins/model-router/hooks/mod/live.ts')

const textOf = (parts: readonly Part[]): string => plainly(written(parts))
const NOW = 1_800_000_000_000
const ASCII = /^[\x20-\x7e]*$/
const FAMILIES = ['haiku', 'sonnet', 'opus', 'fable']
const RUNGS = [{ name: 'haiku', work: 'finding one thing, running checks' }, { name: 'sonnet', work: 'full lists, rules, clear briefs' }, { name: 'opus', work: 'builds, designs, reviews' }, { name: 'fable', work: 'hours of work alone' }]
const VIEW: Routes = {
  session: { model: 'opus', effort: 'medium' }, rungs: RUNGS,
  routes: {
    t1: { model: 'haiku', effort: 'medium', why: 'it only finds and reads', reason: 'Explore only finds, so it runs on haiku' },
    t2: { model: 'sonnet', was: 'opus', effort: 'medium', why: 'your limit is Sonnet' },
    t3: { model: 'opus', was: 'sonnet', effort: 'high', why: 'a second try, one step up' },
  },
}
const agent = (id: string, more: Partial<Agent> = {}): Agent => ({ id, name: `task ${id}`, status: 'completed', ...more })
const DONE = agent('a1', { name: 'map the module', call: 't1', model: 'claude-haiku-5-5', usd: 0.004, ms: 21_000 })
const FAILED = agent('a2', { name: 'fix the flaky test', call: 't2', model: 'claude-sonnet-5-5', status: 'failed', usd: 0.061, ms: 97_000 })
const WORKING = agent('a3', { name: 'fix it again', call: 't3', model: 'claude-opus-5-5', status: 'running', usd: 0.2, started: NOW - 151_000, doing: 'Reading the fixtures', type: 'general-purpose', tokens: 21_900 })
const BOARD: Board = { model: 'claude-opus-5-5', routing: true, now: NOW, agents: [DONE, FAILED, WORKING] }
const LADDER = lookNamed('ladder')
const FIRST = lookNamed(undefined)
const drawCall = ($: any, e: any, row: any) => draws.drawCall($, e, row, LADDER)
const drawPane = ($: any, e: any, acts: any, again: () => void) => draws.drawPane($, e, acts, again, LADDER)
const drawStatus = ($: any, e: any, own: any) => draws.drawStatus($, e, own, LADDER)
const none = async (): Promise<void> => {}
const shown = (more: Partial<Shown> = {}): Shown => ({ view: VIEW, board: BOARD, now: more.board?.now ?? NOW, manner: 'bars', look: LADDER, acts: ACTS, ...more })
const lines = (parts: readonly (readonly Part[])[]): string[] => parts.map(textOf)

const inTerminal = (more: Partial<Shown> = {}, columns = 100, rows = 40): string[] => said(terminalPane(kit(), shown(more), columns, rows))
const inApp = (more: Partial<Shown> = {}, surface: 'desktop' | 'vscode' | 'mobile' = 'desktop'): string[] => said(appPane(kit(), shown({ manner: 'app', ...more }), surface, 52))

test('each family has its own mark and color, and its name beside them', () => {
  assert.deepEqual(FAMILIES.map(model => textOf(chip(model, 'bars'))), ['▁ Haiku', '▃ Sonnet', '▅ Opus', '▇ Fable'])
  assert.deepEqual(FAMILIES.map(model => textOf(chip(model, 'plain'))), ['. Haiku', 'o Sonnet', 'O Opus', '@ Fable'])
  assert.equal(new Set(FAMILIES.map(model => chip(model, 'bars')[0]!.color)).size, 4)
  assert.equal(textOf(sign('bars')), '▁▃▅▇ ')
  assert.equal(new Set(FAMILIES.map(modelIcon)).size, 4)
  assert.deepEqual(chip('opus', 'app').map(part => part.text), ['Opus'], 'an app draws the mark as a picture')
})

test('in a terminal no word has a color that a theme can make too faint, and what needs the person stands out by its weight', () => {
  const tinted = (node: any): Node[] => all(node, 'Text').filter(({ props }) => props.color && props.color !== 'text' && /\w{2}/.test(raw(props.children).join('')))
  const board = { ...BOARD, agents: [...BOARD.agents, agent('a4', { status: 'killed', call: 't3' })], on: 'claude-sonnet-5-6' }
  const drawn = [board, { ...board, routing: false }, { ...board, blocked: 'why' }].flatMap(board => [[160, 50], [80, 24], [40, 24], [30, 8]].map(([columns, rows]) => terminalPane(kit(), shown({ board, view: { ...VIEW, cap: 'opus' }, unfolded: ALL }), columns, rows)))
  for (const node of [...drawn, line(kit(), statusParts({ ...board, blocked: 'why' }, 'bars')), line(kit(), callParts({ ...VIEW.routes.t2!, ran: 'claude-sonnet-5-6' }, 'bars'))]) assert.deepEqual(tinted(node), [])
  const strong = (node: any): string[] => all(node, 'Text').filter(({ props }) => props.color === 'text' && props.weight === 'semibold').map(({ props }) => plainly(props.children))
  assert.deepEqual(['1 failed', '1 stopped', 'failed', 'routing off', 'stopped'].filter(word => !strong(drawn[4]).includes(word)), [])
  assert.deepEqual(statusParts({ ...board, routing: false }, 'app').filter(({ color }) => color).map(({ text, color }) => [plainly(text), color]), [['routing off', 'warning'], ['1 failed', 'error'], ['1 stopped', 'warning']])
})

test('a model reads as its family and version, and one of a family not known here just as well', () => {
  assert.deepEqual(['claude-sonnet-5-5', 'claude-haiku-4-5-20251001', 'claude-opus-5-5[1m]', 'opus', 'claude-mythos-5-2', 'claude-fable-5', 'claude-nova-7-1', 'nova'].map(modelName),
    ['Sonnet 5.5', 'Haiku 4.5', 'Opus 5.5', 'Opus', 'Mythos 5.2', 'Fable 5', 'Nova 7.1', 'Nova'])
  // A provider's own ID, with its date and its revision after the version, reads like the plain one. The number in a gateway's own name is no version of Claude's.
  assert.deepEqual(['us.anthropic.claude-opus-5-5-v1:0', 'us.anthropic.claude-haiku-4-5-20251001-v1:0', 'claude-haiku-4-5@20251001', 'claude-opus-4-20250514', 'eu.anthropic.claude-sonnet-5-6[1m]',
    'arn:aws:bedrock:us-east-1:1:inference-profile/us.anthropic.claude-fable-5-2-v1', 'anthropic.claude-mythos-5-2-v1:0', 'claude-nova-7-1-v2:0'].map(modelName), ['Opus 5.5', 'Haiku 4.5', 'Haiku 4.5', 'Opus 4', 'Sonnet 5.6', 'Fable 5.2', 'Mythos 5.2', 'Nova 7.1'])
  assert.deepEqual(['team-sonnet-2', 'my-opus-12', 'sonnet-v3', 'my-claude/haiku-7', 'anthropic/claude-sonnet-4.5', 'claude-opus-5-6-fast'].map(modelName), ['Sonnet', 'Opus', 'Sonnet', 'Haiku', 'Sonnet', 'Opus'])
  assert.equal(familyOf('claude-mythos-5-2'), 'fable')
  assert.deepEqual(['corp-sonnet-opus', 'opus-to-haiku'].map(familyOf), ['opus', 'opus'], 'the strongest, as the limits count it')
  assert.deepEqual(['bars', 'plain', 'app'].map(manner => textOf(chip('my-gateway/model:v2', manner as Manner))), ['◆ my-gateway/model:v2', '? my-gateway/model:v2', 'my-gateway/model:v2'])
})

test('a state has a word and a shape of its own, in color or without', () => {
  const states = ['working', 'done', 'failed', 'stopped', 'waiting'] as const
  for (const manner of ['bars', 'plain'] as const) assert.equal(new Set(states.map(state => stateMark(state, manner))).size, 5, manner)
  assert.equal(new Set(states.map(state => stateIcon(state, 'opus').replace(/#\w{6}/g, ''))).size, 5)
  for (const state of states) assert.match(stateMark(state, 'plain'), ASCII)
  const models = [...FAMILIES, 'corp-llm'].flatMap(model => (['bars', 'plain'] as const).map(manner => textOf(chip(model, manner))[0]))
  for (const state of states) for (const manner of ['bars', 'plain'] as const) assert.equal(models.includes(stateMark(state, manner)), false, `${state} is no model`)
  // One whose end nobody knows gets no tick.
  for (const manner of ['bars', 'plain'] as const) assert.notEqual(stateMark('ended', manner), stateMark('done', manner))
  assert.doesNotMatch(stateIcon('ended', 'opus'), /<path/)
  // In an app's picture the two states that may need the person have a color of their own, and the others their model's.
  const colorOf = (state: typeof states[number], model?: string): string => /(?:fill|stroke)="(#(?!FFFFFF)\w{6})"/.exec(stateIcon(state, model))![1]!
  for (const model of [...FAMILIES, undefined]) {
    assert.deepEqual([colorOf('failed', model), colorOf('stopped', model)], ['#D9505C', '#B97D12'])
    for (const state of ['working', 'done', 'waiting'] as const) assert.equal(colorOf(state, model), modelIcon(model ?? 'x').match(/fill="(#\w+)"/)![1], `${state} on ${model}`)
  }
})

test('figures are short: money, time, tokens', () => {
  assert.deepEqual([0.0004, 0.0421, 0.5, 0.9994, 0.9995, 0.99999, 1, 12.345, 1272.04].map(money), ['<$0.001', '$0.042', '$0.500', '$0.999', '$1.00', '$1.00', '$1.00', '$12.35', '$1,272.04'])
  assert.deepEqual([12.345, 999.6, 1272.04].map(dollars), ['$12', '$1,000', '$1,272'])
  assert.deepEqual([-5, 900, 1_900, 59_900, 97_000, 3_720_000].map(lasted), ['0s', '0s', '1s', '59s', '1m 37s', '1h 2m'])
  assert.deepEqual([0, 640, 1000, 21_940, 999_949, 999_950, 1_200_000].map(short), ['0', '640', '1.0k', '21.9k', '999.9k', '1.0M', '1.2M'])
})

test('the line under a call: where it runs, where from and why, then for how long and at what cost', () => {
  const moved = { model: 'sonnet', was: 'opus', effort: 'medium', why: 'your limit is Sonnet' }
  assert.equal(textOf(callParts(moved, 'bars')), '▃ Sonnet · from Opus: your limit is Sonnet · medium effort')
  assert.equal(textOf(callParts(moved, 'plain')), 'o Sonnet - from Opus: your limit is Sonnet - medium effort')
  const ran = { ...moved, ran: 'claude-sonnet-5-5', ms: 97_000, usd: 0.0612 }
  assert.equal(textOf(callParts(ran, 'bars')), '▃ Sonnet 5.5 · from Opus: your limit is Sonnet · medium effort · 1m 37s · $0.061 est.')
  assert.equal(textOf(callParts({ ...ran, unpriced: true }, 'bars')).split(' · ').at(-1), 'no price')
  assert.equal(textOf(callParts({ ...ran, usd: undefined }, 'bars')).split(' · ').at(-1), '1m 37s', 'a cost not known is not made up')
  assert.equal(textOf(callParts({ model: 'claude-sonnet-5-5', was: 'sonnet' }, 'bars')), '▃ Sonnet 5.5', 'another version of the family is no move')
  assert.equal(textOf(callParts({ model: 'sonnet', was: 'opus' }, 'bars')), '▃ Sonnet · from Opus', 'with no reason, none is hinted at')
  assert.deepEqual([callParts(undefined, 'bars'), callParts({ effort: 'high' }, 'bars')], [[], []])
})

test('an agent that runs on another model than its call went out with says so, not why the call went there', () => {
  const said = (route: Route): string => textOf(callParts(route, 'app'))
  const own = { was: 'opus', why: "its conversation's model" }
  assert.equal(said({ ...own, ran: 'claude-opus-5-6' }), "Opus 5.6 · its conversation's model")
  assert.equal(said({ ...own, ran: 'claude-sonnet-5-6' }), 'Sonnet 5.6 · from Opus: moved after the call')
  const limited = { model: 'sonnet', was: 'opus', why: 'your limit is Sonnet' }
  assert.equal(said({ ...limited, ran: 'claude-haiku-5-5' }), 'Haiku 5.5 · from Sonnet: moved after the call')
  assert.equal(said({ ...limited, ran: 'claude-opus-5-6' }), 'Opus 5.6 · from Sonnet: moved after the call', 'back on the model it came from')
  assert.equal(said({ model: 'opus', why: 'Claude picked it', ran: 'claude-sonnet-5-6' }), 'Sonnet 5.6 · from Opus: moved after the call')
  // A gateway's own name for a model tells nobody which one it is.
  assert.equal(said({ ...own, ran: 'team/large' }), "team/large · its conversation's model")
  assert.equal(said({ ...limited, ran: 'team/large' }), 'team/large · from Opus: your limit is Sonnet')
  const moved = ladderOf({ ...VIEW, routes: { t1: limited } }, [{ ...DONE, model: 'claude-haiku-5-5' }])
  assert.deepEqual(moved.beads.map(({ at, from }) => [moved.rungs[at]!.name, moved.rungs[from!]!.name]), [['haiku', 'sonnet']])
})

function engine(state: Record<string, unknown> = {}, { agents = [], panes = [], env = {}, platform = 'macos', store = {} }: { agents?: object[]; panes?: { id: string; isPlaced: boolean }[]
  env?: Record<string, string>; platform?: string; store?: Record<string, unknown> } = {}) {
  const did = { sets: [] as [string, any][], scrolled: [] as object[], opened: 0, closed: 0, lists: 0, timers: [] as (() => void)[] }
  const $: any = {
    state: {
      get: async ({ key }: { key: string }) => ({ value: state[key], version: 1 }),
      set: async ({ key }: { key: string }, value: unknown) => { state[key] = value; did.sets.push([key, value]) },
    },
    ui: {
      scroll: async (to: object) => { did.scrolled.push(to); return {} }, invalidate: () => {}, resolve: kit, panes: async () => panes, close: async () => { did.closed++; panes.splice(0) },
      open: async ({ id }: { id: string }) => { did.opened++; panes.splice(0, panes.length, { id, isPlaced: true }); return { isPlaced: true } },
    },
    agent: { list: async () => { did.lists++; return agents } },
    session: { model: async () => 'claude-opus-5-5', info: async () => ({ platform }) },
    env: { get: async (name: string) => env[name] },
    store: { get: async (key: string) => store[key], set: async (key: string, value: unknown) => { store[key] = value }, delete: async (key: string) => { delete store[key] } },
    clock: { after: (_: number, run: () => void) => { did.timers.push(run); return { cancel: () => { did.timers.splice(did.timers.indexOf(run), 1) } } } },
  }
  return { $, did, state, store }
}
/** Until all that `engine` answers is done: it waits on nothing outside this process. */
const settled = (): Promise<unknown> => new Promise(setImmediate)
const ROW: any = { type: 'Text', props: { children: 'Agent(map the module)' } }

test('the line stands under its call on every surface, and a call with no route is left as it was', async () => {
  const { $ } = engine({ routes: VIEW })
  const use = (id: string, surface: string): any => ({ surface, props: { tool_use_id: id } })
  for (const surface of ['terminal', 'desktop', 'vscode', 'mobile']) {
    const drawn: any = await drawCall($, use('t2', surface), ROW)
    assert.equal(said(drawn).at(-1), `${surface === 'terminal' ? '▃ ' : ''}Sonnet · from Opus: your limit is Sonnet · medium effort`)
    assert.equal(all(drawn, 'Svg').length, surface === 'desktop' || surface === 'vscode' ? 1 : 0)
    assert.deepEqual([drawn.props.borderStyle, drawn.props.backgroundColor], [undefined, undefined], 'a phone draws one quiet line')
    assert.equal(await drawCall($, use('t9', surface), ROW), ROW)
  }
  const moved = engine({ routes: { ...VIEW, routes: { t1: { model: 'opus', ran: 'claude-haiku-5-5' } } } })
  assert.equal(all(await drawCall(moved.$, use('t1', 'desktop'), ROW), 'Svg')[0]!.props.source, modelIcon('haiku'), 'the mark of the model that ran')
})

test('the ladder: a rung for each model, a bead for each agent on the one it ran on, and the way from the one its call would have run on', () => {
  const drawn = lines(ladderLines(ladderOf(VIEW, BOARD.agents), 60, 'bars'))
  assert.deepEqual(drawn, [
    '▇ Fable   ───────────────────────────────────────           ',
    '▅ Opus    ───────┬───●───────────────────────────  1  $0.200',
    '▃ Sonnet  ───────✗───┴───────────────────────────  1  $0.061',
    '▁ Haiku   ───✓───────────────────────────────────  1  $0.004'])
  const plain = lines(ladderLines(ladderOf(VIEW, BOARD.agents), 60, 'plain'))
  assert.ok(plain.every(line => ASCII.test(line)), plain.join('\n'))
  assert.match(plain[1]!, /^O Opus {4}-------\+---\*-/)
  const far = lines(ladderLines(ladderOf({ ...VIEW, routes: { t1: { model: 'haiku', was: 'fable' } } }, [DONE]), 60, 'bars'))
  assert.deepEqual(far.map(line => line[13]), ['┬', '│', '│', '✓'])
})

test('an agent stands on the rung of its own model where the person ranks another one of that family too', () => {
  const on = (rungs: string[], ...models: string[]) => ladderOf({ ...VIEW, rungs: rungs.map(name => ({ name })) }, models.map((model, at) => agent(`m${at}`, { model }))).rungs.filter(({ count }) => count).map(({ name, count }) => `${name} ${count}`)
  for (const rungs of [['sonnet', 'team-sonnet-2', 'opus'], ['team-sonnet-2', 'sonnet', 'opus']]) assert.deepEqual(on(rungs, 'claude-sonnet-5-6', 'claude-sonnet-5-6', 'team-sonnet-2').sort(), ['sonnet 2', 'team-sonnet-2 1'], rungs.join())
  assert.deepEqual(on(['sonnet', 'claude-opus-4-8', 'opus'], 'claude-opus-4-8', 'claude-opus-4-8-20260101', 'claude-opus-5-6', 'opus').sort(), ['claude-opus-4-8 2', 'opus 2'])
  assert.deepEqual(on(['sonnet', 'claude-', 'opus'], 'claude-opus-5-6'), ['opus 1'], 'a name that only begins like it is another model')
  assert.deepEqual([on(['sonnet', 'opus'], 'my-sonnet-gateway'), on(['sonnet', 'opus'], 'corp-sonnet-opus')], [['sonnet 1'], ['opus 1']])
})

test('the pane in a terminal draws its ladder in the order the agents started, and the newest of them where not all fit', () => {
  const ladder = (agents: Agent[], columns: number): string => inTerminal({ board: { ...BOARD, agents } }, columns).filter(line => /^[▁▃▅▇] \w+ +[─━]/.test(line)).join('\n')
  assert.equal(ladder(BOARD.agents, 65), lines(ladderLines(ladderOf(VIEW, BOARD.agents), 60, 'bars')).join('\n'))
  assert.match(ladder([...Array(30).fill(DONE), WORKING], 44), /●/)
})

test('a ladder with no agent says what each model is for, and one that is out says why', () => {
  assert.deepEqual(lines(ladderLines(ladderOf(VIEW, []), 60, 'bars')).map(line => line.trimEnd()),
    ['▇ Fable   hours of work alone', '▅ Opus    builds, designs, reviews', '▃ Sonnet  full lists, rules, clear briefs', '▁ Haiku   finding one thing, running checks'])
  const capped = { ...VIEW, rungs: [...RUNGS.slice(0, 3), { name: 'fable', out: 'above your limit' }] }
  assert.match(lines(ladderLines(ladderOf(capped, BOARD.agents), 60, 'bars'))[0]!, /^▇ Fable   above your limit/)
  const rests = { ...VIEW, rungs: RUNGS.map(one => (one.name === 'sonnet' ? { name: 'sonnet', out: 'resting after failed calls' } : one)) }
  for (const [manner, open, closed] of [['bars', '─', '╌'], ['plain', '-', '.']] as const) {
    const rails = lines(ladderLines(ladderOf(rests, BOARD.agents), 60, manner)).slice(1).map(line => [line.includes(open + open), line.includes(closed + closed)])
    assert.deepEqual(rails, [[true, false], [false, true], [true, false]], 'its rail is broken also where agents ran on it')
  }
  assert.deepEqual(ladderLines(ladderOf(rests, BOARD.agents), 60, 'bars').map(([mark]) => !!mark!.dim), [false, false, true, false])
  assert.equal(mapOf(ladderOf(rests, BOARD.agents), 420).source.split('stroke-dasharray="2 6"').length, 2, 'in the map too')
})

test('a model\'s mark keeps to its name where a line breaks', () => {
  const texts = (more: Partial<Shown>): unknown[] => all(terminalPane(kit(), shown(more), 60, 40), 'Text').flatMap(({ props }) => props.children)
  assert.ok(texts({}).includes('▅\u00a0') && !texts({}).includes('▅ '))
  assert.ok(texts({ board: { ...BOARD, agents: [{ ...DONE, model: 'team/large' }] } }).includes('◆\u00a0'))
  assert.ok(texts({ manner: 'plain' }).includes('O '))
  // The pane counts its rows by the parts, so what is drawn is the same to the letter.
  for (const manner of ['bars', 'plain', 'spoken'] as const) for (const parts of [sessionParts(shown({ manner, view: { ...VIEW, cap: 'sonnet', floor: 'sonnet' } })), chip('team/large', manner)]) assert.deepEqual(raw(line(kit(), parts)), [written(parts)])
  const card = all(appPane(kit(), shown({ manner: 'app' }), 'desktop'), 'Text').flatMap(({ props }) => props.children)
  assert.ok(card.some(text => typeof text === 'string' && text.endsWith('high\u00a0effort')))
})

test('no line starts with a dot, and an effort, a count, a time and a cost keep to one line', async () => {
  const view = { ...VIEW, cap: 'opus', floor: 'sonnet' }
  const { $ } = engine({ routes: { ...view, routes: { t2: { ...VIEW.routes.t2, ms: 97_000, usd: 0.1 } } }, board: BOARD })
  const calls = await Promise.all((['terminal', 'desktop', 'vscode', 'mobile'] as const).map(surface => drawCall($, { surface, props: { tool_use_id: 't2' } } as any, ROW)))
  const status = await drawStatus($, { surface: 'terminal', props: { text: null, maxRows: 3, columns: 100 } } as any, ROW)
  const panes = [[40, 40], [100, 40], [40, 7], [100, 7]].map(([columns, rows]) => terminalPane(kit(), shown({ view }), columns, rows))
  const apps = [28, 52].flatMap(columns => (['desktop', 'vscode', 'mobile'] as const).map(surface => appPane(kit(), shown({ manner: 'app', view }), surface, columns)))
  const texts = [...calls, status, ...panes, ...apps].flatMap(raw).filter(text => !text.startsWith('(')) // a picture's own words don't wrap
  assert.ok(texts.filter(text => text.includes('\u00a0· ')).length > 40)
  for (const text of texts) assert.doesNotMatch(text, / ·|medium effort|high effort|\d (?:working|failed|done)|\dm \ds| est\./, JSON.stringify(text))
})

test('a mark stays beside its text in VS Code, which wraps each row that doesn\'t say otherwise', async () => {
  const { $ } = engine({ routes: VIEW })
  for (const surface of ['desktop', 'vscode', 'mobile'] as const) {
    const call: any = await drawCall($, { surface, props: { tool_use_id: 't2' } } as any, ROW)
    const rows = [call, appPane(kit(), shown({ manner: 'app' }), surface)].flatMap(tree => all(tree, 'Box')).filter(({ props }) => props.flexDirection !== 'column')
    const markOf = (one: any): any => (one.type === 'Box' && below(one)[0]?.type === 'Svg' ? below(one)[0] : one) // the desktop app's stand in a box
    const marked = rows.filter(row => below(row).some(one => markOf(one).type === 'Svg'))
    assert.equal(marked.length, surface === 'mobile' ? 6 : 7, 'the call, and each of three cards with its model')
    for (const row of [...marked, ...rows.filter(row => below(row).length > 1 && said(row)[0] === 'fix it again')]) {
      assert.equal(row.props.flexWrap, 'nowrap', JSON.stringify(said(row)))
      // One that stands in the row itself runs on over what is beside it, where a word is longer than its room.
      if (surface !== 'mobile') assert.ok(!below(row).some(one => one.type === 'Text' && one.props.wrap === 'wrap'), JSON.stringify(said(row)))
    }
    // The desktop app would put a model's bars halfway down a text of several lines.
    for (const row of marked.filter(row => markOf(below(row)[0]).props.width === 14)) assert.equal(row.props.alignItems, 'flex-start')
  }
})

test('an app\'s text has a color only where a state needs the person, and a model\'s only in its mark', async () => {
  const view = { ...VIEW, cap: 'opus', floor: 'haiku' }
  const { $ } = engine({ routes: view })
  for (const surface of ['desktop', 'vscode', 'mobile'] as const) {
    const call: any = await drawCall($, { surface, props: { tool_use_id: 't2' } } as any, ROW)
    const texts = [call, appPane(kit(), shown({ manner: 'app', view }), surface)].flatMap(tree => all(tree, 'Text'))
    assert.deepEqual([...new Set(texts.filter(({ props }) => props.color).map(one => `${one.props.color}: ${said(one)[0]}`))], ['error: 1 failed', 'error: failed'])
    assert.ok(texts.filter(one => /^(?:from |Opus$)/.test(said(one)[0]!) && one.props.dimColor).length >= 2, 'the model it came from is as quiet as the words beside it')
  }
})

test('an agent whose model nobody knows yet says why on every surface', () => {
  const view = { ...VIEW, routes: { t1: { effort: 'medium', why: "its conversation's model isn't known" } } }
  const board = { ...BOARD, agents: [agent('a1', { name: 'map the module', call: 't1', status: 'running' })] }
  assert.ok(inTerminal({ view, board }).includes("its conversation's model isn't known · medium effort"))
  for (const surface of ['desktop', 'vscode', 'mobile'] as const) assert.ok(inApp({ view, board }, surface).includes("its conversation's model isn't known · medium effort"), surface)
})

test('a reader that can\'t see an app\'s marks hears each state and model once', async () => {
  const { $ } = engine({ routes: VIEW })
  assert.deepEqual(said(await drawCall($, { surface: 'desktop', props: { tool_use_id: 't2' } } as any, ROW)).slice(1), ['Sonnet · from Opus: your limit is Sonnet · medium effort'])
  const cards = all(appPane(kit(), shown({ manner: 'app' }), 'desktop'), 'Button').filter(({ props }) => props.key.startsWith('agent-')).map(said)
  assert.deepEqual(cards.map(card => card.filter(text => /working|failed|done|(?:Opus|Sonnet|Haiku) \d/.test(text))), [
    ['(working)', 'Opus 5.5 · from Sonnet: a second try, one step up · high effort'], ['failed', 'Sonnet 5.5 · from Opus: your limit is Sonnet · medium effort'],
    ['(done)', 'Haiku 5.5 · it only finds and reads · medium effort']])
})

test('what has no room in a narrow pane wraps, so nothing is cut off, and no button drops out', () => {
  assert.deepEqual(lines(ladderLines(ladderOf(VIEW, []), 34, 'bars').slice(-2)), ['▁ Haiku   finding one thing,', '          running checks'])
  assert.deepEqual(lines(ladderLines(ladderOf(VIEW, []), 34, 'plain').slice(-2)), ['. Haiku   finding one thing,', '          running checks'])
  const wraps = (more: Partial<Shown>): Record<string, string> => Object.fromEntries(all(terminalPane(kit(), shown(more), 60, 40), 'Text').filter(one => one.props.wrap).map(one => [said(one)[0]!, one.props.wrap]))
  const view = { ...VIEW, cap: 'opus', floor: 'sonnet' }
  assert.equal(wraps({ view })['This session: ▅ Opus 5.5, medium effort · limit ▅ Opus · minimum ▃ Sonnet'], 'wrap')
  const runs = '▃ Sonnet 5.5 · from Opus: your limit is Sonnet · medium effort'
  assert.deepEqual([wraps({})[runs], wraps({})['fix the flaky test']], ['wrap', 'wrap'])
  assert.equal(all(terminalPane(kit(), shown(), 60, 40), 'Box').find(({ props }) => props.columnGap === 3)!.props.flexWrap, 'wrap')
})

test('a ladder keeps to its width, whatever stands on it', () => {
  const many = Array.from({ length: 40 }, (_, at) => agent(`m${at}`, { model: FAMILIES[at % 4]!, call: at % 3 ? 't2' : 't3', usd: 1, ms: 1 }))
  for (const width of [20, 36, 44, 60, 120]) for (const agents of [[], BOARD.agents, many]) for (const manner of ['bars', 'plain'] as const) {
    for (const line of lines(ladderLines(ladderOf(VIEW, agents), width, manner, 3))) assert.ok(line.length <= width, `${width}: ${line}`)
  }
  // A project's own model can have a name of 100 letters. It is cut, and takes no other its rail, its count or its cost.
  const named = (name: string): Routes => ({ ...VIEW, rungs: [...RUNGS, { name }] })
  for (const manner of ['bars', 'plain'] as const) for (const width of [34, 61]) {
    const [odd, ...rest] = lines(ladderLines(ladderOf(named('openrouter/deepseek/deepseek-chat-v3'), BOARD.agents), width, manner))
    assert.ok(odd!.length <= width && odd!.startsWith(manner === 'bars' ? '◆ deepseek-ch…  ──' : '? deepseek-...  --'), odd)
    assert.deepEqual(rest, lines(ladderLines(ladderOf(named('twelve-cells'), BOARD.agents), width, manner)).slice(1))
  }
})

test('a ladder with more agents than it has marks for shows the share that ran on each model, and a mark for each at work', () => {
  const [busy, done] = [[1, 2].map(at => agent(`w${at}`, { ...WORKING, id: `w${at}` })), Array.from({ length: 57 }, (_, at) => ({ ...DONE, id: `d${at}` }))]
  const past: Past[] = [{ status: 'completed', model: 'sonnet', count: 1, usd: 1 }]
  const [fable, opus, sonnet, haiku] = lines(ladderLines(ladderOf(VIEW, [...done, ...busy], past), 60, 'bars'))
  const run = (line: string): number => line.split('━').length - 1
  assert.deepEqual([run(fable!), run(opus!), run(sonnet!), run(haiku!) > 25, opus!.split('●').length - 1], [0, 1, 1, true, 2])
  assert.ok([sonnet, haiku].every(line => !/[●✓]/.test(line!)) && /  1 +\$1\.00$/.test(sonnet!) && / 57 /.test(haiku!))
  assert.match(lines(ladderLines(ladderOf(VIEW, [...done, ...busy]), 60, 'plain')).join('\n'), /^= Opus.* =\*\*-|Opus {4}=\*\*-/m)
  const lit = Array.from({ length: 40 }, (_, frame) => lines(ladderLines(ladderOf(VIEW, [...done, ...busy, ...busy, ...busy, ...busy, ...busy]), 60, 'bars', frame)))
  assert.ok(new Set(lit.map(rows => rows[1])).size > 1 && new Set(lit.map(rows => rows[3])).size === 1, 'the light runs only where an agent works')
  assert.ok(!lines(ladderLines(ladderOf(VIEW, done.slice(0, 15)), 60, 'bars')).join('').includes('━'), 'where each has a mark there are no shares')
})

test('an agent on a model that is on no rung stands on one of its own, and its cost at another model\'s rates is not counted', () => {
  const odd = [agent('n1', { model: 'claude-nova-7-1', usd: 5, unpriced: true, ms: 1 }), DONE]
  const { rungs, beads } = ladderOf(VIEW, odd)
  assert.deepEqual([rungs.at(-1)!.name, rungs.at(-1)!.count, rungs.at(-1)!.usd, beads[0]!.at], ['other', 1, 0, 4])
  assert.equal(total(odd), 'at least $0.004')
  assert.equal(ladderOf({ ...VIEW, rungs: [...RUNGS, { name: 'nova' }] }, odd).rungs[0]!.count, 1)
  // A model that the person named `other` takes no agent from one whose own name says where it ran.
  assert.equal(ladderOf({ ...VIEW, rungs: [{ name: 'titan' }, { name: 'other' }] }, [agent('n2', { model: 'other-titan' })]).beads[0]!.at, 1)
  assert.ok(inApp({ board: { ...BOARD, agents: odd } }).includes('no price'))
  const moved = ladderOf({ ...VIEW, routes: { t1: { model: 'team/large', was: 'team/small' } } }, [agent('n2', { call: 't1', model: 'team/large' })])
  assert.deepEqual(moved.beads, [{ state: 'done', at: 4 }], 'no way is drawn from a rung to itself')
})

test('a cost that is only the least it can be says so on its rung, also where the agent it leaves out has no row any more', () => {
  const agents = [DONE, agent('n1', { model: 'claude-haiku-5-5', ms: 1 })]
  assert.ok(inTerminal({ manner: 'spoken', board: { ...BOARD, agents } }).includes('Haiku: 2 agents, at least $0.004'))
  for (const ladder of [ladderOf(VIEW, agents), ladderOf(VIEW, [DONE], [{ status: 'completed', model: 'claude-haiku-5-5', count: 1, usd: 0, isOpen: true }])]) {
    assert.match(lines(ladderLines(ladder, 60, 'bars')).at(-1)!, / >\$0\.004$/)
    const { source, alt } = mapOf(ladder, 420)
    assert.ok(parsed(source).includes('>$0.004'))
    assert.match(alt, /, at least \$0\.004\.$/)
  }
})

test('a sum under a tenth of a cent that is only the least it can be says nothing, so it is left out everywhere', () => {
  const agents = [{ ...DONE, usd: 0.0004 }, agent('n1', { model: 'claude-haiku-5-5', ms: 1 })]
  const board = { ...BOARD, now: undefined, agents }
  const [ladder, whole] = [agents, agents.slice(0, 1)].map(some => ladderOf(VIEW, some))
  const status = (some: Agent[]): string => textOf(statusParts({ ...board, agents: some }, 'bars'))
  const { source, alt } = mapOf(ladder!, 420)
  for (const text of [...lines(ladderLines(ladder!, 60, 'bars')), ...parsed(source), alt, total(agents), status(agents), ...inTerminal({ board: { ...board, agents: [agents[1]!] }, manner: 'spoken' })]) assert.doesNotMatch(text, /[$<>]|at least/)
  assert.ok(inTerminal({ board, manner: 'spoken' }).includes('Haiku: 2 agents'))
  for (const drawn of [inTerminal({ board }), inTerminal({ board, manner: 'spoken' }), inApp({ board })]) assert.doesNotMatch(drawn.join('\n'), />|at least|est\./, 'each agent has its own figure and the sum none')
  assert.match(source, /<path d="M\d+ 25H37\d"/, 'and takes no room on the map')
  // One that is known in full says as much as there is to say.
  assert.deepEqual([total(agents.slice(0, 1)), status(agents.slice(0, 1))], ['<$0.001', 'routing on · 1 done · <$0.001 est.'])
  assert.ok(lines(ladderLines(whole!, 60, 'bars')).at(-1)!.endsWith('  <$0.001') && parsed(mapOf(whole!, 420).source).includes('<$0.001') && mapOf(whole!, 420).alt.endsWith('Haiku: 1 done, <$0.001.'))
})

test('the mark of a state that needs the person has a color of its own in a terminal, in place of its model\'s', () => {
  const colorOf = (mark: string): unknown => all(terminalPane(kit(), shown()), 'Text').find(one => one.props.color && said(one)[0] === mark)?.props.color
  assert.deepEqual([colorOf('●'), colorOf('✗')], ['claude', 'error'])
  const ladder = ladderOf(VIEW, [FAILED, { ...DONE, status: 'killed' }])
  const inLadder = (mark: string): unknown => ladderLines(ladder, 60, 'bars').flat().find(({ text }) => text === mark)?.color
  assert.deepEqual([inLadder('✗'), inLadder('■')], ['error', 'warning'])
  const { source } = mapOf(ladder, 420)
  assert.ok(source.includes('<circle r="6.5" fill="#FF8088"/>') && source.includes('rx="2.5" fill="#FFB23E"/>'), 'and on the map')
})

test('a state that a mark alone would not tell is a word too, and an agent whose end nobody knows has no time', () => {
  const agents = ['killed', 'waiting', 'ended'].map(status => agent(status, { status, started: NOW - 5000 }))
  for (const drawn of [inTerminal({ board: { ...BOARD, agents } }), inApp({ board: { ...BOARD, agents } })]) {
    assert.deepEqual(drawn.map(line => line.trim()).filter(line => /^(?:stopped|waiting|ended|5s)$/.test(line)), ['waiting', 'stopped', 'ended'])
  }
  assert.deepEqual([timeOf(agents[2]!, NOW), timeOf(WORKING, NOW)], ['', '2m 31s'])
  assert.ok(inTerminal({ board: { ...BOARD, agents: [DONE, agents[2]!] } }).includes('1 done · 1 ended'), 'and is counted')
})

test('the light runs only on the rail of an agent at work, up to its mark', () => {
  const lit = Array.from({ length: 60 }, (_, frame) => lines(ladderLines(ladderOf(VIEW, BOARD.agents), 60, 'bars', frame)))
  const rows = lit.flatMap(drawn => drawn.filter(line => line.includes('━')))
  assert.ok(rows.length > 10 && rows.every(line => line.startsWith('▅ Opus') && line.indexOf('━') < line.indexOf('●') && line.split('━').length === 2), rows[0])
  assert.ok(!lines(ladderLines(ladderOf(VIEW, [DONE, FAILED]), 60, 'bars', 1)).join('').includes('━'))
})

test('the light runs along the rail of an agent at work, and stands still with no timer where less motion is asked for or the window is not looked at', () => {
  const props = { ladder: ladderOf(VIEW, BOARD.agents), width: 60, manner: 'bars' as const }
  const beats = new Set<() => void>()
  const surface: any = { elements: kit(), isWindowFocused: true, isMotionReduced: false, every: (_: number, beat: () => void) => { beats.add(beat); return () => beats.delete(beat) }, setState: (state: number) => { surface.state = state } }
  const frame = (): string => said(Moving(props, surface)).join('\n')
  const tick = (): void => { for (const beat of [...beats]) beat() }
  const first = frame()
  tick()
  const next = frame()
  assert.notEqual(next, first)
  assert.equal(next.replaceAll('━', '─'), first.replaceAll('━', '─'))
  assert.equal(beats.size, 1)
  for (const still of [{ isWindowFocused: false }, { isMotionReduced: true }]) {
    Object.assign(surface, still)
    const seen = frame()
    assert.deepEqual([beats.size, frame()], [0, seen], JSON.stringify(still))
    Object.assign(surface, { isWindowFocused: true, isMotionReduced: false })
    frame()
    assert.equal(beats.size, 1, 'and it runs on after that')
  }
  surface.isMotionReduced = true
  assert.equal(frame(), lines(ladderLines(props.ladder, 60, 'bars')).join('\n'))
})

test('an app\'s map says in words what it shows, moves only while an agent works, and is the same picture until one starts, ends or moves', () => {
  const map = (agents: Agent[], view = VIEW) => mapOf(ladderOf(view, agents), 420)
  assert.equal(map(BOARD.agents).alt, 'Where the agents ran. Fable: no agent. Opus: 1 working, 1 moved from Sonnet. Sonnet: 1 failed, 1 moved from Opus. Haiku: 1 done.')
  assert.equal(map([DONE, FAILED]).alt, 'Where the agents ran. Fable: no agent. Opus: no agent. Sonnet: 1 failed, 1 moved from Opus, $0.061. Haiku: 1 done, $0.004.')
  assert.equal(map([], { ...VIEW, rungs: [...RUNGS.slice(0, 3), { name: 'fable', out: 'above your limit' }] }).alt,
    'The models, the strongest first. Fable: above your limit. Opus: builds, designs, reviews. Sonnet: full lists, rules, clear briefs. Haiku: finding one thing, running checks.')
  assert.match(map(BOARD.agents).source, /prefers-reduced-motion:reduce/)
  assert.doesNotMatch(map([DONE, FAILED]).source, /animation/)
  assert.equal(map([DONE, { ...WORKING, usd: 9 }]).source, map([DONE, WORKING]).source)
  assert.match(map([DONE, FAILED]).source, /\$0\.061/)
  const odd = map([agent('x', { model: 'a"b<c' })], { ...VIEW, rungs: [{ name: 'a"b<c' }] })
  assert.doesNotMatch(odd.source, /a"b|b<c/)
  assert.ok(mapOf(ladderOf(VIEW, Array.from({ length: 30 }, (_, at) => agent(`${at}`, { call: 't2', model: 'sonnet' }))), 640).source.length < 131_072)
})

const ENTITY = '&(?:amp|lt|gt|quot|apos|#\\d+|#x[\\da-fA-F]+);'
const [MARKUP, ENTITIES] = [new RegExp(`<(/?)([a-zA-Z][\\w.-]*)((?:\\s+[a-zA-Z][\\w.-]*="(?:[^<&"]|${ENTITY})*")*)\\s*(/?)>|(?:[^<&]|${ENTITY})+`, 'y'), new RegExp(ENTITY, 'g')]
const letterOf = (entity: string): string => ({ amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" })[entity.slice(1, -1)] ?? String.fromCodePoint(Number(entity.slice(2, -1).replace(/^x/i, '0x')))
/** The texts of a picture as an XML parser reads them, for an app draws no picture that one turns down. Node has none, so this one knows what a drawing uses. */
function parsed(source: string): string[] {
  const [open, texts]: [string[], string[]] = [[], []]
  for (MARKUP.lastIndex = 0; MARKUP.lastIndex < source.length;) {
    const at = MARKUP.lastIndex
    const found = MARKUP.exec(source)
    assert.ok(found, `no XML from here: ${source.slice(at, at + 80)}`)
    const [whole, isEnd, tag, attributes = '', isEmpty] = found
    const read = whole.replace(ENTITIES, letterOf)
    assert.doesNotMatch(read, /[^\t\n\r\x20-\ud7ff\ue000-\ufffd\u{10000}-\u{10ffff}]/u, `a letter XML has no place for: ${JSON.stringify(whole)}`)
    assert.ok(open.length || (!at && tag && !isEnd), `outside the picture: ${whole}`)
    const names = [...attributes.matchAll(/([\w.-]+)="/g)].map(([, name]) => name)
    assert.equal(new Set(names).size, names.length, whole)
    if (!tag && open.at(-1) === 'text') texts.push(read)
    if (tag && isEnd) assert.equal(open.pop(), tag, whole)
    if (tag && !isEnd && !isEmpty) open.push(tag)
  }
  assert.deepEqual(open, [])
  return texts
}

test('every picture is one an XML parser takes, whatever name, sum or state stands in it, and says each as it is', () => {
  assert.deepEqual(parsed('<svg a="1&#38;"><text x="1">a &lt; b</text></svg>'), ['a < b'])
  for (const broken of ['<svg><text>a < b</text></svg>', '<svg><text>a & b</text></svg>', '<svg><text>a</svg></text>', '<svg a="1" a="2"/>', '<svg a="<"/>', '<svg>\u0007</svg>', '<svg>&#7;</svg>', '<svg/><svg/>', '<svg>']) assert.throws(() => parsed(broken), broken)
  // Each odd name beside what of it can be drawn: XML has no way to write most control letters, or half of an emoji.
  const names = [['haiku'], ['a"b<c'], ['</b>&#7;'], ["it's <i>"], ['\u6a21\u578b-5'], ['\u{1f680} fast'], ['x\u0000y\u001b[31m\u0007', 'xy[31m'], ['cut\ud83d', 'cut'], ['\uffff-1', '-1']].map(([name, drawn = name]) => [name!, drawn!] as const)
  const sums = [0, 0.0004, 0.0421, 0.9996, 7, 1234.5]
  const states = ['running', 'completed', 'failed', 'killed', 'waiting', 'ended']
  for (const state of states) for (const [name] of names) for (const picture of [stateIcon(stateOf(state), name), modelIcon(name)]) parsed(picture)
  for (const width of [220, 280, 420, 940]) for (const [at, [name, drawn]] of names.entries()) {
    const other = names[(at + 1) % names.length]![0]
    const view = { ...VIEW, rungs: [{ name, work: `work & ${name}` }, { name: 'opus', out: `<out> ${other}` }], routes: { t1: { model: name, was: 'opus' } } }
    const idle = parsed(mapOf(ladderOf(view, []), width).source)
    assert.ok(idle.includes(drawn === 'haiku' ? 'Haiku' : drawn) && idle.join(' ').includes('work & ') && idle.join(' ').includes('<out>'), `${width}: ${JSON.stringify(idle)}`)
    for (const status of states) for (const usd of sums) for (const isOpen of [false, true]) {
      const said = parsed(mapOf(ladderOf(view, [agent('a', { call: 't1', model: name, status, usd, ms: 1 }), ...(isOpen ? [agent('b', { model: name, ms: 1 })] : [])]), width).source)
      if (width >= 420 && status !== 'running' && usd && !isOpen) assert.ok(said.includes(money(usd)), `${name}, ${usd}: ${JSON.stringify(said)}`)
    }
  }
})

test('the map draws the way of each agent that was moved, from the model it came from to the one it ran on, and of no other', () => {
  const ways = (agents: Agent[]) => [...mapOf(ladderOf(VIEW, agents), 420).source.matchAll(/<path class="(\w*)" d="M(\d+) (\d+)V(\d+)" stroke="#FFB23E"/g)].map(([, kind, , from, to]) => [kind, Number(from), Number(to)])
  const [opus, sonnet] = [59, 93] // each model's line, from the top
  assert.deepEqual(ways(BOARD.agents), [['', opus + 4, sonnet - 9], ['way', sonnet - 4, opus + 9]], 'the failed one down to Sonnet, and the one at work up to Opus')
  assert.deepEqual(ways([DONE]), [])
})

test('a model\'s words give way to its rail where the way of an agent crosses them, also between its two ends, in the map and in a terminal', () => {
  const ladder = (model: string, was: string, ...out: string[]) => ladderOf({ ...VIEW, rungs: RUNGS.map(({ name }) => ({ name, ...(out.includes(name) ? { out: `no ${name}` } : {}) })), routes: { t1: { model, was } } }, [{ ...DONE, model }])
  for (const [[model, was, ...out], left] of [[['sonnet', 'fable', 'fable', 'opus', 'haiku'], ['haiku']], [['fable', 'haiku', 'opus', 'sonnet'], []], [['haiku', 'opus', 'sonnet', 'fable'], ['fable']], [['sonnet', 'opus', 'fable', 'opus'], ['fable']]] as const) {
    const drawn = ladder(model, was, ...out)
    const rows = (['bars', 'plain'] as const).map(manner => lines(ladderLines(drawn, 60, manner)))
    const words = [mapOf(drawn, 420).source, ...rows.map(texts => texts.join('\n'))].map(text => [...text.matchAll(/\bno (\w+)/g)].map(([, name]) => name))
    assert.deepEqual(words, [left, left, left], rows[0]!.join('\n'))
  }
  assert.deepEqual(lines(ladderLines(ladder('haiku', 'opus', 'sonnet'), 24, 'bars')).slice(1).map(line => line.slice(10, 17)), ['───┬───', '╌╌╌│╌╌╌', '───✓───'], 'one unbroken way')
})

test('the mark of a model fills as many bars as the model is strong', () => {
  assert.deepEqual(FAMILIES.map(name => [...modelIcon(name).matchAll(/fill="(#\w+)"/g)].filter(([, color]) => color !== '#8A8F98').length), [1, 2, 3, 4])
})

test('an app\'s narrowest map has room for its words and for each mark, and counts the agents it has no room to draw', () => {
  const many = Array.from({ length: 40 }, (_, at) => agent(`${at}`, { call: at < 20 ? 't1' : 't2', model: at < 20 ? 'haiku' : 'sonnet' }))
  const { source, alt } = mapOf(ladderOf(VIEW, many), 320)
  const marks = (drawn: string): (readonly [number, number])[] => [...drawn.matchAll(/<g transform="translate\((\d+) (\d+)\)">/g)].map(([, x, y]) => [Number(x), Number(y)] as const)
  const few = marks(mapOf(ladderOf(VIEW, many.slice(0, 8)), 320).source)
  assert.ok(few.length === 8 && few.every(([x], at) => !at || x - few[at - 1]![0] >= 13), JSON.stringify(few))
  const shares = [...source.matchAll(/height="6" rx="3"/g)].length
  assert.deepEqual([marks(source), shares], [[], 2], 'where not all have room each rung shows its share')
  assert.equal(marks(mapOf(ladderOf(VIEW, [...many, WORKING]), 320).source).length, 1, 'and one at work keeps its mark')
  assert.match(source, />20<\/text>[^]*>20<\/text>/)
  assert.match(alt, /Sonnet: 20 done, 20 moved from Opus\. Haiku: 20 done\.$/)
  const board = { ...BOARD, agents: [DONE, FAILED] }
  // A side bar of VS Code as it opens has 29 columns for the pane, two of them its own padding.
  const maps = [24, 29, 40, 120].map(columns => all(appPane(kit(), shown({ manner: 'app', board }), 'vscode', columns), 'Svg').find(({ props }) => props.alt.startsWith('Where'))!.props)
  assert.deepEqual(maps.map(({ source }) => /^<svg [^>]*? width="(\d+)"/.exec(source)![1]), ['220', '220', '300', '940'])
  assert.ok(maps.every(({ width }) => width === 2000), 'an app shrinks it to the pane, as wide as the cards under it')
  assert.deepEqual(maps.map(({ source }) => source.includes('$0.061')), [false, false, true, true], 'a narrow one leaves the costs to the cards')
  assert.equal(new Set(maps.map(({ alt }) => alt)).size, 1, 'and says them all the same')
  const out = mapOf(ladderOf({ ...VIEW, rungs: [...RUNGS.slice(0, 3), { name: 'fable', out: 'above your limit' }] }, []), 320).source
  assert.match(out, /<g opacity=".7">(?:(?!<\/g>)[^])*Fable<\/text><\/g><text [^>]*>above your limit</, 'only the mark and the name are faint')
})

const HOUR = 3_600_000
const at = (hour: number, minute = 0): number => new Date(2026, 11, 28, hour, minute).getTime()
const over = (id: string, end: number, more: Partial<Agent> = {}): Agent => agent(id, { started: end - 600_000, ms: 600_000, usd: 1, ...more })

test('the list has those at work first, then the failed until they were seen, then the others by when they ended', () => {
  const agents = [over('early start, late end', at(15, 50), { started: at(9), ms: at(15, 50) - at(9) }), over('failed', at(10), { status: 'failed' }), over('stopped', at(11), { status: 'killed' }), over('done', at(15)), agent('waits', { status: 'waiting' }), agent('works', { status: 'running', started: at(8) })]
  const ids = (seen?: string[]): string[] => Object.values(sortedOut(agents, seen)).flat().map(({ id }) => id)
  assert.deepEqual(ids(), ['works', 'waits', 'stopped', 'failed', 'early start, late end', 'done'])
  const failed = agents[1]!
  assert.deepEqual(ids([sightOf(failed)]), ['works', 'waits', 'stopped', 'early start, late end', 'done', 'failed'])
  assert.notEqual(sightOf({ ...failed, ms: 900_000 }), sightOf(failed), 'one that went on and failed again is new')
})

test('what has no row stands in a group for its hour, or for its day where that is longer ago, and each agent is in one of them', () => {
  const now = at(16, 20)
  const ended = [over('a', at(16, 5)), over('b', at(15, 59)), over('c', at(15), { status: 'failed', usd: undefined }), over('d', at(4, 30)), over('e', at(5)), agent('f')]
  const past: Past[] = [{ at: at(15), status: 'completed', model: 'opus', count: 4, usd: 2 }, { at: at(4), status: 'completed', count: 2, usd: 1 }, { at: at(23) - 24 * HOUR, status: 'killed', count: 3, usd: 1 }, { status: 'ended', count: 1, usd: 0 }]
  const groups = groupsOf(ended, past, now)
  const said = groups.map(group => [whenOf(group), group.states.map(({ state, count }) => `${count} ${state}`).join(' '), group.cost])
  assert.deepEqual(said, [
    ['16:00 to 17:00', '1 done', '$1.00'], ['15:00 to 16:00', '1 failed 5 done', 'at least $3.00'], ['05:00 to 06:00', '1 done', '$1.00'],
    ['28 December, before 05:00', '3 done', '$2.00'], ['27 December', '3 stopped', '$1.00'], ['Earlier', '1 done 1 ended', said.at(-1)![2]],
  ])
  assert.equal(whenOf(groupsOf([over('b', at(15, 10))], [], now, at(15, 40))[0]!), '15:00 to 15:40', 'the others of that hour have rows')
  assert.equal(whenOf(groupsOf([over('b', at(15))], [], now, at(15) + 20_000)[0]!), '15:00', 'one minute is no span')
  assert.equal(whenOf(groupsOf([], [{ at: at(15), status: 'completed', count: 1, usd: 1 }], now, at(14, 30))[0]!), '15:00 to 16:00', 'an hour that began after the last row ended')
  assert.equal(new Set(groups.map(({ key }) => key)).size, groups.length)
  assert.equal(groups.reduce((sum, { count }) => sum + count, 0), 16)
})

test('an open group has the agents of its hour, also those the board only counts', () => {
  const now = at(16, 20)
  const row = over('gone', at(15, 30), { call: 't9' })
  const gone: Gone[] = [{ row, past: { at: at(15), status: 'completed', count: 1, usd: 1 }, route: { model: 'opus' } }, { row: over('other', at(14)), past: { at: at(14), status: 'completed', count: 1, usd: 1 } }]
  const [group] = groupsOf([over('b', at(15, 59))], gone.map(({ past }) => past), now)
  assert.deepEqual(within(group!, gone, now).map(({ id }) => id), ['b', 'gone'])
  assert.deepEqual(goneRoutes(gone), { t9: { model: 'opus' } })
  const { groups } = listOf({ board: { agents: [], past: gone.map(({ past }) => past) }, now }, 5)
  assert.deepEqual(groups.map(({ count }) => count), [1, 1])
})

test('a press opens a group in its place, and puts the failed away', async () => {
  const pressed: unknown[] = []
  const acts = { ...shown().acts, open: async (key: string, isDesktop?: boolean) => void pressed.push(isDesktop ? `${key} in the desktop app` : key), putAway: async (sights: readonly string[]) => void pressed.push(sights) }
  const agents = [...Array.from({ length: 28 }, (_, one) => over(`d${one}`, at(15) - one * 900_000, { name: `done ${one}` })), over('bad', at(9), { status: 'failed' })]
  const gone: Gone[] = [{ row: over('old', at(7, 30), { name: 'an old one' }), past: { at: at(7), status: 'completed', count: 1, usd: 1 } }]
  const board = { model: 'claude-opus-5-5', routing: true, agents, past: [...gone.map(({ past }) => past), { at: at(7), status: 'completed', count: 2, usd: 1 }] }
  const pane = (manner: Manner, more: Partial<Shown> = {}, rows = 40): Node => (manner === 'app' ? appPane(kit(), shown({ manner, acts, board, now: at(16), ...more }), 'desktop', 60, rows) : terminalPane(kit(), shown({ manner, acts, board, now: at(16), ...more }), 90, rows)) as unknown as Node
  for (const manner of ['bars', 'plain', 'spoken', 'app'] as const) {
    const [shut, open] = [pane(manner), pane(manner, { open: `hour-${at(7)}`, gone })]
    const button = (tree: Node): Node => all(tree, 'Button').find(({ props }) => props.key === `hour-${at(7)}`)!
    assert.ok(!said(shut).some(text => text.includes('an old one')) && said(open).some(text => text.includes('an old one')), manner)
    assert.ok(said(open).some(text => /^2 more/.test(text)), `${manner}: those with no row are counted`)
    const words = (tree: Node): string[] => all(tree, 'Button').filter(({ props }) => !String(props.key).startsWith('agent-')).map(({ props }) => props.key)
    assert.deepEqual(words(shut), words(open), 'nothing else moved')
    await button(open).props.onPress()
    await all(shut, 'Button').find(({ props }) => props.key === 'seen')!.props.onPress()
  }
  assert.deepEqual([...new Set(pressed.map(String))], [`hour-${at(7)}`, sightOf(agents.at(-1)!), `hour-${at(7)} in the desktop app`])
  assert.ok(!all(pane('bars', { seen: [sightOf(agents.at(-1)!)] }), 'Button').some(({ props }) => props.key === 'seen'), 'with none left there is nothing to put away')
})

test('an app that has few rows shows the agents before the map, those at work and the failed first', () => {
  const agents = [...Array.from({ length: 20 }, (_, at) => agent(`d${at}`, { name: `done ${at}`, started: NOW - 90_000 + at, ms: 1000 })), FAILED, WORKING]
  const drawn = (rows?: number): string[] => said(appPane(kit(), shown({ manner: 'app', now: NOW, board: { ...BOARD, agents } }), 'vscode', 28, rows))
  const at = (rows: number | undefined, ...texts: string[]): number[] => texts.map(text => drawn(rows).findIndex(one => one.includes(text)))
  for (const [rows, order] of [[12, ['This session', '1 working', 'fix it again', 'fix the flaky test', 'done 19', '(Where the agents ran']], [38, ['This session', '1 working', '(Where the agents ran', 'fix it again', 'fix the flaky test', 'done 19']]] as const) {
    const places = at(rows, ...order)
    assert.ok(places.every((place, one) => place >= 0 && (!one || place > places[one - 1]!)), `${rows}: ${places}`)
  }
  assert.deepEqual([12, 38, undefined].map(rows => drawn(rows).filter(text => /^done \d/.test(text)).length), [3, 8, 8])
  assert.deepEqual(drawn(12).filter(text => /^\[▸/.test(text)).map(text => /: (\d+) done/.exec(text)![1]), ['17'])
})

test('a low pane of an app says of each agent only its model, minutes and cost, until it is unfolded', () => {
  const drawn = (rows: number, more: Partial<Shown> = {}): string => said(appPane(kit(), shown({ manner: 'app', ...more }), 'vscode', 28, rows)).join('\n')
  const [low, high, open] = [drawn(12), drawn(38), drawn(12, { unfolded: ALL })]
  assert.ok(low.includes('Opus 5.5 · 2m · $0.200') && !low.includes('a second try') && !low.includes('high effort'), low)
  for (const text of [high, open]) assert.ok(text.includes('a second try, one step up') && text.includes('high effort') && text.includes('2m 31s'), text)
})

test('an app keeps the failed apart from the others that are over, and Show details at the first heading', () => {
  const agents = [...Array.from({ length: 28 }, (_, at) => agent(`d${at}`, { name: `done ${at}`, started: NOW - 90_000 + at, ms: 1000 })), FAILED]
  for (const [board, keys] of [[agents, [['details', 'seen']]], [[...agents, WORKING], [['details'], ['seen']]]] as const) {
    const pane = appPane(kit(), shown({ manner: 'app', now: NOW, board: { ...BOARD, agents: [...board] } }), 'vscode')
    const buttons = all(pane, 'Box').map(one => below(one).filter(child => child?.type === 'Button').map(({ props }) => props.key)).filter(found => found.some(key => ['details', 'seen'].includes(key)))
    assert.deepEqual(buttons, keys)
    const section = all(pane, 'Box').filter(one => said(one).some(text => text === 'Failed or stopped')).at(-2)!
    assert.ok(said(section).includes('fix the flaky test') && !said(section).some(text => text.startsWith('done ')), said(section).join(' | '))
  }
})

test('a narrow pane of an app gives a name its card\'s whole width, and lets each row with a button in it wrap', () => {
  const view = { ...VIEW, rungs: RUNGS.map(one => (one.name === 'haiku' ? { name: 'haiku', out: 'resting after failed calls', retry: true as const } : one)) }
  for (const surface of ['desktop', 'vscode', 'mobile'] as const) {
    const [narrow, wide] = [28, 52].map(columns => appPane(kit(), shown({ manner: 'app', view }), surface, columns))
    const rowOf = (pane: any, name: string): Node => all(pane, 'Box').find(one => one.props.flexDirection !== 'column' && below(one).length > 0 && said(one)[0] === name && one.props.alignItems)!
    assert.deepEqual([said(rowOf(narrow, 'fix the flaky test')), said(rowOf(wide, 'fix the flaky test'))], [['fix the flaky test', 'failed'], ['fix the flaky test', 'failed', '1m 37s', '$0.061']])
    assert.deepEqual([narrow, wide].map(pane => said(pane).find(line => line.startsWith('Sonnet 5.5 · from'))),
      ['Sonnet 5.5 · from Opus: your limit is Sonnet · medium effort · 1m 37s · $0.061', 'Sonnet 5.5 · from Opus: your limit is Sonnet · medium effort'])
    for (const label of ['Turn routing off', 'Retry Haiku']) {
      const row = all(narrow, 'Box').find(one => below(one).some(child => child.type === 'Button' && child.props.label === label))!
      assert.equal(row.props.flexWrap, 'wrap', `${surface}: ${label}`)
    }
  }
})

test('in the narrowest pane of an app a line breaks at any space of a card, and its marks and its state take no room beside the text', () => {
  const cardAt = (columns: number): Node => all(appPane(kit(), shown({ manner: 'app' }), 'vscode', columns), 'Box').find(({ props }) => props.key === 'card-a2')!
  const held = (columns: number): string[] => all(cardAt(columns), 'Text').flatMap(({ props }) => [props.children].flat()).filter(text => typeof text === 'string').flatMap(text => text.match(/\S+\u00a0[^\s·]\S*/g) ?? [])
  const rows = (columns: number): unknown[] => [cardAt(columns).props.flexDirection, all(cardAt(columns), 'Box').find(one => said(one)[0] === 'fix the flaky test' && one.props.alignItems)!.props.flexWrap]
  assert.deepEqual([20, 24].map(held), [[], ['medium\u00a0effort', '1m\u00a037s']])
  assert.deepEqual([20, 24].map(rows), [['column', 'wrap'], [undefined, 'nowrap']])
  const agents = all(appPane(kit(), shown({ manner: 'app' }), 'vscode', 20), 'Box').find(one => below(one).some(child => child.props?.label === 'Show details'))!
  assert.equal(agents.props.columnGap, 'md', 'without a gap VS Code moves a button after a text to the right, also on a line of its own')
  // Nor does a line above the cards hold words together, which would break before the comma or the dot after them.
  const heads = (columns: number, view: Routes): string[] => all(appPane(kit(), shown({ manner: 'app', view, board: { ...BOARD, on: 'claude-sonnet-5-6' } }), 'vscode', columns), 'Text').map(one => raw(one).join('')).filter(text => /^This session|^\d+\sdone|failed/.test(text))
  for (const view of [VIEW, { ...VIEW, cap: 'sonnet' }]) {
    assert.ok(heads(24, view).some(text => text.includes('medium\u00a0effort, this conversation: Sonnet 5.6')))
    assert.deepEqual(heads(20, view), heads(24, view).map(text => text.replace(/\u00a0(?!·)/g, ' ')))
  }
})

test('an app\'s map keeps its words inside, in as many lines as they need, beside the longest name', () => {
  const words = (width: number, names = FAMILIES) => [...mapOf(ladderOf({ ...VIEW, rungs: names.map((name, at) => ({ name, work: RUNGS[at]!.work! })) }, []), width).source
    .matchAll(/<text x="([\d.]+)" y="([\d.]+)" font-size="12.5"[^>]*>([^<]+)</g)].map(([, x, y, text]) => ({ x: Number(x), y: Number(y), text: text! }))
  assert.deepEqual(words(220).map(({ text }) => text), ['hours of work', 'alone', 'builds, designs,', 'reviews', 'full lists, rules,', 'clear briefs', 'finding one thing,', 'running checks'])
  assert.deepEqual(words(320).map(({ text }) => text), RUNGS.map(({ work }) => work).reverse())
  for (const width of [220, 260, 320, 640]) for (const { x, text } of words(width)) assert.ok(x + 6 * text.length <= width - 16, `${width}: ${text}`)
  assert.deepEqual([words(320).map(({ y }) => y), words(220).slice(0, 2).map(({ y }) => y)], [[29, 63, 97, 131], [22, 36]], 'level with the model they are of')
  for (const width of [220, 240, 260, 320]) for (const own of ['fable', 'corp-max', 'claude-opus-4-8', 'nightly-runs']) assert.ok(words(width, ['haiku', 'sonnet', 'opus', own]).every(({ y }, at, all) => !at || y - all[at - 1]!.y >= 14), `no line stands on another: ${width}, ${own}`)
  assert.ok(words(640, ['haiku', 'sonnet', 'a-gateway-model', 'fable'])[0]!.x > words(640)[0]!.x)
  for (const width of [220, 320, 640]) for (const long of ['team-large-2027', 'x'.repeat(100)]) {
    const { source, alt } = mapOf(ladderOf({ ...VIEW, rungs: [...RUNGS, { name: long, work: 'the rest' }] }, []), width)
    const name = parsed(source)[0]!
    assert.ok(name.endsWith('…') && 38 + 8 * name.length <= words(width, ['haiku', 'sonnet', 'opus', long])[0]!.x, `${width}: ${name}`)
    assert.ok(alt.includes(`${long}: the rest`), 'a reader that can\'t see it has the whole name')
  }
})

test('the pane in a terminal: the count, the ladder, each agent with what it runs on and why, and the buttons', () => {
  const drawn = inTerminal()
  assert.deepEqual(drawn.slice(0, 3), ['▁▃▅▇ Model Router', 'routing on', 'This session: ▅ Opus 5.5, medium effort'])
  for (const line of ['1 working · 1 failed · 1 done', '$0.265 est.', 'fix it again', '▅ Opus 5.5 · from Sonnet: a second try, one step up · high effort', 'fix the flaky test',
    'failed   1m 37s    $0.061', "Costs are Claude Code's own estimates.", '[turn routing off]', '[close]']) assert.ok(drawn.includes(line), `${line}\n\n${drawn.join('\n')}`)
  assert.ok(drawn.indexOf('fix it again') < drawn.indexOf('fix the flaky test'), 'those at work come first')
  assert.deepEqual(['fix it again', 'fix the flaky test'].map(name => drawn[drawn.indexOf(name) - 1]), ['●', '✗'], 'a mark beside the name, so a name that wraps keeps clear of it')
  assert.deepEqual(all(terminalPane(kit(), shown({ board: { ...BOARD, now: undefined } })), 'Client'), [], 'nothing moves once all have rested')
})

test('the pane in an app: the same facts, with the map as a picture and a card for each agent', () => {
  for (const surface of ['desktop', 'vscode', 'mobile'] as const) {
    const drawn = inApp({}, surface)
    for (const line of ['1 working · 1 failed · 1 done', '$0.265', 'This session: Opus 5.5, medium effort', '[Turn routing off]', 'fix it again', '2m 31s', 'failed',
      'Opus 5.5 · from Sonnet: a second try, one step up · high effort', "Costs are Claude Code's own estimates."]) assert.ok(drawn.includes(line), `${surface}: ${line}\n\n${drawn.join('\n')}`)
    assert.equal(drawn.filter(line => line.startsWith('(Where the agents ran.')).length, 1)
    assert.equal(drawn.includes('[Show details]'), surface !== 'desktop', 'the desktop app presses the card itself')
    assert.equal(all(appPane(kit(), shown({ manner: 'app' }), surface), 'Button').filter(({ props }) => props.key.startsWith('agent-')).length, surface === 'desktop' ? 3 : 0, 'the others would draw no card inside a button')
  }
  const label = (unfolded: string): string => inApp({ unfolded }, 'vscode').find(line => line.endsWith('details]'))!
  assert.deepEqual([label('a1'), label('all')], ['[Show details]', '[Hide details]'], 'one agent that a terminal unfolded is not all of them')
  const pressed: string[] = []
  const pane = appPane(kit(), shown({ manner: 'app', acts: { ...shown().acts, unfold: async id => { pressed.push(id) } } }), 'vscode')
  for (const { props } of all(pane, 'Button').filter(({ props }) => props.key === 'details')) props.onPress()
  assert.deepEqual(pressed, ['all'])
})

test('an agent is shown at the effort its requests carry, not the one its call went out at', () => {
  const board = { ...BOARD, agents: [{ ...DONE, effort: 'low' }] }
  assert.ok(inTerminal({ board }).includes('▁ Haiku 5.5 · it only finds and reads · low effort') && inApp({ board }).includes('Haiku 5.5 · it only finds and reads · low effort'))
})

test('a pane is drawn for its own width and not the window\'s, and an answer for the window\'s', async () => {
  const { $ } = engine({ routes: VIEW, board: BOARD })
  const draw = (surface: string) => drawPane($, { surface, viewport: { columns: 200 }, props: { bodyColumns: 45 } } as any, shown().acts, () => {})
  assert.equal(all(await draw('terminal'), 'Client')[0]!.props.width, 40)
  assert.match(all(await draw('vscode'), 'Svg')[0]!.props.source, /^<svg [^>]* width="340"/)
  const low = async (bodyRows: number) => said(await drawPane($, { surface: 'terminal', props: { bodyColumns: 100, scroll: { offset: 0, bodyRows } } } as any, shown().acts, () => {}))
  assert.deepEqual([await low(6), await low(40)], [inTerminal({}, 100, 6), inTerminal({}, 100, 40)], 'and for its own rows')
  assert.notDeepEqual(await low(6), await low(40))
  const text = '| Agent | Ran on | Est. cost |\n| :- | :- | -: |\n| general-purpose | claude-opus-5-6 x2 | $0.26 |'
  const answer = async (columns: number) => said(await drawAnswer($, { surface: 'terminal', viewport: { columns }, props: { text } } as any)).slice(1)
  assert.deepEqual([(await answer(36))[0], (await answer(80))[0]], ['general-purpose', 'Agent'], 'in columns only where they have room')
})

test('an agent unfolds to what it is doing, the full reason and its size', () => {
  assert.deepEqual(moreOf(WORKING, shown()), ['Now: Reading the fixtures', 'general-purpose, 21.9k tokens in use'])
  assert.deepEqual(moreOf(DONE, shown()), ['Explore only finds, so it runs on haiku.'])
  const why = (reason: string): string => moreOf(DONE, shown({ view: { ...VIEW, routes: { t1: { model: 'opus', reason } } } }))[0]!
  assert.equal(why('no model is named, and your `unnamed` setting runs such a call on sonnet'), 'No model is named, and your unnamed setting runs such a call on sonnet.', 'the pane draws no Markdown')
  assert.equal(why('the call names a model; raised to the floor the user set (opus), inside the bound, opus'), 'The call names a model; raised to the min_tier you set (opus).')
  assert.equal(why("haiku is below the min_tier the user set (sonnet), so it runs on sonnet, the next one up, inside the bound, opus, which the user's own rule sets"), 'Haiku is below the min_tier you set (sonnet), so it runs on sonnet, the next one up, no higher than opus, which your own rule sets.')
  const has = (unfolded: string, drawn: (more: Partial<Shown>) => string[]): boolean[] => ['Now: Reading the fixtures', 'Explore only finds, so it runs on haiku.'].map(line => drawn({ unfolded }).includes(line))
  assert.deepEqual([has('a3', inTerminal), has('a1', inApp), has('all', inApp), has('zz', inTerminal)], [[true, false], [false, true], [true, true], [false, false]])
  const pressed: string[] = []
  const acts = { ...shown().acts, unfold: async (id: string) => { pressed.push(id) } }
  for (const tree of [terminalPane(kit(), shown({ acts })), terminalPane(kit(), shown({ acts }), 100, 6), appPane(kit(), shown({ acts, manner: 'app' }), 'desktop')]) all(tree, 'Button').find(({ props }) => props.key === 'agent-a2')!.props.onPress()
  assert.deepEqual(pressed, ['a2', 'a2', 'a2'], 'a press unfolds the one it is on')
})

test('a pane with no agent yet says what will happen, and makes no number up', () => {
  for (const drawn of [inTerminal({ board: { agents: [] } }), inTerminal({ view: undefined, board: undefined }), inTerminal({ view: undefined, board: undefined }, 40, 6), inApp({ board: { agents: [] } }), inApp({ view: undefined, board: undefined })]) {
    assert.ok(drawn.includes('No agent has started since this session was opened. When Claude starts one, it shows here with the model it runs on.'), drawn.join('\n'))
    assert.doesNotMatch(drawn.join('\n'), /\$|%|undefined|null|NaN/)
  }
  const pictures = (view?: Routes): number => all(appPane(kit(), shown({ manner: 'app', view, board: undefined }), 'desktop'), 'Svg').length
  assert.deepEqual([pictures(), pictures(VIEW)], [0, 1], 'no empty map before the first model is known')
})

test('with routing off the pane says so and offers to turn it on', () => {
  const off = { board: { ...BOARD, routing: false } }
  const said = 'Routing is off: the router leaves the model of each agent as it is.'
  assert.ok(inTerminal(off).includes('routing off') && inTerminal(off).includes('[turn routing on]') && inTerminal(off).includes(said))
  for (let columns = 24; columns <= 40; columns++) assert.ok(inTerminal(off, columns, 6).some(line => line.includes('routing off')), `${columns}`)
  assert.ok(inTerminal({ board: { ...off.board, agents: [DONE] } }, 76, 5).includes(said), 'in a low pane too, where it has room')
  assert.ok(inApp(off).includes('[Turn routing on]') && inApp(off).includes(said))
  const none = { board: { routing: false, agents: [] } }
  for (const drawn of [inTerminal(none), inTerminal(none, 40, 6), inApp(none)]) assert.ok(!drawn.some(line => line.startsWith('No agent has started')), 'none that starts would show')
  for (const drawn of [inTerminal(off), inApp(off)]) assert.ok(drawn.indexOf(said) < drawn.findIndex(line => line.endsWith('fix it again')), 'over the agents, where it is seen')
  const variant = (more: Partial<Shown>): unknown => all(appPane(kit(), shown({ manner: 'app', ...more }), 'desktop'), 'Button').find(({ props }) => props.key === 'route')!.props.variant
  assert.deepEqual([variant({}), variant(off)], [undefined, 'primary'])
})

test('the lowest pane with no agent says in one short row what the whole one says, and that the limits are off', () => {
  const none = (routing: boolean, view: Routes = VIEW) => ({ view, board: { routing, agents: [] } })
  const capped = { ...VIEW, cap: 'sonnet' }
  // A window of 80 columns and 14 rows leaves the pane two of them.
  for (const [more, says] of [[none(true), 'No agents yet'], [none(true, capped), 'No agents yet'], [none(false), 'Routing is off.'], [none(false, capped), 'Routing is off, and so are your limits.'], [none(false, { ...VIEW, floor: 'opus' }), 'Routing is off, and so are your limits.']] as const) {
    for (const columns of [44, 60, 70]) assert.equal(inTerminal(more, columns, 2).slice(1).filter(line => line !== '!' && !line.startsWith('routing o')).join(), says, `${columns}`)
  }
  assert.ok(inTerminal(none(false, capped), 76, 5).join(' ').includes("Your limits don't hold until it is on again."), 'where there is room it is all there')
  const blocked = inTerminal({ board: { routing: true, blocked: 'each has to run on Opus, above your limit. Unset CLAUDE_CODE_SUBAGENT_MODEL_FORCE, or change max_tier', agents: [] } }, 76, 2).join(' ')
  assert.match(blocked, /each has to run on Opus/)
  // Where the reason has no room, Claude Code would cut it off in the middle.
  for (const [columns, rows] of [[56, 2], [36, 2], [28, 3]] as const) {
    const lines = inTerminal({ board: { routing: true, blocked: 'each has to run on Opus, above your limit. Unset CLAUDE_CODE_SUBAGENT_MODEL_FORCE, or change max_tier', agents: [] } }, columns, rows)
    assert.deepEqual([lines.some(line => line.includes('no agent can start')), lines.at(-1)], [true, '/model-router says why'], `${columns}x${rows}`)
  }
})

test('the pane says which limit holds where the two cross, unless the routing is off', async () => {
  const { $, did } = engine()
  await publish($, desk(), given({ cap: 'haiku', floorIgnored: 'opus' }))
  const view = did.sets.map(([, value]) => value).find(value => 'rungs' in value)
  assert.deepEqual([view.cap, view.floor, view.ignored], ['haiku', undefined, 'opus'])
  assert.deepEqual(notices(shown({ view })), ['Your minimum, Opus, is stronger than your limit, Haiku, so only the limit holds. Change max_tier or min_tier.'])
  assert.ok(inTerminal({ view, board: { routing: true, agents: [] } }, 60, 40).join(' ').includes('so only the limit holds.'))
  assert.equal(notices(shown({ view, board: { routing: false, agents: [] } })).join().includes('holds. Change'), false)
})

test('with routing off no limit is shown as one that holds', () => {
  const [off, view] = [{ board: { ...BOARD, routing: false } }, { ...VIEW, cap: 'opus', floor: 'sonnet' }]
  assert.equal(textOf(sessionParts(shown({ ...off, view }))), 'This session: ▅ Opus 5.5, medium effort')
  assert.deepEqual(notices(shown({ ...off, view })), ["Routing is off: the router leaves the model of each agent as it is. Your limits don't hold until it is on again."])
  assert.deepEqual(notices(shown({ ...off, view: { ...VIEW, floor: 'sonnet' } })), notices(shown({ ...off, view })), 'a minimum alone is a limit too')
  const setup = (mode: string): any => ({ reg: { data: { models: new Map(FAMILIES.map((name, strength) => [name, { name, strength }])) }, has: () => true }, permitted: () => new Set(['haiku', 'opus', 'fable']), input: { options: { mode, cap: 'opus', floor: 'opus' } } })
  assert.deepEqual(rungsOf(setup('off'), {} as any, { opus: { until: NOW + 1 } } as any, NOW), [{ name: 'haiku' }, { name: 'sonnet', out: 'not allowed here' }, { name: 'opus' }, { name: 'fable' }])
})

test('where every call is refused, the pane and the line say that no agent can start, and why, in place of what will show here', async () => {
  const board: Board = { routing: true, blocked: 'each has to run on Opus, above your limit. Unset CLAUDE_CODE_SUBAGENT_MODEL_FORCE, or change max_tier', agents: [] }
  const said = 'No agent can start: each has to run on Opus, above your limit. Unset CLAUDE_CODE_SUBAGENT_MODEL_FORCE, or change max_tier.'
  const drawn = [...[[100, 40], [40, 40], [40, 12], [40, 6]].map(([columns, rows]) => inTerminal({ board }, columns, rows)), inTerminal({ board, manner: 'spoken' }), ...(['desktop', 'vscode', 'mobile'] as const).map(surface => inApp({ board }, surface))]
  for (const [at, texts] of drawn.entries()) {
    // The lowest one has room for the cause alone.
    assert.deepEqual([texts.filter(text => text === (at === 3 ? 'No agent can start: each has to run on Opus, above your limit.' : said)).length, texts.some(text => text.includes('routing on') || text.includes('it shows here'))], [1, false], texts.join('\n'))
  }
  assert.ok(inTerminal({ board: { ...BOARD, blocked: board.blocked! } }).includes(said), 'also over agents that started before')
  const line = (agents: Agent[], manner: Manner): string => textOf(statusParts({ ...board, agents }, manner))
  assert.deepEqual([line([], 'app'), line([DONE], 'app'), line([], 'bars')], ['no agent can start', 'no agent can start · $0.004 est. · 1 done', 'no agent can start'])
  assert.equal(statusParts({ ...board, routing: false }, 'app')[0]!.text, 'routing off')
  const [state, mine] = [{} as Record<string, any>, desk()]
  const { $ } = engine(state)
  await publish($, mine, given({ blocked: 'x' }))
  assert.equal(state.board.blocked, 'x')
  // The agents are read again before the draw that a switch brings.
  await snapshot($, { ...mine, routing: () => false })
  assert.deepEqual([state.board.routing, 'blocked' in state.board], [false, false])
  await publish($, mine, given())
  assert.equal('blocked' in state.board, false)
})

test('no agent is said to be able to start only where the router refuses every call, on any machine', () => {
  const says = (session: string, options = {}, env: Record<string, string> = {}, policy: object = {}, sources: object = {}, user: object = {}): string | undefined => {
    const world = worldOf({ files: { shipped, user }, options, env: new Map(Object.entries(env)), now: NOW, marks: {}, settings: { policy, user: {}, project: {}, local: {}, flag: {}, ...sources } })
    return blockOf(new Setup(world.from({ parent: session, nested: false, sessionModel: session })), aroundOf(begin(options), world), {}, NOW)
  }
  const force = (model: string) => ({ CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', CLAUDE_CODE_SUBAGENT_MODEL: model })
  assert.deepEqual([says('claude-opus-5-6'), says('claude-opus-5-6', { max_tier: 'sonnet' }), says('claude-opus-5-6', { max_tier: 'sonnet' }, force('haiku'))], [undefined, undefined, undefined])
  assert.equal(says('claude-opus-5-6', { max_tier: 'sonnet' }, force('opus')), 'each has to run on Opus, above your limit. Unset CLAUDE_CODE_SUBAGENT_MODEL_FORCE, or change max_tier')
  assert.equal(says('claude-opus-5-6', { min_tier: 'sonnet' }, force('haiku')), 'each has to run on Haiku, below your minimum. Unset CLAUDE_CODE_SUBAGENT_MODEL_FORCE, or change min_tier')
  assert.equal(says('claude-opus-5-6', { max_tier: 'sonnet' }, force('opus'), {}, {}, { agents: { fork: { level: 'lookup' } } }), 'each has to run on Opus, above your limit. Unset CLAUDE_CODE_SUBAGENT_MODEL_FORCE, or change max_tier', 'a fork is left out, also where a rule names it')
  assert.equal(says('claude-haiku-5-5', { min_tier: 'sonnet' }, force('gpt-5'), { availableModels: ['opus'] }), 'each has to run on Haiku, below your minimum. Unset CLAUDE_CODE_SUBAGENT_MODEL_FORCE, or change min_tier', 'as the refusal says')
  assert.equal(says('claude-opus-5-6', { max_tier: 'sonnet' }, force('gpt-5'), {}, { project: { env: force('gpt-5') } }), "each has to run on a model your limits don't know. Unset CLAUDE_CODE_SUBAGENT_MODEL_FORCE, or change max_tier")
  assert.equal(says('claude-opus-5-6', { max_tier: 'sonnet' }, {}, { availableModels: ['opus', 'fable'] }), 'no model inside your limits is allowed here. Change max_tier, or open another model in availableModels or deniedModels')
  assert.equal(says('claude-opus-5-6', { max_tier: 'sonnet', routing_mode: 'off' }, force('opus')), undefined)
  assert.equal(says('claude-opus-5-6', { max_tier: 'sonnet' }, {}, {}, { local: undefined }), "this folder's settings can't be read. Look at the settings files in its .claude folder")
  assert.equal(says('claude-opus-5-6', { max_tier: 'sonnet' }, force('opus'), {}, { local: undefined }), "this folder's settings can't be read. Look at the settings files in its .claude folder")
  const denied = { deniedModels: ['sonnet', 'haiku'] }
  assert.equal(says('claude-haiku-5-5', { max_tier: 'haiku' }, { CLAUDE_CODE_SUBAGENT_MODEL: 'mythos' }, denied), undefined, 'an agent whose file says inherit still starts')
  const COUNT = Number(process.env.SWEEP ?? 5000)
  let blocked = 0
  for (const { user, project, options, env, sources, sessionModel, switched, call } of cases(COUNT, Number(process.env.SEED ?? 5))) {
    const world = worldOf({ files: { shipped, user, project }, options, env: new Map(env), now: NOW, marks: {}, settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...sources }, switched })
    const setup = new Setup(world.from({ parent: sessionModel, nested: false, sessionModel }))
    const why = blockOf(setup, aroundOf(begin(options), world), {}, NOW)
    if (!why || call.agent === 'fork') continue
    blocked++
    assert.deepEqual(rungsOf(setup, aroundOf(begin(options), world), {}, NOW).filter(({ work }) => work), [], `${why}: the ladder promises no agent either`)
    assert.match(why, /^(each has to run on (Haiku|Sonnet|Opus|Fable), .*|each has to run on a model your .*|no model inside .*|this folder's settings .*)\. (Unset|Change|Open|Look at) /)
    for (const kind of ['subagent', 'teammate'] as const) {
      const { facts, decision } = routeCall(setup, { ...call, kind, last: null, ...world.around } as Parameters<typeof routeCall>[1])
      if (!facts.opened.size) assert.equal(decision.action, 'deny', `${why}; ${JSON.stringify(call)}: ${decision.reason}`)
    }
  }
  assert.ok(blocked > COUNT / 100, `${blocked}`)
})

test("in the narrowest side bar the cost goes below the counts, where beside them it would be cut", () => {
  const wrapOf = (columns: number): unknown => all(appPane(kit(), shown({ manner: 'app' }), 'vscode', columns), 'Box').find(({ props }) => props.alignItems === 'flex-end' && props.justifyContent === 'space-between')!.props.flexWrap
  assert.deepEqual([18, 23, 24, 52].map(wrapOf), ['wrap', 'wrap', 'nowrap', 'nowrap'])
  const failed = { ...BOARD, agents: BOARD.agents.map(one => ({ ...one, status: 'failed' })) }
  const buttons = all(appPane(kit(), shown({ manner: 'app', board: failed }), 'vscode', 18), 'Box').filter(({ props }) => below(props.children).some(({ props }) => props?.key === 'seen')).at(-1)!
  assert.deepEqual([buttons.props.flexWrap, buttons.props.flexShrink], ['wrap', undefined], 'Seen goes below Show details')
})

test('in an app the same stands above the buttons in each look and at each size, so that a second click meets the button again', () => {
  const many = { ...BOARD, agents: [WORKING, FAILED, DONE, ...Array.from({ length: 12 }, (_, at) => ({ ...DONE, id: `d${at}` }))] }
  for (const surface of ['desktop', 'vscode'] as const) for (const board of [BOARD, many, { ...BOARD, agents: [] }]) for (const columns of [18, 28, 52, 120]) for (const rows of [10, 45]) {
    const above = CHOICES.look.takes.map(name => {
      const drawn = JSON.stringify(appPane(kit(), shown({ manner: 'app', look: lookNamed(name), board }), surface, columns, rows))
      return drawn.slice(0, drawn.indexOf('"key":"route"'))
    })
    assert.equal(new Set(above).size, 1, `${surface}, ${board.agents.length} agents, ${columns} by ${rows}`)
  }
})

test("above VS Code's prompt the pane is as high as it can be there in each look, since it stands on its lower edge and a lower one would move the buttons", () => {
  const [HIGHEST, ROW] = [273, 19.4] // pixels, measured in VS Code: the most that the pane has there, and a row
  for (const name of CHOICES.look.takes) for (const board of [BOARD, { ...BOARD, agents: [] }]) {
    const least = (appPane(kit(), shown({ manner: 'app', look: lookNamed(name), board }), 'vscode', 90, 14) as any).props.minHeight * ROW
    assert.ok(least >= HIGHEST && least < HIGHEST + 0.5, `${name}: ${least}, and with more the pane would scroll for nothing`)
    assert.equal((appPane(kit(), shown({ manner: 'app', look: lookNamed(name), board }), 'desktop', 90, 14) as any).props.minHeight, undefined, 'the desktop app has it beside the chat')
  }
})

// VS Code 2.1.358 looks for this in the text of a picture and draws one that has it anew 30 times a second, whether anything moves or not.
const MOVES = /<animate|<set[\s/>]|animation(?:-[a-z-]{1,24})?\s*:(?!\s*none\b)/i
const moves = (pane: Node): string[] => all(pane, 'Svg').map(({ props }) => props.source as string).filter(source => MOVES.test(source))

test('in an app nothing moves for a person who asked Claude Code for less motion, under each look', () => {
  const board = { ...BOARD, now: NOW, agents: [{ ...WORKING, started: NOW - 100 }, FAILED, DONE] }
  for (const name of CHOICES.look.takes) for (const surface of ['desktop', 'vscode'] as const) {
    const pane = (more: Partial<Routes> = {}): Node => appPane(kit(), shown({ manner: 'app', look: lookNamed(name), view: { ...VIEW, ...more }, board }), surface, 52) as any
    assert.ok(moves(pane()).length, `${name} moves for others`)
    assert.deepEqual(moves(pane({ still: true })), [], name)
    const plain = (source: string): string => source.replace(/<style>.*?<\/style>|animation:[^;"]*/g, '')
    assert.deepEqual(all(pane({ still: true }), 'Svg').map(({ props }) => plain(props.source)), all(pane(), 'Svg').map(({ props }) => plain(props.source)), `${name} draws the same`)
  }
})

test('with more than eight agents at work in an app the marks of their cards stand still, since each takes the processor all the time', () => {
  const marks = (count: number, waiting = 0): number => {
    const agents = Array.from({ length: count + waiting }, (_, at) => ({ ...WORKING, id: `w${at}`, ...(at < count ? {} : { status: 'idle' }) }))
    return all(appPane(kit(), shown({ manner: 'app', board: { ...BOARD, agents } }), 'vscode', 52), 'Box').filter(({ props }) => String(props.key).startsWith('card-')).filter(card => moves(card).length).length
  }
  assert.deepEqual([1, 8, 9, 45].map(count => marks(count)), [1, 8, 0, 0])
  assert.equal(marks(1, 8), 1, 'one that waits takes nothing')
})

test('the button of an app that turns routing off stays where it is pressed, so a second press turns it on again', () => {
  const view = { ...VIEW, cap: 'opus', floor: 'sonnet' }
  for (const surface of ['desktop', 'vscode', 'mobile'] as const) for (const columns of [20, 28, 52]) {
    const [on, off] = [true, false].map(routing => all(appPane(kit(), shown({ manner: 'app', view, board: { ...BOARD, routing } }), surface, columns), 'Box').find(one => below(one).some(child => below(child).some(button => button.props?.key === 'route')))!)
    // A row wraps by the full length of its text, so the line starts small and grows into the room beside the button.
    for (const { props } of [on!, off!]) assert.deepEqual([props.flexWrap, props.children[0].props.width, props.children[0].props.flexGrow, props.children[0].props.flexShrink], ['wrap', 18, 1, 1])
    assert.deepEqual([on, off].map(said), ['off', 'on'].map(to => ['This session: Opus 5.5, medium effort · limit Opus · minimum Sonnet', `[Turn routing ${to}]`, '[Look: ladder]']), 'as long as before')
    const struck = (row: any): string => all(row, 'Text').filter(({ props }) => props.strikethrough).flatMap(said).join('')
    assert.deepEqual([on, off].map(struck), ['', 'limit Opusminimum Sonnet'], 'and none reads as one that holds')
  }
  const sent: string[] = []
  const acts = { ...shown().acts, route: async (to: string) => { sent.push(to) } }
  for (const routing of [true, false]) for (const tree of [terminalPane(kit(), shown({ acts, board: { ...BOARD, routing } })), ...(['desktop', 'vscode', 'mobile'] as const).map(surface => appPane(kit(), shown({ acts, manner: 'app', board: { ...BOARD, routing } }), surface))]) {
    all(tree, 'Button').find(({ props }) => props.key.startsWith('route'))!.props.onPress()
  }
  assert.deepEqual(sent, [...Array(4).fill('off'), ...Array(4).fill('auto')])
})

test('each open model says when it gets work, also one stronger than the session', () => {
  const says = (session: string, options = {}, env: Record<string, string> = {}, policy = {}, sources = {}): (string | undefined)[] => {
    const world = worldOf({ files: { shipped }, options, env: new Map(Object.entries(env)), now: NOW, marks: {}, settings: { policy, user: {}, project: {}, local: {}, flag: {}, ...sources } })
    return rungsOf(new Setup(world.from({ parent: session, nested: false, sessionModel: session })), aroundOf(begin(options), world), {}, NOW).map(({ work, out }) => out ?? work)
  }
  const [checks, brief, rest, named] = ['finding one thing, running checks', 'full lists, rules, clear briefs', 'agents no model is named for', 'when Claude names it']
  assert.deepEqual(says('claude-opus-5-6'), [checks, brief, 'design, review, research', named])
  assert.deepEqual(says('claude-fable-5-2'), RUNGS.map(({ work }) => work), 'what the drawings here are tested with')
  assert.deepEqual(says('claude-sonnet-5-6'), [checks, 'everything else', named, named])
  assert.deepEqual(says('claude-haiku-5-5', { max_tier: 'opus' }), [rest, `${named}, or a redo`, `${named}, or a redo`, 'above your limit'])
  const variable = { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet' }
  assert.deepEqual(says('claude-opus-5-6', {}, variable), [undefined, rest, named, named], 'Explore still runs on Haiku')
  assert.deepEqual(says('claude-opus-5-6', {}, { ...variable, CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }), [undefined, 'every agent', undefined, undefined])
  assert.deepEqual(says('claude-fable-5-2', {}, { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }), [undefined, undefined, undefined, 'every agent'])
  assert.deepEqual(says('claude-opus-5-6', {}, { CLAUDE_CODE_SUBAGENT_MODEL: 'my-gateway-name' }), Array(4).fill(undefined), 'nothing tells which model that is')
  // Outside the limits every agent is refused, except where managed settings name the model.
  const forced = { CLAUDE_CODE_SUBAGENT_MODEL: 'opus', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }
  assert.deepEqual(says('claude-opus-5-6', { max_tier: 'sonnet' }, forced), [undefined, undefined, 'above your limit', 'above your limit'])
  assert.deepEqual(says('claude-opus-5-6', { max_tier: 'sonnet' }, forced, { env: forced }), [undefined, undefined, 'every agent', 'above your limit'])
  assert.deepEqual(says('my-gateway-name'), [checks, brief, undefined, undefined])
  for (const [family, plain] of [['sonnet', 'claude-sonnet-5-6'], ['opus', 'claude-opus-5-6']] as const) assert.deepEqual(says('my-gateway-name', { session_family: family }), says(plain), family)
  // A project's settings that can't be read stop every agent under a limit, and none without one.
  assert.deepEqual(says('claude-opus-5-6', { max_tier: 'sonnet' }, {}, {}, { local: undefined }), [undefined, undefined, 'above your limit', 'above your limit'])
  assert.deepEqual(says('claude-opus-5-6', { min_tier: 'sonnet' }, {}, {}, { local: undefined }), ['below your minimum', undefined, undefined, undefined])
  assert.deepEqual(says('claude-opus-5-6', {}, {}, {}, { local: undefined }), says('claude-opus-5-6'))
})

test('a model that only the project ranks gets no work under a limit, and is not said to be past it', () => {
  const rungs = (options: object, project: object = { models: { nova: { strength: 2.5 } } }) => {
    const world = worldOf({ files: { shipped, project }, options: { ...options }, env: new Map(), now: NOW, marks: {}, settings: { policy: {}, user: {}, project: {}, local: {}, flag: {} } })
    return rungsOf(new Setup(world.from({ parent: 'claude-opus-5-6', nested: false, sessionModel: 'claude-opus-5-6' })), aroundOf(begin({ ...options }), world), {}, NOW)
  }
  const nova = (...given: Parameters<typeof rungs>) => rungs(...given).find(({ name }) => name === 'nova')
  assert.deepEqual([nova({ max_tier: 'opus' }), nova({ min_tier: 'sonnet' }), nova({})], [{ name: 'nova', out: 'not used while a limit is set' }, { name: 'nova', out: 'not used while a minimum is set' }, { name: 'nova' }])
  assert.deepEqual(nova({ max_tier: 'opus' }, { models: { nova: { strength: 5 } } }), { name: 'nova', out: 'not used while a limit is set' })
  const off = { max_tier: 'opus', routing_mode: 'off' }
  assert.deepEqual(nova(off), { name: 'nova' }, 'with routing off no limit holds')
  for (const options of [{}, { max_tier: 'opus' }, { min_tier: 'sonnet' }, off]) assert.deepEqual(rungs(options).map(({ name }) => name), ['haiku', 'sonnet', 'nova', 'opus', 'fable'], `by strength, used or not: ${JSON.stringify(options)}`)
})

test('a model that rests after failed calls is named, with a button that tries it again', async () => {
  let tried = 0
  const view = { ...VIEW, rungs: [...RUNGS.slice(0, 2), { name: 'opus', out: 'resting after failed calls', retry: true as const }, RUNGS[3]!] }
  assert.deepEqual(notices(shown({ view })), ['Opus rests after failed calls, so other models take the work.'])
  assert.deepEqual(notices(shown({ view, board: { routing: true, blocked: 'x', agents: [] } })), ['No agent can start: x.', 'Opus rests after failed calls.'])
  const both = { ...VIEW, rungs: RUNGS.map(one => (one.name === 'haiku' || one.name === 'opus' ? { name: one.name, out: 'resting after failed calls', retry: true as const } : one)) }
  assert.deepEqual(notices(shown({ view: both })), ['Haiku and Opus rest after failed calls, so other models take the work.'])
  assert.ok(inTerminal({ view: both }).includes('[retry Haiku, Opus]') && inApp({ view: both }).includes('[Retry Haiku, Opus]'))
  const acts = { ...shown().acts, retry: async () => { tried++ } }
  for (const tree of [terminalPane(kit(), shown({ view, acts })), appPane(kit(), shown({ view, acts, manner: 'app' }), 'desktop')]) await all(tree, 'Button').find(({ props }) => props.key === 'retry')!.props.onPress()
  assert.equal(tried, 2)
  assert.ok(inTerminal({ view }).includes('[retry Opus]') && inApp({ view }).includes('[Retry Opus]'))
  assert.ok(inTerminal({ view }, 100, 12).includes(notices(shown({ view }))[0]!), 'also in a short pane')
})

test('a model that failed is said to rest only where its calls go to others, and where none can take them it is said to get them still', () => {
  const says = (session: string, options: object, down: string[], env: Record<string, string> = {}): [string[], (string | undefined)[]] => {
    const marks: Marks = Object.fromEntries(down.map(name => [name, { until: NOW + 1, fails: 2, why: 'x' }]))
    const world = worldOf({ files: { shipped }, options: { ...options }, env: new Map(Object.entries(env)), now: NOW, marks, settings: { policy: {}, user: {}, project: {}, local: {}, flag: {} } })
    const [setup, about] = [new Setup(world.from({ parent: session, nested: false, sessionModel: session })), aroundOf(begin({ ...options }), world)]
    const rungs = rungsOf(setup, about, marks, NOW)
    for (const { name, out } of rungs.filter(({ retry }) => retry)) {
      const ends = [{}, ...FAMILIES.map(model => ({ model }))].map(toolInput => tried(setup, about, { toolInput }).decision).map(({ action, model, was }) => (action === 'deny' ? undefined : model ?? was))
      assert.equal(ends.includes(name), !out, `${session}, ${JSON.stringify(options)}: ${ends}`)
    }
    return [notices(shown({ view: { ...VIEW, rungs }, manner: 'spoken' })), rungs.map(({ work, out }) => out ?? work)]
  }
  const [opus, above, rests, named] = ['claude-opus-5-6', 'above your limit', 'resting after failed calls', 'when Claude names it']
  assert.deepEqual(says(opus, { max_tier: 'haiku' }, ['haiku']), [['Calls to Haiku failed. No other model can take them here, so agents still run on it.'], ['every agent', above, above, above]])
  assert.deepEqual(says(opus, { max_tier: 'sonnet' }, ['haiku', 'sonnet'])[0], ['Calls to Haiku and Sonnet failed. No other model can take them here, so agents still run on them.'])
  assert.deepEqual(says(opus, { max_tier: 'sonnet' }, ['haiku'])[0], ['Haiku rests after failed calls, so other models take the work.'])
  assert.deepEqual(says(opus, {}, ['haiku', 'sonnet', 'opus', 'fable']), [['Haiku, Sonnet and Fable rest after failed calls, so other models take the work.'], [rests, rests, 'design, review, research', rests]], 'never the session\'s own')
  assert.deepEqual(says(opus, {}, ['haiku', 'sonnet'], { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' })[0],
    ['Sonnet rests after failed calls, so other models take the work.', 'Calls to Haiku failed. No other model can take them here, so agents still run on it.'])
  assert.deepEqual(says('claude-haiku-5-5', {}, ['haiku']), [[], ['agents no model is named for', named, named, named]])
  const refused = { CLAUDE_CODE_SUBAGENT_MODEL: 'opus', CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }
  assert.deepEqual(says(opus, { max_tier: 'haiku' }, ['haiku'], refused)[1], [rests, above, above, above], 'none where every call is refused')
})

test('a pane with room for it says how its buttons are reached, and none of them takes a letter that is meant for the prompt', () => {
  const howIn = (columns: number): string | undefined => inTerminal({ board: { ...BOARD, agents: [DONE, WORKING] } }, columns).find(text => text.startsWith('Ctrl+X'))
  assert.deepEqual([87, 86, 75, 74].map(howIn), ['Ctrl+X, then Tab to a button', 'Ctrl+X, then Tab', 'Ctrl+X, then Tab', undefined])
  const view = { ...VIEW, rungs: [RUNGS[0]!, { name: 'sonnet', out: 'resting after failed calls', retry: true as const }] }
  for (const manner of ['bars', 'plain', 'spoken'] as const) for (const rows of [12, 40]) {
    const buttons = all(terminalPane(kit(), shown({ manner, view }), 80, rows), 'Button')
    assert.equal(buttons.length, manner === 'spoken' ? 7 : 8)
    assert.deepEqual(buttons.filter(({ props }) => props.hotkey || props.action || props.autoFocus), [])
  }
})

test('under a ladder that leaves the list a few rows, each agent is one line, and more of them show', () => {
  const [tight, free] = [18, 40].map(rows => inTerminal({}, 60, rows))
  const run = '▃ Sonnet 5.5 · from Opus: your limit is Sonnet · medium effort'
  assert.deepEqual([tight!.includes(run), free!.includes(run)], [false, true])
  assert.ok(tight!.includes('fix the flaky test') && tight!.some(line => line.startsWith('▇ Fable')))
  assert.ok(inTerminal({ unfolded: 'a2' }, 60, 18).includes(run), 'a press still shows why')
  const seven = Array.from({ length: 7 }, (_, at) => ({ ...FAILED, id: `f${at}`, name: 'port it' })) // as cards they would take 14 rows
  const list = all(terminalPane(kit(), shown({ board: { ...BOARD, now: undefined, agents: seven } }), 60, 18), 'Box').find(({ props }) => props.overflowY)!
  assert.deepEqual([below(list).length, sizeOf(list, 60).rows, said(list)[0]], [8, 8, 'Failed or stopped'])
})

test('in a pane with rows enough the counts wrap where they have no room beside the cost, so none is lost', () => {
  const pane = terminalPane(kit(), shown(), 40, 45)
  const row = all(pane, 'Box').find(({ props }) => props.justifyContent && said({ type: 'Box', props })[0] === '1 working · 1 failed · 1 done')!
  assert.deepEqual([said(row).at(-1), all(row, 'Text').find(({ props }) => props.wrap)!.props.wrap], ['$0.265 est.', 'wrap'])
})

test('in a pane of any size each agent has a row or is counted in a group, and those at work stand first', () => {
  const names = ['port it', 'fix the flaky test in the payment module', 'map', 'a very long description of the work that this one agent has to do, longer than any pane is wide']
  const many = Array.from({ length: 30 }, (_, at) => agent(`m${at}`, { name: names[at % 4]!, call: `t${at % 3 + 1}`, model: ['haiku', 'opus'][at % 2]!, status: at === 2 ? 'running' : at % 5 ? 'completed' : 'failed', usd: at / 9, started: NOW - (40 - at) * 900_000, ms: at * 7000 }))
  const past: Past[] = [{ at: NOW - 40 * 3_600_000, status: 'completed', model: 'opus', count: 12, usd: 3 }]
  const rests = { ...VIEW, cap: 'opus', rungs: [{ name: 'haiku', out: 'resting after failed calls', retry: true as const }, ...RUNGS.slice(1)] }
  for (const columns of [32, 44, 57, 71, 120]) for (const count of [1, 4, 12, 30]) for (const [manner, view, more] of [['bars', VIEW, {}], ['bars', rests, {}], ['bars', rests, { routing: false }], ['plain', VIEW, { blocked: 'no model inside your limits is allowed here' }]] as const) {
    const agents = many.slice(0, count)
    const board = { ...BOARD, ...more, agents, ...(count === 30 ? { past } : {}) }
    let [low, whole] = [Infinity, false]
    for (let rows = 1; rows <= 90; rows += rows < 26 ? 1 : 8) {
      const pane = terminalPane(kit(), shown({ view, manner, now: NOW, board }), columns, rows)
      const says = `${columns}x${rows}, ${count} agents, ${manner}: ${JSON.stringify(more)}`
      const list = all(pane, 'Box').find(({ props }) => props.overflowY)!
      const { own, grouped } = listed(pane, agents)
      assert.equal(own.length + grouped, count + (count === 30 ? 12 : 0), says)
      const first = all(pane, 'Button').find(({ props }) => String(props.key).startsWith('agent-'))!.props.key
      if (count > 2) assert.equal(first, 'agent-m2', says)
      const spare = rows - sizeOf(pane, columns).rows
      if (spare >= 0) whole = true
      else {
        assert.ok(!whole, `${says}: a lower pane had room for all`)
        const room = spare + sizeOf(list, columns).rows
        if (room === 2 && count > 1) assert.ok(said(pane).includes(`${count + (count === 30 ? 12 : 0) - 1} more`), says)
      }
      low = Math.min(low, own.length)
    }
    assert.ok(whole && low >= Math.min(count, 3), `${columns}, ${count}`)
  }
  // What a press unfolds is scrolled to in the list, which needs 3 rows to count what it holds.
  for (let rows = 6; rows <= 40; rows++) {
    const pane = terminalPane(kit(), shown({ unfolded: 'a1', board: { ...BOARD, agents: [DONE] } }), 100, rows)
    const list = all(pane, 'Box').find(({ props }) => props.overflowY)!
    assert.ok(rows - sizeOf(pane, 100).rows + sizeOf(list, 100).rows >= 3, `${rows}`)
  }
})

test('where each agent is one line, the models stand in a column, with the state before them', () => {
  const agents = [...BOARD.agents, agent('a4', { name: 'port it', model: 'opus', status: 'killed', ms: 5000, usd: 1.5 })]
  const facts = inTerminal({ board: { ...BOARD, agents } }, 100, 11).filter(line => /[▁▃▅▇] \w+ \d?.*\d+s/.test(line))
  assert.deepEqual(facts, ['▅ Opus 5.5     2m 31s    $0.200', 'stopped  ▅ Opus             5s     $1.50', 'failed  ▃ Sonnet 5.5   1m 37s    $0.061', '▁ Haiku 5.5       21s    $0.004'])
  assert.equal(new Set(facts.map(line => line.length - line.search(/[▁▃▅▇]/))).size, 1)
})

const NAMES = ['Review the retry design in the payment module', 'Find every caller of parseConfig', 'Fix the flaky checkout test', 'Port the settings page to the new form']
const FOUR = NAMES.map((name, at) => agent(`n${at}`, { name, call: `t${at % 3 + 1}`, model: `claude-${['haiku-5-5', 'sonnet-5-6', 'opus-5-6'][at % 3]!}`, status: ['killed', 'failed', 'completed', 'waiting'][at]!, usd: 1.24, ms: 754_000 }))

test('one long model name, such as a gateway\'s, is cut on the row of its agent, so every agent keeps its own name', () => {
  const agents = (model: string): Agent[] => [...FOUR, agent('odd', { name: 'Check the new import paths', model })]
  const [gateway, profile] = ['openrouter/deepseek/deepseek-chat-v3', 'arn:aws:bedrock:us-east-1:123456789012:application-inference-profile/abc123xyz']
  for (const model of [gateway, profile, 'x'.repeat(100)]) for (const [columns, rows] of [[20, 13], [26, 13], [36, 13], [39, 17], [56, 13], [63, 17], [76, 6], [96, 13]] as const) {
    const board = { ...BOARD, now: undefined, agents: agents(model) }
    for (const [name, room] of rooms(terminalPane(kit(), shown({ board }), columns, rows), columns).filter(([text]) => board.agents.some(one => one.name === text))) {
      for (const word of name.split(' ')) assert.ok(word.length <= room, `${columns}x${rows}: ${name} in ${room}`)
    }
  }
  const says = (model: string, manner: Manner = 'bars', columns = 63): string => inTerminal({ manner, board: { ...BOARD, agents: agents(model) } }, columns, 6).find(line => /[◆?] /.test(line))!
  assert.deepEqual([says(gateway), says(gateway, 'plain'), says(profile)].map(line => /[◆?] \S+/.exec(line)![0]), ['◆ deepseek-ch…', '? deepseek-...', '◆ …/abc123xyz'])
  assert.ok(inTerminal({ unfolded: 'odd', board: { ...BOARD, agents: agents(gateway) } }, 63, 6).some(line => line.includes(gateway)), 'a press shows all of it')
})

test('in the narrowest window no model, state or mark runs past the pane\'s edge, and a word of a name stays whole where a row holds it', () => {
  const agents = [...FOUR, agent('long', { name: 'internationalization', model: 'claude-sonnet-5-6' })]
  for (let columns = 16; columns <= 110; columns++) for (const rows of [6, 13, 17, 38]) {
    const pane = terminalPane(kit(), shown({ board: { ...BOARD, now: undefined, agents } }), columns, rows)
    assert.ok(past(all(pane, 'Box').find(({ props }) => props.key === 'agents')!, columns) <= 0, `${columns}x${rows}`)
    const [text, room = 0] = rooms(pane, columns).find(([text]) => text === 'internationalization') ?? []
    if (!text) assert.ok(columns >= 35 && said(pane).some(one => /^\S internat(?:\w*…|ionalization)$/.test(one)), `${columns}x${rows}: a name with no room for it is cut, with a sign`)
    else if (columns - 7 >= 20) assert.ok(room >= 20, `${columns}x${rows}: ${room}`)
  }
})

test('the counts keep to one row where they fit it, and none of them breaks inside', () => {
  const agents = [...FOUR, ...FOUR.map(one => ({ ...one, id: `${one.id}b`, usd: 135.35 })), agent('open', { status: 'ended' })]
  for (const manner of ['bars', 'plain'] as const) for (const routing of [true, false]) for (const rows of [5, 13, 45]) for (let columns = 20; columns <= 110; columns++) {
    const pane = terminalPane(kit(), shown({ manner, board: { ...BOARD, now: undefined, routing, agents } }), columns, rows)
    for (const [text, room] of rooms(pane, columns).filter(([text]) => text.includes('failed') && text.includes('stopped'))) {
      const says = `${columns}x${rows}, ${manner}: ${text} in ${room}`
      for (const word of text.split(' ')) assert.ok(word.length <= room, says)
      if (rows < 45 && routing && text.length <= columns - 5) assert.ok(text.length <= room, says)
    }
  }
})

test('the rows of a name are counted as Claude Code wraps it, whatever letters it has', () => {
  /** With fewer rows than the whole name takes, one agent has no reason under it. */
  const least = (name: string): number => Array.from({ length: 60 }, (_, at) => at + 1).find(rows => inTerminal({ board: { ...BOARD, now: undefined, agents: [{ ...DONE, name }] } }, 39, rows).some(line => line.includes('it only finds')))!
  // What Claude Code 2.1.357 drew in a window of 110 columns.
  const drawn: Record<string, number> = {
    map: 1, '修正支付模块中不稳定的测试，并检查新的导入路径': 2, '修正支付模块中不稳定的测试，并检查新的导入路径，再把设置页面移植到新的表单': 3, '支払いモジュールの不安定なテストを直して、原因を説明する': 2,
    '결제 모듈의 불안정한 테스트를 고치고 새 가져오기 경로를 확인하기': 3, 'read plugins/model-router/hooks/view/terminal.ts': 2, 'see plugins/model-router/hooks/view/terminal.ts and say what it does': 3,
    [`${'a'.repeat(32)} ${'b'.repeat(32)}`]: 3, '🚀 ship the new form ✅✅✅✅✅✅✅✅': 2,
  }
  assert.deepEqual(Object.fromEntries(Object.keys(drawn).map(name => [name, least(name) - least('x') + 1])), drawn)
})

test('where not all agents have room, a pane of fewer than 9 rows has no row of buttons, but the one for the look in its head', () => {
  const keys = (rows: number, one: Agent = FAILED, columns = 100): string[] => {
    const agents = Array.from({ length: 30 }, (_, at) => ({ ...one, id: `f${at}` }))
    return all(terminalPane(kit(), shown({ board: { ...BOARD, agents } }), columns, rows), 'Button').map(({ props }) => props.key).filter(key => !key.startsWith('agent-'))
  }
  assert.deepEqual([keys(6), keys(8), keys(9)], [['seen', 'look-ladder'], ['seen', 'look-ladder'], ['seen', 'route-off', 'look-ladder', 'close']])
  assert.deepEqual([[76, 6], [60, 6], [40, 4], [24, 6]].map(([columns, rows]) => keys(rows!, WORKING, columns)), [['look-ladder'], ['look-ladder'], ['look-ladder'], []], 'in a terminal of 80 by 24 the pane has six rows')
})

test('a pane of 9 rows or more has the button that turns routing off, also where the list would take each row without it', () => {
  const without: string[] = []
  for (const columns of [57, 100]) for (const count of [12, 30, 45]) for (let rows = 9; rows <= 48; rows++) {
    const agents = Array.from({ length: count }, (_, at) => agent(`h${at}`, { status: at % 9 ? 'completed' : 'failed', model: 'opus', usd: 0.2, started: NOW - (at + 1) * 1_800_000, ms: 60_000 }))
    if (!said(terminalPane(kit(), shown({ board: { ...BOARD, agents } }), columns, rows)).includes('[turn routing off]')) without.push(`${count} agents in ${columns}x${rows}`)
  }
  assert.deepEqual(without, [])
})

test('beside the button for the look the word that a cost is an estimate gives way before the cost', () => {
  const agents = [...Array.from({ length: 4 }, (_, at) => ({ ...WORKING, id: `w${at}` })), ...['failed', 'failed', 'killed', 'killed'].map((status, at) => ({ ...FAILED, id: `f${at}`, status })), ...Array.from({ length: 22 }, (_, at) => ({ ...DONE, id: `d${at}`, usd: 12.6 }))]
  const head = (columns: number, more: Partial<Board> = {}): string[] => inTerminal({ board: { ...BOARD, agents, ...more } }, columns, 6).slice(0, 3)
  assert.deepEqual(head(76), ['▁▃▅▇ 4 working · 2 failed · 2 stopped · $278.24', '[seen]', '[look]'], 'what a terminal of 80 by 24 leaves the pane')
  assert.deepEqual(head(79), ['▁▃▅▇ 4 working · 2 failed · 2 stopped · $278.24 est.', '[seen]', '[look]'])
  const isOpen = { past: [{ at: NOW - 40 * 3_600_000, status: 'completed', model: 'opus', count: 1, usd: 1, isOpen: true }] } satisfies Partial<Board>
  assert.deepEqual(head(76, isOpen), ['▁▃▅▇ 4 working · 2 failed · 2 stopped · >$279.24', '[seen]', '[look]'], 'the least that it can be, in few letters')
})

test('in a narrow pane an agent\'s time and cost end its second line, so its name has the row and all four have their reasons', () => {
  const board = { ...BOARD, now: undefined, agents: FOUR }
  const drawn = inTerminal({ board }, 39, 38) // what a window of 110 columns leaves beside the chat
  assert.deepEqual(drawn.filter(line => line.includes('$1.24')), ['▁ Haiku 5.5 · it only finds and reads', '▃ Sonnet 5.6 · from Opus: your limit is Sonnet', '▁ Haiku 5.5 · it only finds and reads', '▅ Opus 5.6 · from Sonnet: a second try, one step up']
    .map((runs, at) => `${runs} · ${at === 3 ? 'high' : 'medium'} effort · 12m 34s · $1.24`), drawn.join('\n'))
  const [name, end] = [NAMES[0]!, 'stopped'].map(text => drawn.indexOf(text))
  assert.equal(end, name! + 1, 'only the state stands beside a name')
  const ten = Array.from({ length: 10 }, (_, at) => ({ ...FOUR[at % 4]!, id: `t${at}` }))
  const figures = (agents: Agent[], rows: number): number => inTerminal({ board: { ...board, agents } }, 39, rows).filter(line => line.endsWith('5.6 · 12m 34s · $1.24') || line.endsWith('5.5 · 12m 34s · $1.24')).length
  assert.deepEqual([figures(ten, 38), figures(ten, 20)], [10, 0], 'where the reasons have no room the time and the cost still can')
})

test('a pane of 4 rows is the count and one line for each agent, and a narrow one drops what is done before what needs the person', () => {
  const short = inTerminal({}, 100, 4)
  assert.equal(short[0], '▁▃▅▇ 1 working · 1 failed · 1 done · $0.265 est.')
  assert.deepEqual(short.filter(line => line.startsWith('[')), ['[seen]', '[look]'], 'no button that would take a row')
  assert.ok(short.includes('fix the flaky test') && short.includes('failed  ▃ Sonnet 5.5   1m 37s    $0.061'))
  assert.ok(inTerminal({}, 40, 6).includes('▃ Sonnet 5.5'), 'a narrow one leaves the figures out')
  assert.equal(inTerminal({}, 40, 6)[0], '▁▃▅▇ 1 working · 1 failed')
  assert.deepEqual(inTerminal({ board: { ...BOARD, routing: false } }, 60, 6).slice(0, 2), ['▁▃▅▇ 1 working · 1 failed · routing off', '[seen]'])
  assert.ok(inTerminal({}, 40, 12).includes('[turn routing off]'))
  assert.ok(!short.some(line => line.includes('your limit')))
  const open = inTerminal({ unfolded: 'a2' }, 80, 6)
  assert.ok(open.includes('▃ Sonnet 5.5 · from Opus: your limit is Sonnet · medium effort'), 'a press unfolds the reason and the effort')
})

const ON = { ...BOARD, on: 'claude-sonnet-5-6' }
test('the line with each count and the cost says that the routing is off, and nothing of it while it is on', () => {
  assert.equal(inTerminal({}, 40, 16)[0], '▁▃▅▇ 1 working · 1 failed · 1 done')
  assert.equal(inTerminal({ board: { ...BOARD, routing: false } }, 56, 16)[0], '▁▃▅▇ routing off · 1 working · 1 failed · 1 done')
})

test('beside the model that answers, the count of the done goes first, and the word that a cost is an estimate after it', () => {
  const answers = '▁▃▅▇ ▃ Sonnet 5.6 answers · 1 working · 1 failed'
  assert.deepEqual(inTerminal({ board: ON }, 48, 16).slice(0, 2), [`${answers} · 1 done`, '$0.265 est.'])
  assert.deepEqual(inTerminal({ board: ON }, 46, 16).slice(0, 2), [answers, '$0.265 est.'])
  assert.deepEqual(inTerminal({ board: ON }, 40, 16).slice(0, 2), [answers, '$0.265'])
})

test('a low pane names the model that answers in its head, and says only once that no agent can start', () => {
  const board = { ...ON, blocked: 'why' }
  assert.deepEqual(inTerminal({ board }, 80, 10).slice(0, 2), ['▁▃▅▇ ▃ Sonnet 5.6 answers · 1 working · 1 failed', 'no agent can start'])
  assert.deepEqual(inTerminal({ board }, 64, 12).slice(0, 2), ['▁▃▅▇ 1 working · 1 failed · $0.265 est.', 'no agent can start'])
})

test('before the first agent the model that answers takes the place of the word that routing is on, never of the word that it is off', () => {
  const board = { ...ON, agents: [] }
  assert.equal(inTerminal({ board }, 60, 5)[1], 'routing on · ▃ Sonnet 5.6 answers')
  assert.equal(inTerminal({ board }, 48, 5)[1], '▃ Sonnet 5.6 answers')
  assert.equal(inTerminal({ board: { ...board, routing: false } }, 48, 5)[1], 'routing off')
})

test('a head with a button for the failed still says that the routing is off, after the counts', () => {
  assert.deepEqual(inTerminal({ board: { ...BOARD, routing: false } }, 56, 5).slice(0, 2), ['▁▃▅▇ 1 working · 1 failed · routing off', '[seen]'])
})

test('a list that has to scroll keeps the picture over it only where it has 10 rows of its own', () => {
  const agents = Array.from({ length: 14 }, (_, at) => agent(`s${at}`, { model: `claude-${['haiku-5-5', 'sonnet-5-6', 'opus-5-6', 'fable-5-2'][at % 4]}`, usd: 0.25, started: NOW - (14 - at) * 180_000, ...(at < 11 ? { status: at ? 'completed' : 'failed', ms: 120_000 } : { status: 'running' }) }))
  const hasLadder = (rows: number): boolean => inTerminal({ board: { routing: true, now: NOW, agents } }, 24, rows).some(line => /^▇ Fable +[─━]/.test(line))
  assert.deepEqual([hasLadder(22), hasLadder(23)], [false, true])
})

test('where only ASCII is sure to draw, every line is ASCII', () => {
  for (const [columns, rows] of [[100, 40], [40, 40], [40, 6]] as const) for (const board of [BOARD, { ...BOARD, agents: [] }]) {
    for (const line of raw(terminalPane(kit(), shown({ manner: 'plain', board }), columns, rows))) assert.match(line, ASCII)
  }
  assert.match(written(statusParts(BOARD, 'plain')), ASCII)
  assert.match(written(callParts({ model: 'sonnet', effort: 'medium', ms: 97_000, usd: 1 }, 'plain')), ASCII)
})

test('a screen reader hears how the buttons are reached, however narrow the pane is', () => {
  for (const columns of [100, 60, 30]) assert.equal(said(terminalPane(kit(), shown({ manner: 'spoken' }), columns, 40)).at(-1), 'Ctrl+X, then Tab to a button', `${columns}`)
})

test('for a screen reader the pane is flat text with each state a word, and nothing that moves or ticks', async () => {
  const pane = terminalPane(kit(), shown({ manner: 'spoken', view: { ...VIEW, cap: 'opus', rungs: [...RUNGS.slice(0, 3), { name: 'fable', out: 'above your limit' }] } }), 100, 40)
  assert.deepEqual(all(pane, 'Client'), [])
  assert.deepEqual(said(pane), ['Model Router, routing on', 'This session: Opus 5.5, medium effort, limit Opus', 'Fable: above your limit', 'Opus: 1 agent, $0.200', 'Sonnet: 1 agent, $0.061', 'Haiku: 1 agent, $0.004',
    '1 working, 1 failed, 1 done, $0.265 est.', 'fix it again, working, $0.200, Opus 5.5, from Sonnet: a second try, one step up, high effort',
    'fix the flaky test, failed, 1m 37s, $0.061, Sonnet 5.5, from Opus: your limit is Sonnet, medium effort', 'map the module, done, 21s, $0.004, Haiku 5.5, it only finds and reads, medium effort', '[turn routing off]', '[mark failed and stopped agents as seen]', '[close]', 'Ctrl+X, then Tab to a button'])
  const open = said(terminalPane(kit(), shown({ manner: 'spoken', unfolded: 'a1' }), 100, 40))
  assert.deepEqual(open.slice(open.findIndex(line => line.startsWith('map the module'))).slice(0, 2), ['map the module, done, 21s, $0.004, Haiku 5.5, it only finds and reads, medium effort.', 'Explore only finds, so it runs on haiku.'])
  let asked = 0
  const $ = (isScreenReader: boolean): any => ({ session: { info: async () => ({ isScreenReader }) }, state: { get: async ({ key }: { key: string }) => ({ value: { routes: VIEW, board: BOARD }[key] }) }, ui: { resolve: kit } })
  const draw = (isOn: boolean) => drawPane($(isOn), { surface: 'terminal', props: { bodyColumns: 100 } } as any, shown().acts, () => { asked++ })
  assert.ok(said(await draw(true)).includes('Model Router, routing on'))
  assert.equal(asked, 0)
  await draw(false)
  assert.equal(asked, 1)
  const unknown = { ...$(false), session: { info: async () => { throw new Error('not here') } } }
  assert.equal(said(await drawStatus(unknown, { surface: 'terminal', props: { text: null, maxRows: 3, columns: 80 } } as any, ROW))[0], '▁▃▅▇ routing on · 1 working · 1 failed · 1 done · $0.265 est.', 'only where Claude Code says so')
  const [status] = said(await drawStatus($(true), { surface: 'terminal', props: { text: null, maxRows: 3, columns: 80 } } as any, 'own' as any))
  assert.equal(status, 'routing on, 1 working, 1 failed, 1 done, $0.265 est.')
})

test('a screen reader hears the whole pane, however low the window is', async () => {
  const view: Routes = { ...VIEW, cap: 'opus', rungs: [{ name: 'haiku', out: 'resting after failed calls', retry: true }, ...RUNGS.slice(1)] }
  const board = { ...BOARD, routing: false }
  const $: any = { session: { info: async () => ({ isScreenReader: true }) }, state: { get: async ({ key }: { key: string }) => ({ value: { routes: view, board }[key] }) }, ui: { resolve: kit } }
  const whole = said(await drawPane($, { surface: 'terminal', props: { bodyColumns: 76, scroll: { offset: 0, bodyRows: 6 } } } as any, shown().acts, () => {}))
  for (const text of ["Routing is off: the router leaves the model of each agent as it is. Your limits don't hold until it is on again.", 'Haiku rests after failed calls, so other models take the work.',
    'This session: Opus 5.5, medium effort', 'Opus: 1 agent, $0.200', '[turn routing on]', '[retry Haiku]', '[close]']) assert.ok(whole.includes(text), `${text}\n${whole.join('\n')}`)
})

test('each agent has its reason where all of them have room with it, and the list is the part that scrolls', () => {
  const agents = Array.from({ length: 9 }, (_, at) => ({ ...FAILED, id: `f${at}` }))
  const reasons = (rows: number): number => inTerminal({ board: { ...BOARD, now: undefined, agents } }, 100, rows).filter(line => line.includes('your limit is Sonnet')).length
  assert.deepEqual([reasons(40), reasons(32), reasons(31)], [9, 9, 0])
  for (const manner of ['bars', 'spoken'] as const) for (const rows of [40, 18, 6]) {
    assert.deepEqual(all(terminalPane(kit(), shown({ manner }), 100, rows), 'Box').filter(({ props }) => props.overflowY).map(({ props }) => [props.key, props.overflowY, props.paddingRight]), [['agents', 'scroll', 3]], 'with room at its right for the scrollbar')
  }
})

test('a minimized pane is one line, with nothing to press', async () => {
  const $: any = { session: { info: async () => ({}) }, state: { get: async ({ key }: { key: string }) => ({ value: { routes: VIEW, board: BOARD }[key] }) }, ui: { resolve: kit } }
  const pane = await drawPane($, { surface: 'desktop', props: { placement: 'widget', bodyColumns: 28 } } as any, shown().acts, () => {})
  assert.deepEqual([said(pane), all(pane, 'Button'), all(pane, 'Svg')], [['1 failed · 1 working · $0.265 est. · 1 done'], [], []])
})

test('the status line: whether routing is on, how the agents stand and the estimate', () => {
  const say = (more: Partial<Board> = {}, manner: Manner = 'bars'): string => textOf(statusParts({ ...BOARD, ...more }, manner))
  // An app shows only the start of it where it has little room.
  const agents = [...BOARD.agents, agent('s', { status: 'killed' }), agent('e', { status: 'ended' })]
  assert.deepEqual([say({ agents }, 'app'), say({ agents, routing: false }, 'app'), say({ agents: [DONE] }, 'app'), say({ agents: [] }, 'app'), say({ agents: [], routing: false }, 'app')],
    ['1 failed · 1 working · 1 stopped · at least $0.265 est. · 1 done', 'routing off · 1 failed · 1 working · 1 stopped · at least $0.265 est. · 1 done', '$0.004 est. · 1 done', 'routing on', 'routing off'])
  assert.equal(say(), 'routing on · 1 working · 1 failed · 1 done · $0.265 est.')
  assert.equal(say({ agents: [] }), 'routing on')
  assert.equal(say({ agents: [], routing: false }), 'routing off')
})

test('a status line with no room for all of it leaves out whole parts, those done first, and never breaks one', async () => {
  const { $ } = engine({ routes: VIEW, board: BOARD })
  const draw = async (columns: number): Promise<string> => said(await drawStatus($, { surface: 'terminal', props: { text: null, maxRows: 5, columns } } as any, ROW)).join('\n')
  const [whole, open, bare] = ['▁▃▅▇ routing on · 1 working · 1 failed · 1 done · $0.265 est.', '▁▃▅▇ routing on · 1 working · 1 failed · $0.265 est.', '▁▃▅▇ routing on · 1 working · 1 failed']
  // Claude Code keeps two columns free on each side.
  assert.deepEqual([await draw(whole.length + 4), await draw(whole.length + 3), await draw(open.length + 4), await draw(open.length + 3), await draw(20)], [whole, open, open, bare, bare])
  const all = engine({ routes: VIEW, board: { ...BOARD, agents: [DONE] } }).$
  assert.deepEqual(said(await drawStatus(all, { surface: 'terminal', props: { text: null, maxRows: 5, columns: 30 } } as any, ROW)), ['▁▃▅▇ routing on · 1 done'])
})

test('a status line with one row and no room for its open states says how many more there are, and that the routing is off', async () => {
  const some = (status: string, count: number): Agent[] => Array.from({ length: count }, (_, at) => agent(`${status}${at}`, { status, usd: 0.1 }))
  const agents = [...some('running', 3), ...some('failed', 2), ...some('killed', 1), ...some('waiting', 4), ...some('completed', 12)]
  const draw = async (columns: number, board: Partial<Board> = {}, maxRows = 1): Promise<string> => said(await drawStatus(engine({ routes: VIEW, board: { ...BOARD, agents, ...board } }).$, { surface: 'terminal', props: { text: null, maxRows, columns } } as any, ROW)).join('\n')
  assert.deepEqual([await draw(60), await draw(40), await draw(27), await draw(26)],
    ['▁▃▅▇ 2 failed · 1 stopped · 4 waiting · 3 working', '▁▃▅▇ 2 failed · 1 stopped · 19 more', '▁▃▅▇ 2 failed · 20 more', '▁▃▅▇ 22 agents'])
  assert.deepEqual([await draw(60, { routing: false }), await draw(41, { routing: false }), await draw(44, { blocked: 'x' })], ['▁▃▅▇ routing off · 2 failed · 1 stopped · 19 more', '▁▃▅▇ routing off · 2 failed · 20 more', '▁▃▅▇ no agent can start · 22 agents'])
  assert.equal(await draw(31, { routing: false, agents: [WORKING] }), '▁▃▅▇ routing off · 1 agent')
  assert.deepEqual([await draw(20, { routing: false, agents: [] }), await draw(20, { agents: [DONE] }), await draw(20, { agents: [] })], ['▁▃▅▇ routing off', '▁▃▅▇ 1 done', '▁▃▅▇ routing on'])
  for (let columns = 24; columns < 100; columns++) for (const routing of [true, false]) assert.ok((await draw(columns, { routing })).length <= columns - 4, `${columns}`)
  // Where not even their number has room, what the person has to know stays beside the model that answers.
  const twelve = { agents: [...some('running', 11), ...some('failed', 1)], on: 'claude-sonnet-5-6' }
  assert.deepEqual([await draw(60, { ...twelve, blocked: 'x' }), await draw(50, { ...twelve, routing: false }), await draw(40, { ...twelve, blocked: 'x' }), await draw(26, twelve)],
    ['▁▃▅▇ no agent can start · ▃ Sonnet 5.6 answers', '▁▃▅▇ routing off · ▃ Sonnet 5.6 answers', '▁▃▅▇ ▃ Sonnet 5.6 answers', '▁▃▅▇ ▃ Sonnet 5.6 answers'])
  assert.equal(await draw(40, {}, 2), '▁▃▅▇ routing on · 3 working · 2 failed · 1 stopped · 4 waiting', 'with a second row for it all of them stand')
  const five = [WORKING, agent('w', { status: 'running' }), FAILED, agent('k', { status: 'killed' }), DONE]
  assert.deepEqual(inTerminal({ board: { ...BOARD, agents: five } }, 36, 3).filter(line => /more/.test(line)), ['1 failed · 4 more', '4 more'], 'a low pane counts the same agents over its list as under it')
  // Claude Code cuts what goes past the last row there is, with no sign.
  const few = [...some('running', 3), ...some('failed', 1)]
  assert.deepEqual([await draw(36, { agents: few, on: 'claude-sonnet-5-6' }, 2), await draw(40, { agents: few, on: 'claude-sonnet-5-6' }, 2)],
    ['▁▃▅▇ ▃ Sonnet 5.6 answers · 1 failed · 3 working', '▁▃▅▇ routing on · ▃ Sonnet 5.6 answers · 3 working · 1 failed'])
  for (const maxRows of [2, 3, 4, 5]) for (let columns = 30; columns <= 60; columns++) for (const board of [{}, { on: 'claude-sonnet-5-6' }, { on: 'claude-sonnet-5-6', routing: false }]) {
    const { $ } = engine({ routes: VIEW, board: { ...BOARD, agents, ...board } })
    const text = raw(await drawStatus($, { surface: 'terminal', props: { text: null, maxRows, columns } } as any, ROW)).join('\n')
    assert.ok(rowsOf(text, columns - 4) <= maxRows, `${columns} columns, ${maxRows} rows: ${text}`)
  }
})

test('the status line names the model that answers where that isn\'t the session\'s own, at any width from 80 columns, and first in an app', async () => {
  const some = (status: string, count: number): Agent[] => Array.from({ length: count }, (_, at) => agent(`${status}${at}`, { status, usd: 0.1 }))
  const many = [...some('running', 13), ...some('failed', 12), ...some('killed', 11), ...some('waiting', 14), ...some('completed', 12)]
  for (const agents of [[], BOARD.agents, many]) for (const more of [{}, { routing: false }, { blocked: 'x' }]) for (const plain of [true, undefined]) for (const maxRows of [1, 5]) for (const columns of [80, 120, 150]) {
    const { $ } = engine({ routes: { ...VIEW, ...(plain ? { plain } : {}) }, board: { ...BOARD, agents, on: 'claude-sonnet-5-6', ...more } })
    const text = said(await drawStatus($, { surface: 'terminal', props: { text: null, maxRows, columns } } as any, ROW)).join('\n')
    assert.match(text, plain ? /(?:^| - )o Sonnet 5\.6 answers(?: - |$)|oO@ o Sonnet 5\.6 answers/ : /▃ Sonnet 5\.6 answers/, `${agents.length} agents, ${columns} columns: ${text}`)
    if (maxRows === 1) assert.ok(text.length <= columns - 4, text)
  }
  const say = (agents: Agent[], manner: Manner, more: Partial<Board> = {}): string => textOf(statusParts({ ...BOARD, agents, on: 'claude-sonnet-5-6', ...more }, manner))
  assert.equal(say([], 'bars'), 'routing on · ▃ Sonnet 5.6 answers')
  assert.deepEqual([say([], 'app'), say(BOARD.agents, 'app'), say([], 'app', { blocked: 'x' })], ['Sonnet 5.6 answers · routing on', 'Sonnet 5.6 answers · 1 failed · 1 working · $0.265 est. · 1 done', 'Sonnet 5.6 answers · no agent can start'])
})

test('the status line stands under the person\'s own, and gives way where there is no row for it', async () => {
  const { $ } = engine({ routes: VIEW, board: BOARD })
  const draw = async (text: string | undefined, maxRows: number) => said(await drawStatus($, { surface: 'terminal', props: { text, maxRows, columns: 80 } } as any, { type: 'Text', props: { children: 'mine' } } as any))
  const own = '▁▃▅▇ routing on · 1 working · 1 failed · 1 done · $0.265 est.'
  assert.deepEqual([await draw(undefined, 2), await draw('mine', 2), await draw('mine', 1)], [[own], ['mine', own], ['mine']])
  assert.deepEqual(said(await drawStatus(engine().$, { surface: 'terminal', props: { maxRows: 2 } } as any, ROW)), ['Agent(map the module)'])
})

test('Claude Code\'s own list of agents names the model each runs on', async () => {
  const { $ } = engine({ routes: VIEW })
  const label = async (model: unknown, surface = 'terminal') => plainly(await labelled($, { surface, props: { model, label: 'fix it' } } as any))
  assert.deepEqual([await label('claude-sonnet-5-5'), await label('claude-sonnet-5-5', 'desktop'), await label('odd\u001b[2J'), await label(undefined)], ['▃ Sonnet 5.5 · fix it', 'Sonnet 5.5 · fix it', 'fix it', 'fix it'])
})

test('that list names the model the pane shows for an agent, and not the one that a held agent started with', async () => {
  const moved = { ...WORKING, id: 'a4', call: 't2', model: undefined } // nothing but its route tells of it yet
  const { $ } = engine({ routes: VIEW, board: { ...BOARD, agents: [{ ...DONE, model: 'claude-sonnet-5-6' }, { ...WORKING, model: 'claude-sonnet-5-6' }, moved] } })
  const label = async (id: string, lastRequest?: object) => plainly(await labelled($, { surface: 'desktop', props: { id, model: 'claude-opus-5-6', label: 'fix it', lastRequest } } as any))
  assert.deepEqual([await label('a1'), await label('a3'), await label('a4')], ['Sonnet 5.6 · fix it', 'Sonnet 5.6 · fix it', 'Sonnet · fix it'], 'one that ended, one at work and one the call moved')
  assert.deepEqual([await label('a9'), await label('a9', { model: 'claude-sonnet-5-6' })], ['Opus 5.6 · fix it', 'Sonnet 5.6 · fix it'], 'one the pane has no row for goes by its latest request')

  // A fork starts on its conversation's model, whatever a hook says, and a limit holds each of its requests.
  const s = await play({ isInteractive: true, options: { max_tier: 'sonnet' } })
  const rows: string[] = []
  const row = async (id: string): Promise<void> => { await s.rest(); rows.push(plainly(await labelled(s.$, { surface: 'desktop', props: { id, model: 'claude-opus-5-6', label: 'fix it' } } as any))) }
  const { id, steps } = await s.agent({ subagent_type: 'fork' }, { runs: () => 'claude-opus-5-6', background: true, work: row })
  await row(id)
  assert.deepEqual([steps[0]!.model, ...rows], ['sonnet', 'Sonnet · fix it', 'Sonnet · fix it'])
})

test('an answer is drawn from its Markdown: bold, code, models and tables, with no marks left over', () => {
  const text = 'This session runs on **opus**.\nSo far: **3 calls**.\n\n| Agent | Ran on | Cost |\n| :- | :- | -: |\n| Explore | claude-haiku-5-5 x2, sonnet | $0.02 |\n\n- `off` turns it off'
  assert.deepEqual(said(terminalAnswer(kit(), text, 'bars', 80)), ['▁▃▅▇ Model Router', 'This session runs on ▅ Opus.', 'So far: 3 calls.', 'Agent', 'Ran on', 'Cost', 'Explore', '▁ Haiku 5.5 x2, ▃ Sonnet', '$0.02', '·', 'off turns it off'])
  assert.ok(said(terminalAnswer(kit(), text, 'plain', 80)).every(line => ASCII.test(line)))
  const boxes = (key: string): string[] => all(terminalAnswer(kit(), text, 'bars', 80), 'Box').filter(({ props }) => props[key]).map(box => said(box)[0]!)
  assert.deepEqual([boxes('justifyContent'), boxes('marginTop')], [['Cost', '$0.02'], ['Agent', '·']], 'numbers at the right, and a blank line where the text has one')
  const wide = `| A | B |\n| - | - |\n| ${'word '.repeat(30)}| b |`
  const columns = all(terminalAnswer(kit(), wide, 'bars', 40), 'Box').filter(({ props }) => props.width).slice(1, 3).map(({ props }) => props.width)
  assert.ok(columns[0] + columns[1] + 2 <= 40, columns.join())
  const [head] = said(terminalAnswer(kit(), '', 'bars', 80))
  const odd = [['Now **3 calls**', ['Now 3 calls']], ['a\n| b |', ['a', '| b |']], ['| A | B |\n| - | - |\n| only |', ['A', 'B', 'only']], ['| | |\n| - | - |\n| a | b |', ['a', 'b']]] as const
  for (const [text, lines] of odd) assert.deepEqual(said(terminalAnswer(kit(), text, 'bars', 80)).filter(words => words.trim()), [head, ...lines], text)
})

test('an agent named after a model keeps its own name in an answer, in every layout', () => {
  const [ran, runs] = ['| Agent | Calls | Ran on |\n| :- | -: | :- |\n| opus-planner | 1 | haiku x1 |\n| my:sonnet-tester | 1 | opus x1 |', '| A call that names no model, to | Runs on |\n| :- | :- |\n| opus-planner | haiku |']
  for (const [manner, columns] of [['bars', 80], ['bars', 26], ['spoken', 80]] as const) {
    const mark = (name: string): string => (manner === 'bars' ? name : name.slice(2))
    const drawn = [ran, runs].map(text => said(terminalAnswer(kit(), text, manner, columns)))
    for (const words of drawn) assert.ok(words.includes('opus-planner') && !words.some(text => text.endsWith('▅ Opus')), words.join('\n'))
    assert.ok(drawn[0]!.includes('my:sonnet-tester') && drawn[0]!.includes(mark('▁ Haiku x1')) && drawn[1]!.includes(mark('▁ Haiku')), drawn.join('\n'))
  }
  assert.ok(said(terminalAnswer(kit(), '| Model | Runs |\n| :- | -: |\n| opus | 1 |', 'bars', 80)).includes('▅ Opus'), 'where the first column holds models they are drawn as everywhere')
})

test('a table with no room for its columns is a few lines for each row, and breaks no word', () => {
  const text = '| Agent | Calls routed | Ran on | Est. cost |\n| :- | -: | :- | -: |\n| general-purpose | 3 | claude-fable-5-2 x1, claude-opus-5-6 x2 | $0.26 |\n| Explore | 1 | claude-haiku-5-5 x1 | $0.002 |'
  assert.deepEqual(said(terminalAnswer(kit(), text, 'bars', 40)).slice(1), ['general-purpose', 'Calls routed', '3', 'Ran on', '▇ Fable 5.2 x1', '▅ Opus 5.6 x2', 'Est. cost', '$0.26',
    'Explore', 'Calls routed', '1', 'Ran on', '▁ Haiku 5.5 x1', 'Est. cost', '$0.002'])
  assert.deepEqual(said(terminalAnswer(kit(), text, 'spoken', 100)).slice(1), ['general-purpose', 'Calls routed', '3', 'Ran on', 'Fable 5.2 x1, Opus 5.6 x2', 'Est. cost', '$0.26',
    'Explore', 'Calls routed', '1', 'Ran on', 'Haiku 5.5 x1', 'Est. cost', '$0.002'], 'a screen reader says each value after its head')
  assert.ok(said(terminalAnswer(kit(), text.replace('claude-fable-5-2', 'my-gateway-model'), 'spoken', 100)).includes('my-gateway-model x1, Opus 5.6 x2'), 'a name nobody knows leaves the others theirs')
  const unknown = (manner: Manner): string[] => said(terminalAnswer(kit(), text.replace('claude-opus-5-6 x2', 'not reported x2').replace('claude-haiku-5-5 x1', 'not a plain name x1'), manner, 100))
  assert.deepEqual((['bars', 'spoken'] as const).map(manner => unknown(manner).filter(line => / x\d/.test(line))), [['▇ Fable 5.2 x1, not reported x2', 'not a plain name x1'], ['Fable 5.2 x1, not reported x2', 'not a plain name x1']], 'and so does a run whose model nobody knows')
  // With a little more room the models of a cell go under each other, and the columns stay.
  assert.deepEqual(said(terminalAnswer(kit(), text, 'bars', 62)).slice(1), ['Agent', 'Calls routed', 'Ran on', 'Est. cost', 'general-purpose', '3', '▇ Fable 5.2 x1', '▅ Opus 5.6 x2', '$0.26', 'Explore', '1', '▁ Haiku 5.5 x1', '$0.002'])
  const three = said(terminalAnswer(kit(), text.replace('claude-fable-5-2 x1', 'claude-fable-5-2 x1, claude-haiku-5-5 x4'), 'bars', 80))
  assert.deepEqual(three.filter(line => / x\d/.test(line)), ['▇ Fable 5.2 x1, ▁ Haiku 5.5 x4', '▅ Opus 5.6 x2', '▁ Haiku 5.5 x1'], 'as many in one row as fit it')
  for (let columns = 40; columns <= 120; columns++) {
    for (const { props } of all(terminalAnswer(kit(), text, 'bars', columns), 'Box').filter(box => box.props.width)) {
      for (const word of said({ type: 'Box', props }).join(' ').split(' ')) assert.ok(word.length <= props.width, `${columns}: ${word}`)
    }
  }
})

test('an answer keeps inside its window, is never wider than 100 columns, and breaks no word or number in a narrow one', () => {
  const agents = '| Agent | Calls routed | Ran on | Est. cost |\n| :- | -: | :- | -: |\n| code-explorer | 12 | claude-fable-5-2 x1, claude-opus-5-6 x2 | $0.26 |'
  const models = '| Model | Runs | Tokens |\n| :- | -: | -: |\n| claude-haiku-5-5 | 2 | 20 |\n| claude-opus-5-6 | 2 | 1,234,567 |'
  const long = `| Agent | Why | How |\n| :- | :- | :- |\n| Explore | ${'it only finds and reads '.repeat(9)}| ${'and says so '.repeat(12)}|`
  /** What the row of a table comes to, of the boxes with a width of their own that stand in it. */
  const rows = (text: string, columns: number): number[] => all(terminalAnswer(kit(), text, 'bars', columns), 'Box')
    .filter(row => below(row).length > 1 && below(row).every(one => one.props.width)).map(row => below(row).reduce((sum, one) => sum + one.props.width, row.props.columnGap * (below(row).length - 1)))
  // Two of the columns are its own margin, and Claude Code keeps four beside it.
  for (const columns of [60, 80, 100, 106, 200, 400]) assert.deepEqual([...new Set(rows(long, columns))], [Math.min(100, columns - 6)], `${columns}`)
  const widest = (columns: number): number => (terminalAnswer(kit(), 'word '.repeat(60), 'bars', columns) as unknown as Node).props.width
  assert.deepEqual([60, 80, 106, 200, 400].map(widest), [56, 76, 102, 102, 102], 'and so does the text around a table, with that margin')
  for (let columns = 24; columns <= 40; columns++) for (const text of [agents, models]) {
    const tree = terminalAnswer(kit(), text, 'bars', columns)
    /** The words that have to break where a node has `room` columns: only the last box of a row gives way. */
    const broken = (node: any, room: number): string[] => {
      if (node.type === 'Text') return raw(node).join(' ').split(' ').filter(word => word.length > room)
      const [inner, inside] = [Math.min(node.props.width ?? room, room) - (node.props.paddingLeft ?? 0), below(node)]
      const taken = inside.slice(0, -1).reduce((sum, one) => sum + (one.props.width ?? 0) + (node.props.columnGap ?? 0), 0)
      return inside.flatMap((one, at) => broken(one, node.props.flexDirection === 'column' || at < inside.length - 1 ? inner : inner - taken))
    }
    assert.deepEqual(broken(tree, columns - 4), [], `${columns}: ${said(tree).join(' / ')}`)
  }
})

test('an app draws an answer with its own Markdown, line for line, and JSON in a code block. JSON in a terminal and an error stay as Claude Code draws them', async () => {
  const { $ } = engine({ routes: VIEW })
  const draw = (text: string, surface = 'desktop', isErrored = false) => drawAnswer($, { surface, props: { text, isErrored } } as any)
  assert.deepEqual(said(await draw('model-router: one\ntwo\n\n| a |\n| - |')), ['one  \ntwo\n\n| a |\n| - |'])
  assert.equal(said(await draw('model-router: one', 'terminal'))[0], '▁▃▅▇ Model Router')
  for (const surface of ['desktop', 'vscode', 'mobile']) assert.deepEqual(said(await draw('model-router: {\n  "a": 1\n}', surface)), ['```json\n{\n  "a": 1\n}\n```'])
  assert.deepEqual([await draw('model-router: {"a": 1}', 'terminal'), await draw('model-router: broke', 'terminal', true), await draw('model-router: broke', 'desktop', true)], [undefined, undefined, undefined])
})

test('an answer calls a model by its name on every surface, and lists the models from the weakest to the strongest', async () => {
  const { $ } = engine({ routes: VIEW })
  const rows = (first: string) => `| ${first} | Runs |\n| :- | -: |\n| claude-opus-5-6 | 9 |\n| not reported | 1 |\n| us.anthropic.claude-haiku-5-5-v1:0 | 2 |\n| claude-sonnet-5-6 | 9 |`
  const text = `Sorted with 901 tokens on claude-sonnet-5-6. Type \`claude --model claude-opus-5-6\`, not claude-opus-next.\n\n${rows('Model')}\n\n${rows('Agent')}\n`
  const draw = async (surface: string): Promise<string[]> => said(await drawAnswer($, { surface, viewport: { columns: 120 }, props: { text } } as any))
  for (const surface of ['desktop', 'vscode', 'mobile']) {
    assert.deepEqual(await draw(surface), ['Sorted with 901 tokens on Sonnet 5.6. Type `claude --model claude-opus-5-6`, not claude-opus-next.\n\n'
      + '| Model | Runs |\n| :- | -: |\n| Haiku 5.5 | 2 |\n| Sonnet 5.6 | 9 |\n| Opus 5.6 | 9 |\n| not reported | 1 |\n\n| Agent | Runs |\n| :- | -: |\n| Opus 5.6 | 9 |\n| not reported | 1 |\n| Haiku 5.5 | 2 |\n| Sonnet 5.6 | 9 |\n'])
  }
  const [, words, model, , ...table] = await draw('terminal')
  assert.equal(words, 'Sorted with 901 tokens on Sonnet 5.6. Type claude --model claude-opus-5-6, not claude-opus-next.')
  assert.deepEqual([model, ...table.slice(0, 8)], ['Model', '▁ Haiku 5.5', '2', '▃ Sonnet 5.6', '9', '▅ Opus 5.6', '9', 'not reported', '1'])
})

test('the session is shown with its model, its effort where one is known, and the limits', () => {
  assert.equal(textOf(sessionParts(shown({ view: { ...VIEW, session: { model: 'opus' } } }))), 'This session: ▅ Opus 5.5')
  assert.equal(textOf(sessionParts(shown({ view: { ...VIEW, cap: 'opus', floor: 'sonnet' } }))), 'This session: ▅ Opus 5.5, medium effort · limit ▅ Opus · minimum ▃ Sonnet')
  assert.equal(textOf(sessionParts(shown({ board: { agents: [] } }))), 'This session: ▅ Opus, medium effort', 'until Claude Code names the version')
})

test('agents are counted by state, those that may need the person first, and listed with those at work on top', () => {
  assert.deepEqual(counts(BOARD.agents).map(({ state, count }) => `${count} ${state}`), ['1 working', '1 failed', '1 done'])
  assert.deepEqual(Object.values(sortedOut([DONE, WORKING, FAILED])).flat().map(({ id }) => id), ['a3', 'a2', 'a1'])
  assert.deepEqual([total([]), total([agent('x', { ms: 5 })]), total([DONE, agent('x', { ms: 5 })]), total([DONE, agent('x', { status: 'ended' })]), total([DONE, agent('x', { status: 'running' })])], ['', '', 'at least $0.004', 'at least $0.004', '$0.004'])
})

test('a sum is the same in the pane, on its rung and in the status line, whichever agent each of them adds first', () => {
  const agents = [0.0015, 0.03, 0.12, 0.12].map((usd, at) => agent(`c${at}`, { model: 'claude-opus-5-5', usd, ms: 1 }))
  const sums = [agents, [...agents].reverse()].flatMap(some => [total(some), ...ladderOf(VIEW, some).rungs.filter(({ usd }) => usd).map(({ usd }) => money(usd))])
  assert.deepEqual(sums, Array(4).fill('$0.272'))
})

type More = { options?: object; user?: object; project?: object; env?: Record<string, string>; settings?: object; marks?: Marks }
/** Where the router sends a call, and why. */
function routed(session: string, { options = {}, user, project, env = {}, settings = {}, marks = {} }: More, call: object = {}, file?: object): Route {
  const source = { files: { shipped, user, project }, options: { ...options }, env: new Map(Object.entries(env)), marks, now: NOW, settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...settings } }
  const { agent = 'mine', last = null, kind = 'subagent', pins = [], from, ...toolInput } = call as Record<string, any>
  const setup = new Setup(worldOf(source).from({ parent: from ?? session, nested: !!from, sessionModel: session }))
  const definition = kind === 'workflow' ? null : { source: agent === 'mine' ? 'user' : 'builtin', name: agent, model: null, ...file }
  const { decision } = routeCall(setup, { agent, toolInput, definition, kind, last, sessionEffort: 'medium', spawnerEffort: null, turnEffort: null, managed: new Set(), policyUnread: false, projectPins: new Set(pins), asked: [], unread: [] })
  assert.notEqual(decision.action, 'deny', decision.reason)
  const why = whyOf(decision)
  return { ...(decision.model ? { model: decision.model } : {}), ...(decision.was ? { was: decision.was } : {}), ...(why ? { why } : {}) }
}

test('why a call runs where it does, in a few words that hold for how the router decided it', () => {
  /** The line under a call as the router decides it, up to the effort. The reason alone where nobody knows the model before the agent has run. */
  const line = (...asks: Parameters<typeof routed>): string => {
    const route = routed(...asks)
    return textOf(callParts(route, 'app')) || `(${route.why})`
  }
  const [opus, sonnet, fable] = ['claude-opus-5-6', 'claude-sonnet-5-6', 'claude-fable-5-2']
  const [cap, floor] = [(name: string) => ({ options: { max_tier: name } }), (name: string) => ({ options: { min_tier: name } })]
  const [lists, rests] = [(...availableModels: string[]) => ({ settings: { user: { availableModels } } }), (name: string) => ({ marks: { [name]: { until: NOW + 1, fails: 2, why: 'x' } } })]
  const [mine, theirs] = [(rule: object) => ({ user: { agents: { mine: rule } } }), (rule: object) => ({ project: { agents: { mine: rule } } })]
  const [run, stage, all] = [{ CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet' }, { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'haiku' }, { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1' }]
  const redo = { description: 'Redo: x', last: { level: 'standard', model: 'sonnet', effort: 'medium' } }
  const told: [string, string][] = [
    [line(opus, {}, { model: 'haiku' }), 'Haiku · Claude picked it'],
    [line(opus, {}), "Opus · its conversation's model"],
    [line(opus, {}, { agent: 'Explore' }), 'Haiku · from Opus: it only finds and reads'],
    [line(opus, {}, {}, { model: 'sonnet' }), "Sonnet · the agent's own model"],
    [line(opus, {}, { agent: 'claude-code-guide' }), "Haiku · the agent's own model"],
    [line(opus, mine({ model: 'sonnet' })), 'Sonnet · from Opus: a rule picks it'],
    // A limit, a list or a resting model is named only where it moved the call.
    [line(fable, cap('opus'), { model: 'fable' }), 'Opus · from Fable: your limit is Opus'],
    [line(opus, cap('sonnet'), { agent: 'Explore' }), 'Haiku · from Opus: it only finds and reads'],
    [line(opus, floor('sonnet'), { model: 'haiku' }), 'Sonnet · from Haiku: your minimum is Sonnet'],
    [line(opus, floor('sonnet')), "Opus · its conversation's model"],
    [line(opus, floor('sonnet'), { model: 'sonnet' }), 'Sonnet · Claude picked it'],
    [line(sonnet, lists('sonnet', 'haiku'), { model: 'opus' }), 'Sonnet · from Opus: not allowed here'],
    [line(sonnet, lists('sonnet', 'opus'), { agent: 'Explore' }), 'Sonnet · Haiku is not allowed here'],
    [line(sonnet, { ...lists('sonnet', 'haiku'), env: { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' } }), 'Sonnet · from Opus: not allowed here'],
    [line(fable, rests('opus'), { model: 'opus' }), 'Fable · from Opus: resting after failed calls'],
    [line(opus, rests('opus'), { agent: 'Explore' }), 'Haiku · from Opus: it only finds and reads'],
    // Not where a rule or the agent's own file chose a weaker one, which no limit moved.
    [line(opus, { ...mine({ model: 'haiku' }), ...lists('haiku', 'sonnet') }), 'Haiku · from Opus: a rule picks it'],
    [line(opus, { ...mine({ model: 'haiku' }), ...cap('sonnet') }), 'Haiku · from Opus: a rule picks it'],
    [line(opus, { ...mine({ model: 'haiku' }), ...rests('opus') }), 'Haiku · from Opus: a rule picks it'],
    [line(opus, { user: { unnamed: { needs: 2, effort: 'medium' } }, ...cap('sonnet') }), 'Sonnet · from Opus: a rule picks it'],
    [line(opus, { ...mine({ model: 'opus' }), ...cap('sonnet') }), 'Sonnet · from Opus: your limit is Sonnet'],
    [line(opus, { ...mine({ model: 'sonnet' }), ...lists('haiku', 'opus') }), 'Opus · Sonnet is not allowed here'],
    [line(opus, { settings: { user: { modelOverrides: { [sonnet]: fable } } } }, { from: sonnet }), 'Haiku · from Sonnet: set to another model here'],
    [line(sonnet, { ...floor('fable'), ...lists('sonnet', 'haiku', 'opus') }), "Opus · from Sonnet: your minimum can't be held here"],
    // But where one did, that decided where the call ends, also between the model it came from and the one that was chosen for it.
    [line(opus, cap('sonnet'), { model: 'haiku' }, { model: 'opus' }), 'Sonnet · from Haiku: your limit is Sonnet'],
    [line(opus, { ...mine({ model: 'haiku' }), ...floor('sonnet') }), 'Sonnet · from Opus: your minimum is Sonnet'],
    [line(opus, floor('sonnet'), { agent: 'Explore' }), 'Sonnet · from Opus: your minimum is Sonnet'],
    [line(opus, lists('sonnet', 'opus'), { agent: 'Explore' }), 'Sonnet · from Opus: Haiku is not allowed here'],
    [line(opus, lists('sonnet', 'haiku'), { model: 'haiku' }, { model: 'opus' }), 'Sonnet · from Haiku: Opus is not allowed here'],
    [line(opus, {}, { model: 'haiku' }, { model: 'fable', source: 'project' }), "Opus · from Haiku: a project's file can't raise it higher"],
    [line(sonnet, floor('sonnet'), { agent: 'Explore' }), 'Sonnet · your minimum is Sonnet'],
    // A rule's level that a limit, a list or a rest takes down again isn't why the call runs on less.
    [line(opus, { ...mine({ level: 'hardest' }), ...cap('sonnet') }), 'Sonnet · from Opus: your limit is Sonnet'],
    [line(opus, { ...mine({ level: 'complex' }), ...cap('sonnet') }, { model: 'opus' }), 'Sonnet · from Opus: your limit is Sonnet'],
    [line(fable, { ...mine({ level: 'frontier' }), ...cap('opus') }), 'Opus · from Fable: your limit is Opus'],
    [line(opus, { ...mine({ level: 'hardest' }), ...lists('sonnet', 'haiku') }, { model: 'opus' }), 'Sonnet · from Opus: not allowed here'],
    [line(sonnet, { ...mine({ level: 'hardest' }), ...rests('opus') }), 'Sonnet · Opus is resting after failed calls'],
    [line(opus, { ...mine({ level: 'hardest' }), ...rests('opus') }), 'Opus · a rule picks it'], // the conversation's own, which answers right now
    // Where the lists leave nothing to name, and where nobody knows what runs.
    [line('claude-haiku-5-5', { settings: { user: { modelOverrides: { 'claude-haiku-5-5': opus } } } }), 'Haiku · no other model is allowed here'],
    [line(fable, { env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-haiku-4-5' } }, { agent: 'Explore' }), "(Claude Code's own choice)"],
    [line('my-gateway', {}, { agent: 'Explore' }), "(its conversation's model isn't known)"],
    [line(opus, {}, {}, { unread: true }), "(its file can't be read here)"],
    [line(opus, {}, {}, { unread: true, isPast: true, source: 'project' }), "Opus · its file wasn't read: too many agent files"],
    [line(opus, cap('sonnet'), {}, { unread: true, isPast: true, source: 'project' }), 'Sonnet · from Opus: your limit is Sonnet'],
    [line(opus, { env: run, ...lists('sonnet', 'opus') }, {}, { model: 'my-gateway-model' }), '(my-gateway-model is not allowed here)'],
    // A closed name is given as a version or a gateway has it, and is never taken for the model that ran.
    [line(opus, { env: { ...run, CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'my-gateway-model' }, ...lists('opus', 'sonnet') }, { kind: 'workflow' }), 'Sonnet · my-gateway-model is not allowed here'],
    [line(opus, { env: { ...run, CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'claude-opus-4-5-20251101' }, ...lists(opus, 'sonnet') }, { kind: 'workflow' }), 'Sonnet · Opus 4.5 is not allowed here'],
    [line(opus, { env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'opus' }, ...lists('sonnet') }, { kind: 'workflow' }), "Opus · its conversation's model"],
    [line(sonnet, { ...mine({ level: 'hardest' }), ...floor('opus'), ...lists('haiku', 'sonnet') }, {}, { model: 'haiku' }), "Sonnet · from Haiku: your minimum can't be held here"],
    // A rule's level raises a call, whoever named its model.
    [line(opus, mine({ level: 'complex' }), { model: 'haiku' }), 'Opus · from Haiku: a rule picks it'],
    [line(opus, mine({ level: 'complex' }), {}, { model: 'haiku' }), 'Opus · from Haiku: a rule picks it'],
    [line(opus, { ...mine({ level: 'complex' }), env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' } }), 'Opus · from Haiku: a rule picks it'],
    [line(opus, { ...mine({ level: 'complex' }), ...cap('sonnet') }, { model: 'haiku' }), 'Sonnet · from Haiku: your limit is Sonnet'],
    [line(opus, { ...mine({ level: 'standard' }), ...floor('opus') }, { model: 'haiku' }), 'Opus · from Haiku: your minimum is Opus'],
    [line(opus, mine({ level: 'complex' }), { model: 'opus' }), 'Opus · Claude picked it'],
    // A project's file raises no call past the session's model, and one that asks for less changes nothing.
    [line(opus, {}, {}, { model: 'fable', source: 'project' }), "Opus · from Fable: a project's file can't raise it higher"],
    [line(opus, theirs({ model: 'fable' })), "Opus · a project's file can't raise it higher"],
    [line(opus, { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'fable' } }, { pins: ['CLAUDE_CODE_SUBAGENT_MODEL'] }), "Opus · from Fable: a project's file can't raise it higher"],
    [line(opus, theirs({ model: 'sonnet' })), "Opus · its conversation's model"],
    [line(opus, theirs({ model: 'haiku' }), {}, { model: 'sonnet' }), "Sonnet · the agent's own model"],
    [line(opus, { project: { agents: { Explore: { model: 'haiku' } } } }, { agent: 'Explore' }), 'Haiku · from Opus: it only finds and reads'],
    // A variable chooses, for all agents or for those that nothing names a model for.
    [line(opus, { env: run }), 'Sonnet · the default for agents'],
    [line(opus, { env: run }, { model: 'haiku' }), 'Haiku · Claude picked it'],
    [line(opus, { env: { ...run, ...all } }, { model: 'opus' }), 'Sonnet · set for every agent'],
    [line(opus, { env: all }, { model: 'haiku' }), 'Opus · set for every agent'],
    [line(opus, { env: stage }, { model: 'opus', kind: 'workflow' }), 'Haiku · set for every workflow agent'],
    [line(opus, mine({ route: false }), { model: 'haiku' }), 'Haiku · a rule leaves it alone'],
    [line(opus, cap('opus'), { model: 'my-model' }), "Opus · your limits don't know the model Claude named"],
    [line('my-gateway', cap('sonnet')), 'Sonnet · your limit is Sonnet'],
    [line(opus, {}, { agent: 'fork' }), "Opus · its conversation's model"],
    [line(opus, {}, { ...redo, model: 'sonnet' }), 'Opus · from Sonnet: a second try, one step up'],
    [line(opus, {}, { ...redo, model: 'fable' }), 'Fable · a second try, Claude picked it'],
    [line(sonnet, cap('sonnet'), { ...redo, last: { ...redo.last, effort: 'max' } }), 'Sonnet · a second try, no step left'],
    [line(sonnet, { ...mine({ model: 'haiku' }), ...cap('fable') }, { ...redo, last: null, model: 'fable' }), 'Sonnet · from Fable: a second try, a rule picks it'],
    [line(opus, cap('sonnet'), { ...redo, last: { ...redo.last, model: 'opus' } }), 'Sonnet · from Opus: a second try, your limit is Sonnet'],
    [line(opus, lists('haiku', 'sonnet'), { ...redo, last: { ...redo.last, model: 'opus' } }), 'Opus · a second try, one step up'],
    [line(sonnet, lists('haiku', 'sonnet'), { ...redo, last: { ...redo.last, model: 'opus' } }), 'Sonnet · a second try, Opus is not allowed here'],
    [line(sonnet, rests('opus'), { ...redo, last: { ...redo.last, model: 'opus' } }), 'Sonnet · a second try, Opus is resting after failed calls'],
  ]
  assert.deepEqual(told.map(([is]) => is), told.map(([, should]) => should))
})

test('the picture of a terminal on the site is what the plugin draws of the same calls', () => {
  const HUES: Record<string, string> = { planMode: 'h', suggestion: 's', claude: 'o', autoAccept: 'f', ...Object.fromEntries(FAMILIES.map((name, at) => [figureOf(name).body, 'HSOF'[at]])) } // the classes of the page
  const QUARTERS = ' ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█' // the first has none of its four quarters filled, the last has all
  type Run = [look: string, text: string]
  const lookOf = ({ color, dim, dimColor, strong, weight }: Record<string, any>): string => (color && color !== 'text' ? HUES[color]! : dim || dimColor ? 'd' : '') + (strong || weight ? 'b' : '')
  /** The cells around an eye: what of them is the figure, and the rest is the eye. */
  const eyed = ({ color, backgroundColor: back, children }: Record<string, any>): Run => (color === INK ? [`${HUES[back]} e`, [...children].map(cell => QUARTERS[15 - QUARTERS.indexOf(cell)] ?? cell).join('')] : [`${HUES[color]} e`, children])
  const runsOf = (node: any, look = ''): Run[] => {
    if (typeof node === 'string') return [[look, node]]
    if (node.type === 'Client') return runsOf(stillOf(node))
    if (node.props.backgroundColor) return [eyed(node.props)]
    return node.props.label ? [['', `[ ${node.props.label} ]`]] : below(node).flatMap(one => runsOf(one, lookOf(node.props) || look))
  }
  const CELLS: Record<string, string> = { k1: '▁', k2: '▃', k3: '▅', k4: '▇', lid: '▆' }
  const onPage = (html: string): Run[] => {
    const looks = ['']
    return [...html.matchAll(/<span class="([^"]*)">|(<\/span>)|<i class="([^"]*)"(?: style="width:(\d+)ch")?>(.?)<\/i>|<[^>]+>|([^<]+)/g)].flatMap(([, opens, closes, cell, width = 1, mark, text]): Run[] => {
      if (opens !== undefined) looks.push(opens === 'wide' ? looks.at(-1)! : opens.replace(' ', ''))
      if (closes) looks.pop()
      const parts = cell?.startsWith('x ') ? cell.split(' ') : undefined
      if (parts) return [[`${looks.at(-1)}${parts.includes('eye') ? ' e' : ''}`, QUARTERS[['nw', 'ne', 'sw', 'se'].reduce((sum, part, bit) => sum + (parts.includes(part) ? 1 << bit : 0), 0)]!.repeat(Number(width))]]
      const words = cell === undefined ? text : mark || CELLS[cell]!
      return words ? [[looks.at(-1)!, words]] : []
    })
  }
  /** The words in their colors. The spaces go, since a line of the page breaks where the terminal's wraps. */
  const inked = (runs: Run[]): string[] => runs.map(([look, text]) => [look, text.replace(/\s/g, '')] as Run).filter(([, text]) => text)
    .reduce<Run[]>((all, [look, text]) => (all.at(-1)?.[0] === look ? [...all.slice(0, -1), [look, all.at(-1)![1] + text]] : [...all, [look, text]]), []).map(run => run.join(' '))

  const [haiku, sonnet, opus] = ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6']
  const redo = { description: 'Redo: x', last: { level: 'standard', model: 'sonnet', effort: 'medium' } }
  const calls = ([['find the webhook endpoint', haiku, 21, 0.004, { agent: 'Explore' }], ['write the retry helper', sonnet, 184, 0.118, { model: 'sonnet' }], ['fix the flaky webhook test', sonnet, 97, 0.061, { model: 'sonnet' }],
    ['review the retry design', opus, 263, 0.412, {}], ['Redo: fix the flaky webhook test', opus, 72, 0.136, redo, true], ['update the API docs', sonnet, 41, 0.034, { model: 'sonnet' }, true]] as const)
    .map(([name, ran, seconds, usd, call, isWorking]) => ({ name, usd, ms: seconds * 1000, isWorking, route: { ...routed(opus, {}, call), ran, effort: 'medium' } }))
  const view = { ...VIEW, routes: Object.fromEntries(calls.map(({ route }, at) => [`c${at}`, route])) }
  const board = { ...BOARD, model: opus, agents: calls.map(({ name, usd, ms, isWorking, route }, at) => agent(`c${at}`, { name, call: `c${at}`, model: route.ran, usd, ...(isWorking ? { status: 'running', started: NOW - ms } : { ms }) })) }

  const page = readFileSync(fileURLToPath(new URL('../../site/index.html', import.meta.url).href), 'utf8').replace(/\r/g, '')
  const partOf = (from: string, to: string): string => page.split(from)[1]!.split(to)[0]!
  assert.deepEqual([...page.matchAll(/<div class="said">(.*?)<\/div>/g)].map(([, said]) => inked(onPage(said!))),
    calls.map(({ route, ms, usd, isWorking }) => inked(callParts({ ...route, ...(isWorking ? {} : { ms, usd }) }, 'bars').map(part => [lookOf(part), part.text]))))
  for (const [columns, html] of [[62, partOf('<div class="pane big">\n', '</div>\n</div>')], [44, partOf('<div class="pane small">\n', '</div>\n</div>')]] as const) {
    const [pane, rows] = [terminalPane(kit(), shown({ view, board, look: FIRST }), columns, 80), html.split('\n')]
    assert.deepEqual(inked(onPage(html)), inked(runsOf(pane)), `${columns} columns`)
    assert.equal(rows.length, sizeOf(pane, columns).rows)
    for (const row of rows) assert.ok(onPage(row).map(([, text]) => text).join('').length <= columns - 3, row)
  }
  const status = partOf('<div class="status">', '</div>')
  for (const [columns, html] of [[120, status], [48, status.replace(/<span class="wide">.*?<\/span>/, '')]] as const) {
    assert.deepEqual(inked(onPage(html)), inked([...FIRST.sign(sceneOf({ view, board, now: NOW, manner: 'bars' })), ...statusParts(board, 'bars', columns - 9)].map(part => [lookOf(part), part.text])), `${columns} columns`)
  }
})

test('the pane in the guide, and the line that opens it, are what the plugin draws of the same calls', async () => {
  const wordsOf = (node: any): string => (typeof node === 'string' ? node : node.type === 'Client' ? wordsOf(stillOf(node)) : node.props.label ? `[ ${node.props.label} ]` : below(node).map(wordsOf).join(''))
  const opus = 'claude-opus-5-6'
  const calls = ([['find the webhook endpoint', 'claude-haiku-5-5', 21, 0.004, { agent: 'Explore' }], ['fix the flaky webhook test', 'claude-sonnet-5-6', 97, 0.061, { model: 'sonnet' }], ['review the retry design', opus, 263, 0.412, {}]] as const)
    .map(([name, model, seconds, usd, call], at) => ({ row: agent(`c${at}`, { name, call: `c${at}`, model, usd, ms: seconds * 1000 }), route: { ...routed(opus, {}, call), ran: model, effort: 'medium' } }))
  const view = { ...VIEW, routes: Object.fromEntries(calls.map(({ route }, at) => [`c${at}`, route])) }
  const { now: _, ...rest } = BOARD
  const page = readFileSync(fileURLToPath(new URL('../../docs/GUIDE.md', import.meta.url).href), 'utf8').replace(/\r/g, '')
  const [line, drawn] = [...page.matchAll(/```text\n(▁▃▅▇ Model Router[^]*?)```/g)].map(([, block]) => block!) as [string, string]
  assert.equal(line.replace(/\s/g, ''), wordsOf(await drawOffer(engine().$, { surface: 'terminal', viewport: { isFullscreen: false }, props: {} } as any, false, none, { type: 'engine', ref: 1 } as any)).replace(/\s/g, ''))
  const pane = terminalPane(kit(), shown({ view, look: FIRST, board: { ...rest, model: opus, agents: calls.map(({ row }) => row) } }), Math.max(...drawn.split('\n').map(line => line.length)) + 5, 80)
  assert.equal(drawn.replace(/\s/g, ''), wordsOf(pane).replace(/\s/g, ''))
})

test('the short reason says what decided where a call ended, on any machine and for any call', () => {
  const [COUNT, SEED] = [Number(process.env.SWEEP ?? 5000), Number(process.env.SEED ?? 5)]
  const seen = new Map<string, number>()
  for (const [n, { user, project, options, env, sources: settings, parent, nested, sessionModel, switched, health, call }] of cases(COUNT, SEED).entries()) {
    const kind = (['subagent', 'subagent', 'teammate', 'workflow'] as const)[n % 4]!
    const definition = kind !== 'subagent' ? null : n % 9 === 0 && call.definition ? { source: ['user', 'plugin', 'project'][n % 3]!, name: call.agent, unread: true } : call.definition
    const marks = Object.fromEntries(health.down.map(name => [name, { until: NOW + 1 }]))
    const routed = (opts: Record<string, unknown>) => {
      const world = worldOf({ files: { shipped, user, project }, options: opts, env: new Map(env), settings, switched, now: NOW, marks })
      const setup = new Setup(world.from({ parent, nested, sessionModel }))
      return { setup, ...routeCall(setup, { ...call, definition, kind, ...world.around } as Parameters<typeof routeCall>[1]) }
    }
    const { setup, facts, decision, ends } = routed(options)
    const { because, was, noStep, escalatedFrom } = decision
    const { reg, input: { options: { cap, floor, force, mode, subagentModel, workflowModel } } } = setup
    const why = whyOf(decision)
    const say = `${n}: ${why}; ${decision.reason}`
    assert.equal(because === null, decision.action === 'deny', say)
    if (!because) { assert.equal(why, undefined); continue }
    if (because.kind === 'off') { assert.deepEqual([why, mode], [undefined, 'off'], say); continue } // no line stands under a call then
    assert.match(why!, /^(?:a second try, )?[A-Za-z0-9][^,…]*[a-z0-9]$/, say)
    assert.doesNotMatch(why!, /undefined|null|  /, say)
    assert.doesNotMatch(`${why} ${decision.reason}`, /\b(?:parent|caller)/, say) // the card has one word for it, `conversation`, in both
    assert.equal(why!.includes('the model named'), !!because.on && !plainName(because.on), say) // a name with a line break or a space in it is never drawn
    seen.set(because.kind, (seen.get(because.kind) ?? 0) + 1)

    const ended = decision.model ?? was
    const rule = reg.data.rules.get(call.agent)
    const { kind: by, on = '' } = because
    const { model: named } = call.toolInput
    // An ID that opens a family leaves its alias closed, which a variable can still name.
    const isShut = facts.closed.has(reg.family(on) ?? '') || facts.opened.has(on) || facts.blocked.has(on)
    const file = facts.definition?.model
    const ran = reg.family(facts.earlier?.model)
    const runs = (name: string | null) => name && (facts.runs.get(name) ?? name)
    // A pin can run a model named under the floor inside it.
    const runsBelow = reg.stronger(floor, runsAs(reg, facts, decision.version ?? decision.model ?? (was === facts.parent && reg.family(parent) ? parent : was)))
    const isBelow = runsBelow || reg.stronger(floor, ended)
    /** Without the limit the call is refused, ends elsewhere, goes out as it came, needs no name written on it or is decided another way, or something else that holds it takes the limit's place. */
    const isHeldBy = (limit: string): boolean => {
      const free = routed({ ...options, [limit]: 'none' }).decision
      const first = ({ reason }: Decision): string => reason.split(';')[0]!
      const isWritten = ({ reason }: Decision): boolean => reason.includes('; the router writes ')
      return !free.because || (free.model ?? free.was) !== ended || (free.action === 'keep' && decision.action === 'rewrite') || free.was !== was || first(free) !== first(decision) || (isWritten(decision) && !isWritten(free)) || ['closed', 'rests', 'moved', 'project', 'none', 'cap', 'floor', 'short', 'up', 'same'].includes(free.because.kind)
        || (free.because.kind === 'rule' && (!!escalatedFrom || / the user set /.test(decision.reason))) // it brings the call or its redo to the same model
    }
    const holds: Record<typeof by, () => boolean> = {
      call: () => !!named && (!ended || ended === runsAs(reg, facts, named)),
      rule: () => !!rule || !!reg.data.unnamed,
      agent: () => !!file || facts.definition?.source === 'builtin',
      finder: () => call.agent === 'Explore' && !named,
      caller: () => ended === facts.parent || (kind === 'workflow' && ended === facts.session) || (call.agent === 'fork' && !ended),
      past: () => !!facts.definition?.isPast && ended === facts.parent,
      claude: () => !ended && !!facts.parent,
      variable: () => !!subagentModel && !named && !file,
      force: () => force,
      stage: () => kind === 'workflow' && !!workflowModel,
      cap: () => on === cap && !reg.stronger(runs(ended), cap) && isHeldBy('max_tier'),
      floor: () => on === floor && !runsBelow && isHeldBy('min_tier'),
      short: () => on === floor && isBelow,
      closed: () => isShut && ended !== on,
      rests: () => health.down.includes(on) && ended !== on,
      moved: () => facts.runs.has(on) && ended !== on,
      project: () => !!decision.held || (!!escalatedFrom && !!decision.bound),
      up: () => !!escalatedFrom && !noStep && !(reg.stronger(ran, ended) && reg.stronger(ran, runs(ended))),
      same: () => noStep && [ended, ends, ...setup.mayRun(ended).keys()].some(way => !reg.stronger(way, ran)), // a step up is one that every setting surely lets it have
      spared: () => rule?.route === false,
      none: () => /^(?:the call names .* can place it; )?(?:availableModels and deniedModels leave no model|the settings here leave no model|no model a call can name) /.test(decision.reason),
      unplaced: () => !!named && !reg.family(named),
      unread: () => !facts.definition || !!facts.definition.unread || !!facts.definition.modelUnread,
      settings: () => facts.unread.length > 0,
      unknown: () => !facts.parent,
    }
    assert.ok(holds[by](), say)
    // Where a limit moved a first run, nothing else is named for it, whatever chose the model that gave way.
    const moved = escalatedFrom ? undefined : / the user set \(\w+\), so it runs on |; raised to (?:the floor|\w+ for the floor) the user set /.exec(decision.reason)?.[0]
    if (moved) assert.ok(['cap', 'floor', 'short'].includes(by), say)
    // Only what no call can move, and what routing leaves alone, runs under the minimum with another reason.
    if (ended && runsBelow && reg.stronger(floor, ended) && !force && !(kind === 'workflow' && workflowModel)) assert.ok(['short', 'spared', 'none', 'settings', 'unread'].includes(by), say)
  }
  console.log(`# ${JSON.stringify(Object.fromEntries([...seen].sort()))}`)
})

const desk = (calls: [string, string][] = []): Desk => ({ routes: new Map(), calls: new Map(calls), seen: new Map(), past: [], routing: () => true, asked: () => undefined, sent: {} })
const given = (more: Partial<Given> = {}): Given => ({ cap: null, floor: null, floorIgnored: null, session: { model: null, effort: null }, rungs: [], ...more })
const LISTED = (id: string, more: object = {}): any => ({ id, type: 'general-purpose', status: 'running', description: `task ${id}`, startTime: 1, model: 'claude-sonnet-5-5', ...more })
const start = (mine: Desk, id: string, call?: string, name = `task ${id}`): void => began(mine, id, call, { name, type: 'general-purpose', now: NOW })

test('the board joins each agent to its call and carries what Claude Code keeps for it', () => {
  const mine = { ...desk([['b', 't2']]), routing: () => false }
  const board = boardOf([LISTED('b', { startTime: 2, cost: { usd: 0.5 }, label: 'Reading', tokenCount: 70, lastRequest: { model: 'claude-haiku-4-5', effort: 'low' } }),
    LISTED('a', { status: 'failed', cost: { usd: 1, hasUnknownPrice: true }, effort: 'high' })], mine, 'claude-opus-5-5', { agents: [agent('a', { call: 't1' })] }, NOW)
  assert.deepEqual(board, { model: 'claude-opus-5-5', routing: false, now: NOW, agents: [
    { id: 'a', name: 'task a', status: 'failed', call: 't1', started: 1, type: 'general-purpose', model: 'claude-sonnet-5-5', effort: 'high', usd: 1, unpriced: true },
    { id: 'b', name: 'task b', status: 'running', call: 't2', started: 2, type: 'general-purpose', doing: 'Reading', model: 'claude-haiku-4-5', effort: 'low', usd: 0.5, tokens: 70 }] })
})

test('an agent at work shows the model and the effort of the request under way, which Claude Code lists once it is answered', async () => {
  const mine = { ...desk(), asked: () => ({ models: ['claude-opus-5-5', 'claude-sonnet-5-5'], effort: 'low' }) }
  start(mine, 'w', 'w')
  const drawn = (status: string): unknown => boardOf([LISTED('a', { status, model: 'claude-opus-5-5', effort: 'high' })], mine, undefined, undefined, NOW).agents.map(({ id, model, effort }) => [id, model, effort])
  const stage = ['w', 'claude-sonnet-5-5', 'low'] // a workflow's, which is never listed
  assert.deepEqual([drawn('running'), drawn('completed')], [[stage, ['a', 'claude-sonnet-5-5', 'low']], [stage, ['a', 'claude-opus-5-5', 'high']]])
  // The router's own hold sends an alias, which tells no more than the version of the last answer.
  const held = (...models: string[]) => boardOf([LISTED('a', { model: 'claude-fable-5-2' })], { ...desk(), asked: () => ({ models, effort: null }) }, undefined, undefined, NOW).agents[0]!.model
  assert.deepEqual([held('opus'), held('opus', 'claude-opus-5-5'), held('claude-opus-5-5', 'opus'), held('fable')], ['opus', 'claude-opus-5-5', 'claude-opus-5-5', 'claude-fable-5-2'])
  // A fork runs on its conversation's model, and each request of it is held to the limit.
  const s = await play({ isInteractive: true, options: { max_tier: 'sonnet' } })
  await s.agent({ subagent_type: 'fork' }, { work: async () => {
    await s.rest()
    const { agents } = (await s.state.get('model-router.board')) as any
    assert.match(agents[0].model, /sonnet/)
  } })
})

test('a forked skill that is through is done, and a teammate between turns or an agent held by its own work waits', () => {
  const states = (...tasks: [string, string][]) => counts(boardOf(tasks.map(([status, taskStatus], at) => LISTED(`s${at}`, { status, taskStatus })), desk(), undefined, undefined, NOW).agents)
  assert.deepEqual(states(['idle', 'completed']), [{ state: 'done', count: 1 }])
  assert.deepEqual(states(['idle', 'running'], ['waiting', 'completed']), [{ state: 'waiting', count: 2 }])
})

test('what a run came to is kept for the pane and for the line under its call', () => {
  const mine = desk([['a', 't1']])
  mine.routes.set('t1', { model: 'sonnet' })
  start(mine, 'a', 't1')
  noted(mine, 'a', { status: 'completed', now: NOW + 7000, cost: { usd: 0.03 }, model: 'claude-sonnet-5-5', effort: 'medium' })
  noted(mine, 'zz', { status: 'completed', now: NOW }) // one this mod never saw start
  assert.deepEqual(mine.routes.get('t1'), { model: 'sonnet', ran: 'claude-sonnet-5-5', effort: 'medium', ms: 7000, usd: 0.03 })
  // Claude Code lists it as running for a moment more, then no longer.
  assert.deepEqual(boardOf([LISTED('a')], mine, undefined, undefined, NOW).agents.map(one => [one.status, one.ms]), [['completed', 7000]])
  const board = boardOf([], mine, undefined, undefined, NOW)
  assert.deepEqual([board.now, board.agents[0]!.status, board.agents[0]!.usd], [undefined, 'completed', 0.03])
  woke(mine, 'a', 'go on', NOW + 60_000)
  assert.deepEqual(boardOf([LISTED('a')], mine, undefined, undefined, NOW + 61_000).agents.map(one => [one.status, one.ms, one.started]), [['running', undefined, NOW + 53_000]], 'its time goes on from the 7 s it had')
})

test('an agent\'s time is that of all its runs, with what its own agents held it and without what it was idle', () => {
  const ran = (text: string, isHeard = true): unknown => {
    const mine = desk()
    start(mine, 'a')
    if (isHeard) noted(mine, 'a', { status: 'completed', now: NOW + 2000 })
    woke(mine, 'a', text, NOW + 7000)
    noted(mine, 'a', { status: 'completed', now: NOW + 8000 })
    return mine.seen.get('a')!.ms
  }
  assert.deepEqual([ran('Do more'), ran('[SYSTEM NOTIFICATION]\n<task-notification>\n<task-id>b</task-id>'), ran('Do more', false)], [3000, 8000, 8000])
  // Claude Code had dropped it from its list, and lists it anew from the message on.
  const mine = desk()
  start(mine, 'a')
  noted(mine, 'a', { status: 'completed', now: NOW + 2000 })
  woke(mine, 'a', 'Do more', NOW + 60_000)
  assert.equal(boardOf([LISTED('a', { startTime: NOW + 60_000 })], mine, undefined, undefined, NOW + 61_000).agents[0]!.started, NOW + 58_000)
  noted(mine, 'a', { status: 'completed', now: NOW + 61_000 })
  assert.equal(mine.seen.get('a')!.ms, 3000)
})

test('a cost Claude Code no longer has when the run ends is not taken from a figure read on the way', () => {
  const mine = desk()
  start(mine, 'a')
  boardOf([LISTED('a', { cost: { usd: 0.01 } })], mine, undefined, undefined, NOW)
  noted(mine, 'a', { status: 'completed', now: NOW + 1 })
  assert.equal(mine.seen.get('a')!.usd, undefined)
})

test('an agent that just started shows the model it was given, before Claude Code lists it', () => {
  const mine = desk()
  began(mine, 'a', 'a', { name: 'x', type: 'Explore', model: 'claude-haiku-5-5', now: NOW })
  assert.equal(boardOf([], mine, undefined, undefined, NOW).agents[0]!.model, 'claude-haiku-5-5')
})

test('what an agent is doing goes once Claude Code no longer says it, and as the agent ends', () => {
  const mine = desk()
  start(mine, 'a')
  const doing = (...listed: any[]): unknown => boardOf(listed, mine, undefined, undefined, NOW).agents[0]!.doing
  const reads = LISTED('a', { label: 'Reading' })
  assert.deepEqual([doing(reads), doing(LISTED('a')), doing(reads)], ['Reading', undefined, 'Reading'])
  noted(mine, 'a', { status: 'completed', now: NOW })
  assert.deepEqual([doing(), doing(reads), doing({ ...reads, status: 'completed' })], [undefined, undefined, undefined], 'the label stays')
})

test('an agent that ended before its first answer keeps the model its requests went out on', () => {
  const shown = (before: string | undefined, more: object): string | undefined => {
    const mine = desk()
    start(mine, 'a')
    boardOf([LISTED('a', { model: 'claude-opus-5-6' })], mine, undefined, undefined, NOW)
    noted(mine, 'a', { status: 'failed', now: NOW + 5, model: before })
    return boardOf([LISTED('a', { model: 'claude-opus-5-6', status: 'failed', ...more })], mine, undefined, undefined, NOW + 9).agents[0]!.model
  }
  assert.equal(shown('claude-sonnet-5-6', {}), 'claude-sonnet-5-6', "Claude Code lists only the agent's own then")
  assert.equal(shown('claude-sonnet-5-6', { lastRequest: { model: 'claude-haiku-5-5' } }), 'claude-haiku-5-5', 'the request that was answered counts')
  assert.equal(shown(undefined, {}), 'claude-opus-5-6', 'where nothing else tells')
})

test("while this mod has Claude Code's summaries off an agent's last one is left out, and comes back with the next", () => {
  let isQuiet = false
  const mine = { ...desk(), isQuiet: () => isQuiet }
  start(mine, 'a')
  const drawn = (label: string): unknown[] => {
    const [row] = boardOf([LISTED('a', { label })], mine, undefined, undefined, NOW).agents
    return [row!.name, row!.doing, labelNow(mine, LISTED('a', { label }))]
  }
  const own = ['task a', undefined, 'task a']
  assert.deepEqual([drawn('task a'), drawn('Reading')], [own, ['task a', 'Reading', 'Reading']])
  isQuiet = true
  assert.deepEqual([drawn('Reading'), drawn('Testing')], [own, own], 'one that was under way too')
  isQuiet = false
  assert.deepEqual([drawn('Testing'), drawn('Writing'), drawn('Testing')], [own, ['task a', 'Writing', 'Writing'], ['task a', 'Testing', 'Testing']])
  assert.equal(labelNow({ isQuiet: () => true }, { id: 'b', label: 'Reading', description: '' }), 'Reading', 'one with no description has no other name')
})

test('an agent Claude Code no longer lists stays as it was last seen, also where the mod loads again', () => {
  const mine = desk()
  for (const id of ['a', 'b']) start(mine, id)
  noted(mine, 'a', { status: 'completed', now: NOW + 4000 })
  const last = boardOf([], mine, undefined, undefined, NOW)
  assert.deepEqual(last.agents.map(one => one.status), ['completed', 'ended'])
  assert.deepEqual(boardOf([], desk(), undefined, last, NOW).agents, last.agents)
  const stage = agent('w', { call: 'w', status: 'running' }) // a workflow's, which is never listed
  assert.equal(boardOf([], desk(), undefined, { agents: [stage] }, NOW).agents[0]!.status, 'running')
  const [woken] = boardOf([LISTED('a')], desk(), undefined, last, NOW + 9000).agents
  assert.deepEqual([last.agents[0]!.ms, woken!.status, woken!.ms, woken!.started], [4000, 'running', undefined, NOW + 5000], 'a message woke it while the plugin was off')
  const loaded = desk()
  start(loaded, 'new', 't9')
  assert.deepEqual(boardOf([LISTED('new', { startTime: 9 })], loaded, undefined, last, NOW).agents.map(one => one.id), ['a', 'b', 'new'])
  const listed = [LISTED('late', { startTime: 2 }), LISTED('early', { startTime: 1 })]
  assert.deepEqual(boardOf(listed, desk(), undefined, undefined, NOW).agents.map(one => one.id), ['early', 'late'], 'oldest first, whatever the order of the list')
})

test('after a clear, an agent of the old conversation is left out unless it still runs', () => {
  const mine = desk()
  const list = (...rows: [string, string][]) => boardOf(rows.map(([id, status]) => LISTED(id, { status })), mine, undefined, { agents: [agent('a')] }, NOW).agents.map(one => one.id)
  for (const id of ['a', 'b']) start(mine, id)
  forget(mine)
  assert.deepEqual(list(['a', 'completed'], ['b', 'running']), ['b'])
  start(mine, 'c')
  assert.deepEqual(list(['a', 'completed'], ['b', 'completed'], ['c', 'completed']), ['b', 'c'])
  // A change of an option loads the mod again, which finds only the last board.
  const listed = ['a', 'b', 'c'].map(id => LISTED(id, { status: 'completed' }))
  const [last, loaded] = [boardOf(listed, mine, undefined, undefined, NOW), desk()]
  for (const prior of [last, undefined]) assert.deepEqual(boardOf(listed, loaded, undefined, prior, NOW).agents.map(one => one.id), ['b', 'c'])
  assert.equal(boardOf([], mine, undefined, undefined, NOW).old, undefined, 'none that Claude Code no longer lists')
  // One of them that works again after a reload takes nothing out of what the new conversation's agents came to.
  const [again, board] = [desk(), { agents: [], past: [{ status: 'completed', count: 3, usd: 0.3 }], old: ['a'] }]
  boardOf([LISTED('a', { status: 'completed', cost: { usd: 0.5 } })], again, undefined, board, NOW)
  woke(again, 'a', 'go on', NOW)
  const { agents: [row], past } = boardOf([LISTED('a')], again, undefined, undefined, NOW + 1000)
  assert.deepEqual([row!.started, past], [NOW, board.past], 'its time starts anew')
})

test('an agent at work across a clear keeps the time it had, and the call its reason stands with, also where the mod had loaded again', () => {
  const mine = desk()
  start(mine, 'a')
  noted(mine, 'a', { status: 'completed', now: NOW + 2000 })
  woke(mine, 'a', 'Do more', NOW + 60_000)
  forget(mine)
  assert.equal(boardOf([LISTED('a')], mine, undefined, undefined, NOW + 61_000).agents[0]!.started, NOW + 58_000)
  const loaded = desk()
  boardOf([LISTED('a')], loaded, undefined, { agents: [agent('a', { call: 't1', status: 'running' })] }, NOW)
  forget(loaded)
  assert.equal(boardOf([LISTED('a')], loaded, undefined, undefined, NOW).agents[0]!.call, 't1')
  forget(loaded, [LISTED('a', { cost: { usd: 0.1, hasUnknownPrice: true } })])
  assert.equal(boardOf([LISTED('a', { cost: { usd: 0.2 } })], loaded, undefined, undefined, NOW).agents[0]!.unpriced, true, 'a part with no price leaves the whole with none')
})

test('the lists kept are bounded, the newest kept', () => {
  const mine = desk()
  for (let round = 0; round < 14; round++) {
    for (let at = 0; at < 40; at++) {
      start(mine, `r${round}-${at}`)
      noted(mine, `r${round}-${at}`, { status: 'completed', now: NOW })
    }
    assert.deepEqual([mine.seen.size, mine.seen.has(`r${round}-39`), mine.seen.has(`r${round}-0`)], [30, true, false])
    forget(mine)
  }
  assert.deepEqual([mine.old!.size, mine.old!.has('r13-39'), mine.old!.has('r0-39')], [500, true, false])
})

test('past thirty agents, none at work is dropped, and the counts and the cost take in those that were, also after a reload', () => {
  const mine = desk()
  start(mine, 'long')
  for (let at = 0; at < 40; at++) {
    start(mine, `t${at}`)
    noted(mine, `t${at}`, { status: at ? 'completed' : 'failed', now: NOW, cost: { usd: 0.1 }, model: at % 2 ? 'claude-opus-5-5' : 'claude-sonnet-5-5' })
  }
  const listed = [LISTED('long')]
  const board = boardOf(listed, mine, undefined, undefined, NOW)
  assert.equal(textOf(statusParts(board, 'bars')), 'routing on · 1 working · 1 failed · 39 done · $4.00 est.')
  assert.deepEqual([board.agents.length, board.agents[0]!.id], [30, 'long'])
  const rungs = ladderOf(VIEW, board.agents, board.past).rungs.map(({ name, count, usd }) => [name, count, usd.toFixed(1)])
  assert.deepEqual(rungs, [['fable', 0, '0.0'], ['opus', 20, '2.0'], ['sonnet', 21, '2.0'], ['haiku', 0, '0.0']])
  assert.match(mapOf(ladderOf(VIEW, board.agents, board.past), 420).alt, /Opus: 14 done, 6 earlier\. Sonnet: 1 working, 1 failed/)
  const again = (prior: Board, loaded = desk()) => [1, 2].map(() => textOf(statusParts(prior = boardOf(listed, loaded, undefined, prior, NOW), 'bars')))
  assert.deepEqual(again(board), Array(2).fill('routing on · 1 working · 1 failed · 39 done · $4.00 est.'))
  assert.deepEqual(again(board, mine), again(board))
  noted(mine, 'long', { status: 'completed', now: NOW, cost: { usd: 1 } })
  assert.equal(textOf(statusParts(boardOf([], mine, undefined, board, NOW), 'bars')), 'routing on · 1 failed · 40 done · $5.00 est.')
  // What one of the earlier ones cost isn't known, so the sum is only the least it can be.
  const open = desk()
  for (let at = 0; at < 31; at++) {
    start(open, `o${at}`)
    noted(open, `o${at}`, { status: 'completed', now: NOW, ...(at ? { cost: { usd: 0.1 } } : {}) })
  }
  const { agents, past } = boardOf([], open, undefined, undefined, NOW)
  assert.deepEqual([agents.length, agents.some(({ id }) => id === 'o0'), total(agents, past)], [30, false, 'at least $3.00'])
})

test('past thirty agents each is counted once while Claude Code still lists it, also after a reload, a clear, or a message that wakes it', () => {
  const mine = desk()
  const listed = Array.from({ length: 36 }, (_, at) => LISTED(`t${at}`, { status: 'completed', startTime: at, cost: { usd: 0.1 }, model: 'claude-opus-5-5' }))
  for (const { id } of listed) {
    start(mine, id)
    noted(mine, id, { status: 'completed', now: NOW + 5000, cost: { usd: 0.1 }, model: 'claude-opus-5-5' })
  }
  const say = (on: Desk, list = listed, prior?: Board): string => textOf(statusParts(boardOf(list, on, undefined, prior, NOW, prior && [...mine.dropped!.values()]), 'bars'))
  const all = 'routing on · 36 done · $3.60 est.'
  assert.deepEqual([say(mine), say(mine), say(mine)], [all, all, all])
  const last = boardOf(listed, mine, undefined, undefined, NOW)
  assert.deepEqual([last.agents.length, last.agents.every(one => one.ms === 5000)], [30, true], 'a row keeps its run time')
  const loaded = desk()
  assert.deepEqual([say(loaded, listed, last), say(loaded), say(loaded, [])], [all, all, all])
  // The first one, long without a row, works again and then ends at a higher cost.
  const again = (one: object) => [{ ...listed[0], ...one }, ...listed.slice(1)]
  for (const on of [mine, loaded]) {
    woke(on, 't0', 'go on', NOW + 9000)
    assert.equal(on.seen.get('t0')!.started, NOW + 4000, 'with the 5 s it had')
    assert.deepEqual([say(on, again({ status: 'running' })), say(on, again({ status: 'completed', cost: { usd: 0.3 } }))], ['routing on · 1 working · 35 done · $3.60 est.', 'routing on · 36 done · $3.80 est.'])
    forget(on)
    assert.equal(say(on), 'routing on')
  }
  // Many end together: Claude Code lists them all as over before the mod hears of the first end.
  const many = desk()
  for (const { id } of listed) start(many, id)
  assert.equal(say(many), all)
  for (const { id } of listed) {
    began(many, id, undefined, { name: id, type: 'general-purpose', now: NOW })
    noted(many, id, { status: 'completed', now: NOW + 5000, cost: { usd: 0.2 }, model: 'claude-opus-5-5' })
  }
  const { agents, past } = boardOf([], many, undefined, undefined, NOW)
  assert.deepEqual([agents.length, agents.every(one => one.ms === 5000), total(agents, past)], [30, true, '$7.20'])
})

test('after a reload an agent that has no row counts once, however far the last load got and whatever ended since', () => {
  const mine = desk()
  const ends = (on: Desk, id: string): void => {
    start(on, id)
    noted(on, id, { status: 'completed', now: NOW, cost: { usd: 0.1 }, model: 'claude-opus-5-5' })
  }
  for (let at = 0; at < 33; at++) ends(mine, `t${at}`)
  const last = boardOf([], mine, undefined, undefined, NOW)
  const gone = [...mine.dropped!.values()]
  const count = (board: Board): number => board.agents.length + (board.past ?? []).reduce((all, one) => all + one.count, 0)
  assert.deepEqual([count(last), [...mine.dropped!.keys()]], [33, ['t0', 't1', 't2']])
  // The mod was loaded again after it had kept this one as gone, and before the board that has no row for it.
  const early = desk()
  assert.equal(count(boardOf([], early, undefined, last, NOW, [...gone, { row: last.agents[0]!, past: gone[0]!.past }])), 33)
  assert.deepEqual([early.dropped!.has('t0'), early.dropped!.has('t3')], [true, false])
  woke(early, 't3', 'go on', NOW)
  assert.equal(count(boardOf([], early, undefined, undefined, NOW)), 33)
  // More ended since than have a row, before the first look at the last board.
  const late = desk()
  for (let at = 0; at < 31; at++) ends(late, `n${at}`)
  assert.equal(count(boardOf([], late, undefined, last, NOW, gone)), 64)
  for (const id of ['t0', 'n0']) woke(late, id, 'go on', NOW)
  assert.equal(count(boardOf([], late, undefined, undefined, NOW)), 64)
  assert.deepEqual(['t0', 'n0'].map(id => late.seen.get(id)?.status), ['running', 'running'])
})

test('the row that goes is the one that ended first, and what failed keeps its row as long as another can go', () => {
  const mine = desk()
  const end = (id: string, status: string, now: number): void => {
    start(mine, id)
    noted(mine, id, { status, now, cost: { usd: 0.1 } })
  }
  start(mine, 'slow')
  end('bad', 'failed', NOW)
  for (let one = 0; one < 28; one++) end(`t${one}`, 'completed', NOW + 1000 + one)
  noted(mine, 'slow', { status: 'completed', now: NOW + 5 * HOUR, cost: { usd: 0.1 } })
  end('last', 'completed', NOW + 5 * HOUR + 1)
  assert.deepEqual(['bad', 'slow', 't0'].map(id => mine.seen.has(id)), [true, true, false])
  for (let one = 0; one < 40; one++) end(`f${one}`, 'failed', NOW + 6 * HOUR + one)
  const kept = [...mine.seen.values()].filter(({ status }) => status === 'failed')
  assert.deepEqual([mine.seen.size, kept.length, kept.some(({ id }) => id === 'f39')], [30, 11, true])
  const { agents, past } = boardOf([], mine, undefined, undefined, NOW + 7 * HOUR)
  assert.equal(textOf(statusParts({ routing: true, agents, past }, 'bars')), 'routing on · 41 failed · 30 done · $7.10 est.')
  assert.ok(past!.every(one => one.at === new Date(one.at!).setMinutes(0, 0, 0)))
})

test('however many are at work, the last failed ones and the latest others keep their rows', () => {
  const mine = desk()
  for (let one = 0; one < 20; one++) {
    start(mine, `t${one}`)
    noted(mine, `t${one}`, { status: one === 3 ? 'failed' : 'completed', now: NOW + one })
  }
  for (let one = 0; one < 40; one++) start(mine, `w${one}`)
  const rows = [...mine.seen.values()]
  assert.deepEqual([rows.filter(({ status }) => status === 'running').length, rows.length], [40, 55])
  assert.deepEqual(['t3', 't19', 't0'].map(id => mine.seen.has(id)), [true, true, false])
})

test('an agent that a message wakes says how many runs it had', () => {
  const mine = desk()
  start(mine, 'a')
  woke(mine, 'a', 'more', NOW + 1000)
  assert.equal(mine.seen.get('a')!.runs, undefined, 'a message to one at work begins no run')
  for (const round of [1, 2]) {
    noted(mine, 'a', { status: 'completed', now: NOW + round * 60_000 })
    woke(mine, 'a', 'more', NOW + round * 60_000 + 1000)
  }
  noted(mine, 'a', { status: 'completed', now: NOW + 200_000 })
  const row = mine.seen.get('a')!
  assert.deepEqual([row.runs, moreOf(row, shown()).some(text => /ended at \d\d:\d\d, 3 runs/.test(text))], [3, true])
})

test('an agent that a message wakes keeps when it was idle, but not where its own work held it, and of many times the latest', () => {
  const mine = desk()
  start(mine, 'a')
  const round = (from: number, to: number, text = 'more'): unknown => {
    noted(mine, 'a', { status: 'completed', now: NOW + from })
    woke(mine, 'a', text, NOW + to)
    return mine.seen.get('a')!.rests
  }
  assert.deepEqual(round(1000, 5000), [[NOW + 1000, NOW + 5000]])
  assert.deepEqual(round(6000, 7000, '<task-notification>'), [[NOW + 1000, NOW + 5000]], 'its own agent held it')
  assert.deepEqual(round(8000, 9000), [[NOW + 1000, NOW + 5000], [NOW + 8000, NOW + 9000]])
  assert.equal(mine.seen.get('a')!.started, NOW + 5000, 'later than its first start by what it was idle')
  for (let n = 10; n < 60; n++) round(n * 1000, n * 1000 + 500)
  assert.deepEqual([mine.seen.get('a')!.rests!.length, mine.seen.get('a')!.rests!.at(-1)], [20, [NOW + 59_000, NOW + 59_500]])
})

test('nothing is written, so nothing is drawn again, until something changed', async () => {
  const { $, did, state } = engine()
  const mine = desk()
  mine.routes.set('t1', { model: 'sonnet' })
  await publish($, mine, given({ cap: 'opus' }))
  await publish($, mine, given({ cap: 'opus' }))
  assert.deepEqual(did.sets.map(([key]) => key), ['routes', 'board'])
  mine.routes.set('t2', { model: 'haiku' })
  await publish($, mine, given({ cap: 'opus' }))
  assert.deepEqual(did.sets.map(([key]) => key), ['routes', 'board', 'routes'])
  // Claude Code keeps these values per session, so one that a clear begins starts with none.
  for (const key of Object.keys(state)) delete state[key]
  await publish($, mine, given({ cap: 'opus' }))
  assert.equal(did.sets.length, 5)
  for (let at = 0; at < 31; at++) start(mine, `t${at}`)
  for (let at = 0; at < 31; at++) noted(mine, `t${at}`, { status: 'completed', now: NOW })
  for (let n = 0; n < 2; n++) await publish($, mine, given({ cap: 'opus' }))
  assert.deepEqual(did.sets.slice(5).map(([key]) => key), ['gone', 'board'])
  // The one that had no row works again.
  woke(mine, 't0', 'go on', NOW)
  await publish($, mine, given({ cap: 'opus' }))
  assert.deepEqual((state.gone as { row: { id: string } }[]).map(({ row }) => row.id), ['t1'])
})

test('a mod that loads again keeps the agents and why each call went where it did, but for those of a conversation that was cleared', async () => {
  const { $, state } = engine({ routes: { rungs: [], routes: { t1: { model: 'sonnet', why: 'your limit is Sonnet' } } }, board: { agents: [DONE] } })
  const drawn = () => [(state.routes as Routes).routes, (state.board as Board).agents]
  await publish($, desk(), given())
  assert.deepEqual(drawn(), [{ t1: { model: 'sonnet', why: 'your limit is Sonnet' } }, [DONE]])
  const cleared = desk()
  forget(cleared)
  await publish($, cleared, given())
  assert.deepEqual(drawn(), [{}, []])
})

test('a reload while an agent works leaves its time running, and ends a workflow\'s agent, which nothing lists', async () => {
  const [working, stage] = [agent('a', { status: 'running', started: NOW - 60_000 }), agent('w', { call: 'w', status: 'running', started: NOW - 60_000 })]
  const { $, state } = engine({ board: { agents: [working, stage] } })
  await leaveStages($)
  const { agents } = boardOf([LISTED('a', { startTime: NOW - 60_000 })], desk(), undefined, state.board as Board, NOW)
  assert.deepEqual(agents.map(({ id, status, started }) => [id, status, started]), [['a', 'running', NOW - 60_000], ['w', 'ended', NOW - 60_000]])
})

test('an agent in the pane keeps the reason for its model, however many calls came after its own', async () => {
  const { $, state } = engine()
  const mine = desk()
  start(mine, 'long', 't0')
  for (let at = 0; at < 60; at++) mine.routes.set(`t${at}`, { model: 'sonnet', why: 'Claude picked it' })
  await publish($, mine, given())
  const { routes } = state.routes as Routes
  assert.deepEqual([Object.keys(routes).length, !!routes.t0, !!routes.t1, !!routes.t59], [51, true, false, true])
})

test('the pane goes on after a clear that comes before the mod loaded again has drawn', async () => {
  const s = await play({ isInteractive: true })
  await s.agent({ description: 'before' })
  await s.reload()
  const spawn = { tool_use_id: 'toolu_w', prompt: 'w', description: 'w', subagentType: 'workflow-subagent', parentModel: s.engine.model, background: false, provider: { plugin: 'engine' }, workflow: { runId: 'wf_1', agentIndex: 1 } }
  // The load before answers last, and draws what it knows.
  await s.fire('agent.spawn', spawn, async () => {
    s.load()
    await s.clear()
    await s.starts()
    await s.rest()
    return { model: 'claude-haiku-5-5', agentId: 'w' }
  })
  await s.agent({ description: 'after it' })
  await s.rest()
  const { agents } = (await s.state.get('model-router.board')) as any
  assert.deepEqual(agents.map((one: Agent) => one.name).filter((name: string) => name !== 'w'), ['after it'])
})

test('the pane goes on where the clock was put back before the mod loaded again', async () => {
  const s = await play({ isInteractive: true })
  await s.agent({ description: 'before' })
  await s.rest()
  const board = (await s.state.get('model-router.board')) as any
  await s.state.set('model-router.board', { ...board, load: Date.now() + 3_600_000 })
  await s.reload()
  await s.agent({ description: 'after it' })
  await s.rest()
  const { agents } = (await s.state.get('model-router.board')) as any
  assert.deepEqual(agents.map((one: Agent) => one.name), ['before', 'after it'])
})

test('the pane loses no start and no end of a workflow\'s agent that comes as the mod loads again', async () => {
  const s = await play({ isInteractive: true })
  const shown = async (): Promise<[string[], boolean]> => {
    await s.rest()
    const { agents, now } = (await s.state.get('model-router.board')) as any
    return [agents.map((one: Agent) => one.status), now !== undefined]
  }
  const stage = (work: () => Promise<unknown>, more: object = {}): Promise<any> => s.agent({ subagent_type: 'workflow-subagent' }, { workflow: true, work, ...more })
  // One ends before the new load has read the last board.
  await stage(async () => {
    await s.rest()
    s.load()
  })
  await s.starts()
  assert.deepEqual(await shown(), [['completed'], false])
  // The end of another is heard by the load before, which has not answered yet.
  const { completes } = await stage(() => s.rest(), { isLate: true })
  const { agent } = s.$
  const { list } = agent
  agent.list = async () => {
    agent.list = list
    await s.reload()
    return list()
  }
  await completes()
  assert.deepEqual(await shown(), [['completed', 'completed'], false])
  // The start of the last is too, and meanwhile the new load hears the end of an agent of the conversation, which Claude Code lists no more.
  let ends!: () => void
  const waits = new Promise<void>(done => { ends = done })
  const other = s.agent({}, { work: () => waits })
  await s.rest()
  const spawn = { tool_use_id: 'toolu_w', prompt: 'w', description: 'w', subagentType: 'workflow-subagent', parentModel: s.engine.model, background: false, provider: { plugin: 'engine' }, workflow: { runId: 'wf_1', agentIndex: 1 } }
  await s.fire('agent.spawn', spawn, async () => {
    await s.reload()
    ends()
    await other
    await s.rest()
    return { model: 'claude-haiku-5-5', agentId: 'w' }
  })
  assert.deepEqual(await shown(), [['completed', 'completed', 'completed', 'running'], true])
  await s.fire('turn.complete', { agentId: 'w', turnId: 'w', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  assert.deepEqual(await shown(), [['completed', 'completed', 'completed', 'completed'], false])
})

test('a workflow\'s stage says why it runs where it does, and many of them leave the earlier calls their lines', async () => {
  const s = await play({ isInteractive: true, options: { max_tier: 'sonnet' } })
  const routes = async (): Promise<any> => {
    await s.rest()
    return (await s.state.get('model-router.routes') as any).routes
  }
  await s.turn(async () => { await s.agent({ description: 'a call', model: 'opus' }) })
  for (let at = 0; at < 60; at++) await s.agent({ model: 'opus', prompt: `p${at}`, description: `stage ${at}`, subagent_type: 'workflow-subagent' }, { workflow: true })
  const [drawn, board] = [await routes(), await s.state.get('model-router.board') as any]
  const last = board.agents.at(-1)
  assert.equal(last.name, 'stage 59')
  const { model, was, why, ran } = drawn[last.call]
  assert.deepEqual([model, was, why, ran], ['sonnet', 'opus', 'your limit is Sonnet', 'sonnet'])
  assert.ok(Object.keys(drawn).some(id => id.startsWith('toolu_')), 'the call before them')
})

test('a workflow\'s agent, which Claude Code never lists, is at work until its own run ends, and has failed where the model refused it', async () => {
  const s = await play({ isInteractive: true })
  const drawn = async (): Promise<string[]> => {
    await s.rest()
    return ((await s.state.get('model-router.board')) as any).agents.map((one: Agent) => one.status)
  }
  const during: string[][] = []
  for (const reason of ['answer', 'aborted', 'refusal']) await s.agent({ prompt: reason, subagent_type: 'workflow-subagent' }, { workflow: true, reason, work: async () => { during.push(await drawn()) } })
  assert.deepEqual([...during, await drawn()], [['running'], ['completed', 'running'], ['completed', 'killed', 'running'], ['completed', 'killed', 'failed']])
})

test('a workflow\'s agent is shown also with routing off, and goes on after a clear', async () => {
  const s = await play({ isInteractive: true, options: { routing_mode: 'off' } })
  const statuses = async (): Promise<string[]> => {
    await s.rest()
    return ((await s.state.get('model-router.board')) as any).agents.map((one: Agent) => one.status)
  }
  const stage = { subagent_type: 'workflow-subagent' }
  await s.agent(stage, { workflow: true })
  await s.agent(stage, { workflow: true, work: async () => {
    assert.deepEqual(await statuses(), ['completed', 'running'])
    await s.clear()
    assert.deepEqual(await statuses(), ['running'])
  } })
  assert.deepEqual(await statuses(), ['completed'])
  await s.agent(stage, { workflow: true, kind: { spawn: { background: true } } })
  assert.equal((await statuses()).length, 1, 'none for one in the cloud, whose end nothing here tells of')
})

test('a workflow\'s agent that can have ended while the plugin was off has ended, and is at work again once a request of it is heard', async () => {
  const s = await play({ isInteractive: true })
  const statuses = async (): Promise<string[]> => {
    await s.rest()
    return ((await s.state.get('model-router.board')) as any).agents.map((one: Agent) => one.status)
  }
  const during: string[][] = []
  await s.agent({ subagent_type: 'workflow-subagent' }, { workflow: true, work: async (id: string) => {
    during.push(await statuses())
    await s.fire('session.end', { reason: 'unload' })
    await s.reload()
    during.push(await statuses())
    await s.step({ agentId: id })
    during.push(await statuses())
  } })
  assert.deepEqual([...during, await statuses()], [['running'], ['ended'], ['running'], ['completed']])
  // Also one that thirty others have pushed out by then.
  const [mine, heard] = [desk(), new Set<string>()]
  mine.asked = id => (heard.has(id) ? { models: ['haiku'], effort: null } : undefined)
  const others = Array.from({ length: 30 }, (_, at) => agent(`t${at}`))
  const says = (): string => textOf(statusParts(boardOf([], mine, undefined, { agents: [agent('w', { call: 'w', status: 'ended' }), ...others] }, NOW), 'bars'))
  assert.equal(says(), 'routing on · 30 done')
  heard.add('w')
  assert.deepEqual([says(), says()], Array(2).fill('routing on · 1 working · 30 done'))
})

test('an agent whose next run starts before the end of the last one is heard stays at work', async () => {
  const s = await play({ isInteractive: true })
  const turn = (event: 'turn.start' | 'turn.complete', agentId: string, turnId: string) => s.fire(event, { agentId, turnId, text: '<task-notification>', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  const status = async (): Promise<string> => {
    await s.rest()
    return ((await s.state.get('model-router.board')) as any).agents[0].status
  }
  const during: string[] = []
  await s.agent({}, { background: true, work: async (id: string) => {
    await turn('turn.start', id, 'next')
    await turn('turn.complete', id, id)
    during.push(await status())
    await turn('turn.complete', id, 'next')
    during.push(await status())
  } })
  assert.deepEqual(during, ['running', 'completed'])
})

test('the clock runs only while the pane is drawn with an agent at work, one beat at a time', async () => {
  const { $, did } = engine({ routes: VIEW, board: BOARD }, { agents: [LISTED('a')] })
  const mine = desk()
  const draw = (): Promise<unknown> => drawPane($, { surface: 'terminal', props: {} } as any, shown().acts, () => again($, mine))
  await draw()
  await draw()
  assert.equal(did.timers.length, 1)
  did.timers.splice(0)[0]!()
  await settled()
  assert.deepEqual([did.lists, did.timers.length], [1, 0], 'the beat reads the agents, and only a drawing asks for the next')
  await draw()
  assert.equal(did.timers.length, 1)
  const rested = engine({ routes: VIEW, board: { ...BOARD, now: undefined } })
  await drawPane(rested.$, { surface: 'desktop', props: {} } as any, shown().acts, () => again(rested.$, mine))
  assert.equal(rested.did.timers.length, 0)
})

test('while each time in the pane reads the same, a beat draws nothing and asks for the next itself', async () => {
  const state: Record<string, any> = { routes: VIEW }
  const { $, did } = engine(state, { agents: [LISTED('a', { startTime: Date.now() - 2 * 3_600_000 - 5_000 })] })
  const mine = desk()
  const beat = async (): Promise<number> => { again($, mine); did.timers.splice(0)[0]!(); await settled(); return did.sets.filter(([key]) => key === 'board').length }
  assert.deepEqual([await beat(), did.timers.length], [1, 0], 'the board is new, and its drawing asks for the next')
  mine.isTicking = false
  assert.deepEqual([await beat(), did.timers.length], [1, 1], 'an hour or more has no seconds, so nothing has changed')
  const now = NOW + 90 * 60_000
  const at = (more: object, prior: number, later: number): number | undefined => boardOf([LISTED('a', { startTime: NOW, ...more })], desk(), undefined, { agents: [], now: prior }, later).now
  assert.deepEqual([at({}, now, now + 1000), at({}, now, now + 60_000), at({ startTime: now - 60_000 }, now, now + 1000)], [now, now + 60_000, now + 1000])
})

test('each beat draws the line under an app\'s prompt again where it says something new', async () => {
  const agents = [LISTED('a', { cost: { usd: 0.1 } })]
  const { $, did } = engine({}, { agents })
  const said: string[] = []
  Object.assign($.session, { surfaces: async () => ['vscode'] })
  $.ui.status = (text: string) => { said.push(text) }
  const mine = desk()
  for (const usd of [0.1, 0.2, 0.2]) {
    agents[0]!.cost = { usd }
    again($, mine)
    did.timers.splice(0)[0]!()
    await settled()
  }
  assert.deepEqual(said.map(plainly), ['1 working · $0.100 est.', '1 working · $0.200 est.'])
})

test('the view command opens the pane or closes it, and says what it did or what is in the way', async () => {
  const { $ } = engine()
  assert.equal(await toggle($, desk()), 'The pane is open. `/model-router view` closes it.')
  assert.equal(await toggle($, desk()), 'The pane is closed. `/model-router view` opens it again.')
  const waits = engine({}, { panes: [{ id: PANE, isPlaced: false }] })
  waits.$.ui.open = async () => ({ isPlaced: false, reason: 'the terminal is under 144 columns' })
  assert.equal(await toggle(waits.$, desk()), 'The pane is open and waits for room to draw: the terminal is under 144 columns')
  waits.$.ui.open = async () => ({ isPlaced: false, reason: 'no-surface: no surface is attached ($.session.surfaces() is empty)' })
  assert.equal(await toggle(waits.$, desk()), 'There is nothing here to draw the pane in, as in a `claude -p` run. It shows in a terminal or an app.')
  $.ui.open = async () => { throw new Error('no panes here') }
  assert.equal(await toggle($, desk()), "The pane can't open here.")
})

test('a store or a state that fails keeps no pane from opening or closing', async () => {
  const { $, did } = engine({ board: BOARD })
  const broken = async () => { throw new Error('store.json is malformed') }
  Object.assign($.store, { get: broken, set: broken, delete: broken })
  Object.assign($.state, { get: broken, set: broken })
  const mine = desk()
  await openAtStart($, mine)
  assert.equal(did.opened, 1)
  assert.equal(await toggle($, mine), 'The pane is closed. `/model-router view` opens it again.')
  assert.equal(did.closed, 1)
  $.agent.list = broken
  assert.equal(await snapshot($, desk()), undefined)
  assert.deepEqual(did.sets, [], 'the last board stays up')
})

test('the line above the prompt has the sign, the name and a button on every surface, and names the keys where no click reaches it', async () => {
  const { $ } = engine()
  const drawn = async (surface: string, viewport?: object, plain = false, under: any = { type: 'engine', ref: 1 }): Promise<any> => drawOffer($, { surface, viewport, props: { bodyColumns: 95 } } as any, plain, none, under)
  assert.deepEqual(said(await drawn('terminal', { isFullscreen: true })), ['▁▃▅▇ Model Router', '[open the pane]'])
  assert.deepEqual(said(await drawn('terminal')), ['▁▃▅▇ Model Router', '[open the pane]'], 'not measured yet')
  assert.deepEqual(said(await drawn('terminal', { isFullscreen: false }, true)), ['.oO@ Model Router', '[open the pane]', 'Ctrl+X, Tab, Enter'])
  for (const surface of ['desktop', 'vscode', 'mobile']) {
    const line = await drawn(surface, { isFullscreen: false })
    assert.deepEqual(said(line), ['Model Router', '[Open the pane]'])
    assert.deepEqual(all(line, 'Svg').map(({ props }) => props.alt), surface === 'mobile' ? [] : [''], 'the name says it all to a reader')
  }
  for (const surface of ['terminal', 'desktop']) assert.deepEqual(all(await drawn(surface), 'Button').map(({ props }) => [props.autoFocus, props.hotkey, props.action]), [[true, undefined, undefined]], 'it takes no key from the prompt')
  assert.deepEqual(said(await drawn('terminal', undefined, false, ROW)), ['Agent(map the module)', '▁▃▅▇ Model Router', '[open the pane]'], 'what another mod drew in its place stays above it')
})

test('a press unfolds an agent, and another folds it', async () => {
  const { $, state } = engine()
  for (const [id, open] of [['a1', 'a1'], ['a2', 'a2'], ['a2', null], ['all', 'all']] as const) {
    await unfold($, id)
    assert.deepEqual(state.unfolded, { id: open })
  }
})

test('a terminal with no UTF-8 locale or no Unicode face is drawn in ASCII', async () => {
  const plain = async (env: Record<string, string>, platform?: string): Promise<boolean> => {
    const { $, state } = engine({}, { env, platform })
    await publish($, desk(), given())
    return (state.routes as Routes).plain === true
  }
  assert.deepEqual(await Promise.all([plain({}), plain({ LANG: 'en_US.UTF-8' }), plain({ LANG: 'C' }), plain({ LC_ALL: 'POSIX', LANG: 'en_US.UTF-8' }), plain({ TERM: 'linux', LANG: 'en_US.UTF-8' }),
    plain({ TERM: 'dumb' }), plain({}, 'windows'), plain({ WT_SESSION: '1' }, 'windows'), plain({ TERM_PROGRAM: 'vscode' }, 'windows'), plain({ LC_CTYPE: 'en_US.UTF-8', LANG: 'C' })]), [false, false, true, true, true, true, true, false, false, false])
})

test('the drawings are told of a terminal without color', async () => {
  for (const [env, is] of [[{ NO_COLOR: '1' }, true], [{ NO_COLOR: '' }, undefined], [{}, undefined]] as [Record<string, string>, true | undefined][]) {
    const { $, state } = engine({}, { env })
    await publish($, desk(), given())
    assert.equal((state.routes as Routes).colorless, is)
  }
})

test('only a short plain model name is drawn, and a task\'s name as one clean line', async () => {
  const { $, state } = engine()
  const odd = 'claude-opus\u001b[31m rm -rf'
  const mine = desk()
  mine.routes.set('t1', { model: odd, was: 'opus', effort: 'medium\n', reason: 'one\ntwo' })
  mine.routes.set('t2', { model: 'my-gateway/model:v2', effort: 'low' })
  await publish($, mine, given({ cap: odd, session: { model: odd, effort: 'HIGH!' }, rungs: [{ name: odd }, { name: 'opus' }] }))
  assert.deepEqual(state.routes, { rungs: [{ name: 'opus' }], routes: { t1: { was: 'opus', reason: 'one two' }, t2: { model: 'my-gateway/model:v2', effort: 'low' } } })
  start(mine, 'a', undefined, 'first line\nsecond\u001b[2J line')
  // Bidi and zero-width characters could reorder or hide part of a row on a terminal that honors them.
  start(mine, 'c', undefined, 'fix \u202Eredli\u2066f\u2069 the\u200B\u200Dparser\uFEFF')
  const { agents } = boardOf([LISTED('b', { model: odd, description: 'tab\there', effort: 7 })], mine, undefined, undefined, NOW)
  assert.deepEqual(agents.map(one => [one.name, one.model, one.effort]), [['first line second line', undefined, undefined], ['fix redlif theparser', undefined, undefined], ['tab here', undefined, undefined]])
  assert.deepEqual([tidy('x'.repeat(120)), tidy('x'.repeat(121)), tidy('a \u{1F680}'.repeat(60), 6)], ['x'.repeat(120), `${'x'.repeat(119)}…`, 'a \u{1F680}a…'])
  const [family, flag, heart, thumb] = ['\u{1F468}\u200d\u{1F469}\u200d\u{1F467}', '\u{1F1F5}\u{1F1ED}', '\u2764\ufe0f', '\u{1F44D}\u{1F3FD}']
  // A code for a color, one that sets the window's title, one that moves the cursor, and one that has no end.
  assert.deepEqual(['red \x1b[31mALERT\x1b[0m \x1b]0;title\x07 end', '\x1b[2J\x1b[1;1Hall new', 'a\x9b31mb', 'a \x1bPq#0\x1b\\ b', 'is \x1b]open', 'lone \x1b'].map(text => tidy(text)), ['red ALERT end', 'all new', 'ab', 'a b', 'is open', 'lone'])
  // A joined emoji stays whole, also where the text is cut, and what hides or turns text goes.
  for (const one of [family, flag, heart, thumb, '\u2764\ufe0f\u200d\u{1F525}', '1\ufe0f\u20e3']) assert.deepEqual([tidy(`a ${one} b`), cellsOf(one), clipped(`${one}abc`, 4, 'bars'), clipped(`abc${one}`, 4, 'bars')], [`a ${one} b`, 2, `${one}a…`, 'abc…'], one)
  assert.equal(tidy(`x${family}yz`, 6), 'x…')
  assert.deepEqual(['pay\u200dpal', '\u202eevil\u2066', 'a\u200d\u{1F525}', '\u{1F525}\u200db'].map(text => tidy(text)), ['paypal', 'evil', 'a\u{1F525}', '\u{1F525}b'])
  assert.equal(rowsOf(`${family}${family}${family}`, 4), 2)
  assert.ok(tidy(`e${'\u0301'.repeat(500)}`).length <= 120)
  const view = { ...VIEW, routes: { t1: { ...VIEW.routes.t1!, reason: tidy('so '.repeat(200), 400) } } }
  assert.match(moreOf(DONE, shown({ view })).join(), /^So so .*so…$/)
})

test('what the person opened and what they have seen are kept apart, and a second press closes a group', async () => {
  const { $, state, did } = engine() as any
  await unfold($, 'a1')
  await openGroup($, 'hour-1')
  await putAway($, ['a2 5', 'a3 6'])
  await putAway($, ['a2 5'])
  assert.deepEqual(state.unfolded, { id: 'a1', group: 'hour-1', seen: ['a2 5', 'a3 6'] })
  await openGroup($, 'hour-1')
  await unfold($, 'a1')
  assert.deepEqual(state.unfolded, { id: null, group: null, seen: ['a2 5', 'a3 6'] })
  assert.deepEqual(did.scrolled, [{ in: PANE, to: { key: 'hour-1' }, block: 'start' }], 'what it opened is brought into view')
  await openGroup($, 'hour-1', true)
  for (const run of did.timers.splice(0)) run()
  assert.deepEqual(did.scrolled.slice(1), ['end', { key: 'hour-1' }, { key: 'hour-1' }].map(to => ({ in: PANE, to, ...(to === 'end' ? {} : { block: 'start' }) })), 'the desktop app scrolls past the height it knew only after a move')
  $.ui.scroll = async () => { throw new Error('no window to scroll') }
  await openGroup($, 'hour-2')
  assert.equal(state.unfolded.group, 'hour-2', 'a press that can\'t scroll still opens it')
})

test('a name too long for its column keeps its last part, also where a slash ends it', () => {
  assert.deepEqual(['bars', 'plain'].map(manner => cut(`team/${'x'.repeat(20)}/tail`, 12, manner as Manner)), ['…/tail', '.../tail'])
  assert.deepEqual(['bars', 'plain'].map(manner => cut(`${'x'.repeat(20)}/`, 12, manner as Manner)), [`${'x'.repeat(11)}…`, `${'x'.repeat(9)}...`])
})

test('a run in the past that names no model stands on no rung', () => {
  const { rungs } = ladderOf(VIEW, [], [{ status: 'completed', count: 2, usd: 1 }, { status: 'completed', model: 'claude-opus-5-5', count: 1, usd: 0.5 }])
  assert.deepEqual(rungs.map(({ name, count, usd }) => [name, count, usd]), [['fable', 0, 0], ['opus', 1, 0.5], ['sonnet', 0, 0], ['haiku', 0, 0]])
})

test('the status line says that the routing is on where not even that has room', () => {
  assert.equal(textOf(statusParts({ routing: true, agents: [] }, 'bars', 5, () => false)), 'routing on')
})

test('for a screen reader a model without an agent says so once others have one, and else what it is for', () => {
  const says = (agents: Agent[]) => inTerminal({ manner: 'spoken', board: { ...BOARD, agents } }).filter(line => line.startsWith('Fable: '))
  assert.deepEqual([says([DONE]), says([])], [['Fable: no agent'], [`Fable: ${RUNGS[3]!.work}`]])
})
