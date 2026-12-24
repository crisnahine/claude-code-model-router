// Where an agent ends whose call the user's rule `route: false` leaves as it came: the mod still holds each of its requests to the user's limits.
import { isChanged } from './call'
import type { Call, Routed } from './call'
import { builtInModel, runsAs, SESSION, surelyDecided } from './claude'
import type { Setup } from './setup'
import { holdStep } from './steps'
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
    const from = reg.family(asked) ?? setup.placed(asked, asked === sessionModel)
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
export type End = Pick<Decision, 'action' | 'level' | 'model' | 'effort' | 'reason'> & { isChanged: boolean; isStopped: boolean }

export function endOf(setup: Setup, call: Call, routed: Routed): End {
  const { decision } = routed
  const { action, level, effort } = decision
  const spared = sparedRun(setup, call, routed)
  return { action: decision.isHeld ? 'rewrite' : action, level, effort, model: action === 'deny' ? null : spared ? spared.model : decision.model || decision.was, reason: spared?.reason ?? decision.reason,
    isChanged: isChanged(decision), isStopped: !!spared?.isStopped }
}
