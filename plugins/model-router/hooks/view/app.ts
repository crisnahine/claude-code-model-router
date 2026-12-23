// The pane in the desktop app, VS Code and the phone: the count, the map, what needs the person, and a card for each agent.
import type { Elements, RenderChildren, RenderElement } from 'claude-code'
import { ALL, counts, countPart, ESTIMATES, handOff, inOrder, isOff, isUnfolded, moreOf, NO_AGENTS, notices, resting, sessionParts, timeOf, total } from './facts'
import type { Shown } from './facts'
import { ladderOf, modelOf, routeOf } from './ladder'
import type { Agent } from './ladder'
import { joined, modelName, money, stateColor, stateOf, textOf } from './marks'
import { effortPart, line, whyParts } from './parts'
import { mapOf, modelIcon, stateIcon } from './svg'

type Surface = Exclude<keyof Elements, 'terminal'>
type Kit = Elements[Surface]

const [CELL, MOST, LEAST, STEP] = [8, 640, 300, 20] // pixels: a column, and the map's widths
const TIGHT = 0.3 // of a row. VS Code draws no step this small under its name

export const modelMark = (kit: Kit, model: string): RenderElement => kit.Svg({ source: modelIcon(model), alt: modelName(model), width: 14, height: 17 })

/** An agent: its name, time and cost, and under them what it runs on and why. */
function agentCard(kit: Kit, agent: Agent, shown: Shown): RenderElement {
  const route = routeOf(shown.view, agent)
  const [model, state] = [modelOf(agent, route), stateOf(agent.status)]
  const color = stateColor(state)
  const small = (children: RenderChildren, look: { dimColor?: true; color?: string; weight?: 'medium' | 'semibold' } = {}): RenderElement => kit.Text({ size: 'footnote', tabular: true, ...look, children })
  const figure = (width: number, text: string, look?: { dimColor: true }): RenderElement => kit.Box({ width, flexShrink: 0, justifyContent: 'flex-end', children: small(text || ' ', look) })
  const why = textOf(joined([whyParts(route, 'app', model), effortPart(agent.effort ?? route?.effort)], 'app')).replace(/ effort$/, '\u00a0effort') // the two words wrap as one
  return kit.Box({ key: `card-${agent.id}`, borderStyle: 'round', borderColor: 'promptBorder', paddingX: 1, paddingY: TIGHT, columnGap: 1, hover: { backgroundColor: 'userMessageBackground' }, children: [
    kit.Svg({ source: stateIcon(state, model), alt: state, width: 18, height: 18 }),
    kit.Box({ flexDirection: 'column', flexGrow: 1, flexShrink: 1, children: [
      kit.Box({ alignItems: 'center', children: [
        kit.Box({ flexGrow: 1, flexShrink: 1, children: kit.Text({ weight: 'semibold', wrap: 'truncate-end', children: agent.name }) }),
        ...(state === 'done' || state === 'working' ? [] : [kit.Box({ paddingLeft: 1, flexShrink: 0, children: small(state, { weight: 'semibold', ...(color ? { color } : { dimColor: true }) }) })]),
        figure(7, timeOf(agent, shown.board?.now), { dimColor: true }), figure(8, agent.unpriced ? 'no price' : agent.usd ? money(agent.usd) : ''),
      ] }),
      ...(model ? [kit.Box({ columnGap: 0.6, children: [modelMark(kit, model), kit.Text({ size: 'footnote', wrap: 'wrap', children: [
        small(modelName(model), { weight: 'medium' }), ...(why ? [small(` · ${why}`, { dimColor: true })] : []),
      ] })] })] : []),
      ...(isUnfolded(agent, shown) ? moreOf(agent, shown) : []).map(text => kit.Text({ size: 'footnote', dimColor: true, wrap: 'wrap', children: text })),
    ] }),
  ] })
}

/** The agents, each with more to say. The desktop app makes a whole card the button for it; the others draw only a button's label, so
 *  there one button opens them all. */
