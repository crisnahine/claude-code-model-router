// The session check: whether the main conversation runs on a setup the registry recommends for planning and delegating, and the
// question that offers one.
import { compare, familyIn, isCurrent, version } from './ids'
import type { Version } from './ids'
import { above, capped, DEFAULT_EFFORT, EFFORTS, isEffort, step } from './levels'
import { ALIAS_ONLY } from './setup'
import type { Setup } from './setup'
import { bareName } from './text'

export const HEADER = 'Model Router' // the question's chip takes 12 characters at most
export const AGAIN = 'Ask again next session'
export const NEVER = "Don't ask again (/model-router check on brings this back)"

/** One answer to a question: what picking it switches, the line to show once that is done, and the question it leads to. */
export type Choice = { label: string; family?: string; model?: string; effort?: string; check?: 'off'; done?: string; then?: Step }
export type Step = { question: string; header: string; options: Choice[] }
/** What the main conversation runs on. */
export type Running = { model: string; effort: string | null; recommended: boolean }

// The families whose current model the API runs at medium when no effort is sent, and from which version; others run at high.
const API_MEDIUM: Readonly<Record<string, Version>> = { opus: [], haiku: [], sonnet: [5, 6] }
// Before CURRENT_FROM, the first version of each family that takes an effort in Claude Code (model-config.md).
const EFFORT_FROM: Readonly<Record<string, Version>> = { opus: [4, 6], sonnet: [4, 6], haiku: [5, 5] }
const XHIGH: Readonly<Record<string, Version>> = { opus: [4, 7] } // the older versions Claude Code runs at xhigh

/** The effort a model runs at when nothing sets one, Claude Code's or with `api` the API's; null on a model that takes none.
 *  Claude Code runs a model too `new` for it to know at high. */
function defaultEffort(family: string, id: string | null, { api = false, isNew = false } = {}): string | null {
  const found = version(id, family)
  if (isNew && !api) return 'high'
  if (isCurrent(id, family)) {
    const medium = API_MEDIUM[family]
    return !api || (medium && compare(found, medium) >= 0) ? 'medium' : 'high'
  }
  if (compare(found, EFFORT_FROM[family] ?? []) < 0) return null
  const xhigh = XHIGH[family]
  return !api && xhigh && compare(found, xhigh) === 0 ? 'xhigh' : 'high'
}

/** Whether the running Claude Code is known to be from before `id`, so it treats it as a model it doesn't know. */
function isUnreleased({ input: { config, claudeCode } }: Setup, family: string, id: string | null): boolean {
  const first = config.laterAliases.get(family)
  return !!first && compare(version(id, family), version(first, family)) >= 0
    && claudeCode.length > 0 && compare(claudeCode, config.laterFrom) < 0
}

/** The effort CLAUDE_CODE_EFFORT_LEVEL fixes on `family` running as `id`, or null when it leaves the choice open. */
function pinnedEffort(setup: Setup, family: string, id: string | null): string | null {
  const value = (setup.input.options.effortLevel ?? '').toLowerCase()
  if (isEffort(value)) return value
  if (value !== 'auto' && value !== 'unset') return null
  // Neither sends a level, so the API's default runs, or under a maxEffortLevel Claude Code's own, held to it.
  const cap = setup.lists.effortCap(family, id)
  return cap ? capped(defaultEffort(family, id, { isNew: isUnreleased(setup, family, id) }), cap)[0] : defaultEffort(family, id, { api: true })
}

/** The effort the main conversation runs at on `model` before its first request shows it; null on a model that takes none, or
 *  that no family places. `flag` is what --effort set. Without `sent`, a lagging alias runs the older model it names, as the
 *  conversation's own does. */
export function startEffort(setup: Setup, model: string, flag: string | null = null, sent = true): string | null {
  const { reg, lists } = setup
  const family = reg.family(model)
  if (!family) return null
  const id = setup.runsAs(model, { sent })
  const usual = defaultEffort(family, id, { isNew: isUnreleased(setup, family, id) })
  if (usual === null) return null
  // The managed level beats the variable, the flag and every setting.
  const effort = lists.lockedEffort ?? pinnedEffort(setup, family, id) ?? (isEffort(flag) ? flag : lists.savedEffort(family, id) ?? usual)
  return capped(effort, lists.effortCap(family, id))[0]
}

/** Whether `model` runs an older version than its family's newest: an alias that lags here, or an older full ID. */
export function isOld(setup: Setup, model: string): boolean {
  const { reg, input } = setup
  const family = familyIn(reg, model)
  const newest = family && input.config.newest.get(family)
  if (!newest) return false
  // Where only aliases are sent, the alias is the newest the provider serves.
  if (bareName(model) === family) return !ALIAS_ONLY.includes(input.options.provider ?? '') && setup.older().has(family) && !setup.unsure().has(family)
  const found = version(model, family)
  return found.length > 0 && compare(found, version(newest, family)) < 0
}

/** What the main conversation runs on, and whether the registry recommends it; null for a model no family places. */
export function running(setup: Setup, model: string, effort: string | null): Running | null {
  const family = setup.reg.family(model)
  if (!family) return null
  const floor = setup.input.config.session.get(family)
  const enough = isEffort(floor) && isEffort(effort) && step(effort) >= step(floor)
  return { model: family, effort: isEffort(effort) ? effort : null, recommended: enough && !isOld(setup, model) }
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
  const id = setup.runsAs(family)
  const [floor, cap] = [setup.input.config.session.get(family)!, lists.effortCap(family, id) ?? 'max']
  const fixed = lists.lockedEffort ? capped(lists.lockedEffort, cap)[0] : pinnedEffort(setup, family, id)
  return EFFORTS.filter(effort => step(effort) >= step(floor) && step(effort) <= step(cap) && (!fixed || effort === fixed))
}

type Offer = Omit<Choice, 'label'> & { family: string; efforts: string[] }

/** The choice of `name` with the question about its effort, or null when it can't run here at a recommended one. */
function offer(setup: Setup, current: string | null, name: string, flag: string | null): Offer | null {
  const efforts = effortsFor(setup, name)
  if (!efforts.length || !setup.lists.permitted(setup.sendable(), setup.later()).has(name)) return null
  let model: string | null = null
  if (name !== current) {
    // The pick is kept for new sessions, where an ID sent for an alias that may already run the newest would go stale.
    if (setup.unsure().has(name)) return null
    const old = setup.older().has(name)
    // The user's pin or a list keeps the alias off the newest version.
    if (!old && (setup.lagging().has(name) || setup.aliasRuns(name) === '')) return null
    model = old ? setup.newestId(name) : name
    if (!model) return null
  }
  const runs = startEffort(setup, name, flag)
  const picks = efforts.map((effort, i): Choice => ({
    label: effort + remarks(!i && 'Recommended', effort === DEFAULT_EFFORT && "Claude Code's default", effort === 'max' && 'this session only'),
    done: `This session is now on ${named(name, effort)}.`,
    ...(effort !== runs ? { effort } : {}),
  }))
  const choice = { family: name, ...(model ? { model } : {}), efforts }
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
  // A session on an older model of its family is offered the newest one, as another family would be.
  const current = isOld(setup, model) ? null : now.model
  const offers = [...config.session.keys()].map(name => offer(setup, current, name, flag)).filter(found => found !== null)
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
