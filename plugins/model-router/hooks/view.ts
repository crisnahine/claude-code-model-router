import type { EngineInterface, PluginState, RenderElement, RenderInput } from 'claude-code'

// Draws the routing for the person: a line under each Agent call and the /model-router view pane.
// Nothing here routes a call, and none of its text reaches the model.

export const PANE = 'model-router'
const ROUTES = { plugin: 'model-router', key: 'routes' } as const
const BOARD = { plugin: 'model-router', key: 'board' } as const
const TICK_MS = 2000
// Set while the person has closed the pane, so a new session leaves it closed.
const CLOSED = 'view-closed'
const KEPT_AGENTS = 30
const KEPT_OLD = 100
// A pane narrower than this stacks each agent on two lines.
const WIDE = 84

type Routes = PluginState['model-router']['routes']
type Route = Routes['routes'][string]
type Board = PluginState['model-router']['board']
type Agent = Board['agents'][number]
type Tokens = NonNullable<Agent['tokens']>[number]
export type Gauge = NonNullable<Board['delegation']>
export type Part = { text: string; color?: string; dim?: true; bold?: true }
export type Line = Part[] | { label: string; value: number; max: number; text: string; color: string }
// `bars` draws on a terminal, `dots` where a face may lack block characters, `plain` where only ASCII draws.
export type Look = 'bars' | 'dots' | 'plain'
type Listed = Awaited<ReturnType<EngineInterface['agent']['list']>>[number]
// What the mod keeps between draws: the Agent call of each agent, the delegation count, and what the atoms last held.
export type Desk = {
  calls: Map<string, string>
  seen: Map<string, Agent>
  gauge: () => Gauge | undefined
  routing: () => boolean | undefined
  sent: Record<string, string>
  plain?: boolean
  cleared?: boolean // the conversation was cleared, so the last board is another conversation's
  old?: Set<string> // the agents of cleared conversations, which Claude Code lists for a while after they end
  agentless?: boolean // the main session can't start an agent, so no refusal can come
  open?: boolean
  tick?: { cancel: () => void }
}

// One color and one mark per family, the same in the row and the pane; the name always sits beside them.
type Family = 'haiku' | 'sonnet' | 'opus' | 'fable'
const FAMILIES: Readonly<Record<Family, { name: string; color: string; bar: string; plain: string }>> = {
  haiku: { name: 'Haiku', color: 'planMode', bar: '▁', plain: '.' },
  sonnet: { name: 'Sonnet', color: 'suggestion', bar: '▃', plain: 'o' },
  opus: { name: 'Opus', color: 'claude', bar: '▅', plain: 'O' },
  fable: { name: 'Fable', color: 'autoAccept', bar: '▇', plain: '@' },
}
type State = 'running' | 'done' | 'failed' | 'stopped' | 'idle' | 'ended'
const STATES: Readonly<Record<State, { word: string; mark: string; plain: string; color?: string }>> = {
  running: { word: 'running', mark: '●', plain: '*', color: 'success' },
  done: { word: 'done', mark: '✓', plain: '+' },
  failed: { word: 'failed', mark: '✗', plain: 'x', color: 'error' },
  stopped: { word: 'stopped', mark: '■', plain: '#', color: 'warning' },
  idle: { word: 'idle', mark: '○', plain: '-' },
  ended: { word: 'ended', mark: '○', plain: '-' },
}
// USD per million tokens at list price: input, output, cache read, five-minute cache write, one-hour cache write.
// A key is one model version, or ends in -* for every other version of a family; a version with no key has no price.
export const PRICES: Readonly<Record<string, readonly number[]>> = {
  'claude-fable-5-2': [8, 40, 0.2, 10, 16],
  'claude-fable-5-1': [10, 50, 0.25, 12.5, 20],
  'claude-fable-5': [10, 50, 1, 12.5, 20],
  'claude-mythos-5-2': [8, 40, 0.2, 10, 16],
  'claude-mythos-5-1': [10, 50, 0.25, 12.5, 20],
  'claude-mythos-5': [10, 50, 1, 12.5, 20],
  'claude-opus-5-6': [4, 20, 0.2, 5, 8],
  'claude-opus-5-5': [4, 20, 0.2, 5, 8],
  'claude-opus-5': [5, 25, 0.5, 6.25, 10],
  'claude-opus-4-1': [15, 75, 1.5, 18.75, 30],
  'claude-opus-4-0': [15, 75, 1.5, 18.75, 30],
  'claude-opus-4': [15, 75, 1.5, 18.75, 30],
  'claude-opus-4-*': [5, 25, 0.5, 6.25, 10],
  'claude-sonnet-5-6': [2, 10, 0.1, 2.5, 4],
  'claude-sonnet-5-5': [2, 10, 0.1, 2.5, 4],
  'claude-sonnet-5': [2, 10, 0.2, 2.5, 4],
  'claude-sonnet-4-*': [3, 15, 0.3, 3.75, 6],
  'claude-sonnet-4': [3, 15, 0.3, 3.75, 6],
  'claude-haiku-4-5': [1, 5, 0.1, 1.25, 2],
}
// Priced by the size of each request, which an agent's totals can't tell, so no session on one gets an estimate.
export const TIERED: readonly string[] = ['claude-haiku-5-5']
// Each TIERED model's rates on its shortest prompts, the least any of its requests lists at.
export const LEAST: Readonly<Record<string, readonly number[]>> = { 'claude-haiku-5-5': [0.1, 0.5, 0.01, 0.125, 0.2] }

