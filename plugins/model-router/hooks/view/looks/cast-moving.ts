// The cast while something moves. Claude Code draws this file on its own drawing thread, so a movement costs no redraw of the pane. It holds still where the
// person asked for less motion or looks at another window, and has no timer then.
import type { ClientModule } from 'claude-code'
import { rowsIn } from '../marks'
import { castRows, lengthOf } from './cast-lines'
import type { Act, Stage } from './cast-lines'

const BEAT_MS = 120
const TURN_MS = 2400 // one figure of those at work makes its gesture in each
const MOST = 200 // events it remembers

/** What stays from one call to the next. The timer reads it too, so it is one object that changes. */
type Kept = { stage: Stage; acts: Act[]; seen: string[]; turn: number; every: number; stop: () => void; drawn: string }

const Cast: ClientModule<Stage, { kept: Kept }> = (stage, surface) => {
  const kept: Kept = surface.state?.kept ?? { stage, acts: [], seen: [], turn: 0, every: 0, stop: () => {}, drawn: '' }
  kept.stage = stage
  const isStill = (): boolean => surface.isMotionReduced || !surface.isWindowFocused
  for (const { id, ...event } of stage.events) {
    if (kept.seen.includes(id)) continue
    kept.seen = [...kept.seen, id].slice(-MOST)
    if (!isStill()) kept.acts.push({ ...event, beat: 0 })
  }
  /** One timer at most: fast while something moves, slow while an agent works, and none at rest. */
  const pace = (): void => {
    if (isStill()) kept.acts = []
    const every = isStill() ? 0 : kept.acts.length ? BEAT_MS : kept.stage.players.some(({ isBusy }) => isBusy) ? TURN_MS : 0
    if (every === kept.every) return
    kept.stop()
    kept.every = every
    kept.stop = every ? surface.every(every, tick) : () => {}
  }
  const tick = (): void => {
    if (kept.every === TURN_MS) {
      const busy = kept.stage.players.flatMap(({ isBusy }, at) => (isBusy ? [at] : []))
      if (busy.length) kept.acts = [{ at: busy[kept.turn++ % busy.length]!, kind: 'gesture', beat: 0 }]
    } else kept.acts = kept.acts.map(act => ({ ...act, beat: act.beat + 1 })).filter(act => act.beat < lengthOf(act))
    pace()
    // Two beats that look the same are one picture.
    if (JSON.stringify(castRows(kept.stage, kept.acts)) !== kept.drawn) surface.setState({ kept })
  }
  pace()
  if (!surface.state) surface.setState({ kept })
  const rows = castRows(stage, kept.acts)
  kept.drawn = JSON.stringify(rows)
  return rowsIn(surface.elements, rows)
}

export default Cast
