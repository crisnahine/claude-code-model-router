import { expect, mock, test } from 'claude-code/testing'
import { LOOKS } from './view/looks/index'

// Run with `claude plugin test plugins/model-router`: Claude Code loads the mod and draws each surface's tree, and refuses one it can't draw.
const SURFACES = ['terminal', 'desktop', 'vscode', 'mobile'] as const
const NOW = 1_800_000_000_000
const RUNGS = [{ name: 'haiku', work: 'finding one thing, running checks' }, { name: 'sonnet', work: 'full lists, rules, clear briefs' }, { name: 'opus', work: 'builds, designs, reviews' }, { name: 'fable', work: 'hours of work alone' }]
const ROUTES = {
  session: { model: 'opus', effort: 'medium' }, rungs: RUNGS,
  routes: {
    t1: { model: 'sonnet', was: 'opus', effort: 'medium', why: 'your limit is Sonnet', reason: 'no model is named, so it is the caller opus', ran: 'claude-sonnet-5-5', ms: 97_000, usd: 0.061 },
    t2: { model: 'haiku', effort: 'medium', why: 'it only finds and reads' },
  },
}
const FAILED = { id: 'a1', name: 'write the parser', status: 'failed', call: 't1', model: 'claude-sonnet-5-5', effort: 'medium', usd: 0.061, ms: 97_000 }
const DONE = { ...FAILED, status: 'completed' }
const WORKING = { id: 'a2', name: 'find the callers', status: 'running', call: 't2', model: 'claude-haiku-5-5', started: NOW - 9000, doing: 'Reading src', usd: 0.002 }
const BOARD = { model: 'claude-opus-5-5', routing: true, now: NOW, agents: [FAILED, WORKING] }
const OFF = { model: 'claude-opus-5-5', routing: false, agents: [DONE] }
const PANE = {
  plugin: 'model-router', component: 'Pane', requestId: 'model-router',
  props: { title: 'Model Router', isFocused: false, bodyColumns: 60, placement: 'dock', scroll: { offset: 0, bodyRows: 40 }, view: {} },
} as const
const [FIRST] = Object.keys(LOOKS)
const LADDER = { on: 'ladder', over: [FIRST] }
const EMPTY = 'No agent has started since this session was opened. When Claude starts one, it shows here with the model it runs on.'

/** What $.state holds for the drawings, and the timers they ask for. */
function holding(on: any, state: Record<string, unknown>): { ms: number }[] {
  const timers: { ms: number }[] = []
  on('state.get', (_: unknown, e: { key: string }) => ({ value: { value: state[e.key], version: 1 } }))
  on('state.set', (_: unknown, e: { key: string; value: unknown }) => { state[e.key] = e.value; return { value: { isSet: true, version: 2 } } })
  on('clock.after', (_: unknown, e: { ms: number }) => { timers.push(e); return { value: undefined } })
  return timers
}
/** The words as a person reads them: a space that keeps two of them on one line looks like any other. */
const plainly = (text = ''): string => text.replaceAll('\u00a0', ' ')
const rawOf = async (ui: any): Promise<string> => (await ui.find({ type: 'Box' }))?.text ?? ''
const wordsOf = async (ui: any): Promise<string> => plainly(await rawOf(ui))

test('the line under an Agent call says where it ran, why, for how long and at what cost', async ($, on) => {
  holding(on, { routes: ROUTES })
  on('ui.render', ($, e) => $.ui.resolve(e).Text({ children: 'Agent(write the parser)' }))
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({
      plugin: 'model-router', component: 'ToolUse', surface,
      props: { tool_use_id: 't1', tool: 'Agent', input: {}, isRunning: false, isErrored: false, isInterrupted: false },
    })
    expect(plainly((await ui.find({ type: 'Text', text: /Sonnet/ }))?.text)).toBe(`${surface === 'terminal' ? '▃ ' : ''}Sonnet 5.5 · from Opus: your limit is Sonnet · medium effort · 1m 37s · $0.061 est.`)
    await ui.unmount()
  }
})

test('the pane with agents at work draws on every surface, and asks for one beat of the clock', async ($, on) => {
  const timers = holding(on, { routes: ROUTES, board: BOARD })
  for (const surface of SURFACES) {
    timers.splice(0)
    const ui = await $.ui.mount({ ...PANE, surface })
    const words = await wordsOf(ui)
    for (const word of ['1 working', '1 failed', '$0.063', 'write the parser', '1m 37s', 'find the callers', '9s', 'Opus 5.5', 'from Opus: your limit is Sonnet', "Costs are Claude Code's own estimates."]) expect(words).toContain(word)
    expect(timers.filter(({ ms }) => ms === 1000).length).toBeLessThanOrEqual(1)
    expect((await ui.findAll({ type: surface === 'terminal' ? 'Client' : 'Svg' })).length).toBe(surface === 'terminal' ? 1 : 5)
    await ui.unmount()
  }
})

