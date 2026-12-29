// The looks of the pane, by the value of the option `look`. A look that is added needs its file, a row here, and its value in `CHOICES` and in plugin.json.
import { CHOICES } from '../../core/config'
import type { LookName } from '../../core/config'
import { board } from './board'
import { cast } from './cast'
import { ladder } from './ladder'
import { MARKS } from './look'
import type { Look } from './look'
import { night } from './night'
import { tide } from './tide'

export const LOOKS: Readonly<Record<LookName, Look>> = { cast, night, board, tide, ladder }

/** The same look, where what throws draws nothing or the usual mark in its place, so that the list stays as it is. */
export function safe(look: Look): Look {
  const kept = <Given extends unknown[], Made>(draw: (...given: Given) => Made, without: (...given: Given) => Made) => (...given: Given): Made => {
    try {
      return draw(...given)
    } catch {
      return without(...given)
    }
  }
  return {
    ...look, terminal: kept(look.terminal, () => []), app: kept(look.app, () => undefined), sign: kept(look.sign, MARKS.sign), mark: kept(look.mark, MARKS.mark),
    stateIcon: kept(look.stateIcon, MARKS.stateIcon), modelIcon: kept(look.modelIcon, MARKS.modelIcon),
    ...(look.table ? { table: { head: kept(look.table.head, kit => kit.Text({ children: ' ' })), row: kept(look.table.row, (kit, { name }) => kit.Text({ children: name })) } } : {}),
    ...(look.appRow ? { appRow: kept(look.appRow, (kit, { name }) => kit.Text({ children: name })) } : {}),
  }
}

/** What the pane is drawn with where Claude Code refused the look's drawing, which only shows once it has the whole of it: the list, with the usual marks. */
export const plainLook = ({ name, title }: Look): Look => ({ name, title, ...MARKS, terminal: () => [], app: () => undefined })

const SAFE = Object.fromEntries(Object.entries(LOOKS).map(([name, look]) => [name, safe(look)]))
/** The look of that name. One that nobody knows gets the first. */
export const lookNamed = (name: unknown): Look => (typeof name === 'string' && Object.hasOwn(SAFE, name) ? SAFE[name]! : SAFE[CHOICES.look.takes[0]]!)
