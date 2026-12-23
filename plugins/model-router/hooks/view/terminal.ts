// The pane in a terminal: the sign and the count, the ladder, the agents, and what the person can do. The list scrolls and the rest stays.
import type { Elements, RenderElement } from 'claude-code'
import { countPart, counts, ESTIMATES, handOff, inOrder, isOff, isUnfolded, moreOf, NO_AGENTS, notices, resting, runParts, sessionParts, timeOf, total } from './facts'
import type { Shown } from './facts'
import { ladderLines, ladderOf, modelOf, routeOf } from './ladder'
import type { Agent } from './ladder'
import { chip, joined, modelName, money, ROUTE, sign, size, stateColor, stateMark, stateOf, styleOf } from './marks'
import type { Part } from './marks'
import { line } from './parts'

type Kit = Elements['terminal']

const SHORT = 16 // with fewer rows than this, the pane is the count and one line for each agent
const LEAST = 9 // with fewer than this, it has no buttons
const FIXED = 15 // the rows of everything but the ladder, the notices and the list
const NARROW = 52
// The list's cards keep a column at their left for the pointer's bar, and the list one at its right for the scrollbar; the rest lines up with both.
const [LEFT, BAR, RIGHT] = [2, 1, 3]

/** Two ends of one row: the left one gives way. */
function ends(kit: Kit, left: readonly Part[], right: readonly Part[]): RenderElement {
  return kit.Box({ justifyContent: 'space-between', columnGap: 2, children: [
    kit.Box({ flexShrink: 1, children: line(kit, left) }), kit.Box({ flexShrink: 0, children: line(kit, right) }),
  ] })
}

const countParts = (agents: readonly Agent[], shown: Shown): Part[] => joined(counts(agents).map(({ state, count }) => countPart(state, count)), shown.look)

/** What stands at an agent's right: its state where the mark alone would not say it, its time and its cost, in columns. */
function figures(agent: Agent, now: number | undefined, isNarrow: boolean): Part[] {
  const state = stateOf(agent.status)
  const color = stateColor(state)
  const cost = agent.unpriced ? 'no price' : agent.usd ? money(agent.usd) : ''
  return [...(state === 'done' || state === 'working' ? [] : [{ text: `${state}  `, ...(color ? { color } : { dim: true as const }) }]),
    { text: timeOf(agent, now).padStart(isNarrow ? 0 : 7), dim: true }, ...(cost || !isNarrow ? [{ text: `  ${cost.padStart(isNarrow ? 0 : 8)}` }] : [])]
}

function markPart(agent: Agent, { view, look }: Shown): Part {
  const state = stateOf(agent.status)
  const color = stateColor(state) ?? styleOf(modelOf(agent, routeOf(view, agent)))?.color
  return { text: `${stateMark(state, look)} `, ...(color ? { color } : {}) }
}

function agentCard(kit: Kit, agent: Agent, shown: Shown, width: number): RenderElement {
  const more = isUnfolded(agent, shown) ? moreOf(agent, shown) : []
  return kit.Button({ key: `agent-${agent.id}`, onPress: () => shown.acts.unfold(agent.id), children: kit.Box({ flexDirection: 'column', width, children: [
    ends(kit, [markPart(agent, shown), { text: agent.name, strong: true }], figures(agent, shown.board?.now, width < NARROW)),
    kit.Box({ paddingLeft: 2, children: line(kit, runParts(agent, shown)) }),
    ...more.map(text => kit.Box({ paddingLeft: 2, children: line(kit, [{ text, dim: true }], 'wrap') })),
  ] }) })
}

function agentRow(kit: Kit, agent: Agent, shown: Shown, width: number): RenderElement {
  const model = modelOf(agent, routeOf(shown.view, agent))
  const widest = Math.max(...shown.board!.agents.map(one => modelName(modelOf(one, routeOf(shown.view, one)) ?? '').length))
  const runs = model ? chip(model, shown.look) : []
  const room = { text: ' '.repeat(Math.max(0, widest + 2 - size(runs))) }
  return ends(kit, [markPart(agent, shown), { text: agent.name }], [...runs, room, ...(width < NARROW ? [] : [{ text: '  ' }, ...figures(agent, shown.board?.now, false)])])
}

function handOffLine(kit: Kit, { board, look }: Shown, width: number): RenderElement[] {
  const now = handOff(board)
  if (!now) return []
  const tint = now.isNear ? { color: 'warning' } : {}
  if ('said' in now) return [line(kit, [{ text: now.said, ...tint, ...(now.isNear ? {} : { dim: true }) }], 'wrap')]
  const [label, share] = width < NARROW ? ['Hand-off limit  ', `  ${now.percent}%`] : ["Claude's own work  ", `  ${now.percent}% of the hand-off limit`]
  const cells = Math.max(6, Math.min(16, width - label.length - share.length))
  const full = Math.round(cells * now.percent / 100)
  const [on, off] = look === 'plain' ? ['=', '-'] : ['━', '─']
  return [line(kit, [{ text: label, dim: true }, { text: on.repeat(full), ...tint }, { text: off.repeat(cells - full), color: 'subtle' }, { text: share, ...tint, ...(now.isNear ? {} : { dim: true }) }])]
}

