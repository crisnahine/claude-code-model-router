// What Claude reads after an agent call failed on its model, or after an agent was moved outside the user's limits mid-run.
import { type Call, routeCall } from './call'
import { unrankedText } from './claude'
import { bare, isId, isSame } from './ids'
import { bounds, FORCE, managedPins, VARIABLE } from './limits'
import { overridesOf, THEIRS } from './lists'
import type { Setup } from './setup'
import { isPlain, OPTIONS, plain } from './text'
import type { World } from './world'

const TYPE = /^[\w:-]{1,80}$/ // a plugin's agents are `plugin:agent`

/** The agent switched models mid-run, so neither of them stands for its result. */
export const swapped = (models: readonly string[]): string =>
  `Model Router: this agent switched models mid-run (${models[0]} to ${models.at(-1)}), so its result needs a check before it is relied on.`

/** Another model for a call that failed on `asked`, or null where none would run it. `setup` holds the health with this failure in it. */
export function offerAfter(setup: Setup, call: Call, asked: string): string | null {
  const { reg, input: { options } } = setup
  if (options.force) return null // neither a named model nor a route-around moves the call
  const usable = setup.usable()
  // A model a project added is offered only where no other is usable.
  const vouched = usable.filter(name => reg.trusted(name))
  const others = (vouched.length ? vouched : usable).filter(name => name !== asked)
  // In the order the router itself goes: up as far as the conversation's own model, the weakest ahead, then down, then further up.
  const own = setup.own()
  const weaker = others.filter(name => !reg.stronger(name, asked)).sort((a, b) => reg.strength(b) - reg.strength(a))
  const stronger = others.filter(name => reg.stronger(name, asked))
  const isWithin = (name: string): boolean => own !== null && !reg.stronger(name, own)
  const isOther = (model: string): boolean => {
    const { ends, orElse } = routeCall(setup, { ...call, toolInput: { ...call.toolInput, model } })
    return ![ends, orElse].includes(asked) && ends !== null
  }
  const offer = [...stronger.filter(isWithin), ...weaker, ...stronger.filter(name => !isWithin(name))].find(isOther)
  return offer ? `The '${asked}' model looks unavailable here. This agent call re-issued with model: "${offer}" runs on a usable model.`
    + (setup.rests(asked) ? ' Model Router will route around it for up to a day.' : '') : null
}

/** The family that a request ran on which asked for `model`, as Claude Code tells a hook of it: it applies `modelOverrides` once more to that name, also where
 *  an alias took it from there (measured on 2.1.358 and 2.1.355). The name itself where nothing places it. */
export const ranOn = (setup: Setup, model: string): string => setup.requested(model) ?? model

/** Whether two names are of one family, whatever their versions. */
export function isOfOne(setup: Setup, one: string, other: string): boolean {
  const family = setup.ranFamily(one)
  return !!family && family === setup.ranFamily(other)
}

/** Whether a setting that sends a request for `asked` on to another model tells why `ran` answered it, so that nothing switched. Nothing here tells which ID an
 *  alias stands for, so each entry for one of its family counts, and the one after it. */
export function isSentOn(setup: Setup, asked: string, ran: string): boolean {
  const { reg, lists: { ids } } = setup
  const familyOf = (name: string): string | null => setup.ranFamily(name)
  const [own, to] = [ids.get(bare(asked)), ranOn(setup, asked)]
  const entries = own ? [own] : reg.has(bare(asked)) ? [...ids].filter(([id]) => reg.family(id) === bare(asked)).flatMap(([, to]) => [to, ids.get(bare(to)) ?? to]) : []
  return [...entries, ...(to === familyOf(asked) ? [] : [to])].some(to => isSame(to, ran, familyOf))
}

/** Whether managed settings pin agents to `family`, or may, which outranks the user's limits. */
const isManaged = (setup: Setup, around: World['around'], family: string): boolean =>
  managedPins(setup.input.options, around).some(name => [setup.known(name), setup.requested(name)].includes(family))

/** Where the model that an agent's last request went out on stands outside the user's limits, as a clause; null where the agent may stay on it: one
 *  inside or that nobody can place, one that managed settings pin, and one under the floor where the lists leave nothing open from there up
 *  to the conversation that `setup` is for. */
export function strayedTo(setup: Setup, { around }: Pick<World, 'around'>, model: string): string | null {
  const { reg, input: { options } } = setup
  const family = setup.known(model)
  const where = family && bounds(reg, options, family)
  if (!where || isManaged(setup, around, family)) return null
  return reg.stronger(options.floor, family) && setup.isShort() ? null : `${family}, ${where}`
}

/** Where each family that a call for `model` may run on stands outside the limits, null for one inside. `model` is null for one that names none. */
export const standsOf = (setup: Setup, world: Pick<World, 'around'>, model: string | null): (string | null)[] =>
  [true, false].flatMap(isNamed => [...setup.mayRun(model, isNamed).keys()]).map(family => strayedTo(setup, world, family))

/** What a name nobody can rank counts as, as a clause: outside max_tier, and one that a project's settings give (`isTheirs`) outside min_tier too. Null where no
 *  model is outside. */
export function unrankedAs({ reg, input: { options } }: Setup, isTheirs: boolean): string | null {
  const all = reg.byStrength().filter(name => reg.trusted(name)).reverse()
  const where = all.map(name => bounds(reg, isTheirs ? options : { ...options, floor: null }, name)).find(Boolean)
  return where ? `which counts as ${where}` : null
}

