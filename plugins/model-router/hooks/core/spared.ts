// Where an agent ends whose call the user's rule `route: false` leaves as it came: the mod still holds each of its requests to the user's limits.
import { closedName, mayHold, mayRise, routeCall } from './call'
import type { Call, Routed } from './call'
import { builtInModel, movedText, runsAs, SESSION, surelyDecided, unrankedText } from './claude'
import { bare } from './ids'
import type { Setup } from './setup'
import { holdStep } from './steps'
import { plain } from './text'
import type { Because, Decision } from './types'

/** `model` is null where nothing here tells it, and where the agent is stopped (`isStopped`), since no model runs inside the limits. */
type Spared = { model: string | null; isStopped: boolean; because: Because; reason: string }

const ANY = 'a-name-no-family-has'

/** What the limits make of such an agent's requests, which ask for `model` where Claude Code has said it. Null for any other call, on the settings
 *  hooks' path, which holds no request, and where the agent runs as its call says. */
export function sparedRun(setup: Setup, call: Call, { facts, decision }: Routed, model?: string): Spared | null {
  const { reg, input: { parent, sessionModel, layers, isAliasOnly, options: { cap, floor } } } = setup
  if (decision.because?.kind !== 'spared' || isAliasOnly || !(cap || floor)) return null
  const found = surelyDecided(reg, facts, setup.settings(), call.toolInput.model)
  // The family stands in a whole ID, since a setting that moves its alias is weighed already.
  const named = model ?? (found?.name === SESSION ? parent : reg.has(found?.ran) ? `claude-${found!.ran}` : found?.name)
  // Where nothing tells the model, what all that it may be come to is sure all the same. Under Fable, Explore runs on Opus or on Fable.
  const asks = named ? [named] : (builtInModel(reg, facts) === null ? ['opus', 'fable'] : [...reg.names, ANY]).map(name => (name === ANY ? name : `claude-${name}`))
  const ends = asks.map(asked => {
    const from = reg.family(asked) ?? setup.placed(asked, bare(asked) === bare(sessionModel))
    const held = holdStep(setup, { layers, theirs: {}, around: call }, { model: asked, first: null, sent: null, again: false })
    if (!held || 'answer' in held) return { from, to: held ? null : from, isMoved: !!held }
    const moves = setup.byVariable()
    return { from, to: runsAs(reg, { runs: moves.runs, byVariable: moves }, held.model) ?? setup.placed(held.model), isMoved: true }
  })
  const [{ from, to, isMoved }] = ends as [typeof ends[number]]
  if (named && !isMoved) return null
  const [most, least] = [cap && `max_tier, ${cap},`, floor && `min_tier, ${floor},`]
  if (named && !to) {
    return { model: null, isStopped: true, because: { kind: 'none' }, reason: `${decision.reason}, but no model is sure to run inside ${[most, least].filter(Boolean).join(' and ')} here, so the router stops the agent before its first request` }
  }
  const isRaised = !cap || (!!floor && !!from && reg.stronger(to, from))
  const holds = named ? [isRaised ? least : most] : [most, least].filter(Boolean)
  return { model: ends.every(end => end.to === to) ? to : null, isStopped: false, because: !named ? decision.because : isRaised ? { kind: 'floor', on: floor! } : { kind: 'cap', on: cap! },
    reason: `${decision.reason}, and ${holds.join(' and ')} ${holds.length > 1 ? 'hold' : 'holds'} each of its requests` }
}

/** Where a call ends, for a dry run of it. */
export type End = Pick<Decision, 'level' | 'model' | 'effort' | 'reason'> & {
  action: Decision['action'] | null // null where it isn't known
  isChanged: boolean | null // the same, also where only the agent's requests show whether its effort is held
  isStopped: boolean
  isOpen: boolean // whether the user's rule counts isn't known, so what goes by that is null
  isEffortOpen: boolean // the effort is null for that, and not since the router sets none
  isLeast: boolean // the agent may run at more than `effort`
}

