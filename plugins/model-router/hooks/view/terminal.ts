// The pane in a terminal: the sign and the count, the look's picture, the agents, and what the person can do, each with the rows it takes.
import type { Elements, RenderElement } from 'claude-code'
import { sumOf } from '../core/usage'
import { briefly, countPart, counts, ESTIMATES, fitted, isOff, isUnfolded, leadOf, lineOf, moreOf, NO_AGENTS, nothingYet, notices, resting, runParts, runsOf, sessionParts, statusParts, timeOf } from './facts'
import type { Shown } from './facts'
import { costOf, modelOf, routeOf } from './ladder'
import type { Agent } from './ladder'
import { listOf, mostOf, openedOf, sightOf, sortedOut, whenOf } from './list'
import type { Group, Listing } from './list'
import { NARROW } from './looks/look'
import type { Look } from './looks/look'
import { sceneOf } from './looks/scene'
import type { Scene } from './looks/scene'
import { cellsOf, chip, clipped, cut, foldMark, held, joined, MODEL, modelName, paneLine, ROUTE, rowsOf, sign, size, stateColor, stateOf, textOf, urgent } from './marks'
import type { Part } from './marks'

type Kit = Elements['terminal']
/** A part of the pane and the rows it takes. What unfolded lines add to an agent's is told apart: a press on one moves nothing else. */
type Block = { rows: number; drawn: RenderElement; unfolded?: number; hasMargins?: true; hasSums?: true }

const LEAST = 9 // where not all agents have room, a pane with fewer rows than this has no buttons but those in its head
const ROOMY = 12 // with fewer rows than this its buttons keep to one
const COUNTED = 3 // with fewer rows than this, Claude Code draws no line under a list that says how much more it holds
const TINY = 10 // no pane is counted narrower
const SLIM = 30 // with fewer cells than this no name is cut, since little of it would be left
const [LATEST, FEWEST] = [5, 3] // of those that are over, the rows there have to be with the whole of what stands over them, and with less
const SCROLLED = 10 // the rows a list that scrolls has to have for the picture to stay
const OPENED = 200 // the rows of an open group
// The list's cards keep a column at their left for the pointer's bar, and the list one at its right for the scrollbar; the rest lines up with both.
const [LEFT, BAR, RIGHT] = [2, 1, 3]

const longest = (text: string): number => Math.max(...text.split(' ').map(cellsOf))
const words = (kit: Kit, parts: readonly Part[], room: number): Block => ({ rows: rowsOf(textOf(parts), room), drawn: paneLine(kit, parts, 'wrap') })
const quiet = (kit: Kit, text: string, room: number): Block => words(kit, [{ text, dim: true }], room)
const height = (blocks: readonly Block[], rowGap = 0): number => blocks.reduce((sum, { rows }) => sum + rows, rowGap * Math.max(0, blocks.length - 1))
const column = (kit: Kit, blocks: readonly Block[], paddingLeft = 0): Block => ({ rows: height(blocks), drawn: kit.Box({ flexDirection: 'column', paddingLeft, children: blocks.map(({ drawn }) => drawn) }) })

/** Two ends of one row: the left one gives way and wraps, after a mark with its next line under its first. The right one gets a row of its own
 *  where the two then take fewer rows, or as many with each word whole. */
function ends(kit: Kit, width: number, left: readonly Part[], right: readonly Part[], mark?: Part): Block {
  const start = (room: number): Block => {
    const said = words(kit, left, room)
    return { rows: said.rows, drawn: kit.Box({ flexShrink: 1, columnGap: 1, children: [...(mark ? [kit.Box({ flexShrink: 0, children: paneLine(kit, [mark]) })] : []), kit.Box({ flexShrink: 1, children: said.drawn })] }) }
  }
  const whole = width - (mark ? size([mark]) + 1 : 0)
  const room = whole - 2 - size(right)
  const alone = start(whole)
  if (!right.length) return alone
  const apart = column(kit, [alone, mark ? { rows: 1, drawn: kit.Box({ justifyContent: 'flex-end', children: paneLine(kit, right) }) } : words(kit, right, width)])
  const beside = room > 0 ? rowsOf(textOf(left), room) : Infinity
  if (apart.rows < beside || (apart.rows === beside && longest(textOf(left)) >= room)) return apart
  return { rows: beside, drawn: kit.Box({ justifyContent: 'space-between', columnGap: 2, children: [start(room).drawn, kit.Box({ flexShrink: 0, children: paneLine(kit, right) })] }) }
}

