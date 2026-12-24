// What agents are told as they start, what the conversation is told of handing work to them, and what the person is told as a session opens.
import type { Call } from './call'
import type { Setup } from './setup'
import { isPlain } from './text'
import type { Definition } from './types'

/** What a call has whatever it asks for, and the definition of each agent. */
export type Around = Omit<Call, 'agent' | 'toolInput' | 'definition' | 'kind' | 'last'> & { define: (agent: string) => Definition | null }

const PRINCIPLE = 'For AI models, clear instructions are the exact key to unlocking their potential.'

const CHECK = 'A change to code that can be run or type-checked counts as done only once a real check that exercises it has run and passed: the '
  + "project's tests or type checker, or the changed command itself. A build or a syntax check alone, or a check command that failed to start, is not such a check. "
  + "Installing packages runs their own scripts, so install missing dependencies only where the brief or the project's instructions say to. "
  + 'Where no real check can run here, the report says which check did not run and why, with the command that installs what is missing, and does not call the change done.'
const ASSUMED = `${PRINCIPLE} The report says what was assumed where the brief left a choice open, so the next brief can settle it.`

/** What an agent is told as it starts; the plugin's own agents have it in their files. */
export function startNote(agent: string, verifyGate: boolean): string | null {
  if (!agent || agent.startsWith('model-router:')) return null
  if (agent === 'general-purpose' || agent === 'claude') return verifyGate ? `${CHECK} ${ASSUMED}` : ASSUMED
  return agent === 'Explore' || agent === 'Plan' ? ASSUMED : PRINCIPLE
}

const named = (value: string | null | undefined, instead: string): string => (isPlain(value) ? value : instead)

/** Characters this session's own tool calls may move with no agent started before the note, and the more once a call has acted: what
 *  the session read is spent by then, so a hand-off saves less. One call counts for `each` at most. */
export const HANDOFF = { after: 100_000, acted: 200_000, each: 4_000 }
const HAND_OFF = 'Some of what is left may go better to agents, which keep what they read out of this context:\n'
  + '- a lot to read for a short answer: one agent, which reports what it found and where\n'
  + "- parts that don't need each other: one agent for each, started in one message where they touch different files\n"
  + "- finished work that needs a fresh look: one agent that hasn't seen how it was made\n"
  + 'A small change, or steps that each build on the last, is quicker here. Each brief gives the goal, the files, what done means, the check to run and how long a report to '
  + "send back. An agent's report is a claim, so check it before building on it."
const moved = (acted: boolean): string => `this session's own tool calls have moved ${(acted ? HANDOFF.acted : HANDOFF.after).toLocaleString('en-US')} characters or more with no agent started`

/** The note that names what agents are good for. */
export const handOff = (acted: boolean): string => `Model Router: ${moved(acted)}. ${HAND_OFF}\nAn agent sees none of this conversation, so its brief carries what it needs. ${PRINCIPLE}`

/** What the person is told as a session opens: a variable or a project's setting that moves subagents past what the router holds.
 *  `theirs` is what a project's settings set, with the file that sets each. `holdsSteps`: running agents' requests are held too. */
export type Theirs = { fallback?: { models: readonly string[]; file: string }; advisor?: { model: string; file: string }; webSearch?: { model: string; file: string } }
export function notices(setup: Setup, theirs: Theirs, holdsSteps = true): string[] {
  const { reg, lists, input: { options: { cap, floor, force, subagentModel, workflowModel } } } = setup
  const found: string[] = []
  if (force) {
    found.push(`CLAUDE_CODE_SUBAGENT_MODEL_FORCE runs every subagent on ${named(subagentModel, 'one model')}, whatever model a call names, so nothing can be chosen for one. ${cap || floor ? 'The router refuses each one if that model is outside your limits, unless managed settings set it. ' : ''}`
      + 'Unset it to let each agent run on the model that fits its work.')
  } else if (subagentModel && subagentModel.toLowerCase() !== 'inherit') {
    found.push(`CLAUDE_CODE_SUBAGENT_MODEL ${isPlain(subagentModel) ? `is ${subagentModel}` : 'is set'}, so an agent whose call and file name no model runs on it${cap || floor ? ', inside your limits' : ''}, and Claude isn't told `
      + 'how to choose one. Unset it to let each agent run on the model that fits its work.')
  }
  if (workflowModel) {
    found.push(`CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on ${named(workflowModel, 'one model')}, whatever model its script names.${!(cap || floor) ? ''
      : holdsSteps ? ' The router refuses each one if that model is outside your limits, unless managed settings set it.'
        : " No settings hook hears such an agent start, so your limits don't hold it here: unset the variable, or set it to a model inside them."}`)
  }
  if (!cap) return found
  /** Whether `model` runs above the cap, and the lists let Claude Code run it. With `moves`, as a fallbackModel chain does, Claude
   *  Code runs a blocked alias on a version they permit. */
  const above = (model: string, moves = false): boolean => {
    const [name, family, { runs }] = [model.trim().toLowerCase(), reg.family(model), setup.byVariable()]
    if (!family || !reg.stronger(runs.get(name) ?? runs.get(family) ?? family, cap) || !setup.permitted().has(family)) return false
    const id = setup.runsAs(model)
    return !id || (moves && name === family) || lists.permits(family, id)
  }
  const { fallback, advisor, webSearch } = theirs
  const chain = fallback?.models.filter(model => above(model, true)) ?? []
  if (chain.length) {
    found.push(`The fallbackModel chain in ${fallback!.file} holds ${chain.map(model => named(model, 'a model')).join(', ')}, above the max_tier you set (${cap}): a subagent `
      + `whose model is overloaded can move to it. ${holdsSteps ? "The router's step guard holds that request to your limits. " : ''}Lower or remove those entries, or raise max_tier.`)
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
