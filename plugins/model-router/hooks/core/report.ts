// What a person or Claude reads about the routing: how it stands, the policy and models tables, and a dry run of one call.
import { commonOf, routeCall } from './call'
import type { Call } from './call'
import { blind, SESSION, surelyDecided } from './claude'
import { PROJECT_FILE, USER_FILE } from './config'
import type { Config, Dropped } from './config'
import { guideOf } from './guide'
import { bare, claudeForm, isId } from './ids'
import { capped, isEffort, LEVELS } from './levels'
import type { Level } from './levels'
import { FORCE, VARIABLE, WORKFLOW, WRITTEN } from './limits'
import { whyOut } from './records'
import type { Marks } from './records'
import { isPinned, setupsText, titled } from './session'
import type { Running } from './session'
import { crossedText, Setup } from './setup'
import type { Options } from './setup'
import { endOf } from './spared'
import type { End } from './spared'
import { listed, plain, toPerson } from './text'
import type { Decision } from './types'

/** What this session's calls came to. */
export type Tally = { calls: number; changed: number; redos: number }

const NO_LIMITS = "Your limits don't hold until it is on again."
/** The same after what says that the routing is off, '' where it is on or the person set no limit. */
const unheld = ({ mode, cap, floor }: Options): string => (mode !== 'auto' && (cap || floor) ? ` ${NO_LIMITS}` : '')
const many = (count: number, what: string): string => `${count} ${what}${count === 1 ? '' : 's'}`

/** The model CLAUDE_CODE_SUBAGENT_MODEL names, or null where it leaves each agent on its conversation's own. */
export const variableModel = ({ subagentModel }: Options): string | null => (subagentModel && subagentModel.toLowerCase() !== 'inherit' ? plain(subagentModel) : null)
const CONVERSATIONS = "its conversation's own model"

/** What the router knows of any call beside its agent and what it names. */
export type About = Omit<Call, 'agent' | 'toolInput' | 'definition' | 'kind' | 'last'>
/** How a call goes here that names no model, for an agent with no file of its own, but for what `more` says of it. */
export const tried = (setup: Setup, about: About, more: Partial<Call> = {}): ReturnType<typeof routeCall> =>
  routeCall(setup, { ...about, agent: '', toolInput: {}, definition: { source: 'builtin' }, kind: 'subagent', last: null, ...more })
/** Whether no agent can start here: none for a call that names a model, an ID of the lists or none, nor one that a rule is for or whose file says
 *  `inherit`. A fork, which can still run on its conversation's model, is left out. */
