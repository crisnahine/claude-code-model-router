// What the person can do about the routing, from the command and from the pane's own buttons.
import type { EngineInterface } from 'claude-code'
import { whyOut } from '../core/records'
import { isAbove } from '../core/notes'
import { lateText, switchedText, toSet } from '../core/report'
import { switchesOf } from '../core/setup'
import { isDict, listed, plain } from '../core/text'
import { edit, load, look, optionsAt, switches } from './live'
import type { Live } from './live'
import { holdProgress } from './progress'
import { giveBack } from './searches'
import { holdAdvisor } from './settings'
import type { Named } from './settings'
import { clearMarks, marksIn, whyUnread } from './storage'

/** Turns the routing on or off for this session, and says so. */
export async function switchTo($: EngineInterface, live: Live, mode: 'auto' | 'off'): Promise<string> {
  await edit($, live, book => ({ ...book, switched: switchesOf(live.options).savedMode === mode ? null : mode }))
  await load($, live) // the record as it was kept: Claude Code can refuse a write
  if (switches(live).mode === 'off') await giveBack($, live)
  const [{ setup, world: { theirs: { advisor } } }, place] = await Promise.all([look($, live), optionsAt($)])
  const { options } = setup.input
  await holdProgress($, live)
  await holdAdvisor($, live, advisor?.model, model => isAbove(setup, model))
  const { isAsked, over, held } = live.merged
  const isLate = (kind: keyof Named): boolean => isAsked && (mode === 'off' ? held[kind] : over[kind] && !held[kind])
  const late = [isLate('hooks') && "a hook's model", isLate('advisor') && !live.isTerminal && "a project's advisor"].filter(one => one !== false)
  return options.mode === mode ? [switchedText(options, place), ...(late.length ? [lateText(mode === 'auto', late)] : [])].join(' ')
    : `Routing is still ${options.mode === 'auto' ? 'on' : 'off'}, since Claude Code couldn't save the switch. Run the command again, or ${toSet('Routing mode', place)}.`
}

/** Clears what earlier runs showed of the models, on whatever server, and says what that changes. */
export async function reset($: EngineInterface): Promise<string> {
  if (await whyUnread($) !== null) return "Nothing is cleared, since the record of earlier runs can't be read."
  const before = await marksIn($)
  if (!Object.keys(before).length) return 'Nothing to clear: no earlier run has shown anything about a model.'
  if (!await clearMarks($)) return "What earlier runs showed could not be cleared, since Claude Code didn't save the change. Run it again."
  const now = Date.now()
  const out = [...new Set(Object.values(before).filter(isDict).flatMap(marks => Object.keys(marks).filter(name => whyOut(marks, name, now))))].map(plain)
  return `Cleared what earlier runs showed about each model. ${out.length ? `${listed(out)} ${out.length > 1 ? 'are' : 'is'} no longer resting.` : 'No model was resting.'}`
}
