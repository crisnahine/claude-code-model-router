// The drawings an app shows as pictures. The map keeps its own dark ground, like the plugin's logo, so it reads the same on a light page
// and a dark one; the small marks use one shade that reads on both. A picture changes only when an agent starts, ends or moves.
import type { Bead, Ladder } from './ladder'
import { modelName, money, styleOf } from './marks'
import type { State } from './marks'

const [GROUND, EDGE, RAIL, INK, FAINT, ROUTE, FAILED] = ['#0F1828', '#22304B', '#2C3E60', '#E7EDF6', '#9BA9BD', '#FFB23E', '#FF8088']
const NEUTRAL = '#8A8F98'
const ROW = 34
const [LEFT, RAILS, TALLY] = [16, 116, 26]
const COSTS = 62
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
  const hasCosts = isAtRest && rungs.some(({ usd }) => usd)
  const end = width - LEFT - (beads.length ? TALLY : 0) - (hasCosts ? COSTS : 0)
  const y = (row: number): number => ROW / 2 + 8 + row * ROW
  const step = Math.min(ROW, (end - RAILS - 12) / Math.max(1, beads.length))
  const x = (at: number): number => Math.round(RAILS + 4 + step * (at + 0.5))
  const color = (row: number): string => styleOf(rungs[row]!.name)?.dark ?? FAINT
  const lines = rungs.map(({ name, work, out, count, usd, isShort }, row) => {
    const said = out ?? (beads.length ? undefined : work)
    const isCrossed = count > 0 || beads.some(({ from }) => from === row)
    const rail = said && !isCrossed ? `<text x="${RAILS}" y="${y(row) + 4}" font-size="12.5" fill="${FAINT}">${safe(said)}</text>`
      : `<path d="M${RAILS} ${y(row)}H${end}" stroke="${RAIL}" stroke-width="2" stroke-linecap="round"${out ? ' stroke-dasharray="2 6"' : ''}/>`
    return `<g${out ? ' opacity=".7"' : ''}>${bars(name, LEFT, y(row) - 6, 'dark')}<text x="${LEFT + 22}" y="${y(row) + 4.5}" font-size="13" font-weight="600" fill="${INK}">${safe(modelName(name))}</text>${rail}</g>`
      + (count ? `<text x="${end + TALLY}" y="${y(row) + 4.5}" font-size="13" font-weight="600" text-anchor="end" fill="${INK}">${count}</text>` : '')
      + (hasCosts && usd ? `<text x="${width - LEFT}" y="${y(row) + 4.5}" font-size="12.5" text-anchor="end" fill="${FAINT}">${isShort ? '&gt;' : ''}${money(usd)}</text>` : '')
  })
  const height = rungs.length * ROW + 16
  const body = beads.map((bead, at) => wayOf(bead, x(at), y)).join('')
    + beads.map(({ state, at }, column) => `<g transform="translate(${x(column)} ${y(at)})">${shape(state, state === 'failed' ? FAILED : state === 'stopped' ? ROUTE : color(at), GROUND)}</g>`).join('')
  const told = rungs.map(({ name, count }, row) => {
    const states = beads.filter(({ at }) => at === row).map(({ state }) => state)
    return `${modelName(name)}: ${count ? [...new Set(states)].map(state => `${states.filter(one => one === state).length} ${state}`).join(', ') : 'no agent'}`
  })
  return { alt: `Where the agents ran. ${told.join('. ')}.`,
    source: svg(width, height, `${isAtRest ? '' : MOTION}<rect x=".5" y=".5" width="${width - 1}" height="${height - 1}" rx="12" fill="${GROUND}" stroke="${EDGE}"/><g ${FACE}>${lines.join('')}</g>${body}`) }
}
