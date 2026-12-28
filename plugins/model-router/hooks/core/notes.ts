// What agents are told as they start, what the conversation is told of handing work to them, and what the person is told as a session opens.
import type { Call } from './call'
import { runsAs } from './claude'
import { bounds } from './limits'
import type { Setup } from './setup'
import { isPlain } from './text'
import type { Definition } from './types'

/** What a call has whatever it asks for, and the definition of each agent. */
export type Around = Omit<Call, 'agent' | 'toolInput' | 'definition' | 'kind' | 'last'> & { define: (agent: string) => Definition | null }

/** The plugin's five agents, by the names that Claude Code starts them under. */
export const ROLE_AGENTS: readonly string[] = ['scout', 'implementer', 'verifier', 'architect', 'reviewer'].map(name => `model-router:${name}`)

/** The sentence that every text for an agent has, by the owner's decision: each agent's file, the skill, the start note and what the main conversation reads of briefs. */
export const PRINCIPLE = 'For AI models, clear instructions are the exact key to unlocking their potential.'

const CHECK = "Code you change is done only once a real check of it has run and passed: the project's tests or type checker, or the changed command itself, not a build or a syntax check alone. "
  + "If no such check can run, report which one and why, with the command that installs what is missing, and don't call the change done. Install packages only where the brief or the project's instructions say to."
const ASSUMED = 'Report what you assumed where the brief left a choice open.'

/** What an agent is told as it starts, the principle first: Claude Code's two types that do any task also what a real check is and to say what they assumed, and Plan
 *  the latter alone, since it has no tool that edits a file. The file of any other says what that one is for. The plugin's own agents have it all in their files. */
export function startNote(agent: string, verifyGate: boolean): string | null {
  if (agent.startsWith('model-router:')) return null
  if (agent === 'general-purpose' || agent === 'claude') return `${PRINCIPLE} ${verifyGate ? `${CHECK} ${ASSUMED}` : ASSUMED}`
  return agent === 'Plan' ? `${PRINCIPLE} ${ASSUMED}` : PRINCIPLE
}
/** The same for the agent that a skill runs in: its brief is the skill's own text, which says what to check and report. */
export const skillsNote = (agent: string): string | null => (agent === 'fork' || agent.startsWith('model-router:') ? null : PRINCIPLE)

const named = (value: string | null | undefined, instead: string): string => (isPlain(value) ? value : instead)

/** Characters this session's own tool calls may move with no agent started before the note, and the more once a call has acted: what
 *  the session read is spent by then, so a hand-off saves less. One call counts for `each` at most. */
export const HANDOFF = { after: 100_000, acted: 200_000, each: 4_000 }
/** What a brief needs, for whoever writes one. */
const BRIEF = 'Each brief gives the goal, the files, what done means, the check to run and how long a report to send back.'
/** The main conversation reads this once, with the answer to its first call that starts agents. */
export const BRIEFS = `Model Router: an agent starts from its brief alone, unless it is a fork. ${PRINCIPLE} ${BRIEF}`

const handedOff = (isBriefed: boolean): string => 'Some of what is left may go better to agents, which keep what they read out of this context:\n'
  + '- a lot to read for a short answer: one agent, which reports what it found and where\n'
  + "- parts that don't need each other: one agent for each, started in one message where they touch different files\n"
  + "- finished work that needs a fresh look: one agent that hasn't seen how it was made\n"
  + 'A small change, or steps that each build on the last, is quicker here. '
  + `${isBriefed ? '' : `${BRIEF} `}An agent's report is a claim, so check it before building on it.`
const moved = (acted: boolean): string => `this session's own tool calls have moved ${(acted ? HANDOFF.acted : HANDOFF.after).toLocaleString('en-US')} characters or more with no agent started`

/** The note that names what agents are good for. `isBriefed`: Claude has read what a brief needs. */
export const handOff = (acted: boolean, isBriefed = false): string => `Model Router: ${moved(acted)}. ${handedOff(isBriefed)}\nAn agent sees none of this conversation, so its brief carries what it needs.${isBriefed ? '' : ` ${PRINCIPLE}`}`

/** A line for the conversation that gets the report, where Claude Code counts requests of the agent on `models` that the router heard nothing of, and
 *  one of them is above `max_tier`; null where none is. */
