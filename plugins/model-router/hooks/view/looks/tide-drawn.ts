// The tide in a terminal, line by line. Both the pane and the file that moves it draw from this.
import type { Elements, RenderElement } from 'claude-code'
import { cut, FAMILIES, familyOf, MODEL, modelMark, modelName, money, ROUTE, stateColor, stateMark } from '../marks'
import type { Part } from '../marks'
import { endsOf, longOf } from './tide-curve'
import type { Column, Tide } from './tide-curve'
import type { Scene } from './scene'

type Cell = Part & { back?: string }
/** What stands beside the curve for one model, the strongest first. */
type Key = { name: string; count: string; cost: string; isOn: boolean }
/** `rows` are those of the curve alone. */
export type Drawing = { tide: Tide; keys: Key[]; width: number; rows: number; isPlain: boolean; isColorless: boolean }
/** One moment of what moves: the height of the last column, `wave` columns from it a crest, the newest failure `fall` rows above its place, and the way of
 *  a moved agent, drawn over `rows` rows of the keys. */
export type Moment = { works?: number[]; wave?: number; fall?: number; way?: { from: number; at: number; rows: number } }

const EIGHTHS = [' ', '▁', '▂', '▃', '▄', '▅', '▆', '▇', '█']
const LOWEST = 2 // agents. A curve of one agent doesn't fill the picture
const SIDE = 24 // the columns that the curve needs beside the keys
const [SPARK, MOST_SPARK] = [12, 48] // and in one line
const GAP = 2
const ASIDE = [0, -2, 2, -4, 4, -6, 6, -8, 8] // where the length of a pause goes when its place is taken

/** Each model's area by its texture, which is all there is without color. Fable has one with it too: its color is too near Sonnet's to be told apart. */
const TEXTURES = { haiku: '░', sonnet: '▚', opus: '█', fable: '▒' } as const
type Fill = { color?: string; texture: string; isSolid: boolean }
function fillOf(name: string, { isPlain, isColorless }: Pick<Drawing, 'isPlain' | 'isColorless'>): Fill {
  const family = familyOf(name)
  if (isPlain) return { texture: family ? FAMILIES[family].plain : '?', isSolid: false, ...(family ? { color: FAMILIES[family].color } : {}) }
  if (!family) return { color: 'inactive', texture: isColorless ? '╳' : '█', isSolid: !isColorless }
  const isSolid = !isColorless && family !== 'fable'
  return { color: FAMILIES[family].color, texture: isSolid ? '█' : TEXTURES[family], isSolid }
}

/** How high each model's area reaches, the weakest first, in units of which one agent takes `each`. One that has an agent is never lost in the rounding. */
function topsOf(counts: readonly number[], each: number): number[] {
  let [sum, last] = [0, 0]
  return [...counts].reverse().map(count => {
    sum += count
    return last = count ? Math.max(last + 1, Math.round(sum * each)) : last
  })
}

/** One cell of a column whose areas reach `tops`, `base` units over the ground. */
function cellAt(tops: readonly number[], fills: readonly Fill[], base: number): Cell | undefined {
  const parts = tops.map((top, at) => ({ fill: fills[at]!, size: Math.max(0, Math.min(8, top - base) - Math.max(0, (tops[at - 1] ?? 0) - base)) })).filter(({ size }) => size > 0)
  const full = parts.reduce((sum, { size }) => sum + size, 0)
  if (!parts.length) return undefined
  const [most, next] = [...parts].sort((a, b) => b.size - a.size)
  const tint = ({ color }: Fill): Partial<Cell> => (color ? { color } : {})
  if (full < 8) return { text: EIGHTHS[full]!, ...tint(most!.fill) }
  if (!next || !most!.fill.isSolid || !next.fill.isSolid) return { text: most!.fill.texture, ...tint(most!.fill) }
  const [low, high] = parts.indexOf(most!) < parts.indexOf(next) ? [most!, next] : [next, most!]
  return { text: EIGHTHS[Math.min(7, Math.max(1, Math.round(low.size / (low.size + high.size) * 8)))]!, ...tint(low.fill), ...(high.fill.color ? { back: high.fill.color } : {}) }
}

