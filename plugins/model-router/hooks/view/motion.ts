// The ladder while an agent works: Claude Code draws this file on its own drawing thread, so the light on the rails costs no redraw of
// the pane. It holds still where the person asked for less motion or looks at another window.
import type { ClientModule } from 'claude-code'
import { ladderLines } from './ladder'
import type { Ladder } from './ladder'
import type { Look } from './marks'
import { line } from './parts'

const BEAT_MS = 160

const Moving: ClientModule<{ ladder: Ladder; width: number; look: Look }, number> = ({ ladder, width, look }, surface) => {
  if (surface.state === undefined) {
    let beat = 0
    surface.setState(beat)
    surface.every(BEAT_MS, () => {
      if (surface.isWindowFocused && !surface.isMotionReduced) surface.setState(++beat)
    })
  }
  const { Box, Text } = surface.elements
  const frame = surface.isMotionReduced ? undefined : surface.state ?? 0
  return Box({ flexDirection: 'column', children: ladderLines(ladder, width, look, frame).map(parts => line({ Text }, parts)) })
}

export default Moving
