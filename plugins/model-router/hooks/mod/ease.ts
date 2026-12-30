// The effort of the main conversation's prompts, where the option prompt_effort is on: an ordinary one goes out at medium, and in an Opus session any other at xhigh. The
// answer that sorts prompts to a model tells which one is ordinary. A prompt that nothing sorted counts as hard, and where something here fails, it goes out as it came.
import type { EngineInterface, SessionMessage, TurnStepInput, TurnStepResult } from 'claude-code'
import { choicesOf, goesTo, judgeOf } from '../core/conversation'
import { easedTo, easeText, isUltra, pickIn, raises, unordinary } from '../core/ease'
import type { Held } from '../core/ease'
import { hasOneEffort } from '../core/ids'
import { capped, isEffort } from '../core/levels'
import { isDict } from '../core/text'
import type { Setup } from '../core/setup'
import { answersIn, isPlanning, lastAnswer, ROWS, sort } from './conversation'
import type { Sends } from './conversation'
import { effortCost, homeEffort, idOf, isPersons, look, noteTheirs, ownEffort, ownOf, switches } from './live'
import type { Live, Turn } from './live'

const isOn = (live: Live): boolean => { const { mode, promptEffort } = switches(live); return mode !== 'off' && promptEffort === 'on' }

type Runs = { model: string; effort?: unknown }
const runsAs = (live: Live, setup: Setup, model: string): string | null => setup.runsAs(setup.reg.has(model) ? idOf(live, setup, model) : model)
const capOf = (live: Live, setup: Setup, model: string): string | null => setup.lists.effortCap(setup.reg.family(model), runsAs(live, setup, model))
/** What an ordinary prompt and any other run at that go to `model` and came with `effort`. */
const levelsOf = (live: Live, setup: Setup, model: string, effort: string): [string, string] =>
  [true, false].map(isOrdinary => easedTo(raises(setup, model), isOrdinary, effort, capOf(live, setup, model))) as [string, string]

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

/** Whether the turn's prompt was sorted as ordinary work. Where session_routing asked, its answer counts, and else the same question is asked here. That then names the
 *  model that the last prompt was sorted to as the one the conversation is on, since a prompt that goes on with ordinary work is ordinary too. So is a turn that nobody
 *  typed, such as an agent's report. */
async function isOrdinary($: EngineInterface, live: Live, setup: Setup, turn: Turn, signal: AbortSignal): Promise<boolean> {
  const { asks, args } = turn
  const own = setup.reg.family(setup.input.sessionModel)
  if (!own || turn.isJoined) return false
  const choices = choicesOf(setup)
  const hard = judgeOf(choices, own)
  if (!asks) return !!live.sortedTo && setup.reg.stronger(hard, live.sortedTo) && !await isPlanning($)
  if (turn.sorted === undefined) {
    if (await isPlanning($)) return false
    const read = await $.session.messages()
    const rows = Array.isArray(read) ? read : []
    const from = answersIn(rows).length ? turn.from ?? own : null
    const last = from ? await lastAnswer($, rows) : ''
    if (live.turn !== turn) return false // it is over
    await sort($, live, setup, { asks, last, own, from, least: null }, signal)
  }
  const to = goesTo(setup, choices, own, turn.sorted ?? null, args ?? asks)
  if (!turn.isKept && !turn.isJoined) live.sortedTo = to
  return setup.reg.stronger(hard, to)
}

/** Whether ultracode is on. */
async function hasUltra($: EngineInterface): Promise<boolean> {
  const told = await $.session.messages({ as: 'api' })
  return isUltra(told.filter(({ role }) => role === 'user').flatMap(({ content }) => content.map(({ text }) => (typeof text === 'string' ? text : ''))))
}

const isLeft = ({ chosen, isNamed, isPicked, isKept }: Turn): boolean => chosen !== 'no' || !!isNamed || !!isPicked || !!isKept
/** The effort of the request that is to go out as `at`, null for the one it has. */
async function levelFor($: EngineInterface, live: Live, turn: Turn, e: TurnStepInput, at: TurnStepInput, signal: AbortSignal): Promise<string | null> {
  if (isLeft(turn) || e.effort !== turn.began || !isEffort(at.effort)) return null
  if (live.pick?.model === e.model && live.pick.effort !== e.effort) return null // changed since the last prompt that no command began
  const { setup } = await look($, live)
  if (turn.isPicked === undefined) {
    const rows = await $.session.messages({ last: ROWS })
    if (!Array.isArray(rows)) return null // another mod keeps them
    turn.isPicked = isTheirs(live, setup, rows, { model: ownOf(live, e.model), effort: homeEffort(live, setup, isEffort(e.effort) ? e.effort : null) })
    if (turn.isPicked) noteTheirs(live)
  }
  if (turn.isPicked || unordinary(setup) || await heldFor($, live, setup, at)) return null
  const [low, top] = levelsOf(live, setup, at.model, at.effort)
  if (low === top) return low
  turn.isOrdinary ??= !/\bultracode\b/i.test(turn.asks ?? '') && !await hasUltra($) && await isOrdinary($, live, setup, turn, signal)
  if (await effortCost($, live, setup.reg.family(at.model)!) || isLeft(turn) || !isOn(live)) return null // each can have changed while Sonnet sorted
  return turn.isOrdinary && !turn.isJoined ? low : top
}

/** `next` for the requests that go out for `e`. None is changed after an answer that a safety classifier stopped: where the next is stopped too, Claude Code goes on with
 *  an older model at the effort of that request (measured on 2.1.358). */
export function eased($: EngineInterface, live: Live, e: TurnStepInput, next: Sends): Sends {
  const { turn } = live
  if (turn.began === undefined && turn.asks !== undefined) [turn.from, live.sortedTo] = [live.sortedTo, undefined]
  if (!isOn(live) || !isPersons(live)) return next
  turn.began ??= e.effort
  const sends = async function* (at: TurnStepInput): AsyncGenerator<any, TurnStepResult, unknown> {
    const effort = await levelFor($, live, turn, e, at, next.signal).catch(() => null)
    const done = yield* next(effort ? { ...at, effort } as TurnStepInput : at)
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
  const [low, top] = levelsOf(live, setup, model, effort)
  if (low === top) return raises(setup, model) ? 'capped' : 'low'
  return await hasUltra($) ? 'ultra' : await isPlanning($) ? 'plan' : null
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
  const [low, top] = isEffort(effort) ? levelsOf(live, setup, model, effort) : [null, null]
  return easeText(setup, await heldNow($, live, setup, model, effort), low, top)
}