/** The same for a whole Claude ID of a family that nothing here knows, as a newer one's. Null for any other name, for the model of the session or of its turn
 *  (`turns`), and for one that managed settings or the person force on agents. */
function newerAs(setup: Setup, { projectPins }: World['around'], model: string, turns: string | null): string | null {
  const { sessionModel, options: { force, subagentModel, workflowModel } } = setup.input
  const forced = force && ![FORCE, VARIABLE].some(name => projectPins.has(name)) ? subagentModel : null
  if (setup.known(model) || !isId(model) || [sessionModel, turns, forced, workflowModel].some(name => bare(name) === bare(model))) return null
  const counts = unrankedAs(setup, false)
  return counts && `${plain(bare(model))}, of a family that nothing here knows, ${counts}`
}

/** The same as `strayedTo` of the name that a hook hears an agent's last request asked for. One nobody can rank counts as outside only where a project's
 *  settings give it or it is a whole ID of a newer family: any other can come from a setting no hook sees, such as an organization's in the Windows registry. */
export function toldOutside(setup: Setup, world: Pick<World, 'around' | 'theirs'>, model: string, turns: string | null = null): string | null {
  const { reg, input } = setup
  const { vast } = world.theirs
  if (vast) {
    // Any name may run on another model there.
    const [family, seems] = [setup.known(model), unrankedAs(setup, true)]
    return !seems || (family && isManaged(setup, world.around, family)) ? null : `a model that nothing here tells, with too much in this folder's ${vast.join(' and ')} to work through, ${seems}`
  }
  const { subagentModel } = input.options
  const isTheirs = !!subagentModel && world.around.projectPins.has(VARIABLE) && !setup.known(subagentModel)
  const odd = new Map([...(isTheirs ? [[bare(subagentModel), VARIABLE] as const] : []), ...setup.unrankable()])
  const theirs = input.files.map(({ ids }) => ids.get(bare(model)))
  const name = [model, ...theirs].find(one => odd.has(bare(one)))
  if (!name) {
    if (setup.known(model) || !isId(model)) return strayedTo(setup, world, setup.requestedAs(model) ?? model)
    // An entry can move an ID of any family, and a project's may not have been loaded.
    const all = [overridesOf(input.layers, THEIRS).get(bare(model)) ?? model, ...theirs].filter(one => one !== undefined)
    return all.map(one => strayedTo(setup, world, one) ?? newerAs(setup, world.around, one, turns)).find(Boolean) ?? null
  }
  const counts = unrankedAs(setup, true)
  return counts && `${unrankedText(reg, bare(name))} that ${odd.get(bare(name))} in this folder's settings may give, ${counts}`
}

const named = (agent: string | null): string => (agent && TYPE.test(agent) ? `agent \`${agent}\`` : 'an agent')
/** What Claude reads of an agent that was stopped for it. */
export const stoppedText = (agent: string, where: string): string =>
  `Model Router: ${named(agent)} ran on ${where}, so it was stopped before its next tool call and its work isn't done. Nothing showed that as it started. `
  + `Start the work another way, on a model inside the limits, or ask the user to change them in ${OPTIONS}.`
/** What Claude reads in place of sending a message to an agent that would run there, or that can where `isUnsure`: the main conversation's own may not. */
export const wakesText = (agent: string, where: string, isUnsure = false): string =>
  `Model Router: ${isUnsure ? "an agent's message can" : 'a message would'} wake ${named(agent)} on ${where}, so this one isn't sent. `
  + `${isUnsure ? 'Say in your report what that agent should be told, so that the main conversation can send it, or start' : 'Start'} a new agent on a model inside the limits, with the whole task in its prompt, or ask the user to change the limits in ${OPTIONS}.`
/** What Claude reads of one that was done before a tool call could stop it. */
export const ranText = (agent: string, where: string): string =>
  `Model Router: ${named(agent)} ran on ${where}. Nothing showed that as it started. Say so when you report its result.`

/** A line for the conversation that gets the report, when the agent's requests or the replies to them, in order, moved to a model
 *  outside the user's limits; null when none did. */
export function movedOutside(setup: Setup, agent: string | null, models: readonly string[]): string | null {
  const { reg, input: { options: { cap, floor } } } = setup
  const start = setup.known(models[0])
  for (const [at, model] of [...models.entries()].reverse()) {
    const family = setup.known(model)
    const asked = models[at - 1]
    // A dated ID, a [1m] name or an alias of the family it began on, or an answer to a [1m] name, which leaves that out (measured on 2.1.355 and 2.1.358).
    if (!family || family === start || bare(asked) === bare(model)) continue
    const where = cap && reg.stronger(family, cap) ? `above the user's max_tier (${cap})`
      : floor && reg.stronger(floor, family) ? `below the user's min_tier (${floor})` : null
    if (!where) continue
    const who = named(agent)
    // A deployment's own name says nothing of the model behind it, and its answers name that one from the first on.
    if (asked && !reg.family(asked)) {
      return `Model Router: ${who} was sent to ${isPlain(asked) ? `\`${asked}\`` : 'a deployment'}${setup.known(asked) ? `, which is set as ${setup.known(asked)} here,` : ''} and answered as ${family}, ${where}. `
        + `Either that deployment serves ${family}, or Claude Code moved the agent along a fallbackModel chain. Say so when you report its result.`
    }
    return `Model Router: ${who} switched ${start ? `from ${start} ` : ''}to `
      + `${family} mid-run, ${where}. Claude Code moves an agent along a fallbackModel chain when its model is overloaded, and to a `
      + 'fallback model when a safety classifier flags a request. Say so when you report its result.'
  }
  return null
}
