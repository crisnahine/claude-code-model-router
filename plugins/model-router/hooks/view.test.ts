import { expect, test } from 'claude-code/testing'

// Run with `claude plugin test plugins/model-router`: Claude Code loads the mod and draws each surface's tree.
const ROUTES = { routes: { toolu_01: { model: 'sonnet', was: 'opus', effort: 'medium', level: 'standard' } } }
const SURFACES = ['terminal', 'desktop', 'vscode', 'mobile'] as const

test('the line under an Agent call draws on every surface', async ($, on) => {
  on('state.get', (_, e) => ({ value: { value: e.key === 'routes' ? ROUTES : undefined, version: 1 } }))
  on('ui.render', ($, e) => $.ui.resolve(e).Text({ children: 'Agent(find the call sites)' }))
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({
      plugin: 'model-router', component: 'ToolUse', surface,
      props: { tool_use_id: 'toolu_01', tool: 'Agent', input: {}, isRunning: true, isErrored: false, isInterrupted: false },
    })
    const line = await ui.find({ type: 'Text', text: /Sonnet/ })
    expect(line?.text).toBe(surface === 'terminal' ? '  ▅ Opus → ▃ Sonnet · medium · standard' : '  ● Opus → ● Sonnet · medium · standard')
    await ui.unmount()
  }
})

const SONNET = { model: 'claude-sonnet-5-5', input: 1_000_000, output: 100_000, cache_read: 0, cache_write: 0 }
const BOARD = {
  model: 'claude-opus-5-5', routing: true, delegation: { strict: true, moved: 46200, bar: 100000, lifted: false },
  agents: [
    { id: 'a1', name: 'write the parser', status: 'running', call: 'toolu_01', model: 'claude-sonnet-5-5', effort: 'medium', usd: 3, tokens: [SONNET] },
    { id: 'a2', name: 'review the diff', status: 'failed', model: 'claude-opus-5-5', effort: 'high' },
  ],
}
const PANE = {
  plugin: 'model-router', component: 'Pane', requestId: 'model-router',
  props: { title: 'Model Router', isFocused: false, bodyColumns: 48, placement: 'dock', scroll: { offset: 0, bodyRows: 36 }, view: {} },
} as const

test('the pane draws the agents, the count and the saving on every surface', async ($, on) => {
  on('state.get', (_, e) => ({ value: { value: e.key === 'routes' ? ROUTES : e.key === 'board' ? BOARD : undefined, version: 1 } }))
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ ...PANE, surface })
    const terminal = surface === 'terminal'
    expect((await ui.find({ type: 'Text', text: /write the parser/ }))?.text)
      .toMatch(terminal ? /^● write the parser +running {2}\$3\.00$/ : /^● write the parser · running · \$3\.00$/)
    expect((await ui.find({ type: 'Text', text: /Sonnet 5\.5/ }))?.text)
      .toBe(terminal ? '  ▅ Opus → ▃ Sonnet 5.5 · medium · standard' : '  ● Opus → ● Sonnet 5.5 · medium · standard')
    expect((await ui.find({ type: 'Text', text: /review the diff/ }))?.text).toMatch(terminal ? /^✗ review the diff +failed$/ : /^✗ review the diff · failed$/)
    expect((await ui.find({ type: 'Text', text: /less than on/ }))?.text).toBe(`$3.00 less than on the session's ${terminal ? '▅' : '●'} Opus 5.5`)
    // A terminal draws the count in characters; the other surfaces get their own progress element, with its label and text.
    const whole = (await ui.find({ type: 'Box' }))?.text ?? ''
    expect(/█+░+ +46%/.test(whole)).toBe(terminal)
    expect(whole.includes("The main session's own work 46,200 of 100,000 characters before a refusal")).toBe(!terminal)
    expect(whole.split('before a refusal').length).toBe(2)
    expect(whole.split('46,200 of 100,000').length).toBe(2)
    await ui.unmount()
  }
})

test('a pane with nothing to show says so on every surface', async ($, on) => {
  on('state.get', () => ({ value: { value: undefined, version: 0 } }))
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ ...PANE, surface })
    expect((await ui.find({ type: 'Text', text: /No agent/ }))?.text).toBe('No agent has run in this session yet.')
    expect((await ui.find({ type: 'Text', text: /No estimate/ }))?.text).toBe('No estimate: no agent has run yet.')
    await ui.unmount()
  }
})
