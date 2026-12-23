// The session check: whether the main conversation runs on a setup the registry recommends for planning and delegating, and the
// question that offers one.
import { above, capped, DEFAULT_EFFORT, EFFORTS, isEffort, step } from './levels'
import type { Setup } from './setup'

export const HEADER = 'Model Router' // the question's chip takes 12 characters at most
export const AGAIN = 'Ask again next session'
export const NEVER = "Don't ask again (/model-router check on brings this back)"

/** One answer to a question: what picking it switches, the line to show once that is done, and the question it leads to. */
export type Choice = { label: string; family?: string; model?: string; effort?: string; check?: 'off'; done?: string; then?: Step }
export type Step = { question: string; header: string; options: Choice[] }
/** What the main conversation runs on. */
export type Running = { model: string; effort: string | null; recommended: boolean }

/** The effort CLAUDE_CODE_EFFORT_LEVEL fixes, or null when it leaves the choice open. */
function pinnedEffort({ input: { options } }: Setup): string | null {
  const value = (options.effortLevel ?? '').toLowerCase()
  return isEffort(value) ? value : value === 'auto' || value === 'unset' ? DEFAULT_EFFORT : null
}

/** The effort the main conversation runs at on `model` before its first request shows it; null on one that no family places. `flag` is
 *  what --effort set. */
export function startEffort(setup: Setup, model: string, flag: string | null = null): string | null {
  const { reg, lists } = setup
  const family = reg.family(model)
  if (!family) return null
  const id = setup.runsAs(model)
  // The managed level beats the variable, the flag and every setting.
  const effort = lists.lockedEffort ?? pinnedEffort(setup) ?? (isEffort(flag) ? flag : lists.savedEffort(family, id) ?? DEFAULT_EFFORT)
  return capped(effort, lists.effortCap(family, id))[0]
}

/** What the main conversation runs on, and whether the registry recommends it; null for a model no family places. */
export function running(setup: Setup, model: string, effort: string | null): Running | null {
  const family = setup.reg.family(model)
  if (!family) return null
  const floor = setup.input.config.session.get(family)
  return { model: family, effort: isEffort(effort) ? effort : null, recommended: isEffort(floor) && isEffort(effort) && step(effort) >= step(floor) }
}

const titled = (name: string): string => name.charAt(0).toUpperCase() + name.slice(1)
const named = (family: string, effort: string | null): string => `${titled(family)}${effort ? ` at ${effort}` : ''}`
const remarks = (...found: (string | false | null)[]): string => {
  const kept = found.filter(remark => !!remark)
  return kept.length ? ` (${kept.join(', ')})` : ''
}

/** The efforts a session on `family` may pick: from its lowest recommended one up to maxEffortLevel, or the one that is fixed. */
function effortsFor(setup: Setup, family: string): string[] {
  const { lists } = setup
  const [floor, cap] = [setup.input.config.session.get(family)!, lists.effortCap(family, setup.runsAs(family)) ?? 'max']
  const fixed = lists.lockedEffort ? capped(lists.lockedEffort, cap)[0] : pinnedEffort(setup)
  return EFFORTS.filter(effort => step(effort) >= step(floor) && step(effort) <= step(cap) && (!fixed || effort === fixed))
}

type Offer = Omit<Choice, 'label'> & { family: string; efforts: string[] }

/** The choice of `name` with the question about its effort, or null when it can't run here at a recommended one. */
function offer(setup: Setup, current: string, name: string, flag: string | null): Offer | null {
  const efforts = effortsFor(setup, name)
  if (!efforts.length || !setup.permitted().has(name)) return null
  const runs = startEffort(setup, name, flag)
  const picks = efforts.map((effort, i): Choice => ({
    label: effort + remarks(!i && 'Recommended', effort === DEFAULT_EFFORT && "Claude Code's default", effort === 'max' && 'this session only'),
    done: `This session is now on ${named(name, effort)}.`,
    ...(effort !== runs ? { effort } : {}),
  }))
  const choice = { family: name, ...(name === current ? {} : { model: name }), efforts }
  if (picks.length === 1) { // the dialog pads a single option with Yes and No, so one effort goes with the model
    const { label: _, ...only } = picks[0]!
    return { ...choice, ...only }
  }
  return { ...choice, then: { header: HEADER, options: picks,
    question: `Which effort for ${titled(name)}? Claude Code keeps this model and effort as your default for new sessions.` } }
}

/** The question for a session that starts on `model` at `effort`, below the recommended setups; null to ask nothing. `locked`:
 *  managed settings own the option, so it doesn't offer to turn itself off. max_tier caps subagents and not the session, so it
 *  leaves nothing out here. */
export function question(setup: Setup, model: string, effort: string | null, { flag = null, locked = false }: { flag?: string | null; locked?: boolean } = {}): Step | null {
  const { reg, input: { config } } = setup
  const now = running(setup, model, effort)
  if (!now || now.recommended) return null
  const offers = [...config.session.keys()].map(name => offer(setup, now.model, name, flag)).filter(found => found !== null)
  if (!offers.length) return null
  const strongest = reg.strongest(offers.map(found => found.family))
  const options = offers.map(({ efforts, ...choice }, i): Choice => {
    const floor = config.session.get(choice.family)!
    return { ...choice, label: titled(choice.family) + remarks(!i ? 'Recommended' : choice.family === strongest && 'the strongest model',
      above(floor, DEFAULT_EFFORT) && `at ${floor} effort${efforts.length > 1 ? ' or higher' : ''}`) }
  })
  const again: Step = { question: 'Ask about this again?', header: HEADER, options: [{ label: AGAIN }, { label: NEVER, check: 'off' }] }
  return {
    question: `Model Router works best with a strong session to plan and delegate. This session is on ${named(now.model, now.effort)}. Which model should it run on?`,
    header: HEADER, options: [...options, { label: `Stay on ${named(now.model, now.effort)}`, ...(locked ? {} : { then: again }) }],
  }
}