export function startsNone(setup: Setup, about: About): boolean {
  const { reg, lists } = setup
  if (tried(setup, about).decision.action !== 'deny') return false
  const others: Partial<Call>[] = [...[...reg.byStrength(), ...lists.allow ?? []].map(model => ({ toolInput: { model } })),
    ...[...reg.data.rules.keys()].map(agent => ({ agent, definition: { source: 'user' } })), { definition: { source: 'user', inherits: true } }]
  return others.every(more => tried(setup, about, more).decision.action === 'deny')
}
/** Why no call goes out, in words for the person, or null where one does. What a refusal says of the one agent it is for is left out. */
const refusalOf = ({ action, reason }: Decision): string | null => (action === 'deny' ? toPerson(reason).replace(/(?:, so|,? and) this agent can't start(?=[. ])/, '') : null)
/** What an agent runs on that only the variables name a model for (`ends`, where it is known), and whether that is the one they name; or why it can't start. */
export function byVariable(setup: Setup, about: About): { runs: string | null; ends: string | null; isNamed: boolean; refusal: string | null } {
  const { reg, input: { options } } = setup
  const { decision, ends } = tried(setup, about)
  const set = variableModel(options)
  const isNamed = !set || !ends || (reg.family(set) === ends && bare(set) !== 'opusplan')
  return { runs: isNamed ? set : ends, ends, isNamed, refusal: refusalOf(decision) }
}

/** What a workflow's agents run on where CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL is set, once routing is on, or why none can start; null where it isn't set. */
export function stagesText(setup: Setup, about: About): string | null {
  const { reg, input } = setup
  const { options } = input
  if (options.workflowModel === null) return null
  const { decision, ends: ran } = tried(new Setup({ ...input, options: { ...options, mode: 'auto' } }), about, { kind: 'workflow' })
  const refusal = refusalOf(decision)
  if (refusal) return `No workflow agent can start: ${refusal}`
  const [set, isStage] = [plain(options.workflowModel), decision.because?.kind === 'stage']
  const always = 'whatever model its script names. `/model-router usage` shows the model each one ran on.'
  if (decision.because?.kind === 'settings' && !options.force) return `${WORKFLOW} names ${set}, but ${decision.reason}. \`/model-router usage\` shows the model each agent ran on.`
  if (isStage && (!ran || ran === reg.family(setup.settings().workflowModel))) return `${WORKFLOW} pins every workflow agent to ${set}, ${always}`
  const why = options.force ? `${FORCE} is set` : isStage ? 'a setting runs that name on another model' : 'availableModels or deniedModels closes that'
  return `${WORKFLOW} names ${set}, but ${why}, so every workflow agent runs on ${ran ?? (options.force && variableModel(options) || "the session's model")}, ${always}`
}

/** Who picks the models, within which limits. */
function picksText(setup: Setup, about: About): string {
  const { options } = setup.input
  const { cap, floor, force } = options
  const set = variableModel(options)
  const { runs, isNamed, refusal } = byVariable(setup, about)
  if (refusal && (force || startsNone(setup, about))) return `No agent can start: ${refusal}`
  if (refusal && set) return `An agent that no model is named for can't start: ${refusal}`
  if (force) return `Every agent runs on ${runs ? `**${runs}**` : CONVERSATIONS}, since ${FORCE} is set.`
  const isShort = !!floor && setup.isShort()
  const limits = [cap && `no higher than **${cap}**`, floor && !isShort && `no lower than **${floor}**`].filter(part => !!part).join(' and ')
  const picks = !set ? "Claude picks the model that fits each agent's work"
    : `An agent that no model is named for runs on **${runs}**, ${isNamed ? `by ${VARIABLE}` : `where ${VARIABLE} names \`${set}\``}`
  return `${picks}${limits ? `, ${limits}` : ''}.${isShort ? ` No model that a call can name is sure to run at **${floor}** or above, your \`min_tier\`, so the strongest one under it runs.` : ''}`
}

/** Where the person can set this plugin's options: in the session's own /config, in the desktop app's settings, in VS Code's list of plugins, or only in a terminal. */
export type Place = 'config' | 'settings' | 'plugins' | 'terminal'
/** How the person sets an option for good, by its name and value, since a row's title says neither. */
export const toSet = (option: string, place: Place): string => ({
  config: `set ${option} in /config`,
  settings: `open Plugins in the app's settings, choose Model Router, and set ${option} under its own Settings`,
  plugins: `open /plugins, choose Configure options in model-router's row (a gear icon, or under ⋯), and set ${option} there`,
  terminal: `run \`claude\` in a terminal and set ${option} in /config there`,
})[place]
/** The same for the routing itself. */
export const toSwitch = (to: 'on' | 'off', place: Place): string => toSet(`\`routing_mode\` to \`${to === 'on' ? 'auto' : 'off'}\``, place)

/** What the person reads in the first session whose model `session_routing: auto` chooses. */
export const autoText = (own: string, place: Place): string => `Model Router chooses the model of this conversation by the work your prompts ask for, up to ${titled(own)}, the session's own. "Use ${own} for this." in a prompt gets a stronger model. Another model that you pick with /model stands. To turn this off, ${toSet('`session_routing` to `off`', place)}.`

/** What the person reads with the first prompt that `prompt_effort` gives more effort than their session has. */
export const raisedText = (effort: string, own: string, place: Place): string => `Model Router gave this prompt \`${effort}\` effort, by the work it asks for. Your session has \`${own}\`. More effort can cost more. To keep your session's effort for each prompt, ${toSet('`prompt_effort` to `off`', place)}.`

/** The options that are gone, each with the value that did something and what to do instead. */
const GONE = {
  session_check: ['ask', "Model Router no longer asks about your session's model and effort at its start: the option `session_check` is gone. `/model-router` says how the session stands, and `/model` and `/effort` change it."],
  delegation: ['on', 'The option `delegation` is gone, so Claude gets no note any more in long work about what agents are good for. Ask for agents in your prompt, or write a line about them into your `CLAUDE.md`.'],
} as const
/** What somebody who had one of them on reads once, by its name. */
export const goneText = (options: Readonly<Record<string, unknown>>): Map<string, string> =>
  new Map(Object.entries(GONE).filter(([name, [value]]) => options[name] === value).map(([name, [, text]]) => [name, text]))

