// What Claude reads after an agent call failed on its model, or after an agent was moved outside the user's limits mid-run.
import { type Call, routeCall } from './call'
import type { Setup } from './setup'
import { isPlain } from './text'

const TYPE = /^[\w:-]{1,80}$/ // a plugin's agents are `plugin:agent`

/** The agent switched models mid-run, so neither of them stands for its result. */
export const swapped = (models: readonly string[]): string =>
  `Model Router: this agent switched models mid-run (${models[0]} to ${models.at(-1)}), so its result needs a check before it is relied on.`

/** Another model for a call that failed on `asked`, or null where none would run it. `setup` holds the health with this failure in it. */
export function offerAfter(setup: Setup, call: Call, asked: string): string | null {
  const { reg, input: { options, parent } } = setup
  if (options.force) return null // neither a named model nor a route-around moves the call
  const usable = setup.usable()
  // A model a project added is offered only where no other is usable.
  const vouched = usable.filter(name => reg.trusted(name))
  const others = (vouched.length ? vouched : usable).filter(name => name !== asked)
  // In the order the router itself goes: up as far as the conversation's own model, the weakest ahead, then down, then further up.
  const own = reg.family(parent)
  const weaker = others.filter(name => !reg.stronger(name, asked)).sort((a, b) => reg.strength(b) - reg.strength(a))
  const stronger = others.filter(name => reg.stronger(name, asked))
  const isWithin = (name: string): boolean => own !== null && !reg.stronger(name, own)
  const runsOn = (model: string): string | null => {
    const { action, model: picked, was } = routeCall(setup, { ...call, toolInput: { ...call.toolInput, model } }).decision
    return action === 'deny' ? null : picked || was
  }
  const offer = [...stronger.filter(isWithin), ...weaker, ...stronger.filter(name => !isWithin(name))].find(name => ![null, asked].includes(runsOn(name)))
  return offer ? `The '${asked}' model looks unavailable here. This agent call re-issued with model: "${offer}" runs on a usable model.`
    + (setup.rests(asked) ? ' Model Router will route around it for up to a day.' : '') : null
}

/** A line for the conversation that gets the report, when the agent's requests or the replies to them, in order, moved to a model
 *  outside the user's limits; null when none did. */
export function movedOutside(setup: Setup, agent: string | null, models: readonly string[]): string | null {
  const { reg, input: { options: { cap, floor } } } = setup
  const familyOf = (model: string): string | null => reg.family(model) || setup.placed(model)
  const start = models[0] ? familyOf(models[0]) : null
  for (const [at, model] of [...models.entries()].reverse()) {
    const family = familyOf(model)
    if (!family || family === start) continue // a dated ID, a [1m] name or an alias of the family it began on
    const where = cap && reg.stronger(family, cap) ? `above the user's max_tier (${cap})`
      : floor && reg.stronger(floor, family) ? `below the user's min_tier (${floor})` : null
    if (!where) continue
    const who = agent && TYPE.test(agent) ? `agent \`${agent}\`` : 'an agent'
    const asked = models[at - 1]
    // A deployment's own name says nothing of the model behind it, and its answers name that one from the first on.
    if (asked && !reg.family(asked)) {
      return `Model Router: ${who} was sent to ${isPlain(asked) ? `\`${asked}\`` : 'a deployment'}${setup.placed(asked) ? `, which is set as ${setup.placed(asked)} here,` : ''} and answered as ${family}, ${where}. `
        + `Either that deployment serves ${family}, or Claude Code moved the agent along a fallbackModel chain. Say so when you report its result.`
    }
    return `Model Router: ${who} switched ${start ? `from ${start} ` : ''}to `
      + `${family} mid-run, ${where}. Claude Code moves an agent along a fallbackModel chain when its model is overloaded, and to a `
      + 'fallback model when a safety classifier flags a request. Say so when you report its result.'
  }
  return null
}
