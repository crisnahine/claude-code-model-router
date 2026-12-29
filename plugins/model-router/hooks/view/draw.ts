// The hooks' own side of each drawing: what is read for it, and what stands where nothing can be drawn.
import type { EngineInterface, RenderElement, RenderInput } from 'claude-code'
import { inOrder, named, terminalAnswer } from './answers'
import { appPane, modelMark } from './app'
import { statusParts } from './facts'
import type { Acts } from './facts'
import { modelOf, routeOf, runsOn } from './ladder'
import type { Routes } from './ladder'
import { goneRoutes } from './list'
import type { Look } from './looks/look'
import { sceneOf } from './looks/scene'
import { chip, dot, line, plainName, rowsOf, sign, size, textOf } from './marks'
import type { Manner } from './marks'
import { callParts } from './parts'
import { signIcon } from './svg'
import { terminalPane } from './terminal'

const ROUTES = { plugin: 'model-router', key: 'routes' } as const
const BOARD = { plugin: 'model-router', key: 'board' } as const
const GONE = { plugin: 'model-router', key: 'gone' } as const
const UNFOLDED = { plugin: 'model-router', key: 'unfolded' } as const

/** Whether a screen reader reads the terminal. The person can turn that on at any time, so it is read for each drawing. */
export async function isSpoken($: EngineInterface): Promise<boolean> {
  return $.session.info().then(({ isScreenReader }) => !!isScreenReader, () => false)
}

/** How a surface is drawn. */
async function mannerOf($: EngineInterface, surface: string | undefined, view: Pick<Routes, 'plain'> | undefined): Promise<Manner> {
  if (surface !== undefined && surface !== 'terminal') return 'app'
  return await isSpoken($) ? 'spoken' : view?.plain ? 'plain' : 'bars'
}

/** An Agent call's own row with the line under it that says where the call went; the row alone when no route is known. */
export async function drawCall($: EngineInterface, e: RenderInput<'ToolUse'>, row: RenderElement, look: Look): Promise<RenderElement> {
  const view = (await $.state.get(ROUTES)).value
  const route = view?.routes[e.props.tool_use_id]
  const parts = callParts(route, await mannerOf($, e.surface, view))
  if (!parts.length) return row
  const kit = $.ui.resolve(e)
  const said = line(kit, parts, 'wrap')
  // A phone draws the line as one quiet row, which a picture would break up.
  const marked = e.surface === 'desktop' || e.surface === 'vscode' ? [modelMark($.ui.resolve(e as typeof e & { surface: 'vscode' }), look, runsOn(route)!), kit.Box({ flexDirection: 'column', flexShrink: 1, children: said })] : [said]
  return kit.Box({ flexDirection: 'column', children: [row, kit.Box({ paddingLeft: 2, columnGap: 'xs', alignItems: 'flex-start', flexWrap: 'nowrap', children: marked })] })
}

export async function drawPane($: EngineInterface, e: RenderInput<'Pane'>, acts: Acts, again: () => void, look: Look): Promise<RenderElement> {
  const [{ value: view }, { value: board }, { value: unfolded }] = await Promise.all([$.state.get(ROUTES), $.state.get(BOARD), $.state.get(UNFOLDED)])
  const manner = await mannerOf($, e.surface, view)
  // The clock would have a screen reader read the pane out each second.
  if (board?.now !== undefined && manner !== 'spoken') again()
  // A minimized pane of the desktop app is read at a glance, and a click may not reach it.
  if (e.props.placement === 'widget') return line($.ui.resolve(e), statusParts(board ?? { agents: [] }, manner), 'wrap')
  // Only an open group lists agents that have no row on the board, and only a look over time draws them.
  const gone = unfolded?.group || look.isOverTime ? (await $.state.get(GONE)).value ?? [] : []
  const routes = gone.length && view ? { ...view, routes: { ...goneRoutes(gone), ...view.routes } } : view
  const shown = { view: routes, board, gone, unfolded: unfolded?.id, open: unfolded?.group, seen: unfolded?.seen, now: Date.now(), manner, look, acts }
  const columns = e.props.bodyColumns ?? e.viewport?.columns
  if (e.surface !== 'terminal') return appPane($.ui.resolve(e as typeof e & { surface: 'desktop' }), shown, e.surface, columns, e.props.scroll?.bodyRows)
  // For a screen reader Claude Code always prints every row of the pane, whatever room it has.
  const rows = manner === 'spoken' ? Infinity : e.props.scroll?.bodyRows
  return terminalPane($.ui.resolve(e as typeof e & { surface: 'terminal' }), shown, columns, rows)
}

