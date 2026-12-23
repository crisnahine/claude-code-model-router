import { test } from 'node:test'
import assert from 'node:assert/strict'
import { LEAST, PANE, PRICES, TIERED, began, boardOf, chip, closedByHand, drawPane, drawRow, familyOf, forget, modelName, money, noted, openAtStart, paneLines,
  publish, rowParts, saved, snapshot, toggle } from '../../plugins/model-router/hooks/mod/view.ts'
import type { Desk, Given, Line, Part } from '../../plugins/model-router/hooks/mod/view.ts'

const text = (parts: readonly Part[]): string => parts.map(part => part.text).join('')
const flat = (lines: readonly Line[]): string[] => lines.map(line => Array.isArray(line) ? text(line) : `[${line.value}/${line.max}] ${line.text}`)
const SONNET = { input: 1_000_000, output: 100_000, cache_read: 0, cache_write: 0, model: 'claude-sonnet-5-5' }
const agent = (id: string, more: object = {}) => ({ id, name: `task ${id}`, status: 'completed', ...more })

// What a surface builds from the constructors: the tree as plain objects, and every string in it top to bottom.
function kit() {
  const make = (type: string) => (props: Record<string, unknown>) => ({ type, props })
  return { Box: make('Box'), Text: make('Text'), Progress: make('Progress') }
}
function strings(node: any): string[] {
  if (typeof node === 'string') return [node]
  if (Array.isArray(node)) return node.flatMap(strings)
  if (!node || typeof node !== 'object') return []
  if (node.type === 'Progress') return [`progress ${node.props.value}/${node.props.max} ${node.props.valueText}`]
  if (node.type === 'Text' && Array.isArray(node.props.children)) return [node.props.children.flatMap(strings).join('')]
  return strings(node.props?.children)
}
function engine(state: Record<string, unknown> = {}, more: { agents?: object[]; panes?: object[]; env?: Record<string, string>; platform?: string;
  store?: Record<string, unknown> } = {}) {
  const done = { sets: [] as [string, any][], opened: [] as any[], closed: [] as any[], ticks: [] as (() => void)[], cancelled: 0, lists: 0 }
  const panes: any[] = more.panes ?? []
  const store = more.store ?? {}
  const $: any = {
    state: {
      get: async (ref: { key: string }) => ({ value: state[ref.key], version: 1 }),
      set: async (ref: { key: string }, value: unknown) => { state[ref.key] = value; done.sets.push([ref.key, value]); return { isSet: true, version: 1 } },
    },
    ui: {
      resolve: () => kit(),
      panes: async () => panes,
      open: async (args: { id: string }) => {
        done.opened.push(args)
        panes.splice(0, panes.length, { id: args.id, isPlaced: true })
        return { isPlaced: true }
      },
      close: async (args: { id: string }) => { done.closed.push(args); panes.splice(0) },
    },
    agent: { list: async () => { done.lists++; return more.agents ?? [] } },
    session: { model: async () => 'claude-opus-5-5', info: async () => ({ platform: more.platform ?? 'macos' }) },
    env: { get: async (name: string) => more.env?.[name] },
    store: {
      get: async (key: string) => store[key],
      set: async (key: string, value: unknown) => { store[key] = value },
      delete: async (key: string) => { delete store[key] },
    },
    clock: { every: (_ms: number, fn: () => void) => { done.ticks.push(fn); return { cancel: () => { done.cancelled++ } } } },
  }
  return { $, done, state, store }
}
const desk = (calls: [string, string][] = []): Desk => ({ routes: new Map(), calls: new Map(calls), seen: new Map(), gauge: () => undefined, routing: () => true, sent: {} })
const shown = ({ cap = null, floor = null, session = {}, routes = {} }: { cap?: string | null; floor?: string | null; session?: object; routes?: Record<string, object> } = {}): Given =>
  ({ cap, floor, session: { model: null, effort: null, ...session }, routes: Object.entries(routes) })
const toolUse = (id: string, surface = 'terminal'): any => ({ surface, props: { tool_use_id: id, tool: 'Agent', isRunning: true } })

test('each family has its own mark and color, and the name beside them', () => {
  const chips = ['haiku', 'sonnet', 'opus', 'fable'].map(model => chip(model, 'bars'))
  assert.deepEqual(chips.map(one => one.text), ['▁ Haiku', '▃ Sonnet', '▅ Opus', '▇ Fable'])
  assert.equal(new Set(chips.map(one => one.color)).size, 4)
  assert.deepEqual(['haiku', 'sonnet', 'opus', 'fable'].map(model => chip(model, 'plain').text), ['. Haiku', 'o Sonnet', 'O Opus', '@ Fable'])
  for (const one of ['haiku', 'sonnet', 'opus', 'fable']) assert.match(chip(one, 'plain').text, /^[\x20-\x7e]+$/)
  assert.equal(chip('opus', 'dots').text, '● Opus')
  assert.equal(chip('claude-opus-5-5', 'bars').color, chip('opus', 'plain').color)
})

