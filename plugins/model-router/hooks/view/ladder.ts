// The ladder: a rung for each model, the strongest on top, and on it a bead for each agent that ran there, in the order they started.
// An agent that was moved hangs from the rung it would have run on.
import type { PluginState } from 'claude-code'
import { chip, cut, familyOf, isTelling, MODEL, modelName, money, ROUTE, size, stateColor, stateMark, stateOf, styleOf } from './marks'
import type { Look, Part, State } from './marks'

export type Routes = PluginState['model-router']['routes']
export type Route = Routes['routes'][string]
export type Board = PluginState['model-router']['board']
export type Agent = Board['agents'][number]
export type Past = NonNullable<Board['past']>[number]
export type Gone = PluginState['model-router']['gone'][number]
type Listed = NonNullable<Routes['rungs']>[number]

/** `usd` is 0 where nothing is known of it, and `isShort` where it is only the least it can be. */
type Rung = { name: string; work?: string; out?: string; count: number; usd: number; isShort: boolean }
/** `at` and `from` count the rungs from the top. `from` is set for an agent that was moved. */
export type Bead = { state: State; at: number; from?: number }
export type Ladder = { rungs: Rung[]; beads: Bead[] }

const WIDEST = 4 // the cells a bead takes where there is room
const OTHER = 'other'

export const runsOn = (route: Route | undefined): string | undefined => route?.ran ?? route?.model ?? route?.was
export const modelOf = (agent: Agent, route: Route | undefined): string | undefined => agent.model ?? runsOn(route)
export const routeOf = (view: Routes | undefined, agent: Agent): Route | undefined => (agent.call ? view?.routes[agent.call] : undefined)

/** The model an agent was moved from to one of another family: by the router as it was called, or later (`isLater`) by whatever did it, such as
 *  Claude Code's own fallback or a limit set since. A name that shows no family, such as a gateway's, tells of no later move. */
export function moveOf(route: Route | undefined, runs = route?.ran): { from: string; isLater: boolean } | undefined {
  const was = route?.was
  const sent = route?.model ?? was
  if (!sent) return undefined
  const [ran, meant] = [familyOf(runs), familyOf(sent)]
  if (ran && meant && ran !== meant) return { from: sent, isLater: true }
  return was && (familyOf(was) ?? was) !== (meant ?? sent) ? { from: was, isLater: false } : undefined
}

/** Claude Code's estimate of what an agent cost. One it made at another model's rates is no figure for this one. */
export const knownCost = ({ usd = 0, unpriced }: Agent): number => (unpriced ? 0 : usd)
/** The same as a figure, '' where none is known. */
export const costOf = ({ usd, unpriced }: Pick<Agent, 'usd' | 'unpriced'>): string => (unpriced ? 'no price' : usd ? money(usd) : '')
/** Whether a sum with this agent in it is only the least it can be. */
export const isCostOpen = ({ usd, unpriced, ms, status }: Agent): boolean => !!unpriced || (usd === undefined && (ms !== undefined || status === 'ended'))

const isOn = (name: string, model: string): boolean => (familyOf(model) ? familyOf(name) === familyOf(model) : model.toLowerCase().includes(name.toLowerCase()))

export function ladderOf(view: Routes | undefined, agents: readonly Agent[], past: readonly Past[] = []): Ladder {
  const listed: readonly Listed[] = view?.rungs ?? []
  const rungs: Rung[] = [...listed].reverse().map(({ name, work, out }) => ({ name, ...(work ? { work } : {}), ...(out ? { out } : {}), count: 0, usd: 0, isShort: false }))
  /** The person can rank a second model of a family, so of its rungs the one whose name says the most of the model's own comes first. */
  const on = (model: string): number => {
    const fits = rungs.flatMap(({ name }, at) => (name !== OTHER && isOn(name, model) ? [{ at, said: model.toLowerCase().includes(name.toLowerCase()) ? name.length : 0 }] : []))
    if (fits.length) return fits.reduce((best, one) => (one.said > best.said ? one : best)).at
    const other = rungs.findIndex(({ name }) => name === OTHER)
    return other >= 0 ? other : rungs.push({ name: OTHER, count: 0, usd: 0, isShort: false }) - 1
  }
  const beads = agents.flatMap((agent): Bead[] => {
    const route = routeOf(view, agent)
    const model = modelOf(agent, route)
    if (!model) return []
    const [at, move] = [on(model), moveOf(route, model)]
    const rung = rungs[at]!
    rung.count++
    rung.usd += knownCost(agent)
    rung.isShort ||= isCostOpen(agent)
    return [{ state: stateOf(agent.status), at, ...(move && on(move.from) !== at ? { from: on(move.from) } : {}) }]
  })
  for (const { model, count, usd, isOpen } of past) {
    if (!model) continue
    const rung = rungs[on(model)]!
    Object.assign(rung, { count: rung.count + count, usd: rung.usd + usd, isShort: rung.isShort || !!isOpen })
  }
  return { rungs: rungs.map(rung => (isTelling(rung.usd, rung.isShort) ? rung : { ...rung, usd: 0 })), beads }
}

/** Whether the way of an agent that was moved starts at a rung, ends there or passes it. */
export const crosses = ({ at, from }: Bead, row: number): boolean => from !== undefined && row >= Math.min(at, from) && row <= Math.max(at, from)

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

/** The words of `text` in lines of `room` cells, each as full as it gets. */
export function folded(text: string, room: number): string[] {
  const lines = ['']
  for (const word of text.split(' ')) {
    const last = lines.at(-1)!
    if (last && last.length + 1 + word.length > room) lines.push(word)
    else lines[lines.length - 1] = last ? `${last} ${word}` : word
  }
  return lines
}

/** The ladder's lines in a terminal, each `width` cells: one for each model, or more where its words need them. `frame` moves a light along the rail to each agent at work; without one it is still. */
export function ladderLines(ladder: Ladder, width: number, look: Look, frame?: number): Part[][] {
  const { rungs, beads } = ladder
  const names = Math.min(MODEL, Math.max(0, ...rungs.map(({ name }) => modelName(name).length)))
  const tallies = rungs.map(({ count, usd, isShort }) => ({ count: count ? String(count) : '', cost: usd ? `${isShort ? '>' : ''}${money(usd)}` : '' }))
  const [counts, costs] = [Math.max(0, ...tallies.map(one => one.count.length)), Math.max(0, ...tallies.map(one => one.cost.length))]
  const isWide = width >= 44
  const right = beads.length ? 2 + counts + (isWide && costs ? 2 + costs : 0) : 0
  const room = Math.max(4, width - names - 4 - right)
  const step = Math.max(1, Math.min(WIDEST, Math.floor((room - 1) / Math.max(1, beads.length))))
  const shown = beads.slice(-Math.floor((room - 1) / step))
  const [rail, light, gap] = look === 'plain' ? ['-', '=', '.'] : ['─', '━', '╌']
  return rungs.flatMap((rung, row): Part[][] => {
    const [mark, name] = chip(rung.name, look, !!rung.out)
    const head: Part[] = [mark!, { ...name!, text: `${cut(name!.text, names, look).padEnd(names)}  ` }]
    const said = rung.out ?? (beads.length ? undefined : rung.work)
    if (said && !rung.count && !shown.some(bead => crosses(bead, row))) {
      return folded(said, width - size(head)).map((text, at) => [...(at ? [{ text: ' '.repeat(size(head)) }] : head), { text, dim: true }])
    }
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
    return [merged([...head, ...cells, tail, ...sums])]
  })
}
