// The pane in the desktop app, VS Code and the phone: the count, the map, what needs the person, and a card for each agent.
import type { Elements, RenderChildren, RenderElement } from 'claude-code'
import { ALL, counts, countPart, ESTIMATES, isOff, isUnfolded, moreOf, NO_AGENTS, notices, resting, sessionParts, timeOf } from './facts'
import type { Shown } from './facts'
import { costOf, endOf, modelOf, routeOf } from './ladder'
import type { Agent } from './ladder'
import { listOf, mostOf, sightOf, whenOf, within } from './list'
import type { Group } from './list'
import type { Look } from './looks/look'
import { sceneOf } from './looks/scene'
import { dot, foldMark, held, joined, modelName, stateColor, stateOf, textOf } from './marks'
import type { Part } from './marks'
import { effortPart, line, whyParts } from './parts'

type Surface = Exclude<keyof Elements, 'terminal'>
type Kit = Elements[Surface]

const [CELL, MOST, LEAST, STEP] = [8, 2000, 220, 20] // pixels: a column, about, and the widths the map is drawn for
// Columns: at each side of the pane, with fewer than these a name gets its card's whole width, and with fewer than these no words are held together.
// No app counts below 20, and VS Code's side bar can be narrower still.
const [PADDING, NARROW, TINY] = [1, 40, 24]
const RECENT_MS = 2_000 // for as long a change of an agent's state is new
const [LOW, FEW] = [20, 3] // in a pane with fewer rows than this the agents come before the map, with so many of those that are over
const TIGHT = 0.3 // of a row. VS Code draws no step this small under its name

/** The parts of a line with no words held together where the pane is too narrow for them: a browser would break those anywhere, also before the comma after
 *  them. A dot stays with its word. */
const loosened = (parts: readonly Part[], isTiny: boolean): Part[] => parts.map(part => (isTiny ? { ...part, text: part.text.replace(/\u00a0(?!·)/g, ' ') } : part))

/** A model's mark, for beside its name: a reader that can't see it has the name. */
export const modelMark = (kit: Kit, look: Look, model: string): RenderElement => kit.Svg({ ...look.modelIcon(model), alt: '' })

/** An agent: its name, time and cost, and under them what it runs on and why. In a narrow pane the time and the cost end that second line,
 *  since in columns of their own they would leave the name no room. VS Code wraps a row that doesn't say `nowrap`, which would put
 *  each mark on a line of its own over a long text, and lets a text that stands in a row itself be no narrower than its longest word. A low pane
 *  has the reason and the effort only once the agent is unfolded, since with them hardly one agent was in sight. */
function agentCard(kit: Kit, agent: Agent, shown: Shown, columns: number, isLow: boolean): RenderElement {
  const [isNarrow, isTiny, isOpen] = [columns < NARROW, columns < TINY, isUnfolded(agent, shown)]
  const route = routeOf(shown.view, agent)
  const [model, state] = [modelOf(agent, route), stateOf(agent.status)]
  const [color, isPlain] = [stateColor(state), state === 'done' || state === 'working'] // these two are told by their mark alone
  const small = (children: RenderChildren, look: { dimColor?: true; color?: string; weight?: 'medium' | 'semibold' } = {}): RenderElement => kit.Text({ size: 'footnote', tabular: true, ...look, children })
  const figure = (width: number, text: string, look?: { dimColor: true }): RenderElement => kit.Box({ width, flexShrink: 0, justifyContent: 'flex-end', children: small(text || ' ', look) })
  const isBrief = isLow && !isOpen && !!model
  const [time, cost] = [timeOf(agent, shown.board?.now).replace(isBrief ? /(?<=m)\s\d+s$/ : /$^/, ''), costOf(agent)]
  // The words of an effort, a time and a cost wrap as one, where a line has room for them.
  const apart = [isBrief ? '' : textOf(effortPart(agent.effort ?? route?.effort, 'app')), ...(isNarrow ? [time, cost] : [])].filter(Boolean).map(text => [{ text: isTiny ? text.replaceAll('\u00a0', ' ') : held(text, 'app') }])
  const why = textOf(joined([isBrief ? [] : whyParts(route, 'app', model), ...apart], 'app'))
  return kit.Box({ key: `card-${agent.id}`, borderStyle: 'round', borderColor: 'promptBorder', paddingX: 1, paddingY: TIGHT, columnGap: 1, flexWrap: 'nowrap', ...(isTiny ? { flexDirection: 'column' as const } : {}), hover: { backgroundColor: 'userMessageBackground' }, children: [
    kit.Svg({ ...shown.look.stateIcon(state, model), alt: isPlain ? state : '' }),
    kit.Box({ flexDirection: 'column', flexGrow: 1, flexShrink: 1, children: [
      kit.Box({ alignItems: 'center', flexWrap: isTiny ? 'wrap' : 'nowrap', children: [
        kit.Box({ flexDirection: 'column', flexGrow: 1, flexShrink: 1, children: kit.Text({ weight: 'semibold', wrap: 'wrap', children: agent.name }) }),
        ...(isPlain ? [] : [kit.Box({ paddingLeft: isTiny ? 0 : 1, paddingRight: isNarrow ? 0 : 1, flexShrink: 0, children: small(state, { weight: 'semibold', ...(color ? { color } : { dimColor: true }) }) })]),
        ...(isNarrow ? [] : [figure(7, time, { dimColor: true }), figure(8, cost)]),
      ] }),
      ...(model ? [kit.Box({ alignItems: 'flex-start', columnGap: 0.6, flexWrap: 'nowrap', children: [modelMark(kit, shown.look, model), kit.Box({ flexDirection: 'column', flexShrink: 1, children: kit.Text({ size: 'footnote', wrap: 'wrap', children: [
        small(modelName(model), { weight: 'medium' }), ...(why ? [small(dot('app').text + why, { dimColor: true })] : []),
      ] }) })] })] : why ? [kit.Text({ size: 'footnote', dimColor: true, wrap: 'wrap', children: why })] : []),
      ...(isOpen ? moreOf(agent, shown) : []).map(text => kit.Text({ size: 'footnote', dimColor: true, wrap: 'wrap', children: text })),
    ] }),
  ] })
}

