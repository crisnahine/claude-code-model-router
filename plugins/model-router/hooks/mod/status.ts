// What the session shows of its routing: the status line and what the view draws from, and the policy the route skill reads.
import type { EngineInterface } from 'claude-code'
import type { Call } from '../core/call'
import type { Around } from '../core/notes'
import { policyText } from '../core/report'
import { running } from '../core/session'
import type { Running } from '../core/session'
import type { Setup } from '../core/setup'
import { statusParts } from '../view/facts'
import type { Board } from '../view/ladder'
import { textOf } from '../view/marks'
import { rungsOf } from '../view/why'
import { publish } from './board'
import type { Desk } from './board'
import { startsAt } from './check'
import { look, OWN, sceneOf } from './live'
import type { Live } from './live'

export type Standing = { setup: Setup; running: Running | null; isSeen: boolean; rungs: ReturnType<typeof rungsOf> }
/** The routing and the main conversation's setup as they stand. `isSeen`: a request showed the effort, which is an estimate before. */
export async function standingOf($: EngineInterface, live: Live): Promise<Standing> {
  const { setup, marks, now } = await look($, live)
  const { options, sessionModel: model } = setup.input
  const isSeen = live.count > 0
  const effort = isSeen || !model ? live.effort : startsAt(live, setup, model).effort
  return { setup, running: model ? running(setup, model, effort) : null, isSeen, rungs: rungsOf(setup, marks, now) }
}

/** An app shows one line of a plugin's under its prompt. A terminal shows the same as a warning, so there the line is drawn instead. */
async function pin($: EngineInterface, desk: Desk, board: Board | undefined): Promise<void> {
  const surfaces = await $.session.surfaces()
  const text = board && surfaces.length && !surfaces.includes('terminal') ? textOf(statusParts(board, 'app')) : undefined
  if (text === desk.pinned) return
  $.ui.status(text)
  desk.pinned = text
}

async function draw($: EngineInterface, live: Live, desk: Desk): Promise<void> {
  const { setup, running, rungs } = await standingOf($, live)
  const { cap, floor } = setup.input.options
  const board = await publish($, desk, { cap, floor, session: { model: running?.model ?? null, effort: running?.effort ?? null }, rungs })
  await pin($, desk, board)
}

async function drawAll($: EngineInterface, live: Live, desk: Desk): Promise<void> {
  try {
    while (desk.drawing === 'again') {
      desk.drawing = 'once'
      await draw($, live, desk).catch(() => {})
    }
  } finally {
    desk.drawing = undefined
  }
}

/** Draws the status anew once the calling hook has returned, one at a time. Nothing waits on it, and it never throws. */
export function refresh($: EngineInterface, live: Live, desk: Desk): void {
  if (!live.isInteractive) return
  const isUnderWay = !!desk.drawing
  desk.drawing = 'again'
  if (isUnderWay) return
  try {
    $.clock.after(0, () => { void drawAll($, live, desk) })
  } catch {
    desk.drawing = undefined
  }
}

/** A call of the main conversation as it would be made now. */
export function dryCall({ define, ...around }: Around, agent: string, toolInput: Call['toolInput'] = {}): Call {
  return { ...around, agent, toolInput: { subagent_type: agent, prompt: '', description: '', ...toolInput }, definition: define(agent), kind: 'subagent', last: null }
}

/** The routing as it stands here. */
export async function policyOf($: EngineInterface, live: Live): Promise<string> {
  const { setup, around } = await sceneOf($, live, OWN)
  const ruled = [...setup.reg.data.rules.keys()]
  return policyText(setup, [...new Set(['general-purpose', ...OWN, ...ruled])].map(agent => dryCall(around, agent)))
}

/** What the route skill reads beside its prompt, under the line its text names. */
export async function routeFacts($: EngineInterface, live: Live): Promise<string> {
  return `Model Router's policy here:\n\n${await policyOf($, live)}`
}