// A model's name can come from a repository's settings, so only a short plain one is drawn, as the status text does.
const PLAIN_NAME = /^[A-Za-z0-9._:/@[\]-]{1,100}$/
const WORD = /^[a-z]{1,12}$/
const plainName = (value: unknown): string | undefined => typeof value === 'string' && PLAIN_NAME.test(value) ? value : undefined
const word = (value: unknown): string | undefined => typeof value === 'string' && WORD.test(value) ? value : undefined
// A task's name is the model's own text: one line of it, with no control character, and no bidi or zero-width one to reorder or hide it.
const tidy = (text: string): string => text.replace(/\p{Cf}+/gu, '').replace(/[\u0000-\u001f\u007f-\u009f]+/g, ' ').trim().slice(0, 120)

const bare = (model: string): string => (model.toLowerCase().split('[')[0] ?? '').replace(/-\d{8}$/, '')

export function familyOf(model: string | undefined): Family | undefined {
  const name = (model ?? '').toLowerCase()
  if (name.includes('mythos')) return 'fable'
  return (['haiku', 'sonnet', 'opus', 'fable'] as const).find(family => name.includes(family))
}

// "Sonnet 5.5" for a full id, "Sonnet" for an alias, and the name as given for a model of no known family.
export function modelName(model: string): string {
  const family = familyOf(model)
  if (!family) return model
  const name = model.toLowerCase().includes('mythos') ? 'Mythos' : FAMILIES[family].name
  const version = /-(\d{1,2})(?:-(\d{1,2}))?$/.exec(bare(model))
  return version ? `${name} ${version[1]}${version[2] ? `.${version[2]}` : ''}` : name
}

export function chip(model: string, look: Look, dim = false): Part {
  const family = familyOf(model)
  const known = family ? FAMILIES[family] : undefined
  const mark = known ? (look === 'bars' ? known.bar : look === 'dots' ? '●' : known.plain) : look === 'plain' ? '?' : '◆'
  return { text: `${mark} ${modelName(model)}`, ...(known ? { color: known.color } : {}), ...(dim ? { dim: true } : {}) }
}

const dot = (look: Look): Part => ({ text: look === 'plain' ? ' | ' : ' · ', dim: true })
const arrow = (look: Look): Part => ({ text: look === 'plain' ? ' -> ' : ' → ', dim: true })

// The model a call runs on, with the one it left when the router moved it to another family.
function modelParts(route: Route | undefined, look: Look, runs?: string): Part[] {
  const model = runs ?? route?.model ?? route?.was
  if (!model) return []
  const was = route?.was
  const moved = !!was && (familyOf(was) ?? was) !== (familyOf(model) ?? model)
  return [...(moved ? [chip(was, look, true), arrow(look)] : []), chip(model, look)]
}

function detailParts(route: Route | undefined, look: Look, effort?: string): Part[] {
  const parts: Part[] = []
  for (const more of [effort ?? route?.effort, route?.level]) if (more) parts.push(...(parts.length ? [dot(look)] : []), { text: more })
  return parts
}

// The model, then the effort and the level.
function routeParts(route: Route | undefined, look: Look, runs?: string, effort?: string): Part[] {
  const model = modelParts(route, look, runs)
  const details = detailParts(route, look, effort)
  return model.length && details.length ? [...model, dot(look), ...details] : model
}

export function rowParts(route: Route | undefined, look: Look): Part[] {
  const parts = routeParts(route, look)
  return parts.length ? [{ text: '  ' }, ...parts] : []
}

export function money(usd: number): string {
  if (usd > 0 && usd < 0.001) return '<$0.001'
  return `$${usd.toFixed(usd >= 1 ? 2 : 3)}`
}

const grouped = (count: number): string => String(Math.round(count)).replace(/\B(?=(\d{3})+$)/g, ',')

function fit(text: string, width: number): string {
  if (text.length <= width) return text.padEnd(width)
  return width > 3 ? `${text.slice(0, width - 3)}...` : text.slice(0, width)
}

const size = (parts: readonly Part[]): number => parts.reduce((sum, part) => sum + part.text.length, 0)

