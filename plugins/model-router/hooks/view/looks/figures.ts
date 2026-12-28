// The four figures of the cast, one for each family, and a fifth for a model that no family places. A pixel is half a cell wide and half a cell high, so
// about twice as high as wide. `#` is the body and `o` an eye. A cell has two colors, so the four pixels around an eye have no gap.
import { familyOf, NEUTRAL } from '../marks'

export type Eyes = 'open' | 'shut' | 'cross'
/** A pose, how many pixels it is off the ground, and how bright the end of the tassel is. */
export type Step = readonly [pose: string, up?: number, lamp?: 1 | 2]
/** What a figure does, a step for each beat: at work, as it hands an agent on, and glad of one that came or is done. */
type Moves = { works: readonly Step[]; gives: readonly Step[]; glad: readonly Step[] }
type Figure = Moves & { body: string; poses: Record<string, readonly string[]> }

export const INK = '#000000'
export const REST: Step = ['sit']
export const SORRY: Step = ['low']
export const NAP: Step = ['nap'] // eyes in the upper half of their cells with a cell between them, so that shut ones can be flat gaps
const GIVES: readonly Step[] = [['low'], ['sit', 1], ['sit', 1], REST]
const GLAD: readonly Step[] = [['low'], ['sit', 1], ['sit', 2], ['sit', 1], ['low'], REST]

const haiku: Figure = {
  body: '#23A48C',
  poses: {
    sit: ['..........', '.###..###.', '....##....', '..######..', '.##o##o##.', '.########.'],
    low: ['..........', '..........', '.###..###.', '...####...', '###o##o###', '##########'],
    up: ['.##....##.', '...####...', '..######..', '.##o##o##.', '.########.', '..##..##..'],
  },
  works: [['low'], ['up'], ['up', 1], ['up'], ['low'], REST],
  gives: GIVES,
  glad: [['low'], ['up'], ['up', 1], ['up'], ['low'], REST],
}
const sonnet: Figure = {
  body: '#7484F7',
  poses: {
    sit: ['............', '.##......##.', '.##########.', '.##o####o##.', '.##########.', '..###..###..'],
    left: ['............', '.##......##.', '.##########.', '.##o####o##.', '.##########.', '..###.......'],
    right: ['............', '.##......##.', '.##########.', '.##o####o##.', '.##########.', '.......###..'],
    nap: ['............', '............', '.##......##.', '.##########.', '.##o####o##.', '.##########.'],
    low: ['............', '............', '.##......##.', '.##########.', '.##o####o##.', '.##########.'],
  },
  works: [['left'], REST, ['right'], REST, ['left'], REST],
  gives: GIVES,
  glad: GLAD,
}
const opus: Figure = {
  body: '#D06A45',
  poses: {
    sit: ['############', '...######..#', '..########.#', '..##o##o##..', '..########..', '.##########.'],
    nap: ['############', '...######..#', '..########.#', '..########..', '.##o####o##.', '.##########.'],
    look: ['############', '...######.#.', '..##o##o##.#', '..########..', '..########..', '.##########.'],
    low: ['............', '############', '...######..#', '..##o##o##.#', '.##########.', '.##########.'],
  },
  works: [['look'], ['look', 0, 1], ['look', 0, 2], ['look', 0, 2], ['look', 0, 1], REST],
  gives: GIVES,
  glad: GLAD,
}
const fable: Figure = {
  body: '#A06AF3',
  poses: {
    sit: ['........###...', '.....#####....', '....######....', '##############', '...##o##o##...', '...########...'],
    sway: ['.......###....', '.....#####....', '....######....', '##############', '...##o##o##...', '...########...'],
    lean: ['.........###..', '.....######...', '....######....', '##############', '...##o##o##...', '...########...'],
    low: ['..............', '......######..', '....######....', '##############', '...##o##o##...', '..##########..'],
  },
  works: [['sway'], ['sway'], REST, ['lean'], ['lean'], REST],
  gives: GIVES,
  glad: GLAD,
}
const guest: Figure = {
  body: NEUTRAL,
  poses: {
    sit: ['............', '....####....', '..########..', '.##o####o##.', '..########..', '....####....'],
    low: ['............', '............', '..########..', '.##o####o##.', '.##########.', '...######...'],
    nap: ['............', '............', '....####....', '..########..', '.##o####o##.', '..########..'],
  },
  works: [['low'], ['low'], REST, REST, REST, REST],
  gives: GIVES,
  glad: GLAD,
}
const FIGURES = { haiku, sonnet, opus, fable } as const

