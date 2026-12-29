// The board where it can move: a large number and the last line flip where they change, in under a second, and then no timer runs.
import type { ClientModule } from 'claude-code'
import type { Manner } from '../marks'
import { BEATS, boardLines, drawnLines, isTurned } from './board-lines'
import type { Face, Said, Size, Turn } from './board-lines'

const BEAT_MS = 70

type Now = { said: Said; turn?: Turn; stop?: () => void }

const Moving: ClientModule<{ face: Face; size: Size; width: number; manner: Manner }, Now> = ({ face, size, width, manner }, surface) => {
  let now: Now | undefined = surface.state
  const said: Said = { counts: face.counts, ...(face.news ? { news: face.news } : {}) }
  if (!now || isTurned(now.said, said)) {
    now?.stop?.()
    if (!now || surface.isMotionReduced || !surface.isWindowFocused) now = { said }
    else {
      const from = now.said
      let beat = 0
      const stop = surface.every(BEAT_MS, () => {
        if (++beat >= BEATS) stop()
        surface.setState(beat < BEATS ? { said, turn: { from, beat }, stop } : { said })
      })
      now = { said, turn: { from, beat }, stop }
    }
    surface.setState(now)
  }
  return drawnLines(surface.elements, boardLines(face, size, width, manner, surface.isMotionReduced ? undefined : now.turn))
}

export default Moving
