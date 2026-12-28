// The board's lines in a terminal: the large numbers, the line that says what happened last, and one of the models. Pure, since `Client` draws them on its own thread.
import type { RenderElement } from 'claude-code'
import { cellsOf, clipped, clock, cut, lettersOf, markOf, modelMark, modelName, money, paneLine, stateColor, styleOf } from '../marks'
import type { Manner, Part, State } from '../marks'
import type { TerminalKit } from './look'
import type { Scene } from './scene'

/** What happened last. `at` is when, and `from` the model an agent was moved from. */
export type News = { id: string; word: string; state: State; name: string; model: string; from?: string; at: number }
type Tally = { name: string; count: number; usd: number; isShort: boolean; isWorking: boolean; isOut: boolean }
/** All that the board draws. `spent` is the cost as the pane says it, '' where nothing is known of it. `works` says before the first agent what each model is for. */
export type Face = { counts: Partial<Record<State, number>>; spent: string; models: Tally[]; news?: News; works?: Part[][] }
/** The part of it whose change is worth a flip: a cost that grows is none. */
export type Said = Pick<Face, 'counts' | 'news'>
/** How far the board has turned from what it said before, in beats. */
export type Turn = { from: Said; beat: number }
export type Cell = Part & { isTile?: true }

const GAP = 2
const isPlain = (manner: Manner): boolean => manner === 'plain'
const blank = (cells: number): Cell => ({ text: ' '.repeat(Math.max(0, cells)) })
const widthOf = (cells: readonly Part[]): number => cells.reduce((sum, { text }) => sum + cellsOf(text), 0)

export function faceOf({ agents, models, counts, cost }: Scene): Face {
  const all = agents.flatMap(({ id, name, state, at, from, started, ended }): News[] => {
    const one = { id, state, name, model: models[at]!.name }
    if (state !== 'working' && ended !== undefined) return [{ ...one, word: state, at: ended }]
    if (started === undefined) return []
    return [{ ...one, at: started, ...(from === undefined ? { word: 'started' } : { word: 'moved', from: models[from]!.name }) }]
  })
  const news = all.reduce<News | undefined>((last, one) => (last && last.at > one.at ? last : one), undefined)
  const tallies = models.map(({ name, count, usd, isShort, states, out }): Tally => ({ name, count, usd, isShort, isWorking: !!states.working, isOut: !!out && !count }))
  const ranked = tallies.filter(({ name }) => name !== 'other').reverse()
  return { counts: Object.fromEntries(counts.map(({ state, count }) => [state, count])), spent: cost, models: [...ranked, ...tallies.filter(({ name }) => name === 'other')], ...(news ? { news } : {}) }
}

// ---- the large numbers

const [BARS, PLAIN] = [
  { 0: ['▛▜', '▌▐', '▙▟'], 1: ['▗▌', ' ▌', '▗▙'], 2: ['▀▜', '▛▀', '▙▄'], 3: ['▀▜', '▝▜', '▄▟'], 4: ['▌▐', '▀▜', ' ▐'], 5: ['▛▀', '▀▜', '▄▟'], 6: ['▛▀', '▛▜', '▙▟'], 7: ['▀▜', ' ▞', ' ▌'], 8: ['▛▜', '▛▜', '▙▟'], 9: ['▛▜', '▀▜', '▄▟'], '.': [' ', ' ', '▖'], ',': [' ', ' ', '▖'] },
  { 0: [' _ ', '| |', '|_|'], 1: ['   ', '  |', '  |'], 2: [' _ ', ' _|', '|_ '], 3: [' _ ', ' _|', ' _|'], 4: ['   ', '|_|', '  |'], 5: [' _ ', '|_ ', ' _|'], 6: [' _ ', '|_ ', '|_|'], 7: [' _ ', '  |', '  |'], 8: [' _ ', '|_|', '|_|'], 9: [' _ ', '|_|', ' _|'], '.': [' ', ' ', '.'], ',': [' ', ' ', ','] },
] as Readonly<Record<string, readonly string[]>>[]
const HIGH = 3 // the rows of a large number

