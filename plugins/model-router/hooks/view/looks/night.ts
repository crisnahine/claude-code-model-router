// The night shift: a house with a floor for each model, the strongest on top. A lit window is an agent at work, a dark one an agent that is done, and the
// porter's lift stands where the last one started.
import { modelMark, modelName, money, size, stateMark, styleOf } from '../marks'
import type { Part } from '../marks'
import { line } from '../parts'
import { WIDEST } from '../svg'
import { MARKS } from './look'
import type { Look, Picture, TerminalKit } from './look'
import { glyphsOf, houseRows } from './night-house'
import type { Floor, House, Light, Size } from './night-house'
import { iconOf, nightOf } from './night-svg'
import type { Actor, Model, Scene } from './scene'

const lightOf = ({ state, isSeen }: Pick<Actor, 'state' | 'isSeen'>): Light => (state === 'done' || state === 'ended' || isSeen ? 'dark' : state)
/** From $1,000 on with no cents, so that a floor keeps its width. */
const costOf = ({ usd, isShort }: Model): string => (usd ? `${isShort ? '>' : ''}${usd < 1000 ? money(usd) : money(Math.round(usd)).replace(/\.\d+$/, '')}` : '')

export function houseOf({ models, agents }: Scene): House {
  const isEmpty = models.every(({ count }) => !count)
  const latest = [...agents].reverse()
  const floors = models.map((model, floor): Floor => ({
    name: model.name, isOut: !!model.out, count: model.count, cost: costOf(model), ...(model.count ? {} : { said: model.out ?? (isEmpty ? model.work : undefined) ?? 'no agent' }),
    rooms: latest.filter(({ at }) => at === floor).map(one => ({ id: one.id, light: lightOf(one) })),
  }))
  const [last] = latest
  return { floors, lift: last?.at ?? Math.max(0, models.length - 1), ...(last ? { last: last.id } : {}), from: Object.fromEntries(agents.flatMap(({ id, from }) => (from === undefined ? [] : [[id, from]]))) }
}

/** The house as one line: each model that has agents, with how many of its windows are of each kind. Where that has no room, with how many agents it has. */
function lineOf({ models, agents, manner }: Scene, width: number): Part[] | undefined {
  const used = models.filter(({ count }) => count)
  const tint = (name: string): Pick<Part, 'color'> => (styleOf(name) ? { color: styleOf(name)!.color } : {})
  const mark = ({ name }: Model): Part => ({ text: `${modelMark(name, manner)} `, ...tint(name) })
  const { windows } = glyphsOf(manner)
  const told = (model: Model): Part[] => {
    const { name, count } = model
    const at = (light: Light, look: Omit<Part, 'text'>): [Part, number] => [{ text: windows[light], ...look }, agents.filter(one => models[one.at] === model && lightOf(one) === light).length]
    const open = [at('working', tint(name)), at('waiting', tint(name)), at('failed', { color: 'error', strong: true }), at('stopped', { color: 'warning', strong: true })]
    const some = [...open, [{ text: windows.dark, dim: true as const }, count - open.reduce((sum, [, n]) => sum + n, 0)] as [Part, number]]
    return some.filter(([, n]) => n).flatMap(([part, n]) => [{ ...part, text: ` ${part.text}` }, { text: String(n), ...(part.dim ? { dim: true as const } : {}) }])
  }
  // No bar beside a name, since it would look like one more window.
  const named = ({ name }: Model): Part[] => [{ text: modelName(name) }]
  const ways = [(model: Model) => [...named(model), ...told(model)], (model: Model) => [...named(model), { text: ` ${model.count}` }], (model: Model) => [mark(model), { text: String(model.count) }]]
  return used.length ? ways.map(way => used.flatMap((model, at) => [...(at ? [{ text: '   ' }] : []), ...way(model)])).find(parts => size(parts) <= width) : undefined
}

function terminal(kit: TerminalKit, scene: Scene, width: number): Picture[] {
  const [house, { manner }] = [houseOf(scene), scene]
  const houses = (['tall', 'low'] as const).flatMap((size: Size): Picture[] => {
    const rows = houseRows(house, width, size, manner)
    if (!rows) return []
    // At rest too, so that it sees the first agent start and the last one end. It has a timer only between.
    return [{ rows: rows.length, drawn: kit.Client({ key: 'night', module: './night-moving.ts', props: { house, width, size, manner }, width, height: rows.length }) }]
  })
  const parts = lineOf(scene, width)
  return [...houses, ...(parts ? [{ rows: 1, drawn: line(kit, parts) }] : [])]
}

const SIGNED = 6 // windows in the sign, before the words that count them
/** A lit window for each agent at work, and one mark for each that the person has not seen the end of. A dark one where nothing works. */
function sign({ agents, models, manner }: Scene): Part[] {
  if (manner === 'app' || manner === 'spoken') return []
  const latest = [...agents].reverse()
  const lit = latest.filter(({ state }) => state === 'working').map(({ at }): Part => ({ text: manner === 'plain' ? '*' : '▌', ...(styleOf(models[at]!.name) ? { color: styleOf(models[at]!.name)!.color } : {}) }))
  const bad = latest.filter(one => ['failed', 'stopped'].includes(lightOf(one))).map(({ state }): Part => ({ text: stateMark(state, manner), color: state === 'failed' ? 'error' : 'warning', strong: true }))
  const shown = [...lit.slice(0, SIGNED), ...bad.slice(0, SIGNED / 2)]
  return [...(shown.length ? shown : [{ text: glyphsOf(manner).windows.dark, dim: true as const }]), { text: ' ' }]
}

export const night: Look = {
  ...MARKS,
  name: 'night',
  title: 'the night shift',
  terminal,
  app: (kit, scene, width) => {
    const picture = nightOf(houseOf(scene), scene, width)
    return picture && kit.Svg({ ...picture, width: WIDEST })
  },
  sign,
  // What is done has no color, so that no model's red stands beside a failure's.
  mark: (state, model, manner) => (state === 'done' ? { text: stateMark(state, manner), dim: true } : MARKS.mark(state, model, manner)),
  stateIcon: (state, model) => ({ source: iconOf(state, model), width: 18, height: 18 }),
}