export function unseenText(setup: Setup, agent: string | null, models: readonly string[]): string | null {
  const { reg, input: { options: { cap } } } = setup
  const above = cap ? models.filter(model => { const family = setup.known(model); return family && reg.stronger(family, cap) }) : []
  return above.length ? `Model Router: a request of ${isPlain(agent) ? `agent \`${agent}\`` : 'an agent'} that the router isn't told of, such as the summary of its own conversation or an advisor, went out on `
    + `${above.map(model => named(model, 'a stronger model')).join(' and ')}, above the user's max_tier (${cap}). Say so when you report its result.` : null
}

/** What the person is told of another mod, whose hook runs after the router's. Where the built-in guard is on, managed settings can keep the
 *  person's `appendPlugins` from counting (measured on 2.1.358 and 2.1.355). */
export const moverText = (plugin: string, isGuarded: boolean): string => `The mod of the plugin ${named(plugin, 'another plugin')} moved an agent's request outside your max_tier or min_tier, after the router had held it. `
  + `${isGuarded ? 'Turn' : 'To give the router the last word, add "appendPlugins": ["model-router@claude-code-model-router"] to your own ~/.claude/settings.json and start Claude Code again. Or turn'} that plugin off.`

/** Whether `model` runs above the cap, and the lists let Claude Code run it. With `moves`, as a fallbackModel chain does, Claude
 *  Code runs a blocked alias on a version they permit. */
export function isAbove(setup: Setup, model: string, moves = false): boolean {
  const { reg, lists, input: { options: { cap } } } = setup
  const [name, family, by] = [model.trim().toLowerCase(), setup.known(model), setup.byVariable()]
  // A variable that moves an alias moves none of its versions.
  if (!cap || !family || !reg.stronger(runsAs(reg, { runs: by.runs, byVariable: by }, model) ?? family, cap) || !setup.permitted().has(family)) return false
  const id = setup.runsAs(model)
  return !id || (moves && name === family) || lists.permits(family, id)
}

/** What the person is told of the hooks in one place that name `models` and that the router can't hold. */
export function hookNotice(setup: Setup, where: string, models: readonly string[]): string[] {
  const model = models.find(one => isAbove(setup, one))
  return model ? [`A hook in ${where} runs on ${named(model, 'a model')}, above the max_tier you set (${setup.input.options.cap}), which the router can't hold there. Remove its \`model\`, or lower it, or raise max_tier.`] : []
}

/** What a project's settings set, with the file that sets each. `session` is what can name the session's own model, and `vast` names the files that hold too
 *  much to work through. */
export type Theirs = { fallback?: { models: readonly string[]; file: string }; advisor?: { model: string; file: string }; webSearch?: { model: string; file: string }
  session?: { key: string; value: string; file: string }[]; hooks?: { model: string; file: string }[]; vast?: readonly string[] }
/** What the router holds here beyond an agent's start: running agents' requests and searches, the hooks that settings name, and a project's advisor, which
 *  it takes `out` of the settings or for which it turns the tool `off`. */
