// Each request of a running agent is held to the user's limits, whatever started the agent: a fork, a skill or a fallback has no spawn.
import type { EngineInterface, ModelUsage, TurnStepResult } from 'claude-code'
import { TIERS } from '../core/ids'
import { chosen } from '../core/setup'
import { blindStop, closedStep, holdStep } from '../core/steps'
import type { Hold, Request } from '../core/steps'
import { look, loopOf, switches } from './live'
import type { Held, Live, Loop } from './live'
import { askAgain } from './machine'

const AGAIN = 3_000 // ms for a second try at settings that couldn't be read, since a stop ends the agent's work

/** The user's cap and floor as options name them; the weakest as a floor holds nothing. */
function limitsOf({ options }: Live): { cap: string | null; floor: string | null } {
  const [cap, floor] = [chosen(options, 'max_tier'), chosen(options, 'min_tier')]
  return { cap: cap === 'none' ? null : cap, floor: floor === 'none' || floor === TIERS[0] ? null : floor }
}

/** Whether the user set a limit, also while routing is off. */
export const hasLimits = (live: Live): boolean => Object.values(limitsOf(live)).some(limit => limit)
/** Whether the user set a limit that a request could go past. */
export const isLimited = (live: Live): boolean => switches(live).mode === 'auto' && hasLimits(live)

/** The cap that the person set, also while routing is off, or null. */
export const capSet = (live: Live): string | null => limitsOf(live).cap
/** The cap that holds now, or null. */
export const capOf = (live: Live): string | null => (switches(live).mode === 'auto' ? limitsOf(live).cap : null)

/** The hold for a request by its own name alone, where nothing else can be read. */
export function closedRequest(live: Live, model: string): ReturnType<typeof closedStep> {
  const { cap, floor } = limitsOf(live)
  return switches(live).mode === 'auto' ? closedStep(model, cap, floor) : null
}

/** The same, but a stop where a project's settings may run that name on another model. Those that no read has brought yet are asked for once more,
 *  within the time `left`. */
export async function blindHold($: EngineInterface, live: Live, model: string, left = Infinity): Promise<Hold> {
  if (isLimited(live)) await askAgain($, live.seen, Math.min(AGAIN, left - 300)).catch(() => {})
  const answer = isLimited(live) ? blindStop(live.seen.settings) : null
  return answer ? { answer } : closedRequest(live, model)
}

/** What one request goes out on. With no limit, only one Claude Code moved off its agent's first model is looked at. Never throws. */
export async function hold($: EngineInterface, live: Live, step: Request): Promise<Hold> {
  const { cap, floor } = limitsOf(live)
  if (switches(live).mode !== 'auto') return null
  if (!cap && !floor && (step.first === null || step.first === step.model)) return null
  try {
    let { setup, world } = await look($, live)
    if (isLimited(live) && world.around.unread.length) {
      await askAgain($, live.seen, AGAIN);
      ({ setup, world } = await look($, live))
    }
    return holdStep(setup, world, step)
  } catch {
    return blindHold($, live, step.model)
  }
}

/** What a hold goes by from one request to the next: the agent's, or without an id those of a session that is a teammate itself, of which this mod keeps
 *  no more than that. */
export const heldBy = (live: Live, agentId: string | undefined): Held & Partial<Loop> => (agentId === undefined ? live.mate! : loopOf(live, agentId))

/** The model that Claude Code lists an agent on, null where it lists none, as for a workflow's. A teammate that is a session itself has that one's. */
export async function modelOf($: EngineInterface, agentId: string | undefined): Promise<string | null> {
  if (agentId === undefined) return $.session.model()
  return (await $.agent.list().catch(() => [])).find(({ id }) => id === agentId)?.model ?? null
}

/** The hold for an agent's next request. Never throws. */
export async function holdRequest($: EngineInterface, live: Live, { agentId, model, messageCount }: { agentId?: string | undefined; model: string; messageCount: number }): Promise<Hold> {
  const loop = heldBy(live, agentId)
  const step = { model, first: loop.first, sent: loop.sent, again: loop.count === messageCount }
  loop.first ??= model
  loop.count = messageCount
  const held = await hold($, live, step)
  const isOwn = !step.again && loop.first === model
  if (held && 'model' in held && isOwn) loop.sent = held.model
  loop.held = switches(live).mode === 'auto' ? held : undefined
  if (isOwn) loop.ownHeld = loop.held
  // It stays so on a fallback chain's other model, since the agent's own is the same.
  loop.isOver = capOf(live) ? loop.isOver || (!!held && 'model' in held && held.isOver) : undefined
  return held
}

export const total = (used: ModelUsage): number => used.input_tokens + used.output_tokens + used.cache_read_input_tokens + used.cache_creation_input_tokens

export function added(was: ModelUsage | null, more: ModelUsage): ModelUsage {
  return {
    input_tokens: (was?.input_tokens ?? 0) + more.input_tokens,
    output_tokens: (was?.output_tokens ?? 0) + more.output_tokens,
    cache_read_input_tokens: (was?.cache_read_input_tokens ?? 0) + more.cache_read_input_tokens,
    cache_creation_input_tokens: (was?.cache_creation_input_tokens ?? 0) + more.cache_creation_input_tokens,
  }
}

/** An agent's request is over. Only one that got no answer, or a refusal, is sent again: after a compaction a new one can be as long as this one. */
export function requestDone(live: Live, agentId: string | undefined, { usage, stopReason }: TurnStepResult): void {
  if (usage && stopReason !== 'refusal') heldBy(live, agentId).count = null
}

/** The text as the model's whole response to a request that was never sent. */
export function* answered({ turnId, index }: { turnId: string; index: number }, text: string) {
  yield { kind: 'text' as const, index: 0, text }
  yield { kind: 'stop' as const, stopReason: 'end_turn' as const, usage: null }
  return { turnId, index, answer: text, toolUses: [], stopReason: 'end_turn' as const, usage: null }
}