const markAt = ({ mark, isSeen }: NonNullable<Column>, isPlain: boolean): Cell =>
  ({ text: stateMark(mark!, isPlain ? 'plain' : 'bars'), ...(isSeen ? { dim: true } : { color: stateColor(mark!)!, strong: true }) })

/** The curve as rows of cells, the lowest last, with what failed or was stopped over the place where it ended. */
function curveOf({ tide, keys, rows, isPlain, isColorless }: Drawing, width: number, { works, wave, fall = 0 }: Moment = {}): Cell[][] {
  const { columns, most, isLive } = tide
  // In one row the height tells more than whose area it is.
  const isBare = rows === 1 && !isPlain
  const isWhole = isPlain || (isColorless && !isBare)
  const fills = [...keys].reverse().map(({ name }): Fill => (isBare ? { ...fillOf(name, { isPlain, isColorless }), texture: '█', isSolid: false } : fillOf(name, { isPlain, isColorless })))
  const [unit, over] = [isWhole ? 1 : 8, rows > 1 ? 1 : 0] // a row stays free over the highest column, for a mark
  const [high, top] = [Math.max(LOWEST, most), rows - over]
  const cells = Math.floor(top / high)
  const each = top - cells * high < 2 ? cells * unit || top * unit / high : top * unit / high // whole cells where they nearly fill it, since a part of one can't have a texture
  const newest = columns.reduce((last, column, at) => (column?.mark && !column.isSeen ? at : last), -1)
  const drawn = columns.map((column, at): (Cell | undefined)[] => {
    if (!column) return Array.from({ length: rows }, () => ({ text: isPlain ? ':' : '┊', color: 'subtle' }))
    const isEdge = isLive && at === columns.length - 1
    const tops = topsOf(isEdge && works ? works : column.counts, each)
    const crest = wave === undefined || isWhole ? 0 : Math.max(0, 2 - Math.abs(columns.length - 1 - wave - at))
    const top = tops.at(-1)!
    if (crest && top) for (let one = tops.length - 1; one >= 0 && tops[one] === top; one--) tops[one] = Math.min(rows * 8, top + crest)
    const cells = Array.from({ length: rows }, (_, row): Cell | undefined => {
      const base = (rows - 1 - row) * unit
      if (!isWhole) return cellAt(tops, fills, base)
      const here = tops.findIndex(one => one > base)
      return here < 0 ? undefined : { text: fills[here]!.texture, ...(fills[here]!.color ? { color: fills[here]!.color } : {}) }
    })
    if (!top) cells[rows - 1] = { text: isPlain ? '_' : '▁', color: 'subtle' }
    if (column.mark) {
      const place = Math.max(0, rows - 1 - Math.ceil(tops.at(-1)! / unit))
      cells[at === newest ? Math.max(0, place - fall) : place] = markAt(column, isPlain)
    }
    return cells
  })
  const before = width - columns.length // the newest stands at the right edge
  return Array.from({ length: rows }, (_, row) => [{ text: ' '.repeat(before) }, ...drawn.map(cells => cells[row] ?? { text: ' ' })])
}

/** When the curve begins and ends, how long it is, and how long each pause is that it leaves out, each under its place. */
function axisOf(tide: Tide, width: number): Part[] {
  const [first, last] = endsOf(tide)
  const [text, before] = [Array<string>(width).fill(' '), width - tide.columns.length]
  const put = (said: string, at: number): boolean => {
    const start = Math.max(0, Math.min(width - said.length, at))
    if (text.slice(Math.max(0, start - GAP), start + said.length + GAP).some(one => one !== ' ')) return false
    text.splice(start, said.length, ...said)
    return true
  }
  put(last, width)
  if (!put(first, before) && !put(first, before - first.length - 1)) put(first.split(' ').at(-1)!, 0)
  for (const { at, ms } of [...tide.pauses].reverse()) {
    [`${longOf(ms)} idle`, longOf(ms)].some(said => ASIDE.some(aside => put(said, before + at - Math.floor(said.length / 2) + aside)))
  }
  if (!tide.pauses.length) put(longOf(tide.to - tide.from), before + Math.floor((width - before - 4) / 2))
  return [{ text: text.join(''), dim: true }]
}

