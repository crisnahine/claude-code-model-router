// What a person or Claude reads about the routing: the status line, the policy and models tables, and a dry run of one call.
import { routeCall } from './call'
import type { Call } from './call'
import type { Config, Held } from './config'
import { capped, LEVELS } from './levels'
import type { Level } from './levels'
import { whyOut } from './records'
import type { Marks } from './records'
import type { Registry } from './registry'
import type { Running } from './session'
import type { Options, Setup } from './setup'
import { listed, plain } from './text'

/** What this session's calls came to. */
export type Tally = { calls: number; changed: number; redos: number }

const many = (count: number, what: string): string => `${count} ${what}${count === 1 ? '' : 's'}`

/** Under 100 characters, since Claude Code puts the plugin's name before it. Every call counts, changed or not: agents that ran
 *  beside a zero read as a plugin that slept. */
export function statusLine({ mode, cap, floor }: Options, isSwitched: boolean, { calls, changed, redos }: Tally): string {
  const state = `${mode}${isSwitched ? ' (this session)' : ''}`
  if (mode === 'off') return state
  return [state, cap && `cap ${cap}`, floor && `floor ${floor}`, many(calls, 'call'), changed && `${changed} changed`, redos && many(redos, 'redo')]
    .filter(part => !!part).join(' · ')
}

/** The answer to a bare /model-router. `isSeen`: a request showed what the session runs on, where before it is an estimate. */
export function statusText(line: string, { mode }: Options, running: Running | null, isSeen: boolean): string {
  const other = mode === 'auto' ? 'off' : 'on'
  const session = running && `session: ${running.model}${running.effort ? ` at ${running.effort}` : ''}`
    + `${running.recommended ? '' : ' (below the recommended setups)'}${isSeen ? '' : ', estimated before the first request'}`
  return [line, session, `Switch it ${other} for this session with /model-router ${other}, or for good with Routing mode in /config.`]
    .filter(part => !!part).join('\n')
}

/** What a /model-router on or off did, and whether it lasts. */
export function switchedText({ mode, savedMode }: Options): string {
  const state = mode === 'auto' ? 'on' : 'off'
  return mode === savedMode ? `Routing is ${state}, as Routing mode in /config sets it.`
    : `Routing is ${state} for this session. To keep it ${state}, set Routing mode in /config.`
}

/** The strongest usable model by a rank someone vouches for: a repository's own only when nothing else is usable. */
function strongest(reg: Registry, usable: readonly string[]): string | null {
  const own = usable.filter(name => reg.trusted(name))
  return (own.length ? own : usable).at(-1) ?? null
}

const floorText = ({ cap, floor, floorIgnored }: Options): string =>
  (floorIgnored ? ` Floor **${floorIgnored}** is ignored, because the cap (${cap}) is weaker.` : floor ? ` Floor: **${floor}**.` : '')

/** Where the user's own `unnamed` setting runs a call that names nothing. */
function unnamedText(setup: Setup): string {
  const { reg } = setup
  const { unnamed } = reg.data
  if (!unnamed) return ''
  const model = reg.select(unnamed.needs)
  if (!model || !setup.usable().includes(model)) {
    return ` Your \`unnamed\` setting names ${model}, which isn't usable here, so a subagent call that names neither model nor effort runs at standard.`
  }
  return ` Your \`unnamed\` setting runs a subagent call at standard that names no effort either on ${model} at ${unnamed.effort} in a session on a model stronger than ${model}.`
}

/** The model a level runs on here, and its effort as any cap or lock leaves it, with the reason. */
export function atLevel(setup: Setup, level: Level): { model: string | null; effort: string | null; held: string } {
  const { reg, lists } = setup
  const [own, usable] = [reg.modelFor(level), setup.usable()]
  const model = own && usable.length ? reg.pastLag(reg.clamp(own, usable), usable, setup.lagging()) : null
  const cap = lists.effortCap(model, setup.runsAs(model, { spawned: true }))
  const [effort, held] = capped(reg.effortOn(level, model), cap, lists.lockedEffort)
  return { model, effort, held: held.replace('; ', '') }
}

/** The routing as it stands here, for the route skill. */
export function policyText(setup: Setup, agents: readonly Call[]): string {
  const { reg, input: { options } } = setup
  const [usable, off] = [setup.usable(), reg.byStrength().filter(name => !setup.usable().includes(name))]
  const rows = LEVELS.map(level => {
    const { model, effort, held } = atLevel(setup, level)
    return `| ${level} | ${model ?? 'left as it is'} | ${effort ?? 'as the agent or session sets it'}${held ? ` (${held})` : ''} |`
  })
  return [
    `Routing: **${options.mode}**. Cap: **${options.cap ?? 'none'}**.${floorText(options)} Models in use: ${listed(usable) || 'none'}${off.length ? ` (not in use: ${listed(off)})` : ''}. Delegation: **${options.delegation}**.`,
    '',
    'A model named on a call, by a rule or by the agent stands for the lowest level it runs, and runs at that level\'s effort when nobody chose one. A call that names none '
    + 'runs on its agent\'s own model (the parent\'s, for `inherit`), else on CLAUDE_CODE_SUBAGENT_MODEL when it is set, else at the level its tools put it: lookup for an '
    + 'agent that can\'t edit, write or run commands and for the built-in Explore and Plan, standard for any other, raised to a rule\'s level.' + unnamedText(setup),
    '', '| Level | Model | Effort |', '| :- | :- | :- |', ...rows,
    '', '| A call that names no model, to | Runs on | Effort |', '| :- | :- | :- |',
    ...agents.map(call => {
      const { decision } = routeCall(setup, call)
      return `| ${plain(call.agent)} | ${decision.action === 'deny' ? 'refused' : decision.model ?? decision.was ?? "the session's model"} | ${decision.effort ?? "as the agent or session sets it"} |`
    }),
  ].join('\n')
}

