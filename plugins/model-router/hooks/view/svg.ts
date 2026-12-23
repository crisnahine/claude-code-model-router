// The drawings an app shows as pictures. The map keeps its own dark ground, like the plugin's logo, so it reads the same on a light page
// and a dark one; the small marks use one shade that reads on both. A picture changes only when an agent starts, ends or moves.
import { folded } from './ladder'
import type { Bead, Ladder } from './ladder'
import { modelName, money, styleOf } from './marks'
import type { State } from './marks'

const [GROUND, EDGE, RAIL, INK, FAINT, ROUTE, FAILED] = ['#0F1828', '#22304B', '#2C3E60', '#E7EDF6', '#9BA9BD', '#FFB23E', '#FF8088']
const NEUTRAL = '#8A8F98'
const ROW = 34
const LEFT = 16
const COSTS = 62
const LETTER = 6 // about, of a map's quiet words. A name's letters take 8 at most
const APART = 14 // what an agent's mark needs beside the next one
const FACE = 'font-family="ui-sans-serif, -apple-system, system-ui, Segoe UI, sans-serif"'

const safe = (text: string): string => text.replace(/[&<>"']/g, one => `&#${one.charCodeAt(0)};`)
const svg = (width: number, height: number, body: string): string =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">${body}</svg>`

/** Four bars of rising height, as many of them filled as the family is strong; a diamond for a family not known here. */
function bars(model: string, x: number, y: number, shade: 'mid' | 'dark'): string {
  const style = styleOf(model)
  if (!style) return `<path d="M${x + 7} ${y}l5.5 6-5.5 6-5.5-6z" fill="${NEUTRAL}"/>`
  return [0, 1, 2, 3].map(at => `<rect x="${x + at * 3.75}" y="${y + 9 - at * 3}" width="2.75" height="${3 + at * 3}" rx="1" fill="${at < style.bars ? style[shade] : NEUTRAL}"${at < style.bars ? '' : ' opacity=".35"'}/>`).join('')
}

/** The bars beside a model's name, as tall as the line of text they lead. */
export const modelIcon = (model: string): string => svg(14, 17, bars(model, 0, 2, 'mid'))

/** What marks a state by its shape, at 0,0 and about 13 wide. `ink` is what the shape is cut out in. */
function shape(state: State, color: string, ink: string): string {
  const cut = `fill="none" stroke="${ink}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"`
  if (state === 'working') return `<circle class="halo" r="6.5" fill="none" stroke="${color}" stroke-width="1.5"/><circle r="4.5" fill="${color}"/>`
  if (state === 'done') return `<circle r="6.5" fill="${color}"/><path d="M-2.8 .2l2 2 3.8-4.2" ${cut}/>`
  if (state === 'failed') return `<circle r="6.5" fill="${color}"/><path d="M-2.3-2.3l4.6 4.6m0-4.6l-4.6 4.6" ${cut}/>`
  if (state === 'stopped') return `<rect x="-5.5" y="-5.5" width="11" height="11" rx="2.5" fill="${color}"/>`
  return `<circle r="5.25" fill="${ink}" stroke="${color}" stroke-width="1.8"/>`
}

const MOTION = '<style>.halo{animation:h 1.8s ease-out infinite;transform-origin:0 0}.way{stroke-dasharray:5 4;animation:w .9s linear infinite}'
  + '@keyframes h{from{transform:scale(.7);opacity:1}to{transform:scale(1.3);opacity:0}}@keyframes w{to{stroke-dashoffset:-9}}'
  + '@media (prefers-reduced-motion:reduce){.halo,.way{animation:none}}</style>'

export const stateIcon = (state: State, model: string | undefined): string =>
  svg(18, 18, `${state === 'working' ? MOTION : ''}<g transform="translate(9 9)">${shape(state, state === 'failed' ? '#D9505C' : state === 'stopped' ? '#B97D12' : styleOf(model)?.mid ?? NEUTRAL, state === 'done' || state === 'failed' ? '#FFFFFF' : 'none')}</g>`)

function wayOf({ at, from, state }: Bead, x: number, y: (row: number) => number): string {
  if (from === undefined) return ''
  const down = from < at ? 1 : -1
  return `<path class="${state === 'working' ? 'way' : ''}" d="M${x} ${y(from) + 4 * down}V${y(at) - 9 * down}" stroke="${ROUTE}" stroke-width="2" stroke-linecap="round"/>`
    + `<circle cx="${x}" cy="${y(from)}" r="3.5" fill="${GROUND}" stroke="${ROUTE}" stroke-width="2"/>`
}

/** The ladder as a map, `width` pixels wide. What each model cost joins it once every agent has rested, so that it isn't drawn anew each second. */
export function mapOf({ rungs, beads }: Ladder, width: number): { source: string; alt: string } {
  const isAtRest = beads.every(({ state }) => state !== 'working')
  const rails = Math.min(width / 2, LEFT + 30 + 8 * Math.max(...rungs.map(({ name }) => modelName(name).length)))
  const tally = 10 + 8 * Math.max(2, ...rungs.map(({ count }) => String(count).length)) // 8 for each digit
  const most = width - LEFT - (beads.length ? tally : 0)
  // In a narrow pane the rails need that room, and the cards under the map have the costs.
  const hasCosts = isAtRest && rungs.some(({ usd }) => usd) && most - COSTS - rails >= 5 * APART
  const end = most - (hasCosts ? COSTS : 0)
  const y = (row: number): number => ROW / 2 + 8 + row * ROW
  // The newest that fit are drawn. The counts and the text for a reader have them all.
  const room = end - rails - 12
  const drawn = beads.slice(-Math.floor(room / APART))
  const step = Math.min(ROW, room / Math.max(1, drawn.length))
  const x = (at: number): number => Math.round(rails + 4 + step * (at + 0.5))
  const color = (row: number): string => styleOf(rungs[row]!.name)?.dark ?? FAINT
  const lines = rungs.map(({ name, work, out, count, usd, isShort }, row) => {
    const said = out ?? (beads.length ? undefined : work)
    const isCrossed = count > 0 || drawn.some(({ at, from }) => from !== undefined && row >= Math.min(at, from) && row <= Math.max(at, from))
    const words = said && !isCrossed ? folded(said, Math.floor((width - LEFT - rails) / LETTER)) : []
    const rail = words.length ? words.map((text, at) => `<text x="${rails}" y="${y(row) + 4 + 14 * (at - (words.length - 1) / 2)}" font-size="12.5" fill="${FAINT}">${safe(text)}</text>`).join('')
      : `<path d="M${rails} ${y(row)}H${end}" stroke="${RAIL}" stroke-width="2" stroke-linecap="round"${out ? ' stroke-dasharray="2 6"' : ''}/>`
    return `<g${out ? ' opacity=".7"' : ''}>${bars(name, LEFT, y(row) - 6, 'dark')}<text x="${LEFT + 22}" y="${y(row) + 4.5}" font-size="13" font-weight="600" fill="${INK}">${safe(modelName(name))}</text></g>${rail}`
      + (count ? `<text x="${end + tally}" y="${y(row) + 4.5}" font-size="13" font-weight="600" text-anchor="end" fill="${INK}">${count}</text>` : '')
      + (hasCosts && usd ? `<text x="${width - LEFT}" y="${y(row) + 4.5}" font-size="12.5" text-anchor="end" fill="${FAINT}">${isShort ? '&gt;' : ''}${money(usd)}</text>` : '')
  })
  const height = rungs.length * ROW + 16
  const body = drawn.map((bead, at) => wayOf(bead, x(at), y)).join('')
    + drawn.map(({ state, at }, column) => `<g transform="translate(${x(column)} ${y(at)})">${shape(state, state === 'failed' ? FAILED : state === 'stopped' ? ROUTE : color(at), GROUND)}</g>`).join('')
  // What the drawing says, for a reader that can't see it.
  const told = rungs.map(({ name, work, out, count, usd, isShort }, row) => {
    const here = beads.filter(({ at }) => at === row)
    const each = (of: readonly string[]): [string, number][] => [...new Set(of)].map(one => [one, of.filter(other => other === one).length])
    const facts = count ? [...each(here.map(({ state }) => state)).map(([state, n]) => `${n} ${state}`), ...(count > here.length ? [`${count - here.length} earlier`] : []),
      ...each(here.flatMap(({ from }) => (from === undefined ? [] : [modelName(rungs[from]!.name)]))).map(([from, n]) => `${n} moved from ${from}`),
      ...(isAtRest && usd ? [`${isShort ? 'at least ' : ''}${money(usd)}`] : [])] : [out ?? (beads.length ? undefined : work) ?? 'no agent']
    return `${modelName(name)}: ${facts.join(', ')}`
  })
  return { alt: `${beads.length ? 'Where the agents ran' : 'The models, the strongest first'}. ${told.join('. ')}.`,
    source: svg(width, height, `${isAtRest ? '' : MOTION}<rect x=".5" y=".5" width="${width - 1}" height="${height - 1}" rx="12" fill="${GROUND}" stroke="${EDGE}"/><g ${FACE}>${lines.join('')}</g>${body}`) }
}
