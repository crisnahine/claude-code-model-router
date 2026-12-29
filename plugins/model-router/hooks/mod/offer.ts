// The way back to the pane while it isn't on the screen: a line above the prompt with a button, or for a screen reader one sentence.
import type { EngineInterface } from 'claude-code'
import { isSpoken } from '../view/draw'
import { isUp } from './board'
import type { Desk } from './board'
import type { Live } from './live'
import { noteFailure } from './machine'
import { notice } from './status'

const SENTENCE = 'The pane is closed. /model-router view opens it.'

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

/** The pane is drawn. Where a wider terminal let it in, nothing else tells the band that its line has to go. While Claude Code has the pane off the screen
 *  the line stays, and to draw both again would go round for ever. */
export function withdraw($: EngineInterface, desk: Desk): void {
  if (desk.isOffered) $.clock.after(0, () => { takeAway($, desk).catch((error: unknown) => noteFailure($, { kind: 'throw', message: String(error) })) })
}
async function takeAway($: EngineInterface, desk: Desk): Promise<void> {
  if (!desk.isOffered || !await isUp($)) return
  desk.isOffered = false
  $.ui.invalidate('ui.render')
}