/** A number in large figures, one text for each row. A figure that changes shows the edge of its flap first, then its new top over its old foot. */
function large(text: string, manner: Manner, was = text, beat = Infinity): string[] {
  const figures = (isPlain(manner) ? PLAIN : BARS)!
  const old = was.padStart(text.length).slice(-text.length)
  const rowOf = (one: string, like: string, row: number): string => figures[one]?.[row] ?? ' '.repeat(figures[like]![0]!.length)
  return Array.from({ length: HIGH }, (_, row) => [...text].map((one, at) => {
    if (one === old[at] || beat > 2) return rowOf(one, one, row)
    if (row === 1 && beat === 1) return (isPlain(manner) ? '-' : '─').repeat(figures[one]![0]!.length)
    return rowOf(beat < 1 || row > (beat === 1 ? 0 : 1) ? old[at]! : one, one, row)
  }).join(' '))
}

type Block = Cell[][] // rows of the same width
const wide = (block: Block): number => (block.length ? widthOf(block[0]!) : 0)
const even = (rows: readonly (readonly Cell[])[], isRight = false): Block => {
  const width = Math.max(...rows.map(widthOf))
  return rows.map(row => (isRight ? [blank(width - widthOf(row)), ...row] : [...row, blank(width - widthOf(row))]))
}
const beside = (blocks: readonly Block[], gap: number): Block => Array.from({ length: HIGH }, (_, row) => blocks.flatMap((block, at) => [...(at ? [blank(gap)] : []), ...block[row]!]))

/** The state that a large number counts, with the one that is small above its name. */
export const PAIRS: readonly (readonly [State, State])[] = [['working', 'waiting'], ['failed', 'stopped'], ['done', 'ended']]

function numberOf([state, small]: readonly [State, State], { counts }: Face, manner: Manner, isLarge: boolean, turn?: Turn): Block {
  const [count, less] = [counts[state] ?? 0, counts[small] ?? 0]
  const isQuiet = !count || state === 'done'
  const word = isQuiet ? { dim: true as const } : { strong: true as const }
  // A color stands on the marks alone: in some themes it is too faint for a number to be read.
  const marked = (one: State): Cell[] => { const mark = markOf(one, undefined, manner); return [{ ...mark, text: `${mark.text} ` }] }
  const above: Cell[] = less ? [...marked(small), { text: `${less} ${small}` }] : []
  const said = even([above, [], [...(isLarge ? [] : [{ text: `${count} `, ...word }]), ...(count && stateColor(state) ? marked(state) : []), { text: state, ...word }]])
  if (!isLarge) return said
  const rows = large(String(count), manner, turn && String(turn.from.counts[state] ?? 0), turn?.beat)
  return beside([rows.map(text => [{ text, ...word }]), said], 1)
}

const LARGE = /^(at least )?\$([\d,]+(?:\.\d+)?)$/
/** The cost in large figures, with its cents or without. None where it is no plain sum, such as one under $0.001. */
function costOf(spent: string, manner: Manner, hasCents: boolean): Block | undefined {
  const [, least, sum] = LARGE.exec(spent) ?? []
  if (!sum) return undefined
  const text = hasCents ? sum : money(Math.round(Number(sum.replaceAll(',', '')))).slice(1).replace(/\.\d+$/, '')
  return beside([even([[{ text: '$', strong: true }], [{ text: least ? 'at least' : '', dim: true }], [{ text: 'est.', dim: true }]], true), large(text, manner).map(row => [{ text: row, strong: true }])], 1)
}

/** The large numbers in `width` cells: the counts at the left and the cost at the right, or under them where it has no room there. None where not even the counts
 *  have room. */