const countParts = (agents: readonly Agent[], shown: Shown): Part[] => joined(counts(agents, shown.board?.past).map(({ state, count }) => countPart(state, count, shown.manner)), shown.manner)

/** An agent's state in a word, where the mark alone would not say it. */
function statePart({ status }: Agent): Part[] {
  const state = stateOf(status)
  const color = stateColor(state)
  return state === 'done' || state === 'working' ? [] : [color ? urgent(state, color, 'bars') : { text: state, dim: true }]
}

/** An agent's state, what `between` says of it, and its time and cost, in columns. */
function factParts(agent: Agent, now: number | undefined, between: readonly Part[] = []): Part[] {
  const state = statePart(agent)
  return [...state, ...(state.length ? [{ text: '  ' }] : []), ...between, { text: timeOf(agent, now).padStart(7), dim: true }, { text: `  ${costOf(agent).padStart(8)}` }]
}

const markPart = (agent: Agent, { view, manner, look }: Shown): Part => look.mark(stateOf(agent.status), modelOf(agent, routeOf(view, agent)), manner)

/** An agent as a press on it unfolds it. */
const agentBlock = (kit: Kit, agent: Agent, shown: Shown, width: number, own: readonly Block[], more: readonly Block[]): Block => ({
  rows: height(own), unfolded: height(more), drawn: kit.Button({ key: `agent-${agent.id}`, onPress: () => shown.acts.unfold(agent.id), children: kit.Box({ flexDirection: 'column', width, children: [...own, ...more].map(({ drawn }) => drawn) }) }),
})
const INSET = 2
/** What a pane draws. It tries several layouts, and makes each row and each fold once for all of them: `rowOf` and `foldAt`. */
type Sized = Shown & { models: number }
type Once = { rowOf: (draw: Row, agent: Agent) => Block; foldAt: (most: number) => Fold }
type Fold = Listing & { rows: number } // the rows of its groups, shut
type Row = (kit: Kit, agent: Agent, shown: Sized, width: number) => Block
/** A line under an agent's name. */
const under = (kit: Kit, { manner }: Shown, width: number, facts: readonly Part[][]): Block => column(kit, [words(kit, joined(facts, manner), width - INSET)], INSET)
/** In a narrow pane an agent's time and cost end that line, since beside its name they would leave the name no room. */
const figures = (agent: Agent, { board, manner }: Shown, width: number): Part[][] =>
  (width < NARROW ? [timeOf(agent, board?.now), costOf(agent)].filter(Boolean).map(text => [{ text: held(text, manner), dim: true }]) : [])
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

/** The cells that the longest name of a model takes in the list. */
const modelCells = ({ board, view, gone = [] }: Shown): number => Math.max(0, ...[...board?.agents ?? [], ...gone.map(({ row }) => row)].map(one => modelName(modelOf(one, routeOf(view, one)) ?? '').length))

/** An agent as the look's table shows it, in one row. */
function tableRow(kit: Kit, agent: Agent, shown: Sized, width: number, table: NonNullable<Look['table']>): Block {
  return agentBlock(kit, agent, shown, width, [{ rows: 1, drawn: table.row(kit, lineOf(agent, shown), width, shown.manner) }],
    isUnfolded(agent, shown) ? [under(kit, shown, width, [[{ text: agent.name, strong: true }]]), under(kit, shown, width, runsOf(agent, shown)), ...unfolded(kit, agent, shown, width)] : [])
}