test('a model reads as its family and version, and one of no family as it was named', () => {
  assert.deepEqual(['claude-sonnet-5-5', 'claude-haiku-4-5-20251001', 'claude-opus-5-5[1m]', 'opus', 'claude-mythos-5-2', 'claude-fable-5'].map(modelName),
    ['Sonnet 5.5', 'Haiku 4.5', 'Opus 5.5', 'Opus', 'Mythos 5.2', 'Fable 5'])
  assert.equal(familyOf('claude-mythos-5-2'), 'fable')
  assert.deepEqual(chip('my-gateway-model', 'bars'), { text: '◆ my-gateway-model' })
  assert.equal(chip('my-gateway-model', 'plain').text, '? my-gateway-model')
})

test('the row names the model, the effort and the level for an agent on each family', () => {
  for (const [model, mark] of [['haiku', '▁ Haiku'], ['sonnet', '▃ Sonnet'], ['opus', '▅ Opus'], ['fable', '▇ Fable']]) {
    assert.equal(text(rowParts({ model, was: model, effort: 'medium', level: 'standard' }, 'bars')), `  ${mark} · medium · standard`)
  }
  assert.equal(text(rowParts({ model: 'sonnet' }, 'bars')), '  ▃ Sonnet')
})

test('a moved call shows the model it left, dimmed, and the one it runs on', () => {
  const parts = rowParts({ model: 'sonnet', was: 'opus', effort: 'medium', level: 'standard' }, 'bars')
  assert.equal(text(parts), '  ▅ Opus → ▃ Sonnet · medium · standard')
  assert.deepEqual(parts.find(part => part.text === '▅ Opus'), { text: '▅ Opus', color: 'claude', dim: true })
  assert.deepEqual(parts.find(part => part.text === '▃ Sonnet'), { text: '▃ Sonnet', color: 'suggestion' })
  assert.equal(text(rowParts({ model: 'sonnet', was: 'opus', effort: 'medium', level: 'standard' }, 'plain')), '  O Opus -> o Sonnet | medium | standard')
  // A newer version of the same family is no move.
  assert.equal(text(rowParts({ model: 'claude-sonnet-5-5', was: 'sonnet' }, 'bars')), '  ▃ Sonnet 5.5')
})

test('a call with no route draws nothing', () => {
  assert.deepEqual(rowParts(undefined, 'bars'), [])
  assert.deepEqual(rowParts({ effort: 'high', level: 'complex' }, 'bars'), [])
})

test('the row hook puts the line under the call and leaves a call with no route as it was', async () => {
  const { $ } = engine({ routes: { routes: { toolu_01: { model: 'sonnet', was: 'opus', effort: 'medium', level: 'standard' } } } })
  const node = { type: 'Text', props: { children: 'Agent(write the parser)' } }
  const drawn: any = await drawRow($, toolUse('toolu_01'), node as any)
  assert.equal(drawn.type, 'Box')
  assert.equal(drawn.props.borderStyle, undefined) // no border and no fill: mobile draws one quiet line
  assert.equal(drawn.props.backgroundColor, undefined)
  assert.deepEqual(strings(drawn), ['Agent(write the parser)', '  ▅ Opus → ▃ Sonnet · medium · standard'])
  assert.equal(await drawRow($, toolUse('toolu_02'), node as any), node)
  assert.deepEqual(strings(await drawRow($, toolUse('toolu_01', 'mobile'), node as any))[1], '  ● Opus → ● Sonnet · medium · standard')
  const plain = engine({ routes: { plain: true, routes: { toolu_01: { model: 'haiku' } } } })
  assert.deepEqual(strings(await drawRow(plain.$, toolUse('toolu_01'), node as any)), ['Agent(write the parser)', '  . Haiku'])
})

test('the row hook answers the call alone when the state cannot be read', async () => {
  const { $ } = engine()
  $.state.get = async () => { throw new Error('no state') }
  const node = { type: 'Text', props: { children: 'Agent' } }
  assert.equal(await drawRow($, toolUse('toolu_01'), node as any), node)
})

test('money keeps three places under a dollar and two from there', () => {
  assert.deepEqual([0, 0.0004, 0.0421, 0.5, 1, 12.345].map(money), ['$0.000', '<$0.001', '$0.042', '$0.500', '$1.00', '$12.35'])
})

test('the saving is the agents tokens at the session models list price less what they cost', () => {
  const sum = saved([agent('a', { usd: 3, tokens: [SONNET] })], 'claude-opus-5-5')
  assert.deepEqual(sum, { agents: 1, cost: 3, would: 6, left: { running: 0, unpriced: 0, none: 0 } }) // 1M input at $4 and 100k output at $20
  const cached = { input: 0, output: 0, cache_read: 1_000_000, cache_write: 1_000_000, cache_write_1h: 400_000, model: 'claude-sonnet-5-5' }
  assert.equal(saved([agent('a', { usd: 3.2, tokens: [cached] })], 'claude-opus-5-5[1m]')?.would, 0.2 + 0.6 * 5 + 0.4 * 8)
})

test('an agent on the sessions own model saves nothing, and one still running, with no price or with no cost is left out', () => {
  const own = { ...SONNET, model: 'claude-opus-5-5-20260101' }
  const sum = saved([agent('a', { usd: 6, tokens: [own] }), agent('b'), agent('c', { usd: 1, unpriced: true, tokens: [SONNET], status: 'running' }),
    agent('d', { status: 'running' }), agent('e', { status: 'waiting' })], 'claude-opus-5-5')
  assert.deepEqual(sum, { agents: 1, cost: 6, would: 6, left: { running: 1, unpriced: 1, none: 2 } })
  const lines = flat(paneLines(VIEW, { ...BOARD_NOW, agents: [...BOARD_NOW.agents, agent('a4', { status: 'running' }), agent('a5', { usd: 1, unpriced: true })] }, 100, 'bars'))
  assert.ok(lines.includes('Left out: 1 running, 1 with no known price, 1 with no cost or tokens.'), lines.join('\n'))
})