/** An agent as the look's own row shows it, in one line until a press unfolds it. */
function agentRow(kit: Kit, agent: Agent, shown: Shown, columns: number, draw: NonNullable<Look['appRow']>): RenderElement {
  const route = routeOf(shown.view, agent)
  const [model, state, now] = [modelOf(agent, route), stateOf(agent.status), shown.now ?? 0]
  const isNew = (at: number | undefined): boolean => at !== undefined && now >= at && now - at < RECENT_MS
  const was = state === 'working' ? (isNew(agent.started) ? 'none' as const : undefined) : isNew(endOf(agent)) ? 'working' as const : undefined
  const isQuiet = state === 'done' || !!shown.seen?.includes(sightOf(agent))
  const row = draw(kit, { name: agent.name, state, ...(model ? { model } : {}), ...(was ? { was } : {}), time: timeOf(agent, shown.board?.now), cost: costOf(agent), isQuiet }, columns)
  const why = textOf(joined([whyParts(route, 'app', model), effortPart(agent.effort ?? route?.effort, 'app')], 'app'))
  const more = isUnfolded(agent, shown) ? [why, ...moreOf(agent, shown)].filter(Boolean) : []
  return kit.Box({ key: `card-${agent.id}`, flexDirection: 'column', hover: { backgroundColor: 'userMessageBackground' }, children: [row, ...(isUnfolded(agent, shown) ? [
    kit.Box({ flexDirection: 'column', paddingLeft: 1, paddingY: TIGHT, children: [kit.Text({ weight: 'semibold', wrap: 'wrap', children: agent.name }), ...more.map(text => kit.Text({ size: 'footnote', dimColor: true, wrap: 'wrap', children: text }))] }),
  ] : [])] })
}

const OPENED = 100 // the cards of an open group

/** The agents, each with more to say: those at work, the failed and the stopped until the person has seen them, the latest of the others, and the
 *  rest by when they ended. The desktop app makes a whole card the button for it; the others draw only a button's label, so there one button opens
 *  them all. */
function cards(kit: Kit, shown: Shown, surface: Surface, columns: number, isLow: boolean): RenderElement {
  const { acts, unfolded, open, gone = [], board, now } = shown
  const { working, trouble, ended, groups } = listOf(shown, isLow ? FEW : mostOf(shown))
  const draw = (agent: Agent): RenderElement => {
    const { appRow } = shown.look
    const card = appRow && columns >= NARROW ? agentRow(kit, agent, shown, columns, appRow) : agentCard(kit, agent, shown, columns, isLow)
    return surface === 'desktop' ? kit.Button({ key: `agent-${agent.id}`, plain: true, onPress: () => acts.unfold(agent.id), children: card }) : card
  }
  const drawGroup = (group: Group): RenderElement[] => {
    const isOpen = open === group.key
    const agents = isOpen ? within(group, gone, now ?? board?.now ?? 0).slice(0, OPENED) : []
    const more = isOpen ? group.count - agents.length : 0
    const label = [`${whenOf(group)}: ${group.states.map(({ state, count }) => `${count} ${state}`).join(', ')}`, columns < NARROW ? '' : group.cost].filter(Boolean).join(', ')
    return [kit.Button({ key: group.key, label: `${foldMark(isOpen, 'app')} ${label}`, onPress: () => acts.open(group.key) }), ...agents.map(draw),
      ...(more > 0 ? [kit.Text({ size: 'footnote', dimColor: true, children: `${more} more, without a line of their own` })] : [])]
  }
  const head = (title: string, ...buttons: RenderElement[]): RenderElement => kit.Box({ justifyContent: 'space-between', alignItems: 'center', columnGap: 'md', children: [kit.Text({ weight: 'semibold', children: title }),
    ...(buttons.length > 1 ? [kit.Box({ columnGap: 'sm', flexShrink: 0, children: buttons })] : buttons)] })
  const details = surface === 'desktop' ? [] : [kit.Button({ key: 'details', label: unfolded === ALL ? 'Hide details' : 'Show details', onPress: () => acts.unfold(ALL) })]
  const seen = kit.Button({ key: 'seen', label: 'Seen', onPress: () => acts.putAway(trouble.map(sightOf)) })
  const isParted = trouble.length > 0 && groups.length > 0
  const isFirst = isParted && !working.length // then no other heading has room for the details
  const section = (...children: RenderElement[]): RenderElement[] => (children.length ? [kit.Box({ flexDirection: 'column', rowGap: TIGHT, children })] : [])
  return kit.Box({ flexDirection: 'column', rowGap: 'md', children: [
    ...section(...(surface === 'desktop' || isFirst ? [] : [head('Agents', ...details)]), ...[...working, ...(isParted ? [] : [...trouble, ...ended])].map(draw)),
    ...(isParted ? section(head('Failed or stopped', ...(isFirst ? details : []), seen), ...trouble.map(draw)) : []),
    ...section(...(isParted ? ended : []).map(draw), ...groups.flatMap(drawGroup)),
  ] })
}

