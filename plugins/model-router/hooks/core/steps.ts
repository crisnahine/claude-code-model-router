// What one request of a subagent goes out on. A fork, a skill or a fallback starts with no `agent.spawn`, and Claude Code can move an
// agent to another model mid-run, so each request is held to the user's limits on its own.
import { unrankedText } from './claude'
import { bare, TIERS } from './ids'
import { byTheirs, managedPins, rankIt, unreadWhy } from './limits'
import { keysOf, PRECEDENCE, THEIRS } from './lists'
import type { Source } from './lists'
import type { Setup } from './setup'
import { isDict, isPlain, OPTIONS } from './text'
import { FILES } from './world'
import type { World } from './world'

const SETTING = 'availableModels, deniedModels, an ANTHROPIC_DEFAULT_*_MODEL variable or modelOverrides'
const nowhere = (isOver: boolean, most: string | null): string => `Model Router: no model is sure to run ${isOver ? 'at or under max_tier' : `from min_tier up to ${most}`} here, because of ${SETTING}, `
  + `so this agent stopped. Ask the user to change that setting or ${isOver ? 'max_tier' : 'min_tier'} in ${OPTIONS}.`

/** What Claude reads where no model inside the cap is open to an agent's web search. */
export const noSearch = (cap: string): string => `Model Router: max_tier is ${cap}, and no model at or under it is open to this agent here, because of ${SETTING}, so this search didn't run. `
  + `Go on without it, or ask the user to change that setting or max_tier in ${OPTIONS}.`

/** What Claude reads where the search would run above the cap and the variable that names another model for it can't be set. */
export const unheldSearch = (cap: string): string => `Model Router: max_tier is ${cap}, and this agent's search would run on a model above it. Something here, such as your organization's settings or another plugin, `
  + 'keeps CLAUDE_CODE_WEB_SEARCH_MODEL from being set, so this search didn\'t run. Go on without it, or tell the user.'

/** The model to send a request on, with whether the one it asked for is above the cap, or the text that answers it with no request; null leaves it as it is. */
export type Hold = { model: string; isOver: boolean } | { answer: string } | null
/** One request: its model, that of the agent's first request, what a hold sent before, and whether the last request got no answer. */
export type Request = { model: string; first: string | null; sent: string | null; again: boolean }

const movedText = (model: string, bySession: boolean): string => {
  const name = isPlain(model) ? model : 'another model'
  return bySession
    ? `Model Router stopped this agent before its next request: a fallbackModel chain a project's settings set moved it to ${name}, which is stronger than this session's model. Start it again, or ask the user to review that chain.`
    : `Model Router stopped this agent before its next request: Claude Code moved it to ${name} after the model it began on failed or was refused, and that is outside the max_tier or min_tier the user set. Start it again naming a model inside them, or ask the user to change max_tier or min_tier in ${OPTIONS}.`
}

/** The hold for one request. Under a user limit each is held; with none, only one Claude Code moved off the agent's first model to one
 *  stronger than the session's, along a fallback chain a project's settings set. */
