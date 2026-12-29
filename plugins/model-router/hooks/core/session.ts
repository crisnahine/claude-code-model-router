// What the main conversation runs on: the effort it starts at, and whether the registry recommends that setup for planning and delegating.
import { isOlder } from './ids'
import { capped, DEFAULT_EFFORT, isEffort, step } from './levels'
import { PRECEDENCE } from './lists'
import type { Setup } from './setup'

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
