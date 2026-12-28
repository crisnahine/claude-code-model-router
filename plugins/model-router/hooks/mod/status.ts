// What the session shows of its routing: the status line and what the pane draws from, and the policy the route skill reads.
import type { EngineInterface } from 'claude-code'
import type { Call } from '../core/call'
import { PRECEDENCE } from '../core/lists'
import { ROLE_AGENTS, type Around } from '../core/notes'
import { goneText, policyText } from '../core/report'
import { running } from '../core/session'
import type { Running } from '../core/session'
import type { Setup } from '../core/setup'
import { isDict, plain, unmarked } from '../core/text'
import { statusParts } from '../view/facts'
import type { Board } from '../view/ladder'
import { textOf } from '../view/marks'
import { blockOf, rungsOf } from '../view/why'
import { PANE, publish, snapshot } from './board'
import type { Desk } from './board'
import { noteChange } from './effort'
import { aroundOf, idOf, look, offerOf, ownEffort, ownOf, saidOf, sceneOf, shownEffort, staysOf } from './live'
import type { Live } from './live'
import { saves } from './storage'

const NOTICED = { plugin: 'model-router', key: 'noticed' } as const
const GONE_TOLD = 'gone-told' // in the store: the options that are gone of which the person was told
const TICK_MS = 1000
const WATCH_MS = 2000

type Standing = { setup: Setup; about: ReturnType<typeof aroundOf>; running: Running | null; on: string | null; isSeen: boolean; rungs: ReturnType<typeof rungsOf>; blocked: ReturnType<typeof blockOf> }
/** The routing and the main conversation's setup as they stand. `on` is the model the conversation runs on where that isn't the session's own. `isSeen`: a request
 *  showed the effort, which is an estimate before, and after the person changed it. */
export async function standingOf($: EngineInterface, live: Live): Promise<Standing> {
  const { setup, world, marks, now } = await look($, live)
  const { sessionModel: model } = setup.input
  const effort = live.isShown || !model ? shownEffort(live, setup) : ownEffort(live, setup, model)
  const about = aroundOf(live, world)
  return { setup, about, on: staysOf(live, setup) && live.book.stay!.on, running: model ? running(setup, model, effort) ?? { model: plain(model), effort, recommended: true } : null, isSeen: live.isShown, rungs: rungsOf(setup, about, marks, now), blocked: blockOf(setup, about, marks, now) }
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
 *  line under an app's prompt, so the clock ends within a minute once nothing draws the pane or nothing works. */
export function again($: EngineInterface, desk: Desk): void {
  if (desk.isTicking) return
  desk.isTicking = true
  $.clock.after(TICK_MS, () => {
    desk.isTicking = false
    const last = desk.sent.board
    void snapshot($, desk).then(board => {
      if (board?.now !== undefined && desk.sent.board === last) again($, desk) // the same board draws nothing, so no drawing asks for the next beat
      return pin($, desk, board)
    }).catch(() => {})
  })
}

/** Whether Claude Code's own setting asks for less motion, by the highest file that has it. */
const asksForLess = ({ seen }: Live): boolean => PRECEDENCE.map(source => seen.settings[source]).map(file => (isDict(file) ? file.prefersReducedMotion : undefined)).find(value => typeof value === 'boolean') === true

/** Whether an app opened the session again and nothing told its effort since. The app tells of it nowhere then, so any level would be a guess. */
async function isUntold($: EngineInterface, live: Live, surfaces: readonly string[]): Promise<boolean> {
  if (surfaces.includes('terminal') || (live.effort ?? live.own ?? live.logo ?? live.typed)) return false
  try {
    const rows = await $.session.messages({ last: 2 })
    return Array.isArray(rows) && rows.some(({ role }) => role === 'assistant')
  } catch {
    return false
  }
}

async function draw($: EngineInterface, live: Live, desk: Desk): Promise<void> {
  const { setup, running, on, rungs, blocked } = await standingOf($, live)
  const { sessionModel, options: { cap, floor, floorIgnored } } = setup.input
  desk.model = sessionModel
  const surfaces = await $.session.surfaces()
  const effort = await isUntold($, live, surfaces) ? null : running?.effort ?? null
  const board = await publish($, desk, { cap, floor, floorIgnored, session: { model: running?.model ?? null, effort }, on: on && idOf(live, setup, on), rungs, blocked, isStill: asksForLess(live) })
  await pin($, desk, board)
  if (surfaces.includes('desktop')) watchModel($, live, desk)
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

/** Draws the status anew where the session is on another model than the one drawn. It ends once the pane is closed, and a drawing begins it again. */
async function lookAtModel($: EngineInterface, live: Live, desk: Desk): Promise<void> {
  if (!(await $.ui.panes()).some(({ id }) => id === PANE)) return
  watchModel($, live, desk)
  if (ownOf(live, await $.session.model()) === desk.model) return
  noteChange($, live)
  refresh($, live, desk)
}

/** Looks at the session's model every two seconds while the pane is open in the desktop app: no event there tells the mod of a typed /model.
 *  The app can show a pane from its own memory with no `ui.render`, as where `/model-router view` opens it again, so `draw` begins it too. */
export function watchModel($: EngineInterface, live: Live, desk: Desk): void {
  if (desk.isWatching) return
  desk.isWatching = true
  $.clock.after(WATCH_MS, () => {
    desk.isWatching = false
    void lookAtModel($, live, desk).catch(() => {})
  })
}

/** Shows the person each line once in a session, which a reload of the mod starts over. */
export async function notice($: EngineInterface, live: Live, lines: readonly string[]): Promise<void> {
  const seen = await $.state.get(NOTICED).then(({ value }) => value?.lines ?? [], (): string[] => [])
  const fresh = lines.filter(line => !seen.includes(line) && !live.noticed.has(line)) // the second where two come at once
  for (const line of fresh) live.noticed.add(line)
  if (!fresh.length) return
  for (const line of fresh) $.ui.log(unmarked(line))
  await $.state.set(NOTICED, { lines: [...seen, ...fresh] }).catch(() => {})
}

/** Tells whoever had turned on an option that is gone, once for each. */
export async function tellGone($: EngineInterface, live: Live): Promise<void> {
  const gone = goneText(live.options)
  if (!gone.size) return
  const told = await $.store.get(GONE_TOLD).then((names): string[] => (Array.isArray(names) ? names : []))
  const names = [...gone.keys()].filter(name => !told.includes(name))
  if (!names.length) return
  await notice($, live, names.map(name => gone.get(name)!))
  await saves(() => $.store.set(GONE_TOLD, [...told, ...names]))
}

/** A call of the main conversation as it would be made now. */
export function dryCall({ define, ...around }: Around, agent: string, toolInput: Call['toolInput'] = {}): Call {
  return { ...around, agent, toolInput: { subagent_type: agent, prompt: '', description: '', ...toolInput }, definition: define(agent), kind: 'subagent', last: null }
}

/** The routing as it stands here. */
export async function policyOf($: EngineInterface, live: Live): Promise<string> {
  const names = ['general-purpose', 'Explore', ...ROLE_AGENTS].filter(agent => offerOf(live, agent))
  const { setup, around } = await sceneOf($, live, names)
  return saidOf(live, setup, policyText(setup, around, [...new Set([...names, ...setup.reg.data.rules.keys()])].map(agent => dryCall(around, agent))))
}