function rates(model: string | undefined): readonly number[] | undefined {
  if (!model) return undefined
  const id = bare(model)
  if (TIERED.includes(id)) return undefined
  const family = Object.keys(PRICES).filter(key => key.endsWith('-*') && id.startsWith(key.slice(0, -1)))
    .sort((a, b) => b.length - a.length)[0]
  return PRICES[id] ?? (family ? PRICES[family] : undefined)
}

function listed(tokens: readonly Tokens[], rate: readonly number[]): number {
  const [input = 0, output = 0, read = 0, write = 0, writeHour = 0] = rate
  let usd = 0
  for (const one of tokens) {
    const written = one.cache_write ?? 0
    const hour = Math.max(0, Math.min(one.cache_write_1h ?? 0, written))
    usd += (one.input ?? 0) * input + (one.output ?? 0) * output + (one.cache_read ?? 0) * read + (written - hour) * write + hour * writeHour
  }
  return usd / 1e6
}

type Left = { running: number; unpriced: number; none: number }

// A web search or a surcharge only adds to Claude Code's figure for an agent's tokens at list price, so one below that
// figure, past rounding, is at other rates, such as a managed modelPricing table's.
function belowList(agent: Agent): boolean {
  if (agent.unpriced || typeof agent.usd !== 'number' || !agent.tokens?.length) return false
  let least = 0
  for (const one of agent.tokens) {
    const rate = rates(one.model) ?? LEAST[bare(one.model)]
    if (!rate) return false
    least += listed([one], rate)
  }
  return agent.usd < least * 0.995 - 1e-9
}

export const pricedBelowList = (agents: readonly Agent[]): boolean => agents.some(belowList)

// What the agents cost, as Claude Code estimates it, against their tokens at the session model's list price. An agent
// with an unknown price, or with no cost or tokens yet, is left out. With no list price for the session's model, or an
// agent Claude Code prices below list price, there is no answer, since the two sides would be at different rates.
export function saved(agents: readonly Agent[], session: string | undefined): { agents: number; cost: number; would: number; left: Left } | undefined {
  const rate = rates(session)
  if (!rate || !session || pricedBelowList(agents)) return undefined
  let cost = 0
  let would = 0
  let priced = 0
  const left: Left = { running: 0, unpriced: 0, none: 0 }
  for (const agent of agents) {
    if (agent.unpriced) left.unpriced++
    else if (typeof agent.usd !== 'number' || !agent.tokens?.length) left[stateOf(agent.status) === 'running' ? 'running' : 'none']++
    else {
      priced++
      cost += agent.usd
      would += agent.tokens.every(one => bare(one.model) === bare(session)) ? agent.usd : listed(agent.tokens, rate)
    }
  }
  return priced ? { agents: priced, cost, would, left } : undefined
}

function stateOf(status: string): State {
  if (status === 'completed') return 'done'
  if (status === 'failed') return 'failed'
  if (status === 'killed') return 'stopped'
  if (status === 'ended') return 'ended'
  return status === 'idle' || status === 'waiting' ? 'idle' : 'running'
}

function agentLines(agent: Agent, route: Route | undefined, width: number, look: Look): Part[][] {
  const state = STATES[stateOf(agent.status)]
  const tint = state.color ? { color: state.color } : { dim: true as const }
  const mark: Part = { text: look === 'plain' ? state.plain : state.mark, ...tint }
  const cost = typeof agent.usd === 'number' && agent.usd > 0 ? (agent.unpriced ? 'no price' : money(agent.usd)) : ''
  const model = agent.model ?? route?.model ?? route?.was
  const routed = routeParts(route, look, model, agent.effort)
  if (width >= WIDE) {
    const name = Math.max(12, width - 74)
    const gap = Math.max(1, 50 - size(routed))
    return [[mark, { text: ' ' }, { text: state.word.padEnd(9), ...tint }, { text: fit(agent.name, name) + '  ' },
      ...routed, { text: ' '.repeat(gap) + cost.padStart(10) }]]
  }
  // No surface but the terminal lines text up by spaces.
  if (look === 'dots') {
    return [[mark, { text: ` ${agent.name}`, bold: true }, dot(look), { text: state.word, ...tint }, ...(cost ? [dot(look), { text: cost }] : [])],
      ...(routed.length ? [[{ text: '  ' }, ...routed]] : [])]
  }
  const right: Part[] = [{ text: state.word, ...tint }, ...(cost ? [{ text: `  ${cost}` }] : [])]
  const first: Part[] = [mark, { text: ` ${fit(agent.name, Math.max(8, width - 3 - size(right)))} `, bold: true }, ...right]
  if (!routed.length) return [first]
  if (size(routed) + 2 <= width) return [first, [{ text: '  ' }, ...routed]]
  return [first, [{ text: '  ' }, ...modelParts(route, look, model)], [{ text: '  ' }, ...detailParts(route, look, agent.effort)]]
}

