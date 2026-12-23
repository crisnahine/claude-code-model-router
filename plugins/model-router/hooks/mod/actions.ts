// What the person can do about the routing, from the command and from the pane's own buttons.
import type { EngineInterface } from 'claude-code'
import { whyOut } from '../core/records'
import type { Marks } from '../core/records'
import { switchedText } from '../core/report'
import { switchesOf } from '../core/setup'
import { listed, plain } from '../core/text'
import { edit, look } from './live'
import type { Live } from './live'
import { mark, marksIn } from './storage'

/** Turns the routing on or off for this session, and says so. */
export async function switchTo($: EngineInterface, live: Live, mode: 'auto' | 'off'): Promise<string> {
  await edit($, live, book => ({ ...book, switched: switchesOf(live.options).savedMode === mode ? null : mode }))
  return switchedText((await look($, live)).setup.input.options)
}

/** Clears what earlier runs showed of the models, and says what that changes. */
export async function reset($: EngineInterface): Promise<string> {
  const before = await marksIn($)
  if (!Object.keys(before).length) return 'Nothing to clear: no earlier run has shown anything about a model.'
  await mark($, (): Marks => ({}))
  if (Object.keys(await marksIn($)).length) return "What earlier runs showed could not be cleared, since Claude Code didn't save the change. Run it again."
  const out = Object.keys(before).filter(name => whyOut(before, name, Date.now())).map(plain)
  return `Cleared what earlier runs showed about each model. ${out.length ? `${listed(out)} ${out.length > 1 ? 'are' : 'is'} no longer routed around.` : 'No model was routed around.'}`
}