// The figures Claude Code 2.1.351 and 2.1.352 gave the mod for one agent of 100,000 input and 10,000 output tokens on Sonnet 5.5.
const PROBED = { input: 100_000, output: 10_000, cache_read: 0, cache_write: 0, model: 'claude-sonnet-5-5' }

test('no saving is shown once Claude Code prices an agent below its tokens at list price, as a modelPricing table does', () => {
  const at = (usd: number, tokens: object[] = [PROBED]) => [agent('a', { usd, tokens }), agent('b', { usd: 0.3, tokens: [PROBED] })]
  assert.equal(saved(at(0.3), 'claude-opus-5-5')?.would, 1.2)
  for (const usd of [0.15, 0.298]) assert.equal(saved(at(usd), 'claude-opus-5-5'), undefined, String(usd)) // a 0.5 multiplier, and past rounding
  // A web search adds $0.01 to the figure, and a row above list can't be told from one, so both keep the saving.
  for (const usd of [0.2995, 0.31, 3]) assert.equal(saved(at(usd), 'claude-opus-5-5')?.agents, 2, String(usd))
  // Haiku 5.5 lists at least at its rates on short prompts; a model with no price says nothing either way.
  const haiku = { ...PROBED, model: 'claude-haiku-5-5' }
  assert.equal(saved(at(0.015, [haiku]), 'claude-opus-5-5')?.agents, 2)
  assert.equal(saved(at(0.0075, [haiku]), 'claude-opus-5-5'), undefined)
  assert.equal(saved(at(0.001, [haiku, { ...PROBED, model: 'my-gateway-model' }]), 'claude-opus-5-5')?.agents, 2)
  assert.equal(saved([agent('a', { usd: 0.01, unpriced: true, tokens: [PROBED] })], 'claude-opus-5-5'), undefined)
  const board = { ...BOARD_NOW, agents: [...BOARD_NOW.agents, agent('a4', { usd: 0.15, tokens: [PROBED] })] }
  const lines = flat(paneLines(VIEW, board, 100, 'bars'))
  assert.ok(lines.includes('No estimate: Claude Code prices an agent below list price, as a managed modelPricing table does.'), lines.join('\n'))
  assert.ok(lines.includes("Each cost is Claude Code's estimate."))
  assert.ok(!lines.some(line => line.includes('less than on')), lines.join('\n'))
  assert.ok(flat(paneLines(VIEW, board, 74, 'bars', 9)).includes('SAVED  no estimate: costs are below list price'))
  assert.deepEqual(Object.keys(LEAST), [...TIERED])
})

test('no estimate is made for a session model with no list price', () => {
  const agents = [agent('a', { usd: 3, tokens: [SONNET] })]
  for (const model of [undefined, 'opus', 'claude-opus-5-7', 'claude-haiku-5-5', 'my-gateway-model']) {
    assert.equal(saved(agents, model), undefined, String(model))
  }
  assert.equal(saved([], 'claude-opus-5-5'), undefined)
  assert.equal(saved(agents, 'claude-opus-4-7')?.would, 5 + 2.5) // a family key prices the versions with none of their own
  assert.deepEqual(saved(agents, 'claude-opus-5-6'), saved(agents, 'claude-opus-5-5')) // Opus 5.6 lists at Opus 5.5's prices
  assert.ok(!TIERED.some(model => model in PRICES))
})

const VIEW = { cap: 'opus', floor: 'haiku', session: { model: 'opus', effort: 'high' }, routes: {
  t1: { model: 'sonnet', was: 'opus', effort: 'medium', level: 'standard' }, t2: { model: 'haiku', was: 'haiku', effort: 'low', level: 'lookup' },
  t3: { model: 'opus', was: 'opus', effort: 'high', level: 'complex' } } }
const BOARD_NOW = { model: 'claude-opus-5-5', routing: true, delegation: { strict: true, moved: 46200, bar: 100000, lifted: false }, agents: [
  // Each cost is its tokens at list price, as Claude Code gives it with no modelPricing table.
  agent('a1', { name: 'write the parser', status: 'running', call: 't1', model: 'claude-sonnet-5-5', effort: 'medium', usd: 0.042,
    tokens: [{ ...SONNET, input: 14_000, output: 1_400 }] }),
  agent('a2', { name: 'find the call sites', call: 't2', model: 'claude-haiku-4-5', effort: 'low', usd: 0.003,
    tokens: [{ ...SONNET, input: 2_000, output: 200, model: 'claude-haiku-4-5' }] }),
  agent('a3', { name: 'review the diff', status: 'failed', call: 't3', model: 'claude-opus-5-5', effort: 'high' })] }