test('the pane once all have rested, with nothing yet, with routing off, with a model that rests and one it does not know', async ($, on) => {
  const state: Record<string, unknown> = {}
  const timers = holding(on, state)
  const resting = { ...ROUTES, cap: 'opus', rungs: [RUNGS[0], { name: 'sonnet', out: 'resting after failed calls', retry: true }, RUNGS[2], { name: 'fable', out: 'above your limit' }] }
  const odd = { id: 'a3', name: 'port the parser', status: 'completed', model: 'claude-nova-7-1', usd: 3, unpriced: true, ms: 1000 }
  const cases: [object | undefined, object | undefined, string[]][] = [
    [ROUTES, { ...BOARD, now: undefined, agents: [DONE] }, ['1 done', '$0.061']],
    [undefined, undefined, [EMPTY]],
    [ROUTES, { ...BOARD, now: undefined, agents: [] }, [EMPTY]],
    [ROUTES, OFF, ['Routing is off: the router leaves the model of each agent as it is.']],
    [resting, { ...BOARD, now: undefined, agents: [DONE] }, ['Sonnet rests after failed calls, so other models take the work.', 'limit']],
    [ROUTES, { ...BOARD, now: undefined, agents: [odd, DONE] }, ['Nova 7.1', 'no price', 'at least $0.061']],
  ]
  for (const surface of SURFACES) {
    for (const [routes, board, words] of cases) {
      Object.assign(state, { routes, board })
      const ui = await $.ui.mount({ ...PANE, surface })
      for (const word of words) expect(await wordsOf(ui)).toContain(word)
      const [route, retry] = [await ui.find({ type: 'Button', key: surface === 'terminal' ? `route-${board === OFF ? 'auto' : 'off'}` : 'route' }), await ui.find({ type: 'Button', key: 'retry' })]
      expect(route?.text?.toLowerCase()).toBe(board === OFF ? 'turn routing on' : 'turn routing off')
      expect(!!retry).toBe(routes === resting)
      await ui.unmount()
    }
  }
  expect(timers.filter(({ ms }) => ms === 1000)).toEqual([])
})

test('a press opens what more there is to say of an agent, on every surface', async ($, on) => {
  const state: Record<string, unknown> = { routes: ROUTES, board: BOARD }
  holding(on, state)
  for (const surface of SURFACES) {
    state.unfolded = undefined
    const ui = await $.ui.mount({ ...PANE, surface })
    expect(await wordsOf(ui)).not.toContain('Now: Reading src')
    await ui.press({ key: surface === 'terminal' || surface === 'desktop' ? 'agent-a2' : 'details' })
    await ui.redraw()
    expect(await wordsOf(ui)).toContain('Now: Reading src')
    await ui.unmount()
  }
})

test('after many agents each surface folds the earlier ones by the hour, a press opens them, and another puts the failed away', async ($, on) => {
  const [now, hour] = [Date.now(), 3_600_000]
  const row = (id: string, ago: number, more = {}): object => ({ ...DONE, id, name: `task ${id}`, started: now - ago - 1000, ms: 1000, ...more })
  const at = new Date(now - 5 * hour).setMinutes(0, 0, 0)
  const past = { at, status: 'completed', model: 'sonnet', count: 1, usd: 1 }
  const agents = [...Array.from({ length: 28 }, (_, one) => row(`d${one}`, one * 600_000)), row('bad', 5 * hour, { status: 'failed' })]
  const state: Record<string, unknown> = { routes: ROUTES, board: { ...BOARD, now: undefined, agents, past: [past] }, gone: [{ row: row('old', 5 * hour), past }] }
  holding(on, state)
  for (const surface of SURFACES) {
    state.unfolded = undefined
    const ui = await $.ui.mount({ ...PANE, surface })
    expect(await wordsOf(ui)).not.toContain('task old')
    await ui.press({ key: `hour-${at}` })
    await ui.redraw()
    expect(await wordsOf(ui)).toContain('task old')
    await ui.press({ key: 'seen' })
    await ui.redraw()
    expect(await ui.find({ type: 'Button', key: 'seen' })).toBe(undefined)
    await ui.unmount()
  }
})