// The delegation mode, and what to say of it when no count is running toward a refusal.
function delegationSaid(gauge: Gauge | undefined): { mode: string; said?: Part } {
  if (!gauge) return { mode: 'not in force', said: { text: 'This session is not asked to hand work to agents.', dim: true } }
  if (!gauge.strict) return { mode: 'on', said: { text: 'A note asks for agents. No call is refused.', dim: true } }
  if (gauge.lifted) return { mode: 'strict', said: { text: 'Refusals are off until an agent starts or the turn ends.', color: 'warning' } }
  if (gauge.bar === undefined) return { mode: 'strict', said: { text: 'No count is running.', dim: true } }
  if (gauge.moved >= gauge.bar) return { mode: 'strict', said: { text: "Refusing the main session's own work until it starts an agent.", color: 'warning' } }
  return { mode: 'strict' }
}

function bar(value: number, max: number, cells: number, color: string, look: Look): Part[] {
  const full = Math.min(cells, Math.round(cells * value / max))
  const [on, off] = look === 'plain' ? ['#', '-'] : ['█', '░']
  return [{ text: on.repeat(full), color }, { text: off.repeat(cells - full), dim: true }]
}

const near = (gauge: Gauge): string => gauge.bar !== undefined && gauge.moved / gauge.bar >= 0.75 ? 'warning' : 'success'

function delegationLines(gauge: Gauge | undefined, width: number, look: Look): Line[] {
  const { mode, said } = delegationSaid(gauge)
  const head: Part[] = [{ text: 'DELEGATION', bold: true }, { text: `  ${mode}`, dim: true }]
  if (said || !gauge || gauge.bar === undefined) return [head, ...(said ? [[said]] : [])]
  const text = `${grouped(gauge.moved)} of ${grouped(gauge.bar)} characters before a refusal`
  return [head, { label: "The main session's own work", value: gauge.moved, max: gauge.bar, text, color: near(gauge) },
    // Off the terminal the surface's own progress element carries the text.
    ...(look !== 'dots' && width < text.length + 24 ? [[{ text, dim: true }] as Part[]] : [])]
}

// The delegation count and the saving on as few lines as they take, for a pane with little room.
function shortLines(board: Board, gauge: Gauge | undefined, width: number, look: Look): Part[][] {
  const out: Part[][] = []
  const { mode, said } = delegationSaid(gauge)
  const head: Part[] = [{ text: 'DELEGATION', bold: true }, { text: `  ${mode}`, dim: true }]
  if (said || !gauge || gauge.bar === undefined) {
    const one = said ? [...head, { text: '  ' }, said] : head
    out.push(...(said && size(one) > width ? [head, [said]] : [one]))
  } else {
    const tail = ` ${Math.round(100 * gauge.moved / gauge.bar)}% of ${grouped(gauge.bar)} characters`
    const beside = size(head) + 2 + 8 + tail.length <= width
    const cells = Math.max(8, Math.min(16, width - tail.length - (beside ? size(head) + 2 : 0)))
    const meter = [...bar(gauge.moved, gauge.bar, cells, near(gauge), look), { text: tail }]
    out.push(...(beside ? [[...head, { text: '  ' }, ...meter]] : [head, meter]))
  }
  const label: Part = { text: 'estimate against list price', dim: true }
  const sum = saved(board.agents, board.model)
  const why = board.model && !rates(board.model) ? "no estimate: no list price for the session's model"
    : pricedBelowList(board.agents) ? 'no estimate: costs are below list price' : 'no estimate yet'
  if (!sum || !board.model) return [...out, [{ text: 'SAVED', bold: true }, { text: `  ${why}`, dim: true }]]
  const gain = sum.would - sum.cost
  const line: Part[] = [{ text: 'SAVED', bold: true }, { text: '  ' },
    gain >= 0 ? { text: money(gain), color: 'success', bold: true } : { text: money(-gain), color: 'warning', bold: true },
    { text: ` ${gain >= 0 ? 'less' : 'more'} than on ` }, chip(board.model, look)]
  return [...out, ...(size(line) + 3 + label.text.length <= width ? [[...line, dot(look), label]] : [line, [label]])]
}

