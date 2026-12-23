// What Claude and the person are told: the table of models by kind of work, the hand-off notes, and how a model a prompt names runs.
import { routeCall } from './call'
import type { Call, Routed } from './call'
import type { Level } from './levels'
import type { Setup } from './setup'
import { isPlain, listed } from './text'
import type { Definition } from './types'

/** What a call has whatever it asks for, and the definition of each agent. */
export type Around = Omit<Call, 'agent' | 'toolInput' | 'definition' | 'kind' | 'last'> & { define: (agent: string) => Definition | null }

const PRINCIPLE = 'For AI models, clear instructions are the exact key to unlocking their potential.'
export const BRIEF = `An agent knows only what its brief says. ${PRINCIPLE}`
export const FIRST_AGENT = `Model Router: an agent starts from its brief alone. ${PRINCIPLE}`

const HARD = 'a judgment call with an open approach or no check to run'
const SUCH = 'a design, a review, a rewrite'
const WORK = {
  lookup: 'finding, reading and listing',
  standard: 'writing and fixing code, figures and documents to a brief that settles the approach',
  complex: `${HARD} (${SUCH})`,
} as const
type Kind = keyof typeof WORK
const KINDS = Object.keys(WORK) as Kind[]
// The last row's two halves where only a review or a design runs on the stronger model.
const OTHER = 'an open approach or no check to run'
const JUDGED = 'a review or a design, said first in `description`'

const CHECK = 'A change to code that can be run, built or type-checked counts as done only once a real check that exercises it has run and passed: the '
  + "project's tests, type checker or build, or the changed command itself. A syntax-only check, or a check command that failed to start, is not such a check. "
  + 'Where no real check can run here, the report says which check did not run and why, and does not call the change done.'
const ASSUMED = `${PRINCIPLE} The report says what was assumed where the brief left a choice open, so the next brief can settle it.`

/** What an agent is told as it starts; the plugin's own agents have it in their files. */
export function startNote(agent: string, verifyGate: boolean): string | null {
  if (!agent || agent.startsWith('model-router:')) return null
  if (agent === 'general-purpose') return verifyGate ? `${CHECK} ${ASSUMED}` : ASSUMED
  return agent === 'Explore' || agent === 'Plan' ? ASSUMED : PRINCIPLE
}

const named = (value: string | null | undefined, instead: string): string => (isPlain(value) ? value : instead)
const callFor = (around: Around, agent: string, toolInput: Call['toolInput']): Call =>
  ({ ...around, agent, toolInput, definition: around.define(agent), kind: 'subagent', last: null })
const ranOn = ({ decision }: Routed): string | null => decision.model || decision.was

/** The most a first call of the main conversation runs on, whether that is under the session's model, and the most a review or a
 *  design runs on, which the first-run line doesn't hold. */
export type Top = { top: string | null; line: boolean; judged: string | null }
export function firstTop(setup: Setup, around: Around): Top {
  const { reg, input: { parent } } = setup
  const strongest = reg.family(parent) ? reg.strongest(setup.usable().filter(n => reg.trusted(n))) : null
  if (!strongest) return { top: null, line: false, judged: null }
  const runs = (description: string): string | null =>
    ranOn(routeCall(setup, callFor(around, 'general-purpose', { subagent_type: 'general-purpose', model: strongest, prompt: '', description })))
  const top = runs('')
  return { top, line: reg.stronger(reg.family(parent), top), judged: runs('Review') }
}

/** One line per kind of work: its level's model as it runs under the limits and no higher than `top`, and its effort. A review or a
 *  design gets a line of its own where it runs on a stronger model. */
