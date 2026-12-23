// The pane in a terminal: the sign and the count, the ladder, the agents, and what the person can do, each with the rows it takes.
import type { Elements, RenderElement } from 'claude-code'
import { countPart, counts, ESTIMATES, fitted, inOrder, isOff, isUnfolded, leadOf, moreOf, NO_AGENTS, notices, resting, runParts, sessionParts, statusParts, timeOf, total } from './facts'
import type { Shown } from './facts'
import { costOf, folded, ladderLines, ladderOf, modelOf, routeOf } from './ladder'
import type { Agent, Ladder } from './ladder'
import { chip, held, joined, modelName, money, ROUTE, sign, size, stateColor, stateMark, stateOf, styleOf, textOf } from './marks'
import type { Part } from './marks'
import { line } from './parts'

type Kit = Elements['terminal']
/** A part of the pane and the rows it takes. What unfolded lines add to an agent's is told apart: a press on one moves nothing else. */
type Block = { rows: number; drawn: RenderElement; unfolded?: number; isList?: true }

const LEAST = 9 // where not all agents have room, a pane with fewer rows than this has no buttons
const COUNTED = 3 // with fewer rows than this, Claude Code draws no line under a list that says how much more it holds
const NARROW = 52
const LEAST_WORDS = 6
// The list's cards keep a column at their left for the pointer's bar, and the list one at its right for the scrollbar; the rest lines up with both.
const [LEFT, BAR, RIGHT] = [2, 1, 3]

const WIDE = /[\u2e80-\ud7ff\uf900-\uffff]/g // letters of two cells
/** The rows a text takes in `room` cells. A word longer than a row goes on in the next. */
const rowsOf = (text: string, room: number): number => folded(text.replace(WIDE, 'xx'), room).reduce((sum, { length }) => sum + Math.max(1, Math.ceil(length / room)), 0)
const words = (kit: Kit, parts: readonly Part[], room: number): Block => ({ rows: rowsOf(textOf(parts), room), drawn: line(kit, parts, 'wrap') })
const quiet = (kit: Kit, text: string, room: number): Block => words(kit, [{ text, dim: true }], room)
const height = (blocks: readonly Block[], rowGap = 0): number => blocks.reduce((sum, { rows }) => sum + rows, rowGap * Math.max(0, blocks.length - 1))
const column = (kit: Kit, blocks: readonly Block[], paddingLeft = 0): Block => ({ rows: height(blocks), drawn: kit.Box({ flexDirection: 'column', paddingLeft, children: blocks.map(({ drawn }) => drawn) }) })

/** Two ends of one row: the left one gives way and wraps, and with next to no room it gets a row of its own. After a mark its next line starts under its first. */
function ends(kit: Kit, width: number, left: readonly Part[], right: readonly Part[], mark?: Part): Block {
  const room = width - 2 - Math.max(1, size(right)) - (mark ? size([mark]) + 1 : 0)
  if (room < LEAST_WORDS && !mark) return column(kit, [words(kit, left, width), words(kit, right, width)])
  const said = words(kit, left, room)
  return { rows: said.rows, drawn: kit.Box({ justifyContent: 'space-between', columnGap: 2, children: [
    kit.Box({ flexShrink: 1, columnGap: 1, children: [...(mark ? [kit.Box({ flexShrink: 0, children: line(kit, [mark]) })] : []), kit.Box({ flexShrink: 1, children: said.drawn })] }),
    kit.Box({ flexShrink: 0, children: line(kit, right) }),
  ] }) }
}

const countParts = (agents: readonly Agent[], shown: Shown): Part[] => joined(counts(agents, shown.board?.past).map(({ state, count }) => countPart(state, count, shown.look)), shown.look)

/** An agent's state in a word, where the mark alone would not say it. */
function statePart({ status }: Agent): Part[] {
  const state = stateOf(status)
  const color = stateColor(state)
  return state === 'done' || state === 'working' ? [] : [{ text: `${state}  `, ...(color ? { color } : { dim: true }) }]
}

