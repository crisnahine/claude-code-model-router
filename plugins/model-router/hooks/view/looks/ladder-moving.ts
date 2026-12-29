// The ladder while an agent works: Claude Code draws this file on its own drawing thread, so the light on the rails costs no redraw of
// the pane. It holds still where the person asked for less motion or looks at another window, and has no timer then.
import type { ClientModule } from 'claude-code'
import { ladderLines } from '../ladder'
import type { Ladder } from '../ladder'
import type { Manner } from '../marks'
import { paneLine } from '../marks'

const BEAT_MS = 160

/** What stays from one call to the next, so it is one object that changes. */
type Light = { beat: number; stop?: (() => void) | undefined }

const Moving: ClientModule<{ ladder: Ladder; width: number; manner: Manner }, { light: Light }> = ({ ladder, width, manner }, surface) => {
  const light: Light = surface.state?.light ?? { beat: 0 }
  if (surface.isMotionReduced || !surface.isWindowFocused) {
    light.stop?.()
    light.stop = undefined
  } else light.stop ??= surface.every(BEAT_MS, () => {
    light.beat++
    surface.setState({ light })
  })
  if (!surface.state) surface.setState({ light })
  const { Box, Text } = surface.elements
  const frame = surface.isMotionReduced ? undefined : light.beat
  return Box({ flexDirection: 'column', children: ladderLines(ladder, width, manner, frame).map(parts => paneLine({ Text }, parts)) })
}

export default Moving
