// The effort of the main conversation's prompts, where the option prompt_effort is on: an ordinary one goes out at medium. The answer that sorts prompts to a model
// tells which one is ordinary. It only lowers, and where something here fails or is in doubt, the request goes out as it came.
import type { EngineInterface, SessionMessage, TurnStepInput, TurnStepResult } from 'claude-code'
import { choicesOf, goesTo, judgeOf } from '../core/conversation'
import { EASED, easeText, isUltra, pickIn, unordinary } from '../core/ease'
import type { Held } from '../core/ease'
import { hasOneEffort } from '../core/ids'
import { above, isEffort } from '../core/levels'
import { isDict, truthy } from '../core/text'
import type { Setup } from '../core/setup'
import { answersIn, isPlanning, lastAnswer, ROWS, sort } from './conversation'
import type { Sends } from './conversation'
import { idOf, isPersons, look, noteTheirs, ownEffort, switches } from './live'
import type { Live, Turn } from './live'

const isOn = (live: Live): boolean => { const { mode, promptEffort } = switches(live); return mode !== 'off' && promptEffort === 'on' }

/** Whether the person chose the session's effort: by what the mod heard of, or by a row, which can be of an earlier process. Once they gave it back here, no row counts
 *  until /effort opened its picker, since Claude Code's guard can keep what they chose there from the mod. */
const isTheirs = ({ pick, typed, isPicking }: Live, rows: readonly SessionMessage[]): boolean => !!pick?.isTheirs || ((typed !== null || !!isPicking) && !!pickIn(rows))

/** Whether an organization's settings give `model` the `effort` it has. */
function isManaged(live: Live, { reg, lists }: Setup, id: string | null, model: string, effort: unknown): boolean {
  const { policy } = live.seen.settings
  const env = isDict(policy) && isDict(policy.env) ? policy.env : {}
  return !!(lists.lockedEffort || env.CLAUDE_CODE_EFFORT_LEVEL) || (isEffort(effort) && lists.savedEffort(reg.family(model)!, id, ['policy']) === effort)
}

/** Why a request for `model` may not get another effort: it would cost the prompt cache, or an organization set the one it has. Null where it may. */
async function heldFor($: EngineInterface, live: Live, setup: Setup, { model, effort }: { model: string; effort?: unknown }): Promise<'cache' | 'managed' | null> {
  const family = setup.reg.family(model)
  const id = setup.runsAs(setup.reg.has(model) ? idOf(live, setup, model) : model)
  if (!family || (id ? hasOneEffort(id, family) : setup.input.isCloud) || truthy(await $.env.get('CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS'))) return 'cache'
  return isManaged(live, setup, id, model, effort) ? 'managed' : null
}

/** Whether the turn's prompt was sorted as ordinary work. Where session_routing asked, its answer counts, and else the same question is asked here. That then names the
 *  model that the last prompt was sorted to as the one the conversation is on, since a prompt that goes on with ordinary work is ordinary too. */
async function isOrdinary($: EngineInterface, live: Live, setup: Setup, turn: Turn, signal: AbortSignal): Promise<boolean> {
  const { asks, args } = turn
  const own = setup.reg.family(setup.input.sessionModel)
  if (!own || !asks) return false
  const choices = choicesOf(setup)
  if (turn.sorted === undefined) {
    if (unordinary(setup) || await isPlanning($)) return false
    const read = await $.session.messages()
    const rows = Array.isArray(read) ? read : []
    const from = answersIn(rows).length ? turn.from ?? own : null
    const last = from ? await lastAnswer($, rows) : ''
    if (live.turn !== turn) return false // it is over
    await sort($, live, setup, { asks, last, own, from, least: null }, signal)
  }
  const to = goesTo(setup, choices, own, turn.sorted ?? null, args ?? asks)
  if (!turn.isKept) live.sortedTo = to
  return setup.reg.stronger(judgeOf(choices, own), to)
}

/** Whether ultracode is on. */
async function hasUltra($: EngineInterface): Promise<boolean> {
  const told = await $.session.messages({ as: 'api' })
  return isUltra(told.filter(({ role }) => role === 'user').flatMap(({ content }) => content.map(({ text }) => (typeof text === 'string' ? text : ''))))
}

const isLeft = ({ chosen, isNamed, isPicked, isKept }: Turn): boolean => chosen !== 'no' || !!isNamed || !!isPicked || !!isKept
/** Whether the request that is to go out as `at` goes out at medium. */
async function isEased($: EngineInterface, live: Live, turn: Turn, e: TurnStepInput, at: TurnStepInput, signal: AbortSignal): Promise<boolean> {
  if (isLeft(turn) || e.effort !== turn.began) return false
  if (live.pick?.model === e.model && live.pick.effort !== e.effort) return false // changed since the last prompt that no command began
  if (turn.isPicked === undefined) {
    const rows = await $.session.messages({ last: ROWS })
    if (!Array.isArray(rows)) return false // another mod keeps them
    turn.isPicked = isTheirs(live, rows)
    if (turn.isPicked) noteTheirs(live)
  }
  if (turn.isPicked || !above(at.effort as string, EASED)) return false
  const { setup } = await look($, live)
  if (await heldFor($, live, setup, at)) return false
  turn.isOrdinary ??= !/\bultracode\b/i.test(turn.asks ?? '') && !await hasUltra($) && await isOrdinary($, live, setup, turn, signal)
  return turn.isOrdinary && !isLeft(turn) && isOn(live) // the person can have changed that meanwhile
}

/** `next` for the requests that go out for `e`. None is changed after an answer that a safety classifier stopped: where the next is stopped too, Claude Code goes on with
 *  an older model at the effort of that request (measured on 2.1.358). */
export function eased($: EngineInterface, live: Live, e: TurnStepInput, next: Sends): Sends {
  const { turn } = live
  if (turn.began === undefined && turn.asks !== undefined) [turn.from, live.sortedTo] = [live.sortedTo, undefined]
  if (!isOn(live) || !isPersons(live)) return next
  turn.began ??= e.effort
  const sends = async function* (at: TurnStepInput): AsyncGenerator<any, TurnStepResult, unknown> {
    const isLower = await isEased($, live, turn, e, at, next.signal).catch(() => false)
    const done = yield* next(isLower ? { ...at, effort: EASED } as TurnStepInput : at)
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
  if (isTheirs(live, rows)) return 'theirs'
  if (!isEffort(effort)) return 'none'
  if (!above(effort, EASED)) return 'low'
  return await hasUltra($) ? 'ultra' : await isPlanning($) ? 'plan' : null
}

/** How the option stands for this conversation, in a line for the person, null where it is off. */
export async function easeOf($: EngineInterface, live: Live, setup: Setup): Promise<string | null> {
  if (!isOn(live)) return null
  const model = setup.input.sessionModel ?? ''
  const effort = live.pick?.model === model ? live.pick.effort ?? null : ownEffort(live, setup, model) // a mere `/effort status` makes that forget the level
  return easeText(setup, await heldNow($, live, setup, model, effort), effort)
}