/** An agent in one row, or in more where its name is long. `isCut`: in one row whatever the name, all of which a press shows. */
function agentRow(kit: Kit, agent: Agent, shown: Sized, width: number, isCut = false): Block {
  if (shown.look.table && width >= NARROW) return tableRow(kit, agent, shown, width, shown.look.table)
  const model = modelOf(agent, routeOf(shown.view, agent))
  const most = Math.min(MODEL, shown.models, width - 4) // beside the two marks and their gaps
  const [sort, name] = model ? chip(model, shown.manner) : []
  const on = name ? [sort!, { ...name, text: cut(name.text, most, shown.manner) }] : []
  const room = { text: ' '.repeat(Math.max(0, most + 2 - size(on))) }
  // The state comes first, so that each model stands under the next.
  const facts = width < NARROW ? [...on, room] : factParts(agent, shown.board?.now, [...on, room, { text: '  ' }])
  const mark = markPart(agent, shown)
  const said = isCut ? clipped(agent.name, Math.max(1, width - size([mark]) - 3 - size(facts)), shown.manner) : agent.name
  const row = isCut ? { rows: 1, drawn: kit.Box({ justifyContent: 'space-between', columnGap: 2, children: [paneLine(kit, [mark, { text: ` ${said}` }]), kit.Box({ flexShrink: 0, children: paneLine(kit, facts) })] }) }
    : ends(kit, width, [{ text: said }], facts, mark)
  return agentBlock(kit, agent, shown, width, [row], isUnfolded(agent, shown)
    ? [...(said === agent.name ? [] : [under(kit, shown, width, [[{ text: agent.name, strong: true }]])]), under(kit, shown, width, [...runsOf(agent, shown), ...figures(agent, shown, width)]), ...unfolded(kit, agent, shown, width)] : [])
}
const cutRow = (kit: Kit, agent: Agent, shown: Sized, width: number): Block => agentRow(kit, agent, shown, width, width >= SLIM)

type Made = { key: string; label: string; onPress: () => Promise<unknown> }
/** Puts the failed and the stopped among the others that are over. */
const seenOf = (trouble: readonly Agent[], { acts, manner }: Shown): Made => ({ key: 'seen', label: manner === 'spoken' ? 'mark failed and stopped agents as seen' : 'seen', onPress: () => acts.putAway(trouble.map(sightOf)) })
const lookOf = ({ look, acts }: Shown): Made => ({ key: `look-${look.name}`, label: 'look', onPress: acts.look })
/** A line that ends with buttons, and the cells that they take with the two before each. */
const withButtons = (kit: Kit, parts: readonly Part[], made: readonly Made[], paddingLeft = 0): Block => ({ rows: 1, drawn: kit.Box({ paddingLeft, justifyContent: 'space-between', columnGap: 2, children: [
  paneLine(kit, parts), ...made.map(one => kit.Button(one)),
] }) })
const cellsFor = (made: readonly Made[]): number => made.reduce((sum, { label }) => sum + label.length + BRACKETS + 2, 0)

/** A group as a press on it opens it: when its agents ended, how, and what they cost. */
function groupBlocks(kit: Kit, group: Group, shown: Sized, width: number, draw: Row): Block[] {
  const { manner, gone = [], now } = shown
  const isOpen = shown.open === group.key
  const parts = joined(group.states.map(({ state, count }) => countPart(state, count, manner)), manner)
  const [when, cost] = [[{ text: whenOf(group) }, { text: manner === 'spoken' ? ': ' : '  ' }], group.cost ? [{ text: group.cost }] : []]
  const mark = manner === 'spoken' ? undefined : { text: foldMark(isOpen, manner), dim: true as const }
  const row = manner === 'spoken' ? words(kit, joined([[...when, ...parts], cost], manner), width) : ends(kit, width, [...when, ...parts], cost, mark)
  const head = { rows: row.rows, drawn: kit.Button({ key: group.key, onPress: () => shown.acts.open(group.key), children: kit.Box({ flexDirection: 'column', width, children: row.drawn }) }) }
  if (!isOpen) return [head]
  const { agents, more } = openedOf(group, gone, now, OPENED)
  const rows = [...agents.map(agent => column(kit, [draw(kit, agent, shown, width - INSET)], INSET)), ...(more > 0 ? [column(kit, [quiet(kit, `${more} more, without a line of their own`, width - INSET)], INSET + BAR)] : [])]
  return [head, { rows: 0, unfolded: rows.reduce((sum, one) => sum + one.rows, 0), drawn: kit.Box({ flexDirection: 'column', children: rows.map(({ drawn }) => drawn) }) }]
}

/** An agent for a screen reader: each state a word, and no clock, which would have the pane read out again. */
function spokenCard(kit: Kit, agent: Agent, shown: Shown, width: number): Block {
  const facts = [stateOf(agent.status), timeOf(agent, undefined), costOf(agent)].filter(Boolean).map((text): Part[] => [{ text }])
  const more = unfolded(kit, agent, shown, width, 0)
  const parts = [...joined([[{ text: agent.name, strong: true }], ...facts, runParts(agent, shown)], shown.manner), ...(more.length ? [{ text: '.' }] : [])]
  return agentBlock(kit, agent, shown, width, [words(kit, parts, width)], more)
}

