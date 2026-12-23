// One Agent call: the facts its routing needs, and what the mod sets on it.
import { isFork, runsAt, sendsNone } from './claude'
import { bare, familyIn, version } from './ids'
import { above, DEFAULT_EFFORT, isEffort, parseLevel } from './levels'
import type { Lists, Source } from './lists'
import type { World } from './project'
import type { Registry } from './registry'
import { decide } from './route'
import type { Setup } from './setup'
import { strip } from './text'
import type { Decision, Definition, Earlier, Facts } from './types'

const PLUGIN = 'model-router'
const MODES = ['best', 'opusplan', 'default'] // aliases with no family of their own
const REDO = /^\s*redo:/i

export type Call = {
  agent: string
  toolInput: Readonly<Record<string, unknown>>
  definition: Definition | null
  kind: 'subagent' | 'workflow' | 'teammate'
  sessionEffort: string | null // the main conversation's level, for a call made from it
  spawnerEffort: string | null // that of the subagent the call comes from
  turnEffort: string | null // the level a skill set for this turn
  managed: ReadonlySet<string> // the model variables managed settings set
  policyUnread: boolean
  projectPins: ReadonlySet<string> // those a project's settings set
  asked: string | null // the strongest model the person's prompts asked for
  last: Earlier | null // the finished run a marked redo repeats
  start: string | null // the folder the session started in, as plain text
  unread: readonly string[] // project settings files that couldn't be read
}

/** Whether the description starts with "Redo:", the mark in the one field Claude doesn't rewrite when it resends a brief. */
export const markedRedo = (toolInput: Call['toolInput']): boolean => REDO.test(String(toolInput.description ?? ''))

/** What names the work a call does, whatever its prompt says: its agent and its description without the redo mark; null with no
 *  description. */
export function taskOf(agent: string, toolInput: Call['toolInput']): string | null {
  const described = strip(String(toolInput.description ?? '').replace(/^(?:\s*redo:)+/i, '').toLowerCase()).split(/\s+/).join(' ')
  return described ? `${agent}\0${described}` : null
}

/** The names outside the registry the lists block, and those they may block, as named. The documentation doesn't say how letter
 *  case, a suffix such as [1m] or a provider's ID around an entry match, so those leave a name in doubt. */
function blockedNames(reg: Registry, lists: Lists, names: readonly unknown[]): { blocked: Set<string>; doubtful: Set<string> } {
  const found = new Set(names.filter((n): n is string => typeof n === 'string').map(strip).filter(n => n && n !== 'inherit' && !reg.family(n)))
  const page = (entry: string, name: string, prefix: boolean): boolean =>
    name === entry || (name.startsWith(`${entry}-`) && (prefix || /^\d{8}$/.test(name.slice(entry.length + 1))))
  const holds = (part: string, whole: string, start: string): boolean =>
    new RegExp(`${start}${part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}($|[-@:._/])`).test(whole)
  const maybe = (entry: string, name: string): boolean => {
    const [e, n] = [bareRaw(entry), bareRaw(name)]
    return !!e && !!n && (holds(e, n, '(^|[./:])') || holds(n, e, '[./:]'))
  }
  const deny = lists.deny ?? []
  // Blocked under every reading: no entry may permit it, or one surely denies it; under some: the reverse.
  const sure = (n: string): boolean => (lists.allow !== null && !lists.allow.some(e => maybe(e, n))) || deny.some(e => page(e, n, true))
  const some = (n: string): boolean => (lists.allow !== null && !lists.allow.some(e => page(e, n, !lists.exact))) || deny.some(e => maybe(e, n))
  const blocked = new Set([...found].filter(sure))
  return { blocked, doubtful: new Set([...found].filter(n => some(n) && !blocked.has(n))) }
}

const bareRaw = (text: string): string => text.toLowerCase().split('[')[0]!

