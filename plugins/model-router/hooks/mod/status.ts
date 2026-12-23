// What the session shows of its routing: the status line and what the view draws from, and the policy the route skill reads.
import type { EngineInterface } from 'claude-code'
import type { Call } from '../core/call'
import type { Around } from '../core/notes'
import { policyText, statusLine } from '../core/report'
import { running } from '../core/session'
import type { Running } from '../core/session'
import type { Setup } from '../core/setup'
import { startsAt } from './check'
import { look, OWN, sceneOf } from './live'
import type { Live } from './live'
import { publish } from './view'
import type { Desk } from './view'

const SHOWN = 50 // the newest calls the view gets

export type Standing = { setup: Setup; line: string; running: Running | null; isSeen: boolean }
/** The routing and the main conversation's setup as they stand. `isSeen`: a request showed the effort, which is an estimate before. */
export async function standingOf($: EngineInterface, live: Live): Promise<Standing> {
  const { setup } = await look($, live)
  const { options, sessionModel: model } = setup.input
  const isSeen = live.count > 0
  const effort = isSeen || !model ? live.effort : startsAt(live, setup, model).effort
  return { setup, line: statusLine(options, options.mode !== options.savedMode, live.book.tally), running: model ? running(setup, model, effort) : null, isSeen }
}

async function draw($: EngineInterface, live: Live, desk: Desk): Promise<void> {
  const { setup, line, running } = await standingOf($, live)
  $.ui.status(line)
  const { cap, floor } = setup.input.options
  await publish($, desk, { cap, floor, session: { model: running?.model ?? null, effort: running?.effort ?? null }, routes: [...desk.routes].slice(-SHOWN) })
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