test('the pane lists the cap, the floor, the session, each agent, the delegation count and the saving', () => {
  const lines = flat(paneLines(VIEW, BOARD_NOW, 100, 'bars'))
  assert.equal(lines[0], 'Routing auto · cap ▅ Opus · floor ▁ Haiku · session ▅ Opus 5.5 at high')
  assert.equal(lines[2], 'AGENTS  3 · 1 running · 1 failed')
  assert.equal(lines[6], "Each cost is Claude Code's estimate.")
  assert.match(lines[3], /^● running +write the parser +▅ Opus → ▃ Sonnet 5\.5 · medium · standard +\$0\.042$/)
  assert.match(lines[4], /^✓ done +find the call sites +▁ Haiku 4\.5 · low · lookup +\$0\.003$/)
  assert.match(lines[5], /^✗ failed +review the diff +▅ Opus 5\.5 · high · complex +$/)
  assert.ok(lines.includes('DELEGATION  strict'))
  assert.ok(lines.includes('[46200/100000] 46,200 of 100,000 characters before a refusal'))
  assert.ok(lines.includes('SAVED  estimate against list price'))
  assert.ok(lines.includes("$0.051 less than on the session's ▅ Opus 5.5"), lines.join('\n'))
  assert.ok(lines.includes('2 agents cost $0.045.') && lines.includes('On Opus 5.5 their tokens list at $0.096.'))
  assert.ok(lines.includes('Left out: 1 with no cost or tokens.'), lines.join('\n'))
  for (const line of lines) assert.ok(line.length <= 100, line)
})

test('a failed agent is marked by a word and a mark, never by color alone', () => {
  const failed = paneLines(VIEW, BOARD_NOW, 100, 'bars')[5] as Part[]
  assert.deepEqual(failed.slice(0, 3).map(part => [part.text.trim(), part.color]), [['✗', 'error'], ['', undefined], ['failed', 'error']])
  assert.match(flat(paneLines(VIEW, BOARD_NOW, 100, 'plain'))[5], /^x failed/)
})