function buttons(kit: Kit, shown: Shown): RenderElement {
  const { acts } = shown
  const rests = resting(shown)
  return kit.Box({ columnGap: 3, children: [
    kit.Button({ key: 'route', hotkey: 'o', plain: true, label: isOff(shown) ? 'turn routing on' : 'turn routing off', onPress: acts.route }),
    ...(rests.length ? [kit.Button({ key: 'retry', hotkey: 'r', plain: true, label: `retry ${rests.join(', ')}`, onPress: acts.retry })] : []),
    kit.Button({ key: 'close', hotkey: 'x', plain: true, label: 'close', onPress: acts.close }),
  ] })
}

/** The sections of a pane, one under the other. The list, which brings its own margins, is the only part that scrolls. */
const page = (kit: Kit, sections: readonly RenderElement[], list: RenderElement | undefined, rowGap: number): RenderElement =>
  kit.Box({ flexDirection: 'column', rowGap, children: sections.map(one =>
    (one === list ? one : kit.Box({ flexDirection: 'column', paddingLeft: LEFT, paddingRight: RIGHT, children: one }))) })

const quiet = (kit: Kit, text: string): RenderElement => line(kit, [{ text, dim: true }], 'wrap')

function listOf(kit: Kit, shown: Shown, draw: typeof agentCard, box: { paddingLeft: number; rowGap: number }, width: number): RenderElement | undefined {
  const agents = inOrder(shown.board?.agents ?? [])
  return agents.length ? kit.Box({ key: 'agents', flexDirection: 'column', overflowY: 'scroll', paddingRight: RIGHT, ...box,
    children: agents.map(agent => draw(kit, agent, shown, width)) }) : undefined
}

export function terminalPane(kit: Kit, shown: Shown, columns = 80, rows = 40): RenderElement {
  const { view, board, look } = shown
  const agents = board?.agents ?? []
  const width = Math.max(20, columns - LEFT - RIGHT)
  const spent = total(agents)
  const sums: Part[] = spent ? [{ text: spent, strong: true }, { text: ' est.', dim: true }] : []
  const state: Part[] = isOff(shown) ? [{ text: 'routing off', color: 'warning' }] : [{ text: 'routing on', dim: true }]
  const [title, name] = [[...sign(look), { text: ' ' }], { text: 'Model Router', strong: true as const }]
  const said = notices(shown).map(text => kit.Box({ columnGap: 1, children: [line(kit, [{ text: '!', color: ROUTE, strong: true }]), line(kit, [{ text }], 'wrap')] }))
  if (rows < SHORT) {
    const states = counts(agents)
    // What is done gives way first, then the cost.
    const open = states.filter(({ state }) => state !== 'done')
    const heads = [[...states, sums], [...open, sums], open.length ? open : states].map(parts => joined(parts.map(one => (Array.isArray(one) ? one : countPart(one.state, one.count))), look))
    const head = [...title, ...(agents.length ? heads.find(parts => size(title) + size(parts) <= width) ?? heads.at(-1)! : [name])]
    const list = listOf(kit, shown, agentRow, { paddingLeft: LEFT, rowGap: 0 }, width)
    const [hasRoom, isFull] = [size(head) + 2 + size(state) <= width, rows < LEAST]
    return page(kit, [ends(kit, head, hasRoom || isOff(shown) ? state : []), list ?? quiet(kit, NO_AGENTS), ...(handOff(board)?.isNear ? handOffLine(kit, shown, width) : []),
      ...(isFull ? [] : [...said, buttons(kit, shown)])], list, 0)
  }
  const ladder = ladderOf(view, agents)
  const hasRoom = agents.length * 3 + ladder.rungs.length + (said.length && said.length + 1) + FIXED <= rows
  const list = listOf(kit, shown, agentCard, { paddingLeft: LEFT - BAR, rowGap: hasRoom ? 1 : 0 }, width)
  const foot = [...handOffLine(kit, shown, width), ...(spent ? [quiet(kit, ESTIMATES)] : [])]
  const column = (children: RenderElement[]): RenderElement => kit.Box({ flexDirection: 'column', children })
  return page(kit, [
    column([ends(kit, [...title, name], state), line(kit, sessionParts(shown))]),
    board?.now === undefined ? column(ladderLines(ladder, width, look).map(parts => line(kit, parts)))
      : kit.Client({ key: 'ladder', module: './motion.ts', props: { ladder, width, look }, width, height: ladder.rungs.length }),
    ...(said.length ? [column(said)] : []),
    ...(list ? [ends(kit, countParts(agents, shown), sums), list] : isOff(shown) ? [] : [quiet(kit, NO_AGENTS)]),
    ...(foot.length ? [column(foot)] : []),
    buttons(kit, shown),
  ], list, 1)
}
