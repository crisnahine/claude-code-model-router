// The effort of the main conversation's prompts, where the option prompt_effort is on. In an Opus session Sonnet names the level of each, by a question of its own that goes out beside
// the one on the model. Elsewhere that one tells which prompt is ordinary, and it goes out at medium. Where nothing sorted a prompt or something here fails, it goes out as it came.
import type { EngineInterface, SessionMessage, TurnStepInput, TurnStepResult } from 'claude-code'
import { choicesOf, goesTo, judgeOf, toSort } from '../core/conversation'
import { easedTo, easeText, effortText, isOpus, isUltra, levelIn, LEVELS, pickIn, unordinary } from '../core/ease'
import type { Held } from '../core/ease'
import { hasOneEffort } from '../core/ids'
import { above, capped, isEffort } from '../core/levels'
import { raisedText } from '../core/report'
import { isDict, unmarked } from '../core/text'
import type { Setup } from '../core/setup'
import { answersIn, askSorter, isPlanning, lastAnswer, ROWS, sort } from './conversation'
import type { Sends } from './conversation'
import { effortCost, homeEffort, idOf, isPersons, isPrint, look, noteTheirs, optionsAt, ownEffort, ownOf, switches, wake } from './live'
import type { Live, Turn } from './live'
import { saves } from './storage'

const TOLD = 'effort-told' // in the store once the person read that a prompt can get more effort than their session has

const isOn = (live: Live): boolean => { const { mode, promptEffort } = switches(live); return mode !== 'off' && promptEffort === 'on' }

type Runs = { model: string; effort?: unknown }
const runsAs = (live: Live, setup: Setup, model: string): string | null => setup.runsAs(setup.reg.has(model) ? idOf(live, setup, model) : model)
const capOf = (live: Live, setup: Setup, model: string): string | null => setup.lists.effortCap(setup.reg.family(model), runsAs(live, setup, model))
/** What each level comes to for a request for `model` that came with `effort`. Only the session's own Opus can get more than it came with, and only where somebody sees the session:
 *  a script or a CI job has nobody who notices. */
function levelsOf(live: Live, setup: Setup, model: string, effort: string): string[] {
  const isRaised = isOpus(setup) && setup.reg.family(model) === 'opus' && !isPrint(live)
  return LEVELS.map(level => easedTo(isRaised, level, effort, capOf(live, setup, model)))
}
/** Whether it runs at the same whatever its prompt asks for. */
const isOne = (levels: readonly string[]): boolean => levels.every(level => level === levels[0])

/** Whether the person chose the effort that the session runs at: by what the mod heard of, or by a row, which can be of an earlier process. One of that session
 *  alone is over, so there the row's level has to be this one, or above the cap that this one is. Once they gave it back, no row counts that a rewind or a
 *  resume brought again. */
function isTheirs(live: Live, setup: Setup, rows: readonly SessionMessage[], { model, effort }: Runs): boolean {
  const { pick } = live
  if (pick?.isTheirs || pick?.isGiven) return !!pick.isTheirs
  const told = pickIn(rows)
  const level = told === undefined ? pick?.before : told
  return !!level && capped(level, capOf(live, setup, model))[0] === effort
}

/** A request as it would go out on the person's own model, where a resume put the session on another. */
const homeOf = (live: Live, setup: Setup, { model, effort }: Runs): { model: string; effort: string | null } =>
  ({ model: ownOf(live, model), effort: homeEffort(live, setup, isEffort(effort) ? effort : null) })

/** Whether an organization's settings give `model` the `effort` it has. */
function isManaged(live: Live, { reg, lists }: Setup, id: string | null, model: string, effort: unknown): boolean {
  const { policy } = live.seen.settings
  const env = isDict(policy) && isDict(policy.env) ? policy.env : {}
  return !!(lists.lockedEffort || env.CLAUDE_CODE_EFFORT_LEVEL) || (isEffort(effort) && lists.savedEffort(reg.family(model)!, id, ['policy']) === effort)
}

/** Why a request for `model` may not get another effort: it would cost the prompt cache, or an organization set the one it has. Null where it may. */
async function heldFor($: EngineInterface, live: Live, setup: Setup, { model, effort }: Runs): Promise<'cache' | 'hipaa' | 'refused' | 'managed' | null> {
  const family = setup.reg.family(model)
  const id = runsAs(live, setup, model)
  if (!family || (id ? hasOneEffort(id, family) : setup.input.isCloud)) return 'cache'
  return await effortCost($, live, family) ?? (isManaged(live, setup, id, model, effort) ? 'managed' : null)
}

/** Whether the turn's prompt was sorted as ordinary work, where the session isn't on Opus. Where session_routing asked, its answer counts, and else the same question is
 *  asked here. That then names the model that the last prompt was sorted to as the one the conversation is on, since a prompt that goes on with ordinary work is ordinary
 *  too. So is a turn that nobody typed, such as an agent's report. */