export const figureOf = (model: string): Figure => { const family = familyOf(model); return family ? FIGURES[family] : guest }
/** Pixels across. In a terminal it takes half as many cells. */
export const acrossOf = (model: string): number => figureOf(model).poses.sit![0]!.length
const DEEP = 8 // pixels from the ground to as high as one hops

/** The pixels of a step, from the highest a hop goes down to the ground. */
export function pixelsOf(model: string, [pose, up = 0]: Step): string[] {
  const { poses } = figureOf(model)
  const rows = (poses[pose] ?? poses.sit)!
  const none = '.'.repeat(rows[0]!.length)
  return [...Array<string>(DEEP - rows.length - up).fill(none), ...rows, ...Array<string>(up).fill(none)]
}

/** One cell: its letter, and whether that is drawn in the body's color or in ink on it. */
export type Cell = { text: string; ink?: 'behind' | 'over' }
const QUADS = [' ', '▘', '▝', '▀', '▖', '▌', '▞', '▛', '▗', '▚', '▐', '▜', '▄', '▙', '▟', '█']

/** The cells of a step, two pixels by two in each. Without color the eyes are gaps in the body, flat ones where they are shut, and crossed ones are letters. */
export function cellsOf(model: string, step: Step, eyes: Eyes): Cell[][] {
  const pixels = pixelsOf(model, step)
  return Array.from({ length: DEEP / 2 }, (_, row) => {
    const [over, under] = [pixels[row * 2]!, pixels[row * 2 + 1]!]
    return Array.from({ length: over.length / 2 }, (_, at): Cell => {
      const four = [over[at * 2], over[at * 2 + 1], under[at * 2], under[at * 2 + 1]]
      const isEye = four.includes('o')
      if (isEye && eyes === 'cross') return { text: '×', ink: 'over' }
      if (isEye && eyes === 'shut') return { text: '▆', ink: 'behind' }
      return { text: QUADS[four.reduce((sum, one, bit) => sum + (one === '#' ? 1 << bit : 0), 0)]!, ...(isEye ? { ink: 'behind' } : {}) }
    })
  })
}

const [ACROSS, DOWN] = [4, 8] // of a pixel, in an app
/** The same as shapes for an app, with 0,0 at the figure's left over its highest hop. Each row of pixels is one shape where they touch. */
export function shapesOf(model: string, step: Step, eyes: Eyes, body: string): string {
  const rows = pixelsOf(model, step)
  const runs = (letter: RegExp, y: number): [number, number][] => [...rows[y]!.matchAll(letter)].map(({ index, 0: { length } }) => [index, length])
  const flat = rows.map((_, y) => runs(/[#o]+/g, y).map(([x, length]) => `M${x * ACROSS} ${y * DOWN}h${length * ACROSS}v${DOWN}h-${length * ACROSS}z`).join('')).join('')
  const look = rows.flatMap((_, y) => runs(/o/g, y).map(([x]) => {
    const [left, top] = [x * ACROSS, y * DOWN]
    if (eyes === 'open') return `M${left} ${top}h${ACROSS}v${DOWN}h-${ACROSS}z`
    if (eyes === 'shut') return `M${left - 2} ${top + 3}h${ACROSS + 4}v2h-${ACROSS + 4}z`
    return `M${left - 1.5} ${top + 1}l1.5-1.5 2 2.5 2-2.5 1.5 1.5-2 3 2 3-1.5 1.5-2-2.5-2 2.5-1.5-1.5 2-3z`
  })).join('')
  const lamp = step[2] ? `<circle cx="${rows[0]!.length * ACROSS + 1}" cy="${2 * DOWN + 2}" r="${step[2] > 1 ? 3.4 : 2}" fill="${body}"/>` : ''
  return `<path fill="${body}" d="${flat}"/><path fill="${INK}" d="${look}"/>${lamp}`
}
/** In pixels of an app. */
export const sizeOf = (model: string): { width: number; height: number } => ({ width: acrossOf(model) * ACROSS, height: DEEP * DOWN })
