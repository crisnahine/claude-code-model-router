// The session check: whether the main conversation runs on a setup the registry recommends for planning and delegating, and the
// question that offers one.
import { isOlder } from './ids'
import { above, capped, DEFAULT_EFFORT, EFFORTS, isEffort, step } from './levels'
import { PRECEDENCE } from './lists'
import type { Setup } from './setup'

const HEADER = 'Model Router' // the question's chip takes 12 characters at most
const AGAIN = 'Ask again next session'
const NEVER = "Don't ask again (/model-router check on brings this back)"

/** One answer to a question: what picking it switches, the line to show once that is done, and the question it leads to. */
export type Option = { label: string; family?: string; model?: string; effort?: string; check?: 'off'; done?: string; then?: Question }
export type Question = { question: string; header: string; options: Option[] }
/** What the main conversation runs on. */
export type Running = { model: string; effort: string | null; recommended: boolean }

const variable = ({ input: { options } }: Setup): string => (options.effortLevel ?? '').toLowerCase()
/** Claude Code then sends no effort, and the API runs the model at a default of its own, which nothing here knows. */
const isAuto = (setup: Setup): boolean => ['auto', 'unset'].includes(variable(setup))
/** Whether CLAUDE_CODE_EFFORT_LEVEL decides the effort, or leaves the choice open. */
export const isPinned = (setup: Setup): boolean => isEffort(variable(setup)) || isAuto(setup)

/** Whether `id`, the model of `family` that runs, starts at Claude Code's default effort: no older version does, and where only a cloud provider
 *  knows the version it may be one. */
const startsAtDefault = ({ input: { isCloud } }: Setup, id: string | null, family: string): boolean => (id ? !isOlder(id, family) : !isCloud)

/** The effort the main conversation runs at on `model` before its first request shows it; null where nothing tells it, and on a model that no
 *  family places. `flag` is what --effort set. */
export function startEffort(setup: Setup, model: string, flag: string | null = null, sources = PRECEDENCE): string | null {
  const { reg, lists } = setup
  const family = reg.family(model)
  if (!family) return null
  const id = setup.runsAs(model)
  const [usual, cap] = [startsAtDefault(setup, id, family) ? DEFAULT_EFFORT : null, lists.effortCap(family, id)]
  // The managed level beats the variable, the flag and every setting. Under a cap Claude Code sends its default for `auto` too (measured on 2.1.357).
  const chosen = isAuto(setup) ? cap && usual : [variable(setup), flag].find(isEffort) ?? lists.savedEffort(family, id, sources) ?? usual
  return capped(lists.lockedEffort ?? chosen, cap)[0]
}

/** The effort `model` has by its own saved level or default, whatever was set for this session alone. */
export const usualEffort = (setup: Setup, model: string): string | null => startEffort(setup, model, null, PRECEDENCE.filter(source => source !== 'flag'))

/** What `startEffort` tells where that is certain, else null: a flag that nothing shows may stand over a saved level or a default, and an older version may not have
 *  the effort. `set` is the one that the session shows was set for it. */
export function sureEffort(setup: Setup, model: string, set: string | null = null): string | null {
  const family = setup.reg.family(model)
  const isSet = !!setup.lists.lockedEffort || isPinned(setup) || !!set
  return isSet && family && !isOlder(setup.runsAs(model), family) ? startEffort(setup, model, set) : null
}

/** What the main conversation runs on, and whether the registry recommends it, as it may at an effort not known; null for a model no family
 *  places. */
export function running(setup: Setup, model: string, effort: string | null): Running | null {
  const family = setup.reg.family(model)
  if (!family) return null
  const floor = setup.input.config.session.get(family)
  return { model: family, effort: isEffort(effort) ? effort : null, recommended: isEffort(floor) && (!isEffort(effort) || step(effort) >= step(floor)) }
}

export const titled = (name: string): string => name.charAt(0).toUpperCase() + name.slice(1)
/** The recommended setups in words, such as "Opus or Fable at medium effort or higher, Sonnet at high or higher". */
export function setupsText({ input: { config: { session } } }: Setup): string {
  const familiesAt = (effort: string): string => [...session].filter(([, floor]) => floor === effort).map(([family]) => titled(family)).join(' or ')
  return [...new Set(session.values())].map((effort, i) => `${familiesAt(effort)} at ${effort}${i ? '' : ' effort'} or higher`).join(', ')
}
const named = (family: string, effort: string | null): string => `${titled(family)}${effort ? ` at ${effort}` : ''}`
export const nowOn = (family: string, effort: string | null): string => `This session is now on ${named(family, effort)}.`
const remarks = (...found: (string | false | null)[]): string => {
  const kept = found.filter(remark => !!remark)
  return kept.length ? ` (${kept.join(', ')})` : ''
}