function numbers(face: Face, width: number, manner: Manner, turn?: Turn): Cell[][] | undefined {
  const countsOf = (isDoneLarge: boolean): Block[] => PAIRS.map((pair, at) => numberOf(pair, face, manner, at < 2 || isDoneLarge, turn))
  const small: Cell[] = [{ text: face.spent, strong: true }, { text: ' est.', dim: true }]
  // A sum that has no large figures, such as one under $0.001, stands small in the same rows, so that nothing moves once it has them.
  const costs = [...[true, false].map(hasCents => costOf(face.spent, manner, hasCents)), even([[], [], small], true)]
  for (const blocks of [countsOf(true), countsOf(false)]) {
    const least = blocks.reduce((sum, block) => sum + wide(block), GAP * (blocks.length - 1))
    if (least > width) continue
    const put = (cost?: Block): Cell[][] => {
      const free = width - least - (cost ? wide(cost) + GAP : 0)
      const gap = GAP + Math.min(GAP, Math.floor(free / blocks.length))
      const left = beside(blocks, gap)
      return left.map((row, at) => (cost ? [...row, blank(width - wide(left) - wide(cost)), ...cost[at]!] : row))
    }
    if (!face.spent) return put()
    const cost = costs.find(one => one && least + GAP + wide(one) <= width)
    if (cost) return put(cost)
    if (widthOf(small) <= width) return [...put(), [blank(width - widthOf(small)), ...small]]
  }
  return undefined
}

// ---- the models

const roughly = (usd: number): string => (usd < 10 ? money(usd) : money(Math.round(usd)).replace(/\.\d+$/, ''))
/** One line of the models, the weakest first, each with its agents and their cost as far as there is room. */
function modelsLine({ models }: Face, width: number, manner: Manner): Cell[] {
  const said = (one: Tally, hasName: boolean, usd: (usd: number) => string): Cell[] => {
    const color = styleOf(one.name)?.color
    const [weight, cost] = [one.isWorking ? { strong: true as const } : { dim: true as const }, one.usd ? usd(one.usd) : '']
    return [{ text: `${modelMark(one.name, manner)} `, ...(color ? { color } : {}) }, ...(hasName ? [{ text: `${cut(modelName(one.name), 12, manner)} `, ...weight }] : []),
      { text: one.isOut ? 'out' : String(one.count), ...(one.count ? {} : { dim: true }) }, ...(cost ? [{ text: ` ${one.isShort ? '>' : ''}${cost}`, dim: true as const }] : [])]
  }
  const ways = [[true, money, GAP], [true, roughly, GAP], [true, () => '', GAP], [true, () => '', 1], [false, () => '', GAP]] as const
  for (const [hasName, usd, apart] of ways) {
    const groups = models.map(one => said(one, hasName, usd))
    const least = groups.reduce((sum, group) => sum + widthOf(group), apart * (groups.length - 1))
    if (least > width) continue
    const gap = apart + Math.min(GAP, Math.floor((width - least) / Math.max(1, groups.length - 1)))
    return groups.flatMap((group, at) => [...(at ? [blank(gap)] : []), ...group])
  }
  return []
}

// ---- the line that flips

const [MARKED, WORD] = [9, 7]
export const SLIM = 60 // with fewer cells than this a state has its word alone
const ROOMY = 75 // with as many, a model's name has the room of the pane's own lists
const [TIME, COST] = [7, 9]
/** The cells of each column of the table, with one between two of them. The name takes what the others leave. */
export function columnsOf(width: number): { state: number; name: number; model: number; time: number; cost: number } {
  const [state, model] = [width < SLIM ? WORD : MARKED, width < ROOMY ? 10 : 12]
  return { state, name: width - state - model - TIME - COST - 4, model, time: TIME, cost: COST }
}

const TILE = 'userMessageBackground'
/** A text on a ground of its own, in just so many cells. */
export const tile = (kit: Pick<TerminalKit, 'Box' | 'Text'>, part: Part, width: number, isTile = true, isRight = false): RenderElement =>
  kit.Box({ width, flexShrink: 0, ...(isRight ? { justifyContent: 'flex-end' as const } : {}), ...(isTile ? { backgroundColor: TILE } : {}), children: paneLine(kit, [part]) })

