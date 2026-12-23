// What a person sees of the routing, and the data it is drawn from. hooks/view.test.ts draws the same on each surface with Claude Code's
// own elements.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import type { Desk, Given } from '../../plugins/model-router/hooks/mod/board.ts'
import type { Shown } from '../../plugins/model-router/hooks/view/facts.ts'
import type { Agent, Board, Routes } from '../../plugins/model-router/hooks/view/ladder.ts'
import type { Look, Part } from '../../plugins/model-router/hooks/view/marks.ts'

const { again, began, boardOf, closedByHand, forget, noted, openAtStart, PANE, publish, shut, snapshot, toggle, unfold, woke } = await import('../../plugins/model-router/hooks/mod/board.ts')
const { terminalAnswer } = await import('../../plugins/model-router/hooks/view/answers.ts')
const { appPane } = await import('../../plugins/model-router/hooks/view/app.ts')
const { drawAnswer, drawCall, drawPane, drawQuestion, drawStatus, labelled } = await import('../../plugins/model-router/hooks/view/draw.ts')
const { climbLines, counts, handOff, inOrder, moreOf, notices, sessionParts, statusParts, total } = await import('../../plugins/model-router/hooks/view/facts.ts')
const { ladderLines, ladderOf } = await import('../../plugins/model-router/hooks/view/ladder.ts')
const { chip, familyOf, lasted, modelName, money, sign, stateMark, textOf, tidy } = await import('../../plugins/model-router/hooks/view/marks.ts')
const { default: Moving } = await import('../../plugins/model-router/hooks/view/motion.ts')
const { callParts } = await import('../../plugins/model-router/hooks/view/parts.ts')
const { mapOf, modelIcon, stateIcon } = await import('../../plugins/model-router/hooks/view/svg.ts')
const { terminalPane } = await import('../../plugins/model-router/hooks/view/terminal.ts')
const { whyOf } = await import('../../plugins/model-router/hooks/view/why.ts')

const NOW = 1_800_000_000_000
const ASCII = /^[\x20-\x7e]*$/
const FAMILIES = ['haiku', 'sonnet', 'opus', 'fable']
const RUNGS = [{ name: 'haiku', work: 'finding and reading' }, { name: 'sonnet', work: 'everyday work' }, { name: 'opus', work: 'work that needs judgment' }, { name: 'fable', work: 'when the others fall short' }]
const VIEW: Routes = {
  session: { model: 'opus', effort: 'medium' }, rungs: RUNGS,
  routes: {
    t1: { model: 'haiku', effort: 'medium', why: 'finding and reading', reason: 'no model is named, and this agent only reads: lookup.' },
    t2: { model: 'sonnet', was: 'opus', effort: 'medium', why: 'everyday work' },
    t3: { model: 'opus', was: 'sonnet', effort: 'high', why: 'a second try, one step up' },
  },
}
const agent = (id: string, more: Partial<Agent> = {}): Agent => ({ id, name: `task ${id}`, status: 'completed', ...more })
const DONE = agent('a1', { name: 'map the module', call: 't1', model: 'claude-haiku-5-5', usd: 0.004, ms: 21_000 })
const FAILED = agent('a2', { name: 'fix the flaky test', call: 't2', model: 'claude-sonnet-5-5', status: 'failed', usd: 0.061, ms: 97_000 })
const WORKING = agent('a3', { name: 'fix it again', call: 't3', model: 'claude-opus-5-5', status: 'running', usd: 0.2, started: NOW - 151_000, doing: 'Reading the fixtures', type: 'general-purpose', tokens: 21_900 })
const LIMIT = { strict: true, moved: 46_200, bar: 100_000, lifted: false }
const BOARD: Board = { model: 'claude-opus-5-5', routing: true, delegation: LIMIT, now: NOW, agents: [DONE, FAILED, WORKING] }
const none = async (): Promise<void> => {}
const shown = (more: Partial<Shown> = {}): Shown => ({ view: VIEW, board: BOARD, look: 'bars', acts: { route: none, retry: none, close: none, unfold: none }, ...more })
const lines = (parts: readonly (readonly Part[])[]): string[] => parts.map(textOf)

