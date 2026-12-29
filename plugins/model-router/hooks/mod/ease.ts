// The effort of the main conversation's prompts, where the option prompt_effort is on: an ordinary one goes out at medium. The answer that sorts prompts to a model
// tells which one is ordinary. It only lowers, and where something here fails or is in doubt, the request goes out as it came.
import type { EngineInterface, HookStream, SessionMessage, TurnStepInput, TurnStepResult } from 'claude-code'
import { choicesOf, goesTo, judgeOf, SORTER } from '../core/conversation'
import { EASED, easeText, isUltra, pickIn } from '../core/ease'
import { hasOneEffort } from '../core/ids'
import { above, isEffort } from '../core/levels'
import { isDict, truthy } from '../core/text'
import type { Setup } from '../core/setup'
import { answersIn, isPlanning, lastAnswer, ROWS, sort } from './conversation'
import { idOf, isPersons, look, ownEffort, switches } from './live'
import type { Live, Turn } from './live'

type Sends = ((e: TurnStepInput) => HookStream<any, TurnStepResult>) & { signal: AbortSignal }

/** The effort that the session has, and whether the person chose it: by a row of this conversation, or by a key or an app's control, which leaves none and shows only as
 *  a change. After a /clear, which takes the rows away, the choice stands. */
function pickOf({ pick: was }: Live, rows: readonly SessionMessage[], { model, effort }: { model?: string; effort?: unknown }): NonNullable<Live['pick']> {
  const row = pickIn(rows)
  const isNew = !!row && row.key !== was?.key
  const isOther = !!was && was.model === model && was.effort !== effort
  return { key: row?.key ?? was?.key, model, effort, isTheirs: isNew ? row.isLevel : !!was?.isTheirs || isOther }
}

/** Whether an organization's settings give `model` its effort. */
function isManaged(live: Live, { reg, lists }: Setup, id: string | null, model: string): boolean {
  const { policy } = live.seen.settings
  const env = isDict(policy) && isDict(policy.env) ? policy.env : {}
  return !!(lists.lockedEffort || env.CLAUDE_CODE_EFFORT_LEVEL || lists.savedEffort(reg.family(model)!, id, ['policy']))
}

/** Why a request for `model` may not get another effort: it would cost the prompt cache, or an organization set the one it has. Null where it may. */
async function heldFor($: EngineInterface, live: Live, setup: Setup, model: string): Promise<'cache' | 'managed' | null> {
  const family = setup.reg.family(model)
  const id = setup.runsAs(setup.reg.has(model) ? idOf(live, setup, model) : model)
  if (!family || (id ? hasOneEffort(id, family) : setup.input.isCloud) || truthy(await $.env.get('CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS'))) return 'cache'
  return isManaged(live, setup, id, model) ? 'managed' : null
}

/** Whether the turn's prompt was sorted as ordinary work. Where session_routing asked, its answer counts, and else the same question is asked here. That then names the
 *  model that the last prompt was sorted to as the one the conversation is on, since a prompt that goes on with ordinary work is ordinary too. */
async function isOrdinary($: EngineInterface, live: Live, setup: Setup, signal: AbortSignal): Promise<boolean> {
  const { turn, turn: { asks, args } } = live
  const own = setup.reg.family(setup.input.sessionModel)
  if (!own || !asks?.trim()) return false
  const [choices, was] = [choicesOf(setup), live.sortedTo ?? own]
  live.sortedTo = own
  if (turn.sorted === undefined) {
    if (!choices.length || setup.isClosed(SORTER) || await isPlanning($)) return false
    const read = await $.session.messages()
    const rows = Array.isArray(read) ? read : []
    const from = answersIn(rows).length ? was : null
    await sort($, live, setup, { asks, last: from ? await lastAnswer($, rows) : '', own, from, least: null, words: '' }, signal)
  }
  const to = goesTo(setup, choices, own, turn.sorted ?? null, args ?? asks)
  if (live.turn === turn) live.sortedTo = to
  return setup.reg.stronger(judgeOf(choices, own), to)
}

/** Whether ultracode is on, or its word is in the prompt. */
async function hasUltra($: EngineInterface, { asks = '' }: Turn): Promise<boolean> {
  const told = await $.session.messages({ as: 'api' })
  return /\bultracode\b/i.test(asks) || isUltra(told.flatMap(({ content }) => content.map(({ text }) => (typeof text === 'string' ? text : ''))))
}

/** Whether the request that is to go out as `at` goes out at medium. */
async function isEased($: EngineInterface, live: Live, turn: Turn, e: TurnStepInput, at: TurnStepInput, signal: AbortSignal): Promise<boolean> {
  if (turn.chosen !== 'no' || turn.isNamed || turn.isStopped || e.effort !== turn.began) return false
  if (turn.isPicked === undefined) { // also in a session at medium, since a change shows only beside what was there before
    const rows = await $.session.messages({ last: ROWS })
    if (!Array.isArray(rows)) return false // another mod keeps them
    live.pick = pickOf(live, rows, e)
    turn.isPicked = live.pick.isTheirs
  }
  if (turn.isPicked || !above(at.effort as string, EASED)) return false
  const { setup } = await look($, live)
  if (await heldFor($, live, setup, at.model)) return false
  turn.isOrdinary ??= !await hasUltra($, turn) && await isOrdinary($, live, setup, signal)
  return turn.isOrdinary
}

/** `next` for the requests that go out for `e`. None is changed after an answer that a safety classifier stopped: where the next is stopped too, Claude Code goes on with
 *  an older model at the effort of that request (measured on 2.1.358). */
export function eased($: EngineInterface, live: Live, e: TurnStepInput, next: Sends): Sends {
  const { mode, promptEffort } = switches(live)
  if (mode === 'off' || promptEffort !== 'on' || !isPersons(live)) return next
  const { turn } = live
  turn.began ??= e.effort
  const sends = async function* (at: TurnStepInput): AsyncGenerator<any, TurnStepResult, unknown> {
    const isLower = await isEased($, live, turn, e, at, next.signal).catch(() => false)
    const done = yield* next(isLower ? { ...at, effort: EASED } as TurnStepInput : at)
    if (done.stopReason === 'refusal') turn.isStopped = true
    return done
  }
  return Object.assign(sends, { signal: next.signal }) as unknown as Sends
}

/** How the option stands for this conversation, in a line for the person, null where it is off. It changes nothing of what counts for the next prompt. */
export async function easeOf($: EngineInterface, live: Live, setup: Setup): Promise<string | null> {
  const { mode, promptEffort } = switches(live)
  if (mode === 'off' || promptEffort !== 'on') return null
  const model = setup.input.sessionModel ?? ''
  const [effort, read] = [ownEffort(live, setup, model), await $.session.messages({ last: ROWS })]
  const { isTheirs } = pickOf(live, Array.isArray(read) ? read : [], { model, effort })
  const held = !isPersons(live) ? 'agent' : isTheirs ? 'theirs' : isEffort(effort) && !above(effort, EASED) ? 'low' : await heldFor($, live, setup, model)
  return easeText(setup, held, effort)
}