const padded = (text: string, cells: number, isRight = false): string => (isRight ? ' '.repeat(Math.max(0, cells - cellsOf(text))) + text : text + ' '.repeat(Math.max(0, cells - cellsOf(text))))
/** The line as the columns of the table: what happened, to which agent, on which model, and from which one and when. */
function newsColumns({ word, state, name, model, from, at }: News, width: number, manner: Manner): Cell[] {
  const columns = columnsOf(width)
  const last = columns.time + 1 + columns.cost
  const [mark, time] = [markOf(state, model, manner), clock(at)]
  const source = from ? `from ${cut(modelName(from), last - 11, manner)}` : ''
  return [
    ...(columns.state === MARKED ? [{ ...mark, text: `${mark.text} `, isTile: true as const }] : []),
    { text: padded(word, WORD), strong: true, isTile: true }, blank(1), { text: padded(clipped(name, columns.name, manner), columns.name), strong: true, isTile: true }, blank(1),
    { text: padded(cut(modelName(model), columns.model, manner), columns.model), isTile: true }, blank(1),
    { text: source + padded(time, last - cellsOf(source), true), isTile: true },
  ]
}

const LETTERS = 'AEHKNRSTUXZ4279'
const [RUN, SPREAD] = [4, 8] // the letters a cell runs through, and the beats until the last cell begins
export const BEATS = RUN + SPREAD
/** A text's letters by cell. After a letter of two cells stands an empty one. */
const cells = (text: string): string[] => lettersOf(text).flatMap(letter => (cellsOf(letter) === 2 ? [letter, ''] : [letter]))
/** The cells of one line as it turns into another, from the left. Half of a letter of two cells is never drawn. */
function flipped(was: string, is: string, beat: number): string[] {
  const [old, next] = [cells(was), cells(is)]
  const turned = next.map((one, at) => {
    const own = beat - Math.floor(at * SPREAD / next.length)
    if (own < 0) return old[at] ?? ' '
    return own >= RUN || one === old[at] ? one : LETTERS[(at * 7 + beat * 5) % LETTERS.length]!
  })
  return turned.map((one, at) => (one === '' ? (cellsOf(turned[at - 1] || ' ') === 2 ? '' : ' ') : cellsOf(one) === 2 && turned[at + 1] !== '' ? ' ' : one))
}

function newsLine(news: News, width: number, manner: Manner, turn?: Turn): Cell[] {
  const columns = newsColumns(news, width, manner)
  if (!turn || turn.beat >= BEATS || isSame(turn.from.news, news)) return columns
  const textOf = (line: readonly Cell[]): string => line.map(({ text }) => text).join('')
  const line = flipped(turn.from.news ? textOf(newsColumns(turn.from.news, width, manner)) : '', textOf(columns), turn.beat)
  let at = 0
  return columns.map(column => {
    const from = at
    at += cellsOf(column.text)
    return { ...column, text: line.slice(from, at).join('') }
  })
}

/** The lines as elements. What stands on tiles keeps its columns whatever letters it has. */
export const drawnLines = (kit: Pick<TerminalKit, 'Box' | 'Text'>, lines: readonly (readonly Cell[])[]): RenderElement => kit.Box({ flexDirection: 'column', children: lines.map(cells => (cells.some(({ isTile }) => isTile)
  ? kit.Box({ children: cells.map(({ isTile, ...part }) => tile(kit, part, cellsOf(part.text), isTile)) }) : paneLine(kit, cells))) })

// ---- together

const isSame = (one: News | undefined, two: News | undefined): boolean => one?.id === two?.id && one?.word === two?.word
export const isTurned = (was: Said, is: Said): boolean => !isSame(was.news, is.news) || PAIRS.flat().some(state => (was.counts[state] ?? 0) !== (is.counts[state] ?? 0))

/** From the most rows to one. `models` has the line of the models alone, which leaves the counts to the pane. */
export const SIZES = ['airy', 'tight', 'models'] as const
export type Size = (typeof SIZES)[number]

/** The board's lines. None where that size has no room in `width` cells. */
export function boardLines(face: Face, size: Size, width: number, manner: Manner, turn?: Turn): Cell[][] {
  const line = modelsLine(face, width, manner)
  const models = face.works ?? (line.length ? [line] : [])
  if (size === 'models') return models
  const large = numbers(face, width, manner, turn)
  if (!large) return []
  const under = [face.news ? [newsLine(face.news, width, manner, turn)] : [], models].filter(({ length }) => length)
  return [...large, ...under.flatMap(lines => (size === 'airy' ? [[], ...lines] : lines))]
}