test('a minimized pane in the desktop app is one line', async ($, on) => {
  holding(on, { routes: ROUTES, board: BOARD })
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop', props: { ...PANE.props, bodyColumns: 28, placement: 'widget' } })
  expect(plainly((await ui.find({ type: 'Text' }))?.text)).toContain('1 failed · 1 working · $0.063 est.')
  expect(await ui.find({ type: 'Button' })).toBe(undefined)
  await ui.unmount()
})

test('the pane draws in 40 columns, in 6 rows, and in ASCII', async ($, on) => {
  holding(on, { routes: { ...ROUTES, plain: true }, board: BOARD, look: LADDER })
  for (const [bodyColumns, bodyRows] of [[40, 40], [40, 6], [100, 6]] as const) {
    const ui = await $.ui.mount({ ...PANE, surface: 'terminal', props: { ...PANE.props, bodyColumns, scroll: { offset: 0, bodyRows } } })
    const words = await wordsOf(ui)
    for (const word of ['1 working', '1 failed', 'write the parser', 'find the callers']) expect(words).toContain(word)
    expect(words).toMatch(/^[\x20-\x7e\n]*$/)
    expect((await ui.findAll({ type: 'Client' })).length).toBe(bodyRows === 40 ? 1 : 0) // the ladder, where it has room
    await ui.unmount()
  }
})

// A test has five seconds, which one for all the looks can take on a slow machine.
for (const name of Object.keys(LOOKS)) test(`the look ${name} draws on every surface, with none to many agents, in a wide and a narrow pane`, async ($, on) => {
  const MODELS = ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6', 'claude-fable-5-2', 'claude-nova-7-1']
  const board = (count: number): object => ({ ...BOARD, agents: Array.from({ length: count }, (_, at) => ({ ...(at % 3 ? DONE : at % 2 ? FAILED : WORKING), id: `a${at}`, name: `task ${at}`, model: MODELS[at % 5], call: at % 4 ? undefined : 't1' })) })
  const state: Record<string, unknown> = { routes: ROUTES }
  const failures: string[] = [] // the pane then has the list alone, with nothing missing that is asked for below
  on('ui.log', (_, { text }) => { failures.push(text); return { value: undefined } })
  holding(on, state)
  state.look = { on: name, over: [FIRST] }
  for (const count of [0, 1, 5, 25]) {
    state.board = board(count)
    for (const surface of SURFACES) {
      for (const [bodyColumns, bodyRows] of [[28, 12], [60, 40], [110, 60]] as const) {
        const ui = await $.ui.mount({ ...PANE, surface, props: { ...PANE.props, bodyColumns, scroll: { offset: 0, bodyRows } } })
        expect((await ui.findAll({ type: 'Button' })).map(({ key }: { key?: string }) => key)).toContain(surface === 'terminal' ? `look-${name}` : 'look')
        expect(await wordsOf(ui)).toContain(count ? 'working' : 'No agent')
        expect([name, count, surface, bodyColumns, failures.splice(0)]).toEqual([name, count, surface, bodyColumns, []])
        await ui.unmount()
      }
    }
  }
})

test('the tide draws on every surface with a night left out, failed and stopped agents, and one that has just started, ended or failed', async ($, on) => {
  const [now, minute, hour] = [Date.now(), 60_000, 3_600_000]
  const ended = (id: string, model: string, ago: number, ms: number, status = 'completed') => ({ ...DONE, id, name: `task ${id}`, model, status, started: now - ago, ms })
  const old = [ended('b1', 'claude-opus-5-6', 30 * hour, 5 * hour), ended('b2', 'claude-fable-5-2', 28 * hour, hour, 'failed'), ended('b3', 'claude-haiku-5-5', 27 * hour, hour, 'killed'), ended('b4', 'claude-opus-5-6', 2 * hour, hour)]
  const works = { ...WORKING, id: 'b5', model: 'claude-sonnet-5-6', call: undefined, started: now - 20 * minute }
  const last = { rest: works, start: { ...WORKING, id: 'b6', started: now - 100 }, end: ended('b7', 'claude-opus-5-6', minute, minute - 100), fail: ended('b8', 'claude-opus-5-6', minute, minute - 100, 'failed') }
  const state: Record<string, unknown> = { look: { on: 'tide', over: [FIRST] } }
  holding(on, state)
  for (const colorless of [undefined, true]) {
    state.routes = { ...ROUTES, ...(colorless ? { colorless } : {}) }
    for (const one of Object.values(last)) {
      state.board = { ...BOARD, now, agents: [...old, works, ...(one === works ? [] : [one])] }
      for (const surface of SURFACES) {
        for (const [bodyColumns, bodyRows] of [[28, 60], [60, 40], [110, 60]] as const) {
          const ui = await $.ui.mount({ ...PANE, surface, props: { ...PANE.props, bodyColumns, scroll: { offset: 0, bodyRows } } })
          const words = await wordsOf(ui)
          expect(words).toContain('working')
          if (surface === 'terminal') expect(await ui.findAll({ type: 'Client' })).toHaveLength(1)
          else expect(words).toContain('At most 2 agents at once')
          await ui.unmount()
        }
      }
    }
  }
})