async function isOrdinary($: EngineInterface, live: Live, setup: Setup, turn: Turn, signal: AbortSignal): Promise<boolean> {
  const { asks, args } = turn
  const own = setup.reg.family(setup.input.sessionModel)
  if (!own) return false
  const choices = choicesOf(setup)
  const hard = judgeOf(choices, own)
  // It holds a level where the session was on Opus.
  const known = (name: string | undefined): string | null => (setup.reg.has(name) ? name : null)
  if (!asks) return !!known(live.sortedTo) && setup.reg.stronger(hard, live.sortedTo) && !await isPlanning($)
  if (turn.sorted === undefined) {
    if (await isPlanning($)) return false
    const read = await $.session.messages()
    const rows = Array.isArray(read) ? read : []
    const from = answersIn(rows).length ? known(turn.from) ?? own : null
    const last = from ? await lastAnswer($, rows) : ''
    if (live.turn !== turn) return false // it is over
    await sort($, live, setup, { asks, last, own, from, least: null }, signal)
  }
  const to = goesTo(setup, choices, own, turn.sorted ?? null, args ?? asks)
  if (!turn.isKept && !turn.isJoined) live.sortedTo = to
  return setup.reg.stronger(hard, to)
}

/** Whether ultracode is on, or the words `asks` of a prompt turn it on. */
async function hasUltra($: EngineInterface, asks = ''): Promise<boolean> {
  if (/\bultracode\b/i.test(asks)) return true
  const told = await $.session.messages({ as: 'api' })
  return isUltra(told.filter(({ role }) => role === 'user').flatMap(({ content }) => content.map(({ text }) => (typeof text === 'string' ? text : ''))))
}

/** Whether the turn goes on as it came: something else chose its effort, or a message was typed over it, which nothing sorts. */
const isLeft = ({ chosen, isNamed, isPicked, isKept, isJoined }: Turn): boolean => chosen !== 'no' || [isNamed, isPicked, isKept, isJoined].some(Boolean)
/** What each level comes to for the request that is to go out as `to`, null where it keeps the effort it has. */
async function openTo($: EngineInterface, live: Live, turn: Turn, e: Runs, to: Runs): Promise<string[] | null> {
  if (isLeft(turn) || (turn.began !== undefined && e.effort !== turn.began) || !isEffort(to.effort)) return null
  if (live.pick?.model === e.model && live.pick.effort !== e.effort) return null // changed since the last prompt that no command began
  const { setup } = await look($, live)
  if (turn.isPicked === undefined) {
    const rows = await $.session.messages({ last: ROWS })
    if (!Array.isArray(rows)) return null // another mod keeps them
    const isPicked = isTheirs(live, setup, rows, homeOf(live, setup, e))
    if (turn.began === undefined) { if (isPicked) return null } // its effort is an estimate
    else if (turn.isPicked = isPicked) noteTheirs(live)
  }
  return turn.isPicked || unordinary(setup) || await heldFor($, live, setup, to) ? null : levelsOf(live, setup, to.model, to.effort)
}

/** Has Sonnet name the level of the turn's prompt, in an Opus session where that can change something, and else gives undefined. `e` is its first request, null before that goes out. */
async function nameLevel($: EngineInterface, live: Live, turn: Turn, e: TurnStepInput | null, signal: AbortSignal): Promise<string | null | undefined> {
  await wake($, live)
  const { setup } = await look($, live)
  if (!turn.asks || !isOpus(setup)) return undefined
  const { sessionModel: own } = setup.input
  const home = e ? homeOf(live, setup, e) : { model: own!, effort: ownEffort(live, setup, own!) } // it can go there from the one that a resume put the session on
  const levels = await openTo($, live, turn, e ?? home, home)
  if (!levels || isOne(levels) || await hasUltra($, turn.asks)) return undefined
  const read = await $.session.messages()
  const last = await lastAnswer($, Array.isArray(read) ? read : [])
  if (live.turn !== turn) return null // it is over
  const began = Date.now()
  const { text, why } = await askSorter($, live, setup, effortText(!!last, levelIn(turn.from)), toSort(turn.asks, last), signal)
  const level = levelIn(text)
  $.ui.log(`Model Router: the effort of the prompt was chosen as ${level ?? `none (${why})`} in ${Date.now() - began} ms`, { to: 'debug' })
  if (live.turn === turn && !isLeft(turn)) live.sortedTo = level ?? undefined
  return level
}

/** The turn's prompt is about to be sorted, and what the one before it was sorted to counts for the question alone. */
function begins(live: Live): void {
  [live.turn.from, live.sortedTo] = [live.sortedTo, undefined]
}

/** The same ahead of the first request, where Claude Code asks for a line that names the model: session_routing sorts the prompt for that, and the request waits for it (measured on
 *  2.1.358). Where the estimate of what that request comes with leaves nothing to ask, the request itself asks. */
export function nameAhead($: EngineInterface, live: Live, signal: AbortSignal): void {
  const { turn } = live
  if (!isOn(live) || !isPersons(live) || switches(live).sessionRouting === 'off' || !turn.asks || turn.isOver || turn.began !== undefined || turn.names || live.isAsked) return
  begins(live)
  // One that was cut short is asked again: an agent's request can have asked, and its end isn't the turn's.
  turn.names = nameLevel($, live, turn, null, signal).then(level => (level === null && signal.aborted ? undefined : level), () => undefined)
}

