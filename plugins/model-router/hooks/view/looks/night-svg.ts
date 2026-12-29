// The night shift as a picture for an app. It has its own night sky, so its words read the same on a light page and a dark one. What moves in it plays once,
// as the picture of an agent that has just started or ended is shown, and the picture then stands as it would without.
import { sumOf } from '../../core/usage'
import { wrapped } from '../ladder'
import { cut, isBad, MODEL, modelName } from '../marks'
import type { State } from '../marks'
import { bars, EDGE, FACE, FAILED, FAINT, GROUND, INK, plays, shadeOf, svg, words } from '../svg'
import { DARK, floorSum, lampOf, NIGHT, PORTER, STOPPED, WALL, windowsOf } from './night-house'
import type { Floor, House, Light } from './night-house'
import type { Actor, Scene } from './scene'

const [PADDING, ROOF, FLOOR, GROUND_ROW] = [14, 22, 46, 12]
const [SHAFT, PITCH, LINE] = [40, 14, 17] // the lift's shaft, and from a window to the next one and to the one under it
const [FEWEST, ROOMY, MOST] = [5, 9, 15] // windows side by side: the fewest of a house, what a floor's words need, and the most
const LINES = 3 // of words on a floor
const [LETTER, SMALL] = [8, 6.2] // about, of a name or a count, and of the words under it
const STRIP = 34 // the height of the line that a narrow pane has in place of the house
const HOUSES = [38, 64, 30, 52, 76, 44, 58, 34] // the height of those behind, one after the other
const [STRONG, QUIET, AT_END] = [`font-size="13" font-weight="600" fill="${INK}"`, `font-size="11.5" fill="${FAINT}"`, ' text-anchor="end"']
const PIXELS = ['...####...', '.########.', '..#o##o#..', '.########.'] // the porter: `#` is his body, `o` an eye

const rect = (x: number, y: number, width: number, height: number, fill: string, more = ''): string => `<rect x="${x}" y="${y}" width="${width}" height="${height}" fill="${fill}"${more}/>`

