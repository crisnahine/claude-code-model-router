// What the router decided, in the few plain words a drawing has room for. The full reason is the router's own.
import { UNNAMED, worksOf } from '../core/guide'
import type { Call } from '../core/call'
import type { Marks } from '../core/records'
import { byVariable, modelsOf, stateOf, tried, variableModel } from '../core/report'
import type { About } from '../core/report'
import type { Setup } from '../core/setup'
import type { Because, Decision } from '../core/types'
import type { Routes } from './ladder'
import { modelName, plainName } from './marks'

const OUT: Readonly<Record<string, string>> = {
  above_cap: 'above your limit', below_floor: 'below your minimum', project_model_under_cap: 'not used while a limit is set',
  project_model_under_floor: 'not used while a minimum is set', not_permitted: 'not allowed here', routed_around: 'resting after failed calls',
}

// A `…` stands for the limit's own name.
const WORDS: Readonly<Record<Because['kind'], string>> = {
  call: 'Claude picked it', rule: 'a rule picks it', agent: "the agent's own model", finder: 'it only finds and reads', caller: "its conversation's model",
  claude: "Claude Code's own choice", variable: 'the default for agents', force: 'set for every agent', stage: 'set for every workflow agent',
  cap: 'your limit is …', floor: 'your minimum is …', short: "your minimum can't be held here", project: "a project's file can't raise it higher",
  closed: OUT.not_permitted!, rests: OUT.routed_around!, moved: 'set to another model here',
  up: 'one step up', same: 'no step left', spared: 'a rule leaves it alone', off: 'routing is off', none: 'no other model is allowed here',
  unplaced: "your limits don't know the model Claude named", unread: "its file can't be read here", settings: "this folder's settings can't be read",
  unknown: "its conversation's model isn't known",
}
const OF_ONE: readonly Because['kind'][] = ['closed', 'rests', 'moved'] // what holds for one model, which the words then name

/** Why a call runs on the model it does; undefined for one that doesn't start. */
export function whyOf({ because, was, escalatedFrom }: Pick<Decision, 'because'> & Partial<Decision>): string | undefined {
  if (!because) return undefined
  const { kind, on } = because
  // The line names `was` itself: "from Opus: not allowed here".
  const one = OF_ONE.includes(kind) && on !== was ? `${plainName(on) ? modelName(on!) : 'the model named'} is ` : ''
  return `${escalatedFrom ? 'a second try, ' : ''}${one}${WORDS[kind].replace('…', modelName(on ?? ''))}`
}

/** The work each model gets. Where the person's own variable chooses, one gets it all, even outside the limits where managed settings name it,
 *  or none does, since every call is refused. */
function workOf(setup: Setup, about: About): Map<string, string> {
  const { force } = setup.input.options
  if (!force && !variableModel(setup.input.options)) return worksOf(setup)
  const { ends, refusal } = byVariable(setup, about)
  return new Map(ends && !refusal ? [[ends, force || setup.inside().length === 1 ? 'every agent' : UNNAMED]] : [])
}

/** Why no agent can start here, in a few words; undefined where a call gets through that names a model, an ID of the lists or none, or an agent
 *  that a rule is for or whose file says `inherit`. A fork, which can still run on its conversation's model, is left out. */
export function blockOf(setup: Setup, about: About, marks: Marks, now: number): string | undefined {
  const { reg, lists, input: { options: { force } } } = setup
  const { facts, decision } = tried(setup, about)
  const others = (): Partial<Call>[] => [...[...reg.byStrength(), ...lists.allow ?? []].map(model => ({ toolInput: { model } })),
    ...[...reg.data.rules.keys()].map(agent => ({ agent, definition: { source: 'user' } })), { definition: { source: 'user', inherits: true } }]
  if (decision.action !== 'deny' || others().some(more => tried(setup, about, more).decision.action !== 'deny')) return undefined
  if (facts.unread.length) return WORDS.settings
  if (!force || !setup.inside().length) return 'no model inside your limits is allowed here'
  const forced = reg.family(decision.was)
  return forced ? `each has to run on ${modelName(forced)}, ${OUT[stateOf(setup, marks, forced, now)[0]] ?? 'outside your limits'}` : "each has to run on a model your limits don't know"
}

/** The models from the weakest up, with the work each one gets, or why it gets none. With routing off only Claude Code's own lists hold. */
export function rungsOf(setup: Setup, about: About, marks: Marks, now: number): NonNullable<Routes['rungs']> {
  const isClosed = (name: string): boolean => setup.reg.has(name) && !setup.permitted().has(name) // nothing tells it of one that a limit leaves unused
  if (setup.input.options.mode !== 'auto') return modelsOf(setup).map(name => ({ name, ...(isClosed(name) ? { out: OUT.not_permitted! } : {}) }))
  const { reg, input: { parent, options: { cap, force } } } = setup
  const works = workOf(setup, about)
  // A model above the one that calls with no name run on has no work of its own, but Claude can name it, and under a limit a redo climbs there.
  const usual = force || !reg.family(parent) ? null : reg.strongest([...works.keys()])
  const isSpare = (name: string): boolean => !!usual && reg.stronger(name, usual)
  // Where nothing else can take the calls of one that rests, they still go to it.
  const isKept = (name: string): boolean => {
    const { action, model, was } = tried(setup, about, { toolInput: { model: name } }).decision
    return action !== 'deny' && (model ?? was) === name
  }
  return modelsOf(setup).map(name => {
    const [status] = stateOf(setup, marks, name, now)
    const work = works.get(name) ?? (isSpare(name) ? `when Claude names it${cap ? ', or a redo' : ''}` : undefined)
    // One outside the limits has work only where managed settings give it.
    const isIn = status === 'routed_around' ? isKept(name) : works.has(name) && (status === 'above_cap' || status === 'below_floor')
    const out = isIn ? undefined : OUT[status]
    return { name, ...(out ? { out } : work ? { work } : {}), ...(status === 'routed_around' ? { retry: true as const } : {}) }
  })
}