/** What one call would run on here, and why, in the `model-router.explain/1` shape. */
export function explainData(setup: Setup, call: Call) {
  const { decision: { level, action, model, was, effort, reason } } = routeCall(setup, call)
  return {
    schema: 'model-router.explain/1', agent: plain(call.agent), level, action, model: action === 'deny' ? null : model || was, effort,
    reason: `${(reason ?? '').replace(/\.+$/, '')}.`, models_in_use: setup.usable(),
  }
}

export function explainText(setup: Setup, call: Call): string {
  const { level, action, model, effort, reason, models_in_use: usable } = explainData(setup, call)
  return [
    level ? `Level: **${level}**.` : "Level: none, the model it runs on isn't known.",
    action === 'deny' ? "Model: none, the router refuses the call, so it doesn't start."
      : `Model: **${model || 'left as it is'}**, effort: ${effort ?? 'unchanged'} (the call is ${action === 'rewrite' ? 'changed' : 'left as it is'}).`,
    `Why: ${reason}`,
    `Models in use: ${usable.join(', ') || 'none: availableModels and deniedModels leave no registry model open'}.`,
  ].join('\n')
}

type State = readonly [status: string, detail: string]
function stateOf(setup: Setup, marks: Marks, name: string, now: number): State {
  const { reg, input: { options: { cap, floor } } } = setup
  const why = whyOut(marks, name, now)
  if (cap && reg.stronger(name, cap)) return ['above_cap', 'above your cap']
  if (floor && reg.stronger(floor, name) && !setup.usable().includes(name)) return ['below_floor', 'below your floor']
  if (cap && !reg.trusted(name)) return ['project_model_under_cap', 'added by this project, so not used while a cap is set']
  if (floor && !reg.trusted(name)) return ['project_model_under_floor', 'added by this project, so not used while a floor is set']
  if (!setup.permitted().has(name)) return ['not_permitted', 'not permitted by the availableModels or deniedModels setting']
  if (why) return ['routed_around', `routed around until retried (${why})`]
  return marks[name]?.ranAs ? ['working', 'working'] : ['not_used', 'not used yet']
}

/** The `model-router.models/4` shape. `asks`: what a project's rules asked for lately and didn't get, by agent. `newer`: the override
 *  files a newer Model Router wrote. */
export function modelsData(setup: Setup, { problems, held }: Config, marks: Marks, now: number, asks: Readonly<Record<string, string>>, newer: readonly string[]) {
  const { reg, input: { options } } = setup
  const rules = Object.entries(asks).sort(([a], [b]) => (a < b ? -1 : 1)).map(([name, reason]): Held => ({ kind: 'rule', name, reason }))
  return {
    schema: 'model-router.models/4', cap: options.cap, floor: options.floor, floor_ignored: options.floorIgnored, strongest_in_use: strongest(reg, setup.usable()),
    models: reg.byStrength().map(name => {
      const [status, detail] = stateOf(setup, marks, name, now)
      return { model: name, last_ran_as: marks[name]?.ranAs ?? null, status, detail }
    }),
    workflow_model: options.workflowModel === null ? null : plain(options.workflowModel),
    config_problems: problems, held_back: [...held, ...rules], newer_config: newer,
  }
}

export function modelsText(options: Options, data: ReturnType<typeof modelsData>): string {
  const lines = [`Cap: **${data.cap ?? 'none'}**.${floorText(options)} Strongest model in use: **${data.strongest_in_use ?? 'none'}**.`,
    '', '| Model | Last ran as | Status |', '| :- | :- | :- |', ...data.models.map(m => `| ${m.model} | ${m.last_ran_as ?? '-'} | ${m.detail} |`)]
  if (data.models.some(m => m.status === 'routed_around')) {
    lines.push('', 'A call that would use a model that is routed around goes to the strongest usable model under it, or to the next one up, until it is tried again a day '
      + 'later. `/model-router models reset` tries it again now.')
  }
  if (data.config_problems.length) lines.push('', `Left out of the override files, so the registry runs without them: ${data.config_problems.join('; ')}.`)
  if (data.held_back.length) {
    lines.push('', "A project's files asked for these and Model Router did not apply them (a project's file can raise, never lower, and with no max_tier set no higher than the session's model):",
      ...data.held_back.map(h => `- ${h.kind} ${h.name}: ${h.reason}`))
  }
  if (data.workflow_model) {
    lines.push('', `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL pins every workflow agent whose script names no model to ${data.workflow_model}, so Model Router sets only their effort. `
      + '`/model-router usage` shows the model each one ran on.')
  }
  if (data.newer_config.length) {
    lines.push('', `Written for a newer Model Router, so only the settings this release understands apply: ${data.newer_config.join(', ')}. Update the plugin to use the rest.`)
  }
  return lines.join('\n')
}