function porter(x: number, y: number): string {
  const runs = (of: RegExp, fill: string): string => `<path fill="${fill}" shape-rendering="crispEdges" d="${PIXELS.flatMap((row, at) => [...row.matchAll(of)].map(({ index, 0: { length } }) => `M${x + index * 3} ${y + at * 6}h${length * 3}v6h${-length * 3}z`)).join('')}"/>`
  return runs(/[#o]+/g, PORTER) + runs(/o/g, '#000000')
}

type Event = { agent: Actor; kind: 'start' | 'over' | 'fail'; at: number }
const FRESH = 4000 // the picture of an event is drawn again until then, always the same, so that it plays to its end
/** The last thing that happened, where that is just now. */
function eventOf({ agents, now }: Scene): Event | undefined {
  const all = agents.flatMap((agent): Event[] => [
    ...(agent.started === undefined || agent.state !== 'working' ? [] : [{ agent, kind: 'start' as const, at: agent.started }]),
    ...(agent.ended === undefined || agent.state === 'working' ? [] : [{ agent, kind: isBad(agent.state) ? 'fail' as const : 'over' as const, at: agent.ended }]),
  ])
  const last = all.reduce<Event | undefined>((late, one) => (late && late.at >= one.at ? late : one), undefined)
  return last && now - last.at < FRESH ? last : undefined
}

const lit = (x: number, y: number, color: string, more = ''): string => `<g${more}>${rect(x - 2, y - 2, 12.5, 16, color, ' rx="3" opacity=".25"')}${rect(x, y, 8.5, 12, color, ' rx="1"')}</g>`
function windowAt(light: Light, x: number, y: number, color: string, event?: Event['kind']): string {
  const unlit = rect(x + 0.5, y + 0.5, 7.5, 11, '#262B3D', ` rx="1" stroke="${DARK}" stroke-opacity=".75"`)
  if (light === 'working') return unlit + lit(x, y, color, event === 'start' ? ' class="up"' : '')
  const gone = event === 'over' || event === 'fail' ? lit(x, y, color, ` class="${event}" opacity="0"`) : ''
  if (light === 'waiting') return unlit + rect(x + 1, y + 7.5, 6.5, 3.5, color)
  if (light === 'failed') return `${rect(x, y, 8.5, 12, FAILED, ' rx="1"')}<path d="M${x + 2} ${y + 3.6}l4.5 4.6m0-4.6l-4.5 4.6" stroke="${NIGHT}" stroke-width="1.6"/>${gone}`
  if (light === 'stopped') return `${rect(x, y, 8.5, 12, STOPPED, ' rx="1"')}${rect(x + 2.5, y + 4, 3.5, 3.5, NIGHT)}${gone}`
  return unlit + gone
}

/** The first of these that a floor has says how it stands. */
const standsOf = ({ rooms, count, isOut }: Floor, working: number): [text: string, isLit?: true] => {
  if (working) return [`${working} working`, true]
  const [bad, waits] = [rooms.filter(({ light }) => isBad(light)).length, rooms.filter(({ light }) => light === 'waiting').length]
  return [bad ? `${bad} to look at` : waits ? `${waits} waiting` : isOut ? 'not in use' : count ? 'quiet' : '']
}

/** What the drawing says, for a reader that can't see it. */
function altOf({ floors }: House, { models, agents }: Scene): string {
  const told = models.map(({ name, states, count, usd, isShort }, at) => {
    const from = agents.filter(one => one.at === at && one.from !== undefined).map(one => modelName(models[one.from!]!.name))
    const moved = [...new Set(from)].map(name => `${from.filter(one => one === name).length} moved from ${name}`)
    const cost = states.working ? '' : sumOf(usd, isShort, floorSum)
    return `${modelName(name)}: ${count ? [...Object.entries(states).map(([state, n]) => `${n} ${state}`), ...moved, ...(cost ? [cost] : [])].join(', ') : floors[at]!.said}`
  })
  return `A house with a floor for each model, and a window for each agent. ${told.join('. ')}.`
}

/** A line with each model's count, where the pane has no room for the house. With too little for each model's window, those that are all dark go first. */
function stripOf(floors: readonly Floor[], width: number): string | undefined {
  type Tally = { name: string; count: string; light?: Light }
  const used = floors.filter(({ count }) => count).map(({ name, count, rooms }): Tally => {
    const light = (['failed', 'stopped', 'working', 'waiting'] as const).find(one => rooms.some(room => room.light === one))
    return { name, count: String(count), ...(light ? { light } : {}) }
  })
  const start = 12
  const laid = (isShown: (tally: Tally) => boolean) => {
    const parts = used.map(tally => ({ ...tally, hasWindow: isShown(tally), textAt: isShown(tally) ? 32 : 19 })).map(part => ({ ...part, room: part.textAt + 7.5 * part.count.length + 6 }))
    return { parts, spare: width - start - parts.reduce((sum, { room }) => sum + room, 0) }
  }
  const row = [laid(() => true), laid(({ light }) => !!light), laid(() => false)].find(({ spare }) => spare >= 0)
  if (!used.length || !row) return undefined
  let end = start
  return row.parts.map(({ name, count, light = 'dark', hasWindow, textAt, room }) => {
    const x = Math.round(end)
    end += Math.min(76, room + row.spare / row.parts.length)
    return bars(name, x, 11, 'dark') + (hasWindow ? windowAt(light, x + 19, 11, lampOf(name)) : '') + words(count, x + textAt, 21.5, STRONG)
  }).join('')
}

export function nightOf(house: House, scene: Scene, width: number): { source: string; alt: string } | undefined {
  const { floors, lift, last, from } = house
  const [alt, sky] = [altOf(house, scene), (height: number): string => rect(0.5, 0.5, width - 1, height - 1, GROUND, ` rx="12" stroke="${EDGE}"`)]
  const names = Math.max(64, LETTER * Math.min(MODEL, Math.max(0, ...floors.map(({ name }) => modelName(name).length))))
  const isBusy = (at: number): boolean => !!scene.models[at]!.states.working
  const costs = floors.map(({ cost }, at) => (isBusy(at) ? '' : cost)) // of a floor at work it changes each second, and the picture with it
  const sums = Math.max(LETTER * Math.max(3, ...floors.map(({ count }) => String(count).length)), SMALL * Math.max(8, ...floors.map(({ cost }) => cost.length)))
  const left = PADDING + names + 8
  const fits = (beside: number): number => Math.min(MOST, Math.floor((width - left - SHAFT - 9 - beside - PADDING) / PITCH))
  // With no agent nothing stands beside the house, so in a narrow pane its words get that room.
  const across = fits(10 + sums) < FEWEST || floors.some(({ count }) => count) ? fits(10 + sums) : Math.max(fits(10 + sums), Math.min(ROOMY, fits(0)))
  if (!floors.length) return undefined
  if (across < FEWEST) {
    const strip = stripOf(floors, width)
    return strip === undefined ? undefined : { alt, source: svg(width, STRIP, `${sky(STRIP)}<g ${FACE}>${strip}</g>`) }
  }
  const [inner, bottom] = [left + SHAFT, ROOF + FLOOR * floors.length]
  const [right, height] = [inner + across * PITCH + 9, bottom + GROUND_ROW]
  const end = right + 10 + sums
  const event = eventOf(scene)
  const drawn = floors.map((floor, at) => {
    const [y, { name, count, said, isOut }] = [ROOF + at * FLOOR, floor]
    const { rooms, more } = windowsOf(floor, 2 * across, text => Math.ceil((text.length * 7 + 4) / PITCH))
    const spot = (step: number): [number, number] => [inner + 8 + (step % across) * PITCH, y + 8 + Math.floor(step / across) * LINE]
    const lines = said ? wrapped(said, Math.floor((across * PITCH) / SMALL)) : []
    const told = lines.length > LINES ? [...lines.slice(0, LINES - 1), `${lines[LINES - 1]}…`] : lines
    const [stands, isLit] = standsOf(floor, scene.models[at]!.states.working ?? 0)
    return (at ? `<path d="M${inner} ${y}H${right}" stroke="${WALL}"${isOut ? ' stroke-dasharray="2 4"' : ''}/>` : '')
      + rooms.map((room, step) => windowAt(room.light, ...spot(step), lampOf(name), event && room.id === event.agent.id ? event.kind : undefined)).join('')
      + (more ? words(`+${more}`, spot(rooms.length)[0], spot(rooms.length)[1] + 10, QUIET) : '')
      + told.map((text, down) => words(text, inner + 8, y + FLOOR / 2 + 4 + 14 * (down - (told.length - 1) / 2), QUIET)).join('')
      + words(cut(modelName(name), MODEL, 'app'), PADDING, y + (stands ? 21 : 28), isBusy(at) || count ? STRONG : STRONG.replace(INK, FAINT))
      + (stands ? words(stands, PADDING, y + 36, isLit ? QUIET.replace(FAINT, lampOf(name)) : stands.endsWith('look at') ? QUIET.replace(FAINT, FAILED) : QUIET) : '')
      + (count ? words(String(count), end, y + (costs[at] ? 21 : 28), STRONG + AT_END) : '') + (costs[at] ? words(costs[at]!, end, y + 36, QUIET + AT_END) : '')
  }).join('')
  const behind = Array.from({ length: Math.max(0, Math.floor((width - PADDING - end - 24) / 30)) }, (_, at) => rect(end + 24 + at * 30, bottom - HOUSES[at % HOUSES.length]!, 27, HOUSES[at % HOUSES.length]!, '#18243B')).join('')
  const moon = width - end > 90 ? `<path d="M${width - 44} 22a11 11 0 1 0 11 15a9 9 0 0 1-11-15z" fill="#F3E7B8"/>` : ''
  const stars = [0.04, 0.17, 0.31, 0.46, 0.58, 0.69, 0.83, 0.95].map((part, at) => rect(Math.round(width * part), 6 + ((at * 5) % 9), 1.5, 1.5, INK, ' opacity=".7"')).join('')
  // The lift comes from where the agent before was brought, and fetches one that was moved from the floor its call would have gone to.
  const rides = event?.kind === 'start' && event.agent.id === last
  const [here, by] = [scene.agents.at(-2)?.at ?? floors.length - 1, rides ? from[last!] : undefined]
  const off = (floor: number): string => `transform:translateY(${(floor - lift) * FLOOR}px)`
  const isRide = rides && (here !== lift || by !== undefined)
  const style = !event ? '' : plays(`.up{animation:up 1.7s both}.over{animation:over 1.2s both}.fail{animation:fail 1.3s both}.lift{animation:ride 1.2s ease-in-out both}.way{animation:way 2.4s both}`
    + `@keyframes up{0%,70%{opacity:0}}@keyframes over{from{opacity:1}}@keyframes fail{0%,20%,50%{opacity:1}25%,45%,70%{opacity:0}}@keyframes way{0%,70%{opacity:1}}`
    + (isRide ? `@keyframes ride{from{${off(here)}}${by === undefined ? '' : `40%{${off(by)}}`}}` : '') )
  const y = ROOF + lift * FLOOR
  const cabin = `<g${isRide ? ' class="lift"' : ''}><path d="M${left + SHAFT / 2} ${y - floors.length * FLOOR}V${y + 6}" stroke="${WALL}"/>${rect(left + 3.5, y + 6.5, SHAFT - 7, FLOOR - 7, '#262B3D', ` stroke="${WALL}"`)}${porter(left + 5, y + FLOOR - 25)}</g>`
  const body = `${style}<defs><clipPath id="s">${rect(left, ROOF, SHAFT, FLOOR * floors.length, INK)}</clipPath></defs>${sky(height)}${stars}${moon}${behind}`
    + rect(left + 10, ROOF - 6, 20, 6, WALL) + rect(left + 0.5, ROOF + 0.5, right - left - 1, FLOOR * floors.length, NIGHT, ` stroke="${WALL}"`) + `<path d="M${inner} ${ROOF}V${bottom}" stroke="${WALL}"/>`
    + `<g ${FACE}>${drawn}</g><g clip-path="url(#s)">${cabin}</g>`
    + (by === undefined ? '' : `<path class="way" opacity="0" d="M${inner - 2} ${ROOF + (by + 0.5) * FLOOR}V${ROOF + (lift + 0.5) * FLOOR}" stroke="${STOPPED}" stroke-width="2.5"/>`)
    + `<path d="M12 ${bottom + 0.5}H${width - 12}" stroke="${WALL}"/>`
  return { alt, source: svg(width, height, body) }
}

/** An agent's state beside its name in the list. Nothing in it moves, since the house shows what happens. */
export function iconOf(state: State, model: string | undefined): string {
  const color = shadeOf(state, model)
  const drawn = state === 'working' ? `<circle r="5.5" fill="${color}"/>` : state === 'done' ? `<circle r="6.3" fill="none" stroke="${color}" stroke-width="1.4"/><path d="M-2.8 .2l2 2 3.8-4.2" fill="none" stroke="${color}" stroke-width="1.7"/>`
    : state === 'failed' ? `<circle r="6.5" fill="${color}"/><path d="M-2.3-2.3l4.6 4.6m0-4.6l-4.6 4.6" stroke="#FFFFFF" stroke-width="1.8"/>`
      : state === 'stopped' ? rect(-5.5, -5.5, 11, 11, color, ' rx="2.5"') : `<circle r="5.25" fill="none" stroke="${color}" stroke-width="1.8"/>`
  return svg(18, 18, `<g transform="translate(9 9)">${drawn}</g>`)
}
