// The pane in a terminal: the sign and the count, the ladder, the agents, and what the person can do, each with the rows it takes.
import type { Elements, RenderElement } from 'claude-code'
import { countPart, counts, ESTIMATES, fitted, inOrder, isOff, isUnfolded, leadOf, moreOf, NO_AGENTS, nothingYet, notices, resting, runParts, runsOf, sessionParts, statusParts, timeOf, total } from './facts'
import type { Shown } from './facts'
import { costOf, ladderLines, ladderOf, modelOf, routeOf } from './ladder'
import type { Agent, Ladder } from './ladder'
import { chip, cut, held, joined, MODEL, modelName, money, ROUTE, sign, size, stateColor, stateMark, stateOf, styleOf, textOf } from './marks'
import type { Part } from './marks'
import { line } from './parts'

type Kit = Elements['terminal']
/** A part of the pane and the rows it takes. What unfolded lines add to an agent's is told apart: a press on one moves nothing else. */
type Block = { rows: number; drawn: RenderElement; unfolded?: number; isList?: true }

const LEAST = 9 // where not all agents have room, a pane with fewer rows than this has no buttons
const COUNTED = 3 // with fewer rows than this, Claude Code draws no line under a list that says how much more it holds
const NARROW = 52 // with fewer cells than this an agent's time and cost leave the row of its name
const TINY = 10 // no pane is counted narrower
// The list's cards keep a column at their left for the pointer's bar, and the list one at its right for the scrollbar; the rest lines up with both.
const [LEFT, BAR, RIGHT] = [2, 1, 3]

// Letters of two cells: Chinese, Japanese, Korean and emoji.
const WIDE = /[\u1100-\u115f\u2e80-\ud7ff\uf900-\ufaff\ufe30-\ufe6f\uff00-\uff60\uffe0-\uffe6\u{20000}-\u{3ffff}]|\p{Emoji_Presentation}/u
const cellsOf = (text: string): number => [...text].reduce((sum, letter) => sum + (WIDE.test(letter) ? 2 : 1), 0)
const longest = (text: string): number => Math.max(...text.split(' ').map(cellsOf))
/** The rows a text takes in `room` cells, as Claude Code wraps it: after a full row the next begins with the space, and a word longer than a row
 *  begins on the one before where it then takes fewer. */
function rowsOf(text: string, room: number): number {
  let [rows, end] = [1, 0]
  const put = (cells: number): void => { [rows, end] = end && end + cells > room ? [rows + 1, cells] : [rows, end + cells] }
  for (const [at, word] of text.split(' ').entries()) {
    if (at) put(1)
    const cells = cellsOf(word)
    if (cells <= room) put(cells)
    else {
      if (Math.ceil(cells / room) <= Math.ceil((cells - (room - end)) / room)) end = room
      for (const letter of word) put(cellsOf(letter))
    }
  }
  return rows
}
const words = (kit: Kit, parts: readonly Part[], room: number): Block => ({ rows: rowsOf(textOf(parts), room), drawn: line(kit, parts, 'wrap') })
const quiet = (kit: Kit, text: string, room: number): Block => words(kit, [{ text, dim: true }], room)
const height = (blocks: readonly Block[], rowGap = 0): number => blocks.reduce((sum, { rows }) => sum + rows, rowGap * Math.max(0, blocks.length - 1))
const column = (kit: Kit, blocks: readonly Block[], paddingLeft = 0): Block => ({ rows: height(blocks), drawn: kit.Box({ flexDirection: 'column', paddingLeft, children: blocks.map(({ drawn }) => drawn) }) })

/** Two ends of one row: the left one gives way and wraps, after a mark with its next line under its first. The right one gets a row of its own
 *  where the two then take fewer rows, or as many with each word whole. */