const HOW = ['Ctrl+X, then Tab to a button', 'Ctrl+X, then Tab'] // the longest that has room. A click works at any time
const [BRACKETS, APART] = [4, 3] // the cells around a button's words, and between two buttons

const wide = (made: readonly Made[]): number => made.reduce((sum, { label }) => sum + label.length + BRACKETS + APART, 0)

/** No button has a letter as a hotkey, which would take the first letter of the next prompt once a click has put the focus in the pane. The one for the look
 *  comes right after the routing's, so that a second click meets it again. `trouble`: those that no line of the list has the button for.
 *  `most`: the rows of a low pane, where the buttons keep to one row. */
function buttons(kit: Kit, shown: Shown, width: number, trouble: readonly Agent[], most = Infinity): Block {
  const { acts, look, manner } = shown
  const rests = resting(shown)
  const turned = isOff(shown) ? 'auto' : 'off'
  const route: Made = { key: `route-${turned}`, label: `turn routing ${isOff(shown) ? 'on' : 'off'}`, onPress: () => acts.route(turned) }
  const seen = trouble.length ? [seenOf(trouble, shown)] : []
  const retry: Made[] = rests.length ? [{ key: 'retry', label: `retry ${rests.join(', ')}`, onPress: acts.retry }] : []
  const short: Made[] = manner === 'spoken' ? [] : [lookOf(shown)]
  const looks = short.map(one => ({ ...one, label: `look: ${look.name}` }))
  const close: Made = { key: 'close', label: 'close', onPress: acts.close }
  const all = [route, ...looks, ...seen, ...retry, close]
  const made = most === Infinity ? all : [all, [route, ...looks, ...seen, ...retry], [route, ...short, ...seen, ...retry], [route, ...short, ...seen], [route, ...seen]].find(some => wide(some) - APART <= width) ?? (most < ROOMY ? [route] : [route, ...short, ...seen, close])
  let [rows, end] = [0, width]
  for (const { label } of made) {
    if (end + label.length + BRACKETS > width) [rows, end] = [rows + rowsOf(`[ ${label} ]`, width), 0]
    end += label.length + BRACKETS + APART
  }
  const fits = HOW.find(({ length }) => wide(made) + length <= width)
  const how = fits ?? (manner === 'spoken' ? HOW[0] : undefined) // a screen reader says it whatever room there is
  return { rows: rows + (how && !fits ? rowsOf(how, width) : 0), drawn: kit.Box({ columnGap: APART, flexWrap: 'wrap', children: [...made.map(one => kit.Button(one)), ...(how ? [paneLine(kit, [{ text: how, dim: true }], 'wrap')] : [])] }) }
}

/** The list, the only part that scrolls. */
function scroller(kit: Kit, rowsOf: readonly Block[], rowGap: number, paddingLeft: number): Block {
  const rows = height(rowsOf, rowGap)
  const open = rows + rowsOf.reduce((sum, { unfolded = 0 }) => sum + unfolded, 0)
  // What a press opens scrolls the list and moves nothing else, so the list needs the rows to count what it holds.
  return { hasMargins: true, rows: Math.max(rows, Math.min(open, COUNTED)), drawn: kit.Box({ key: 'agents', flexDirection: 'column', overflowY: 'scroll', paddingRight: RIGHT, paddingLeft, rowGap, children: rowsOf.map(({ drawn }) => drawn) }) }
}

/** The sections of a pane, one under the other. The agents bring their own margins. */
const page = (kit: Kit, sections: readonly Block[], rowGap: number): Block => ({ rows: height(sections, rowGap), drawn: kit.Box({ flexDirection: 'column', rowGap, children: sections.map(({ hasMargins, drawn }) =>
  (hasMargins ? drawn : kit.Box({ flexDirection: 'column', paddingLeft: LEFT, paddingRight: RIGHT, children: drawn }))) }) })

/** Sections that keep together in a page with gaps between its own. */
const together = (kit: Kit, sections: readonly Block[]): Block => ({ ...page(kit, sections, 0), hasMargins: true })
const blank = (kit: Kit): Block => ({ rows: 1, drawn: paneLine(kit, []) })
/** Blocks in one column, with an empty row between each two of the sections that hold any. */
const apart = (kit: Kit, sections: readonly (readonly Block[])[], isApart: boolean): Block[] =>
  sections.filter(({ length }) => length).flatMap((some, at) => (at && isApart ? [blank(kit), ...some] : [...some]))

