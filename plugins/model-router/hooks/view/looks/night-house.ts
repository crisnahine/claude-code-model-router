// The house of the night shift in a terminal's cells: a floor for each model, a window for each agent, and the porter in the lift. The moving part draws
// it too, so nothing here asks for more than what it is given.
import type { RenderElement } from 'claude-code'
import { folded } from '../ladder'
import { chip, cut, MODEL, modelName, styleOf } from '../marks'
import type { Manner, Part } from '../marks'
import type { TerminalKit } from './look'

/** What a window shows. `dark`: the agent is over, or the person has seen how it ended. */
export type Light = 'working' | 'waiting' | 'failed' | 'stopped' | 'dark'
/** An agent at its window. One that has no row any more has no name here. */
export type Room = { id?: string; light: Light }
/** `rooms` has the agent that started last first. `count` counts those too that have no row any more. */
export type Floor = { name: string; isOut: boolean; said?: string; count: number; cost: string; rooms: Room[] }
/** Floors are counted from the top. `lift`: where the last agent that has a row started, and `last` names it. `from`: for an agent that was moved, the floor of
 *  the model that its call would have run on. */
export type House = { floors: Floor[]; lift: number; last?: string; from: Record<string, number> }
/** What moves now. `lift` is on the way to a floor, `way` goes from the floor of the model a call would have run on. `lights` has how far a window's light is up,
 *  from 0 to 2, or -1 for one that fails. */
export type Motion = { lift: number; isRiding: boolean; way?: readonly [from: number, to: number]; lights: Readonly<Record<string, number>> }
export type Cell = Part & { ground?: string }
export type Size = 'tall' | 'low'

// Its own ground, so that it is night on a light page too. In 16 colors a terminal keeps the walls and the dark windows apart from it.
export const [NIGHT, WALL, DARK, LAMP, FAILED, STOPPED, PORTER, SAID] = ['#1C1F2B', '#5F6A96', '#6A76A6', '#D9DEEA', '#FF6B70', '#FFC94D', '#E0A02E', '#AEB8D4']
const INK = '#000000'
const MOST = 20 // windows of a floor, however wide the pane is
const LEAST = 8 // cells for windows. With fewer there is no house
const [SHAFT, LOW_SHAFT] = [7, 3]
const [COUNT, COST] = [3, 8] // the cells of a floor's sums from the start, so that the house keeps its size as they grow

export const lampOf = (model: string): string => styleOf(model)?.dark ?? LAMP

/** The windows for `count` agents in `slots`, and how many agents have none. What is dark gives way first, the oldest before the others. Where not even the
 *  others have room, those at work and those that ended badly share it. `wide`: the slots that a text takes. */
export function windowsOf({ rooms, count }: Pick<Floor, 'rooms' | 'count'>, slots: number, wide: (text: string) => number): { rooms: Room[]; more: number } {
  let most = Math.min(count, slots)
  while (most > 0 && most < count && most + wide(`+${count - most}`) > slots) most--
  const [bad, busy] = [rooms.filter(({ light }) => light === 'failed' || light === 'stopped'), rooms.filter(({ light }) => light === 'working' || light === 'waiting')]
  const bads = Math.min(bad.length, Math.max(most - busy.length, Math.ceil(most / 3)))
  const kept = new Set([...bad.slice(0, bads), ...busy.slice(0, most - bads)])
  for (const room of rooms) if (kept.size < most) kept.add(room)
  const shown = rooms.filter(room => kept.has(room))
  return { rooms: [...shown, ...Array.from({ length: most - shown.length }, (): Room => ({ light: 'dark' }))], more: count - most }
}

/** Where the parts of a house stand, or undefined where the pane is too narrow for one. */
function planOf(floors: readonly Floor[], width: number, size: Size): { names: number; left: number; shaft: number; room: number; counts: number; costs: number } | undefined {
  const names = Math.min(MODEL, Math.max(0, ...floors.map(({ name }) => modelName(name).length)))
  const counts = Math.max(COUNT, ...floors.map(({ count }) => String(count).length))
  const costs = width >= 44 ? Math.max(COST, ...floors.map(({ cost }) => cost.length)) : 0
  const [left, shaft] = [names + 3, size === 'tall' ? SHAFT : LOW_SHAFT]
  const room = Math.min(2 * MOST, width - left - shaft - 5 - counts - (costs ? 2 + costs : 0))
  return floors.length && room >= LEAST ? { names, left, shaft, room, counts, costs } : undefined
}

