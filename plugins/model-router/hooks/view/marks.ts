// The words, marks and colors every drawing shares, so that a model or a state looks the same wherever it is shown.
// Nothing here holds a model's version or price: a version shown is read from the name of the model that ran.
import type { Elements, RenderElement } from 'claude-code'
import { money } from '../core/text'
export { isTelling, money } from '../core/text'

// `bars` draws in a terminal, `plain` in one where only ASCII is sure to draw, `spoken` in one that a screen reader reads, `app` everywhere
// else.
export type Manner = 'bars' | 'plain' | 'spoken' | 'app'
/** `back` is the ground behind the text, in a terminal. */
export type Part = { text: string; color?: string; back?: string; dim?: true; strong?: true; struck?: true }

// One color and one mark per family. The name always sits beside them. The hexes are for an app's
// drawings, which no theme color reaches: `mid` reads on a light page and a dark one, `dark` on the map's own dark ground.
export const [NEUTRAL, BAD, HALTED] = ['#8A8F98', '#D9505C', '#B97D12'] // each reads on a light page and a dark one
type Family = 'haiku' | 'sonnet' | 'opus' | 'fable'
type Style = { name: string; color: string; bar: string; plain: string; bars: number; mid: string; dark: string }
export const FAMILIES: Readonly<Record<Family, Style>> = {
  haiku: { name: 'Haiku', color: 'planMode', bar: '▁', plain: '.', bars: 1, mid: '#1F9A84', dark: '#23A48C' },
  sonnet: { name: 'Sonnet', color: 'suggestion', bar: '▃', plain: 'o', bars: 2, mid: '#6B7CF5', dark: '#7E90FA' },
  opus: { name: 'Opus', color: 'claude', bar: '▅', plain: 'O', bars: 3, mid: '#D06A45', dark: '#D97757' },
  fable: { name: 'Fable', color: 'autoAccept', bar: '▇', plain: '@', bars: 4, mid: '#9A5FF0', dark: '#A872F5' },
}
export const ORDER = Object.keys(FAMILIES) as Family[]
export const ROUTE = 'warning' // the way from the model a call would have run on to the one it runs on

export type State = 'working' | 'done' | 'failed' | 'stopped' | 'waiting' | 'ended'
const STATES: Readonly<Record<State, { mark: string; plain: string; color?: string }>> = {
  working: { mark: '●', plain: '*' },
  done: { mark: '✓', plain: 'v' },
  failed: { mark: '✗', plain: 'x', color: 'error' },
  stopped: { mark: '■', plain: '#', color: 'warning' },
  waiting: { mark: '○', plain: '~' },
  ended: { mark: '○', plain: '~' },
}

export function stateOf(status: string): State {
  if (status === 'completed') return 'done'
  if (status === 'failed') return 'failed'
  if (status === 'killed') return 'stopped'
  if (status === 'ended') return 'ended'
  return status === 'idle' || status === 'waiting' ? 'waiting' : 'working'
}

/** Whether an agent, or its light, stands for a failure or a stop. */
export const isBad = (state: string): state is 'failed' | 'stopped' => state === 'failed' || state === 'stopped'

/** Before a group that a press opens, and one that is open. */
export const foldMark = (isOpen: boolean, manner: Manner): string => (manner === 'plain' ? (isOpen ? '-' : '+') : isOpen ? '▾' : '▸')
export const stateMark = (state: State, manner: Manner): string => STATES[state][manner === 'plain' ? 'plain' : 'mark']
export const stateColor = (state: State): string | undefined => STATES[state].color
/** An agent's mark in a terminal, with the color of its state, or of its model while it goes on. One that is over has none, since some themes give Opus the
 *  red of a failure. */
export function markOf(state: State, model: string | undefined, manner: Manner): Part {
  const [text, isOver] = [stateMark(state, manner), state === 'done' || state === 'ended']
  const color = stateColor(state) ?? (isOver ? undefined : styleOf(model)?.color)
  return { text, ...(color ? { color } : isOver ? { dim: true } : {}) }
}