/** An agent's time and cost, in columns. */
function figures(agent: Agent, now: number | undefined, isNarrow: boolean): Part[] {
  const cost = costOf(agent)
  return [{ text: timeOf(agent, now).padStart(isNarrow ? 0 : 7), dim: true }, ...(cost || !isNarrow ? [{ text: `  ${cost.padStart(isNarrow ? 0 : 8)}` }] : [])]
}

function markPart(agent: Agent, { view, look }: Shown): Part {
  const state = stateOf(agent.status)
  const color = stateColor(state) ?? styleOf(modelOf(agent, routeOf(view, agent)))?.color
  return { text: stateMark(state, look), ...(color ? { color } : {}) }
}

/** An agent as a press on it unfolds it. */
const agentBlock = (kit: Kit, agent: Agent, shown: Shown, width: number, own: readonly Block[], more: readonly Block[]): Block => ({
  rows: height(own), unfolded: height(more), drawn: kit.Button({ key: `agent-${agent.id}`, onPress: () => shown.acts.unfold(agent.id), children: kit.Box({ flexDirection: 'column', width, children: [...own, ...more].map(({ drawn }) => drawn) }) }),
})
const INSET = 2
const runs = (kit: Kit, agent: Agent, shown: Shown, width: number): Block => column(kit, [words(kit, runParts(agent, shown), width - INSET)], INSET)
const unfolded = (kit: Kit, agent: Agent, shown: Shown, width: number, inset = INSET): Block[] => (isUnfolded(agent, shown) ? moreOf(agent, shown).map(text => column(kit, [quiet(kit, text, width - inset)], inset)) : [])

function agentCard(kit: Kit, agent: Agent, shown: Shown, width: number): Block {
  const name = ends(kit, width, [{ text: agent.name, strong: true }], [...statePart(agent), ...figures(agent, shown.board?.now, width < NARROW)], markPart(agent, shown))
  return agentBlock(kit, agent, shown, width, [name, runs(kit, agent, shown, width)], unfolded(kit, agent, shown, width))
}

function agentRow(kit: Kit, agent: Agent, shown: Shown, width: number): Block {
  const model = modelOf(agent, routeOf(shown.view, agent))
  const widest = Math.max(...shown.board!.agents.map(one => modelName(modelOf(one, routeOf(shown.view, one)) ?? '').length))
  const on = model ? chip(model, shown.look) : []
  const room = { text: ' '.repeat(Math.max(0, widest + 2 - size(on))) }
  // The state comes first, so that each model stands under the next.
  const facts = width < NARROW ? [...on, room] : [...statePart(agent), ...on, room, { text: '  ' }, ...figures(agent, shown.board?.now, false)]
  const row = ends(kit, width, [{ text: agent.name }], facts, markPart(agent, shown))
  return agentBlock(kit, agent, shown, width, [row], isUnfolded(agent, shown) ? [runs(kit, agent, shown, width), ...unfolded(kit, agent, shown, width)] : [])
}

/** An agent for a screen reader: each state a word, and no clock, which would have the pane read out again. */
function spokenCard(kit: Kit, agent: Agent, shown: Shown, width: number): Block {
  const facts = [stateOf(agent.status), timeOf(agent, undefined), costOf(agent)].filter(Boolean).map((text): Part[] => [{ text }])
  return agentBlock(kit, agent, shown, width, [words(kit, joined([[{ text: agent.name, strong: true }], ...facts, runParts(agent, shown)], shown.look), width)], unfolded(kit, agent, shown, width, 0))
}

const HOW = 'Ctrl+X, then Tab to a button' // a click works at any time
const [BRACKETS, APART] = [4, 3] // the cells around a button's words, and between two buttons

/** With no letter as a hotkey: once a click has put the focus in the pane, it would take the first letter of the next prompt for a press.
 *  `isRow`: only those that have room in one row. */