type Glyphs = { rail: string; gap: string; wall: string; windows: Readonly<Record<Light, string>>; up: readonly string[] }
// Each window has a shape of its own. The list's mark for what was stopped, a filled square, would look like a lit one here.
const GLYPHS: Readonly<Record<'bars' | 'plain', Glyphs>> = {
  bars: { rail: '─', gap: '╌', wall: '│', windows: { working: '▆', waiting: '▂', failed: '✗', stopped: '▬', dark: '□' }, up: ['▂', '▄', '▆'] },
  plain: { rail: '-', gap: '.', wall: '|', windows: { working: '*', waiting: '~', failed: 'x', stopped: '#', dark: '.' }, up: ['.', ':', '*'] },
}
export const glyphsOf = (manner: Manner): Glyphs => GLYPHS[manner === 'plain' ? 'plain' : 'bars']

/** One window. `up` says how far its light is, where that changes now. */
function windowCell({ light }: Room, model: string, manner: Manner, up?: number): Cell {
  const { windows, up: steps } = glyphsOf(manner)
  if (up === undefined ? light === 'dark' : up < 0) return { text: windows.dark, color: DARK }
  if (up !== undefined) return { text: steps[Math.min(up, 2)]!, color: lampOf(model) }
  return { text: windows[light], color: light === 'failed' ? FAILED : light === 'stopped' ? STOPPED : lampOf(model), ...(light === 'failed' || light === 'stopped' ? { strong: true as const } : {}) }
}

// He looks ahead, or to the side as he rides. `eyes`: the cells of his lower row with a black eye in them.
const [WAITS, RIDES] = [{ rows: ['▗▟█▙▖', '▗▙█▟▖'], eyes: [1, 3] }, { rows: ['▗▟█▙▖', '▗█▟▙▖'], eyes: [2, 3] }]
/** The porter, two rows of five cells, or one of three in a low house. */
function porter(size: Size, isLooking: boolean, manner: Manner): Cell[][] {
  const eye = (text: string): Cell => ({ text, color: INK, ground: PORTER })
  if (size === 'low') return [[...(manner === 'plain' ? 'o o' : isLooking ? ' ••' : '• •')].map(eye)]
  if (manner === 'plain') return [[...' /-\\ '].map(text => ({ text, color: PORTER })), [...'|o o|'].map(text => ({ text, color: PORTER }))]
  const { rows, eyes } = isLooking ? RIDES : WAITS
  return rows.map((row, down) => [...row].map((text, at): Cell => ({ text, color: PORTER, ...(down && eyes.includes(at) ? { ground: INK } : {}) })))
}

