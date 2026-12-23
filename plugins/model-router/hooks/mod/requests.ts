// Each request of a running agent is held to the user's limits, whatever started the agent: a fork, a skill or a fallback has no spawn.
import type { EngineInterface, ModelUsage, TurnStepResult } from 'claude-code'
import { closedStep, holdStep } from '../core/steps'
import type { Held, Step } from '../core/steps'
import { look, loopOf, switches } from './live'
import type { Live } from './live'

/** The user's cap and floor as options name them; haiku as a floor holds nothing. */
function limitsOf({ options }: Live): { cap: string | null; floor: string | null } {
  const [cap, floor] = [options.max_tier, options.min_tier].map(value => String(value ?? '').trim().toLowerCase()) as [string, string]
  return { cap: ['', 'none'].includes(cap) ? null : cap, floor: ['', 'none', 'haiku'].includes(floor) ? null : floor }
}

/** Whether the user set a limit that a request could go past. */
export function isLimited(live: Live): boolean {
  const { cap, floor } = limitsOf(live)
  return switches(live).mode === 'auto' && !!(cap || floor)
}

/** The hold for a request by its own name alone, where nothing else can be read. */
export function closedRequest(live: Live, model: string): Held {
  const { cap, floor } = limitsOf(live)
  return switches(live).mode === 'auto' ? closedStep(model, cap, floor) : null
}

/** What one request goes out on. With no limit, only one Claude Code moved off its agent's first model is looked at. Never throws. */
export async function hold($: EngineInterface, live: Live, step: Step): Promise<Held> {
  const { cap, floor } = limitsOf(live)
  if (switches(live).mode !== 'auto') return null
  if (!cap && !floor && (step.first === null || step.first === step.model)) return null
  try {
    const { setup, world } = await look($, live)
    return holdStep(setup, world, step)
  } catch {
    return closedRequest(live, step.model)
  }
}

/** The hold for an agent's next request. Never throws. */
export async function holdRequest($: EngineInterface, live: Live, { agentId, model, messageCount }: { agentId: string; model: string; messageCount: number }): Promise<Held> {
  const loop = loopOf(live, agentId)
  const step = { model, first: loop.first, sent: loop.sent, again: loop.count === messageCount }
  loop.first ??= model
  loop.count = messageCount
  const held = await hold($, live, step)
  if (held && 'model' in held && !step.again && loop.first === model) loop.sent = held.model
  loop.held = switches(live).mode === 'auto' ? held : undefined
  return held
}

export function added(total: ModelUsage | null, more: ModelUsage): ModelUsage {
  return {
    input_tokens: (total?.input_tokens ?? 0) + more.input_tokens,
    output_tokens: (total?.output_tokens ?? 0) + more.output_tokens,
    cache_read_input_tokens: (total?.cache_read_input_tokens ?? 0) + more.cache_read_input_tokens,
    cache_creation_input_tokens: (total?.cache_creation_input_tokens ?? 0) + more.cache_creation_input_tokens,
  }
}

/** An agent's request is over. */
export function requestDone(live: Live, agentId: string, done: Pick<TurnStepResult, 'usage' | 'stopReason'> | undefined): void {
  const loop = loopOf(live, agentId)
  if (!done?.usage) {
    loop.failed = null // a full conversation gets no answer either, and only a summary can save it
    return
  }
  if (loop.held) loop.heldUsage = added(loop.heldUsage, done.usage)
  // Only a request that got no answer, or a refusal, is sent again: after a compaction a new one can be as long as this one.
  if (done.stopReason !== 'refusal') loop.count = null
}

/** The text as the model's whole response to a request that was never sent. */
export function* answered({ turnId, index }: { turnId: string; index: number }, text: string) {
  yield { kind: 'text' as const, index: 0, text }
  yield { kind: 'stop' as const, stopReason: 'end_turn' as const, usage: null }
  return { turnId, index, answer: text, toolUses: [], stopReason: 'end_turn' as const, usage: null }
}