function savedLines(board: Board, look: Look): Part[][] {
  const head: Part[] = [{ text: 'SAVED', bold: true }, { text: '  estimate against list price', dim: true }]
  const sum = saved(board.agents, board.model)
  if (!sum || !board.model) {
    const why = board.model && !rates(board.model) ? "the session's model has no list price here" : !board.agents.length ? 'no agent has run yet'
      : !board.model ? "the session's model is not known yet"
        : pricedBelowList(board.agents) ? 'Claude Code prices an agent below list price, as a managed modelPricing table does' : 'no agent has a cost yet'
    return [head, [{ text: `No estimate: ${why}.`, dim: true }]]
  }
  const gain = sum.would - sum.cost
  const many = `${sum.agents} agent${sum.agents === 1 ? '' : 's'}`
  const first: Part[] = [gain >= 0 ? { text: money(gain), color: 'success', bold: true } : { text: money(-gain), color: 'warning', bold: true },
    { text: ` ${gain >= 0 ? 'less' : 'more'} than on the session's ` }, chip(board.model, look)]
  const second: Part[][] = [[{ text: `${many} cost ${money(sum.cost)}.`, dim: true }],
    [{ text: `On ${modelName(board.model)} their tokens list at ${money(sum.would)}.`, dim: true }]]
  const { running, unpriced, none } = sum.left
  const out = [running && `${running} running`, unpriced && `${unpriced} with no known price`, none && `${none} with no cost or tokens`].filter(Boolean)
  const left: Part[][] = out.length ? [[{ text: `Left out: ${out.join(', ')}.`, dim: true }]] : []
  return [head, first, ...second, ...left]
}

// The pane's lines, top to bottom. `rows` is how many the body has, when the surface says.
export function paneLines(view: Routes | undefined, board: Board | undefined, width: number, look: Look, rows?: number): Line[] {
  const desk: Board = board ?? { agents: [] }
  const routing = desk.routing === false ? 'off' : 'auto'
  const gauge = routing === 'off' ? undefined : desk.delegation
  const top: Part[][] = [[{ text: 'Routing ', dim: true }, { text: routing, ...(routing === 'off' ? { color: 'warning' } : {}) }]]
  if (view?.cap) top.push([{ text: 'cap ', dim: true }, chip(view.cap, look)])
  if (view?.floor) top.push([{ text: 'floor ', dim: true }, chip(view.floor, look)])
  const session = desk.model ?? view?.session?.model
  // The effort is the last request's, so it says nothing of a model switched to since.
  const [now, then] = [familyOf(session), familyOf(view?.session?.model)]
  const switched = !!now && !!then && now !== then
  if (session) {
    top.push([{ text: 'session ', dim: true }, chip(session, look),
      ...(view?.session?.effort && !switched ? [{ text: ` at ${view.session.effort}` }] : [])])
  }
  const lines: Line[] = []
  let line: Part[] = []
  for (const group of top) {
    if (line.length && size(line) + 3 + size(group) > width) {
      lines.push(line)
      line = []
    }
    line = line.length ? [...line, dot(look), ...group] : [...group]
  }
  lines.push(line, [])
  const agents = desk.agents
  const running = agents.filter(agent => stateOf(agent.status) === 'running').length
  const failed = agents.filter(agent => stateOf(agent.status) === 'failed').length
  const counts = [`${agents.length}`, ...(running ? [`${running} running`] : []), ...(failed ? [`${failed} failed`] : [])]
  const header: Part[] = [{ text: 'AGENTS', bold: true }, { text: `  ${counts.join(look === 'plain' ? ' | ' : ' · ')}`, dim: true }]
  const costed = agents.some(agent => typeof agent.usd === 'number' && agent.usd > 0)
  const each = width >= WIDE ? 1 : 2
  const listed = (room: number): Part[][] => {
    const some = agents.slice(-Math.max(1, room))
    const earlier = agents.length - some.length
    return [...(agents.length ? [] : [[{ text: 'No agent has run in this session yet.', dim: true } as Part]]),
      ...(earlier ? [[{ text: `${earlier} earlier agent${earlier === 1 ? '' : 's'} not shown`, dim: true } as Part]] : []),
      ...some.flatMap(agent => agentLines(agent, agent.call ? view?.routes?.[agent.call] : undefined, width, look))]
  }
  // How many of the newest agents fit in `left` rows, with one kept for the line that counts the rest.
  const fitting = (left: number): number => {
    let used = 0
    for (const [n, agent] of [...agents].reverse().entries()) {
      used += agentLines(agent, agent.call ? view?.routes?.[agent.call] : undefined, width, look).length
      if (used + (n + 1 < agents.length ? 1 : 0) > left) return n
    }
    return agents.length
  }
  // A pane with few rows, such as one drawn above the prompt, leads with the count and the saving, then its newest agents.
  if (rows !== undefined && rows < 22) {
    lines.pop()
    lines.push(...shortLines(desk, gauge, width, look))
    const note = "costs are Claude Code's estimates"
    const noted = costed && size(header) + 3 + note.length <= width
    lines.push(noted ? [...header, dot(look), { text: note, dim: true }] : header)
    const footer = costed && !noted ? 1 : 0
    lines.push(...listed(fitting(rows - lines.length - footer)))
    if (footer) lines.push([{ text: "Each cost is Claude Code's estimate.", dim: true }])
    return lines
  }
  lines.push(header, ...listed(Math.max(3, Math.floor(((rows ?? 36) - 13) / each))))
  if (costed) lines.push([{ text: "Each cost is Claude Code's estimate.", dim: true }])
  lines.push([], ...delegationLines(gauge, width, look), [], ...savedLines(desk, look), [],
    [{ text: '/model-router view closes this', dim: true }])
  return lines
}