// What a surface builds from the constructors: the tree as plain objects.
type Node = { type: string; props: Record<string, any> }
const kit = (): any => Object.fromEntries(['Box', 'Text', 'Button', 'Svg', 'Client', 'Markdown'].map(type => [type, (props: object): Node => ({ type, props: props as Record<string, any> })]))
const below = (node: any): any[] => (Array.isArray(node) ? node : node?.props ? [node.props.children].flat() : []).filter(Boolean)
const all = (node: any, type: string): Node[] => [...(node?.type === type ? [node] : []), ...below(node).flatMap(one => all(one, type))]
/** Every line of text, and the words of every button and picture, top to bottom. */
function said(node: any): string[] {
  if (typeof node === 'string') return [node]
  if (node?.type === 'Text') return [below(node).flatMap(said).join('')]
  if (node?.type === 'Client') return lines(ladderLines(node.props.props.ladder, node.props.props.width, node.props.props.look))
  if (node?.type === 'Markdown') return [node.props.text]
  return [...(node?.props?.label ? [`[${node.props.label}]`] : []), ...(node?.props?.alt ? [`(${node.props.alt})`] : []), ...below(node).flatMap(said)]
}
const inTerminal = (more: Partial<Shown> = {}, columns = 100, rows = 40): string[] => said(terminalPane(kit(), shown(more), columns, rows))
const inApp = (more: Partial<Shown> = {}, surface: 'desktop' | 'vscode' | 'mobile' = 'desktop'): string[] => said(appPane(kit(), shown({ look: 'app', ...more }), surface, 52))