/** The house in cells, `width` at most, or undefined where it has no room. */
export function houseRows({ floors, lift }: House, width: number, size: Size, manner: Manner, motion?: Motion): Cell[][] | undefined {
  const plan = planOf(floors, width, size)
  if (!plan) return undefined
  const { names, left, shaft, room, counts, costs } = plan
  const { rail, gap, wall } = glyphsOf(manner)
  const [inner, end, isTall] = [left + shaft + 2, left + shaft + 2 + room, size === 'tall']
  const words = floors.map(({ said }) => (said ? folded(said, room - 2) : []))
  const highs = words.map(({ length }) => Math.max(1, length) + (isTall ? 1 : 0))
  const [top, tops] = [isTall ? 1 : 0, highs.map((_, at) => highs.slice(0, at).reduce((sum, one) => sum + one, 0))]
  const rows = top + highs.reduce((sum, one) => sum + one, 0) + (isTall ? 1 : 0)
  const grid = Array.from({ length: rows }, (): Cell[] => Array.from({ length: width }, () => ({ text: ' ' })))
  const put = (row: number, from: number, cells: readonly Cell[]): void => cells.forEach((cell, at) => {
    const old = grid[row]?.[from + at]
    if (old) grid[row]![from + at] = { ...(old.ground ? { ground: old.ground } : {}), ...cell }
  })
  const write = (row: number, from: number, text: string, look: Omit<Cell, 'text'>): void => put(row, from, [...text].map(letter => ({ text: letter, ...look })))
  const line = { color: WALL }
  if (isTall) for (const row of [0, rows - 1]) write(row, left - 1, rail.repeat(end - left + 3), line)
  for (let row = top; row < rows - top; row++) {
    write(row, left, ' '.repeat(end - left + 1), { ground: NIGHT })
    for (const at of [left, left + shaft + 1, end]) write(row, at, wall, line)
  }
  for (const [at, { name, isOut, count, cost, rooms }] of floors.entries()) {
    const row = top + tops[at]!
    const isBusy = rooms.some(({ light }) => light === 'working')
    const mark = chip(name, manner)[0]!
    write(row, 0, mark.text.slice(0, 1), mark.color && !isOut ? { color: mark.color } : { dim: true })
    write(row, 2, cut(modelName(name), names, manner), isBusy ? { strong: true } : { dim: true })
    if (isTall && at < floors.length - 1) write(row + highs[at]! - 1, left + shaft + 2, (isOut ? gap : rail).repeat(room), line)
    if (words[at]!.length) words[at]!.forEach((text, down) => write(row + down, inner + 1, text, { color: SAID }))
    else {
      const { rooms: shown, more } = windowsOf({ rooms, count }, Math.floor((room - 1) / 2), text => Math.ceil((text.length + 1) / 2))
      shown.forEach((one, step) => put(row, inner + 1 + 2 * step, [windowCell(one, name, manner, one.id === undefined ? undefined : motion?.lights[one.id])]))
      if (more) write(row, inner + 1 + 2 * shown.length, `+${more}`, { color: SAID })
    }
    if (!count) continue
    write(row, end + 3 + counts - String(count).length, String(count), isBusy ? { strong: true } : {})
    if (costs) write(row, end + 3 + counts + 2 + costs - cost.length, cost, { dim: true })
  }
  // Between two floors the lift stands on the row that is nearest.
  const rowAt = (floor: number): number => {
    const [from, to] = [Math.floor(floor), Math.ceil(floor)]
    return top + Math.round(tops[from]! + (tops[to]! - tops[from]!) * (floor - from))
  }
  const { lift: at, isRiding, way } = motion ?? { lift, isRiding: false }
  const car = rowAt(at)
  if (isTall) {
    for (let row = top; row < car; row++) write(row, left + 1 + (shaft - 1) / 2, wall, line)
    if (way) for (let row = rowAt(Math.min(...way)); row <= rowAt(Math.max(...way)) + 1; row++) write(row, left + shaft, wall, { color: STOPPED })
  }
  porter(size, isRiding && car % 2 === 1, manner).forEach((cells, down) => put(car + down, left + 1 + (isTall ? 1 : 0), cells))
  return grid
}

const isLike = (a: Cell, b: Cell): boolean => a.color === b.color && a.ground === b.ground && a.dim === b.dim && a.strong === b.strong
/** Rows of cells as a terminal's own elements, with neighbors that look the same in one. */
export function drawnRows(kit: Pick<TerminalKit, 'Box' | 'Text'>, rows: readonly (readonly Cell[])[]): RenderElement {
  return kit.Box({ flexDirection: 'column', children: rows.map(cells => {
    const runs = cells.reduce<Cell[]>((all, cell) => (all.length && isLike(all.at(-1)!, cell) ? [...all.slice(0, -1), { ...cell, text: all.at(-1)!.text + cell.text }] : [...all, cell]), [])
    return kit.Text({ wrap: 'truncate-end', children: runs.map(({ text, color, ground, dim, strong }) => kit.Text({
      ...(color ? { color } : {}), ...(ground ? { backgroundColor: ground } : {}), ...(dim ? { dimColor: true } : {}), ...(strong ? { weight: 'semibold' as const } : {}), children: text,
    })) })
  }) })
}
