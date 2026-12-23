// The ladder: a rung for each model, the strongest on top, and on it a bead for each agent that ran there, in the order they started.
// An agent the router moved hangs from the rung its call would have run on.
import type { PluginState } from 'claude-code'
import { chip, familyOf, modelName, money, ROUTE, size, stateColor, stateMark, stateOf, styleOf } from './marks'
import type { Look, Part, State } from './marks'

export type Routes = PluginState['model-router']['routes']
export type Route = Routes['routes'][string]
export type Board = PluginState['model-router']['board']
export type Agent = Board['agents'][number]
type Listed = NonNullable<Routes['rungs']>[number]

export type Rung = { name: string; work?: string; out?: string; count: number; usd: number; isShort: boolean }
/** `at` and `from` count the rungs from the top. `from` is set for an agent the router moved. */
export type Bead = { state: State; at: number; from?: number }
export type Ladder = { rungs: Rung[]; beads: Bead[] }

const WIDEST = 4 // the cells a bead takes where there is room
const OTHER = 'other'

export const runsOn = (route: Route | undefined): string | undefined => route?.ran ?? route?.model ?? route?.was
export const modelOf = (agent: Agent, route: Route | undefined): string | undefined => agent.model ?? runsOn(route)
export const routeOf = (view: Routes | undefined, agent: Agent): Route | undefined => (agent.call ? view?.routes[agent.call] : undefined)

/** The model the router moved a call from, where the one it runs on is of another family. */
export function movedFrom(route: Route | undefined, runs = route?.ran ?? route?.model): string | undefined {
  const was = route?.was
  return was && runs && (familyOf(was) ?? was) !== (familyOf(runs) ?? runs) ? was : undefined
}

/** Claude Code's estimate of what an agent cost. One it made at another model's rates is no figure for this one. */
export const knownCost = ({ usd = 0, unpriced }: Agent): number => (unpriced ? 0 : usd)
/** Whether a sum with this agent in it is only the least it can be. */
export const isCostOpen = ({ usd, unpriced, ms }: Agent): boolean => !!unpriced || (ms !== undefined && usd === undefined)

const isOn = (name: string, model: string): boolean => (familyOf(model) ? familyOf(name) === familyOf(model) : model.toLowerCase().includes(name.toLowerCase()))

export function ladderOf(view: Routes | undefined, agents: readonly Agent[]): Ladder {
  const listed: readonly Listed[] = view?.rungs ?? []
  const rungs: Rung[] = [...listed].reverse().map(({ name, work, out }) => ({ name, ...(work ? { work } : {}), ...(out ? { out } : {}), count: 0, usd: 0, isShort: false }))
  const on = (model: string): number => {
    const found = rungs.findIndex(({ name }) => name !== OTHER && isOn(name, model))
    if (found >= 0) return found
    const other = rungs.findIndex(({ name }) => name === OTHER)
    return other >= 0 ? other : rungs.push({ name: OTHER, count: 0, usd: 0, isShort: false }) - 1
  }
  const beads = agents.flatMap((agent): Bead[] => {
    const route = routeOf(view, agent)
    const model = modelOf(agent, route)
    if (!model) return []
    const [at, was] = [on(model), movedFrom(route, model)]
    const rung = rungs[at]!
    rung.count++
    rung.usd += knownCost(agent)
    rung.isShort ||= isCostOpen(agent)
    return [{ state: stateOf(agent.status), at, ...(was && on(was) !== at ? { from: on(was) } : {}) }]
  })
  return { rungs, beads }
}

/** One cell of a rung for one bead: the bead, the way past it, or the bare rail. */
function markAt(ladder: Ladder, bead: Bead, row: number, look: Look): Part | undefined {
  const isPlain = look === 'plain'
  if (row === bead.at) {
    const color = stateColor(bead.state) ?? styleOf(ladder.rungs[row]!.name)?.color
    return { text: stateMark(bead.state, look), ...(color ? { color } : {}), strong: true }
  }
  if (bead.from === undefined) return undefined
  if (row === bead.from) return { text: isPlain ? '+' : bead.from < bead.at ? '┬' : '┴', color: ROUTE }
  return row > Math.min(bead.at, bead.from) && row < Math.max(bead.at, bead.from) ? { text: isPlain ? '|' : '│', color: ROUTE } : undefined
}

/** Runs of the same look become one part, so a rail is a few nodes and not one for each cell. */
function merged(parts: readonly Part[]): Part[] {
  const out: Part[] = []
  for (const part of parts) {
    const last = out.at(-1)
    if (last && last.color === part.color && last.dim === part.dim && last.strong === part.strong) out[out.length - 1] = { ...last, text: last.text + part.text }
    else out.push(part)
  }
  return out
}

/** The ladder's lines in a terminal, each `width` cells. `frame` moves a light along the rail to each agent at work; without one it is still. */
export function ladderLines(ladder: Ladder, width: number, look: Look, frame?: number): Part[][] {
  const { rungs, beads } = ladder
  const names = Math.max(0, ...rungs.map(({ name }) => modelName(name).length))
  const tallies = rungs.map(({ count, usd, isShort }) => ({ count: count ? String(count) : '', cost: usd ? `${isShort ? '>' : ''}${money(usd)}` : '' }))
  const [counts, costs] = [Math.max(0, ...tallies.map(one => one.count.length)), Math.max(0, ...tallies.map(one => one.cost.length))]
  const isWide = width >= 44
  const right = beads.length ? 2 + counts + (isWide && costs ? 2 + costs : 0) : 0
  const room = Math.max(4, width - names - 4 - right)
  const step = Math.max(1, Math.min(WIDEST, Math.floor((room - 1) / Math.max(1, beads.length))))
  const shown = beads.slice(-Math.floor((room - 1) / step))
  const [rail, light, gap] = look === 'plain' ? ['-', '=', '.'] : ['─', '━', '╌']
  return rungs.map((rung, row) => {
    const [mark, name] = chip(rung.name, look, !!rung.out)
    const head: Part[] = [mark!, { ...name!, text: `${name!.text.padEnd(names)}  ` }]
    const said = rung.out ?? (beads.length ? undefined : rung.work)
    if (said && !rung.count && !shown.some(bead => bead.from === row)) return [...head, { text: said.slice(0, Math.max(0, width - size(head))), dim: true }]
    const bare: Part = { text: rung.out ? gap : rail, color: 'subtle' }
    const cells = shown.flatMap((bead): Part[] => {
      const isLit = bead.state === 'working' && bead.at === row && frame !== undefined
      const color = styleOf(rung.name)?.color
      const lead = Array.from({ length: step - 1 }, (_, at): Part => (isLit && frame % (step + 1) === at ? { text: light, ...(color ? { color } : {}) } : bare))
      return [...lead, markAt(ladder, bead, row, look) ?? bare]
    })
    const tail: Part = { ...bare, text: bare.text.repeat(Math.max(0, room - size(cells))) }
    const tally = tallies[row]!
    const sums: Part[] = right ? [{ text: `  ${tally.count.padStart(counts)}` }, ...(isWide && costs ? [{ text: `  ${tally.cost.padStart(costs)}`, dim: true as const }] : [])] : []
    return merged([...head, ...cells, tail, ...sums])
  })
}