function rows({ reg, input: { options: { cap, floor } } }: Setup, efforts: boolean, { top, judged }: Top): string {
  const open = reg.byStrength().filter(n => !(floor && reg.stronger(floor, n)) && !(cap && reg.stronger(n, cap)))
  const model = (level: Level, most: string | null): string | null => {
    const own = reg.modelFor(level)
    const found = own && reg.clamp(own, open)
    // With no cap, the user's own standard level runs above `top`, as the router runs it.
    const lifted = level === 'standard' && reg.data.ownStandard && !cap
    return most && reg.stronger(found, most) && !lifted ? most : found
  }
  const line = (name: string, effort: string | null, what: string): string => `- ${name}${efforts && effort ? ` at ${effort}` : ''}: ${what}\n`
  const judge = judged ? model('complex', judged) : null
  return KINDS.flatMap(level => {
    const name = model(level, top)
    if (!name) return []
    // Standard work held to a weaker model runs there one effort step up.
    const effort = level === 'standard' ? reg.effortOn(level, name) : reg.effort(level)
    return level === 'complex' && judge && reg.stronger(judge, name) ? [line(name, effort, OTHER), line(judge, effort, JUDGED)] : [line(name, effort, WORK[level])]
  }).join('')
}

const REDO = 'A redo after a failed check or a gap in the report keeps its `description` with "Redo:" in front and runs '
const bound = (floor: string | null): string => (floor ? 'limits' : 'cap')

/** The level rule for Claude, written as facts, from the registry, so a rules file that moves a level moves the note. */
export function tableOf(setup: Setup, held: Top): string {
  const { reg, input: { options: { cap, floor, force, subagentModel, subagentEffort, effortLevel } } } = setup
  // CLAUDE_CODE_EFFORT_LEVEL wins over a call's effort, and either variable keeps a redo's effort.
  const fixed = effortLevel ? "CLAUDE_CODE_EFFORT_LEVEL sets every subagent's effort, so an `effort` on a call has no effect." : ''
  if (force) {
    const lead = `CLAUDE_CODE_SUBAGENT_MODEL_FORCE runs every subagent on ${named(subagentModel, 'one model')}, so a \`model\` on an Agent call has no effect.`
    if (fixed) return `${lead} ${fixed}`
    const groups: [string, string[]][] = []
    for (const level of KINDS) {
      const [effort, what] = [reg.effort(level), level === 'complex' ? `${HARD}, such as ${SUCH}` : WORK[level]]
      if (!effort) continue // an override file can leave a level with none
      if (groups.at(-1)?.[0] === effort) groups.at(-1)![1].push(what)
      else groups.push([effort, [what]])
    }
    return lead + (groups.length ? ` Model Router keeps the \`effort\` a call names, by the work: ${groups.map(([effort, whats]) => `${effort} for ${whats.join(' and ')}`).join('; ')}.` : '')
      + (subagentEffort ? '' : ` ${REDO}one effort step higher.`)
  }
  const upTo = held.top ? `up to ${held.top}` : ''
  const within = upTo || (cap ? `within the user's ${bound(floor)}` : "up to this session's model")
  // With no line under the session's model, an agent file's own model can run above `top`.
  const own = held.line ? upTo : ''
  let neither = `its agent's own model, else at the level its tools put it${own ? `, ${own}` : cap || floor ? `, within the ${bound(floor)}` : ''}`
  if (subagentModel) neither = `its agent's own model${own ? `, ${own},` : floor ? ', within the limits,' : cap ? ', capped,' : ''} or CLAUDE_CODE_SUBAGENT_MODEL`
  else {
    const { unnamed } = reg.data
    const model = unnamed && reg.select(unnamed.needs)
    if (model && setup.usable().includes(model)) neither += ` (${model} at ${unnamed!.effort} at standard, in a session on a stronger model)`
  }
  const lead = fixed ? `Model Router keeps the \`model\` an Agent call names, ${within}. ${fixed} Here every Agent call names a model, by the work:\n`
    : `Model Router keeps the \`model\` and \`effort\` an Agent call names, ${within}${subagentEffort ? '' : ', and fills in `effort` when a call names only a model'}. `
      + 'Here every Agent call names both, by the work:\n'
  return `${lead}${rows(setup, !fixed, held)}A call that names neither runs on ${neither}. ${REDO}`
    + `${fixed || subagentEffort ? 'on a stronger model than the run it redoes' : 'above the run it redoes, effort before model'}.`
}

export const stagesNote = ({ input: { options: { effortLevel } } }: Setup): string =>
  `In a Workflow script, each \`agent()\` stage names ${effortLevel ? '`model`' : '`model` and `effort`'} by the same table.`