function ends(kit: Kit, width: number, left: readonly Part[], right: readonly Part[], mark?: Part): Block {
  const start = (room: number): Block => {
    const said = words(kit, left, room)
    return { rows: said.rows, drawn: kit.Box({ flexShrink: 1, columnGap: 1, children: [...(mark ? [kit.Box({ flexShrink: 0, children: line(kit, [mark]) })] : []), kit.Box({ flexShrink: 1, children: said.drawn })] }) }
  }
  const whole = width - (mark ? size([mark]) + 1 : 0)
  const room = whole - 2 - size(right)
  const alone = start(whole)
  if (!right.length) return alone
  const apart = column(kit, [alone, mark ? { rows: 1, drawn: kit.Box({ justifyContent: 'flex-end', children: line(kit, right) }) } : words(kit, right, width)])
  const beside = room > 0 ? rowsOf(textOf(left), room) : Infinity
  if (apart.rows < beside || (apart.rows === beside && longest(textOf(left)) >= room)) return apart
  return { rows: beside, drawn: kit.Box({ justifyContent: 'space-between', columnGap: 2, children: [start(room).drawn, kit.Box({ flexShrink: 0, children: line(kit, right) })] }) }
}

const countParts = (agents: readonly Agent[], shown: Shown): Part[] => joined(counts(agents, shown.board?.past).map(({ state, count }) => countPart(state, count, shown.look)), shown.look)

/** An agent's state in a word, where the mark alone would not say it. */
function statePart({ status }: Agent): Part[] {
  const state = stateOf(status)
  const color = stateColor(state)
  return state === 'done' || state === 'working' ? [] : [{ text: state, ...(color ? { color } : { dim: true }) }]
}