const SPOKEN = /^model-router: / // Claude Code puts the plugin's name before what a command answers
const ASIDE = 4 // the columns Claude Code keeps free beside a status line
const ONE_LINE = /^[^|\n].*(?=\n[^|\n-])/gm // a line of text over another, which Markdown would run into one

/** What /model-router answered. An app draws it as Markdown, and JSON there needs a code block to keep its indents. A terminal keeps
 *  Claude Code's own drawing of JSON, and each keeps that of an error. */
export async function drawAnswer($: EngineInterface, e: RenderInput<'CommandOutput'>): Promise<RenderElement | undefined> {
  const text = e.props.text.replace(SPOKEN, '')
  const isJson = text.startsWith('{')
  if (e.props.isErrored || (isJson && e.surface === 'terminal')) return undefined
  if (e.surface !== 'terminal') return $.ui.resolve(e).Markdown({ text: isJson ? `\`\`\`json\n${text}\n\`\`\`` : named(inOrder(text)).replace(ONE_LINE, '$&  ') })
  const view = (await $.state.get(ROUTES)).value
  return terminalAnswer($.ui.resolve(e as RenderInput<'CommandOutput'> & { surface: 'terminal' }), inOrder(text), await mannerOf($, e.surface, view), e.viewport?.columns ?? 80)
}

/** The line under a terminal's prompt, below the person's own. */
export async function drawStatus($: EngineInterface, e: RenderInput<'StatusLine'>, own: RenderElement, look: Look): Promise<RenderElement> {
  const [{ value: view }, { value: board }, { value: unfolded }] = await Promise.all([$.state.get(ROUTES), $.state.get(BOARD), $.state.get(UNFOLDED)])
  const rows = e.props.maxRows - (e.props.text?.split('\n').length ?? 0)
  if (!board || rows <= 0) return own
  const kit = $.ui.resolve(e)
  const manner = await mannerOf($, e.surface, view)
  const gone = look.isOverTime ? (await $.state.get(GONE)).value ?? [] : []
  const mark = look.sign(sceneOf({ view, board, gone, seen: unfolded?.seen, manner }))
  const room = e.props.columns - ASIDE
  const parts = statusParts(board, manner, room - size(mark), some => rowsOf(textOf([...mark, ...some]), room) <= rows)
  return kit.Box({ flexDirection: 'column', children: [...(e.props.text ? [own] : []), line(kit, [...mark, ...parts], 'wrap')] })
}

const KEYS = 'Ctrl+X, Tab, Enter' // the first two bring the keyboard to the button

/** The line above the prompt that opens the pane. In a terminal without fullscreen rendering a click reaches no button, so there it names the keys. No
 *  hotkey stands on it, since a digit would be taken from the prompt. */
export async function drawOffer($: EngineInterface, e: RenderInput<'AbovePrompt'>, isPlain: boolean | undefined, open: () => Promise<unknown>, under: RenderElement): Promise<RenderElement> {
  const kit = $.ui.resolve(e)
  const manner = await mannerOf($, e.surface, isPlain ? { plain: true } : undefined)
  const isTerminal = e.surface === 'terminal'
  const mark = e.surface === 'desktop' || e.surface === 'vscode' ? [$.ui.resolve(e as typeof e & { surface: 'vscode' }).Svg({ source: signIcon(), alt: '', width: 14, height: 17 })] : []
  const drawn = kit.Box({ ...(isTerminal ? { paddingLeft: 2, columnGap: 2 } : { columnGap: 'sm' }), alignItems: 'center', flexWrap: 'wrap', children: [
    ...mark, line(kit, [...sign(manner), { text: 'Model Router', strong: true }]),
    kit.Button({ key: 'view', label: isTerminal ? 'open the pane' : 'Open the pane', autoFocus: true, onPress: open }),
    ...(isTerminal && e.viewport?.isFullscreen === false ? [line(kit, [{ text: KEYS, dim: true }])] : []),
  ] })
  return under.type === 'engine' ? drawn : kit.Box({ flexDirection: 'column', children: [under, drawn] })
}

/** An agent's row in Claude Code's own list, with the model that the pane shows for it before what it does. Claude Code's own field goes on naming the
 *  one it started with where the router moves each of its requests. */
export async function labelled($: EngineInterface, { surface, props: { id, model, lastRequest, label } }: RenderInput<'AgentRow'>): Promise<string> {
  const [{ value: view }, { value: board }] = await Promise.all([$.state.get(ROUTES), $.state.get(BOARD)])
  const agent = board?.agents.find(one => one.id === id)
  const name = (agent && modelOf(agent, routeOf(view, agent))) ?? plainName(lastRequest?.model ?? model)
  if (!name) return label
  const manner = await mannerOf($, surface, view)
  return textOf([...chip(name, manner), dot(manner), { text: label }])
}