/** The effort of the request that is to go out as `to`, null for the one it has. */
async function levelFor($: EngineInterface, live: Live, turn: Turn, e: TurnStepInput, to: TurnStepInput, signal: AbortSignal): Promise<string | null> {
  const levels = await openTo($, live, turn, e, to)
  if (!levels) return null
  if (isOne(levels)) return levels[0]!
  if (turn.level === undefined) {
    const { setup } = await look($, live)
    turn.level = await hasUltra($, turn.asks) ? null : !isOpus(setup) ? (await isOrdinary($, live, setup, turn, signal) ? LEVELS[0]! : null)
      : turn.asks === undefined ? levelIn(live.sortedTo) : await turn.names ?? null // a turn that nobody typed goes on at the level of the last prompt
  }
  if (await effortCost($, live, (await look($, live)).setup.reg.family(to.model)!) || isLeft(turn) || !isOn(live)) return null // each can have changed while Sonnet sorted
  return turn.level && levels[LEVELS.indexOf(turn.level)]!
}

/** Tells the person once that a prompt got more effort than their session has. Escape before the answer takes the line off the screen, so only an answer settles that. */
async function tellRaise($: EngineInterface, live: Live, turn: Turn, effort: string, own: string): Promise<void> {
  if (live.isRaiseTold || turn.tellsRaise) return
  live.isRaiseTold = !!await $.store.get(TOLD).catch(() => false)
  if (live.isRaiseTold) return
  turn.tellsRaise = true
  $.ui.log(unmarked(raisedText(effort, own, await optionsAt($))))
}

/** `next` for the requests that go out for `e`. None is changed after an answer that a safety classifier stopped: where the next is stopped too, Claude Code goes on with
 *  an older model at the effort of that request (measured on 2.1.358). */
export function eased($: EngineInterface, live: Live, e: TurnStepInput, next: Sends): Sends {
  const { turn } = live
  const isFirst = turn.began === undefined && turn.asks !== undefined
  const { names } = turn
  if (isFirst && !names) begins(live)
  if (!isOn(live) || !isPersons(live)) return next
  turn.began ??= e.effort
  const asks = (): Promise<string | null | undefined> => nameLevel($, live, turn, e, next.signal)
  if (isFirst) turn.names = (names ? names.then(level => (level === undefined ? asks() : level)) : asks()).catch(() => null) // at once, so that nothing waits for two answers
  const sends = async function* (to: TurnStepInput): AsyncGenerator<any, TurnStepResult, unknown> {
    const effort = await levelFor($, live, turn, e, to, next.signal).catch(() => null)
    if (effort && above(effort, String(to.effort))) await tellRaise($, live, turn, effort, String(to.effort)).catch(() => {})
    const done = yield* next(effort ? { ...to, effort } as TurnStepInput : to)
    if (turn.tellsRaise && done.usage && !live.isRaiseTold) {
      live.isRaiseTold = true
      void saves(() => $.store.set(TOLD, true))
    }
    if (done.stopReason === 'refusal') turn.isKept = true
    return done
  }
  return Object.assign(sends, { signal: next.signal }) as unknown as Sends
}

/** What keeps the option from acting on the next prompt, null for nothing. */
async function heldNow($: EngineInterface, live: Live, setup: Setup, model: string, effort: string | null): Promise<Held | null> {
  if (!isPersons(live)) return 'agent'
  const held = await heldFor($, live, setup, { model, effort })
  if (held) return held
  const rows = await $.session.messages({ last: ROWS })
  if (!Array.isArray(rows)) return 'unread'
  if (isTheirs(live, setup, rows, { model, effort })) return 'theirs'
  if (!isEffort(effort)) return 'none'
  if (isOne(levelsOf(live, setup, model, effort))) return isOpus(setup) && !isPrint(live) ? 'capped' : 'low'
  return await hasUltra($) ? 'ultra' : !isOpus(setup) && await isPlanning($) ? 'plan' : null
}

/** Keeps the level that the person chose for after a /clear, since in a conversation that was resumed only the rows tell of it. */
export async function keepTheirs($: EngineInterface, live: Live): Promise<void> {
  const rows = await $.session.messages({ last: ROWS })
  const before = Array.isArray(rows) && pickIn(rows)
  if (before) live.pick = { isTheirs: false, ...live.pick, before }
}

/** How the option stands for this conversation, in a line for the person, null where it is off. */
export async function easeOf($: EngineInterface, live: Live, setup: Setup): Promise<string | null> {
  if (!isOn(live)) return null
  const model = setup.input.sessionModel ?? ''
  const effort = live.pick?.model === model ? live.pick.effort ?? null : ownEffort(live, setup, model) // a mere `/effort status` makes that forget the level
  return easeText(setup, await heldNow($, live, setup, model, effort), isEffort(effort) ? levelsOf(live, setup, model, effort) : [], effort, isPrint(live))
}
