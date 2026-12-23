// What Claude reads after an agent call failed on its model, or after an agent was moved outside the user's limits mid-run.
import { type Call, routeCall } from './call'
import type { Setup } from './setup'

const TYPE = /^[\w:-]{1,80}$/ // a plugin's agents are `plugin:agent`

/** The agent switched models mid-run, so neither of them stands for its result. */
export const swapped = (models: readonly string[]): string =>
  `Model Router: this agent switched models mid-run (${models[0]} to ${models.at(-1)}), so its result needs a check before it is relied on.`

/** The provider refused the full ID that went out in place of the family's alias. */
export const idRefused = (sent: string, asked: string): string =>
  `${sent} isn't available here. The '${asked}' alias runs from now on, as Claude Code resolves it for this provider; the same agent `
  + 'call re-issued unchanged uses it.'

/** Another model for a call that failed on `asked`, or null where none would run it. `setup` holds the health with this failure in it. */
export function offerAfter(setup: Setup, call: Call, asked: string, isRoutedAround: boolean): string | null {
  const { reg, input: { options } } = setup
  if (options.force) return null // neither a named model nor a route-around moves the call
  const usable = setup.usable()
  // A model a project added is offered only where no other is usable.
  const vouched = usable.filter(name => reg.trusted(name))
  const others = (vouched.length ? vouched : usable).filter(name => name !== asked)
  // Weaker than the failed one first, the strongest of them ahead, then stronger, the weakest ahead.
  const weaker = others.filter(name => !reg.stronger(name, asked)).sort((a, b) => reg.strength(b) - reg.strength(a))
  const stronger = others.filter(name => reg.stronger(name, asked))
  const runsOn = (model: string): string | null => {
    const { action, model: picked, was } = routeCall(setup, { ...call, toolInput: { ...call.toolInput, model } }).decision
    return action === 'deny' ? null : picked || was
  }
  const offer = [...weaker, ...stronger].find(name => ![null, asked].includes(runsOn(name)))
  return offer ? `The '${asked}' model looks unavailable here. This agent call re-issued with model: "${offer}" runs on a usable model.`
    + (isRoutedAround ? ' Model Router will route around it for up to a day.' : '') : null
}

/** A line for the conversation that gets the report, when the agent's requests or the replies to them, in order, moved to a model
 *  outside the user's limits; null when none did. */
export function movedOutside(setup: Setup, agent: string | null, models: readonly string[]): string | null {
  const { reg, input: { options: { cap, floor } } } = setup
  const familyOf = (model: string): string | null => reg.family(model) || setup.placed(model)
  const start = models[0] ? familyOf(models[0]) : null
  for (const model of [...models].reverse()) {
    const family = familyOf(model)
    if (!family || family === start) continue // a dated ID, a [1m] name or an alias of the family it began on
    const where = cap && reg.stronger(family, cap) ? `above the user's max_tier (${cap})`
      : floor && reg.stronger(floor, family) ? `below the user's min_tier (${floor})` : null
    if (!where) continue
    return `Model Router: ${agent && TYPE.test(agent) ? `agent \`${agent}\`` : 'an agent'} switched ${start ? `from ${start} ` : ''}to `
      + `${family} mid-run, ${where}. Claude Code moves an agent along a fallbackModel chain when its model is overloaded, and to a `
      + 'fallback model when a safety classifier flags a request. Say so when you report its result.'
  }
  return null
}