/** Characters this session's own tool calls may move with no agent started before the note, and the more once a call has acted: what
 *  the session read is spent by then, so a hand-off saves less. One call counts for `each` at most. */
export const HANDOFF = { after: 100_000, acted: 200_000, each: 4_000 }
const HAND_OFF = "With Model Router this session coordinates and agents do the work. Agents run on the cheapest model that fits their work, and what they read stays "
  + "out of this context. This replaces the Agent tool's own advice on when to spawn: hand to an agent whatever takes more than two tool calls (a search or a read across "
  + 'files, a change, a long check), and keep here the plan, the briefs, a look at what came back and the answer. A job that is one chain of steps goes to one agent. A job in '
  + 'parts gets one agent per part, started in one message when the parts touch different files. Each brief gives the goal, the files, what done means, the check to run and how '
  + "long a report to send back. An agent's report is a claim: work no check ran on gets a review by a second agent before it counts. A workflow stage or a teammate counts as an agent."
const moved = (acted: boolean): string => `this session's own tool calls have moved ${(acted ? HANDOFF.acted : HANDOFF.after).toLocaleString('en-US')} characters or more with no agent started`

/** The note that hands work to agents, without the table for a session that has it. */
export function handOff(setup: Setup, held: Top, acted: boolean, withTable: boolean): string {
  // Says nothing of how the refusals can end without an agent: a model told that would wait them out.
  const refuses = setup.input.options.delegation === 'strict' ? ' From here, reads, searches, edits and commands are refused until an agent starts.' : ''
  return `Model Router: ${moved(acted)}. ${HAND_OFF}${refuses}${withTable ? `\n${tableOf(setup, held)}\n${stagesNote(setup)}` : ''}\n${BRIEF}`
}
export const refusal = (acted: boolean): string => `Model Router (delegation: strict): ${moved(acted)} (a fork or the web-fetch agent does not count as one), so this one is `
  + 'refused. Hand this work to an agent now: once one starts, tool calls run here again.'
export const LIFTED = 'Model Router (delegation: strict): the refusals are off now, so tool calls run here.'
/** Added to the refusal of a page read through the built-in web-fetch agent, which is no hand-off. */
export const FETCH = "A page the web-fetch agent reads counts as this session's own read. Give the page to another agent, which can fetch it itself."

/** How a model the person's request names runs here. `others` are the plugin's own agents. */
export function namedNote(setup: Setup, around: Around, wanted: string, others: readonly string[]): string | null {
  const { reg, input: { options: { mode, force, cap, floor } } } = setup
  if (mode !== 'auto' || force || !setup.usable().length) return null
  const ruled = [...reg.data.rules].filter(([, rule]) => reg.family(rule.model)).map(([agent]) => agent)
  const routed = new Map([...new Set(['general-purpose', ...others, ...ruled])].map(agent =>
    [agent, routeCall(setup, callFor(around, agent, { subagent_type: agent, model: wanted, prompt: '', description: '' }))] as const))
  const plain = routed.get('general-purpose')!
  const { parent, bound: most } = plain.facts
  const [final, clamped] = [ranOn(plain), reg.clamp(wanted, setup.usable())]
  const under = "the strongest model under the session's" // where a first run goes
  const unless = `unless the user writes a sentence like "use ${wanted} for this"`
  let runs = `runs on ${final}, since ${wanted} isn't available here`
  if (!final) runs = plain.decision.action === 'deny' ? 'is refused, and its result says why' : `runs on the session's own model, ${unless}`
  else if (!cap && final !== clamped) {
    const what = final === parent ? "the session's model" : final === floor ? 'the min_tier the user set' : final === most ? "the model the user's prompt asked for"
      : parent && reg.stronger(parent, final) ? under : "the most the user's own settings allow it"
    const apart = new Map<string, string[]>()
    for (const [agent, found] of [...routed].sort(([a], [b]) => (a < b ? -1 : 1))) {
      const model = ranOn(found)
      if (model && model !== final) apart.set(model, [...apart.get(model) ?? [], agent])
    }
    runs = [`runs on ${final}, ${what}, ${unless}`, ...[...apart].map(([model, agents]) => `For ${listed(agents)} it runs on ${model}`)].join('. ')
  } else if (final === wanted) runs = 'runs on it, and Model Router keeps it'
  else if (reg.stronger(clamped, final)) runs = `runs on ${final}, ${under}, ${unless}`
  else if (cap && reg.stronger(wanted, cap)) runs = final === cap ? `runs within the cap the user set, ${cap}` : `runs on ${final}, within the cap the user set (${cap})`
  else if (floor && reg.stronger(floor, wanted)) runs = `runs on ${final}, since the user set ${floor} as the weakest model allowed`
  return `The request mentions the ${wanted} model. If it asks for that model, an Agent call with model: "${wanted}" ${runs}.`
}

