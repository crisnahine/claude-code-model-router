// What the person can do about the routing, from the command and from the pane's own buttons.
import type { EngineInterface } from 'claude-code'
import { FREE } from '../core/conversation'
import { whyOut } from '../core/records'
import { lateText, switchedText, toSet } from '../core/report'
import { switchesOf } from '../core/setup'
import { isDict, listed, plain } from '../core/text'
import type { Desk } from './board'
import { handBack, noteWords } from './conversation'
import { edit, isRouted, load, look, optionsAt, switches } from './live'
import type { Live } from './live'
import { holdProgress } from './progress'
import { giveBack } from './searches'
import { holdTheirs, theirNotices } from './settings'
import type { Named } from './settings'
import { notice } from './status'
import { clearMarks, marksIn, whyUnread } from './storage'

/** What came of it, in words. `unseen` is what of them the pane, which draws the rest anew, doesn't show. */
export type Outcome = { text: string; unseen?: string }
const unseen = (text: string): Outcome => ({ text, unseen: text })

/** Whether the person had picked the session's model, and gives that choice back to the router. */
async function takeBack($: EngineInterface, live: Live, desk: Desk): Promise<boolean> {
  if (switches(live).sessionRouting === 'off') return false
  await noteWords($, live, desk)
  if (live.book.choice?.by !== 'person') return false
  await handBack($, live)
  return true
}

/** Turns the routing on or off for this session, and says so. On, it also chooses the conversation's model again where the person had picked one. */
export async function switchTo($: EngineInterface, live: Live, desk: Desk, mode: 'auto' | 'off'): Promise<Outcome> {
  const isBack = mode === 'auto' && await takeBack($, live, desk).catch(() => false)
  await edit($, live, book => ({ ...book, switched: switchesOf(live.options).savedMode === mode ? null : mode }))
  await load($, live) // the record as it was kept: Claude Code can refuse a write
  if (switches(live).mode === 'off') await giveBack($, live)
  const [found, place] = await Promise.all([look($, live), optionsAt($)])
  const { options } = found.setup.input
  await holdProgress($, live)
  const off = await holdTheirs($, live, found)
  const { isAsked, over, held } = live.merged
  const isLate = (kind: keyof Named): boolean => isAsked && (mode === 'off' ? held[kind] : over[kind] && !held[kind])
  const late = [isLate('hooks') && "a hook's model", isLate('advisor') && !live.isTerminal && "a project's advisor"].filter(one => one !== false)
  const more = [...(late.length ? [lateText(mode === 'auto', late)] : []), ...(isBack && isRouted(live, found.setup) ? [FREE] : [])].join(' ')
  if (options.mode === 'auto') await notice($, live, theirNotices(live, found, off)) // what a session that opened with the routing off told nothing of
  if (options.mode === mode) return { text: [switchedText(options, place), more].filter(part => part).join(' '), unseen: more }
  return unseen(`Routing is still ${options.mode === 'auto' ? 'on' : 'off'}, since Claude Code couldn't save the switch. Try again, or ${toSet('Routing mode', place)}.`)
}

/** Clears what earlier runs showed of the models, on whatever server, and says what that changes. */
export async function reset($: EngineInterface): Promise<Outcome> {
  if (await whyUnread($) !== null) return unseen("Nothing is cleared, since the record of earlier runs can't be read.")
  const before = await marksIn($)
  if (!Object.keys(before).length) return { text: 'Nothing to clear: no earlier run has shown anything about a model.' }
  if (!await clearMarks($)) return unseen("What earlier runs showed could not be cleared, since Claude Code didn't save the change. Try again.")
  const now = Date.now()
  const out = [...new Set(Object.values(before).filter(isDict).flatMap(marks => Object.keys(marks).filter(name => whyOut(marks, name, now))))].map(plain)
  return { text: `Cleared what earlier runs showed about each model. ${out.length ? `${listed(out)} ${out.length > 1 ? 'are' : 'is'} no longer resting.` : 'No model was resting.'}` }
}