test('the ladder moves while an agent works, and stands still under reduced motion', async ($, on) => {
  holding(on, { routes: ROUTES, board: BOARD, look: LADDER })
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  const ladder = async (): Promise<string> => (await ui.find({ type: 'Box', in: 'ladder' }))?.text ?? ''
  const first = await ladder()
  expect(plainly(first)).toContain('▃ Sonnet')
  await ui.advance(170)
  expect(await ladder()).not.toBe(first)
  await ui.setMotionReduced(true)
  const still = await ladder()
  await ui.advance(800)
  expect(await ladder()).toBe(still)
  expect(still).not.toContain('━')
  await ui.unmount()
})

test('the status line, an agent\'s row and an answer draw', async ($, on) => {
  holding(on, { routes: ROUTES, board: BOARD })
  let label = ''
  on('ui.render', ($, e: any) => { label = e.props.label; return $.ui.resolve(e).Text({ children: label ?? '' }) })
  const line = await $.ui.mount({ plugin: 'model-router', component: 'StatusLine', surface: 'terminal', props: { text: null, isManaged: false, isWorking: false, maxRows: 3, columns: 100 } as any })
  expect(await wordsOf(line)).toContain('▁▃▅▇ routing on · 1 working · 1 failed · $0.063 est.')
  await line.unmount()
  const row = await $.ui.mount({ plugin: 'model-router', component: 'AgentRow', surface: 'terminal', props: { id: 'a2', type: 'Explore', status: 'running', description: 'find the callers',
    label: 'find the callers', model: 'claude-haiku-5-5', startTime: NOW, rowIds: ['a2'], columns: 100, isHidden: false } as any })
  expect(plainly(label)).toBe('▁ Haiku 5.5 · find the callers')
  await row.unmount()
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ plugin: 'model-router', component: 'CommandOutput', surface, props: { command: 'model-router', args: 'models', text: 'model-router: **Routing is on**.\n\n| Model | Status |\n| :- | :- |\n| opus | in use |', isErrored: false } as any })
    expect((await ui.find({ type: surface === 'terminal' ? 'Text' : 'Markdown', text: /Routing is on/ }))?.text).toContain('Routing is on')
    if (surface === 'terminal') expect((await ui.find({ type: 'Text', text: /Opus/ }))?.text).toBe('▅\u00a0Opus')
    await ui.unmount()
  }
})

test('the line above the prompt offers the pane on every surface once a person is there, and its button opens it', async ($, on) => {
  const clock = mock.clock(on)
  mock.store(on)
  on('session.attach', () => ({ clientId: 'one' }) as any)
  on('session.info', () => ({ value: { isInteractive: true, isScreenReader: false } }) as any)
  for (const event of ['state.get', 'state.set', 'ui.log', 'ui.invalidate'] as const) on(event, () => ({ value: { version: 1 } }) as any)
  const panes: { id: string; isPlaced: boolean }[] = []
  on('ui.panes', () => ({ value: panes }) as any)
  let opened = 0
  on('ui.open', (_: unknown, e: { id: string }) => {
    opened += 1
    panes.splice(0, 1, { id: e.id, isPlaced: opened > 1 })
    return { value: opened > 1 ? { isPlaced: true } : { isPlaced: false, reason: 'unasked below 144 columns (100 now)' } }
  })
  const band = (surface: typeof SURFACES[number]) => $.ui.mount({ plugin: 'model-router', component: 'AbovePrompt', surface, viewport: { columns: 100, rows: 30, isFullscreen: false },
    props: { hasSurvey: false, isCollapsed: false, isWorking: false, maxRows: 10, bodyColumns: 95, scroll: { offset: 0, bodyRows: 10 }, view: {} } } as any)
  await $.session.attach({} as any)
  await clock.advance(1)
  for (const surface of SURFACES) {
    const ui = await band(surface)
    expect(await wordsOf(ui)).toContain('Model Router')
    expect((await ui.find({ type: 'Button', key: 'view' }))?.text).toBe(surface === 'terminal' ? 'open the pane' : 'Open the pane')
    expect((await wordsOf(ui)).includes('Ctrl+X, Tab, Enter')).toBe(surface === 'terminal')
    if (surface === 'mobile') await ui.press({ key: 'view' })
    await ui.unmount()
  }
  expect(opened).toBe(2)
})
