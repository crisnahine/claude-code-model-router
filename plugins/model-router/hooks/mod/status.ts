// What the session shows of its routing: the status line and what the view draws from, and the policy the route skill reads.
import type { EngineInterface } from 'claude-code'
import type { Call } from '../core/call'
import type { Around } from '../core/notes'
import { policyText } from '../core/report'
import { running } from '../core/session'
import type { Running } from '../core/session'
import type { Setup } from '../core/setup'
import { plain } from '../core/text'
import { statusParts } from '../view/facts'
import type { Board } from '../view/ladder'
import { textOf } from '../view/marks'
import { blockOf, rungsOf } from '../view/why'
import { publish, snapshot } from './board'
import type { Desk } from './board'
import { startsAt } from './check'
import { aroundOf, look, offerOf, OWN, sceneOf } from './live'
import type { Live } from './live'

const TICK_MS = 1000

type Standing = { setup: Setup; about: ReturnType<typeof aroundOf>; running: Running | null; isSeen: boolean; rungs: ReturnType<typeof rungsOf>; blocked: ReturnType<typeof blockOf> }
/** The routing and the main conversation's setup as they stand. `isSeen`: a request showed the effort, which is an estimate before, and after the person changed it. */
export async function standingOf($: EngineInterface, live: Live): Promise<Standing> {
  const { setup, world, marks, now } = await look($, live)
  const { sessionModel: model } = setup.input
  const effort = live.isShown || !model ? live.effort : startsAt(live, setup, model).effort
  const about = aroundOf(live, world)
  return { setup, about, running: model ? running(setup, model, effort) ?? { model: plain(model), effort, recommended: true } : null, isSeen: live.isShown, rungs: rungsOf(setup, about, marks, now), blocked: blockOf(setup, about, marks, now) }
}

/** An app shows one line of a plugin's under its prompt. A terminal shows the same as a warning, so there the line is drawn instead. The
 *  first draw of a load sets it in any case: the one of the version before an update still stands. */
async function pin($: EngineInterface, desk: Desk, board: Board | undefined): Promise<void> {
  if (!board) return // it couldn't be read, so what was drawn stands
  const surfaces = await $.session.surfaces()
  const text = surfaces.length && !surfaces.includes('terminal') ? textOf(statusParts(board, 'app')) : undefined
  if ('pinned' in desk && text === desk.pinned) return
  $.ui.status(text)
  desk.pinned = text
}

/** Reads the agents again in a second. A drawing of an agent at work asks for it, and what is read draws it again, with the
 *  line under an app's prompt, so the clock runs only while the pane is drawn and something works. */
export function again($: EngineInterface, desk: Desk): void {
  if (desk.isTicking) return
  desk.isTicking = true
  $.clock.after(TICK_MS, () => {
    desk.isTicking = false
    void snapshot($, desk).then(board => pin($, desk, board)).catch(() => {})
  })
}

async function draw($: EngineInterface, live: Live, desk: Desk): Promise<void> {
  const { setup, running, rungs, blocked } = await standingOf($, live)
  const { cap, floor } = setup.input.options
  const board = await publish($, desk, { cap, floor, session: { model: running?.model ?? null, effort: running?.effort ?? null }, rungs, blocked })
  await pin($, desk, board)
}

async function drawAll($: EngineInterface, live: Live, desk: Desk): Promise<void> {
  while (desk.drawing === 'again') {
    desk.drawing = 'once'
    await draw($, live, desk).catch(() => {})
  }
  desk.drawing = undefined
}

/** Draws the status anew once the calling hook has returned, one at a time. Nothing waits on it. */
export function refresh($: EngineInterface, live: Live, desk: Desk): void {
  if (!live.isInteractive) return
  const isUnderWay = !!desk.drawing
  desk.drawing = 'again'
  if (!isUnderWay) $.clock.after(0, () => { void drawAll($, live, desk) })
}

/** A call of the main conversation as it would be made now. */
export function dryCall({ define, ...around }: Around, agent: string, toolInput: Call['toolInput'] = {}): Call {
  return { ...around, agent, toolInput: { subagent_type: agent, prompt: '', description: '', ...toolInput }, definition: define(agent), kind: 'subagent', last: null }
}

/** The routing as it stands here. */
export async function policyOf($: EngineInterface, live: Live): Promise<string> {
  const names = ['general-purpose', 'Explore', ...OWN].filter(agent => offerOf(live, agent))
  const { setup, around } = await sceneOf($, live, names)
  return policyText(setup, around, [...new Set([...names, ...setup.reg.data.rules.keys()])].map(agent => dryCall(around, agent)))
}