export function holdStep(setup: Setup, { layers, theirs, around }: Pick<World, 'layers' | 'theirs' | 'around'>, step: Request): Hold {
  const { reg, input: { options, sessionModel } } = setup
  const known = (model: string | null): string | null => setup.known(model)
  const own = !!(options.cap || options.floor)
  // With no limit nothing was sent in the first model's place, so one sent again on it is still the user's own choice.
  const isOther = step.first !== null && step.first !== step.model
  const isMoved = (own && step.again) || isOther
  const chain = PRECEDENCE.map(source => layers[source]?.fallback).find(models => models) ?? []
  // Where a project's file wasn't read, its chain may have moved the agent, unless the person's own has that model.
  const isTheirs = isOther && (!!theirs.fallback || (around.unread.length > 0 && !chain.map(known).includes(known(step.model))))
  if (!own && !isTheirs) return null
  const session = reg.family(sessionModel) ?? setup.placed(sessionModel, true)
  // Managed settings outrank the user's limits. A name of theirs that nothing places stands for itself alone.
  const counted = (model: string): string => known(model) ?? bare(model)
  if (managedPins(options, around).some(name => counted(name) === counted(step.model))) return null
  if (own && around.unread.length) return { answer: unreadStop(around.unread) }
  // With no `max_tier` a project takes no agent above the session's model, as for a call, or above the weakest that the person's own settings leave from
  // `min_tier` up. A name that a project gives says nothing of the session's.
  const most = options.cap ?? reg.strongest([(setup.unrankable().has(bare(sessionModel)) ? null : session) ?? reg.trustedModel('complex'), setup.leastOpen()])
  const [cap, floor] = own ? [options.cap ?? (isTheirs ? most : null), options.floor] : [session, null]
  const tiers = reg.byStrength().filter(name => reg.trusted(name))
  const under = (name: string | null): boolean => !cap || !reg.stronger(name, cap)
  const fits = (name: string | null): boolean => under(name) && !(floor && reg.stronger(floor, name))

  const { runs, movedBy, unranked, projectMoves } = setup.byVariable()
  const inside = tiers.filter(name => fits(name) && !(most && reg.stronger(name, most)))
  /** Where a model may go, best first; null where it may stay. One on no tier counts as the strongest under the user's cap, and one that a
   *  project's settings give counts as outside the floor too. */
  const aim = (model: string | null): { to: string[]; isOver: boolean } | null => {
    const [isTheirs, top] = [own && setup.unrankable().has(bare(model)), reg.strongest(tiers)]
    const family = isTheirs ? (under(top) ? tiers.find(name => !fits(name)) : top) : known(model) ?? (options.cap && top)
    if (!family) return null
    const ran = (!isTheirs && model && setup.requestedAs(model)) || family
    if (fits(ran)) return null
    // One that rests after failed calls comes after the others.
    const best = (names: string[]): string[] => [true, false].flatMap(isWell => names.filter(name => setup.rests(name) !== isWell))
    // The tiers under the floor come last, strongest first, and only where the user's own settings leave none from the floor up: for one
    // over the cap where the lists surely close each one inside, and to raise one that is weaker by its name and by what it runs.
    const isOver = !under(ran)
    const isRaise = (name: string): boolean => !isTheirs && [family, ran].every(one => reg.stronger(name, one))
    const isLow = setup.isShort() && (!isOver || inside.every(name => setup.isClosed(name)))
    const low = isLow ? tiers.filter(name => under(name) && !fits(name) && (isOver || isRaise(name))) : []
    return { to: [...best(isOver ? [...inside].reverse() : inside), ...best(low.reverse())], isOver }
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
    if (model) return { model, isOver: goes.isOver }
    // The weakest tier inside that a setting moves shows what the person can change, as for a call.
    const own = tiers.find(name => setup.permitted().has(name) && (goes.isOver ? under(name) && runs.has(name) : fits(name) && projectMoves.has(name) && fits(projectMoves.get(name)!)))
    const [to, by] = [unranked, movedBy].map(found => found.get(own ?? ''))
    if (!own || (!to && goes.isOver)) return goes.isOver || !setup.isShort() ? { answer: nowhere(goes.isOver, most) } : null
    return { answer: `Model Router: ${goes.isOver ? `max_tier is ${cap}` : `min_tier is ${floor}`}, and ${byTheirs(setup.input, by!)} runs ${own} on ${to ? unrankedText(reg, to) : runs.get(own)}, `
      + `so no model is sure to run ${goes.isOver ? 'at or under it' : `from it up to ${most}`} and this agent stopped. Ask the user ${to ? rankIt(reg, own, to, by) : `to change ${by}.`}` }
  }
  // Claude Code forgets a rewrite, so each request comes back on its own model. One moved off the agent's first model, or sent again,
  // means that what was sent before didn't answer: it takes a model of the chain that is inside the limits, or none.
  // Past the session's model alone, by a project's chain, nothing held the first one.
  const isByChain = !options.cap && goes.isOver
  const began = step.first ?? step.model
  const spent = [known(began), known(step.sent) ?? (isByChain ? null : aim(began)?.to[0])]
  // A project's chain takes nobody past the session's model.
  const isPast = (name: string): boolean => !!theirs.fallback && !!most && reg.stronger(name, most)
  const model = open([...new Set(chain.map(known))].filter((name): name is string => !!name && !spent.includes(name) && fits(name) && !isPast(name)))
  return model ? { model, isOver: goes.isOver } : { answer: movedText(step.model, isByChain) }
}

/** The stop of an agent whose next request may go out on any model, since nothing tells what a project's settings make of a name. */
const unreadStop = (files: readonly string[]): string =>
  `Model Router: ${unreadWhy(files)}, and this agent stopped. Start it again, or where that doesn't help, ask the user to look at the file.`

/** The stop where the check of a request failed or took too long, and a project's settings may run a name on another model by what they last said. */
export const blindStop = (settings: Partial<Record<Source, unknown>>): string | null => {
  const files = THEIRS.filter(source => {
    const read = settings[source]
    return !isDict(read) || keysOf('isMove').some(key => key in read) || (isDict(read.env) && Object.keys(read.env).some(name => /^ANTHROPIC_DEFAULT_\w+_MODEL$/i.test(name)))
  })
  return files.length ? `Model Router: its check of this agent's next request failed or took too long, and this folder's ${files.map(source => FILES[source]).join(' and ')} may run a model outside `
    + "the max_tier or min_tier the user set, so this agent stopped. Start it again. If it goes on, ask the user to look for very long files in this folder's .claude." : null
}
/** The hold by the request's own name alone, for when nothing else can be read: a name inside the limits, or one that makes it so. */
export function closedStep(model: string, cap: string | null, floor: string | null): { model: string; isOver: boolean } | null {
  const [most, least] = [TIERS.indexOf(cap ?? ''), TIERS.indexOf(floor ?? '')]
  const name = model.toLowerCase().replace('mythos', 'fable')
  const at = TIERS.map(tier => name.includes(tier)).lastIndexOf(true) // of several, the strongest counts
  if (most >= 0 && (at < 0 || at > most)) return { model: TIERS[most]!, isOver: true }
  return at >= 0 && at < least && (most < 0 || least <= most) ? { model: TIERS[least]!, isOver: false } : null
}