type Folded = { blocks: () => Block[]; rows: number; most: number }
/** The agents in `room` rows: those at work, which stand over the list where they leave it room, the failed and the stopped, as many of the others as fit
 *  and the rest by when they ended. `rows` is what they take, which can be more than there are, and `most` counts those others. `blocks` draws them,
 *  which an open group makes the costly part. */
function folded(kit: Kit, shown: Sized, { rowOf, foldAt }: Once, width: number, room: number, draw: Row, isApart: boolean): Folded {
  const { working, trouble, ended } = foldAt(Infinity)
  const works = working.map(agent => rowOf(draw, agent))
  const drawEnded = (row: Row): Block[] => ended.map(agent => rowOf(row, agent))
  const drawTrouble = (row: Row): Block[] => [...(isApart && trouble.length && width >= SLIM ? [withButtons(kit, [{ text: 'Failed or stopped', strong: true }], [seenOf(trouble, shown)], BAR)] : []), ...trouble.map(agent => rowOf(row, agent))]
  const sized = (most: number, row: Row, over: readonly Block[]): number => {
    const { rows } = foldAt(most)
    const sections = [height(works), height(drawTrouble(row)), height(over.slice(0, most)), rows].filter(Boolean)
    return sections.reduce((sum, rows) => sum + rows, isApart ? sections.length - 1 : 0)
  }
  const isWhole = !shown.board!.past?.length && sized(ended.length, agentRow, drawEnded(agentRow)) <= room
  const over = drawEnded(isWhole ? agentRow : cutRow)
  const row = isWhole || sized(Math.min(FEWEST, over.length), agentRow, over) <= room ? agentRow : cutRow
  let [most, top] = [Math.min(isApart && draw === cutRow ? 1 : FEWEST, over.length), over.length] // the hours have the others, so they give way before the empty rows
  while (most < top) {
    const more = Math.ceil((most + top) / 2)
    if (sized(more, row, over) <= room) most = more
    else top = more - 1
  }
  const { groups } = foldAt(most)
  const rows = sized(most, row, over)
  const blocks = (): Block[] => {
    const others = [drawTrouble(row), over.slice(0, most), groups.flatMap(group => groupBlocks(kit, group, shown, width, cutRow))]
    const above = works.reduce((sum, one) => sum + one.rows + (one.unfolded ?? 0), 0)
    // With nothing under them they are the list.
    const isPinned = isApart && works.length > 0 && others.some(({ length }) => length) && above + 1 + Math.min(SCROLLED, rows - height(works) - 1) <= room
    const pinned = isPinned ? [{ rows: height(works), hasMargins: true as const, drawn: kit.Box({ key: 'working', flexDirection: 'column', paddingLeft: LEFT - BAR, paddingRight: RIGHT, children: works.map(({ drawn }) => drawn) }) }, blank(kit)] : []
    return [...pinned, scroller(kit, apart(kit, isPinned ? others : [works, ...others], isApart), 0, LEFT - BAR)]
  }
  // The list needs the rows to count what it holds, also where one agent alone was opened.
  const opened = [...works, ...over].reduce((sum, { unfolded = 0 }) => sum + unfolded, rows)
  return { blocks, rows: Math.max(rows, Math.min(opened, COUNTED)), most: groups.length ? most : Infinity }
}

/** The pane in as many rows as it has. A few agents each have a card. Of more, the picture and those at work stay in sight, and what has no room stands in
 *  a line for the hour it ended in. In a low pane the agents come first: whatever else there is shows only where they have room. */
