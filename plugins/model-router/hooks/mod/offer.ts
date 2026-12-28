// The way back to the pane while it isn't on the screen: a line above the prompt with a button, or for a screen reader one sentence.
import type { EngineInterface } from 'claude-code'
import { isUp } from './board'
import type { Desk } from './board'
import type { Live } from './live'
import { notice } from './status'

const SENTENCE = 'The pane is closed. /model-router view opens it.'

async function isSpoken($: EngineInterface): Promise<boolean> {
  return $.session.info().then(({ isScreenReader }) => !!isScreenReader, () => false)
}

/** Whether the line stands above the prompt. A survey has that place to itself. Claude Code reads what stands there out again at each turn, so for a
 *  screen reader there is no line. */
export async function isOffered($: EngineInterface, desk: Desk, { hasSurvey }: { hasSurvey: boolean }): Promise<boolean> {
  return desk.isOffered = !!desk.isOpened && !hasSurvey && !await isUp($) && !await isSpoken($)
}

/** The pane may have gone, or not have come: the band is drawn again, and a screen reader reads the sentence, once in a session. */
export async function offer($: EngineInterface, live: Live): Promise<void> {
  if (await isUp($)) return
  if (await isSpoken($)) await notice($, live, [SENTENCE])
  else $.ui.invalidate('ui.render')
}

/** The pane is drawn. Where a wider terminal let it in, nothing else tells the band that its line has to go. */
export function withdraw($: EngineInterface, desk: Desk): void {
  if (!desk.isOffered) return
  desk.isOffered = false
  $.clock.after(0, () => { $.ui.invalidate('ui.render') })
}