function tokensOf(usage: Listed['usage']): Tokens[] {
  return (usage ?? []).map(one => ({
    model: one.model,
    input: one.input_tokens ?? 0,
    output: one.output_tokens ?? 0,
    cache_read: one.cache_read_input_tokens ?? 0,
    cache_write: one.cache_creation_input_tokens ?? 0,
    ...(one.ephemeral_1h_input_tokens ? { cache_write_1h: one.ephemeral_1h_input_tokens } : {}),
  }))
}

function rowOf(agent: Listed, call: string | undefined): Agent {
  const runs = plainName(agent.lastRequest?.model ?? agent.model)
  const effort = word(agent.lastRequest?.effort ?? agent.effort)
  const tokens = tokensOf(agent.usage)
  return {
    id: agent.id,
    name: tidy(agent.description || agent.label || agent.type),
    status: agent.status,
    ...(call ? { call } : {}),
    ...(runs ? { model: runs } : {}),
    ...(effort ? { effort } : {}),
    ...(typeof agent.cost?.usd === 'number' ? { usd: agent.cost.usd } : {}),
    ...(agent.cost?.hasUnknownPrice ? { unpriced: true as const } : {}),
    ...(tokens.length ? { tokens } : {}),
  }
}

function keep(desk: Pick<Desk, 'seen'>, row: Agent): void {
  desk.seen.set(row.id, row)
  for (const id of desk.seen.keys()) {
    if (desk.seen.size <= KEPT_AGENTS) break
    desk.seen.delete(id)
  }
}

// An agent this mod started: Claude Code stops listing an agent soon after it ends, so the pane keeps its own list.
export function began(desk: Desk, id: string, call: string | undefined, name: string): void {
  if (!desk.seen.has(id)) keep(desk, { id, name: tidy(name) || id, status: 'running', ...(call ? { call } : {}) })
}

// What Claude Code keeps for an agent as one of its turns ends, read from the figures the usage row is built from.
export function noted(desk: Desk, id: string, listed: { figures?: object; ran?: object } | undefined, done: boolean): void {
  const before = desk.seen.get(id)
  if (!before) return
  const figures = listed?.figures as { models?: Listed['usage']; cost?: { usd?: unknown; hasUnknownPrice?: unknown } } | undefined
  const ran = listed?.ran as { model?: unknown; effort?: unknown } | undefined
  const tokens = tokensOf(figures?.models)
  keep(desk, {
    ...before,
    ...(done ? { status: 'completed' } : {}),
    ...(plainName(ran?.model) ? { model: plainName(ran?.model) } : {}),
    ...(word(ran?.effort) ? { effort: word(ran?.effort) } : {}),
    ...(typeof figures?.cost?.usd === 'number' ? { usd: figures.cost.usd } : {}),
    ...(figures?.cost?.hasUnknownPrice ? { unpriced: true as const } : {}),
    ...(tokens.length ? { tokens } : {}),
  })
}

export function forget(desk: Desk): void {
  desk.old = new Set([...(desk.old ?? []), ...desk.seen.keys()].slice(-KEPT_OLD))
  desk.seen.clear()
  desk.sent = {}
  desk.cleared = true
}

// The session's agents as the pane draws them, oldest first: the ones Claude Code lists now over the ones this mod saw
// start, and over `prior`, the last board, which outlives a reload of the mod.
export function boardOf(agents: readonly Listed[], desk: Pick<Desk, 'calls' | 'gauge' | 'routing' | 'seen' | 'agentless' | 'old'>, model: string | undefined,
  prior: Board | undefined): Board {
  const earlier = (prior?.agents ?? []).filter(row => !desk.seen.has(row.id) && !desk.old?.has(row.id))
  if (earlier.length) {
    // The last board's rows go before any agent seen to start since the reload.
    const since = [...desk.seen.values()]
    desk.seen.clear()
    for (const row of [...earlier, ...since]) keep(desk, row)
  }
  const live = new Set(agents.map(agent => agent.id))
  for (const agent of [...agents].sort((a, b) => a.startTime - b.startTime)) {
    const before = desk.seen.get(agent.id)
    if (!before && desk.old?.has(agent.id) && stateOf(agent.status) !== 'running') continue
    const row = rowOf(agent, desk.calls.get(agent.id) ?? before?.call)
    if (before) desk.seen.set(agent.id, { ...before, ...row })
    else keep(desk, row)
  }
  // One that left the list while it ran has ended, and how is not known.
  const rows = [...desk.seen.values()].map(row => live.has(row.id) || stateOf(row.status) !== 'running' ? row : { ...row, status: 'ended' })
  const routing = desk.routing()
  // With routing off, or no agent able to start, no call is refused, so there is no count to show.
  const gauge = routing === false || desk.agentless ? undefined : desk.gauge()
  return { ...(model ? { model } : {}), ...(routing === undefined ? {} : { routing }), ...(gauge ? { delegation: gauge } : {}), agents: rows }
}