function buttons(kit: Kit, shown: Shown, width: number, isRow = false): Block {
  const { acts } = shown
  const rests = resting(shown)
  const made = [
    { key: 'route', label: isOff(shown) ? 'turn routing on' : 'turn routing off', onPress: () => acts.route(isOff(shown) ? 'auto' : 'off') },
    ...(rests.length ? [{ key: 'retry', label: `retry ${rests.join(', ')}`, onPress: acts.retry }] : []),
    { key: 'close', label: 'close', onPress: acts.close },
  ]
  const wide = (words: readonly string[]): number => words.reduce((sum, { length }) => sum + length + BRACKETS + APART, 0)
  let [rows, end] = [1, 0]
  for (const { label } of made) {
    if (end && end + label.length + BRACKETS > width) [rows, end] = [rows + 1, 0]
    end += label.length + BRACKETS + APART
  }
  while (isRow && made.length > 1 && wide(made.map(({ label }) => label)) - APART > width) made.pop()
  const hasRoom = wide(made.map(({ label }) => label)) + HOW.length <= width
  return { rows: isRow ? 1 : rows, drawn: kit.Box({ columnGap: APART, flexWrap: 'wrap', children: [...made.map(one => kit.Button(one)), ...(hasRoom ? [line(kit, [{ text: HOW, dim: true }], 'wrap')] : [])] }) }
}

/** The list, the only part that scrolls. */
function listOf(kit: Kit, agents: readonly Block[], rowGap: number, paddingLeft: number): Block {
  const rows = height(agents, rowGap)
  const open = rows + agents.reduce((sum, { unfolded = 0 }) => sum + unfolded, 0)
  // An unfolded agent scrolls the list and moves nothing else, so the list needs the rows to count what it holds.
  return { isList: true, rows: Math.max(rows, Math.min(open, COUNTED)), drawn: kit.Box({ key: 'agents', flexDirection: 'column', overflowY: 'scroll', paddingRight: RIGHT, paddingLeft, rowGap, children: agents.map(({ drawn }) => drawn) }) }
}

/** The sections of a pane, one under the other. The list brings its own margins. */
const page = (kit: Kit, sections: readonly Block[], rowGap: number): Block => ({ rows: height(sections, rowGap), drawn: kit.Box({ flexDirection: 'column', rowGap, children: sections.map(({ isList, drawn }) =>
  (isList ? drawn : kit.Box({ flexDirection: 'column', paddingLeft: LEFT, paddingRight: RIGHT, children: drawn }))) }) })

/** The pane in as many rows as it has. The agents come first: whatever else there is shows only where each of them has room, so a taller pane never
 *  shows fewer. Where not all have, the list scrolls, and a line under it says how much more there is. */
export function terminalPane(kit: Kit, shown: Shown, columns = 80, rows = 40): RenderElement {
  const { view, board = { agents: [] }, look } = shown
  const agents = inOrder(board.agents)
  const width = Math.max(20, columns - LEFT - RIGHT)
  const spent = total(agents, board.past)
  const ladder = ladderOf(view, agents, board.past)
  const { top, rungs, sums, head, draws, end, gap } = look === 'spoken' ? spokenParts(kit, shown, width, ladder, spent) : drawnParts(kit, shown, width, ladder, spent)
  const notes = notices(shown).map((text): Block => (look === 'spoken' ? words(kit, [{ text }], width)
    : { rows: rowsOf(text, width - 2), drawn: kit.Box({ columnGap: 1, children: [line(kit, [{ text: '!', color: ROUTE, strong: true }]), line(kit, [{ text }], 'wrap')] }) }))
  const said = notes.length ? [column(kit, notes)] : []
  const tools = buttons(kit, shown, width)
  const list = ([draw, rowGap]: Draw): Block[] => (agents.length ? [listOf(kit, agents.map(agent => draw(kit, agent, shown, width)), rowGap, look === 'spoken' ? LEFT : LEFT - BAR)]
    : isOff(shown) || board.blocked ? [] : [quiet(kit, NO_AGENTS, width)])
  const least = list(draws.at(-1)!)
  const bare = least.length ? least : said
  const sections = [
    ...draws.map(draw => () => page(kit, [top, rungs, ...said, ...(agents.length ? [sums] : []), ...list(draw), ...end, tools], gap)),
    ...[[head, rungs, ...least, ...said, tools], [head, ...least, ...said, tools], [head, ...bare, tools], [head, ...bare]].map(some => () => page(kit, some, 0)),
  ]
  for (const draw of sections) {
    const whole = draw()
    if (whole.rows <= rows) return whole.drawn
  }
  const foot = rows < LEAST ? [] : [buttons(kit, shown, width, true)]
  const isUncounted = agents.length > 1 && rows - height([head, ...foot]) === COUNTED - 1
  return page(kit, [head, ...bare, ...(isUncounted ? [quiet(kit, `${agents.length - 1} more`, width)] : []), ...foot], 0).drawn
}