/** The answer to a bare /model-router. `isSeen`: the latest request shows the effort, where else it is an estimate. `routing` says how `session_routing` stands. */
export function statusText(setup: Setup, about: About, { calls, changed, redos }: Tally, running: Running | null, isSeen: boolean, place: Place, routing: string | null = null): string {
  const { options, options: { mode, savedMode } } = setup.input
  const [state, other] = mode === 'auto' ? ['on', 'off'] as const : ['off', 'on'] as const
  const counts = [`${calls ? many(calls, 'agent call') : 'no agent call'} went through the router in this conversation`, changed && `Changed or refused: ${changed}`, redos && `Second tries: ${redos}`].filter(part => !!part).join('. ')
  const session = running && `This session runs on **${running.model}**${running.effort ? ` at ${running.effort} effort` : ''}${isSeen ? '' : ', estimated until the next request'}`
    + `${running.recommended ? '.' : `, below the recommended setups (${setupsText(setup)}).`}\n`
  const forGood = mode === savedMode ? ` To turn it ${other} for good, ${toSwitch(other, place)}.` : ''
  return [
    `**Routing is ${state}**${mode === savedMode ? '' : ' for this conversation'}.${mode === 'auto' ? ` ${[picksText(setup, about), crossedText(options)].filter(part => !!part).join(' ')}` : unheld(options)}`,
    `${session ?? ''}${routing ? `${routing}\n` : ''}So far: ${counts}.`,
    `\`/model-router ${other}\` turns it ${other} until \`/clear\`.${forGood} \`/model-router help\` lists the rest.`,
  ].join('\n\n')
}

/** What a /model-router on or off did, and whether it lasts. */
export function switchedText(options: Options, place: Place): string {
  const { mode, savedMode } = options
  const state = mode === 'auto' ? 'on' : 'off'
  return mode === savedMode ? `Routing is ${state}, as the option \`routing_mode\` says.${unheld(options)}`
    : `Routing is ${state} for this conversation, until \`/clear\`.${unheld(options)} To keep it ${state}, ${toSwitch(state, place)}.`
}

/** What a switch of the routing changes only later, as `what` names it: Claude Code merges its settings again once one changed. */
export function lateText(isOn: boolean, what: readonly string[]): string {
  const named = what.join(' or ')
  return `${named.charAt(0).toUpperCase()}${named.slice(1)} ${isOn ? 'above max_tier is held only once' : 'stays held until'} a settings file changes or Claude Code restarts.`
}

/** The family a call that names `name` runs on here, or the one it counts as where nobody can rank what a setting gives it. */
const runsHere = (setup: Setup, name: string): string => setup.named().runs.get(name) ?? name

/** The strongest usable model by a rank someone vouches for: a repository's own only when nothing else is usable. */
function strongest(setup: Setup): string | null {
  const { reg } = setup
  const usable = setup.usable()
  const own = usable.filter(name => reg.trusted(name))
  return (own.length ? own : usable).reduce<string | null>((best, name) => (best && reg.stronger(runsHere(setup, best), runsHere(setup, name)) ? best : name), null)
}

/** The limits, each with the key of its option. */
const limitsText = ({ cap, floor, floorIgnored }: Options): string => `Strongest model allowed (\`max_tier\`): **${cap ?? 'any'}**.`
  + (floorIgnored ? ` The weakest one allowed (\`min_tier\`), **${floorIgnored}**, is ignored, because it is stronger than that.` : floor ? ` Weakest model allowed (\`min_tier\`): **${floor}**.` : '')

type Held = { effort: string | null; held: string }
/** An effort as it runs on `model`, and what held it. */
function heldFor(setup: Setup, model: string | null, named: string | null): Held {
  const [effort, held] = capped(named, setup.lists.effortCap(model, setup.runsAs(model)), setup.lists.lockedEffort)
  return { effort, held: held.replace('; ', '') }
}

