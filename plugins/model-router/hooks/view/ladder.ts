// The ladder: a rung for each model, the strongest on top, and on it a bead for each agent that ran there, in the order they started.
// An agent that was moved hangs from the rung it would have run on. Where the beads have no room, each rung shows its share of the agents.
import type { PluginState } from 'claude-code'
import { chip, cut, familyOf, isTelling, MODEL, markOf, merged, modelName, money, ROUTE, size, stateMark, stateOf, styleOf } from './marks'
import type { Manner, Part, State } from './marks'

export type Routes = PluginState['model-router']['routes']
export type Route = Routes['routes'][string]
export type Board = PluginState['model-router']['board']
export type Agent = Board['agents'][number]
export type Past = NonNullable<Board['past']>[number]
export type Gone = PluginState['model-router']['gone'][number]
type Listed = NonNullable<Routes['rungs']>[number]

/** `usd` is 0 where nothing is known of it, and `isShort` where it is only the least it can be. `states` counts its agents by state. */
export type Rung = { name: string; work?: string; out?: string; count: number; usd: number; isShort: boolean; states: Partial<Record<State, number>> }
/** `at` and `from` count the rungs from the top. `from` is set for an agent that was moved. */
export type Bead = { state: State; at: number; from?: number }
export type Ladder = { rungs: Rung[]; beads: Bead[] }

const [WIDEST, LEAST] = [4, 2] // the cells a bead takes where there is room, and those it needs to stand apart from the next
export const OTHER = 'other'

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

/** What tells that the person has seen how an agent ended. One that goes on after that and fails again is new. */
export const sightOf = ({ id, ms }: Agent): string => `${id} ${ms ?? '-'}`
/** When an agent ended, as far as is known: its time leaves out what it was idle, and its start moves with that. */
export const endOf = ({ started, ms }: Agent): number | undefined => (started === undefined ? undefined : started + (ms ?? 0))

const isOn = (name: string, model: string): boolean => (familyOf(model) ? familyOf(name) === familyOf(model) : model.toLowerCase().includes(name.toLowerCase()))

/** The rung a model stands on, -1 where none is for it. The person can rank a second model of a family, so of its rungs the one whose name says the most
 *  of the model's own comes first. */
export function rungOf(rungs: readonly Pick<Rung, 'name'>[], model: string): number {
  const fits = rungs.flatMap(({ name }, at) => (name !== OTHER && isOn(name, model) ? [{ at, said: model.toLowerCase().includes(name.toLowerCase()) ? name.length : 0 }] : []))
  return fits.length ? fits.reduce((best, one) => (one.said > best.said ? one : best)).at : rungs.findIndex(({ name }) => name === OTHER)
}

export function ladderOf(view: Routes | undefined, agents: readonly Agent[], past: readonly Past[] = []): Ladder {
  const listed: readonly Listed[] = view?.rungs ?? []
  const rungs: Rung[] = [...listed].reverse().map(({ name, work, out }) => ({ name, ...(work ? { work } : {}), ...(out ? { out } : {}), count: 0, usd: 0, isShort: false, states: {} }))
  const on = (model: string): number => {
    const at = rungOf(rungs, model)
    return at >= 0 ? at : rungs.push({ name: OTHER, count: 0, usd: 0, isShort: false, states: {} }) - 1
  }
  const add = ({ states }: Rung, status: string, count: number): void => { states[stateOf(status)] = (states[stateOf(status)] ?? 0) + count }
  const beads = agents.flatMap((agent): Bead[] => {
    const route = routeOf(view, agent)
    const model = modelOf(agent, route)
    if (!model) return []
    const [at, move] = [on(model), moveOf(route, model)]
    const rung = rungs[at]!
    rung.count++
    add(rung, agent.status, 1)
    rung.usd += knownCost(agent)
    rung.isShort ||= isCostOpen(agent)
    return [{ state: stateOf(agent.status), at, ...(move && on(move.from) !== at ? { from: on(move.from) } : {}) }]
  })
  for (const { model, status, count, usd, isOpen } of past) {
    if (!model) continue
    const rung = rungs[on(model)]!
    Object.assign(rung, { count: rung.count + count, usd: rung.usd + usd, isShort: rung.isShort || !!isOpen })
    add(rung, status, count)
  }
  return { rungs: rungs.map(rung => (isTelling(rung.usd, rung.isShort) ? rung : { ...rung, usd: 0 })), beads }
}

/** Whether the way of an agent that was moved starts at a rung, ends there or passes it. */
export const crosses = ({ at, from }: Bead, row: number): boolean => from !== undefined && row >= Math.min(at, from) && row <= Math.max(at, from)

/** What each rung has where not every agent has a bead of its own, or `most` is fewer than there are: the part of all agents that ran there, and how many
 *  of them work now. Undefined where the beads show it. */
export function sharesOf({ rungs, beads }: Ladder, most: number): { share: number; working: number }[] | undefined {
  const all = rungs.reduce((sum, { count }) => sum + count, 0)
  if (all <= Math.min(most, beads.length)) return undefined
  return rungs.map(({ count }, row) => ({ share: count / all, working: beads.filter(({ at, state }) => at === row && state === 'working').length }))
}