export function terminalPane(kit: Kit, given: Shown, columns = 80, rows = 40): RenderElement {
  const { board = { agents: [] }, manner } = given
  const { agents } = board
  const shown: Sized = { ...given, board, models: modelCells(given) }
  const width = Math.max(TINY, columns - LEFT - RIGHT)
  const scene = sceneOf(shown)
  const { top, pictures, sums, head, title = head, tally, low: lowHead, bare, draws, end, gap } = manner === 'spoken' ? spokenParts(kit, shown, width, scene) : drawnParts(kit, shown, width, scene)
  const tallest = pictures.slice(0, 1)
  /** A picture under the head. One that says the counts has the title over it, and the tallest an empty row between them. */
  const headed = ([picture]: readonly Block[]): Block[] => (!picture?.hasSums ? [head, ...(picture ? [picture] : [])] : [title, ...(picture === pictures[0] ? [blank(kit)] : []), picture])
  const noted = (isShort = false): Block[] => {
    const notes = notices(shown, isShort).map((text): Block => (manner === 'spoken' ? words(kit, [{ text }], width)
      : { rows: rowsOf(text, width - 2), drawn: kit.Box({ columnGap: 1, children: [paneLine(kit, [{ text: '!', color: ROUTE, strong: true }]), paneLine(kit, [{ text }], 'wrap')] }) }))
    return notes.length ? [column(kit, notes)] : []
  }
  const said = noted()
  const sorted = sortedOut(agents, shown.seen)
  const [tools, apartTools] = [sorted.trouble, width >= SLIM ? [] : sorted.trouble].map(trouble => buttons(kit, shown, width, trouble)) as [Block, Block] // the list has the button where a row parts its sections
  if (!agents.length && !board.past?.length) {
    const none = isOff(shown) || board.blocked ? [] : [quiet(kit, NO_AGENTS, width)]
    const bare = none.length ? none : said
    // The list is there already and takes the rows that are left, so the buttons stand where they do with agents, and in one place under each look.
    const foot = manner === 'spoken' ? tools : together(kit, [scroller(kit, [], 0, LEFT), tools])
    for (const [some, rowGap] of [[[top, ...tallest, ...said, ...none, ...end, foot], gap], ...pictures.map(picture => [[...headed([picture]), ...none, ...said, foot], 0] as const), [[head, ...none, ...said, foot], 0], [[head, ...bare, foot], 0], [[head, ...bare], 0],
      ...(board.blocked ? [[[head, ...noted(true), foot], 0], [[head, ...noted(true)], 0]] as const : [])] as const) {
      if (height(some, rowGap) <= rows) return page(kit, some, rowGap).drawn
    }
    // Claude Code would cut a longer text off without a sign.
    return page(kit, [head, quiet(kit, nothingYet(shown), width), ...(rows < LEAST ? [] : [together(kit, [scroller(kit, [], 0, LEFT), buttons(kit, shown, width, [], rows)])])], 0).drawn
  }
  if (manner === 'spoken') {
    const { working, trouble, ended, groups } = listOf(shown, mostOf(shown))
    const cards = [...[...working, ...trouble, ...ended].map(agent => spokenCard(kit, agent, shown, width)), ...groups.flatMap(group => groupBlocks(kit, group, shown, width, spokenCard))]
    return page(kit, [top, ...pictures, ...said, ...sums, scroller(kit, cards, 0, LEFT), tools], 0).drawn
  }
  const card = draws.at(-1)![0]
  const summed = tally ? [tally, ...tallest] : headed(tallest)
  const heading: Block[] = shown.look.table && width >= NARROW ? [{ rows: 1, hasMargins: true, drawn: kit.Box({ paddingLeft: LEFT, paddingRight: RIGHT, children: shown.look.table.head(kit, width) }) }] : []
  const listed = (list: Block): Block => (heading.length ? together(kit, [...heading, list]) : list)
  const [rowsDrawn, folds] = [new Map<Row, Map<string, Block>>(), new Map<number, Fold>()]
  const shut = { ...shown, open: null } // what a press opens takes no rows
  const once: Once = {
    rowOf: (draw, agent) => {
      const drawn = rowsDrawn.get(draw) ?? new Map<string, Block>()
      if (!drawn.has(agent.id)) drawn.set(agent.id, draw(kit, agent, shown, width))
      rowsDrawn.set(draw, drawn)
      return drawn.get(agent.id)!
    },
    foldAt: most => {
      const at = Math.min(most, sorted.ended.length)
      if (!folds.has(at)) {
        const fold = listOf(shown, at, sorted)
        folds.set(at, { ...fold, rows: height(fold.groups.flatMap(group => groupBlocks(kit, group, shut, width, cutRow))) })
      }
      return folds.get(at)!
    },
  }
  // Each agent whole, where all have a row on the board.
  if (!board.past?.length) {
    const { working, trouble, ended } = listOf(shown, agents.length)
    const every = (draw: Row, rowGap: number): Block => scroller(kit, [...working, ...trouble, ...ended].map(agent => draw(kit, agent, shown, width)), rowGap, LEFT - BAR)
    for (const whole of [...draws.map(([draw, rowGap]) => page(kit, [top, ...tallest, ...said, ...sums, listed(every(draw, rowGap)), ...end, tools], gap)), ...(width < NARROW ? [summed, headed(tallest)].map(above => page(kit, [...above, every(card, 0), ...said, tools], 0)) : [])]) {
      if (whole.rows <= rows) return whole.drawn
    }
  }
  const room = (sections: readonly Block[], rowGap = 0): number => rows - height(sections, rowGap) - rowGap
  const wide = room([top, ...tallest, ...said, ...sums, ...end, apartTools], gap) - heading.length
  const roomy = folded(kit, shown, once, width, wide, card, true)
  if (roomy.rows <= wide && roomy.most >= LATEST) return page(kit, [top, ...tallest, ...said, ...sums, together(kit, [...heading, ...roomy.blocks()]), ...end, apartTools], gap).drawn
  const [low, lowTrouble] = lowHead ? [lowHead, []] : [head, sorted.trouble]
  const alone = bare ?? low
  const [space, foot, lowTools] = [blank(kit), rows < LEAST ? [] : [buttons(kit, shown, width, lowTrouble, rows)], buttons(kit, shown, width, lowTrouble)]
  const [over, below, apartBelow] = [headed(tallest), [...said, tools], [...said, apartTools]]
  // The line with each count and the cost of all stands over the largest picture that it has room for, then the head alone does.
  const each = pictures.length ? pictures.map(picture => [picture]) : [[]]
  const aboves = [...(tally ? each.map(some => [tally, ...some]) : []), ...each.map(headed)]
  // Each with whether an empty row parts its sections. The first that shows everything is taken. Of a few agents the names stay whole before that.
  const tight: (readonly [above: readonly Block[], below: readonly Block[], draw: Row, isApart: boolean])[] = [
    ...(board.past?.length ? [card, agentRow].map(draw => [summed, apartBelow, draw, true] as const)
      : [...[card, agentRow].flatMap(draw => [[summed, apartBelow, draw, true], [over, apartBelow, draw, true]] as const), [over, below, agentRow, false] as const]),
    ...aboves.flatMap(above => [[above, apartBelow, cutRow, true], [above, below, cutRow, false]] as const),
    [[low], [...said, lowTools], cutRow, false], [[low], [lowTools], cutRow, false], [[alone], [], cutRow, false]]
  const drawn = ([above, under, draw, isApart]: (typeof tight)[number]): { isWhole: boolean; pane: () => RenderElement; free: number } => {
    const [first, last] = isApart ? [[...above, space], [space, ...under]] : [above, under]
    const free = room([...first, ...last])
    const some = folded(kit, shown, once, width, free, draw, isApart)
    return { isWhole: some.rows <= free, free, pane: () => page(kit, [...first, ...some.blocks(), ...last], 0).drawn }
  }
  for (const one of tight) {
    const { isWhole, pane } = drawn(one)
    if (isWhole) return pane()
  }
  // The list scrolls. The tallest picture stays that leaves room for those at work and for the failed.
  const { working, trouble } = sorted
  for (const [at, above] of aboves.entries()) {
    const { free, pane } = drawn([above, apartBelow, cutRow, true])
    if (free >= (at === aboves.length - 1 ? SCROLLED : Math.max(SCROLLED, working.length + trouble.length + 2))) return pane()
  }
  const brief = words(kit, briefly(board, manner, width), width)
  const lowest = foot.length ? [low, ...foot] : [alone]
  const least = [lowest, [brief], []].find(some => room(some) > 0) ?? [] // an agent at work has to be in sight, so the counts give way
  if (least !== lowest) return page(kit, [...least, ...folded(kit, shown, once, width, room(least), cutRow, false).blocks()], 0).drawn
  const { blocks } = folded(kit, shown, once, width, room(lowest), cutRow, false)
  const all = agents.length + (board.past ?? []).reduce((sum, { count }) => sum + count, 0)
  const isUncounted = all > 1 && room(lowest) === COUNTED - 1
  return page(kit, [...lowest.slice(0, 1), ...blocks(), ...(isUncounted ? [quiet(kit, `${all - 1} more`, width)] : []), ...foot], 0).drawn
}