/** An agent's state, what `between` says of it, and its time and cost, in columns. */
function factParts(agent: Agent, now: number | undefined, between: readonly Part[] = []): Part[] {
  const state = statePart(agent)
  return [...state, ...(state.length ? [{ text: '  ' }] : []), ...between, { text: timeOf(agent, now).padStart(7), dim: true }, { text: `  ${costOf(agent).padStart(8)}` }]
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
/** A line under an agent's name. */
const under = (kit: Kit, { look }: Shown, width: number, facts: readonly Part[][]): Block => column(kit, [words(kit, joined(facts, look), width - INSET)], INSET)
/** In a narrow pane an agent's time and cost end that line, since beside its name they would leave the name no room. */
const figures = (agent: Agent, { board, look }: Shown, width: number): Part[][] =>
  (width < NARROW ? [timeOf(agent, board?.now), costOf(agent)].filter(Boolean).map(text => [{ text: held(text, look), dim: true }]) : [])
const unfolded = (kit: Kit, agent: Agent, shown: Shown, width: number, inset = INSET): Block[] => (isUnfolded(agent, shown) ? moreOf(agent, shown).map(text => column(kit, [quiet(kit, text, width - inset)], inset)) : [])

const nameOf = (kit: Kit, agent: Agent, shown: Shown, width: number): Block =>
  ends(kit, width, [{ text: agent.name, strong: true }], width < NARROW ? statePart(agent) : factParts(agent, shown.board?.now), markPart(agent, shown))

const agentCard = (kit: Kit, agent: Agent, shown: Shown, width: number): Block =>
  agentBlock(kit, agent, shown, width, [nameOf(kit, agent, shown, width), under(kit, shown, width, [...runsOf(agent, shown), ...figures(agent, shown, width)])], unfolded(kit, agent, shown, width))

/** A card of a narrow pane that leaves the reason and the effort to a press. */
function shortCard(kit: Kit, agent: Agent, shown: Shown, width: number): Block {
  const [model, ...why] = runsOf(agent, shown)
  return agentBlock(kit, agent, shown, width, [nameOf(kit, agent, shown, width), under(kit, shown, width, [model, ...figures(agent, shown, width)])],
    isUnfolded(agent, shown) ? [...(why.some(({ length }) => length) ? [under(kit, shown, width, why)] : []), ...unfolded(kit, agent, shown, width)] : [])
}

function agentRow(kit: Kit, agent: Agent, shown: Shown, width: number): Block {
  const model = modelOf(agent, routeOf(shown.view, agent))
  const widest = Math.max(...shown.board!.agents.map(one => modelName(modelOf(one, routeOf(shown.view, one)) ?? '').length))
  const most = Math.min(MODEL, widest, width - 4) // beside the two marks and their gaps
  const [sort, name] = model ? chip(model, shown.look) : []
  const on = name ? [sort!, { ...name, text: cut(name.text, most, shown.look) }] : []
  const room = { text: ' '.repeat(Math.max(0, most + 2 - size(on))) }
  // The state comes first, so that each model stands under the next.
  const facts = width < NARROW ? [...on, room] : factParts(agent, shown.board?.now, [...on, room, { text: '  ' }])
  const row = ends(kit, width, [{ text: agent.name }], facts, markPart(agent, shown))
  return agentBlock(kit, agent, shown, width, [row], isUnfolded(agent, shown) ? [under(kit, shown, width, [...runsOf(agent, shown), ...figures(agent, shown, width)]), ...unfolded(kit, agent, shown, width)] : [])
}

/** An agent for a screen reader: each state a word, and no clock, which would have the pane read out again. */
function spokenCard(kit: Kit, agent: Agent, shown: Shown, width: number): Block {
  const facts = [stateOf(agent.status), timeOf(agent, undefined), costOf(agent)].filter(Boolean).map((text): Part[] => [{ text }])
  const more = unfolded(kit, agent, shown, width, 0)
  const parts = [...joined([[{ text: agent.name, strong: true }], ...facts, runParts(agent, shown)], shown.look), ...(more.length ? [{ text: '.' }] : [])]
  return agentBlock(kit, agent, shown, width, [words(kit, parts, width)], more)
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
  while (isRow && made.length > 1 && wide(made.map(({ label }) => label)) - APART > width) made.pop()
  let [rows, end] = [0, width]
  for (const { label } of made) {
    if (end + label.length + BRACKETS > width) [rows, end] = [rows + rowsOf(`[ ${label} ]`, width), 0]
    end += label.length + BRACKETS + APART
  }
  const hasRoom = wide(made.map(({ label }) => label)) + HOW.length <= width
  return { rows, drawn: kit.Box({ columnGap: APART, flexWrap: 'wrap', children: [...made.map(one => kit.Button(one)), ...(hasRoom ? [line(kit, [{ text: HOW, dim: true }], 'wrap')] : [])] }) }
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
  const width = Math.max(TINY, columns - LEFT - RIGHT)
  const spent = total(agents, board.past)
  const ladder = ladderOf(view, board.agents, board.past)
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
    ...draws.slice(width < NARROW ? -2 : -1).map(draw => () => page(kit, [head, rungs, ...list(draw), ...said, tools], 0)),
    ...[[head, ...least, ...said, tools], [head, ...bare, tools], [head, ...bare]].map(some => () => page(kit, some, 0)),
  ]
  for (const draw of sections) {
    const whole = draw()
    if (whole.rows <= rows) return whole.drawn
  }
  const foot = rows < LEAST ? [] : [buttons(kit, shown, width, true)]
  const isUncounted = agents.length > 1 && rows - height([head, ...foot]) === COUNTED - 1
  // Claude Code would cut a longer text off without a sign.
  const last = agents.length || board.blocked ? bare : [quiet(kit, nothingYet(shown), width)]
  return page(kit, [head, ...last, ...(isUncounted ? [quiet(kit, `${agents.length - 1} more`, width)] : []), ...foot], 0).drawn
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
    draws: [[agentCard, 1], [agentCard, 0], ...(width < NARROW ? [[shortCard, 0]] as const : []), [agentRow, 0]], end: spent ? [quiet(kit, ESTIMATES, width)] : [], gap: 1,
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