/** The family the main session runs when availableModels names that one alone: the list binds the session's model too. */
function onlyFamily(reg: Registry, lists: Lists): string | null {
  const names = (lists.allow ?? []).map(bare)
  if (!names.length || names.some(e => MODES.includes(e) || !(reg.has(e) || /(^|[./:])claude-/.test(e)))) return null
  const found = new Set(names.map(e => reg.family(e)))
  for (const entry of lists.deny ?? []) found.delete(strip(entry).toLowerCase())
  const [only] = found
  return found.size === 1 && only && reg.trusted(only) ? only : null
}

/** What every call of one conversation has in common: the parent's family, the main session's, and with no cap the most a call may
 *  run on, which is the session's model or a stronger one the person's prompt named or the floor sets. */
export function commonOf(setup: Setup, asked: string | null): Pick<Facts, 'parent' | 'session' | 'bound' | 'asked'> {
  const { reg, lists, input: { parent, nested, sessionModel, options } } = setup
  const main = (model: string | null): string | null => (model ? reg.family(model) : onlyFamily(reg, lists)) ?? setup.placed(model, true)
  const from = parent ? reg.family(parent) ?? setup.placed(parent, !nested) : nested ? null : main(sessionModel)
  const session = nested ? main(sessionModel) : from
  let { floor } = options
  // Where the floor's alias runs below it here, the weakest model that runs at or above it stands in.
  if (floor && reg.stronger(floor, setup.runs().get(floor) ?? floor)) floor = setup.usable().find(n => reg.trusted(n)) ?? floor
  const bound = [asked, floor].reduce((top, other) => (top && other && reg.stronger(other, top) ? other : top), session)
  return { parent: from, session, bound: options.cap ? null : bound, asked }
}

/** The usable models, plus the family of the exact ID that will run when only the lists close it and they permit the ID (a Mythos
 *  ID for Fable, which Claude Code runs as named), and the families the lists close for what runs. */
function usableFor(setup: Setup, { agent, toolInput, definition }: Call): { usable: readonly string[]; closed: Set<string> } {
  const { reg, lists, input: { options: { cap, floor, subagentModel }, health } } = setup
  const ruled = reg.data.rules.get(agent)?.model
  const named = toolInput.model || (reg.family(ruled) ? ruled : null) || definition?.model || subagentModel
  const family = reg.family(named)
  const closed = new Set(reg.names.filter(n => !setup.permitted().has(n)))
  const id = typeof named === 'string' ? named : ''
  if (!family || !closed.has(family) || id.toLowerCase() === family || !lists.permits(family, id)) return { usable: setup.usable(), closed }
  closed.delete(family)
  const ran = setup.runs().get(strip(id).toLowerCase()) ?? setup.runs().get(family) ?? family
  const fits = !(cap && reg.stronger(ran, cap)) && !(floor && reg.stronger(floor, ran)) && health.healthy(id)
  return { usable: fits ? reg.byStrength([...setup.usable(), family]) : setup.usable(), closed }
}

/** For each registry model a project's settings set the session's level on, that level and the one it has without them. */
function projectLevels(setup: Setup): Map<string, readonly [string | null, string | null]> {
  const { reg, lists } = setup
  const theirs: readonly Source[] = ['project', 'local']
  return new Map(reg.names.flatMap(name => {
    const id = setup.runsAs(name, { spawned: true })
    const [all, own] = [lists.savedEffort(name, id), lists.savedEffort(name, id, theirs)]
    return all === own ? [] : [[name, [all, own]] as const]
  }))
}

