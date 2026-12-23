// What one request of a subagent goes out on. A fork, a skill or a fallback starts with no `agent.spawn`, and Claude Code can move an
// agent to another model mid-run, so each request is held to the user's limits on its own.
import { bare, undated } from './ids'
import { VARIABLE, WORKFLOW } from './limits'
import { PRECEDENCE } from './lists'
import type { Setup } from './setup'
import { isPlain, strip } from './text'
import type { World } from './world'

const SETTING = 'availableModels, deniedModels, an ANTHROPIC_DEFAULT_*_MODEL variable or modelOverrides'
const NOWHERE = `Model Router: no model runs at or under max_tier here, since ${SETTING} rules each tier out, so this agent stopped. Ask the user to change that `
  + 'setting or max_tier in /config.'

/** The model to send a request on, or the text that answers it with no request; null leaves it as it is. */
export type Hold = { model: string } | { answer: string } | null
/** One request: its model, that of the agent's first request, what a hold sent before, and whether the last request got no answer. */
export type Request = { model: string; first: string | null; sent: string | null; again: boolean }

const movedText = (model: string, bySession: boolean): string => {
  const name = isPlain(model) ? model : 'another model'
  return bySession
    ? `Model Router stopped this agent before its next request: a fallbackModel chain a project's settings set moved it to ${name}, which is stronger than this session's model. Start it again, or ask the user to review that chain.`
    : `Model Router stopped this agent before its next request: Claude Code moved it to ${name} after the model it began on failed or was refused, and that is outside the max_tier or min_tier the user set. Start it again naming a model inside them, or ask the user to change max_tier or min_tier in /config.`
}

/** The hold for one request. Under a user limit each is held; with none, only one Claude Code moved off the agent's first model to one
 *  stronger than the session's, along a fallback chain a project's settings set. */
export function holdStep(setup: Setup, { layers, theirs, around }: World, step: Request): Hold {
  const { reg, input: { options, sessionModel } } = setup
  const placed = (model: string | null): string | null => {
    const family = reg.family(model)
    return (family && reg.trusted(family) ? family : null) ?? setup.placed(model, !!model && model === sessionModel)
  }
  const own = !!(options.cap || options.floor)
  // With no limit nothing was sent in the first model's place, so one sent again on it is still the user's own choice.
  const isMoved = (own && step.again) || (step.first !== null && step.first !== step.model)
  if (!own && !(isMoved && theirs.fallback)) return null
  const session = own ? null : reg.family(sessionModel) ?? setup.placed(sessionModel, true)
  // Managed settings outrank the user's limits.
  const pins = [[VARIABLE, options.subagentModel], [WORKFLOW, options.workflowModel]] as const
  if (pins.some(([name, value]) => value && placed(value) === placed(step.model)
    && (around.managed.has(name) || (around.policyUnread && !around.projectPins.has(name))))) return null
  const [cap, floor] = own ? [options.cap, options.floor] : [session, null]
  const tiers = reg.byStrength().filter(name => reg.trusted(name))
  const under = (name: string | null): boolean => !cap || !reg.stronger(name, cap)
  const fits = (name: string | null): boolean => under(name) && !(floor && reg.stronger(floor, name))

  /** Where a model may go, best first; null where it may stay. One on no tier counts as the strongest under the user's cap. */
  const aim = (model: string | null): { to: string[]; isOver: boolean } | null => {
    const family = placed(model) ?? (options.cap ? reg.strongest(tiers) : null)
    if (!family) return null
    // A variable moves the alias alone, and an override the one ID it names.
    const id = bare(model)
    const names = [strip(model ?? '').toLowerCase(), id, undated(id), reg.data.aliases.get(id)]
    const ran = names.map(name => setup.runs().get(name ?? '')).find(found => found) ?? family
    if (fits(ran)) return null
    const inside = tiers.filter(fits)
    // Over the cap, the tiers under the floor come last.
    return under(ran) ? { to: inside, isOver: false } : { to: [...inside.reverse(), ...tiers.filter(name => under(name) && !fits(name)).reverse()], isOver: true }
  }
  const goes = aim(step.model)
  if (!goes) return null
  const open = (names: readonly string[]): string | null => {
    for (const name of names) {
      const found = setup.stepName(name, cap, floor)
      if (found) return found
    }
    return null
  }
  if (!isMoved) {
    const model = open(goes.to)
    return model ? { model } : goes.isOver ? { answer: NOWHERE } : null
  }
  // Claude Code forgets a rewrite, so each request comes back on its own model. One moved off the agent's first model, or sent again,
  // means that what was sent before didn't answer: it takes a model of the chain that is inside the limits, or none.
  const began = step.first ?? step.model
  const spent = [placed(began), placed(step.sent) ?? (own ? aim(began)?.to[0] : null)]
  const chain = PRECEDENCE.map(source => layers[source]?.fallback).find(models => models) ?? []
  const model = open([...new Set(chain.map(placed))].filter((name): name is string => !!name && !spent.includes(name) && fits(name)))
  return model ? { model } : { answer: movedText(step.model, !own) }
}

const TIERS = ['haiku', 'sonnet', 'opus', 'fable']
/** The hold by the request's own name alone, for when nothing else can be read: a name inside the limits, or one that makes it so. */
export function closedStep(model: string, cap: string | null, floor: string | null): Hold {
  const [most, least] = [TIERS.indexOf(cap ?? ''), TIERS.indexOf(floor ?? '')]
  const name = model.toLowerCase().replace('mythos', 'fable')
  const at = TIERS.findIndex(tier => name.includes(tier))
  if (most >= 0 && (at < 0 || at > most)) return { model: TIERS[most]! }
  return at >= 0 && at < least && (most < 0 || least <= most) ? { model: TIERS[least]! } : null
}