function cards(kit: Kit, agents: readonly Agent[], shown: Shown, surface: Surface): RenderElement {
  const { acts: { unfold }, unfolded } = shown
  const drawn = inOrder(agents).map(agent => {
    const card = agentCard(kit, agent, shown)
    return surface === 'desktop' ? kit.Button({ key: `agent-${agent.id}`, plain: true, onPress: () => unfold(agent.id), children: card }) : card
  })
  return kit.Box({ flexDirection: 'column', rowGap: TIGHT, children: surface === 'desktop' ? drawn : [
    kit.Box({ justifyContent: 'space-between', alignItems: 'center', children: [
      kit.Text({ weight: 'semibold', children: 'Agents' }), kit.Button({ key: 'details', label: unfolded === ALL ? 'Hide details' : 'Show details', onPress: () => unfold(ALL) }),
    ] }), ...drawn,
  ] })
}

function handOffMeter(kit: Kit, { board }: Shown): RenderElement[] {
  const now = handOff(board)
  if (!now) return []
  const tint = now.isNear ? { color: 'warning' } : { dimColor: true }
  if ('said' in now) return [kit.Text({ size: 'footnote', ...tint, wrap: 'wrap', children: now.said })]
  return [kit.Box({ flexDirection: 'column', rowGap: TIGHT, children: [
    kit.Box({ justifyContent: 'space-between', children: [
      kit.Text({ size: 'footnote', dimColor: true, children: "Claude's own work" }), kit.Text({ size: 'footnote', tabular: true, ...tint, children: `${now.percent}% of the hand-off limit` }),
    ] }),
    kit.Box({ width: '100%', height: 0.3, backgroundColor: 'promptBorder', children: kit.Box({ width: `${now.percent}%`, height: 0.3, backgroundColor: now.isNear ? 'warning' : 'suggestion' }) }),
  ] })]
}

export function appPane(kit: Kit, shown: Shown, surface: Surface, columns = 48): RenderElement {
  const { view, board } = shown
  const agents = board?.agents ?? []
  const [spent, rests] = [total(agents), resting(shown)]
  const width = Math.round(Math.min(MOST, Math.max(LEAST, columns * CELL)) / STEP) * STEP
  const map = mapOf(ladderOf(view, agents), width)
  const said = notices(shown)
  return kit.Box({ flexDirection: 'column', rowGap: 'md', paddingX: 1, paddingY: 0.5, children: [
    kit.Box({ flexDirection: 'column', rowGap: TIGHT, children: [
      kit.Box({ justifyContent: 'space-between', alignItems: 'flex-end', columnGap: 'md', children: [
        kit.Text({ size: 'heading', weight: 'semibold', children: agents.length ? joined(counts(agents).map(({ state, count }) => countPart(state, count)), 'app').map(({ text, color, dim }) =>
          kit.Text({ ...(color ? { color } : {}), ...(dim ? { dimColor: true } : {}), children: text })) : 'No agents yet' }),
        ...(spent ? [kit.Text({ size: 'heading', weight: 'semibold', tabular: true, children: spent })] : []),
      ] }),
      kit.Box({ justifyContent: 'space-between', alignItems: 'center', columnGap: 'md', children: [
        line(kit, sessionParts(shown), 'wrap'),
        kit.Button({ key: 'route', label: isOff(shown) ? 'Turn routing on' : 'Turn routing off', ...(isOff(shown) ? { variant: 'primary' as const } : {}), onPress: shown.acts.route }),
      ] }),
    ] }),
    kit.Svg({ ...map, width }),
    ...(said.length ? [kit.Box({ borderStyle: 'round', borderColor: 'warning', paddingX: 1, paddingY: TIGHT, columnGap: 'md', alignItems: 'center', justifyContent: 'space-between', children: [
      kit.Box({ flexDirection: 'column', flexShrink: 1, children: said.map(text => kit.Text({ wrap: 'wrap', children: text })) }),
      ...(rests.length ? [kit.Button({ key: 'retry', label: `Retry ${rests.join(', ')}`, onPress: shown.acts.retry })] : []),
    ] })] : []),
    ...handOffMeter(kit, shown),
    ...(agents.length ? [cards(kit, agents, shown, surface)]
      : isOff(shown) ? [] : [kit.Text({ dimColor: true, wrap: 'wrap', children: NO_AGENTS })]),
    ...(spent ? [kit.Text({ size: 'caption', dimColor: true, children: ESTIMATES })] : []),
  ] })
}
