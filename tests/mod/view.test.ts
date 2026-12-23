// What a person sees of the routing, and the data it is drawn from. hooks/view.test.ts draws the same on each surface with Claude Code's
// own elements.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import type { Desk, Given } from '../../plugins/model-router/hooks/mod/board.ts'
import type { Shown } from '../../plugins/model-router/hooks/view/facts.ts'
import type { Agent, Board, Route, Routes } from '../../plugins/model-router/hooks/view/ladder.ts'
import type { Look, Part } from '../../plugins/model-router/hooks/view/marks.ts'
import { play } from './play.ts'
import type { Marks } from '../../plugins/model-router/hooks/core/records.ts'
import type { Decision } from '../../plugins/model-router/hooks/core/types.ts'
import { cases } from './cases.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { began, boardOf, forget, keepClosed, noted, openAtStart, PANE, publish, shut, snapshot, toggle, unfold, woke } = await import('../../plugins/model-router/hooks/mod/board.ts')
const { again } = await import('../../plugins/model-router/hooks/mod/status.ts')
const { terminalAnswer } = await import('../../plugins/model-router/hooks/view/answers.ts')
const { appPane } = await import('../../plugins/model-router/hooks/view/app.ts')
const { drawAnswer, drawCall, drawPane, drawQuestion, drawStatus, labelled } = await import('../../plugins/model-router/hooks/view/draw.ts')
const { climbLines, counts, inOrder, moreOf, notices, sessionParts, statusParts, timeOf, total } = await import('../../plugins/model-router/hooks/view/facts.ts')
const { ladderLines, ladderOf } = await import('../../plugins/model-router/hooks/view/ladder.ts')
const { chip, familyOf, lasted, modelName, money, plainName, sign, stateMark, textOf: written, tidy } = await import('../../plugins/model-router/hooks/view/marks.ts')
const { default: Moving } = await import('../../plugins/model-router/hooks/view/motion.ts')
const { callParts } = await import('../../plugins/model-router/hooks/view/parts.ts')
const { mapOf, modelIcon, stateIcon } = await import('../../plugins/model-router/hooks/view/svg.ts')
const { terminalPane } = await import('../../plugins/model-router/hooks/view/terminal.ts')
const { routeCall } = await import('../../plugins/model-router/hooks/core/call.ts')
const { runsAs } = await import('../../plugins/model-router/hooks/core/claude.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')
const { blockOf, rungsOf, whyOf } = await import('../../plugins/model-router/hooks/view/why.ts')
const { aroundOf, begin } = await import('../../plugins/model-router/hooks/mod/live.ts')

/** The words as a person reads them: a space that keeps two of them on one line looks like any other. */
const plainly = (text: string): string => text.replaceAll('\u00a0', ' ')
const textOf = (parts: readonly Part[]): string => plainly(written(parts))
const NOW = 1_800_000_000_000
const ASCII = /^[\x20-\x7e]*$/
const FAMILIES = ['haiku', 'sonnet', 'opus', 'fable']
const RUNGS = [{ name: 'haiku', work: 'finding, reading, running checks' }, { name: 'sonnet', work: 'writing to a clear brief' }, { name: 'opus', work: 'design, review, research' }, { name: 'fable', work: 'the hardest work alone' }]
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
const none = async (): Promise<void> => {}
const shown = (more: Partial<Shown> = {}): Shown => ({ view: VIEW, board: BOARD, look: 'bars', acts: { route: none, retry: none, close: none, unfold: none }, ...more })
const lines = (parts: readonly (readonly Part[])[]): string[] => parts.map(textOf)

// What a surface builds from the constructors: the tree as plain objects.
type Node = { type: string; props: Record<string, any> }
const kit = (): any => Object.fromEntries(['Box', 'Text', 'Button', 'Svg', 'Client', 'Markdown'].map(type => [type, (props: object): Node => ({ type, props: props as Record<string, any> })]))
const below = (node: any): any[] => (Array.isArray(node) ? node : node?.props ? [node.props.children].flat() : []).filter(Boolean)
const all = (node: any, type: string): Node[] => [...(node?.type === type ? [node] : []), ...below(node).flatMap(one => all(one, type))]
/** Every line of text, and the words of every button and picture, top to bottom, with the spaces that keep two words on one line. */
function raw(node: any): string[] {
  if (typeof node === 'string') return [node]
  if (node?.type === 'Text') return [below(node).flatMap(raw).join('')]
  if (node?.type === 'Client') return ladderLines(node.props.props.ladder, node.props.props.width, node.props.props.look).map(written)
  if (node?.type === 'Markdown') return [node.props.text]
  return [...(node?.props?.label ? [`[${node.props.label}]`] : []), ...(node?.props?.alt ? [`(${node.props.alt})`] : []), ...below(node).flatMap(raw)]
}
/** The same as a person reads it. */
const said = (node: any): string[] => raw(node).map(plainly)
const inTerminal = (more: Partial<Shown> = {}, columns = 100, rows = 40): string[] => said(terminalPane(kit(), shown(more), columns, rows))
const inApp = (more: Partial<Shown> = {}, surface: 'desktop' | 'vscode' | 'mobile' = 'desktop'): string[] => said(appPane(kit(), shown({ look: 'app', ...more }), surface, 52))

test('each family has its own mark and color, and its name beside them', () => {
  assert.deepEqual(FAMILIES.map(model => textOf(chip(model, 'bars'))), ['▁ Haiku', '▃ Sonnet', '▅ Opus', '▇ Fable'])
  assert.deepEqual(FAMILIES.map(model => textOf(chip(model, 'plain'))), ['. Haiku', 'o Sonnet', 'O Opus', '@ Fable'])
  assert.equal(new Set(FAMILIES.map(model => chip(model, 'bars')[0]!.color)).size, 4)
  assert.equal(textOf(sign('bars')), '▁▃▅▇ ')
  assert.equal(new Set(FAMILIES.map(modelIcon)).size, 4)
  assert.deepEqual(chip('opus', 'app').map(part => part.text), ['Opus'], 'an app draws the mark as a picture')
})

test('a model reads as its family and version, and one of a family not known here just as well', () => {
  assert.deepEqual(['claude-sonnet-5-5', 'claude-haiku-4-5-20251001', 'claude-opus-5-5[1m]', 'opus', 'claude-mythos-5-2', 'claude-fable-5', 'claude-nova-7-1', 'nova'].map(modelName),
    ['Sonnet 5.5', 'Haiku 4.5', 'Opus 5.5', 'Opus', 'Mythos 5.2', 'Fable 5', 'Nova 7.1', 'Nova'])
  assert.equal(familyOf('claude-mythos-5-2'), 'fable')
  assert.deepEqual(['bars', 'plain', 'app'].map(look => textOf(chip('my-gateway/model:v2', look as Look))), ['◆ my-gateway/model:v2', '? my-gateway/model:v2', 'my-gateway/model:v2'])
})