export function factsOf(setup: Setup, call: Call): Facts {
  const { reg, lists, input: { nested, options } } = setup
  const { agent, toolInput } = call
  const workflow = call.kind === 'workflow'
  // Claude Code makes these agents itself: a workflow stage, or a teammate role with no file of its own.
  const definition = call.definition ?? (call.kind === 'subagent' ? null : { name: agent, source: call.kind, model: null })
  const common = commonOf(setup, call.asked)
  const own = toolInput.model || definition?.model // a version it names is the one its family's cap is for
  const exact = typeof own === 'string' && version(own, reg.family(own) ?? '').length ? familyIn(reg, own) : null
  const caps = reg.names.flatMap(name => {
    const cap = lists.effortCap(name, name === exact ? own as string : setup.runsAs(name, { spawned: true }))
    return cap ? [[name, cap] as const] : []
  })
  const sessionEffort = !nested && isEffort(call.sessionEffort) ? call.sessionEffort : null
  let { usable, closed } = usableFor(setup, call)
  const { bound } = common
  // The session bound holds a pick by name, so a family an alias variable or modelOverrides runs above it isn't one.
  if (bound) usable = usable.filter(n => !reg.stronger(setup.runs().get(n) ?? n, reg.stronger(bound, n) ? bound : n))
  const suggested = reg.data.rules.get(agent)?.suggested ?? null
  const family = reg.family(suggested)
  const listed = !!family && closed.has(family) && suggested!.toLowerCase() !== family && lists.permits(family, suggested!)
  const found: Facts = {
    agent, toolInput, definition, usable, closed, ...common, near: setup.nearFamily(), listed: new Set(listed ? [family] : []),
    ...blockedNames(reg, lists, [definition?.model, options.subagentModel, options.workflowModel]),
    teammate: call.kind === 'teammate', workflow, sessionEffort, effortCaps: new Map(caps), effortLock: lists.lockedEffort,
    spawnerEffort: nested && isEffort(call.spawnerEffort) && call.kind !== 'teammate' ? call.spawnerEffort : null,
    turnEffort: call.turnEffort && !nested ? sessionEffort ?? call.turnEffort : null, // the session's level is the turn's, held to any cap
    lagging: setup.lagging(), unsure: setup.unsure(), heldOut: setup.heldOut(), managed: call.managed, policyUnread: call.policyUnread,
    projectPins: call.projectPins, projectLevels: bound || options.cap ? new Map() : projectLevels(setup),
    runs: setup.runs(), movedBy: setup.movedBy(), projectMoves: setup.projectMoves(), start: call.start, unread: call.unread,
    earlier: null, onRecord: true, redoes: null, sentBare: null,
  }
  // A workflow stage is never redone: its script decides what runs again, and a fan-out needs one model and effort.
  if (workflow || !markedRedo(toolInput)) return found
  // A nested run with no effort on record ran at its parent's, so a redo moves to the next stronger model, not an effort step.
  const inherited = (run: Earlier): Earlier => (nested && !isEffort(run.effort) ? { ...run, inherited: true } : run)
  if (call.last) {
    const earlier = inherited(call.last)
    // A redo is no first run, so what it names is weighed as a redo would run it.
    const redoes = { ...found, redoes: parseLevel(earlier.level) }
    // Claude names a model on every call, so the same one named again must not repeat the run.
    return asksMore(reg, unmarkedRun(setup, redoes), earlier) ? redoes : { ...found, earlier }
  }
  const named = unmarkedRun(setup, found)
  return named.level ? { ...found, earlier: inherited(named), onRecord: false } : found
}

const worldOf = (setup: Setup, facts: Facts): World => ({ facts, reg: setup.reg, settings: setup.input.options })

/** What a redo names for itself asks for more than the run it redoes: a stronger model, or the same at more effort on one that
 *  takes effort. */
function asksMore(reg: Registry, named: Earlier, earlier: Earlier): boolean {
  const [model, ran] = [reg.family(named.model), reg.family(earlier.model)]
  if (!model || !ran || !parseLevel(named.level) || !parseLevel(earlier.level)) return false
  const at = (run: Earlier): string => (isEffort(run.effort) ? run.effort : DEFAULT_EFFORT)
  return model === ran ? !earlier.noEffort && above(at(named), at(earlier)) : reg.stronger(model, ran)
}

/** The effort a call runs at as far as the router can tell, else the session's level on the session's own model. */
export function effortAt(setup: Setup, facts: Facts, effort: string | null, model: string | null): string | null {
  return runsAt(effort, facts, facts.definition, setup.input.options) ?? (model && model === facts.parent ? facts.sessionEffort : null)
}

