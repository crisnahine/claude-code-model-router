// The tide while an agent works. Claude Code draws this file on its own drawing thread, so what moves costs no redraw of the pane. The water moves
// for a moment as an agent starts, is moved, ends or fails, and then rests with no timer.
import type { ClientModule } from 'claude-code'
import { rowsIn } from '../parts'
import { tideLines } from './tide-drawn'
import type { Drawing, Moment } from './tide-drawn'

/** The newest agent at work, how many failed or were stopped, and whether that agent began a moment ago. */
export type News = { trouble: number; isFresh: boolean; last?: { id: string; at: number; from?: number } }

const BEAT_MS = 120
const [RISE, WAVE, WAY] = [4, 10, 18] // beats: the edge to its new height, a crest to run back from it, and the way of a moved agent to stand

/** `was` is what the drawing showed before the change that moves it, and `stop` ends the timer. */
type Moving = { works: number[]; trouble: number; id?: string | undefined; was?: number[]; beat?: number; isFall?: boolean; isWay?: boolean; stop?: () => void }

const isSame = (a: readonly number[], b: readonly number[]): boolean => a.length === b.length && a.every((one, at) => one === b[at])
const lastBeat = ({ isWay }: Moving): number => (isWay ? WAY : WAVE)

function momentOf({ was, beat, isFall, isWay }: Moving, works: readonly number[], { last }: News): Moment | undefined {
  if (beat === undefined || !was) return undefined
  const part = Math.min(1, (beat + 1) / RISE)
  return {
    works: works.map((to, at) => (was[at] ?? 0) + (to - (was[at] ?? 0)) * part),
    ...(beat >= RISE - 2 && beat < WAVE ? { wave: beat - RISE + 2 } : {}), ...(isFall ? { fall: Math.max(0, RISE - beat) } : {}),
    ...(isWay && last?.from !== undefined ? { way: { from: last.from, at: last.at, rows: beat + 1 } } : {}),
  }
}

const Water: ClientModule<{ drawing: Drawing; news: News }, Moving> = ({ drawing, news }, surface) => {
  const { works } = drawing.tide
  const known = surface.state
  const isNew = known ? !isSame(known.works, works) || known.trouble !== news.trouble || known.id !== news.last?.id : true
  let now = known
  if (isNew) {
    known?.stop?.()
    const was = known?.works ?? works.map((count, at) => (news.isFresh && at === news.last?.at ? count - 1 : count))
    const moves = (known || news.isFresh) && !surface.isMotionReduced && surface.isWindowFocused
    const begun = known ? known.id !== news.last?.id && news.last !== undefined && (known.works.reduce((a, b) => a + b, 0) <= works.reduce((a, b) => a + b, 0)) : news.isFresh
    now = { works, trouble: news.trouble, id: news.last?.id, ...(moves ? { was, beat: 0, isFall: !!known && news.trouble > known.trouble, isWay: begun && news.last?.from !== undefined } : {}) }
    if (moves) {
      const mine = now
      const stop = surface.every(BEAT_MS, () => {
        const beat = mine.beat! + 1
        const isOver = beat > lastBeat(mine) || surface.isMotionReduced || !surface.isWindowFocused
        if (isOver) stop()
        mine.beat = isOver ? undefined : beat
        surface.setState({ ...mine })
      })
      mine.stop = stop
    }
    surface.setState(now)
  }
  return rowsIn(surface.elements, tideLines(drawing, surface.isMotionReduced ? undefined : momentOf(now!, works, news)))
}

export default Water