function lookOf(e: { surface?: string }, view: Routes | undefined): Look {
  if (e.surface !== undefined && e.surface !== 'terminal') return 'dots'
  return view?.plain ? 'plain' : 'bars'
}

type Kit = ReturnType<EngineInterface['ui']['resolve']>

function textLine(kit: Kit, parts: readonly Part[]): RenderElement {
  return kit.Text({
    wrap: 'wrap',
    children: parts.length ? parts.map(part => kit.Text({
      ...(part.color ? { color: part.color } : {}),
      ...(part.dim ? { dimColor: true } : {}),
      ...(part.bold ? { bold: true } : {}),
      children: part.text,
    })) : ' ',
  })
}

function meter(line: Exclude<Line, Part[]>, width: number, look: Look): Part[] {
  const beside = width >= line.text.length + 24
  const cells = beside ? Math.min(24, width - line.text.length - 2) : Math.max(8, Math.min(40, width - 5))
  return [...bar(line.value, line.max, cells, line.color, look),
    { text: beside ? `  ${line.text}` : ` ${Math.round(100 * line.value / line.max)}%`.padStart(5) }]
}

// The Agent call's own row with the route's line under it; the row alone when no route is known or anything fails.
export async function drawRow($: EngineInterface, e: RenderInput<'ToolUse'>, node: RenderElement): Promise<RenderElement> {
  try {
    const view = (await $.state.get(ROUTES)).value
    const parts = rowParts(view?.routes?.[e.props.tool_use_id], lookOf(e, view))
    if (!parts.length) return node
    const kit = $.ui.resolve(e)
    return kit.Box({ flexDirection: 'column', children: [node, textLine(kit, parts)] })
  } catch {
    return node
  }
}

export async function drawPane($: EngineInterface, e: RenderInput<'Pane'>): Promise<RenderElement> {
  const kit = $.ui.resolve(e)
  const [view, board] = await Promise.all([$.state.get(ROUTES), $.state.get(BOARD)])
  const look = lookOf(e, view.value)
  const terminal = look !== 'dots'
  const width = Math.max(40, e.props.bodyColumns ?? e.viewport?.columns ?? 80)
  const lines = paneLines(view.value, board.value, terminal ? width - 2 : 60, look, e.props.scroll?.bodyRows)
  return kit.Box({
    flexDirection: 'column',
    paddingX: 1,
    children: lines.map(line => Array.isArray(line) ? textLine(kit, line)
      : terminal ? textLine(kit, meter(line, width - 2, look))
        : kit.Progress({ label: line.label, value: line.value, max: line.max, valueText: line.text, color: line.color })),
  })
}

// Whether only ASCII is sure to draw: a console with no Unicode face, or a locale that is not UTF-8.
async function plainTerminal($: EngineInterface): Promise<boolean> {
  try {
    const term = await $.env.get('TERM') ?? ''
    if (term === 'dumb' || term === 'linux') return true
    if ((await $.session.info()).platform === 'windows') return !(await $.env.get('WT_SESSION')) && !(await $.env.get('TERM_PROGRAM'))
    const locale = await $.env.get('LC_ALL') || await $.env.get('LC_CTYPE') || await $.env.get('LANG') || ''
    return !!locale && !/utf-?8/i.test(locale)
  } catch {
    return false
  }
}

// The value as text when it differs from what the atom last took, so an unchanged one redraws nothing. An atom that holds
// nothing takes it again: each session has its own, and a write just before a clear switches the session went to the old one.
function fresh(desk: Desk, key: string, value: Routes | Board, held: Routes | Board | undefined): string | undefined {
  const text = JSON.stringify(value)
  return held !== undefined && desk.sent[key] === text ? undefined : text
}

function routesOf(raw: unknown, plain: boolean): Routes | undefined {
  if (!raw || typeof raw !== 'object') return undefined
  const given = raw as { cap?: unknown; floor?: unknown; session?: unknown; routes?: unknown }
  const routes: Routes['routes'] = {}
  for (const [id, route] of Object.entries(given.routes && typeof given.routes === 'object' ? given.routes : {})) {
    if (!route || typeof route !== 'object') continue
    const one = route as Record<string, unknown>
    const [model, was, effort, level] = [plainName(one.model), plainName(one.was), word(one.effort), word(one.level)]
    routes[id] = { ...(model ? { model } : {}), ...(was ? { was } : {}), ...(effort ? { effort } : {}), ...(level ? { level } : {}) }
  }
  const session = given.session && typeof given.session === 'object' ? given.session as Record<string, unknown> : {}
  const cap = plainName(given.cap)
  const floor = plainName(given.floor)
  const model = plainName(session.model)
  const effort = word(session.effort)
  return { ...(cap ? { cap } : {}), ...(floor ? { floor } : {}), ...(model ? { session: { model, ...(effort ? { effort } : {}) } } : {}),
    ...(plain ? { plain: true as const } : {}), routes }
}