/** What the call would run at without its mark; a marked redo with no finished run on record redoes that run. */
function unmarkedRun(setup: Setup, facts: Facts): Earlier {
  const plain = decide(worldOf(setup, facts))
  const model = plain.model || plain.was
  return { level: plain.level, model, effort: effortAt(setup, facts, plain.effort, model) }
}

/** What `agent.spawn` changes on the call. */
export type Answer = {
  deny?: string
  model?: string // what the call goes out with; absent keeps the caller's
  dropModel?: boolean // the call goes with no model, on its conversation's
  effort: string | null
  note?: string // what Claude reads after the result
}
export type Routed = { facts: Facts; decision: Decision; sent: string | null; answer: Answer | null }

export function routeCall(setup: Setup, call: Call): Routed {
  const facts = factsOf(setup, call)
  const decision = decide(worldOf(setup, facts))
  if (decision.action === 'deny') return { facts, decision, sent: null, answer: { deny: decision.reason ?? '', effort: null } }
  const newest = newestFor(setup, decision, facts)
  const sent = exactId(setup, decision) ?? wideId(setup, decision) ?? newest
  const dropModel = !!call.toolInput.model && sendsNone(decision)
  const note = redoNote(decision)
  if (decision.action !== 'rewrite' && !newest && !dropModel) return { facts, decision, sent, answer: note ? { effort: null, note } : null }
  const model = sent ?? decision.model
  return { facts, decision, sent, answer: { effort: decision.effort, ...(model ? { model } : {}), ...(dropModel ? { dropModel } : {}), ...(note ? { note } : {}) } }
}

/** The exact model the caller, the agent or the user's rule named, which a rewrite keeps in place of its family's alias, since an
 *  alias can run an older model and drops a [1m] variant. */
function exactId({ lists, input: { health } }: Setup, { action, model, version: id }: Decision): string | null {
  // Only the lists count: Claude Code maps a named ID through modelOverrides whether it is sent or left alone.
  return action === 'rewrite' && id && lists.permits(model ?? '', id) && health.healthy(id) ? id : null
}

/** The parent's own [1m] model when the pick is its family, so a written alias doesn't take the 1M window away. */
function wideId({ reg, lists, input: { parent, health } }: Setup, { action, model }: Decision): string | null {
  if (action !== 'rewrite' || !model || !parent?.toLowerCase().endsWith('[1m]') || reg.family(parent) !== model) return null
  return lists.permits(model, parent) && health.healthy(parent) ? parent : null
}

/** The newest full ID to send in place of the family's alias where that lags. This plugin's implementer runs on its file's family by
 *  the router's choice, and a full ID the agent's file or CLAUDE_CODE_SUBAGENT_MODEL names never ran on the alias. */
function newestFor(setup: Setup, decision: Decision, { toolInput, definition }: Facts): string | null {
  const { model, was, agent } = decision
  if (!model || (decision.version && (decision.action !== 'rewrite' || exactId(setup, decision)))) return null
  const asked = String(definition?.model || setup.input.options.subagentModel)
  return setup.newestId(model, model === was && (!!toolInput.model || (agent !== `${PLUGIN}:implementer` && !version(asked, model).length)))
}

/** What Claude reads after a redo that had no step left, so it doesn't send the same call again expecting more. */
function redoNote({ noStep, effort, model, was }: Decision): string | null {
  return noStep ? `This redo ran on ${model || was || 'its model'}${effort ? ` at ${effort}` : ''}, the strongest model and the most effort usable here, the `
    + 'same as the run it redoes.' : null
}

/** The model and effort a run goes on record with, for the redo that may follow. */
export function runOf(setup: Setup, { facts, decision }: Routed): Earlier {
  const model = isFork(facts.agent, facts.definition) ? null : decision.model || decision.was
  return { level: decision.level, model, effort: effortAt(setup, facts, decision.effort, model) }
}