/** The model a rule's level lifts a call to here, and its effort as any cap or lock leaves it, with the reason. */
function atLevel(setup: Setup, level: Level): { model: string | null } & Held {
  const { reg } = setup
  const usable = setup.usable()
  const model = usable.length ? reg.clamp(reg.modelFor(level), usable, commonOf(setup).parent) : null
  return { model: model && (setup.mayMove(model) ? model : runsHere(setup, model)), ...heldFor(setup, model, reg.effort(level)) }
}

/** What the router holds the effort to that nobody chose, after what else it sets one for: nothing where one level is set for every request. */
function takesText(setup: Setup, about: About): string {
  const { reg, lists, input: { isAliasOnly, options: { agentEffort: most, force } } } = setup
  if (!isEffort(most) || lists.lockedEffort || isPinned(setup)) return ''
  if (isAliasOnly && force && !tried(setup, { ...about, sessionEffort: 'max', isUnchosen: true }).decision.isHeld) return ''
  const more = reg.byStrength().filter(name => reg.takesOn(name, most) !== most).map(name => `, or ${reg.takesOn(name, most)} on ${name}`)
  // The settings hooks can hold only what the main conversation starts, at an effort they know.
  const what = isAliasOnly ? 'an agent that the main conversation starts on its own model' : 'an agent'
  return `, and where nobody chose one, ${what} runs at ${most} at most${more.join('')}, as agent_effort says`
}