test('a state has a word and a shape of its own, in color or without', () => {
  const states = ['working', 'done', 'failed', 'stopped', 'waiting'] as const
  for (const look of ['bars', 'plain'] as const) assert.equal(new Set(states.map(state => stateMark(state, look))).size, 5, look)
  assert.equal(new Set(states.map(state => stateIcon(state, 'opus').replace(/#\w{6}/g, ''))).size, 5)
  for (const state of states) assert.match(stateMark(state, 'plain'), ASCII)
})

test('figures are short: money, time', () => {
  assert.deepEqual([0.0004, 0.0421, 0.5, 1, 12.345].map(money), ['<$0.001', '$0.042', '$0.500', '$1.00', '$12.35'])
  assert.deepEqual([-5, 900, 59_600, 97_000, 3_720_000].map(lasted), ['0s', '1s', '1m 0s', '1m 37s', '1h 2m'])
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
  const did = { sets: [] as [string, any][], opened: 0, closed: 0, lists: 0, timers: [] as (() => void)[] }
  const $: any = {
    state: {
      get: async ({ key }: { key: string }) => ({ value: state[key], version: 1 }),
      set: async ({ key }: { key: string }, value: unknown) => { state[key] = value; did.sets.push([key, value]) },
    },
    ui: {
      resolve: kit, panes: async () => panes, close: async () => { did.closed++; panes.splice(0) },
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

test('a ladder with no agent says what each model is for, and one that is out says why', () => {
  assert.deepEqual(lines(ladderLines(ladderOf(VIEW, []), 60, 'bars')).map(line => line.trimEnd()),
    ['▇ Fable   the hardest work alone', '▅ Opus    design, review, research', '▃ Sonnet  writing to a clear brief', '▁ Haiku   finding, reading, running checks'])
  const capped = { ...VIEW, rungs: [...RUNGS.slice(0, 3), { name: 'fable', out: 'above your limit' }] }
  assert.match(lines(ladderLines(ladderOf(capped, BOARD.agents), 60, 'bars'))[0]!, /^▇ Fable   above your limit/)
})

test('a model\'s mark keeps to its name where a line breaks', () => {
  const texts = (more: Partial<Shown>): unknown[] => all(terminalPane(kit(), shown(more), 60, 40), 'Text').flatMap(({ props }) => props.children)
  assert.ok(texts({}).includes('▅\u00a0') && !texts({}).includes('▅ '))
  assert.ok(texts({ look: 'plain' }).includes('O '))
  const card = all(appPane(kit(), shown({ look: 'app' }), 'desktop'), 'Text').flatMap(({ props }) => props.children)
  assert.ok(card.some(text => typeof text === 'string' && text.endsWith('high\u00a0effort')))
})

test('no line starts with a dot, and an effort, a count, a time and a cost keep to one line', async () => {
  const view = { ...VIEW, cap: 'opus', floor: 'sonnet' }
  const { $ } = engine({ routes: { ...view, routes: { t2: { ...VIEW.routes.t2, ms: 97_000, usd: 0.1 } } }, board: BOARD })
  const calls = await Promise.all((['terminal', 'desktop', 'vscode', 'mobile'] as const).map(surface => drawCall($, { surface, props: { tool_use_id: 't2' } } as any, ROW)))
  const status = await drawStatus($, { surface: 'terminal', props: { text: null, maxRows: 3, columns: 100 } } as any, ROW)
  const panes = [[40, 40], [100, 40], [40, 7], [100, 7]].map(([columns, rows]) => terminalPane(kit(), shown({ view }), columns, rows))
  const apps = [28, 52].flatMap(columns => (['desktop', 'vscode', 'mobile'] as const).map(surface => appPane(kit(), shown({ look: 'app', view }), surface, columns)))
  const texts = [...calls, status, ...panes, ...apps].flatMap(raw).filter(text => !text.startsWith('(')) // a picture's own words don't wrap
  assert.ok(texts.filter(text => text.includes('\u00a0· ')).length > 40)
  for (const text of texts) assert.doesNotMatch(text, / ·|medium effort|high effort|\d (?:working|failed|done)|\dm \ds| est\./, JSON.stringify(text))
})

test('a mark stays beside its text in VS Code, which wraps each row that doesn\'t say otherwise', async () => {
  const { $ } = engine({ routes: VIEW })
  for (const surface of ['desktop', 'vscode', 'mobile'] as const) {
    const call: any = await drawCall($, { surface, props: { tool_use_id: 't2' } } as any, ROW)
    const rows = [call, appPane(kit(), shown({ look: 'app' }), surface)].flatMap(tree => all(tree, 'Box')).filter(({ props }) => props.flexDirection !== 'column')
    const marked = rows.filter(row => below(row).some(one => one.type === 'Svg'))
    assert.equal(marked.length, surface === 'mobile' ? 6 : 7, 'the call, and each of three cards with its model')
    for (const row of [...marked, ...rows.filter(row => below(row).length > 1 && said(row)[0] === 'fix it again')]) {
      assert.equal(row.props.flexWrap, 'nowrap', JSON.stringify(said(row)))
      // One that stands in the row itself runs on over what is beside it, where a word is longer than its room.
      if (surface !== 'mobile') assert.ok(!below(row).some(one => one.type === 'Text' && one.props.wrap === 'wrap'), JSON.stringify(said(row)))
    }
    // The desktop app would put a model's bars halfway down a text of several lines.
    for (const row of marked.filter(row => below(row)[0].props.width === 14)) assert.equal(row.props.alignItems, 'flex-start')
  }
})

test('an app\'s text has a color only where a state needs the person, and a model\'s only in its mark', async () => {
  const view = { ...VIEW, cap: 'opus', floor: 'haiku' }
  const { $ } = engine({ routes: view })
  for (const surface of ['desktop', 'vscode', 'mobile'] as const) {
    const call: any = await drawCall($, { surface, props: { tool_use_id: 't2' } } as any, ROW)
    const texts = [call, appPane(kit(), shown({ look: 'app', view }), surface)].flatMap(tree => all(tree, 'Text'))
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
  const cards = all(appPane(kit(), shown({ look: 'app' }), 'desktop'), 'Button').filter(({ props }) => props.key.startsWith('agent-')).map(said)
  assert.deepEqual(cards.map(card => card.filter(text => /working|failed|done|(?:Opus|Sonnet|Haiku) \d/.test(text))), [
    ['(working)', 'Opus 5.5 · from Sonnet: a second try, one step up · high effort'], ['failed', 'Sonnet 5.5 · from Opus: your limit is Sonnet · medium effort'],
    ['(done)', 'Haiku 5.5 · it only finds and reads · medium effort']])
})

test('what has no room in a narrow pane wraps, so nothing is cut off, and no button drops out', () => {
  assert.deepEqual(lines(ladderLines(ladderOf(VIEW, []), 34, 'bars').slice(-2)), ['▁ Haiku   finding, reading,', '          running checks'])
  assert.deepEqual(lines(ladderLines(ladderOf(VIEW, []), 34, 'plain').slice(-2)), ['. Haiku   finding, reading,', '          running checks'])
  const wraps = (more: Partial<Shown>): Record<string, string> => Object.fromEntries(all(terminalPane(kit(), shown(more), 60, 40), 'Text').filter(one => one.props.wrap).map(one => [said(one)[0]!, one.props.wrap]))
  const view = { ...VIEW, cap: 'opus', floor: 'sonnet' }
  assert.equal(wraps({ view })['This session: ▅ Opus 5.5, medium effort · limit ▅ Opus · minimum ▃ Sonnet'], 'wrap')
  const runs = '▃ Sonnet 5.5 · from Opus: your limit is Sonnet · medium effort'
  assert.deepEqual([wraps({})[runs], wraps({})['fix the flaky test']], ['wrap', 'wrap'])
  assert.equal(all(terminalPane(kit(), shown(), 60, 40), 'Box').find(({ props }) => props.columnGap === 3)!.props.flexWrap, 'wrap')
})

test('a ladder keeps to its width, whatever stands on it', () => {
  const many = Array.from({ length: 40 }, (_, at) => agent(`m${at}`, { model: FAMILIES[at % 4]!, call: at % 3 ? 't2' : 't3', usd: 1, ms: 1 }))
  for (const width of [20, 36, 44, 60, 120]) for (const agents of [[], BOARD.agents, many]) for (const look of ['bars', 'plain'] as const) {
    for (const line of lines(ladderLines(ladderOf(VIEW, agents), width, look, 3))) assert.ok(line.length <= width, `${width}: ${line}`)
  }
  const [, , sonnet, haiku] = lines(ladderLines(ladderOf(VIEW, [...Array(40).fill(DONE), ...Array(40).fill(FAILED)]), 60, 'bars'))
  assert.deepEqual([sonnet!.includes('✗'), haiku!.includes('✓')], [true, false], 'the newest are drawn where not all fit')
})

test('an agent on a model that is on no rung stands on one of its own, and its cost at another model\'s rates is not counted', () => {
  const odd = [agent('n1', { model: 'claude-nova-7-1', usd: 5, unpriced: true, ms: 1 }), DONE]
  const { rungs, beads } = ladderOf(VIEW, odd)
  assert.deepEqual([rungs.at(-1)!.name, rungs.at(-1)!.count, rungs.at(-1)!.usd, beads[0]!.at], ['other', 1, 0, 4])
  assert.equal(total(odd), 'at least $0.004')
  assert.equal(ladderOf({ ...VIEW, rungs: [...RUNGS, { name: 'nova' }] }, odd).rungs[0]!.count, 1)
  assert.ok(inApp({ board: { ...BOARD, agents: odd } }).includes('no price'))
  const moved = ladderOf({ ...VIEW, routes: { t1: { model: 'team/large', was: 'team/small' } } }, [agent('n2', { call: 't1', model: 'team/large' })])
  assert.deepEqual(moved.beads, [{ state: 'done', at: 4 }], 'no way is drawn from a rung to itself')
})

test('a cost that is only the least it can be says so on its rung, also where the agent it leaves out has no row any more', () => {
  const agents = [DONE, agent('n1', { model: 'claude-haiku-5-5', ms: 1 })]
  assert.ok(inTerminal({ look: 'spoken', board: { ...BOARD, agents } }).includes('Haiku: 2 agents, at least $0.004'))
  for (const ladder of [ladderOf(VIEW, agents), ladderOf(VIEW, [DONE], [{ status: 'completed', model: 'claude-haiku-5-5', count: 1, usd: 0, isOpen: true }])]) {
    assert.match(lines(ladderLines(ladder, 60, 'bars')).at(-1)!, / >\$0\.004$/)
    const { source, alt } = mapOf(ladder, 420)
    assert.match(source, />&gt;\$0\.004</)
    assert.match(alt, /, at least \$0\.004\.$/)
  }
})

test('a state that needs the person has a color of its own in a terminal, in place of its model\'s', () => {
  const colorOf = (mark: string): unknown => all(terminalPane(kit(), shown()), 'Text').find(one => one.props.color && said(one)[0] === mark)?.props.color
  assert.deepEqual([colorOf('●'), colorOf('✗')], ['claude', 'error'])
  assert.equal(statusParts({ agents: [], routing: false }, 'bars')[0]!.color, 'warning')
})

test('a state that a mark alone would not tell is a word too, and an agent whose end nobody knows has no time', () => {
  const agents = ['killed', 'waiting', 'ended'].map(status => agent(status, { status, started: NOW - 5000 }))
  for (const drawn of [inTerminal({ board: { ...BOARD, agents } }), inApp({ board: { ...BOARD, agents } })]) {
    assert.deepEqual(drawn.map(line => line.trim()).filter(line => /^(?:stopped|waiting|ended|5s)$/.test(line)), ['ended', 'waiting', 'stopped'])
  }
  assert.deepEqual([timeOf(agents[2]!, NOW), timeOf(WORKING, NOW)], ['', '2m 31s'])
})

test('the light runs only on the rail of an agent at work, up to its mark', () => {
  const lit = Array.from({ length: 60 }, (_, frame) => lines(ladderLines(ladderOf(VIEW, BOARD.agents), 60, 'bars', frame)))
  const rows = lit.flatMap(drawn => drawn.filter(line => line.includes('━')))
  assert.ok(rows.length > 10 && rows.every(line => line.startsWith('▅ Opus') && line.indexOf('━') < line.indexOf('●') && line.split('━').length === 2), rows[0])
  assert.ok(!lines(ladderLines(ladderOf(VIEW, [DONE, FAILED]), 60, 'bars', 1)).join('').includes('━'))
})

test('the light runs along the rail of an agent at work, and stands still where less motion is asked for or the window is not looked at', () => {
  const props = { ladder: ladderOf(VIEW, BOARD.agents), width: 60, look: 'bars' as const }
  const surface: any = { elements: kit(), isWindowFocused: true, isMotionReduced: false, every: (_: number, beat: () => void) => { surface.beat = beat }, setState: (state: number) => { surface.state = state } }
  const frame = (): string => said(Moving(props, surface)).join('\n')
  const first = frame()
  surface.beat()
  assert.notEqual(frame(), first)
  assert.equal(frame().replaceAll('━', '─'), first.replaceAll('━', '─'))
  surface.isWindowFocused = false
  const seen = surface.state
  surface.beat()
  assert.equal(surface.state, seen)
  surface.isMotionReduced = true
  assert.equal(frame(), lines(ladderLines(props.ladder, 60, 'bars')).join('\n'))
})

test('an app\'s map says in words what it shows, moves only while an agent works, and is the same picture until one starts, ends or moves', () => {
  const map = (agents: Agent[], view = VIEW) => mapOf(ladderOf(view, agents), 420)
  assert.equal(map(BOARD.agents).alt, 'Where the agents ran. Fable: no agent. Opus: 1 working, 1 moved from Sonnet. Sonnet: 1 failed, 1 moved from Opus. Haiku: 1 done.')
  assert.equal(map([DONE, FAILED]).alt, 'Where the agents ran. Fable: no agent. Opus: no agent. Sonnet: 1 failed, 1 moved from Opus, $0.061. Haiku: 1 done, $0.004.')
  assert.equal(map([], { ...VIEW, rungs: [...RUNGS.slice(0, 3), { name: 'fable', out: 'above your limit' }] }).alt,
    'The models, the strongest first. Fable: above your limit. Opus: design, review, research. Sonnet: writing to a clear brief. Haiku: finding, reading, running checks.')
  assert.match(map(BOARD.agents).source, /prefers-reduced-motion:reduce/)
  assert.doesNotMatch(map([DONE, FAILED]).source, /animation/)
  assert.equal(map([DONE, { ...WORKING, usd: 9 }]).source, map([DONE, WORKING]).source)
  assert.match(map([DONE, FAILED]).source, /\$0\.061/)
  const odd = map([agent('x', { model: 'a"b<c' })], { ...VIEW, rungs: [{ name: 'a"b<c' }] })
  assert.doesNotMatch(odd.source, /a"b|b<c/)
  assert.ok(mapOf(ladderOf(VIEW, Array.from({ length: 30 }, (_, at) => agent(`${at}`, { call: 't2', model: 'sonnet' }))), 640).source.length < 131_072)
})

test('the map draws the way of each agent that was moved, from the model it came from to the one it ran on, and of no other', () => {
  const ways = (agents: Agent[]) => [...mapOf(ladderOf(VIEW, agents), 420).source.matchAll(/<path class="(\w*)" d="M(\d+) (\d+)V(\d+)" stroke="#FFB23E"/g)].map(([, kind, , from, to]) => [kind, Number(from), Number(to)])
  const [opus, sonnet] = [59, 93] // each model's line, from the top
  assert.deepEqual(ways(BOARD.agents), [['', opus + 4, sonnet - 9], ['way', sonnet - 4, opus + 9]], 'the failed one down to Sonnet, and the one at work up to Opus')
  assert.deepEqual(ways([DONE]), [])
  // A model's words give way to its rail where a way crosses them, also between its two ends.
  const words = (model: string, was: string, ...out: string[]): string[] => {
    const view = { ...VIEW, rungs: RUNGS.map(({ name }) => ({ name, ...(out.includes(name) ? { out: `no ${name}` } : {}) })), routes: { t1: { model, was } } }
    return [...mapOf(ladderOf(view, [{ ...DONE, model }]), 420).source.matchAll(/>no (\w+)</g)].map(([, name]) => name!)
  }
  assert.deepEqual([words('sonnet', 'fable', 'fable', 'opus', 'haiku'), words('fable', 'haiku', 'opus', 'sonnet'), words('sonnet', 'opus', 'fable', 'opus')], [['haiku'], [], ['fable']])
})

test('the mark of a model fills as many bars as the model is strong', () => {
  assert.deepEqual(FAMILIES.map(name => [...modelIcon(name).matchAll(/fill="(#\w+)"/g)].filter(([, color]) => color !== '#8A8F98').length), [1, 2, 3, 4])
})

test('an app\'s narrowest map has room for its words and for each mark, and counts the agents it has no room to draw', () => {
  const many = Array.from({ length: 40 }, (_, at) => agent(`${at}`, { call: at < 20 ? 't1' : 't2', model: at < 20 ? 'haiku' : 'sonnet' }))
  const { source, alt } = mapOf(ladderOf(VIEW, many), 320)
  const places = [...source.matchAll(/<g transform="translate\((\d+) (\d+)\)">/g)].map(([, x, y]) => [Number(x), Number(y)] as const)
  assert.ok(places.length > 5 && places.every(([x], at) => !at || x - places[at - 1]![0] >= 13), JSON.stringify(places))
  assert.deepEqual([...new Set(places.map(([, y]) => y))], [93], 'the newest, which all ran on Sonnet')
  assert.match(source, />20<\/text>[^]*>20<\/text>/)
  assert.match(alt, /Sonnet: 20 done, 20 moved from Opus\. Haiku: 20 done\.$/)
  const board = { ...BOARD, agents: [DONE, FAILED] }
  // A side bar of VS Code as it opens has 29 columns for the pane, two of them its own padding.
  const maps = [20, 29, 40, 120].map(columns => all(appPane(kit(), shown({ look: 'app', board }), 'vscode', columns), 'Svg').find(({ props }) => props.alt.startsWith('Where'))!.props)
  assert.deepEqual(maps.map(({ source }) => /^<svg [^>]*? width="(\d+)"/.exec(source)![1]), ['220', '220', '300', '940'])
  assert.ok(maps.every(({ width }) => width === 2000), 'an app shrinks it to the pane, as wide as the cards under it')
  assert.deepEqual(maps.map(({ source }) => source.includes('$0.061')), [false, false, true, true], 'a narrow one leaves the costs to the cards')
  assert.equal(new Set(maps.map(({ alt }) => alt)).size, 1, 'and says them all the same')
  const out = mapOf(ladderOf({ ...VIEW, rungs: [...RUNGS.slice(0, 3), { name: 'fable', out: 'above your limit' }] }, []), 320).source
  assert.match(out, /<g opacity=".7">(?:(?!<\/g>)[^])*Fable<\/text><\/g><text [^>]*>above your limit</, 'only the mark and the name are faint')
})

test('a narrow pane of an app gives a name its card\'s whole width, and lets each row with a button in it wrap', () => {
  const view = { ...VIEW, rungs: RUNGS.map(one => (one.name === 'haiku' ? { name: 'haiku', out: 'resting after failed calls', retry: true as const } : one)) }
  for (const surface of ['desktop', 'vscode', 'mobile'] as const) {
    const [narrow, wide] = [28, 52].map(columns => appPane(kit(), shown({ look: 'app', view }), surface, columns))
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
  const cardAt = (columns: number): Node => all(appPane(kit(), shown({ look: 'app' }), 'vscode', columns), 'Box').find(({ props }) => props.key === 'card-a2')!
  const held = (columns: number): string[] => all(cardAt(columns), 'Text').flatMap(({ props }) => [props.children].flat()).filter(text => typeof text === 'string').flatMap(text => text.match(/\S+\u00a0[^\s·]\S*/g) ?? [])
  const rows = (columns: number): unknown[] => [cardAt(columns).props.flexDirection, all(cardAt(columns), 'Box').find(one => said(one)[0] === 'fix the flaky test' && one.props.alignItems)!.props.flexWrap]
  assert.deepEqual([20, 24].map(held), [[], ['medium\u00a0effort', '1m\u00a037s']])
  assert.deepEqual([20, 24].map(rows), [['column', 'wrap'], [undefined, 'nowrap']])
  const agents = all(appPane(kit(), shown({ look: 'app' }), 'vscode', 20), 'Box').find(one => below(one).some(child => child.props?.label === 'Show details'))!
  assert.equal(agents.props.columnGap, 'md', 'without a gap VS Code moves a button after a text to the right, also on a line of its own')
})

test('an app\'s map keeps its words inside, in as many lines as they need, beside the longest name', () => {
  const words = (width: number, names = FAMILIES) => [...mapOf(ladderOf({ ...VIEW, rungs: names.map((name, at) => ({ name, work: RUNGS[at]!.work! })) }, []), width).source
    .matchAll(/<text x="([\d.]+)" y="([\d.]+)" font-size="12.5"[^>]*>([^<]+)</g)].map(([, x, y, text]) => ({ x: Number(x), y: Number(y), text: text! }))
  assert.deepEqual(words(220).map(({ text }) => text), ['the hardest work', 'alone', 'design, review,', 'research', 'writing to a clear', 'brief', 'finding, reading,', 'running checks'])
  assert.deepEqual(words(320).map(({ text }) => text), ['the hardest work alone', 'design, review, research', 'writing to a clear brief', 'finding, reading, running checks'])
  for (const width of [220, 260, 320, 640]) for (const { x, text } of words(width)) assert.ok(x + 6 * text.length <= width - 16, `${width}: ${text}`)
  assert.ok(words(220).every(({ y }, at, all) => !at || y - all[at - 1]!.y >= 14), 'no line stands on another')
  assert.ok(words(640, ['haiku', 'sonnet', 'a-gateway-model', 'fable'])[0]!.x > words(640)[0]!.x)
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
  }
  assert.equal(all(appPane(kit(), shown({ look: 'app' }), 'desktop'), 'Button').filter(({ props }) => props.key.startsWith('agent-')).length, 3)
  const label = (unfolded: string): string => inApp({ unfolded }, 'vscode').find(line => line.endsWith('details]'))!
  assert.deepEqual([label('a1'), label('all')], ['[Show details]', '[Hide details]'], 'one agent that a terminal unfolded is not all of them')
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
  const text = '| Agent | Ran on | Est. cost |\n| :- | :- | -: |\n| general-purpose | claude-opus-5-6 x2 | $0.26 |'
  const answer = async (columns: number) => said(await drawAnswer($, { surface: 'terminal', viewport: { columns }, props: { text } } as any)).slice(1)
  assert.deepEqual([(await answer(36))[0], (await answer(80))[0]], ['general-purpose', 'Agent'], 'in columns only where they have room')
})

test('an agent unfolds to what it is doing, the full reason and its size', () => {
  assert.deepEqual(moreOf(WORKING, shown()), ['Now: Reading the fixtures', 'general-purpose, 21.9k tokens in use'])
  assert.deepEqual(moreOf(DONE, shown()), ['Explore only finds, so it runs on haiku.'])
  const has = (unfolded: string, drawn: (more: Partial<Shown>) => string[]): boolean[] => ['Now: Reading the fixtures', 'Explore only finds, so it runs on haiku.'].map(line => drawn({ unfolded }).includes(line))
  assert.deepEqual([has('a3', inTerminal), has('a1', inApp), has('all', inApp), has('zz', inTerminal)], [[true, false], [false, true], [true, true], [false, false]])
})

test('a pane with no agent yet says what will happen, and makes no number up', () => {
  for (const drawn of [inTerminal({ board: { agents: [] } }), inTerminal({ view: undefined, board: undefined }), inTerminal({ view: undefined, board: undefined }, 40, 6), inApp({ board: { agents: [] } }), inApp({ view: undefined, board: undefined })]) {
    assert.ok(drawn.includes('No agent has started since this session was opened. When Claude starts one, it shows here with the model it runs on.'), drawn.join('\n'))
    assert.doesNotMatch(drawn.join('\n'), /\$|%|undefined|null|NaN/)
  }
})

test('with routing off the pane says so and offers to turn it on', () => {
  const off = { board: { ...BOARD, routing: false } }
  const said = 'Routing is off: the router leaves the model of each agent as it is.'
  assert.ok(inTerminal(off).includes('routing off') && inTerminal(off).includes('[turn routing on]') && inTerminal(off).includes(said))
  assert.ok(inApp(off).includes('[Turn routing on]') && inApp(off).includes(said))
  for (const drawn of [inTerminal(off), inApp(off)]) assert.ok(drawn.indexOf(said) < drawn.findIndex(line => line.endsWith('fix it again')), 'over the agents, where it is seen')
  const variant = (more: Partial<Shown>): unknown => all(appPane(kit(), shown({ look: 'app', ...more }), 'desktop'), 'Button').find(({ props }) => props.key === 'route')!.props.variant
  assert.deepEqual([variant({}), variant(off)], [undefined, 'primary'])
})

test('with routing off no limit is shown as one that holds', () => {
  const [off, view] = [{ board: { ...BOARD, routing: false } }, { ...VIEW, cap: 'opus', floor: 'sonnet' }]
  assert.equal(textOf(sessionParts(shown({ ...off, view }))), 'This session: ▅ Opus 5.5, medium effort')
  assert.deepEqual(notices(shown({ ...off, view })), ["Routing is off: the router leaves the model of each agent as it is. Your limits don't hold until it is on again."])
  const setup = (mode: string): any => ({ reg: { byStrength: () => FAMILIES }, permitted: () => new Set(['haiku', 'opus', 'fable']), input: { options: { mode, cap: 'opus', floor: 'opus' } } })
  assert.deepEqual(rungsOf(setup('off'), {} as any, { opus: { until: NOW + 1 } } as any, NOW), [{ name: 'haiku' }, { name: 'sonnet', out: 'not allowed here' }, { name: 'opus' }, { name: 'fable' }])
})

test('where every call is refused, the pane and the line say that no agent can start, and why, in place of what will show here', async () => {
  const board: Board = { routing: true, blocked: 'each has to run on Opus, above your limit', agents: [] }
  const said = 'No agent can start: each has to run on Opus, above your limit.'
  const drawn = [...[[100, 40], [40, 40], [40, 12], [40, 6]].map(([columns, rows]) => inTerminal({ board }, columns, rows)), inTerminal({ board, look: 'spoken' }), ...(['desktop', 'vscode', 'mobile'] as const).map(surface => inApp({ board }, surface))]
  for (const texts of drawn) {
    assert.deepEqual([texts.filter(text => text === said).length, texts.some(text => text.includes('routing on') || text.includes('it shows here'))], [1, false], texts.join('\n'))
  }
  assert.ok(inTerminal({ board: { ...BOARD, blocked: board.blocked! } }).includes(said), 'also over agents that started before')
  const line = (agents: Agent[], look: Look): string => textOf(statusParts({ ...board, agents }, look))
  assert.deepEqual([line([], 'app'), line([DONE], 'app'), line([], 'bars')], ['no agent can start', 'no agent can start · $0.004 est. · 1 done', 'no agent can start'])
  assert.equal(statusParts({ ...board, routing: false }, 'app')[0]!.text, 'routing off')
  const [state, mine] = [{} as Record<string, any>, desk()]
  const { $ } = engine(state)
  await publish($, mine, given({ blocked: 'x' }))
  assert.equal(state.board.blocked, 'x')
  await publish($, mine, given())
  assert.equal('blocked' in state.board, false)
})

test('no agent is said to be able to start only where the router refuses every call, on any machine', () => {
  const says = (session: string, options = {}, env: Record<string, string> = {}, policy: object = {}): string | undefined => {
    const world = worldOf({ files: { shipped }, options, env: new Map(Object.entries(env)), now: NOW, marks: {}, settings: { policy, user: {}, project: {}, local: {}, flag: {} } })
    return blockOf(new Setup(world.from({ parent: session, nested: false, sessionModel: session })), aroundOf(begin(options), world), {}, NOW)
  }
  const force = (model: string) => ({ CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', CLAUDE_CODE_SUBAGENT_MODEL: model })
  assert.deepEqual([says('claude-opus-5-6'), says('claude-opus-5-6', { max_tier: 'sonnet' }), says('claude-opus-5-6', { max_tier: 'sonnet' }, force('haiku'))], [undefined, undefined, undefined])
  assert.equal(says('claude-opus-5-6', { max_tier: 'sonnet' }, force('opus')), 'each has to run on Opus, above your limit')
  assert.equal(says('claude-opus-5-6', { min_tier: 'sonnet' }, force('haiku')), 'each has to run on Haiku, below your minimum')
  assert.equal(says('claude-opus-5-6', { max_tier: 'sonnet' }, {}, { availableModels: ['opus', 'fable'] }), 'no model inside your limits is allowed here')
  assert.equal(says('claude-opus-5-6', { max_tier: 'sonnet', routing_mode: 'off' }, force('opus')), undefined)
  let blocked = 0
  for (const { user, project, options, env, sources, sessionModel, switched, call } of cases(Number(process.env.SWEEP ?? 5000), Number(process.env.SEED ?? 5))) {
    const world = worldOf({ files: { shipped, user, project }, options, env: new Map(env), now: NOW, marks: {}, settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...sources }, switched })
    const setup = new Setup(world.from({ parent: sessionModel, nested: false, sessionModel }))
    const why = blockOf(setup, aroundOf(begin(options), world), {}, NOW)
    if (!why || call.agent === 'fork') continue
    blocked++
    assert.match(why, /^(each has to run on (Haiku|Sonnet|Opus|Fable), |each has to run on a model your|no model inside|this folder's settings)/)
    for (const kind of ['subagent', 'teammate'] as const) {
      const { facts, decision } = routeCall(setup, { ...call, kind, last: null, ...world.around } as Parameters<typeof routeCall>[1])
      if (!facts.opened.size) assert.equal(decision.action, 'deny', `${why}; ${JSON.stringify(call)}: ${decision.reason}`)
    }
  }
  assert.ok(blocked > 50, `${blocked}`)
})

test('the button of an app that turns routing off stays where it is pressed, so a second press turns it on again', () => {
  const view = { ...VIEW, cap: 'opus', floor: 'sonnet' }
  for (const surface of ['desktop', 'vscode', 'mobile'] as const) for (const columns of [20, 28, 52]) {
    const [on, off] = [true, false].map(routing => all(appPane(kit(), shown({ look: 'app', view, board: { ...BOARD, routing } }), surface, columns), 'Box').find(one => below(one).some(child => child.props?.key === 'route'))!)
    // A row wraps by the full length of its text, so the line starts small and grows into the room beside the button.
    for (const { props } of [on!, off!]) assert.deepEqual([props.flexWrap, props.children[0].props.width, props.children[0].props.flexGrow, props.children[0].props.flexShrink], ['wrap', 20, 1, 1])
    assert.deepEqual([on, off].map(said), ['off', 'on'].map(to => ['This session: Opus 5.5, medium effort · limit Opus · minimum Sonnet', `[Turn routing ${to}]`]), 'as long as before')
    const struck = (row: any): string => all(row, 'Text').filter(({ props }) => props.strikethrough).flatMap(said).join('')
    assert.deepEqual([on, off].map(struck), ['', 'limit Opusminimum Sonnet'], 'and none reads as one that holds')
  }
})

test('each open model says when it gets work, also one stronger than the session', () => {
  const says = (session: string, options = {}, env: Record<string, string> = {}, policy = {}): (string | undefined)[] => {
    const world = worldOf({ files: { shipped }, options, env: new Map(Object.entries(env)), now: NOW, marks: {}, settings: { policy, user: {}, project: {}, local: {}, flag: {} } })
    return rungsOf(new Setup(world.from({ parent: session, nested: false, sessionModel: session })), aroundOf(begin(options), world), {}, NOW).map(({ work, out }) => out ?? work)
  }
  const [checks, brief, rest, named] = ['finding, listing, running checks', 'writing to a clear brief', 'agents no model is named for', 'when Claude names it']
  assert.deepEqual(says('claude-opus-5-6'), [checks, brief, 'design, review, research', named])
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
})

test('a model that rests after failed calls is named, with a button that tries it again', async () => {
  let tried = 0
  const view = { ...VIEW, rungs: [...RUNGS.slice(0, 2), { name: 'opus', out: 'resting after failed calls', retry: true as const }, RUNGS[3]!] }
  assert.deepEqual(notices(shown({ view })), ['Opus rests after failed calls, so other models take the work.'])
  assert.deepEqual(notices(shown({ view, board: { routing: true, blocked: 'x', agents: [] } })), ['No agent can start: x.', 'Opus rests after failed calls.'])
  const acts = { ...shown().acts, retry: async () => { tried++ } }
  for (const tree of [terminalPane(kit(), shown({ view, acts })), appPane(kit(), shown({ view, acts, look: 'app' }), 'desktop')]) await all(tree, 'Button').find(({ props }) => props.key === 'retry')!.props.onPress()
  assert.equal(tried, 2)
  assert.ok(inTerminal({ view }).includes('[retry Opus]') && inApp({ view }).includes('[Retry Opus]'))
  assert.ok(inTerminal({ view }, 100, 12).includes(notices(shown({ view }))[0]!), 'also in a short pane')
})

test('a pane with room for it says how its buttons are reached, and none of them takes a letter that is meant for the prompt', () => {
  const how = 'Ctrl+X, then Tab to a button'
  assert.deepEqual([inTerminal({}, 68).includes(how), inTerminal({}, 67).includes(how)], [true, false])
  const view = { ...VIEW, rungs: [RUNGS[0]!, { name: 'sonnet', out: 'resting after failed calls', retry: true as const }] }
  for (const look of ['bars', 'plain', 'spoken'] as const) for (const rows of [12, 40]) {
    const buttons = all(terminalPane(kit(), shown({ look, view }), 80, rows), 'Button')
    assert.equal(buttons.length, 6)
    assert.deepEqual(buttons.filter(({ props }) => props.hotkey || props.action || props.autoFocus), [])
  }
})

test('under a ladder that leaves the list a few rows, each agent is one line, and more of them show', () => {
  const [tight, free] = [18, 40].map(rows => inTerminal({}, 60, rows))
  const run = '▃ Sonnet 5.5 · from Opus: your limit is Sonnet · medium effort'
  assert.deepEqual([tight!.includes(run), free!.includes(run)], [false, true])
  assert.ok(tight!.includes('fix the flaky test') && tight!.some(line => line.startsWith('▇ Fable')))
  assert.ok(inTerminal({ unfolded: 'a2' }, 60, 18).includes(run), 'a press still shows why')
})

test('in a pane with rows enough the counts wrap where they have no room beside the cost, so none is lost', () => {
  const pane = terminalPane(kit(), shown(), 40, 45)
  const row = all(pane, 'Box').find(({ props }) => props.justifyContent && said({ type: 'Box', props })[0] === '1 working · 1 failed · 1 done')!
  assert.deepEqual([said(row).at(-1), all(row, 'Text').find(({ props }) => props.wrap)!.props.wrap], ['$0.265 est.', 'wrap'])
})

// How Claude Code lays the pane out, written apart from the pane's own count of its rows: a text wraps at its spaces, a row's last part keeps its width.
const breaks: RegExp[] = []
const wrapped = (text: string, room: number): number => (text.match(breaks[room] ??= new RegExp(`\\S{${room}}|(?! ).{0,${room - 1}}\\S(?= |$)`, 'g')) ?? ['']).length
type Size = { rows: number; cells: number }
const sizes = new WeakMap<object, Map<number, Size>>()
function sizeOf(node: any, room = Infinity): Size {
  if (!sizes.has(node)) sizes.set(node, new Map())
  const known = sizes.get(node)!
  if (!known.has(room)) known.set(room, measured(node, room))
  return known.get(room)!
}
function measured(node: any, room: number): Size {
  if (node.type === 'Text') {
    const [text] = said(node) as [string]
    return { rows: node.props.wrap === 'wrap' && room < Infinity ? wrapped(text, room) : 1, cells: Math.min(room, text.length) }
  }
  if (node.type === 'Client') return { rows: node.props.height, cells: node.props.width }
  if (node.type === 'Button') return node.props.label ? { rows: 1, cells: node.props.label.length + 4 } : sizeOf(node.props.children, room)
  const { flexDirection, flexWrap, rowGap = 0, columnGap = 0, paddingLeft = 0, paddingRight = 0, width = room } = node.props
  const [inner, inside] = [Math.min(width, room) - paddingLeft - paddingRight, below(node)]
  if (flexDirection === 'column') return { rows: inside.reduce((sum, one) => sum + sizeOf(one, inner).rows, rowGap * Math.max(0, inside.length - 1)), cells: Math.max(0, ...inside.map(one => sizeOf(one).cells)) }
  const cells = inside.map(one => sizeOf(one).cells)
  if (flexWrap) return { rows: cells.reduce(([rows, end], one) => (end && end + one > inner ? [rows + 1, one + columnGap] : [rows, end + one + columnGap]), [1, 0])[0]!, cells: inner }
  const whole = cells.reduce((sum, one) => sum + one, columnGap * (inside.length - 1))
  const gives = inside.findIndex(one => one.props.flexShrink !== 0 && one.props.wrap !== undefined || one.props.flexShrink === 1)
  return { rows: Math.max(...inside.map((one, at) => sizeOf(one, at === gives ? inner - whole + cells[at]! : undefined).rows)), cells: whole }
}

test('a taller pane never shows fewer agents, and what it leaves out is always counted', () => {
  const names = ['port it', 'fix the flaky test in the payment module', 'map', 'a very long description of the work that this one agent has to do, longer than any pane is wide']
  const many = Array.from({ length: 30 }, (_, at) => agent(`m${at}`, { name: names[at % 4]!, call: `t${at % 3 + 1}`, model: ['haiku', 'opus'][at % 2]!, status: at % 3 ? 'failed' : 'completed', usd: at / 9, ms: at * 7000 }))
  const rests = { ...VIEW, cap: 'opus', rungs: [{ name: 'haiku', out: 'resting after failed calls', retry: true as const }, ...RUNGS.slice(1)] }
  for (const columns of [32, 44, 57, 71, 120]) for (const count of [1, 4, 12, 30]) for (const [look, view, more] of [['bars', VIEW, {}], ['bars', rests, {}], ['bars', rests, { routing: false }], ['plain', VIEW, { blocked: 'no model inside your limits is allowed here' }], ['spoken', rests, {}]] as const) {
    let last = 0
    for (let rows = 1; rows <= 80; rows++) {
      const pane = terminalPane(kit(), shown({ view, look, board: { ...BOARD, now: undefined, ...more, agents: many.slice(0, count) } }), columns, rows)
      const list = all(pane, 'Box').find(({ props }) => props.overflowY)!
      const room = rows - sizeOf(pane, columns).rows + sizeOf(list, columns).rows
      const says = `${columns}x${rows}, ${count} agents, ${look}: ${JSON.stringify(more)}`
      let seen = 0
      if (sizeOf(list, columns).rows <= room) seen = count
      else {
        assert.ok(!said(pane).some(text => text.startsWith('▇ Fable')), says)
        let left = room >= 3 ? room - 1 : room // Claude Code's own line, which counts what the list holds more
        for (const one of below(list)) if ((left -= sizeOf(one, columns - 4).rows) >= 0) seen++
        if (room === 2 && count > 1) assert.ok(said(pane).includes(`${count - 1} more`), says)
      }
      assert.ok(seen >= last, `${says}: ${seen} after ${last}`)
      last = seen
    }
    if (count < 30) assert.equal(last, count)
  }
})

test('where each agent is one line, the models stand in a column, with the state before them', () => {
  const agents = [...BOARD.agents, agent('a4', { name: 'port it', model: 'opus', status: 'killed', ms: 5000, usd: 1.5 })]
  const facts = inTerminal({ board: { ...BOARD, agents } }, 100, 18).filter(line => /[▁▃▅▇] \w+ \d?.*\d+s/.test(line))
  assert.deepEqual(facts, ['▅ Opus 5.5     2m 31s    $0.200', 'stopped  ▅ Opus             5s     $1.50', 'failed  ▃ Sonnet 5.5   1m 37s    $0.061', '▁ Haiku 5.5       21s    $0.004'])
  assert.equal(new Set(facts.map(line => line.length - line.search(/[▁▃▅▇]/))).size, 1)
})

test('a pane of 4 rows is the count and one line for each agent, and a narrow one drops what is done before what needs the person', () => {
  const short = inTerminal({}, 100, 4)
  assert.equal(short[0], '▁▃▅▇ 1 working · 1 failed · 1 done · $0.265 est.')
  assert.ok(!short.some(line => line.startsWith('[')), 'no buttons')
  assert.ok(short.includes('fix the flaky test') && short.includes('failed  ▃ Sonnet 5.5   1m 37s    $0.061'))
  assert.ok(inTerminal({}, 40, 6).includes('▃ Sonnet 5.5'), 'a narrow one leaves the figures out')
  assert.equal(inTerminal({}, 40, 6)[0], '▁▃▅▇ 1 working · 1 failed')
  assert.deepEqual(inTerminal({ board: { ...BOARD, routing: false } }, 60, 6).slice(0, 2), ['▁▃▅▇ 1 working · 1 failed · $0.265 est.', 'routing off'])
  assert.ok(inTerminal({}, 40, 12).includes('[turn routing off]'))
  assert.ok(!short.some(line => line.includes('your limit')))
  const open = inTerminal({ unfolded: 'a2' }, 80, 6)
  assert.ok(open.includes('▃ Sonnet 5.5 · from Opus: your limit is Sonnet · medium effort'), 'a press unfolds the reason and the effort')
})

test('where only ASCII is sure to draw, every line is ASCII', () => {
  for (const [columns, rows] of [[100, 40], [40, 40], [40, 6]] as const) for (const board of [BOARD, { ...BOARD, agents: [] }]) {
    for (const line of raw(terminalPane(kit(), shown({ look: 'plain', board }), columns, rows))) assert.match(line, ASCII)
  }
  assert.match(written(statusParts(BOARD, 'plain')), ASCII)
  assert.match(written(callParts({ model: 'sonnet', effort: 'medium', ms: 97_000, usd: 1 }, 'plain')), ASCII)
})

test('for a screen reader the pane is flat text with each state a word, and nothing that moves or ticks', async () => {
  const pane = terminalPane(kit(), shown({ look: 'spoken', view: { ...VIEW, cap: 'opus', rungs: [...RUNGS.slice(0, 3), { name: 'fable', out: 'above your limit' }] } }), 100, 40)
  assert.deepEqual(all(pane, 'Client'), [])
  assert.deepEqual(said(pane), ['Model Router, routing on', 'This session: Opus 5.5, medium effort, limit Opus', 'Fable: above your limit', 'Opus: 1 agent, $0.200', 'Sonnet: 1 agent, $0.061', 'Haiku: 1 agent, $0.004',
    '1 working, 1 failed, 1 done, $0.265 est.', 'fix it again, working, $0.200, Opus 5.5, from Sonnet: a second try, one step up, high effort',
    'fix the flaky test, failed, 1m 37s, $0.061, Sonnet 5.5, from Opus: your limit is Sonnet, medium effort', 'map the module, done, 21s, $0.004, Haiku 5.5, it only finds and reads, medium effort', '[turn routing off]', '[close]', 'Ctrl+X, then Tab to a button'])
  let asked = 0
  const $ = (isScreenReader: boolean): any => ({ session: { info: async () => ({ isScreenReader }) }, state: { get: async ({ key }: { key: string }) => ({ value: { routes: VIEW, board: BOARD }[key] }) }, ui: { resolve: kit } })
  const draw = (isOn: boolean) => drawPane($(isOn), { surface: 'terminal', props: { bodyColumns: 100 } } as any, shown().acts, () => { asked++ })
  assert.ok(said(await draw(true)).includes('Model Router, routing on'))
  assert.equal(asked, 0)
  await draw(false)
  assert.equal(asked, 1)
  const [status] = said(await drawStatus($(true), { surface: 'terminal', props: { text: null, maxRows: 3, columns: 80 } } as any, 'own' as any))
  assert.equal(status, 'routing on, 1 working, 1 failed, 1 done, $0.265 est.')
})

test('each agent has its reason where all of them have room with it, and the list is the part that scrolls', () => {
  const agents = Array.from({ length: 9 }, (_, at) => ({ ...FAILED, id: `f${at}` }))
  const reasons = (rows: number): number => inTerminal({ board: { ...BOARD, now: undefined, agents } }, 100, rows).filter(line => line.includes('your limit is Sonnet')).length
  assert.deepEqual([reasons(40), reasons(32), reasons(31)], [9, 9, 0])
  for (const look of ['bars', 'spoken'] as const) for (const rows of [40, 18, 6]) {
    assert.deepEqual(all(terminalPane(kit(), shown({ look }), 100, rows), 'Box').filter(({ props }) => props.overflowY).map(({ props }) => [props.key, props.overflowY]), [['agents', 'scroll']])
  }
})

test('a minimized pane is one line, with nothing to press', async () => {
  const $: any = { session: { info: async () => ({}) }, state: { get: async ({ key }: { key: string }) => ({ value: { routes: VIEW, board: BOARD }[key] }) }, ui: { resolve: kit } }
  const pane = await drawPane($, { surface: 'desktop', props: { placement: 'widget', bodyColumns: 28 } } as any, shown().acts, () => {})
  assert.deepEqual([said(pane), all(pane, 'Button'), all(pane, 'Svg')], [['1 failed · 1 working · $0.265 est. · 1 done'], [], []])
})

test('the status line: whether routing is on, how the agents stand and the estimate', () => {
  const say = (more: Partial<Board> = {}, look: Look = 'bars'): string => textOf(statusParts({ ...BOARD, ...more }, look))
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

test('an answer is drawn from its Markdown: bold, code, models and tables, with no marks left over', () => {
  const text = 'This session runs on **opus**.\nSo far: **3 calls**.\n\n| Agent | Ran on | Cost |\n| :- | :- | -: |\n| Explore | claude-haiku-5-5 x2, sonnet | $0.02 |\n\n- `off` turns it off'
  assert.deepEqual(said(terminalAnswer(kit(), text, 'bars', 80)), ['▁▃▅▇ Model Router', 'This session runs on ▅ Opus.', 'So far: 3 calls.', 'Agent', 'Ran on', 'Cost', 'Explore', '▁ Haiku 5.5 x2, ▃ Sonnet', '$0.02', '·', 'off turns it off'])
  assert.ok(said(terminalAnswer(kit(), text, 'plain', 80)).every(line => ASCII.test(line)))
  const boxes = (key: string): string[] => all(terminalAnswer(kit(), text, 'bars', 80), 'Box').filter(({ props }) => props[key]).map(box => said(box)[0]!)
  assert.deepEqual([boxes('justifyContent'), boxes('marginTop')], [['Cost', '$0.02'], ['Agent', '·']], 'numbers at the right, and a blank line where the text has one')
  const wide = `| A | B |\n| - | - |\n| ${'word '.repeat(30)}| b |`
  const columns = all(terminalAnswer(kit(), wide, 'bars', 40), 'Box').filter(({ props }) => props.width).slice(0, 2).map(({ props }) => props.width)
  assert.ok(columns[0] + columns[1] + 2 <= 40, columns.join())
})

test('a table with no room for its columns is a few lines for each row, and breaks no word', () => {
  const text = '| Agent | Calls routed | Ran on | Est. cost |\n| :- | -: | :- | -: |\n| general-purpose | 3 | claude-fable-5-2 x1, claude-opus-5-6 x2 | $0.26 |\n| Explore | 1 | claude-haiku-5-5 x1 | $0.002 |'
  assert.deepEqual(said(terminalAnswer(kit(), text, 'bars', 40)).slice(1), ['general-purpose', 'Calls routed', '3', 'Ran on', '▇ Fable 5.2 x1', '▅ Opus 5.6 x2', 'Est. cost', '$0.26',
    'Explore', 'Calls routed', '1', 'Ran on', '▁ Haiku 5.5 x1', 'Est. cost', '$0.002'])
  assert.deepEqual(said(terminalAnswer(kit(), text, 'spoken', 100)).slice(1), ['general-purpose', 'Calls routed', '3', 'Ran on', 'Fable 5.2 x1, Opus 5.6 x2', 'Est. cost', '$0.26',
    'Explore', 'Calls routed', '1', 'Ran on', 'Haiku 5.5 x1', 'Est. cost', '$0.002'], 'a screen reader says each value after its head')
  assert.ok(said(terminalAnswer(kit(), text.replace('claude-fable-5-2', 'my-gateway-model'), 'spoken', 100)).includes('my-gateway-model x1, Opus 5.6 x2'), 'a name nobody knows leaves the others theirs')
  // With a little more room the models of a cell go under each other, and the columns stay.
  assert.deepEqual(said(terminalAnswer(kit(), text, 'bars', 62)).slice(1), ['Agent', 'Calls routed', 'Ran on', 'Est. cost', 'general-purpose', '3', '▇ Fable 5.2 x1', '▅ Opus 5.6 x2', '$0.26', 'Explore', '1', '▁ Haiku 5.5 x1', '$0.002'])
  for (let columns = 40; columns <= 120; columns++) {
    for (const { props } of all(terminalAnswer(kit(), text, 'bars', columns), 'Box').filter(box => box.props.width)) {
      for (const word of said({ type: 'Box', props }).join(' ').split(' ')) assert.ok(word.length <= props.width, `${columns}: ${word}`)
    }
  }
})

test('an app draws an answer with its own Markdown, line for line, and JSON or an error stays as Claude Code draws it', async () => {
  const { $ } = engine({ routes: VIEW })
  const draw = (text: string, surface = 'desktop', isErrored = false) => drawAnswer($, { surface, props: { text, isErrored } } as any)
  assert.deepEqual(said(await draw('model-router: one\ntwo\n\n| a |\n| - |')), ['one  \ntwo\n\n| a |\n| - |'])
  assert.equal(said(await draw('model-router: one', 'terminal'))[0], '▁▃▅▇ Model Router')
  assert.deepEqual([await draw('model-router: {"a": 1}'), await draw('model-router: broke', 'terminal', true)], [undefined, undefined])
})

test('the session check shows the climb from this session\'s model to the recommended one, over its own question alone', async () => {
  const asking = { question: 'Which model?', now: 'haiku', best: 'opus' }
  assert.deepEqual(lines(climbLines(FAMILIES, asking, 'bars')), ['▇ Fable   ─────', '▅ Opus    ──▲──  recommended', '▃ Sonnet  ──│──', '▁ Haiku   ──●──  this session now'])
  assert.deepEqual(lines(climbLines(FAMILIES, { ...asking, now: 'fable' }, 'plain'))[1], 'O Opus    --v--  recommended')
  assert.deepEqual(lines(climbLines(FAMILIES, asking, 'app')), ['Haiku now · Opus recommended'])
  assert.deepEqual(climbLines(FAMILIES, { ...asking, now: 'opus' }, 'bars'), [])
  const { $ } = engine({ routes: VIEW })
  const ask = (question: string): any => ({ surface: 'terminal', props: { questions: [{ question }] } })
  assert.equal(said(await drawQuestion($, ask('Which model?'), asking, ROW)).at(-1), 'Agent(map the module)')
  assert.equal(await drawQuestion($, ask('Another?'), asking, ROW), ROW)
  assert.equal(await drawQuestion($, ask('Which model?'), undefined, ROW), ROW)
})

test('the session is shown with its model, its effort where one is known, and the limits', () => {
  assert.equal(textOf(sessionParts(shown({ view: { ...VIEW, session: { model: 'opus' } } }))), 'This session: ▅ Opus 5.5')
  assert.equal(textOf(sessionParts(shown({ view: { ...VIEW, cap: 'opus', floor: 'sonnet' } }))), 'This session: ▅ Opus 5.5, medium effort · limit ▅ Opus · minimum ▃ Sonnet')
})

test('agents are counted by state, those that may need the person first, and listed with those at work on top', () => {
  assert.deepEqual(counts(BOARD.agents).map(({ state, count }) => `${count} ${state}`), ['1 working', '1 failed', '1 done'])
  assert.deepEqual(inOrder([DONE, WORKING, FAILED]).map(({ id }) => id), ['a3', 'a2', 'a1'])
  assert.deepEqual([total([]), total([agent('x', { ms: 5 })]), total([DONE, agent('x', { ms: 5 })]), total([DONE, agent('x', { status: 'ended' })]), total([DONE, agent('x', { status: 'running' })])], ['', '', 'at least $0.004', 'at least $0.004', '$0.004'])
})

test('a sum is the same in the pane, on its rung and in the status line, whichever agent each of them adds first', () => {
  const agents = [0.0015, 0.03, 0.12, 0.12].map((usd, at) => agent(`c${at}`, { model: 'claude-opus-5-5', usd, ms: 1 }))
  const sums = [agents, inOrder(agents)].flatMap(some => [total(some), ...ladderOf(VIEW, some).rungs.filter(({ usd }) => usd).map(({ usd }) => money(usd))])
  assert.deepEqual(sums, Array(4).fill('$0.272'))
})

test('why a call runs where it does, in a few words that hold for how the router decided it', () => {
  type More = { options?: object; user?: object; project?: object; env?: Record<string, string>; settings?: object; marks?: Marks }
  /** The line under a call as the router decides it, up to the effort. The reason alone where nobody knows the model before the agent has run. */
  const line = (session: string, { options = {}, user, project, env = {}, settings = {}, marks = {} }: More, call: object = {}, file?: object): string => {
    const source = { files: { shipped, user, project }, options: { ...options }, env: new Map(Object.entries(env)), marks, now: NOW, settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...settings } }
    const { agent = 'mine', last = null, kind = 'subagent', pins = [], from, ...toolInput } = call as Record<string, any>
    const setup = new Setup(worldOf(source).from({ parent: from ?? session, nested: !!from, sessionModel: session }))
    const definition = kind === 'workflow' ? null : { source: agent === 'mine' ? 'user' : 'builtin', name: agent, model: null, ...file }
    const { decision } = routeCall(setup, { agent, toolInput, definition, kind, last, sessionEffort: 'medium', spawnerEffort: null, turnEffort: null, managed: new Set(), policyUnread: false, projectPins: new Set(pins), asked: [], unread: [] })
    assert.notEqual(decision.action, 'deny', decision.reason)
    const why = whyOf(decision)
    return textOf(callParts({ ...(decision.model ? { model: decision.model } : {}), ...(decision.was ? { was: decision.was } : {}), ...(why ? { why } : {}) }, 'app')) || `(${why})`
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
    [line(opus, { ...mine({ level: 'hardest' }), ...rests('opus') }), 'Sonnet · from Opus: resting after failed calls'],
    // Where the lists leave nothing to name, and where nobody knows what runs.
    [line('claude-haiku-5-5', { settings: { user: { modelOverrides: { 'claude-haiku-5-5': opus } } } }), 'Haiku · no other model is allowed here'],
    [line(fable, { env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-haiku-4-5' } }, { agent: 'Explore' }), "(Claude Code's own choice)"],
    [line('my-gateway', {}, { agent: 'Explore' }), "(its conversation's model isn't known)"],
    [line(opus, {}, {}, { unread: true }), "(its file can't be read here)"],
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
    const { setup, facts, decision } = routed(options)
    const { because, was, noStep, escalatedFrom } = decision
    const { reg, input: { options: { cap, floor, force, mode, subagentModel, workflowModel } } } = setup
    const why = whyOf(decision)
    const say = `${n}: ${why}; ${decision.reason}`
    assert.equal(because === null, decision.action === 'deny', say)
    if (!because) { assert.equal(why, undefined); continue }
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
    const isBelow = [ended, runsAs(reg, facts, decision.version ?? decision.model)].some(name => name && reg.stronger(floor, name))
    /** Without the limit the call is refused, ends elsewhere or is decided another way, or something else that holds it takes the limit's place. */
    const isHeldBy = (limit: string): boolean => {
      const free = routed({ ...options, [limit]: 'none' }).decision
      const first = ({ reason }: Decision): string => reason.split(';')[0]!
      return !free.because || (free.model ?? free.was) !== ended || first(free) !== first(decision) || ['closed', 'rests', 'moved', 'project', 'none', 'cap', 'floor', 'short', 'up', 'same'].includes(free.because.kind)
    }
    const holds: Record<typeof by, () => boolean> = {
      call: () => !!named && (!ended || ended === runsAs(reg, facts, named)),
      rule: () => !!rule || !!reg.data.unnamed,
      agent: () => !!file || facts.definition?.source === 'builtin',
      finder: () => call.agent === 'Explore' && !named,
      caller: () => ended === facts.parent || (kind === 'workflow' && ended === facts.session) || (call.agent === 'fork' && !ended),
      claude: () => !ended && !!facts.parent,
      variable: () => !!subagentModel && !named && !file,
      force: () => force,
      stage: () => kind === 'workflow' && !!workflowModel,
      cap: () => on === cap && !reg.stronger(runs(ended), cap) && isHeldBy('max_tier'),
      floor: () => on === floor && !isBelow && isHeldBy('min_tier'),
      short: () => on === floor && isBelow,
      closed: () => isShut && ended !== on,
      rests: () => health.down.includes(on) && ended !== on,
      moved: () => facts.runs.has(on) && ended !== on,
      ranked: () => !reg.trusted(on) && ended !== on,
      project: () => !!decision.held || (!!escalatedFrom && !!decision.bound),
      up: () => !!escalatedFrom && !noStep && !(reg.stronger(ran, ended) && reg.stronger(ran, runs(ended))),
      same: () => noStep && ended === ran,
      spared: () => rule?.route === false,
      off: () => mode !== 'auto',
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
    if (floor && ended && reg.stronger(floor, ended) && !force && !(kind === 'workflow' && workflowModel)) assert.ok(['short', 'spared', 'off', 'none', 'settings', 'unread'].includes(by), say)
  }
  console.log(`# ${JSON.stringify(Object.fromEntries([...seen].sort()))}`)
})

const desk = (calls: [string, string][] = []): Desk => ({ routes: new Map(), calls: new Map(calls), seen: new Map(), past: [], routing: () => true, asked: () => undefined, sent: {} })
const given = (more: Partial<Given> = {}): Given => ({ cap: null, floor: null, session: { model: null, effort: null }, rungs: [], ...more })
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
  assert.match(mapOf(ladderOf(VIEW, board.agents, board.past), 420).alt, /Opus: 15 done, 5 earlier/)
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
  const say = (on: Desk, list = listed, prior?: Board): string => textOf(statusParts(boardOf(list, on, undefined, prior, NOW), 'bars'))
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
    assert.equal(on.seen.get('t0')!.started, NOW + (on === mine ? 4000 : 9000), 'with the 5 s it had, which a reload forgets')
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
  assert.deepEqual([agents.length, agents[0]!.id, agents.every(one => one.ms === 5000), total(agents, past)], [30, 't6', true, '$7.20'], 'the newest keep their rows')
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

test('an agent in the pane keeps the reason for its model, however many calls came after its own', async () => {
  const { $, state } = engine()
  const mine = desk()
  start(mine, 'long', 't0')
  for (let at = 0; at < 60; at++) mine.routes.set(`t${at}`, { model: 'sonnet', why: 'Claude picked it' })
  await publish($, mine, given())
  const { routes } = state.routes as Routes
  assert.deepEqual([Object.keys(routes).length, !!routes.t0, !!routes.t1, !!routes.t59], [51, true, false, true])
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

test('a workflow\'s agent, which Claude Code never lists, is at work until its own run ends, also where that was stopped', async () => {
  const s = await play({ isInteractive: true })
  const drawn = async (): Promise<string[]> => {
    await s.rest()
    return ((await s.state.get('model-router.board')) as any).agents.map((one: Agent) => one.status)
  }
  const during: string[][] = []
  for (const reason of ['answer', 'aborted']) await s.agent({ prompt: reason, subagent_type: 'workflow-subagent' }, { workflow: true, reason, work: async () => { during.push(await drawn()) } })
  assert.deepEqual([...during, await drawn()], [['running'], ['completed', 'running'], ['completed', 'killed']])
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
    await s.fire('session.end', { reason: 'clear' })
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
    s.load()
    await s.fire('session.start', { cwd: '/', surface: 'terminal', isInteractive: true })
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
  const turn = (event: string, agentId: string, turnId: string) => s.fire(event, { agentId, turnId, text: '<task-notification>', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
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

test('a new session opens the pane unless the person closed it, by its button, by hand or by the command', async () => {
  for (const [by, close] of Object.entries({ hand: $ => keepClosed($, true), button: shut, command: $ => toggle($, desk()) } as Record<string, ($: any) => Promise<unknown>>)) {
    const { $, did, store } = engine()
    await openAtStart($, desk())
    await close($)
    await openAtStart($, desk())
    assert.deepEqual([did.opened, store], [1, { 'view-closed': true }])
    assert.equal(await toggle($, desk()), by === 'hand' ? 'The view is closed, and new sessions start without it. `/model-router view` opens it again.' : 'The view is open. `/model-router view` closes it.')
  }
})

test('the view command says when the pane waits for room, when it can\'t open, and when the choice was not kept', async () => {
  const waits = engine({}, { panes: [{ id: PANE, isPlaced: false }] })
  waits.$.ui.open = async () => ({ isPlaced: false, reason: 'the terminal is under 144 columns' })
  assert.equal(await toggle(waits.$, desk()), 'The view is open and waits for room to draw: the terminal is under 144 columns')
  waits.$.ui.open = async () => ({ isPlaced: false, reason: 'no-surface: no surface is attached ($.session.surfaces() is empty)' })
  assert.equal(await toggle(waits.$, desk()), 'There is nothing here to draw the view in, as in a `claude -p` run. It shows in a terminal or an app.')
  const { $, did } = engine({ board: BOARD }, { panes: [{ id: PANE, isPlaced: true }] })
  $.store.set = async () => { throw new Error('store busy') }
  assert.equal(await toggle($, desk()), "The view is closed. New sessions still open it, since Claude Code couldn't save that.")
  $.ui.open = async () => { throw new Error('no panes here') }
  assert.equal(await toggle($, desk()), "The view can't open here.")
  $.agent.list = async () => { throw new Error('no list') }
  assert.equal(await snapshot($, desk()), undefined)
  assert.deepEqual(did.sets, [], 'the last board stays up')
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
    plain({ TERM: 'dumb' }), plain({}, 'windows'), plain({ WT_SESSION: '1' }, 'windows')]), [false, false, true, true, true, true, true, false])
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
  assert.deepEqual(agents.map(one => [one.name, one.model, one.effort]), [['first line second [2J line', undefined, undefined], ['fix redlif theparser', undefined, undefined], ['tab here', undefined, undefined]])
  assert.deepEqual([tidy('x'.repeat(120)), tidy('x'.repeat(121)), tidy('a \u{1F680}'.repeat(60), 6)], ['x'.repeat(120), `${'x'.repeat(119)}…`, 'a \u{1F680}a…'])
  const view = { ...VIEW, routes: { t1: { ...VIEW.routes.t1!, reason: tidy('so '.repeat(200), 400) } } }
  assert.match(moreOf(DONE, shown({ view })).join(), /^So so .*so…$/)
})