const agentsIn = (count: number): string => `${count} agent${count === 1 ? '' : 's'}`
/** The scale of the count, and how many agents the curve doesn't have. */
export function scaleOf({ most, missing }: Tide, width = Infinity): string {
  const said = most ? `At most ${agentsIn(most)} at once` : 'No agent on record'
  const short = most ? `Most at once: ${most}` : said
  const gone = missing ? [`${missing} more ran earlier, at times not on record`, `${missing} earlier not drawn`, `+${missing} earlier`] : []
  return [...gone.map(one => `${said}. ${one}`), ...gone.map(one => `${short}. ${one}`), said, short].find(({ length }) => length <= width) ?? short.slice(0, width)
}

const size = (cells: readonly Cell[]): number => cells.reduce((sum, { text }) => sum + text.length, 0)
const wayAt = (row: number, { from, at, rows }: NonNullable<Moment['way']>, isPlain: boolean): string => {
  const [low, high] = [Math.min(from, at), Math.max(from, at)]
  if (row < low || row > high || Math.abs(row - from) >= rows) return ' '
  if (row === from) return isPlain ? '+' : from < at ? '┐' : '┘'
  return row === at ? (isPlain ? '>' : '▸') : isPlain ? '|' : '│'
}

const swatch = (name: string, isOn: boolean, drawing: Drawing): Cell => {
  const { color, texture } = fillOf(name, drawing)
  return { text: (isOn ? texture : ' ').repeat(2), ...(isOn && color ? { color } : {}) }
}
const keyCells = (keys: readonly Key[]): number[] => [Math.min(MODEL, Math.max(...keys.map(({ name }) => modelName(name).length))), Math.max(...keys.map(({ count }) => count.length)), Math.max(...keys.map(({ cost }) => cost.length))]
/** What the keys take beside the curve: the way of a moved agent, the swatch, the name, how many agents, and their cost. */
export const keysWide = (keys: readonly Key[]): number => keyCells(keys).reduce((sum, one) => sum + (one ? one + 2 : 0), 4)

/** One model's line beside the curve. The one with agents at work stands out. */
function keyLine(drawing: Drawing, row: number, { way }: Moment = {}): Cell[] {
  const { keys, isPlain, tide } = drawing
  const key = keys[row]
  if (!key) return []
  const [names, counts, costs] = keyCells(keys) as [number, number, number]
  const isWorking = !!tide.works[row]
  const look: Partial<Cell> = isWorking ? { strong: true } : key.isOn ? {} : { dim: true }
  return [{ text: `${way ? wayAt(row, way, isPlain) : ' '} `, color: ROUTE }, swatch(key.name, key.isOn, drawing), { text: ` ${cut(modelName(key.name), names, isPlain ? 'plain' : 'bars').padEnd(names)}`, ...look },
    { text: `  ${key.count.padStart(counts)}`, ...look }, ...(costs ? [{ text: `  ${key.cost.padStart(costs)}`, dim: true as const }] : [])]
}

export const keysOf = ({ models }: Pick<Scene, 'models'>): Key[] =>
  models.map(({ name, count, usd, isShort, out }) => ({ name, count: count ? String(count) : out ? 'out' : '0', cost: usd ? `${isShort ? '>' : ''}${money(usd)}` : '', isOn: count > 0 }))

export const isBeside = (keys: readonly Key[], width: number): boolean => width - keysWide(keys) >= SIDE

