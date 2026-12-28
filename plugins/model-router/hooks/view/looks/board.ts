// The board: large numbers on top, under them what happened last and the models, and the agents as a table.
import { ladderLines } from '../ladder'
import { cellsOf, clipped, cut, modelName, stateColor, stateMark, styleOf } from '../marks'
import type { Manner, Part } from '../marks'
import { appBoard, appRow } from './board-app'
import { boardLines, columnsOf, faceOf, NARROW, SIZES, tile } from './board-lines'
import { MARKS } from './look'
import type { Line, Look, TerminalKit } from './look'

const APART = 1
const TABLED = 52 // cells. A narrower pane keeps its own list and its own line of the counts

/** An agent in one row of the table. What needs nobody any more is quiet. */
function row(kit: TerminalKit, { name, state, model, time, cost, isQuiet }: Line, width: number, manner: Manner): ReturnType<TerminalKit['Box']> {
  const columns = columnsOf(width)
  const color = stateColor(state) ?? styleOf(model)?.color
  const [loud, plain]: [Omit<Part, 'text'>, Omit<Part, 'text'>] = isQuiet ? [{ dim: true }, { dim: true }] : [{ strong: true }, {}]
  const word = tile(kit, { text: state, ...loud }, columns.state - (width < NARROW ? 0 : 2))
  return kit.Box({ width, columnGap: APART, children: [
    width < NARROW ? word : kit.Box({ width: columns.state, flexShrink: 0, children: [tile(kit, { text: stateMark(state, manner), ...(color ? { color } : {}) }, 2), word] }),
    tile(kit, { text: clipped(name, columns.name, manner), ...loud }, columns.name),
    tile(kit, { text: model ? cut(modelName(model), columns.model, manner) : ' ', ...plain }, columns.model),
    tile(kit, { text: cellsOf(time) > columns.time ? time.split(' ')[0]! : time || ' ', dim: true }, columns.time, true, true),
    tile(kit, { text: cost || ' ', ...plain }, columns.cost, true, true),
  ] })
}

function head(kit: TerminalKit, width: number): ReturnType<TerminalKit['Box']> {
  const { state, name, model, time, cost } = columnsOf(width)
  return kit.Box({ width, columnGap: APART, children: ([[' ', state], ['Agent', name], ['Runs on', model], ['For', time, true], ['Cost', cost, true]] as const).map(([text, cells, isRight]) => tile(kit, { text, dim: true }, cells, false, isRight)) })
}

export const board: Look = {
  ...MARKS,
  name: 'board',
  title: 'the board',
  terminal: (kit, scene, width) => {
    const { manner, models: rungs, counts } = scene
    const face = { ...faceOf(scene), ...(counts.length ? {} : { works: ladderLines({ rungs, beads: [] }, width, manner) }) }
    return SIZES.filter(size => width >= TABLED || size === 'models').flatMap(size => {
      const lines = boardLines(face, size, width, manner)
      return lines.length ? [{ rows: lines.length, drawn: kit.Client({ key: 'board', module: './board-moving.ts', props: { face, size, width, manner }, width, height: lines.length }), ...(size === 'models' ? {} : { hasSums: true as const }) }] : []
    })
  },
  app: appBoard,
  hasAppSums: true,
  table: { head, row },
  appRow,
}