test('each family has its own mark and color, and its name beside them', () => {
  assert.deepEqual(FAMILIES.map(model => textOf(chip(model, 'bars'))), ['▁ Haiku', '▃ Sonnet', '▅ Opus', '▇ Fable'])
  assert.deepEqual(FAMILIES.map(model => textOf(chip(model, 'plain'))), ['. Haiku', 'o Sonnet', 'O Opus', '@ Fable'])
  assert.equal(new Set(FAMILIES.map(model => chip(model, 'bars')[0]!.color)).size, 4)
  assert.equal(textOf(sign('bars')), '▁▃▅▇')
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
  const moved = { model: 'sonnet', was: 'opus', effort: 'medium', why: 'everyday work' }
  assert.equal(textOf(callParts(moved, 'bars')), '▃ Sonnet · from Opus: everyday work · medium effort')
  assert.equal(textOf(callParts(moved, 'plain')), 'o Sonnet - from Opus: everyday work - medium effort')
  const ran = { ...moved, ran: 'claude-sonnet-5-5', ms: 97_000, usd: 0.0612 }
  assert.equal(textOf(callParts(ran, 'bars')), '▃ Sonnet 5.5 · from Opus: everyday work · medium effort · 1m 37s · $0.061 est.')
  assert.equal(textOf(callParts({ ...ran, unpriced: true }, 'bars')).split(' · ').at(-1), 'no price')
  assert.equal(textOf(callParts({ ...ran, usd: undefined }, 'bars')).split(' · ').at(-1), '1m 37s', 'a cost not known is not made up')
  assert.equal(textOf(callParts({ model: 'claude-sonnet-5-5', was: 'sonnet' }, 'bars')), '▃ Sonnet 5.5', 'another version of the family is no move')
  assert.deepEqual([callParts(undefined, 'bars'), callParts({ effort: 'high' }, 'bars')], [[], []])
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
const settled = (): Promise<void> => new Promise(resolve => setTimeout(resolve, 5))
const ROW: any = { type: 'Text', props: { children: 'Agent(map the module)' } }

test('the line stands under its call on every surface, and a call with no route is left as it was', async () => {
  const { $ } = engine({ routes: VIEW })
  const use = (id: string, surface: string): any => ({ surface, props: { tool_use_id: id } })
  for (const surface of ['terminal', 'desktop', 'vscode', 'mobile']) {
    const drawn: any = await drawCall($, use('t2', surface), ROW)
    assert.equal(said(drawn).at(-1), `${surface === 'terminal' ? '▃ ' : ''}Sonnet · from Opus: everyday work · medium effort`)
    assert.equal(all(drawn, 'Svg').length, surface === 'desktop' || surface === 'vscode' ? 1 : 0)
    assert.deepEqual([drawn.props.borderStyle, drawn.props.backgroundColor], [undefined, undefined], 'a phone draws one quiet line')
    assert.equal(await drawCall($, use('t9', surface), ROW), ROW)
  }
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
    ['▇ Fable   when the others fall short', '▅ Opus    work that needs judgment', '▃ Sonnet  everyday work', '▁ Haiku   finding and reading'])
  const capped = { ...VIEW, rungs: [...RUNGS.slice(0, 3), { name: 'fable', out: 'above your limit' }] }
  assert.match(lines(ladderLines(ladderOf(capped, BOARD.agents), 60, 'bars'))[0]!, /^▇ Fable   above your limit/)
})

test('a ladder keeps to its width, whatever stands on it', () => {
  const many = Array.from({ length: 40 }, (_, at) => agent(`m${at}`, { model: FAMILIES[at % 4]!, call: at % 3 ? 't2' : 't3', usd: 1, ms: 1 }))
  for (const width of [20, 36, 44, 60, 120]) for (const agents of [[], BOARD.agents, many]) for (const look of ['bars', 'plain'] as const) {
    for (const line of lines(ladderLines(ladderOf(VIEW, agents), width, look, 3))) assert.ok(line.length <= width, `${width}: ${line}`)
  }
})

test('an agent on a model that is on no rung stands on one of its own, and its cost at another model\'s rates is not counted', () => {
  const odd = [agent('n1', { model: 'claude-nova-7-1', usd: 5, unpriced: true, ms: 1 }), DONE]
  const { rungs, beads } = ladderOf(VIEW, odd)
  assert.deepEqual([rungs.at(-1)!.name, rungs.at(-1)!.count, rungs.at(-1)!.usd, beads[0]!.at], ['other', 1, 0, 4])
  assert.equal(total(odd), 'at least $0.004')
  assert.equal(ladderOf({ ...VIEW, rungs: [...RUNGS, { name: 'nova' }] }, odd).rungs[0]!.count, 1)
  assert.ok(inApp({ board: { ...BOARD, agents: odd } }).includes('no price'))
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
  assert.equal(map(BOARD.agents).alt, 'Where the agents ran. Fable: no agent. Opus: 1 working. Sonnet: 1 failed. Haiku: 1 done.')
  assert.match(map(BOARD.agents).source, /prefers-reduced-motion:reduce/)
  assert.doesNotMatch(map([DONE, FAILED]).source, /animation/)
  assert.equal(map([DONE, { ...WORKING, usd: 9 }]).source, map([DONE, WORKING]).source)
  assert.match(map([DONE, FAILED]).source, /\$0\.061/)
  const odd = map([agent('x', { model: 'a"b<c' })], { ...VIEW, rungs: [{ name: 'a"b<c' }] })
  assert.doesNotMatch(odd.source, /a"b|b<c/)
  assert.ok(mapOf(ladderOf(VIEW, Array.from({ length: 30 }, (_, at) => agent(`${at}`, { call: 't2', model: 'sonnet' }))), 640).source.length < 131_072)
})

test('the pane in a terminal: the count, the ladder, each agent with what it runs on and why, the hand-off limit and the buttons', () => {
  const drawn = inTerminal()
  assert.deepEqual(drawn.slice(0, 3), ['▁▃▅▇ Model Router', 'routing on', 'This session: ▅ Opus 5.5, medium effort'])
  for (const line of ['1 working · 1 failed · 1 done', '$0.265 est.', '● fix it again', '▅ Opus 5.5 · from Sonnet: a second try, one step up · high effort', '✗ fix the flaky test',
    'failed   1m 37s    $0.061', "Claude's own work  ━━━━━━━─────────  46% of the hand-off limit", "Costs are Claude Code's own estimates.", '[turn routing off]', '[close]']) assert.ok(drawn.includes(line), `${line}\n\n${drawn.join('\n')}`)
  assert.ok(drawn.indexOf('● fix it again') < drawn.indexOf('✗ fix the flaky test'), 'those at work come first')
  assert.deepEqual(all(terminalPane(kit(), shown({ board: { ...BOARD, now: undefined } })), 'Client'), [], 'nothing moves once all have rested')
})

test('the pane in an app: the same facts, with the map as a picture and a card for each agent', () => {
  for (const surface of ['desktop', 'vscode', 'mobile'] as const) {
    const drawn = inApp({}, surface)
    for (const line of ['1 working · 1 failed · 1 done', '$0.265', 'This session: Opus 5.5, medium effort', '[Turn routing off]', 'fix it again', '2m 31s', 'failed',
      'Opus 5.5 · from Sonnet: a second try, one step up · high\u00a0effort', '46% of the hand-off limit', "Costs are Claude Code's own estimates."]) assert.ok(drawn.includes(line), `${surface}: ${line}\n\n${drawn.join('\n')}`)
    assert.equal(drawn.filter(line => line.startsWith('(Where the agents ran.')).length, 1)
    assert.equal(drawn.includes('[Show details]'), surface !== 'desktop', 'the desktop app presses the card itself')
  }
  assert.equal(all(appPane(kit(), shown({ look: 'app' }), 'desktop'), 'Button').filter(({ props }) => props.key.startsWith('agent-')).length, 3)
})

test('an agent unfolds to what it is doing, the full reason and its size', () => {
  assert.deepEqual(moreOf(WORKING, shown()), ['Now: Reading the fixtures', 'general-purpose, 21.9k tokens in use'])
  assert.deepEqual(moreOf(DONE, shown()), ['No model is named, and this agent only reads: lookup.'])
  const has = (unfolded: string, drawn: (more: Partial<Shown>) => string[]): boolean[] => ['Now: Reading the fixtures', 'No model is named, and this agent only reads: lookup.'].map(line => drawn({ unfolded }).includes(line))
  assert.deepEqual([has('a3', inTerminal), has('a1', inApp), has('all', inApp), has('zz', inTerminal)], [[true, false], [false, true], [true, true], [false, false]])
})

test('a pane with no agent yet says what will happen, and makes no number up', () => {
  for (const drawn of [inTerminal({ board: { agents: [] } }), inTerminal({ view: undefined, board: undefined }), inTerminal({ view: undefined, board: undefined }, 40, 6), inApp({ board: { agents: [] } }), inApp({ view: undefined, board: undefined })]) {
    assert.ok(drawn.includes('No agent has started yet. When Claude starts one, it runs on the model that fits its work.'), drawn.join('\n'))
    assert.doesNotMatch(drawn.join('\n'), /\$|%|undefined|null|NaN/)
  }
})

test('with routing off the pane says so and offers to turn it on', () => {
  const off = { board: { ...BOARD, routing: false, delegation: undefined } }
  const said = 'Routing is off: each agent runs on the model Claude or the agent itself picks.'
  assert.ok(inTerminal(off).includes('routing off') && inTerminal(off).includes('[turn routing on]') && inTerminal(off).includes(said))
  assert.ok(inApp(off).includes('[Turn routing on]') && inApp(off).includes(said))
  for (const drawn of [inTerminal(off), inApp(off)]) assert.ok(drawn.indexOf(said) < drawn.findIndex(line => line.endsWith('fix it again')), 'over the agents, where it is seen')
})

test('a model that rests after failed calls is named, with a button that tries it again', async () => {
  let tried = 0
  const view = { ...VIEW, rungs: [...RUNGS.slice(0, 2), { name: 'opus', out: 'resting after failed calls', retry: true as const }, RUNGS[3]!] }
  assert.deepEqual(notices(shown({ view })), ['Opus rests after failed calls, so other models take the work.'])
  const acts = { ...shown().acts, retry: async () => { tried++ } }
  for (const tree of [terminalPane(kit(), shown({ view, acts })), appPane(kit(), shown({ view, acts, look: 'app' }), 'desktop')]) await all(tree, 'Button').find(({ props }) => props.key === 'retry')!.props.onPress()
  assert.equal(tried, 2)
  assert.ok(inTerminal({ view }).includes('[retry Opus]') && inApp({ view }).includes('[Retry Opus]'))
})

test('a pane of 6 rows is the count and one line for each agent, and a narrow one drops what is done before what needs the person', () => {
  const short = inTerminal({}, 100, 6)
  assert.equal(short[0], '▁▃▅▇ 1 working · 1 failed · 1 done · $0.265 est.')
  assert.ok(!short.some(line => line.startsWith('[')), 'no buttons')
  assert.ok(short.includes('✗ fix the flaky test'))
  assert.equal(inTerminal({}, 40, 6)[0], '▁▃▅▇ 1 working · 1 failed')
  assert.ok(inTerminal({}, 40, 12).includes('[turn routing off]'))
  assert.ok(inTerminal({ board: { ...BOARD, delegation: { ...LIMIT, moved: 82_000 } } }, 40, 6).some(line => /^Hand-off limit .*82%$/.test(line)), 'near the limit it is shown even there')
})

test('where only ASCII is sure to draw, every line is ASCII', () => {
  const near = { ...BOARD, delegation: { ...LIMIT, moved: 90_000 } }
  for (const [columns, rows] of [[100, 40], [40, 40], [40, 6]] as const) for (const board of [BOARD, near, { ...BOARD, agents: [] }]) {
    for (const line of inTerminal({ look: 'plain', board }, columns, rows)) assert.match(line, ASCII)
  }
  assert.match(textOf(statusParts(BOARD, 'plain')), ASCII)
})

test('the hand-off limit: a share of the way, a warning near it, and words where no share is left', () => {
  const at = (more: object) => handOff({ ...BOARD, delegation: { ...LIMIT, ...more } })
  assert.deepEqual([at({}), at({ moved: 74_999 }), at({ moved: 75_000 })], [{ percent: 46, isNear: false }, { percent: 74, isNear: false }, { percent: 75, isNear: true }])
  assert.deepEqual(at({ moved: 100_001 }), { said: 'Claude has to hand work to an agent before it goes on.', isNear: true })
  assert.deepEqual(at({ lifted: true }), { said: 'The hand-off limit is paused until an agent starts.', isNear: false })
  assert.deepEqual([at({ strict: false }), at({ bar: undefined }), handOff(undefined)], [undefined, undefined, undefined])
})

test('the status line: whether routing is on, how the agents stand, the estimate, and the limit once it is near', () => {
  const say = (more: Partial<Board> = {}): string => textOf(statusParts({ ...BOARD, ...more }, 'bars'))
  assert.equal(say(), 'routing on · 1 working · 1 failed · 1 done · $0.265 est.')
  assert.equal(say({ agents: [] }), 'routing on')
  assert.equal(say({ agents: [], routing: false, delegation: undefined }), 'routing off')
  assert.match(say({ delegation: { ...LIMIT, moved: 82_000 } }), / · 82% of the hand-off limit$/)
  assert.match(say({ delegation: { ...LIMIT, moved: 200_000 } }), / · hand-off due$/)
})

test('the status line stands under the person\'s own, and gives way where there is no row for it', async () => {
  const { $ } = engine({ routes: VIEW, board: BOARD })
  const draw = async (text: string | undefined, maxRows: number) => said(await drawStatus($, { surface: 'terminal', props: { text, maxRows } } as any, { type: 'Text', props: { children: 'mine' } } as any))
  const own = '▁▃▅▇ routing on · 1 working · 1 failed · 1 done · $0.265 est.'
  assert.deepEqual([await draw(undefined, 2), await draw('mine', 2), await draw('mine', 1)], [[own], ['mine', own], ['mine']])
  assert.deepEqual(said(await drawStatus(engine().$, { surface: 'terminal', props: { maxRows: 2 } } as any, ROW)), ['Agent(map the module)'])
})

test('Claude Code\'s own list of agents names the model each runs on', async () => {
  const { $ } = engine({ routes: VIEW })
  const label = (model: unknown, surface = 'terminal') => labelled($, { surface, props: { model, label: 'fix it' } } as any)
  assert.deepEqual([await label('claude-sonnet-5-5'), await label('claude-sonnet-5-5', 'desktop'), await label('odd\u001b[2J'), await label(undefined)], ['▃ Sonnet 5.5 · fix it', 'Sonnet 5.5 · fix it', 'fix it', 'fix it'])
})

test('an answer is drawn from its Markdown: bold, code, models and tables, with no marks left over', () => {
  const text = 'This session runs on **opus**.\nSo far: **3 calls**.\n\n| Agent | Ran on | Cost |\n| :- | :- | -: |\n| Explore | claude-haiku-5-5 x2, sonnet | $0.02 |\n\n- `off` turns it off'
  assert.deepEqual(said(terminalAnswer(kit(), text, 'bars', 80)), ['▁▃▅▇ Model Router', 'This session runs on ▅ Opus.', 'So far: 3 calls.', 'Agent', 'Ran on', 'Cost', 'Explore', '▁ Haiku 5.5 x2, ▃ Sonnet', '$0.02', '·', 'off turns it off'])
  assert.ok(said(terminalAnswer(kit(), text, 'plain', 80)).every(line => ASCII.test(line)))
  const wide = `| A | B |\n| - | - |\n| ${'word '.repeat(30)}| b |`
  const columns = all(terminalAnswer(kit(), wide, 'bars', 40), 'Box').filter(({ props }) => props.width).slice(0, 2).map(({ props }) => props.width)
  assert.ok(columns[0] + columns[1] + 2 <= 40, columns.join())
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

test('a model switched since the last request is shown without the old model\'s effort', () => {
  const says = (model: string, session?: { model: string; effort: string }): string => textOf(sessionParts(shown({ view: { ...VIEW, session }, board: { ...BOARD, model } })))
  assert.equal(says('claude-fable-5-2', { model: 'opus', effort: 'medium' }), 'This session: ▇ Fable 5.2')
  assert.equal(says('claude-opus-5-5', { model: 'opus', effort: 'medium' }), 'This session: ▅ Opus 5.5, medium effort')
  assert.equal(textOf(sessionParts(shown({ view: { ...VIEW, cap: 'opus', floor: 'sonnet' } }))), 'This session: ▅ Opus 5.5, medium effort · limit ▅ Opus · minimum ▃ Sonnet')
})

test('agents are counted by state, those that may need the person first, and listed with those at work on top', () => {
  assert.deepEqual(counts(BOARD.agents).map(({ state, count }) => `${count} ${state}`), ['1 working', '1 failed', '1 done'])
  assert.deepEqual(inOrder(BOARD.agents).map(({ id }) => id), ['a3', 'a2', 'a1'])
  assert.deepEqual([total([]), total([agent('x', { ms: 5 })]), total([DONE, agent('x', { ms: 5 })]), total([DONE, agent('x', { status: 'running' })])], ['', '', 'at least $0.004', '$0.004'])
})

test('why a call runs where it does, in a few words', () => {
  const reg = { stronger: (a: string, b: string) => FAMILIES.indexOf(a) > FAMILIES.indexOf(b) }
  const why = (decision: object, options: { cap?: string; floor?: string } = {}, marks: object = {}) => whyOf({ reg, input: { options } } as any, decision as any, marks as any, NOW)
  assert.equal(why({ was: 'opus', model: 'sonnet', level: 'standard', source: 'router' }), 'everyday work')
  assert.equal(why({ was: 'fable', model: 'opus', source: 'caller' }, { cap: 'opus' }), 'your limit is Opus')
  assert.equal(why({ was: 'haiku', model: 'sonnet', source: 'caller' }, { floor: 'sonnet' }), 'your minimum is Sonnet')
  assert.equal(why({ was: 'opus', model: 'sonnet', source: 'caller' }, {}, { opus: { until: NOW + 1, fails: 2, why: 'x' } }), 'Opus is resting after failed calls')
  assert.equal(why({ was: 'fable', model: 'opus', source: 'caller' }), 'no stronger than this session')
  assert.equal(why({ was: 'sonnet', model: 'opus', source: 'caller', escalatedFrom: {} }), 'a second try, one step up')
  assert.deepEqual(['caller', 'rule', 'pin'].map(source => why({ model: 'opus', source })), ['Claude picked it', 'a rule picks it', "the agent's own model"])
  assert.equal(why({ model: 'opus' }), undefined)
})

const desk = (calls: [string, string][] = []): Desk => ({ routes: new Map(), calls: new Map(calls), seen: new Map(), gauge: () => undefined, routing: () => true, sent: {} })
const given = (more: Partial<Given> = {}): Given => ({ cap: null, floor: null, session: { model: null, effort: null }, rungs: [], ...more })
const LISTED = (id: string, more: object = {}): any => ({ id, type: 'general-purpose', status: 'running', description: `task ${id}`, startTime: 1, model: 'claude-sonnet-5-5', ...more })
const start = (mine: Desk, id: string, call?: string, name = `task ${id}`): void => began(mine, id, call, { name, type: 'general-purpose', now: NOW })

test('the board joins each agent to its call and carries what Claude Code keeps for it', () => {
  const mine = { ...desk([['b', 't2']]), gauge: () => LIMIT, routing: () => false }
  const board = boardOf([LISTED('b', { startTime: 2, cost: { usd: 0.5 }, label: 'Reading', tokenCount: 70, lastRequest: { model: 'claude-haiku-4-5', effort: 'low' } }),
    LISTED('a', { status: 'failed', cost: { usd: 1, hasUnknownPrice: true }, effort: 'high' })], mine, 'claude-opus-5-5', { agents: [agent('a', { call: 't1' })] }, NOW)
  assert.deepEqual(board, { model: 'claude-opus-5-5', routing: false, now: NOW, agents: [
    { id: 'a', name: 'task a', status: 'failed', call: 't1', started: 1, type: 'general-purpose', model: 'claude-sonnet-5-5', effort: 'high', usd: 1, unpriced: true },
    { id: 'b', name: 'task b', status: 'running', call: 't2', started: 2, type: 'general-purpose', doing: 'Reading', model: 'claude-haiku-4-5', effort: 'low', usd: 0.5, tokens: 70 }] })
})

test('with routing off or no agent able to start, the board carries no hand-off count', () => {
  const at = (more: object) => boardOf([], { ...desk(), gauge: () => LIMIT, ...more }, undefined, undefined, NOW).delegation
  assert.deepEqual([at({}), at({ routing: () => false }), at({ agentless: true })], [LIMIT, undefined, undefined])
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
  woke(mine, 'a', NOW + 60_000)
  assert.deepEqual(boardOf([LISTED('a')], mine, undefined, undefined, NOW + 61_000).agents.map(one => [one.status, one.ms, one.started]), [['running', undefined, NOW + 60_000]])
})

test('a cost Claude Code no longer has when the run ends is not taken from a figure read on the way', () => {
  const mine = desk()
  start(mine, 'a')
  boardOf([LISTED('a', { cost: { usd: 0.01 } })], mine, undefined, undefined, NOW)
  noted(mine, 'a', { status: 'completed', now: NOW + 1 })
  assert.equal(mine.seen.get('a')!.usd, undefined)
})

test('an agent Claude Code no longer lists stays as it was last seen, also where the mod loads again', () => {
  const mine = desk()
  for (const id of ['a', 'b']) start(mine, id)
  noted(mine, 'a', { status: 'completed', now: NOW })
  const last = boardOf([], mine, undefined, undefined, NOW)
  assert.deepEqual(last.agents.map(one => one.status), ['completed', 'ended'])
  assert.deepEqual(boardOf([], desk(), undefined, last, NOW).agents, last.agents)
  const loaded = desk()
  start(loaded, 'new', 't9')
  assert.deepEqual(boardOf([LISTED('new', { startTime: 9 })], loaded, undefined, last, NOW).agents.map(one => one.id), ['a', 'b', 'new'])
})

test('after a clear, an agent of the old conversation is left out unless it still runs', () => {
  const mine = desk()
  const list = (...rows: [string, string][]) => boardOf(rows.map(([id, status]) => LISTED(id, { status })), mine, undefined, { agents: [agent('a')] }, NOW).agents.map(one => one.id)
  for (const id of ['a', 'b']) start(mine, id)
  forget(mine)
  assert.deepEqual(list(['a', 'completed'], ['b', 'running']), ['b'])
  start(mine, 'c')
  assert.deepEqual(list(['a', 'completed'], ['b', 'completed'], ['c', 'completed']), ['b', 'c'])
})

test('the lists kept are bounded, the newest kept', () => {
  const mine = desk()
  for (let round = 0; round < 6; round++) {
    for (let at = 0; at < 40; at++) start(mine, `r${round}-${at}`)
    assert.deepEqual([mine.seen.size, mine.seen.has(`r${round}-39`), mine.seen.has(`r${round}-0`)], [30, true, false])
    forget(mine)
  }
  assert.deepEqual([mine.old!.size, mine.old!.has('r5-39'), mine.old!.has('r0-39')], [100, true, false])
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

test('a mod that loads again keeps why each call went where it did', async () => {
  const { $, state } = engine({ routes: { rungs: [], routes: { t1: { model: 'sonnet', why: 'everyday work' } } } })
  await publish($, desk(), given())
  assert.deepEqual((state.routes as Routes).routes, { t1: { model: 'sonnet', why: 'everyday work' } })
  const cleared = desk()
  forget(cleared)
  await publish($, cleared, given())
  assert.deepEqual((state.routes as Routes).routes, {})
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
  const rested = engine({ routes: VIEW, board: { ...BOARD, now: undefined } })
  await drawPane(rested.$, { surface: 'desktop', props: {} } as any, shown().acts, () => again(rested.$, mine))
  assert.equal(rested.did.timers.length, 0)
})

test('a new session opens the pane unless the person closed it, by its button, by hand or by the command', async () => {
  for (const close of [closedByHand, shut, toggle]) {
    const { $, did, store } = engine()
    await openAtStart($, desk())
    await close($, desk())
    await openAtStart($, desk())
    assert.deepEqual([did.opened, store], [1, { 'view-closed': true }])
    assert.equal(await toggle($, desk()), close === closedByHand ? 'The view is closed, and new sessions start without it. `/model-router view` opens it again.' : 'The view is open. `/model-router view` closes it.')
  }
})

test('the view command says when the pane waits for room, when it can\'t open, and when the choice was not kept', async () => {
  const waits = engine({}, { panes: [{ id: PANE, isPlaced: false }] })
  waits.$.ui.open = async () => ({ isPlaced: false, reason: 'the terminal is under 144 columns' })
  assert.equal(await toggle(waits.$, desk()), 'The view is open and waits for room to draw: the terminal is under 144 columns')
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
  assert.equal(tidy('x'.repeat(500)).length, 120)
})