export function appPane(kit: Kit, shown: Shown, surface: Surface, columns = 48, rows = Infinity): RenderElement {
  const { board } = shown
  const agents = board?.agents ?? []
  const scene = sceneOf(shown)
  const [spent, rests] = [scene.cost, resting(shown)]
  const width = Math.round(Math.min(MOST, Math.max(LEAST, (columns - 2 * PADDING) * CELL)) / STEP) * STEP
  const said = notices(shown)
  const hasAgents = agents.length > 0 || !!board?.past?.length
  const isLow = hasAgents && rows < LOW
  const counted = kit.Box({ justifyContent: 'space-between', alignItems: 'flex-end', columnGap: 'md', flexWrap: 'nowrap', children: [
    kit.Text({ size: 'heading', weight: 'semibold', children: agents.length ? loosened(joined(counts(agents, board?.past).map(({ state, count }) => countPart(state, count, 'app')), 'app'), columns < TINY).map(({ text, color, dim }) =>
      kit.Text({ ...(color ? { color } : {}), ...(dim ? { dimColor: true } : {}), children: text })) : 'No agents yet' }),
    ...(spent ? [kit.Box({ flexShrink: 0, children: kit.Text({ size: 'heading', weight: 'semibold', tabular: true, children: spent }) })] : []),
  ] })
  const session = kit.Box({ justifyContent: 'space-between', alignItems: 'center', columnGap: 'md', rowGap: TIGHT, flexWrap: 'wrap', children: [
    kit.Box({ flexDirection: 'column', width: 20, flexGrow: 1, flexShrink: 1, children: line(kit, loosened(sessionParts(shown), columns < TINY), 'wrap') }),
    kit.Button({ key: 'route', label: isOff(shown) ? 'Turn routing on' : 'Turn routing off', ...(isOff(shown) ? { variant: 'primary' as const } : {}), onPress: () => shown.acts.route(isOff(shown) ? 'auto' : 'off') }),
    kit.Button({ key: 'look', label: `Look: ${shown.look.name}`, onPress: shown.acts.look }),
  ] })
  const picture = shown.look.app(kit, scene, width)
  const map = picture ? [picture] : []
  const needs = said.length ? [kit.Box({ borderStyle: 'round', borderColor: 'warning', paddingX: 1, paddingY: TIGHT, columnGap: 'md', rowGap: TIGHT, flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', children: [
    kit.Box({ flexDirection: 'column', flexShrink: 1, children: said.map(text => kit.Text({ wrap: 'wrap', children: text })) }),
    ...(rests.length ? [kit.Button({ key: 'retry', label: `Retry ${rests.join(', ')}`, onPress: shown.acts.retry })] : []),
  ] })] : []
  const list = hasAgents ? [cards(kit, shown, surface, columns, isLow)] : isOff(shown) || board?.blocked ? [] : [kit.Text({ dimColor: true, wrap: 'wrap', children: NO_AGENTS })]
  const hasSums = hasAgents && !!picture && !!shown.look.hasAppSums
  const top = kit.Box({ flexDirection: 'column', rowGap: TIGHT, children: [...(hasSums ? [] : [counted]), session] })
  return kit.Box({ flexDirection: 'column', rowGap: 'md', paddingX: PADDING, paddingY: 0.5, children: [
    ...(isLow ? [counted, ...needs, ...list, session, ...map] : [top, ...map, ...needs, ...list]),
    ...(spent ? [kit.Text({ size: 'caption', dimColor: true, children: ESTIMATES })] : []),
  ] })
}