/** The models in a line under the curve, by their names where those have room, and else by one mark each. */
function keysUnder(drawing: Drawing): Cell[] {
  const { keys, width, isPlain, isColorless } = drawing
  const quiet = ({ isOn }: Key): Partial<Cell> => (isOn ? {} : { dim: true })
  const named = (key: Key): Cell[] => [swatch(key.name, key.isOn, drawing), { text: ` ${modelName(key.name)}`, ...quiet(key) }]
  // The mark is the one that the list has, but for a terminal without color, where the curve has nothing else to be known by.
  const marked = (key: Key): Cell[] => [{ ...fillOf(key.name, drawing).color && key.isOn ? { color: fillOf(key.name, drawing).color! } : {}, ...quiet(key), text: isColorless ? fillOf(key.name, drawing).texture : modelMark(key.name, isPlain ? 'plain' : 'bars') }]
  const lined = (some: readonly Key[], lead: (key: Key) => Cell[], gap: number, space = ' '): Cell[] =>
    some.flatMap((key, at): Cell[] => [{ text: at ? ' '.repeat(gap) : '' }, ...lead(key), { text: `${space}${key.count}`, ...quiet(key) }])
  const used = keys.filter(({ isOn }) => isOn)
  const all = [lined(keys, named, 2), lined(keys, marked, 2), lined(used, marked, 2), lined(used, marked, 1), lined(used, marked, 1, '')]
  return all.find(cells => size(cells) <= width) ?? all.at(-1)!
}

/** The whole picture: the scale of the count, the curve, the time under it, and the models beside it or, in a narrow pane, in a line under it. */
export function tideLines(drawing: Drawing, moment?: Moment): Cell[][] {
  const { tide, keys, width } = drawing
  const hasSide = isBeside(keys, width)
  const wide = width - (hasSide ? keysWide(keys) : 0)
  const left: Cell[][] = [[{ text: scaleOf(tide, width).padEnd(wide), dim: true }], ...curveOf(drawing, wide, moment), axisOf(tide, wide)]
  if (!hasSide) return [...left, keysUnder(drawing)]
  const top = Math.max(1, Math.floor((left.length - keys.length) / 2)) // under the scale, whose words can be longer than the curve
  return left.map((cells, row) => [...cells, ...(row >= top ? keyLine(drawing, row - top, moment) : [])])
}

/** The curve in one row, with a mark in place of a column where something failed. */
export function sparkLine(drawing: Omit<Drawing, 'rows'>, width: number): Cell[] {
  const [row] = curveOf({ ...drawing, rows: 1 }, width) as [Cell[]]
  return row
}

/** The whole tide in one line. `tideIn` works it out for as many columns as the words leave. */
export function tideLine(drawing: Omit<Drawing, 'tide' | 'rows'>, tideIn: (width: number) => Tide): Cell[] {
  const { width } = drawing
  const whole = tideIn(width)
  const [first, last] = endsOf(whole)
  const words = [`${first} to ${last}. ${scaleOf(whole)}`, `${first} to ${last}, at most ${whole.most} at once`, `at most ${whole.most} at once`, `most: ${whole.most}`].find(({ length }) => width - length - GAP >= SPARK) ?? ''
  const room = words ? Math.min(MOST_SPARK, width - words.length - GAP) : width
  return [...sparkLine({ ...drawing, tide: tideIn(room) }, room), ...(words ? [{ text: ' '.repeat(GAP) }, { text: words, dim: true as const }] : [])]
}

/** Neighbors that look the same become one part, so that a row is a few nodes. */
export function joinedUp(cells: readonly Cell[]): Cell[] {
  const out: Cell[] = []
  for (const cell of cells) {
    const last = out.at(-1)
    if (last && last.color === cell.color && last.back === cell.back && last.dim === cell.dim && last.strong === cell.strong) out[out.length - 1] = { ...last, text: last.text + cell.text }
    else if (cell.text) out.push(cell)
  }
  return out
}

type Kit = Pick<Elements['terminal'], 'Box' | 'Text'>
export const drawn = (kit: Kit, lines: readonly (readonly Cell[])[]): RenderElement => kit.Box({ flexDirection: 'column', children: lines.map(cells => kit.Text({
  wrap: 'truncate-end', children: size(cells) ? joinedUp(cells).map(({ text, color, back, dim, strong }) => kit.Text({
    ...(color ? { color } : {}), ...(back ? { backgroundColor: back } : {}), ...(dim ? { dimColor: true } : {}), ...(strong ? { weight: 'semibold' as const } : {}), children: text,
  })) : ' ',
})) })