/** The efforts a session on `family` may pick: from its lowest recommended one up to maxEffortLevel, or the one that is fixed. */
function effortsFor(setup: Setup, family: string): string[] {
  const { lists } = setup
  const [floor, cap] = [setup.input.config.session.get(family)!, lists.effortCap(family, setup.runsAs(family)) ?? 'max']
  const isFixed = !!lists.lockedEffort || isPinned(setup)
  const fixed = startEffort(setup, family)
  return EFFORTS.filter(effort => step(effort) >= step(floor) && step(effort) <= step(cap) && (!isFixed || effort === fixed))
}

type Offer = Omit<Option, 'label'> & { family: string; efforts: string[] }

/** The choice of `name` with the question about its effort, or null when it can't run here at a recommended one. */
function offer(setup: Setup, current: string, name: string, flag: string | null, isKept: boolean): Offer | null {
  const efforts = effortsFor(setup, name)
  if (!efforts.length || !setup.permitted().has(name)) return null
  const [id, runs] = [setup.runsAs(name), startEffort(setup, name, flag)]
  const isUsual = startsAtDefault(setup, id, name)
  // A saved level may be for another version than the one that `/model` brings.
  const isSure = !!id || !!setup.lists.lockedEffort || isPinned(setup) || !setup.lists.savedEffort(name, null)
  const picks = efforts.map((effort, i): Option => ({
    label: effort + remarks(!i && 'Recommended', isUsual && effort === DEFAULT_EFFORT && "Claude Code's default", effort === 'max' && 'this session only'),
    done: nowOn(name, effort),
    ...(isSure && effort === runs ? {} : { effort }),
  }))
  const choice = { family: name, ...(name === current ? {} : { model: name }), efforts }
  if (picks.length === 1) { // the dialog pads a single option with Yes and No, so one effort goes with the model
    const { label: _, ...only } = picks[0]!
    return { ...choice, ...only }
  }
  return { ...choice, then: { header: HEADER, options: picks,
    question: `Which effort for ${titled(name)}? ${isKept ? 'Claude Code keeps this model and effort as your default for new sessions.' : 'This model and effort are for this session, and the model only until you close the app.'}` } }
}

/** The question for a session that starts on `model` at `effort`, below the recommended setups; null to ask nothing. `locked`:
 *  managed settings own the option, so it doesn't offer to turn itself off. max_tier caps subagents and not the session, so it
 *  leaves nothing out here. `isKept`: Claude Code keeps what is picked for new sessions, as it does in a terminal and in no app. */
export function question(setup: Setup, model: string, effort: string | null,
  { flag = null, locked = false, isKept = true }: { flag?: string | null; locked?: boolean; isKept?: boolean } = {}): Question | null {
  const { reg, input: { config } } = setup
  const now = running(setup, model, effort)
  if (!now || now.recommended) return null
  const offers = [...config.session.keys()].map(name => offer(setup, now.model, name, flag, isKept)).filter(found => found !== null)
  if (!offers.length) return null
  const strongest = reg.strongest(offers.map(found => found.family))
  const options = offers.map(({ efforts, ...choice }, i): Option => {
    const floor = config.session.get(choice.family)!
    return { ...choice, label: titled(choice.family) + remarks(!i ? 'Recommended' : choice.family === strongest && 'the strongest model',
      above(floor, DEFAULT_EFFORT) && `at ${floor} effort${efforts.length > 1 ? ' or higher' : ''}`) }
  })
  const again: Question = { question: 'Ask about this again?', header: HEADER, options: [{ label: AGAIN }, { label: NEVER, check: 'off' }] }
  return {
    question: `This session is on ${named(now.model, now.effort)}, below the setups Model Router recommends for planning and handing out work. Which model should it run on?`,
    header: HEADER, options: [...options, { label: `Stay on ${named(now.model, now.effort)}`, ...(locked ? {} : { then: again }) }],
  }
}
