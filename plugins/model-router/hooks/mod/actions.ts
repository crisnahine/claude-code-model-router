// What the person can do about the routing, from the command and from the pane's own buttons.
import type { EngineInterface } from 'claude-code'
import { whyOut } from '../core/records'
import { lateText, switchedText, toSet } from '../core/report'
import { switchesOf } from '../core/setup'
import { isDict, listed, plain } from '../core/text'
import { edit, load, look, optionsAt, switches } from './live'
import type { Live } from './live'
import { holdProgress } from './progress'
import { giveBack } from './searches'
import { holdTheirs } from './settings'
import type { Named } from './settings'
import { clearMarks, marksIn, whyUnread } from './storage'

/** What came of it, in words. `isUnseen`: the pane, which draws the rest anew, doesn't show this. */
export type Outcome = { text: string; isUnseen: boolean }

/** Turns the routing on or off for this session, and says so. */
export async function switchTo($: EngineInterface, live: Live, mode: 'auto' | 'off'): Promise<Outcome> {
  await edit($, live, book => ({ ...book, switched: switchesOf(live.options).savedMode === mode ? null : mode }))
  await load($, live) // the record as it was kept: Claude Code can refuse a write
  if (switches(live).mode === 'off') await giveBack($, live)
  const [found, place] = await Promise.all([look($, live), optionsAt($)])
  const { options } = found.setup.input
  await holdProgress($, live)
  await holdTheirs($, live, found)
  const { isAsked, over, held } = live.merged
  const isLate = (kind: keyof Named): boolean => isAsked && (mode === 'off' ? held[kind] : over[kind] && !held[kind])
  const late = [isLate('hooks') && "a hook's model", isLate('advisor') && !live.isTerminal && "a project's advisor"].filter(one => one !== false)
  if (options.mode === mode) return { text: [switchedText(options, place), ...(late.length ? [lateText(mode === 'auto', late)] : [])].join(' '), isUnseen: late.length > 0 }
  return { text: `Routing is still ${options.mode === 'auto' ? 'on' : 'off'}, since Claude Code couldn't save the switch. Try again, or ${toSet('Routing mode', place)}.`, isUnseen: true }
}

/** Clears what earlier runs showed of the models, on whatever server, and says what that changes. */
export async function reset($: EngineInterface): Promise<Outcome> {
  if (await whyUnread($) !== null) return { text: "Nothing is cleared, since the record of earlier runs can't be read.", isUnseen: true }
  const before = await marksIn($)
  if (!Object.keys(before).length) return { text: 'Nothing to clear: no earlier run has shown anything about a model.', isUnseen: false }
  if (!await clearMarks($)) return { text: "What earlier runs showed could not be cleared, since Claude Code didn't save the change. Try again.", isUnseen: true }
  const now = Date.now()
  const out = [...new Set(Object.values(before).filter(isDict).flatMap(marks => Object.keys(marks).filter(name => whyOut(marks, name, now))))].map(plain)
  return { text: `Cleared what earlier runs showed about each model. ${out.length ? `${listed(out)} ${out.length > 1 ? 'are' : 'is'} no longer resting.` : 'No model was resting.'}`, isUnseen: false }
}