/** What moves the call off the model that the decision names, as the end of its reason; '' where nothing does. */
function wayOf(setup: Setup, { facts, decision: { action }, answer, ends, mayEnd }: Routed): string {
  const { reg, named, input: { parent } } = setup
  const goes = action === 'rewrite' && answer?.model
  const other = mayEnd && mayEnd !== SESSION ? setup.mayMove(ends!) : null
  if (other) {
    const to = other.to === undefined ? other.end : `${unrankedText(reg, other.to)}${named().runs.has(ends!) ? `, counted as ${other.end}` : ''}`
    return `; ${goes ? `the call goes out as ${goes}, and ` : ''}modelOverrides runs one version of ${ends} on ${to}`
  }
  const runs = movedText(reg, facts, goes || parent)
  const isLeft = surelyDecided(reg, facts, setup.settings(), answer?.dropModel ? null : goes || facts.toolInput.model)?.name === SESSION
  return runs && goes ? `; the call goes out as ${goes}${runs}` : runs && isLeft ? `; its conversation runs ${plain(parent!)}${runs}` : ''
}

function oneEnd(setup: Setup, call: Call, routed: Routed): End {
  const { decision, answer, ends, mayEnd } = routed
  const { action, level, effort } = decision
  const [spared, most, top] = [sparedRun(setup, call, routed), mayHold(setup, call, routed), mayRise(setup, call, routed)]
  const listed = action === 'keep' && answer?.model
  const lost = mayEnd === SESSION && !spared ? decision.model || decision.was : null
  const [goes, closed] = [answer?.model, closedName(setup, routed)]
  const moved = spared ? '' : wayOf(setup, routed)
  const why = closed ? `${decision.reason.replace(`; the router writes ${goes} on the call`, '')}; availableModels or deniedModels closes ${plain(closed)} here, so the router sends ${goes}` : spared?.reason ?? decision.reason
  return { action: decision.isHeld || listed ? 'rewrite' : action, level, effort, model: spared ? spared.model : lost ? null : ends,
    reason: `${why}${moved}${listed ? `; availableModels names ${decision.model} in a form that doesn't open it here, so the router sends ${listed}` : ''}`
      + `${lost ? `; availableModels or deniedModels may close the version that ${lost} runs here, and Claude Code then runs the agent on its conversation's model` : ''}${most ? `; where nobody chose its effort, it runs at ${most} at most, as the option agent_effort says` : ''}${top ? `; where it takes over more there, it runs at that, up to ${top}` : ''}`,
    isChanged: routed.isChanged || (most ? null : false), isStopped: !!spared?.isStopped, isOpen: false, isEffortOpen: false, isLeast: !!top }
}

/** Where the call ends. The rule doesn't count for an agent whose file is a project's, so until something tells whose it is, only what holds both
 *  ways is said. The settings hooks look for that file themselves, and what they can't place they take for a project's. */
export function endOf(setup: Setup, call: Call, routed: Routed): End {
  const { reg, input: { isAliasOnly, options: { mode, cap, floor } } } = setup
  if (!call.definition?.isLost || reg.data.rules.get(call.agent)?.route !== false || mode !== 'auto' || isAliasOnly) return oneEnd(setup, call, routed)
  const as = (source: string): { end: End; most: string | null } => {
    const one = { ...call, definition: { ...call.definition, source } }
    const run = routeCall(setup, one)
    return { end: oneEnd(setup, one, run), most: mayHold(setup, one, run) }
  }
  const [{ end, most }, { end: other }] = [as('project'), as('user')]
  const both = <K extends keyof End>(key: K): End[K] | null => (end[key] === other[key] ? end[key] : null)
  return { action: both('action'), level: both('level'), model: both('model'), effort: both('effort'), isChanged: both('isChanged'), isStopped: false, isOpen: true, isEffortOpen: end.effort !== other.effort, isLeast: false,
    reason: `your rule's route: false leaves this agent alone unless its file is a project's, and nothing here tells yet whose file it is${cap || floor ? '; your limits hold it either way' : ''}`
      + (most ? `; a project's runs at ${most} at most where nobody chose its effort` : '') }
}