/** What the person is told as a session opens: a variable or a project's setting that moves subagents past what the router holds.
 *  `theirs` is what a project's settings set, with the file that sets each. */
export type Theirs = { fallback?: { models: readonly string[]; file: string }; advisor?: { model: string; file: string }; webSearch?: { model: string; file: string } }
export function notices(setup: Setup, theirs: Theirs): string[] {
  const { reg, lists, input: { options: { cap, floor, force, subagentModel, workflowModel } } } = setup
  const found: string[] = []
  const yours = cap ? `within your ${bound(floor)}` : `up to this session's model${floor ? ', no weaker than your floor' : ''}`
  if (force) {
    found.push(`CLAUDE_CODE_SUBAGENT_MODEL_FORCE pins every subagent to ${named(subagentModel, 'one model')}, so Model Router sets only their effort. Without it, an `
      + `agent call would run on the model it names, ${yours}.`)
  } else if (subagentModel) {
    found.push(`CLAUDE_CODE_SUBAGENT_MODEL ${isPlain(subagentModel) ? `is ${subagentModel}` : 'is set'}. Model Router names a model on every agent call that names none, `
      + `${yours}, and names the variable's model where it is inside.`)
  }
  if (workflowModel) {
    found.push(`CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on ${named(workflowModel, 'one model')} when its script names no model, so the router `
      + 'sets only their effort, and refuses a stage whose model runs outside your limits.')
  }
  if (!cap) return found
  /** Whether `model` runs above the cap, and the lists let Claude Code run it. With `moves`, as a fallbackModel chain does, Claude
   *  Code runs a blocked alias on a version they permit. */
  const above = (model: string, moves = false): boolean => {
    const family = reg.family(model)
    const ran = setup.runs().get(model.trim().toLowerCase()) ?? (family && (setup.runs().get(family) ?? family))
    if (!ran || !reg.stronger(ran, cap)) return false
    if (!family) return true
    if (!setup.permitted().has(family)) return false
    const id = setup.runsAs(model, { sent: false })
    return !id || (moves && model.trim().toLowerCase() === family) || lists.permits(family, id)
  }
  const { fallback, advisor, webSearch } = theirs
  const chain = fallback?.models.filter(model => above(model, true)) ?? []
  if (chain.length) {
    found.push(`The fallbackModel chain in ${fallback!.file} holds ${chain.map(model => named(model, 'a model')).join(', ')}, above the max_tier you set (${cap}): a subagent `
      + "whose model is overloaded can move to it. The router's step guard holds that request to your limits. Lower or remove those entries, or raise max_tier.")
  }
  if (advisor && above(advisor.model)) {
    found.push(`The advisorModel in this project's ${advisor.file} is ${named(advisor.model, 'a model')}, above the max_tier you set (${cap}): a subagent consults it, `
      + `which the router can't hold. Remove it, or lower it to ${cap} or below, or raise max_tier.`)
  }
  // Outside plan mode `opusplan` searches on Sonnet, and `default` goes out as that name.
  if (webSearch && !/^(?:opusplan|default)(?:\[|$)/i.test(webSearch.model.trim()) && above(webSearch.model)) {
    found.push(`The CLAUDE_CODE_WEB_SEARCH_MODEL in this project's ${webSearch.file} is ${named(webSearch.model, 'a model')}, above the max_tier you set (${cap}): every `
      + `WebSearch runs on it, a subagent's too, which the router can't hold. Remove it, or set it to inherit or to ${cap} or below, or raise max_tier.`)
  }
  return found
}