test('a narrow pane stacks each agent on two lines and keeps every line inside it', () => {
  for (const width of [46, 62, 78]) {
    const lines = flat(paneLines(VIEW, BOARD_NOW, width, 'bars'))
    const at = lines.findIndex(line => /^● write the parser +running {2}\$0\.042$/.test(line))
    assert.ok(at > 0, lines.join('\n'))
    assert.equal(lines[at].length, width)
    assert.equal(lines[at + 1], '  ▅ Opus → ▃ Sonnet 5.5 · medium · standard')
    // A sentence wraps on the surface; a row of the list has to fit.
    for (const line of lines) assert.ok(line.length <= width || /^\[|\.$/.test(line), `${width}: ${line}`)
  }
  // Narrower than its longest line, a line wraps on the surface; every agent is still there.
  const docked = flat(paneLines(VIEW, BOARD_NOW, 40, 'bars'))
  const at = docked.findIndex(line => /^● write the parser +running {2}\$0\.042$/.test(line))
  assert.deepEqual(docked.slice(at + 1, at + 3), ['  ▅ Opus → ▃ Sonnet 5.5', '  medium · standard'])
  assert.ok(docked.some(line => /^✗ review the diff +failed$/.test(line)))
  const plain = flat(paneLines(VIEW, BOARD_NOW, 60, 'plain'))
  for (const line of plain) assert.match(line, /^[\x20-\x7e]*$/)
})

test('a pane with no data says so and makes no number up', () => {
  const lines = flat(paneLines(undefined, undefined, 80, 'bars'))
  assert.deepEqual(lines, ['Routing auto', '', 'AGENTS  0', 'No agent has run in this session yet.', '', 'DELEGATION  not in force',
    'This session is not asked to hand work to agents.', '', 'SAVED  estimate against list price', 'No estimate: no agent has run yet.', '',
    '/model-router view closes this'])
  assert.ok(!lines.some(line => line.includes('$')))
  const unpriced = flat(paneLines(VIEW, { ...BOARD_NOW, model: 'claude-opus-5-7' }, 80, 'bars'))
  assert.ok(unpriced.includes("No estimate: the session's model has no list price here."))
})

test('the delegation lines say when work is refused, when refusals are off, and when nothing is refused', () => {
  const said = (delegation: object) => flat(paneLines(VIEW, { ...BOARD_NOW, delegation } as any, 80, 'bars')).join('\n')
  assert.match(said({ strict: true, moved: 100000, bar: 100000, lifted: false }), /Refusing the main session's own work until it starts an agent\./)
  assert.match(said({ strict: true, moved: 300000, bar: 100000, lifted: true }), /Refusals are off until an agent starts or the turn ends\./)
  assert.match(said({ strict: false, moved: 10, bar: 100000, lifted: false }), /DELEGATION  on\nA note asks for agents\. No call is refused\./)
})

test('with routing off or no agent able to start, the board carries no delegation count', () => {
  const gauge = () => ({ strict: true, moved: 5, bar: 10, lifted: false })
  for (const [routing, agentless, kept] of [[true, false, true], [undefined, undefined, true], [false, false, false], [true, true, false]] as const) {
    const board = boardOf([], { calls: new Map(), seen: new Map(), gauge, routing: () => routing, agentless }, 'claude-opus-5-5', undefined)
    assert.equal('delegation' in board, kept, `${routing} ${agentless}`)
  }
  const off = flat(paneLines(VIEW, { ...BOARD_NOW, routing: false }, 80, 'bars'))
  assert.ok(off.includes('DELEGATION  not in force') && !off.some(line => line.includes('before a refusal')), off.join('\n'))
})

test('a long session shows its newest agents and counts the rest', () => {
  const agents = Array.from({ length: 20 }, (_, at) => agent(`a${at}`))
  const lines = flat(paneLines(VIEW, { agents }, 100, 'bars', 30))
  assert.ok(lines.includes('3 earlier agents not shown'))
  assert.ok(lines.some(line => line.includes('task a19')) && !lines.some(line => line.includes('task a2 ')))
})

test('the pane hook draws the lines, and a meter where the surface is no terminal', async () => {
  const { $ } = engine({ routes: VIEW, board: BOARD_NOW })
  const pane = (surface: string, bodyColumns: number): any => ({ surface, props: { title: 'Model Router', bodyColumns } })
  const wide = strings(await drawPane($, pane('terminal', 110)))
  assert.equal(wide[0], 'Routing auto · cap ▅ Opus · floor ▁ Haiku · session ▅ Opus 5.5 at high')
  assert.ok(wide.some(line => /^█+░+ {2}46,200 of 100,000 characters before a refusal$/.test(line)), wide.join('\n'))
  const narrow = strings(await drawPane($, pane('terminal', 48)))
  assert.ok(narrow.some(line => /^█{18}░{22}  46%$/.test(line)), narrow.join('\n'))
  const desktop = strings(await drawPane($, pane('desktop', 60)))
  assert.ok(desktop.includes('progress 46200/100000 46,200 of 100,000 characters before a refusal'))
  assert.ok(desktop.includes('● write the parser · running · $0.042') && !desktop.join('').includes('▅'))
  assert.equal(desktop.filter(line => line.includes('46,200 of 100,000')).length, 1)
  assert.equal(strings(await drawPane(engine().$, pane('terminal', 80)))[3], 'No agent has run in this session yet.')
})

const LISTED = (id: string, more: object = {}) => ({ id, description: `task ${id}`, type: 'general-purpose', status: 'running', label: id, startTime: 1,
  model: 'claude-sonnet-5-5', tokenCount: 0, ...more })

test('the board joins each agent to its call and carries what Claude Code keeps for it', () => {
  const usage = [{ model: 'claude-sonnet-5-5', input_tokens: 10, output_tokens: 20, cache_read_input_tokens: 30, cache_creation_input_tokens: 40,
    ephemeral_1h_input_tokens: 5 }]
  const board = boardOf([LISTED('b', { startTime: 2, cost: { usd: 0.5 }, usage, lastRequest: { model: 'claude-haiku-4-5', effort: 'low' } }),
    LISTED('a', { status: 'failed', cost: { usd: 1, hasUnknownPrice: true }, effort: 'high' })] as any,
  { calls: new Map([['b', 't2']]), seen: new Map(), gauge: () => ({ strict: true, moved: 5, bar: 10, lifted: false }), routing: () => false }, 'claude-opus-5-5',
  { agents: [agent('a', { call: 't1' })] })
  assert.deepEqual(board, { model: 'claude-opus-5-5', routing: false, agents: [
    { id: 'a', name: 'task a', status: 'failed', call: 't1', model: 'claude-sonnet-5-5', effort: 'high', usd: 1, unpriced: true },
    { id: 'b', name: 'task b', status: 'running', call: 't2', model: 'claude-haiku-4-5', effort: 'low', usd: 0.5,
      tokens: [{ model: 'claude-sonnet-5-5', input: 10, output: 20, cache_read: 30, cache_write: 40, cache_write_1h: 5 }] }] })
})

test('publishing writes the routes once per change and lists agents only while the pane is open', async () => {
  const { $, done } = engine()
  const mine = desk()
  const t1 = { model: 'sonnet', was: 'opus', level: 'standard' }
  await publish($, mine, shown({ cap: 'opus', routes: { t1 } }))
  await publish($, mine, shown({ cap: 'opus', routes: { t1 } }))
  assert.deepEqual(done.sets, [['routes', { cap: 'opus', routes: { t1 } }]])
  assert.equal(done.lists, 0)
  await publish($, mine, shown({ cap: 'opus', routes: { t1, t2: { model: 'haiku' } } }))
  assert.deepEqual(done.sets[1], ['routes', { cap: 'opus', routes: { t1, t2: { model: 'haiku' } } }])
})

test('a terminal with no UTF-8 locale or no Unicode face is drawn in ASCII', async () => {
  const plain = async (env: Record<string, string>, platform?: string) => {
    const { $, done } = engine({}, { env, platform })
    await publish($, desk(), shown())
    return done.sets[0][1].plain === true
  }
  assert.deepEqual(await Promise.all([plain({}), plain({ LANG: 'en_US.UTF-8' }), plain({ LANG: 'C' }), plain({ LC_ALL: 'POSIX', LANG: 'en_US.UTF-8' }),
    plain({ TERM: 'linux', LANG: 'en_US.UTF-8' }), plain({ TERM: 'dumb' }), plain({}, 'windows'), plain({ WT_SESSION: '1' }, 'windows')]),
  [false, false, true, true, true, true, true, false])
})

test('the view command opens the pane with the agents read, keeps it fresh, and closes it when it is open', async () => {
  const { $, done, state, store } = engine({}, { agents: [LISTED('a')], store: { 'view-closed': true } })
  const mine = desk([['a', 't1']])
  assert.equal(await toggle($, mine), 'Model Router view opened. Run /model-router view again to close it.')
  assert.deepEqual(store, {})
  assert.deepEqual(done.opened, [{ id: PANE, title: 'Model Router' }])
  assert.equal((state.board as any).agents[0].call, 't1')
  assert.equal(done.ticks.length, 1)
  done.ticks[0]()
  await new Promise(resolve => setTimeout(resolve, 5))
  assert.equal(done.lists, 2)
  await publish($, mine, shown())
  assert.equal(done.lists, 3)
  assert.equal(await toggle($, mine), 'Model Router view closed. New sessions start without it until you run /model-router view again.')
  assert.deepEqual([done.closed, done.cancelled, mine.open, store], [[{ id: PANE }], 1, false, { 'view-closed': true }])
  await publish($, mine, shown())
  assert.equal(done.lists, 3)
})

test('a board and routes written just before a clear switched the session are written again in the new one', async () => {
  const { $, done, state } = engine({}, { panes: [{ id: PANE, isPlaced: true }] })
  const mine = desk()
  const raw = shown({ cap: 'opus' })
  forget(mine)
  await publish($, mine, raw)
  const wrote = done.sets.map(([key]) => key)
  // Claude Code keeps these values per session, so the new session id starts with none.
  for (const key of Object.keys(state)) delete state[key]
  await publish($, mine, raw)
  await publish($, mine, raw)
  assert.deepEqual([wrote, done.sets.slice(2).map(([key]) => key)], [['routes', 'board'], ['routes', 'board']])
})

test('the timer stops itself once the pane is gone, and a mod that reloads under an open pane takes it up again', async () => {
  const { $, done } = engine({}, { panes: [{ id: PANE, isPlaced: true }] })
  const mine = desk()
  await publish($, mine, shown())
  assert.deepEqual([mine.open, done.ticks.length, done.lists], [true, 1, 1])
  ;(await $.ui.panes()).splice(0)
  done.ticks[0]()
  await new Promise(resolve => setTimeout(resolve, 5))
  assert.deepEqual([mine.open, done.cancelled, done.lists], [false, 1, 1])
})

test('a new session opens the pane unless the person closed it, and a pane closed by hand stays closed', async () => {
  const shut = engine({}, { store: { 'view-closed': true } })
  await openAtStart(shut.$, desk())
  assert.deepEqual([shut.done.opened, shut.done.ticks, shut.done.lists], [[], [], 0])
  const { $, done, store } = engine({}, { agents: [LISTED('a')] })
  const mine = desk()
  await openAtStart($, mine)
  assert.deepEqual([done.opened, done.ticks.length, done.lists, mine.open], [[{ id: PANE, title: 'Model Router' }], 1, 1, true])
  await closedByHand($, mine)
  assert.deepEqual([done.cancelled, mine.open, store], [1, false, { 'view-closed': true }])
  await openAtStart($, desk())
  assert.deepEqual([done.opened.length, done.ticks.length], [1, 1])
})

test('a pane a new session opens on a narrow terminal reads no agent list until it is drawn', async () => {
  const { $, done } = engine({}, { agents: [LISTED('a')] })
  const panes: any[] = await $.ui.panes()
  $.ui.open = async (args: { id: string }) => {
    done.opened.push(args)
    panes.splice(0, panes.length, { id: args.id, isPlaced: false })
    return { isPlaced: false, reason: 'the terminal is under 144 columns' }
  }
  const mine = desk()
  await openAtStart($, mine)
  done.ticks[0]()
  await new Promise(resolve => setTimeout(resolve, 5))
  assert.deepEqual([done.opened.length, mine.open, done.lists], [1, true, 0])
  panes[0].isPlaced = true
  done.ticks[0]()
  await new Promise(resolve => setTimeout(resolve, 5))
  assert.equal(done.lists, 1)
})

test("the view command says when Claude Code couldn't save the person's choice, and only when the choice changes", async () => {
  const { $, store } = engine({}, { panes: [{ id: PANE, isPlaced: true }] })
  $.store.set = async () => { throw new Error('store busy') }
  $.store.delete = async () => { throw new Error('store busy') }
  assert.equal(await toggle($, desk()), "Model Router view closed. New sessions still open it, since Claude Code couldn't save that.")
  assert.equal(await toggle($, desk()), 'Model Router view opened. Run /model-router view again to close it.')
  store['view-closed'] = true
  assert.equal(await toggle($, desk()), 'Model Router view closed. New sessions start without it until you run /model-router view again.')
  assert.equal(await toggle($, desk()),
    "Model Router view opened. Run /model-router view again to close it. New sessions still start without it, since Claude Code couldn't save that.")
})

test('a pane that waits undrawn lists no agents, and the view command draws it in place of closing it', async () => {
  const { $, done } = engine({}, { panes: [{ id: PANE, isPlaced: false }] })
  const mine = desk()
  await publish($, mine, shown())
  done.ticks[0]()
  await new Promise(resolve => setTimeout(resolve, 5))
  assert.deepEqual([mine.open, done.lists, done.cancelled], [true, 0, 0])
  assert.equal(await toggle($, mine), 'Model Router view opened. Run /model-router view again to close it.')
  assert.deepEqual([done.opened, done.closed, done.lists], [[{ id: PANE, title: 'Model Router' }], [], 1])
})

test('a surface that cannot open a pane says so, and a failed list leaves the last board up', async () => {
  const { $, done } = engine({ board: { agents: [] } })
  $.agent.list = async () => { throw new Error('no list') }
  await snapshot($, desk())
  assert.deepEqual(done.sets, [])
  $.ui.open = async () => { throw new Error('no panes here') }
  assert.equal(await toggle($, desk()), 'Model Router view cannot open here.')
})

test('an agent Claude Code no longer lists stays on the board as it was last seen', () => {
  const mine = desk([['a', 't1']])
  began(mine, 'a', 't1', 'write the parser')
  began(mine, 'b', 't2', 'review the diff')
  began(mine, 'c', undefined, '')
  noted(mine, 'a', { figures: { models: [{ model: 'claude-sonnet-5-5', input_tokens: 10, output_tokens: 20 }], cost: { usd: 0.5 } },
    ran: { model: 'claude-sonnet-5-5', effort: 'medium' } }, true)
  noted(mine, 'zz', { ran: { model: 'x' } }, true) // one this mod never saw start
  const first = boardOf([LISTED('b', { status: 'failed' })] as any, mine, undefined, undefined)
  assert.deepEqual(first.agents.map(one => [one.id, one.name, one.status, one.call, one.usd]),
    [['a', 'write the parser', 'completed', 't1', 0.5], ['b', 'task b', 'failed', 't2', undefined], ['c', 'c', 'ended', undefined, undefined]])
  const later = boardOf([], mine, undefined, undefined)
  assert.deepEqual(later.agents.map(one => one.status), ['completed', 'failed', 'ended'])
  // A reloaded mod has seen nothing, and the last board fills it in.
  const reloaded = boardOf([], desk(), undefined, later)
  assert.deepEqual(reloaded.agents, later.agents)
  forget(mine)
  assert.deepEqual(boardOf([], mine, undefined, undefined).agents, [])
})

test('after a clear, an agent of the old conversation Claude Code still lists is left out unless it runs', () => {
  const mine = desk()
  const list = (...rows: [string, string][]) => boardOf(rows.map(([id, status]) => LISTED(id, { status })) as any, mine, undefined, undefined)
    .agents.map(one => [one.id, one.status])
  began(mine, 'a', 't1', 'write the parser')
  began(mine, 'b', 't2', 'review the diff')
  list(['a', 'completed'], ['b', 'running'])
  forget(mine)
  assert.deepEqual(list(['a', 'completed'], ['b', 'running']), [['b', 'running']])
  // The last board of the old conversation, written as the clear came, brings none of them back either.
  assert.deepEqual(boardOf([], mine, undefined, { agents: [agent('a')] }).agents.map(one => one.id), ['b'])
  began(mine, 'c', 't3', 'find the call sites')
  assert.deepEqual(list(['a', 'failed'], ['b', 'completed'], ['c', 'completed']), [['b', 'completed'], ['c', 'completed']])
  // One resumed in the new conversation is that conversation's from then on.
  assert.deepEqual(list(['a', 'running'], ['c', 'completed']).at(-1), ['a', 'running'])
  assert.deepEqual(list(['a', 'completed']).at(-1), ['a', 'completed'])
  forget(mine)
  assert.deepEqual(list(['a', 'completed'], ['b', 'completed'], ['c', 'completed']), [])
})

test('the agents remembered from cleared conversations are bounded, newest kept', () => {
  const mine = desk()
  for (let round = 0; round < 50; round++) {
    for (let at = 0; at < 30; at++) began(mine, `r${round}-${at}`, undefined, 'task')
    forget(mine)
  }
  assert.ok(mine.old!.size <= 100, String(mine.old!.size))
  assert.deepEqual([mine.old!.has('r49-0'), mine.old!.has('r48-0'), mine.old!.has('r0-0')], [true, true, false])
})

test('a model switched since the last request is shown without the old model\'s effort', () => {
  const first = (model: string, session: object) => flat(paneLines({ session, routes: {} } as any, { agents: [], model }, 100, 'bars'))[0]
  assert.equal(first('claude-fable-5-2', { model: 'opus', effort: 'medium' }), 'Routing auto · session ▇ Fable 5.2')
  assert.equal(first('claude-opus-5-5', { model: 'opus', effort: 'medium' }), 'Routing auto · session ▅ Opus 5.5 at medium')
  assert.equal(first('my-gateway-model', { model: 'gateway', effort: 'medium' }), 'Routing auto · session ◆ my-gateway-model at medium')
})

test('the list of agents kept is bounded', () => {
  const mine = desk()
  for (let at = 0; at < 40; at++) began(mine, `a${at}`, undefined, `task ${at}`)
  assert.deepEqual([mine.seen.size, mine.seen.has('a9'), mine.seen.has('a10')], [30, false, true])
})

test('a narrow pane with few rows keeps its newest agents and the cost note inside its rows', () => {
  const many = [...Array(8).keys()].map(i => agent(`a${i}`, { status: i % 3 ? 'completed' : 'failed', usd: 0.1, call: `t${i}` }))
  const routes = (was: string) => ({ routes: Object.fromEntries(many.map((_, i) => [`t${i}`, { model: 'claude-sonnet-5-5', was, effort: 'medium', level: 'standard' }])) })
  for (const [view, agents, rows] of [[routes('opus'), many, 12], [routes('claude-opus-5-5'), many.slice(0, 6), 20]] as const) {
    const lines = flat(paneLines(view, { agents: [...agents], model: 'claude-opus-5-5' }, 46, 'bars', rows))
    assert.ok(lines.length <= rows, lines.join('\n'))
    assert.equal(lines.at(-1), "Each cost is Claude Code's estimate.")
    assert.ok(lines.some(line => line.includes(`task ${agents.at(-1)!.id}`)), lines.join('\n'))
  }
})

test('an agent a reloaded mod saw start goes after the last board, and a full list drops the oldest', () => {
  for (const kept of [3, 30]) {
    const mine = desk()
    began(mine, 'new', 't9', 'newest task')
    const prior = { agents: [...Array(kept).keys()].map(at => agent(`p${at}`)) }
    const board = boardOf([LISTED('new', { startTime: 9 })] as any, mine, undefined, prior)
    assert.deepEqual([board.agents.length, board.agents[0].id, board.agents.at(-1)!.id, board.agents.at(-1)!.call],
      [Math.min(kept + 1, 30), kept === 30 ? 'p1' : 'p0', 'new', 't9'])
  }
})

test('an agent with no cost above zero shows no cost', () => {
  const lines = flat(paneLines(VIEW, { agents: [agent('a', { usd: 0, status: 'failed' })] }, 46, 'bars'))
  assert.ok(lines.some(line => /^✗ task a +failed$/.test(line) && line.length === 46), lines.join('\n'))
  assert.ok(!lines.some(line => line.includes('$')))
})

test('a pane with few rows leads with the count and the saving, then the agents that fit', () => {
  const lines = flat(paneLines(VIEW, BOARD_NOW, 74, 'bars', 9))
  assert.deepEqual(lines.slice(0, 5), ['Routing auto · cap ▅ Opus · floor ▁ Haiku · session ▅ Opus 5.5 at high',
    'DELEGATION  strict  ███████░░░░░░░░░ 46% of 100,000 characters',
    'SAVED  $0.051 less than on ▅ Opus 5.5 · estimate against list price',
    "AGENTS  3 · 1 running · 1 failed · costs are Claude Code's estimates", '1 earlier agent not shown'])
  assert.equal(lines.length, 9)
  assert.match(lines[7], /^✗ review the diff +failed$/)
  for (const line of lines) assert.ok(line.length <= 74, line)
  const docked = flat(paneLines(VIEW, BOARD_NOW, 46, 'bars', 20))
  assert.deepEqual(docked.slice(2, 6), ['DELEGATION  strict', '███████░░░░░░░░░ 46% of 100,000 characters', "SAVED  $0.051 less than on ▅ Opus 5.5", 'estimate against list price'])
  assert.equal(docked.at(-1), "Each cost is Claude Code's estimate.")
  assert.ok(docked.length <= 20)
  for (const model of ['claude-haiku-5-5', 'my-gateway-model']) {
    const tiered = flat(paneLines(VIEW, { ...BOARD_NOW, model }, 74, 'bars', 9))
    assert.ok(tiered.includes("SAVED  no estimate: no list price for the session's model"), tiered.join('\n'))
    const full = flat(paneLines(VIEW, { ...BOARD_NOW, model, agents: [] }, 80, 'bars'))
    assert.ok(full.includes("No estimate: the session's model has no list price here."), full.join('\n'))
  }
  const empty = flat(paneLines(undefined, undefined, 74, 'bars', 11))
  assert.deepEqual(empty, ['Routing auto', 'DELEGATION  not in force', 'This session is not asked to hand work to agents.', 'SAVED  no estimate yet',
    'AGENTS  0', 'No agent has run in this session yet.'])
})

test('a long task name is cut with three dots so the state and the cost stay on the line', () => {
  const lines = flat(paneLines(VIEW, { agents: [agent('a', { name: 'rewrite the settings reader so that it follows symlinks', usd: 1.5 })] }, 46, 'bars'))
  assert.ok(lines.includes('✓ rewrite the settings reader s... done  $1.50'), lines.join('\n'))
})

test('a model name that is no short plain name is not drawn, and a task name is drawn on one line', async () => {
  const { $, done } = engine()
  const odd = 'claude-opus\u001b[31m rm -rf'
  await publish($, desk(), shown({ cap: odd, session: { model: odd, effort: 'HIGH!' }, routes: {
    t1: { model: odd, was: 'opus', effort: 'medium\n', level: 'standard' }, t2: { model: 'my-gateway/model:v2', effort: 'low' } } }))
  assert.deepEqual(done.sets[0][1], { routes: { t1: { was: 'opus', level: 'standard' }, t2: { model: 'my-gateway/model:v2', effort: 'low' } } })
  const mine = desk()
  began(mine, 'a', undefined, 'first line\nsecond\u001b[2J line')
  const board = boardOf([LISTED('b', { model: odd, description: 'tab\there', effort: 7 })] as any, mine, undefined, undefined)
  assert.deepEqual(board.agents.map(one => [one.name, one.model, one.effort]), [['first line second [2J line', undefined, undefined], ['tab here', undefined, undefined]])
  // Bidi and zero-width characters could reorder or hide part of a row on a terminal that honors them.
  began(mine, 'c', undefined, 'fix \u202Eredli\u2066f\u2069 the\u200B\u200Dparser\uFEFF')
  assert.equal(mine.seen.get('c')?.name, 'fix redlif theparser')
})