/** One cell of a rung for one bead: the bead, the way past it, or the bare rail. */
function markAt(ladder: Ladder, bead: Bead, row: number, manner: Manner): Part | undefined {
  const isPlain = manner === 'plain'
  if (row === bead.at) {
    const mark = markOf(bead.state, ladder.rungs[row]!.name, manner)
    return mark.dim ? mark : { ...mark, strong: true }
  }
  if (bead.from === undefined) return undefined
  if (row === bead.from) return { text: isPlain ? '+' : bead.from < bead.at ? '┬' : '┴', color: ROUTE }
  return row > Math.min(bead.at, bead.from) && row < Math.max(bead.at, bead.from) ? { text: isPlain ? '|' : '│', color: ROUTE } : undefined
}

/** What a model's agents cost, in few letters. `>`: it is the least that it can be. `write` writes the figure, and where it gives '' there is no `>`. */
export function shortSumOf({ usd, isShort }: Pick<Rung, 'usd' | 'isShort'>, write = money): string {
  const figure = usd ? write(usd) : ''
  return figure && `${isShort ? '>' : ''}${figure}`
}

/** The words of `text` in lines of `room` cells, each as full as it gets. */
export function wrapped(text: string, room: number): string[] {
  const lines = ['']
  for (const word of text.split(' ')) {
    const last = lines.at(-1)!
    if (last && last.length + 1 + word.length > room) lines.push(word)
    else lines[lines.length - 1] = last ? `${last} ${word}` : word
  }
  return lines
}

/** A rung's share of the agents as a heavy rail of that length, with a mark at its end for each at work. The light is a gap that runs to them. */
function shareCells(name: string, { share, working }: { share: number; working: number }, room: number, manner: Manner, frame?: number): Part[] {
  const color = styleOf(name)?.color
  const tint = color ? { color } : {}
  const [heavy, rail] = manner === 'plain' ? ['=', '-'] : ['━', '─']
  const marks = Math.min(working, room - 1)
  const length = Math.max(1, Math.min(room - marks, Math.round(share * room) - marks))
  const lit = working && frame !== undefined ? frame % (length + 1) : -1
  return [...Array.from({ length }, (_, at): Part => ({ text: at === lit ? rail : heavy, ...tint })), ...Array.from({ length: marks }, (): Part => ({ text: stateMark('working', manner), ...tint, strong: true }))]
}

/** The ladder's lines in a terminal, each `width` cells: one for each model, or more where its words need them. `frame` moves a light along the rail to each agent at work; without one it is still. */
export function ladderLines(ladder: Ladder, width: number, manner: Manner, frame?: number): Part[][] {
  const { rungs, beads } = ladder
  const names = Math.min(MODEL, Math.max(0, ...rungs.map(({ name }) => modelName(name).length)))
  const tallies = rungs.map(({ count, usd, isShort }) => ({ count: count ? String(count) : '', cost: shortSumOf({ usd, isShort }) }))
  const [counts, costs] = [Math.max(0, ...tallies.map(one => one.count.length)), Math.max(0, ...tallies.map(one => one.cost.length))]
  const isWide = width >= 44
  const right = beads.length ? 2 + counts + (isWide && costs ? 2 + costs : 0) : 0
  const room = Math.max(4, width - names - 4 - right)
  const step = Math.max(LEAST, Math.min(WIDEST, Math.floor((room - 1) / Math.max(1, beads.length))))
  const shares = sharesOf(ladder, Math.floor((room - 1) / step))
  const shown = shares ? [] : beads
  const [rail, light, gap] = manner === 'plain' ? ['-', '=', '.'] : ['─', '━', '╌']
  return rungs.flatMap((rung, row): Part[][] => {
    const [mark, name] = chip(rung.name, manner, !!rung.out)
    const head: Part[] = [mark!, { ...name!, text: `${cut(name!.text, names, manner).padEnd(names)}  ` }]
    const said = rung.out ?? (beads.length ? undefined : rung.work)
    if (said && !rung.count && !shown.some(bead => crosses(bead, row))) {
      return wrapped(said, width - size(head)).map((text, at) => [...(at ? [{ text: ' '.repeat(size(head)) }] : head), { text, dim: true }])
    }
    const bare: Part = { text: rung.out ? gap : rail, dim: true }
    const cells = shown.flatMap((bead): Part[] => {
      const isLit = bead.state === 'working' && bead.at === row && frame !== undefined
      const color = styleOf(rung.name)?.color
      const lead = Array.from({ length: step - 1 }, (_, at): Part => (isLit && frame % (step + 1) === at ? { text: light, ...(color ? { color } : {}) } : bare))
      return [...lead, markAt(ladder, bead, row, manner) ?? bare]
    })
    if (shares && rung.count) cells.push(...shareCells(rung.name, shares[row]!, room, manner, frame))
    const tail: Part = { ...bare, text: bare.text.repeat(Math.max(0, room - size(cells))) }
    const tally = tallies[row]!
    const sums: Part[] = right ? [{ text: `  ${tally.count.padStart(counts)}` }, ...(isWide && costs ? [{ text: `  ${tally.cost.padStart(costs)}`, dim: true as const }] : [])] : []
    return [merged([...head, ...cells, tail, ...sums])]
  })
}