/** How an agent comes by its model and effort here, and which of the person's variables decides over that. */
function orderText(setup: Setup, about: About): string[] {
  const { reg, input: { options } } = setup
  const { mode, force, effortLevel } = options
  const { unnamed } = reg.data
  const small = unnamed && reg.select(unnamed.needs)
  const isVariables = isPinned(setup) && !setup.lists.lockedEffort // the managed level comes before the variable
  const { runs, refusal } = byVariable(setup, about)
  const efforts = `The router sets an effort only on a redo and by model-router.json${takesText(setup, about)}.`
  return [
    force ? `${FORCE} is set, ${refusal ? `and no agent can start: ${refusal}` : `so every agent runs on ${runs ?? CONVERSATIONS}, whatever a call, a file or a rule names.${mode === 'auto' ? ` ${efforts}` : ''}`}`
      : mode !== 'auto' ? "An agent runs on the model its call names, else on its file's, else on CLAUDE_CODE_SUBAGENT_MODEL, else on its conversation's own."
      : "An agent runs on the model its call names, inside the limits. A rule in your model-router.json comes before that name, and so does a stronger model in the agent's own file, unless your own words "
      + "asked for the model. With no model on the call it runs on its file's, else on CLAUDE_CODE_SUBAGENT_MODEL, else "
      + `${small ? `on ${small}${unnamed.effort ? ` at ${unnamed.effort} effort` : ''}, which your model-router.json gives where the conversation's own is stronger, else ` : ''}on its conversation's own. `
      + efforts,
    ...(isVariables ? [`CLAUDE_CODE_EFFORT_LEVEL is ${plain(effortLevel!)}, and it stands over every effort that a call, a file, a rule or a redo names.`] : []),
  ]
}

const AS_IS = 'left to Claude Code'
const OPEN = 'not known yet' // whether the user's rule counts for the agent
/** The effort the agent's own file names, which it runs at on `model` where nothing sets another. */
const inFile = (setup: Setup, { definition }: Call, model: string | null): Held | null => {
  const effort = definition?.effort?.toLowerCase()
  return isEffort(effort) && !isPinned(setup) ? heldFor(setup, model, effort) : null
}

/** Where a call ends as far as that is known while nothing tells the session's model, as before its first answer: where it ends the same on each,
 *  or on the session's own whichever that is. */
function knownEnd(setup: Setup, call: Call, end: End): End {
  const { reg, input } = setup
  if (input.parent || input.sessionModel) return end
  const ends = reg.names.map(model => new Setup({ ...input, parent: model, sessionModel: model })).map(one => endOf(one, call, routeCall(one, call)))
  const [first] = ends as [End]
  const [isOne, isOwn] = [ends.every(({ model }) => model === first.model), ends.every(({ model }, n) => model === reg.names[n])]
  const isLevel = ends.every(({ effort, isLeast }) => effort === first.effort && isLeast === first.isLeast)
  return { ...(ends.every(({ action }) => action === 'deny') ? first : end), model: isOne ? first.model : null, isOpen: !isOne && !isOwn,
    effort: isLevel ? first.effort : null, isLeast: isLevel && first.isLeast, isEffortOpen: !isLevel }
}

/** The routing as it stands here, for the route skill. */
export function policyText(setup: Setup, about: About, agents: readonly Call[]): string {
  const { reg, input: { options } } = setup
  const [usable, off] = [setup.usable(), reg.byStrength().filter(name => !setup.usable().includes(name))]
  const guide = guideOf(setup)
  const isOn = options.mode === 'auto'
  return [
    isOn ? `Routing: **auto**. ${limitsText(options)} Models in use: ${listed(usable) || 'none'}${off.length ? ` (not in use: ${listed(off)})` : ''}.`
      : 'Routing: **off**. Every call is left as it is, and no limit or rule of Model Router holds until it is on again.',
    '',
    orderText(setup, about).join('\n\n'),
    '', '| A call that names no model, to | Runs on | Effort |', '| :- | :- | :- |',
    ...agents.map(call => {
      const routed = routeCall(setup, call)
      const { action, model, effort, isStopped, isOpen, isEffortOpen, isLeast } = knownEnd(setup, call, endOf(setup, call, routed))
      const own = effort ? null : inFile(setup, call, model)
      const unknown = surelyDecided(reg, routed.facts, setup.settings(), call.toolInput.model)?.ran === SESSION ? "its conversation's model" : AS_IS
      if (action === 'deny') return `| ${plain(call.agent)} | refused | - |`
      return `| ${plain(call.agent)} | ${isStopped ? 'stopped at its first request' : model ?? (isOpen ? OPEN : unknown)} | ${effort && isLeast ? `${effort} at least` : effort ?? own?.effort ?? (isEffortOpen || (isOpen && !model) ? OPEN : AS_IS)}${own?.held ? ` (${own.held})` : ''} |`
    }),
    ...(isOn && !options.force ? ['', "| A rule's level | Lifts a call to | At least at |", '| :- | :- | :- |', ...LEVELS.map(level => {
      const { model, effort, held } = atLevel(setup, level)
      return `| ${level} | ${model ?? 'nothing here'} | ${effort ?? AS_IS}${held ? ` (${held})` : ''} |`
    })] : []),
    ...(guide ? ['', 'What Claude reads as it chooses a model:', '', guide.replace(/^## .*\n\n/, '')] : []),
  ].join('\n')
}

/** What one call would run on here, and why, in the `model-router.explain/1` shape. */
export function explainData(setup: Setup, call: Call, end = endOf(setup, call, routeCall(setup, call))) {
  const { level, action, model, effort } = end
  const { cap, floor } = setup.input.options
  // The model it would run on anyway, written down for the record alone: no limit holds it there, and its file was read.
  const isSame = action && !end.isChanged && !cap && !floor && !blind(call.definition)
  const reason = isSame ? end.reason.replace(WRITTEN, '') : end.reason
  return {
    schema: 'model-router.explain/1', agent: plain(call.agent), level, action: isSame ? 'keep' : action, model, effort,
    reason: `${(reason ?? '').replace(/(?<!\.)\.+$/, '')}.`, models_in_use: setup.usable(),
  }
}

const AT_ITS_OWN = 'at the effort Claude Code sets'
/** The effort a call runs at that the router gives none, in words, and what holds the one that the call or else the agent's file names. */
function effortText(setup: Setup, call: Call, model: string | null): string {
  const { effort: named } = call.toolInput
  if (!isEffort(named)) {
    const own = inFile(setup, call, model)
    return own ? `at **${own.effort}** effort, ${own.held ? `with its file's ${own.held}` : 'as its file says'}` : AT_ITS_OWN
  }
  if (isPinned(setup)) return AT_ITS_OWN
  const { effort, held } = heldFor(setup, model, named)
  return held ? `at **${effort}** effort, with the call's ${held}` : 'at the effort the call names'
}

export function explainText(setup: Setup, call: Call): string {
  const end = endOf(setup, call, routeCall(setup, call))
  const { agent, action, model, effort, reason, models_in_use: usable } = explainData(setup, call, end)
  const { mode, cap, floor } = setup.input.options
  const isMoved = [...setup.permitted()].some(name => setup.named().runs.has(name) && !setup.reg.stronger(name, cap))
  const none = `none${isMoved ? ' is sure to run inside the limits' : ': availableModels and deniedModels leave no model open'}`
  const does = end.isChanged ? ' The router changes the call.' : end.isChanged === null || WRITTEN.test(reason) ? '' : ' The router leaves the call as it is.'
  return [
    action === 'deny' ? `The router refuses this call of \`${agent}\`, so the agent doesn't start.`
      : end.isStopped ? `\`${agent}\` starts and is stopped before its first request.${does}`
      : end.isOpen && !model ? `Nothing here tells yet what \`${agent}\` runs on${end.isEffortOpen ? ', nor at what effort' : ''}.`
      : `\`${agent}\` runs on ${model ? `**${model}**` : 'a model nothing here can tell'}, ${effort ? `at **${effort}** effort${end.isLeast ? ' at least' : ''}` : end.isEffortOpen ? 'at an effort nothing here can tell' : effortText(setup, call, model)}.${does}`,
    `Why: ${toPerson(reason)}`,
    ...(mode === 'auto' ? [`Models in use: ${usable.join(', ') || none}.`] : cap || floor ? [NO_LIMITS] : []),
  ].join('\n')
}

/** Each model there is a state of, the weakest first, those that aren't used in their place among the others. */
export const modelsOf = ({ reg: { data } }: Setup): string[] => [...data.models.values(), ...(data.idle?.values() ?? [])]
  .sort((a, b) => a.strength - b.strength || (a.name < b.name ? -1 : 1)).map(({ name }) => name)

type State = readonly [status: string, detail: string]
/** What a model does here: in use or not, and why. */
export function stateOf(setup: Setup, marks: Marks, name: string, now: number): State {
  const { reg, input: { options: { cap, floor } } } = setup
  if (reg.data.idle?.has(name)) return cap ? ['project_model_under_cap', 'added by this project, so not used while a limit is set'] : ['project_model_under_floor', 'added by this project, so not used while a minimum is set']
  const why = name === setup.own() ? null : whyOut(marks, name, now) // the session runs on it right now
  const ran = runsHere(setup, name)
  const moved = ran === name ? '' : 'set to another model here, which counts as '
  if (cap && reg.stronger(ran, cap)) return ['above_cap', `${moved}above your limit`]
  if (floor && reg.stronger(floor, ran) && !setup.usable().includes(name)) return ['below_floor', `${moved}below your minimum`]
  if (!setup.permitted().has(name)) return ['not_permitted', 'not permitted by the availableModels or deniedModels setting']
  if (why) return ['routed_around', `resting until it is tried again: ${why}`]
  if (marks[name]?.ranAs) return ['working', 'open, and has run']
  return ['not_used', setup.isReached(name) ? 'open, no finished run on record' : 'open, but availableModels or deniedModels may close the version it runs here']
}

/** The models in the agents' rules that nothing on this machine knows, so that each is likely misspelt: no name or ID of Claude's, and in none of the settings and
 *  variables that list models or point at one. A model of a gateway's own can be right all the same. */
function unsureOf(setup: Setup): string[] {
  const { layers, declared, ownNames, sessionModel } = setup.input
  const { aliases, rules } = setup.reg.data
  const known = new Set([...aliases.keys(), ...declared.keys(), ...ownNames, sessionModel,
    ...Object.values(layers).flatMap(({ allow = [], deny = [], fallback = [], ids, given, models }) => [...allow, ...deny, ...fallback, ...ids.keys(), ...ids.values(), ...given.keys(), ...given.values(), ...models.keys()])].map(bare))
  return [...rules].flatMap(([agent, { model, suggested }]) => {
    const [name, file] = model ? [model, USER_FILE] : [suggested, PROJECT_FILE]
    const own = name && !known.has(bare(name)) && !setup.reg.has(bare(name)) && !isId(claudeForm(bare(name))) ? setup.reg.family(name) : null
    return own ? [`${file}: agents.${agent}.model is \`${plain(name)}\`, which counts as ${own}`] : []
  })
}

export const HELD_DAYS = 7 // how far back a project's asks that weren't followed are listed
/** The `model-router.models/4` shape. `asks`: what projects' files asked for in those days and didn't get, by agent. `newer`: the override
 *  files a newer Model Router wrote. `optionProblems`: what `optionsWrong` found. `unread`: why the record of earlier runs can't be read, so that
 *  `marks` and `asks` tell of none, or null. `more`: how many agents `asks` leaves out. */
export function modelsData(setup: Setup, { problems, held }: Config, marks: Marks, now: number, asks: Readonly<Record<string, string>>, newer: readonly string[],
  optionProblems: readonly string[] = [], unread: string | null = null, more = 0) {
  const { options } = setup.input
  const past = Object.entries(asks).sort(([a], [b]) => (a < b ? -1 : 1)).map(([name, reason]) => ({ kind: 'rule' as const, name, reason, within_days: HELD_DAYS }))
  return {
    schema: 'model-router.models/4', cap: options.cap, floor: options.floor, floor_ignored: options.floorIgnored, strongest_in_use: strongest(setup),
    models: modelsOf(setup).map(name => {
      const [status, detail] = stateOf(setup, marks, name, now)
      return { model: name, last_ran_as: marks[name]?.ranAs ?? null, status, detail: unread !== null && status === 'not_used' ? 'open' : detail }
    }),
    workflow_model: options.workflowModel === null ? null : plain(options.workflowModel),
    config_problems: problems, option_problems: optionProblems, likely_mistakes: unsureOf(setup), held_back: [...held, ...past] as (Dropped & { within_days?: number })[], ...(more ? { held_back_more: more } : {}), newer_config: newer,
    ...(unread === null ? {} : { error: unread }),
  }
}

/** `stages`: what `stagesText` says. */
export function modelsText(options: Options, data: ReturnType<typeof modelsData>, stages: string | null = null): string {
  const lines = [...(options.mode === 'auto' ? [] : ['Routing is off, so every call is left as it is. This is what holds once it is on again:', '']),
    `${limitsText(options)} Strongest one in use: **${data.strongest_in_use ?? 'none'}**.`,
    '', '| Model | Last ran as | Status |', '| :- | :- | :- |', ...data.models.map(m => `| ${m.model} | ${m.last_ran_as ?? '-'} | ${m.detail} |`)]
  const resting = data.models.filter(m => m.status === 'routed_around').map(m => titled(m.model))
  if (resting.length) {
    lines.push('', "A call for a resting model goes to the next stronger one in use, up to the session's own, or else to the strongest one below. The model is tried again after a day. "
      + `To try it now, press the button "retry ${resting.join(', ')}" in the pane, or type \`/model-router models reset\`.`)
  }
  if (data.config_problems.length) lines.push('', `Mistakes in a model-router.json file, left out until they are corrected: ${data.config_problems.join('; ')}.`)
  if (data.likely_mistakes.length) {
    lines.push('', "Likely a typing mistake in a rule, which still holds: a model that is no name or ID of Claude's, and that none of your settings names. If your provider has a model of that name, leave it as it is.", ...data.likely_mistakes.map(one => `- ${one}`))
  }
  if (data.option_problems.length) lines.push('', `Mistakes in Model Router's options: ${data.option_problems.join('; ')}.`)
  const [past, held] = [data.held_back.filter(one => one.within_days), data.held_back.filter(one => !one.within_days)]
  if (held.length) {
    lines.push('', "A project's files asked for these and Model Router did not apply them (a project's file can raise, never lower, and with no max_tier set no higher than the session's model):",
      ...held.map(h => `- ${h.kind} ${h.name}: ${h.reason}`))
  }
  if (past.length) {
    lines.push('', `In the last ${HELD_DAYS} days projects you worked in, this one or another, asked for these, and the limits as they stood then held them back:`,
      ...past.map(h => `- ${h.name}: ${h.reason}`), ...(data.held_back_more ? [`- and ${data.held_back_more} more`] : []))
  }
  if (stages) lines.push('', stages)
  if (data.newer_config.length) {
    lines.push('', `Written for a newer Model Router, so only the settings this release understands apply: ${data.newer_config.join(', ')}. Update the plugin to use the rest.`)
  }
  if (data.error !== undefined) lines.push('', `The record of earlier runs can't be read, so neither a resting model nor what projects asked for in vain shows here: ${data.error}`)
  return lines.join('\n')
}
