// What the tests of the drawings share: the tree that a surface would build, its words as a person reads them, and how Claude Code lays it out.
import { readdirSync } from 'node:fs'
import { join } from 'node:path'
import { ROOT } from './load.ts'
import type { Shown } from '../../plugins/model-router/hooks/view/facts.ts'
import type { Agent, Board, Gone, Routes } from '../../plugins/model-router/hooks/view/ladder.ts'
import type { Look } from '../../plugins/model-router/hooks/view/looks/look.ts'

export const NOW = new Date(2026, 11, 28, 15, 20).getTime()
export const MINUTE = 60_000
const none = async (): Promise<void> => {}
/** The buttons of a pane, none of which does a thing. */
export const ACTS: Shown['acts'] = { route: none, retry: none, close: none, unfold: none, open: none, putAway: none, look: none }

export const FAMILIES = ['haiku', 'sonnet', 'opus', 'fable'] as const
/** The table of models that a session has. */
export const VIEW: Routes = {
  session: { model: 'opus', effort: 'medium' }, rungs: FAMILIES.map(name => ({ name })),
  routes: { t0: { model: 'haiku', why: 'it only finds and reads' }, t1: { model: 'sonnet', was: 'opus', why: 'your limit is Sonnet' } },
}
export const MODELS = ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6', 'claude-fable-5-2']
/** A session of `count` agents, the last `working` of them at work, as the board has it: 30 have a row and the others are counted. */
export function session(count: number, working: number): { board: Board; gone: Gone[] } {
  const agents = Array.from({ length: count }, (_, at): Agent => ({
    id: `a${at}`, name: `task ${at}`, model: MODELS[at % 4]!, call: `t${at % 4}`, usd: 0.25, started: NOW - (count - at) * 3 * MINUTE,
    ...(at >= count - working ? { status: 'running' } : { status: at % 11 === 4 ? 'failed' : at % 17 === 6 ? 'killed' : 'completed', ms: 2 * MINUTE }),
  }))
  const gone = agents.slice(0, -30).map(row => ({ row, past: { at: new Date(row.started! + row.ms!).setMinutes(0, 0, 0), status: row.status, model: FAMILIES[MODELS.indexOf(row.model!)]!, count: 1, usd: 0.25 } }))
  return { board: { model: 'claude-opus-5-6', routing: true, ...(working ? { now: NOW } : {}), agents: agents.slice(-30), ...(gone.length ? { past: gone.map(({ past }) => past) } : {}) }, gone }
}
export const shown = (look: Look, more: Partial<Shown> = {}): Shown => ({ view: VIEW, manner: 'bars', now: NOW, look, acts: ACTS, ...more })

// The files that Claude Code draws on a thread of their own, by the name that a look gives a `Client`.
const LOOKS = join(ROOT, 'plugins/model-router/hooks/view/looks')
export const MOVING: Record<string, (props: any, surface: any) => any> = Object.fromEntries(await Promise.all(readdirSync(LOOKS).filter(name => name.endsWith('-moving.ts'))
  .map(async name => [`./${name}`, (await import(`../../plugins/model-router/hooks/view/looks/${name}`)).default])))
/** What a moving part draws where nothing may move. */
export const stillOf = ({ props }: Node): any => MOVING[props.module]!(props.props, { elements: kit(), isWindowFocused: true, isMotionReduced: true, state: undefined, every: () => {}, setState: () => {} })

/** The words as a person reads them: a space that keeps two of them on one line looks like any other. */
export const plainly = (text: string): string => text.replaceAll('\u00a0', ' ')

// What a surface builds from the constructors: the tree as plain objects.
export type Node = { type: string; props: Record<string, any> }
export const kit = (): any => ({ ...Object.fromEntries(['Box', 'Text', 'Button', 'Svg', 'Markdown'].map(type => [type, (props: object): Node => ({ type, props: props as Record<string, any> })])), Client: moving })
/** Claude Code refuses the whole pane over a `Client` whose props hold undefined, or more than 100,000 letters. */
function moving(props: any): Node {
  const text = JSON.stringify(props.props, (key, value) => { if (value === undefined) throw new Error(`Client "${props.key}" props holds undefined at ${key}`); return value })
  if (text.length > 100_000) throw new Error(`Client "${props.key}" has too many props`)
  return { type: 'Client', props }
}
export const below = (node: any): any[] => (Array.isArray(node) ? node : node?.props ? [node.props.children].flat() : []).filter(Boolean)
export const all = (node: any, type: string): Node[] => [...(node?.type === type ? [node] : []), ...below(node).flatMap(one => all(one, type))]
/** Every line of text, and the words of every button and picture, top to bottom, with the spaces that keep two words on one line. */
export function raw(node: any): string[] {
  if (typeof node === 'string') return [node]
  if (node?.type === 'Text') return [below(node).flatMap(raw).join('')]
  if (node?.type === 'Client') return raw(stillOf(node))
  if (node?.type === 'Markdown') return [node.props.text]
  return [...(node?.props?.label ? [`[${node.props.label}]`] : []), ...(node?.props?.alt ? [`(${node.props.alt})`] : []), ...below(node).flatMap(raw)]
}
/** The same as a person reads it. */
export const said = (node: any): string[] => raw(node).map(plainly)