type Draw = readonly [Row, rowGap: number]
/** What a pane is made of. `pictures` has the look's, the tallest first. `head` stands for the top, the picture and the counts where there is little room, and
 *  the last of `draws` takes the fewest rows. For the head stand `title` over a picture that says the counts, `tally`, which wraps to say each count and
 *  the cost, where there are rows for it, and `low` where it alone is over the list and has room for the button of the failed. `bare` has the one for the look
 *  too, for a pane with no row of buttons. */
type Parts = { top: Block; pictures: readonly Block[]; sums: Block[]; head: Block; title?: Block; tally?: Block; low?: Block; bare?: Block; draws: readonly Draw[]; end: Block[]; gap: number }

function drawnParts(kit: Kit, shown: Shown, width: number, scene: Scene): Parts {
  const { board = { agents: [] }, manner, look } = shown
  const { cost: spent } = scene
  const { agents, past } = board
  const cost: Part[] = spent ? [{ text: held(spent, manner), strong: true }, { text: held(' est.', manner), dim: true }] : []
  const state = leadOf(board, manner)
  const isUrgent = !!state.color // that it is off, or lets no agent start, has to show
  const [title, name] = [sign(manner), { text: 'Model Router', strong: true as const }]
  const inHead = (room: number): Part[] => [...title, ...(agents.length ? fitted(counts(agents, past), cost, manner, room - size(title)) : [name])]
  const short = inHead(width - (isUrgent ? size([state]) + 2 : 0))
  const { trouble } = sortedOut(agents, shown.seen)
  const seen = trouble.length ? [seenOf(trouble, shown)] : []
  /** The head with these buttons at its end, where they leave its words the room. The one of the failed needs the word it speaks of, and no count gives
   *  way to the one for the look. */
  const headWith = (made: readonly Made[], isForLook = false): Block | undefined => {
    const room = width - cellsFor(made)
    const ways = [isUrgent ? joined([inHead(room - size([state]) - 3), [state]], manner) : inHead(room), ...(isForLook ? [] : [briefly(board, manner, room)])]
    const parts = ways.find(some => size(some) <= room && (!seen.length || some.some(({ text }) => /failed|stopped/.test(text))))
    return parts && withButtons(kit, parts, made)
  }
  const [low, bare] = [seen.length ? headWith(seen) : undefined, headWith([...seen, lookOf(shown)], true)]
  const pictures = look.terminal(kit, scene, width)
  return {
    top: column(kit, [ends(kit, width, [...title, name], [state]), words(kit, sessionParts(shown), width)]),
    pictures,
    sums: pictures[0]?.hasSums ? [] : [ends(kit, width, countParts(agents, shown), cost)],
    head: ends(kit, width, short, isUrgent || size(short) + 2 + size([state]) <= width ? [state] : []),
    title: ends(kit, width, [...title, name], [state]),
    ...(spent && !pictures[0]?.hasSums ? { tally: ends(kit, width, [...title, ...joined([isUrgent ? [state] : [], countParts(agents, shown)], manner)], cost) } : {}),
    ...(low ? { low } : {}), ...(bare ? { bare } : {}),
    draws: look.table && width >= NARROW ? [[agentRow, 0]] : [[agentCard, 1], [agentCard, 0], ...(width < NARROW ? [[shortCard, 0]] as const : [])], end: spent ? [quiet(kit, ESTIMATES, width)] : [], gap: 1,
  }
}

/** For a screen reader: flat text that changes only as an agent does. */
function spokenParts(kit: Kit, shown: Shown, width: number, { models, cost }: Scene): Parts {
  const { board = { agents: [] }, manner } = shown
  const { agents } = board
  const says = (text: string): Block => words(kit, [{ text }], width)
  return {
    top: column(kit, [says(`Model Router, ${leadOf(board, manner).text}`), words(kit, sessionParts(shown), width)]),
    pictures: [column(kit, models.map(({ name, work, out, count, usd, isShort }) =>
      says(`${modelName(name)}: ${count ? `${count} ${count === 1 ? 'agent' : 'agents'}${usd ? `, ${sumOf(usd, isShort)}` : ''}` : out ?? (agents.length ? 'no agent' : work ?? 'no agent')}`)))],
    sums: [words(kit, joined([countParts(agents, shown), cost ? [{ text: `${cost} est.` }] : []], manner), width)], head: words(kit, statusParts(board, manner), width),
    draws: [], end: [], gap: 0,
  }
}
