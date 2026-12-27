// The hooks' own side of each drawing: what is read for it, and what stands where nothing can be drawn.
import type { EngineInterface, RenderElement, RenderInput } from 'claude-code'
import { terminalAnswer } from './answers'
import type { Asking } from '../mod/board'
import { appPane, modelMark } from './app'
import { climbLines, statusParts } from './facts'
import type { Acts } from './facts'
import { modelOf, routeOf, runsOn } from './ladder'
import type { Routes } from './ladder'
import { chip, dot, plainName, rowsOf, sign, size, textOf } from './marks'
import type { Look } from './marks'
import { callParts, line } from './parts'
import { terminalPane } from './terminal'

const ROUTES = { plugin: 'model-router', key: 'routes' } as const
const BOARD = { plugin: 'model-router', key: 'board' } as const
const UNFOLDED = { plugin: 'model-router', key: 'unfolded' } as const

/** How a surface is drawn. The person can turn the screen reader mode on at any time, so it is read for each drawing. */
async function lookOf($: EngineInterface, surface: string | undefined, view: Routes | undefined): Promise<Look> {
  if (surface !== undefined && surface !== 'terminal') return 'app'
  const isSpoken = await $.session.info().then(({ isScreenReader }) => !!isScreenReader, () => false)
  return isSpoken ? 'spoken' : view?.plain ? 'plain' : 'bars'
}

/** An Agent call's own row with the line under it that says where the call went; the row alone when no route is known. */
export async function drawCall($: EngineInterface, e: RenderInput<'ToolUse'>, row: RenderElement): Promise<RenderElement> {
  const view = (await $.state.get(ROUTES)).value
  const route = view?.routes[e.props.tool_use_id]
  const parts = callParts(route, await lookOf($, e.surface, view))
  if (!parts.length) return row
  const kit = $.ui.resolve(e)
  const said = line(kit, parts, 'wrap')
  // A phone draws the line as one quiet row, which a picture would break up.
  const marked = e.surface === 'desktop' || e.surface === 'vscode' ? [modelMark($.ui.resolve(e as typeof e & { surface: 'vscode' }), runsOn(route)!), kit.Box({ flexDirection: 'column', flexShrink: 1, children: said })] : [said]
  return kit.Box({ flexDirection: 'column', children: [row, kit.Box({ paddingLeft: 2, columnGap: 'xs', alignItems: 'flex-start', flexWrap: 'nowrap', children: marked })] })
}

export async function drawPane($: EngineInterface, e: RenderInput<'Pane'>, acts: Acts, again: () => void): Promise<RenderElement> {
  const [{ value: view }, { value: board }, { value: unfolded }] = await Promise.all([$.state.get(ROUTES), $.state.get(BOARD), $.state.get(UNFOLDED)])
  const look = await lookOf($, e.surface, view)
  // The clock would have a screen reader read the pane out each second.
  if (board?.now !== undefined && look !== 'spoken') again()
  // A minimized pane of the desktop app is read at a glance, and a click may not reach it.
  if (e.props.placement === 'widget') return line($.ui.resolve(e), statusParts(board ?? { agents: [] }, look), 'wrap')
  const shown = { view, board, unfolded: unfolded?.id, look, acts }
  const columns = e.props.bodyColumns ?? e.viewport?.columns
  if (e.surface !== 'terminal') return appPane($.ui.resolve(e as typeof e & { surface: 'desktop' }), shown, e.surface, columns)
  // For a screen reader Claude Code always prints every row of the pane, whatever room it has.
  const rows = look === 'spoken' ? Infinity : e.props.scroll?.bodyRows
  return terminalPane($.ui.resolve(e as typeof e & { surface: 'terminal' }), shown, columns, rows)
}

const SPOKEN = /^model-router: / // Claude Code puts the plugin's name before what a command answers
const ASIDE = 4 // the columns Claude Code keeps free beside a status line
const ONE_LINE = /^[^|\n].*(?=\n[^|\n-])/gm // a line of text over another, which Markdown would run into one

/** What /model-router answered. An app has a Markdown of its own; JSON and an error stay as Claude Code draws them. */
export async function drawAnswer($: EngineInterface, e: RenderInput<'CommandOutput'>): Promise<RenderElement | undefined> {
  const text = e.props.text.replace(SPOKEN, '')
  if (e.props.isErrored || text.startsWith('{')) return undefined
  const view = (await $.state.get(ROUTES)).value
  if (e.surface !== 'terminal') return $.ui.resolve(e).Markdown({ text: text.replace(ONE_LINE, '$&  ') })
  return terminalAnswer($.ui.resolve(e as RenderInput<'CommandOutput'> & { surface: 'terminal' }), text, await lookOf($, e.surface, view), e.viewport?.columns ?? 80)
}

/** The session check's question, with the ladder over it: the rung the session is on, and the climb to the one that is recommended. */
export async function drawQuestion($: EngineInterface, e: RenderInput<'AskUserQuestion'>, asking: Asking | undefined, dialog: RenderElement): Promise<RenderElement> {
  if (!asking || (e.props.questions[0] as { question?: string } | undefined)?.question !== asking.question) return dialog
  const view = (await $.state.get(ROUTES)).value
  const [kit, look] = [$.ui.resolve(e), await lookOf($, e.surface, view)]
  const lines = climbLines((view?.rungs ?? []).map(({ name }) => name), asking, look)
  if (!lines.length) return dialog // more effort on the same model is no climb
  return kit.Box({ flexDirection: 'column', children: [kit.Box({ flexDirection: 'column', paddingLeft: 1, paddingBottom: 1, children: lines.map(parts => line(kit, parts)) }), dialog] })
}

/** The line under a terminal's prompt, below the person's own. */
export async function drawStatus($: EngineInterface, e: RenderInput<'StatusLine'>, own: RenderElement): Promise<RenderElement> {
  const [{ value: view }, { value: board }] = await Promise.all([$.state.get(ROUTES), $.state.get(BOARD)])
  const rows = e.props.maxRows - (e.props.text?.split('\n').length ?? 0)
  if (!board || rows <= 0) return own
  const kit = $.ui.resolve(e)
  const look = await lookOf($, e.surface, view)
  const mark = sign(look)
  const room = e.props.columns - ASIDE
  const parts = statusParts(board, look, room - size(mark), some => rowsOf(textOf([...mark, ...some]), room) <= rows)
  return kit.Box({ flexDirection: 'column', children: [...(e.props.text ? [own] : []), line(kit, [...mark, ...parts], 'wrap')] })
}

/** An agent's row in Claude Code's own list, with the model that the pane shows for it before what it does. Claude Code's own field goes on naming the
 *  one it started with where the router moves each of its requests. */
export async function labelled($: EngineInterface, { surface, props: { id, model, lastRequest, label } }: RenderInput<'AgentRow'>): Promise<string> {
  const [{ value: view }, { value: board }] = await Promise.all([$.state.get(ROUTES), $.state.get(BOARD)])
  const agent = board?.agents.find(one => one.id === id)
  const name = (agent && modelOf(agent, routeOf(view, agent))) ?? plainName(lastRequest?.model ?? model)
  if (!name) return label
  const look = await lookOf($, surface, view)
  return textOf([...chip(name, look), dot(look), { text: label }])
}