type Draw = readonly [typeof agentCard, rowGap: number]
/** What a pane is made of. `head` stands for the top, the ladder and the counts where there is little room, and the last of `draws` takes the fewest rows. */
type Parts = { top: Block; rungs: Block; sums: Block; head: Block; draws: readonly Draw[]; end: Block[]; gap: number }

function drawnParts(kit: Kit, shown: Shown, width: number, ladder: Ladder, spent: string): Parts {
  const { board = { agents: [] }, look } = shown
  const { agents, past } = board
  const cost: Part[] = spent ? [{ text: held(spent, look), strong: true }, { text: held(' est.', look), dim: true }] : []
  const state = leadOf(board)
  const isUrgent = !!state.color // that it is off, or lets no agent start, has to show
  const [title, name] = [sign(look), { text: 'Model Router', strong: true as const }]
  const short = [...title, ...(agents.length ? fitted(counts(agents, past), cost, look, width - size(title) - (isUrgent ? size([state]) + 2 : 0)) : [name])]
  const drawn = ladderLines(ladder, width, look)
  return {
    top: column(kit, [ends(kit, width, [...title, name], [state]), words(kit, sessionParts(shown), width)]),
    rungs: { rows: drawn.length, drawn: board.now === undefined ? kit.Box({ flexDirection: 'column', children: drawn.map(parts => line(kit, parts)) })
      : kit.Client({ key: 'ladder', module: './motion.ts', props: { ladder, width, look }, width, height: drawn.length }) },
    sums: ends(kit, width, countParts(agents, shown), cost),
    head: ends(kit, width, short, isUrgent || size(short) + 2 + size([state]) <= width ? [state] : []),
    draws: [[agentCard, 1], [agentCard, 0], [agentRow, 0]], end: spent ? [quiet(kit, ESTIMATES, width)] : [], gap: 1,
  }
}

/** For a screen reader: flat text that changes only as an agent does. */
function spokenParts(kit: Kit, shown: Shown, width: number, { rungs }: Ladder, spent: string): Parts {
  const { board = { agents: [] }, look } = shown
  const { agents } = board
  const says = (text: string): Block => words(kit, [{ text }], width)
  return {
    top: column(kit, [says(`Model Router, ${leadOf(board).text}`), words(kit, sessionParts(shown), width)]),
    rungs: column(kit, rungs.map(({ name, work, out, count, usd, isShort }) =>
      says(`${modelName(name)}: ${count ? `${count} ${count === 1 ? 'agent' : 'agents'}${usd ? `, ${isShort ? 'at least ' : ''}${money(usd)}` : ''}` : out ?? (agents.length ? 'no agent' : work ?? 'no agent')}`))),
    sums: words(kit, joined([countParts(agents, shown), spent ? [{ text: `${spent} est.` }] : []], look), width), head: words(kit, statusParts(board, look), width),
    draws: [[spokenCard, 0]], end: [], gap: 0,
  }
}