// A model's name can come from a repository's settings, so only a short plain one is drawn.
const PLAIN_NAME = /^[A-Za-z0-9._:/@[\]-]{1,100}$/
const WORD = /^[a-z]{1,12}$/
export const plainName = (value: unknown): string | undefined => typeof value === 'string' && PLAIN_NAME.test(value) ? value : undefined
export const word = (value: unknown): string | undefined => typeof value === 'string' && WORD.test(value) ? value : undefined
// A terminal's escape codes: a string up to its end, one of a color or the cursor, or a short one.
const ESCAPES = /\u001b[\]PX^_][^\u0007\u001b]*(?:\u0007|\u001b\\)|(?:\u001b\[|\u009b)[0-?]*[ -/]*[@-~]|\u001b[ -/]*[0-~]/g
/** What the eye takes for one letter: a flag, an emoji with its color and those joined to it, a keycap, or a letter with its accents. */
const LETTERS = /\p{RI}{2}|\p{Extended_Pictographic}[\ufe0f\p{EMod}]?(?:\u200d\p{Extended_Pictographic}[\ufe0f\p{EMod}]?){0,4}|[0-9#*]\ufe0f\u20e3|\P{M}\p{M}{0,4}|\p{M}/gsu
export const lettersOf = (text: string): readonly string[] => text.match(LETTERS) ?? []
/** A task's name is the model's own text: one line of it, with no control character, and no bidi or zero-width one to reorder or hide it, but for the one
 *  that joins two emoji. A long one ends in `…`. */
export function tidy(text: string, most = 120): string {
  const all = text.replace(ESCAPES, '\u001b').replace(/ ?(?:\u001b ?)+/g, codes => (codes.includes(' ') ? ' ' : ''))
    .replace(/(?!(?<=\p{Extended_Pictographic}[\ufe0f\p{EMod}]?)\u200d(?=\p{Extended_Pictographic}))\p{Cf}/gu, '').replace(/[\u0000-\u001f\u007f-\u009f\u2028\u2029]+/g, ' ').trim()
  if ([...all].length <= most) return all
  let [kept, length] = ['', 1]
  for (const letter of lettersOf(all)) {
    if ((length += [...letter].length) > most) break
    kept += letter
  }
  return `${kept.trimEnd()}…`
}

const titled = (name: string): string => name.charAt(0).toUpperCase() + name.slice(1)
/** An ID without what a provider writes after the version: `-20251001`, `@20251001`, `-v1:0`. */
const bare = (model: string): string => (model.toLowerCase().split('[')[0] ?? '').replace(/-v\d+(?::\d+)?$/, '').replace(/[-@]\d{8}$/, '')

/** The family that a name says, the strongest of several. */
export function familyOf(model: string | undefined): Family | undefined {
  const name = (model ?? '').toLowerCase()
  return name.includes('mythos') ? 'fable' : ORDER.filter(family => name.includes(family)).at(-1)
}
export const styleOf = (model: string | undefined): Style | undefined => {
  const family = familyOf(model)
  return family && FAMILIES[family]
}

/** The family and its version for a full ID, the family alone for an alias, the same for a family not known here, and any other name as it was given. */
export function modelName(model: string): string {
  const id = bare(model)
  const known = id.includes('mythos') ? 'Mythos' : styleOf(model)?.name
  const name = known ?? /^claude-([a-z]{2,20})(?:-\d{1,2}){0,2}$/.exec(id)?.[1] ?? (WORD.test(id) ? id : undefined)
  if (!name) return model
  const version = /claude-[a-z]+-(\d{1,2})(?:-(\d{1,2}))?$/.exec(id) // a gateway's own name can end in a number of its own
  return titled(name) + (version ? ` ${version[1]}${version[2] ? `.${version[2]}` : ''}` : '')
}

export const MODEL = 12 // the most cells a model's name takes where others stand under it. Claude's own take 10
/** A name in `most` cells. Of a longer one, such as a gateway's, the last part tells the most. */
export function cut(name: string, most: number, manner: Manner): string {
  if (name.length <= most) return name
  const [gone, last] = [manner === 'plain' ? '...' : '…', name.split('/').at(-1) || name]
  return last !== name && `${gone}/${last}`.length <= most ? `${gone}/${last}` : last.slice(0, most - gone.length) + gone
}

export const modelMark = (model: string | undefined, manner: Manner): string => {
  const style = styleOf(model)
  return style ? (manner === 'plain' ? style.plain : style.bar) : manner === 'plain' ? '?' : '◆'
}

const hasMarks = (manner: Manner): boolean => manner === 'bars' || manner === 'plain'

/** A model's mark and name, the mark held to the name's first word. Only the terminal's marks are characters: an app draws its own beside the name, and a screen reader would read them
 *  out. The name has no color, since the shades that some themes have are too faint to read as text. */
export function chip(model: string, manner: Manner, dim = false): Part[] {
  const color = styleOf(model)?.color
  const faint = dim ? { dim: true as const } : {}
  return [...(!hasMarks(manner) ? [] : [{ text: held(`${modelMark(model, manner)} `, manner), ...(color ? { color } : {}), ...faint }]), { text: modelName(model), ...faint }]
}

/** Words that the person has to see. The colors for that can't be read on the ground of a terminal's pane in the ANSI themes, so there they stand out by weight,
 *  in the one color that can in each theme (measured on 2.1.358). */
export const urgent = (text: string, color: string, manner: Manner): Part => (manner === 'app' ? { text, color } : { text, color: 'text', strong: true })

/** The four marks in order, weakest first: the plugin's own sign, with a gap after it. */
export const sign = (manner: Manner): Part[] => (hasMarks(manner) ? [...ORDER.map(family => ({ text: modelMark(family, manner), color: FAMILIES[family].color })), { text: ' ' }] : [])

/** Words that stay on one line. The space for it is not ASCII, and a screen reader needs none. */
export const held = (text: string, manner: Manner): string => (manner === 'plain' || manner === 'spoken' ? text : text.replaceAll(' ', '\u00a0'))
// No line starts with a dot.
export const dot = (manner: Manner): Part => ({ text: manner === 'plain' ? ' - ' : manner === 'spoken' ? ', ' : '\u00a0· ', dim: true })
export const joined = (groups: readonly (readonly Part[])[], manner: Manner): Part[] =>
  groups.filter(group => group.length).flatMap((group, at) => (at ? [dot(manner), ...group] : [...group]))
export const size = (parts: readonly Part[]): number => parts.reduce((sum, part) => sum + part.text.length, 0)
/** Neighbors that look the same become one part, so that a row of cells is a few nodes. */
export function merged(parts: readonly Part[]): Part[] {
  const out: Part[] = []
  for (const part of parts) {
    const last = out.at(-1)
    if (last && last.color === part.color && last.back === part.back && last.dim === part.dim && last.strong === part.strong) out[out.length - 1] = { ...last, text: last.text + part.text }
    else if (part.text) out.push(part)
  }
  return out
}
export const textOf = (parts: readonly Part[]): string => parts.map(part => part.text).join('')

// Letters of two cells: Chinese, Japanese, Korean, emoji, and a sign that is drawn as one.
const WIDE = /[\u1100-\u115f\u2e80-\ud7ff\uf900-\ufaff\ufe30-\ufe6f\uff00-\uff60\uffe0-\uffe6\u{20000}-\u{3ffff}]|\p{Emoji_Presentation}|\p{Extended_Pictographic}[\ufe0f\u200d]|\ufe0f\u20e3/u
export const cellsOf = (text: string): number => lettersOf(text).reduce((sum, letter) => sum + (WIDE.test(letter) ? 2 : 1), 0)
/** A text in `most` cells. Of a longer one its start, and a sign that it goes on. */
export function clipped(text: string, most: number, manner: Manner): string {
  if (cellsOf(text) <= most) return text
  const gone = manner === 'plain' ? '...' : '…'
  let [kept, cells] = ['', gone.length]
  for (const letter of lettersOf(text)) {
    if ((cells += cellsOf(letter)) > most) break
    kept += letter
  }
  return kept.trimEnd() + gone
}
/** The rows a text takes in `room` cells, as Claude Code wraps it: after a full row the next begins with the space, and a word longer than a row
 *  begins on the one before where it then takes fewer. */
export function rowsOf(text: string, room: number): number {
  let [rows, end] = [1, 0]
  const put = (cells: number): void => { [rows, end] = end && end + cells > room ? [rows + 1, cells] : [rows, end + cells] }
  for (const [at, word] of text.split(' ').entries()) {
    if (at) put(1)
    const cells = cellsOf(word)
    if (cells <= room) put(cells)
    else {
      if (Math.ceil(cells / room) <= Math.ceil((cells - (room - end)) / room)) end = room
      for (const letter of lettersOf(word)) put(cellsOf(letter))
    }
  }
  return rows
}

/** In whole seconds that are over, as Claude Code's own list has it. */
export function lasted(ms: number): string {
  const seconds = Math.max(0, Math.floor(ms / 1000))
  const [minutes, hours] = [Math.floor(seconds / 60), Math.floor(seconds / 3600)]
  if (hours) return `${hours}h ${minutes % 60}m`
  return minutes ? `${minutes}m ${seconds % 60}s` : `${seconds}s`
}

/** A cost in whole dollars. */
export const dollars = (usd: number): string => money(Math.round(usd)).replace(/\.\d+$/, '')

/** The time of day, on the person's own clock. */
export const clock = (at: number): string => [new Date(at).getHours(), new Date(at).getMinutes()].map(part => String(part).padStart(2, '0')).join(':')

/** "870", "21.5k", "1.2M". */
export function short(count: number): string {
  if (count < 1000) return String(Math.round(count))
  return count < 999_950 ? `${(count / 1000).toFixed(1)}k` : `${(count / 1e6).toFixed(1)}M`
}

export type Kit = Elements[keyof Elements]
type Wrap = 'wrap' | 'truncate-end'

/** One line of text. The parts nest in one Text, so a surface lays them out as the one line they are. */
export function line(kit: Pick<Kit, 'Text'>, parts: readonly Part[], wrap: Wrap = 'truncate-end'): RenderElement {
  return kit.Text({
    wrap,
    children: parts.length ? parts.map(({ text, color, back, dim, strong, struck }) => kit.Text({
      ...(color ? { color } : {}), ...(back ? { backgroundColor: back } : {}), ...(dim ? { dimColor: true } : {}), ...(strong ? { weight: 'semibold' as const } : {}), ...(struck ? { strikethrough: true } : {}),
      children: text,
    })) : ' ',
  })
}

/** The same on the ground of a terminal's pane. That is gray in the dark ANSI theme, where only words of the color `text` or dimmed ones can be read. */
export const paneLine = (kit: Pick<Kit, 'Text'>, parts: readonly Part[], wrap?: Wrap): RenderElement =>
  line(kit, parts.map(part => (part.color || part.back || part.dim || !part.text.trim() ? part : { ...part, color: 'text' })), wrap)

/** Rows of a picture, each a line. */
export const rowsIn = (kit: Pick<Elements['terminal'], 'Box' | 'Text'>, rows: readonly (readonly Part[])[]): RenderElement => kit.Box({ flexDirection: 'column', children: rows.map(row => paneLine(kit, merged(row))) })
