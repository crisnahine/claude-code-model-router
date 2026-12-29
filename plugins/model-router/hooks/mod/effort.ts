// What tells the main conversation's effort between its requests: Claude Code's logo, /effort and an app's own control.
import type { EngineInterface } from 'claude-code'
import { isEffort } from '../core/levels'
import { keepSession, noteTheirs } from './live'
import type { Live } from './live'

/** Keeps the effort Claude Code's logo names after the model, as in "with high effort": it does where --effort or a saved level sets one,
 *  and nothing else shows --effort before the first request. True where the logo names another than it did. */
export function noteLogo($: EngineInterface, live: Live, { model, agent, isLive }: { model: string; agent: string | null; isLive: boolean }): boolean {
  if (!isLive || agent !== null || !model) return false
  const [was, named] = [live.logo, / with (\w+) effort$/.exec(model)?.[1]]
  live.logo = isEffort(named) ? named : null
  const name = model.replace(/ with \w+ effort$/, '')
  if (live.logoOf === name && live.logo !== was) noteTheirs(live) // a key changed it, which no row tells of
  live.logoOf = name
  if (live.logo === was) return false
  live.own = undefined
  if (live.logo !== live.effort) live.isShown = false
  keepSession($, live)
  return true
}

/** What Claude Code goes by when it picks an effort can have changed, so its last picks tell nothing of the next. */
function forgetPicks({ loops }: Live): void {
  for (const { picked } of loops.values()) if (picked) picked.like = ''
}

/** The person ran /effort, or switched the model, so the latest request no longer shows what the next one runs at. An effort that /effort set holds
 *  on another model too, and until /effort names another or `auto`. `isTheirs` is off for one that the session may have begun with. */
export function noteChange($: EngineInterface, live: Live, typed = '', isTheirs = true): void {
  const effort = typed.trim().toLowerCase()
  Object.assign(live, { isShown: false, own: undefined })
  forgetPicks(live)
  if (isEffort(effort) && isTheirs) noteTheirs(live)
  if (effort === 'auto') live.pick = undefined // after the logo, which shows that while /effort runs (measured on 2.1.358)
  if (isEffort(effort) || effort === 'auto') live.typed = isEffort(effort) ? effort : null
  keepSession($, live)
}

/** The effort an app's own control, or --settings, set for this session. True where it is another than before. */
export function noteFlag($: EngineInterface, live: Live, effort: unknown): boolean {
  forgetPicks(live) // the settings were read again
  if (effort === live.flagged) return false
  live.flagged = effort
  noteChange($, live, isEffort(effort) ? effort : 'auto', live.effort !== null || !!live.pick)
  if (!isEffort(effort)) live.pick = { isTheirs: false, isGiven: true } // no row tells of that
  return true
}