// The agents as they stand now, for an open pane. One list call, and a failure leaves the last board up.
export async function snapshot($: EngineInterface, desk: Desk): Promise<void> {
  try {
    const [agents, model, prior] = await Promise.all([$.agent.list(), $.session.model(), $.state.get(BOARD)])
    const board = boardOf(agents, desk, plainName(model), desk.cleared ? undefined : prior.value)
    const text = fresh(desk, 'board', board, prior.value)
    if (text === undefined) return
    await $.state.set(BOARD, board)
    desk.sent.board = text
    desk.cleared = false
  } catch {}
}

// The pane as Claude Code lists it: undefined while closed. One that waits undrawn on a narrow terminal has `isPlaced` false.
async function paneOf($: EngineInterface): Promise<{ isPlaced: boolean } | undefined> {
  return (await $.ui.panes()).find(pane => pane.id === PANE)
}

async function tick($: EngineInterface, desk: Desk): Promise<void> {
  try {
    const pane = await paneOf($)
    if (pane) return pane.isPlaced ? await snapshot($, desk) : undefined
  } catch {}
  stop(desk)
}

function stop(desk: Desk): void {
  desk.tick?.cancel()
  desk.tick = undefined
  desk.open = false
}

function watch($: EngineInterface, desk: Desk): void {
  desk.open = true
  desk.tick?.cancel()
  desk.tick = $.clock.every(TICK_MS, () => { tick($, desk).catch(() => {}) })
}

// Hands the drawings what the runtime's status answer says of this session's routes. Runs after the hook that asked.
export async function publish($: EngineInterface, desk: Desk, raw: unknown): Promise<void> {
  try {
    desk.plain ??= await plainTerminal($)
    const view = routesOf(raw, desk.plain)
    const text = view && fresh(desk, 'routes', view, (await $.state.get(ROUTES)).value)
    if (view && text !== undefined) {
      await $.state.set(ROUTES, view)
      desk.sent.routes = text
    }
    // A reload of the mod loses the timer of a pane that is still open.
    if (desk.open === undefined) {
      desk.open = (await $.ui.panes()).some(pane => pane.id === PANE)
      if (desk.open) watch($, desk)
    }
    if (desk.open && (await paneOf($))?.isPlaced) await snapshot($, desk)
  } catch {}
}

// A new session opens the pane unless the person closed it. Opened unasked, it waits undrawn on a narrow terminal.
export async function openAtStart($: EngineInterface, desk: Desk): Promise<void> {
  try {
    if (await $.store.get(CLOSED)) return
    const opened = await $.ui.open({ id: PANE, title: 'Model Router' })
    watch($, desk)
    if (opened.isPlaced) await snapshot($, desk)
  } catch {}
}

// The person closed the pane by hand.
export async function closedByHand($: EngineInterface, desk: Desk): Promise<void> {
  stop(desk)
  await keepClosed($, true)
}

// Whether the store holds the person's choice now: a write that can't take the store's lock in time saves nothing.
async function keepClosed($: EngineInterface, closed: boolean): Promise<boolean> {
  try {
    if (!!await $.store.get(CLOSED) === closed) return true
    if (closed) await $.store.set(CLOSED, true)
    else await $.store.delete(CLOSED)
    return true
  } catch {
    return false
  }
}

// /model-router view: closes the pane when it is drawn, else opens it, which draws one that waits. Answers the line the person reads.
export async function toggle($: EngineInterface, desk: Desk): Promise<string> {
  try {
    if ((await paneOf($))?.isPlaced) {
      await $.ui.close({ id: PANE })
      stop(desk)
      return await keepClosed($, true) ? 'Model Router view closed. New sessions start without it until you run /model-router view again.'
        : "Model Router view closed. New sessions still open it, since Claude Code couldn't save that."
    }
    await snapshot($, desk)
    const opened = await $.ui.open({ id: PANE, title: 'Model Router' })
    watch($, desk)
    const kept = await keepClosed($, false) ? '' : " New sessions still start without it, since Claude Code couldn't save that."
    return (opened.isPlaced ? 'Model Router view opened. Run /model-router view again to close it.'
      : `Model Router view is open and waits for room to draw: ${opened.reason}`) + kept
  } catch {
    return 'Model Router view cannot open here.'
  }
}