// How Claude Code lays the pane out, written apart from the pane's own count of its rows: a text wraps at its spaces, a row's last part keeps its width.
const breaks: RegExp[] = []
const wrapped = (text: string, room: number): number => (text.match(breaks[room] ??= new RegExp(`\\S{${room}}|(?! ).{0,${room - 1}}\\S(?= |$)`, 'g')) ?? ['']).length
const LETTERS = new Intl.Segmenter()
const across = (text: string): number => (/^[ -~]*$/.test(text) ? text.length : [...LETTERS.segment(text)].reduce((sum, { segment }) => sum + (/[\u2e80-\u9fff]|\ufe0f|\p{Emoji_Presentation}/u.test(segment) ? 2 : 1), 0))
type Size = { rows: number; cells: number }
const sizes = new WeakMap<object, Map<number, Size>>()
export function sizeOf(node: any, room = Infinity): Size {
  if (!sizes.has(node)) sizes.set(node, new Map())
  const known = sizes.get(node)!
  if (!known.has(room)) known.set(room, measured(node, room))
  return known.get(room)!
}
function measured(node: any, room: number): Size {
  if (node.type === 'Text') {
    const [text] = raw(node) as [string]
    return { rows: node.props.wrap === 'wrap' && room < Infinity ? wrapped(text, room) : 1, cells: Math.min(room, across(text)) }
  }
  if (node.type === 'Client') return { rows: node.props.height, cells: node.props.width }
  if (node.type === 'Button') return node.props.label ? { rows: 1, cells: node.props.label.length + 4 } : sizeOf(node.props.children, room)
  const { flexDirection, flexWrap, rowGap = 0, columnGap = 0, paddingLeft = 0, paddingRight = 0, width = room } = node.props
  const [inner, inside] = [Math.min(width, room) - paddingLeft - paddingRight, below(node)]
  if (flexDirection === 'column') return { rows: inside.reduce((sum, one) => sum + sizeOf(one, inner).rows, rowGap * Math.max(0, inside.length - 1)), cells: Math.max(0, ...inside.map(one => sizeOf(one).cells)) }
  const cells = inside.map(one => sizeOf(one).cells)
  if (flexWrap) return { rows: cells.reduce(([rows, end], one) => (end && end + one > inner ? [rows + 1, one + columnGap] : [rows, end + one + columnGap]), [1, 0])[0]!, cells: inner }
  const whole = cells.reduce((sum, one) => sum + one, columnGap * (inside.length - 1))
  const gives = inside.findIndex(one => one.props.flexShrink !== 0 && one.props.wrap !== undefined || one.props.flexShrink === 1)
  return { rows: Math.max(...inside.map((one, at) => sizeOf(one, at === gives ? inner - whole + cells[at]! : undefined).rows)), cells: whole }
}

/** The agents a pane has a row for, and how many its groups count. */
export function listed(pane: any, agents: readonly Agent[]): { own: string[]; grouped: number } {
  const keys = all(pane, 'Button').map(({ props }) => String(props.key))
  const groups = all(pane, 'Button').filter(({ props }) => /^(?:hour|day)-|^before$/.test(props.key))
  const grouped = groups.flatMap(group => said(group)).reduce((sum, text) => sum + [...text.matchAll(/(\d+) (?:done|failed|stopped|ended|waiting)/g)].reduce((all, [, count]) => all + Number(count), 0), 0)
  return { own: agents.map(({ id }) => id).filter(id => keys.includes(`agent-${id}`)), grouped }
}

/** Each text of a pane that wraps, with the cells it has where Claude Code lays it out. */
export function rooms(node: any, room: number): [text: string, room: number][] {
  if (node.type === 'Text') return node.props.wrap === 'wrap' ? [[raw(node)[0]!, room]] : []
  if (node.type === 'Client' || node.props.label) return []
  if (node.type === 'Button') return rooms(node.props.children, room)
  const { flexDirection, flexWrap, columnGap = 0, paddingLeft = 0, paddingRight = 0, width = room } = node.props
  const [inner, inside] = [Math.min(width, room) - paddingLeft - paddingRight, below(node)]
  if (flexDirection === 'column' || flexWrap) return inside.flatMap(one => rooms(one, inner))
  const cells = inside.map(one => sizeOf(one).cells)
  const over = Math.max(0, cells.reduce((sum, one) => sum + one, columnGap * (inside.length - 1)) - inner)
  const gives = inside.findIndex(one => one.props.flexShrink !== 0)
  return inside.flatMap((one, at) => rooms(one, cells[at]! - (at === gives ? over : 0)))
}
/** The most cells by which a part of a pane that can't give way stands past its edge. */
export function past(node: any, room: number): number {
  if (node.type === 'Text' || node.type === 'Client' || node.props.label) return 0
  if (node.type === 'Button') return past(node.props.children, room)
  const { flexDirection, flexWrap, columnGap = 0, paddingLeft = 0, paddingRight = 0, width = room } = node.props
  const [inner, inside] = [Math.min(width, room) - paddingLeft - paddingRight, below(node)]
  const stiff = flexDirection === 'column' || flexWrap ? 0 : inside.filter(one => one.props.flexShrink === 0 || one.props.wrap !== 'wrap' && one.type === 'Text').reduce((sum, one) => sum + sizeOf(one).cells, columnGap * (inside.length - 1))
  return Math.max(width - room, stiff - inner, ...inside.map(one => past(one, inner)))
}
