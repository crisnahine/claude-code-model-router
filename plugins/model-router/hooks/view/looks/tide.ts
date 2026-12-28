// The tide: the session as a curve over time, the newest at its right edge. Its height is how many agents worked at once, with an area for each model.
import type { RenderElement } from 'claude-code'
import { wrapped } from '../ladder'
import { modelName, rowsIn, styleOf } from '../marks'
import { MARKS } from './look'
import type { Look, Picture, TerminalKit } from './look'
import type { Scene } from './scene'
import { tidePicture } from './tide-app'
import { tideOf } from './tide-curve'
import { isBeside, keysOf, keysWide, sparkLine, tideLine, tideLines } from './tide-drawn'
import type { Drawing } from './tide-drawn'
import type { News } from './tide-moving'

const [TALL, LOW] = [6, 3] // the rows of the curve
const SIGN = 8 // the columns of the sign
const FRESH_MS = 2000 // within them a start or an end is news also to a picture that has just come

const styled = (scene: Scene): Pick<Drawing, 'isPlain' | 'isColorless'> => ({ isPlain: scene.manner === 'plain', isColorless: scene.isColorless })
const countOf = ({ models }: Scene): number => models.reduce((sum, { count }) => sum + count, 0)

/** What the file that moves the curve goes by: a change of it is an agent that started, was moved, ended or failed. */
function newsOf({ runs, agents, now }: Scene): News {
  const last = agents.filter(({ state, started }) => state === 'working' && started !== undefined).reduce<Scene['agents'][number] | undefined>((one, other) => (one && one.started! > other.started! ? one : other), undefined)
  return { trouble: runs.filter(({ state }) => state === 'failed' || state === 'stopped').length, isFresh: !!last && now - last.started! < FRESH_MS,
    ...(last ? { last: { id: last.id, at: last.at, ...(last.from === undefined ? {} : { from: last.from }) } } : {}) }
}

/** Before the first agent: what each model is for, over still water. */
function stillWater(kit: TerminalKit, scene: Scene, width: number): Picture {
  const names = Math.max(0, ...scene.models.map(({ name }) => modelName(name).length))
  const lines = scene.models.flatMap(({ name, work, out }) => wrapped(out ?? work ?? '', width - names - 2).map((said, at) =>
    [{ text: `${at ? '' : modelName(name)}`.padEnd(names + 2), ...(out ? { dim: true as const } : {}) }, { text: said, dim: true as const }]))
  return { rows: lines.length + 1, drawn: rowsIn(kit, [...lines, [{ text: (scene.manner === 'plain' ? '_' : '▁').repeat(width), color: styleOf('haiku')!.color }]]) }
}

export const tide: Look = {
  ...MARKS,
  name: 'tide',
  title: 'the tide',
  isOverTime: true,
  terminal: (kit, scene, width) => {
    if (!scene.models.length) return []
    if (!countOf(scene)) return [stillWater(kit, scene, width)]
    const [keys, style] = [keysOf(scene), styled(scene)]
    const wide = isBeside(keys, width) ? width - keysWide(keys) : width
    const curve = tideOf(scene, wide)
    const news = newsOf(scene)
    const moves = scene.isWorking || scene.runs.some(({ ended }) => ended !== undefined && scene.now - ended < FRESH_MS) // so that also the last one is seen to end
    // Where a model takes a whole cell at least, all of them have to fit over one another.
    const least = style.isPlain || style.isColorless ? keys.length : isBeside(keys, width) ? keys.length - 1 : 0
    const picture = (rows: number): Picture => {
      const drawing: Drawing = { tide: curve, keys, width, rows: Math.max(rows, least), ...style }
      const lines = tideLines(drawing)
      return { rows: lines.length, drawn: moves ? kit.Client({ key: 'tide', module: './tide-moving.ts', props: { drawing, news }, width, height: lines.length }) : rowsIn(kit, lines) }
    }
    return [picture(TALL), picture(LOW), { rows: 1, drawn: rowsIn(kit, [tideLine({ keys, width, ...style }, room => tideOf(scene, room))]) }]
  },
  app: (kit, scene, width): RenderElement | undefined => tidePicture(kit, scene, width),
  sign: scene => {
    const curve = tideOf(scene, SIGN)
    if (!curve.columns.length || scene.manner === 'spoken' || scene.manner === 'app') return MARKS.sign(scene)
    const columns = curve.columns.map(column => column && { counts: column.counts })
    return [...sparkLine({ tide: { ...curve, columns }, keys: keysOf(scene), width: SIGN, ...styled(scene) }, SIGN).map(({ back: _, ...part }) => part), { text: ' ' }]
  },
}