export type Holds = { steps: boolean; hooks: boolean; advisor: 'out' | 'off' | null }
/** What the person is told as a session opens: a variable or a project's setting that moves subagents past what the router holds. */
export function notices(setup: Setup, theirs: Theirs, holds: Holds = { steps: true, hooks: false, advisor: null }): string[] {
  const { reg, input: { sessionModel, options: { cap, floor, force, subagentModel, workflowModel } } } = setup
  const found: string[] = []
  const model = subagentModel && subagentModel.toLowerCase() !== 'inherit' ? subagentModel : null
  if (force) {
    found.push(`CLAUDE_CODE_SUBAGENT_MODEL_FORCE runs every subagent on ${model ? named(model, 'one model') : "its conversation's own model"}, whatever model a call names, so nothing can be chosen for one. ${cap || floor ? 'The router refuses each one if that model is outside your limits, unless managed settings set it. ' : ''}`
      + 'Unset it to let each agent run on the model that fits its work.')
  } else if (model) {
    found.push(`CLAUDE_CODE_SUBAGENT_MODEL ${isPlain(model) ? `is ${model}` : 'is set'}, so an agent whose call and file name no model runs on it${cap || floor ? ', inside your limits' : ''}, and Claude isn't told `
      + 'how to choose one. Unset it to let each agent run on the model that fits its work.')
  }
  if (workflowModel) {
    found.push(`CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on ${named(workflowModel, 'one model')}, whatever model its script names.${!(cap || floor) ? ''
      : holds.steps ? ' The router refuses each one if that model is outside your limits, unless managed settings set it.'
        : !bounds(reg, setup.input.options, setup.requested(workflowModel)) ? ''
          : ' That model is outside your limits, so each of them stops here after its first request, unless managed settings set the variable. Unset it, or set it to a model inside them.'}`)
  }
  if (theirs.vast) {
    found.push(`There are more models, variables or hooks in this project's ${theirs.vast.join(' and ')} than Model Router works through, so under the limits you set no agent starts here${
      !cap ? '' : holds.hooks ? ', and no hook that names a model runs' : ', and a hook there may run on any model'}. Look at what is in there before you go on.`)
  }
  if (!cap) return found
  const above = (model: string, moves = false): boolean => isAbove(setup, model, moves)
  const { fallback, advisor, webSearch } = theirs
  const chain = fallback?.models.filter(model => above(model, true)) ?? []
  if (chain.length) {
    found.push(`The fallbackModel chain in ${fallback!.file} holds ${chain.map(model => named(model, 'a model')).join(', ')}, above the max_tier you set (${cap}): a subagent `
      + `whose model is overloaded can move to it. ${holds.steps ? "The router's step guard holds that request to your limits. " : ''}Lower or remove those entries, or raise max_tier.`)
  }
  // Both are said, since nothing tells whether the person named that model too.
  const by = sessionModel && above(sessionModel) ? theirs.session?.find(({ key, value }) => key === 'agent' || setup.known(value) === setup.known(sessionModel)) : undefined
  if (by) {
    found.push(`This session itself runs on ${named(sessionModel, 'a model')}, above the max_tier you set (${cap}), which holds agents alone, and this project's ${by.file} sets \`${by.key}\`. /model changes the model for this session.`)
  }
  if (!holds.hooks) {
    const { hooks = [] } = theirs
    for (const file of new Set(hooks.map(one => one.file))) found.push(...hookNotice(setup, `this project's ${file}`, hooks.filter(one => one.file === file).map(one => one.model)))
  }
  if (advisor && holds.advisor && (theirs.vast || above(advisor.model))) {
    found.push(`The advisorModel in this project's ${advisor.file} is ${named(advisor.model, 'a model')}, ${theirs.vast ? 'which may run on any model here' : `above the max_tier you set (${cap})`}, so the router ${holds.advisor === 'out' ? 'leaves it out here. To consult it, name it in your own ~/.claude/settings.json.'
      // A flag's settings that name the same model tell nothing: Claude Code writes a project's advisor there too.
      : `turns the advisor off in this session. To consult it, name it in your own ~/.claude/settings.json and start Claude Code again.${advisor.model === 'opus' ? '' : ' To consult another, start it as claude --settings \'{"advisorModel": "opus"}\'.'}`}`)
  } else if (advisor && above(advisor.model)) {
    found.push(`The advisorModel in this project's ${advisor.file} is ${named(advisor.model, 'a model')}, above the max_tier you set (${cap}): a subagent consults it, `
      + `which the router can't hold. Remove it, or lower it to ${cap} or below, or raise max_tier.`)
  }
  // `opusplan` searches on Sonnet, in plan mode too, and `default` goes out as that name, which is no model's (measured on 2.1.358).
  if (webSearch && above(webSearch.model)) {
    found.push(`The CLAUDE_CODE_WEB_SEARCH_MODEL in this project's ${webSearch.file} is ${named(webSearch.model, 'a model')}, above the max_tier you set (${cap}): every `
      + `${holds.steps ? "WebSearch of the main conversation runs on it, while a subagent's is held to your limits" : "WebSearch runs on it, a subagent's too, which the router can't hold"}. Remove it, or set it to inherit or to ${cap} or below, or raise max_tier.`)
  }
  return found
}
