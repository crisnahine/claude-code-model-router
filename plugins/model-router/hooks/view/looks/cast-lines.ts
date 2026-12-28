// The cast in a terminal as rows of cells: who stands where, what each says of itself, and how one step of a movement looks. `cast.ts` draws it at rest, and
// `cast-moving.ts` while something moves.
import { ROUTE, stateColor, stateMark } from '../marks'
import type { Part } from '../marks'
import { acrossOf, cellsOf, figureOf, INK, NAP, REST, SORRY } from './figures'
import type { Eyes, Step } from './figures'

/** One figure. `x` is where it stands, `says` what is written beside it or under it, and `isLit` whether it has its colour. */
export type Player = { name: string; x: number; isLit: boolean; isBusy: boolean; eyes: Eyes; says: Part[][] }
/** What happened lately: an agent started on the figure `at`, was moved there `from` another, ended or failed. */
export type Event = { id: string; at: number; from?: number; kind: 'start' | 'done' | 'failed' }
/** `isUnder`: the words stand under the figures. */
export type Stage = { players: Player[]; events: Event[]; isUnder: boolean }
/** An event, or the small gesture of a figure at work, and how many beats of it have gone by. */
export type Act = { at: number; from?: number; kind: Event['kind'] | 'gesture'; beat: number }

const FLIGHT = 9 // beats that a moved agent takes from one figure to the other
const SHOWN = 12 // beats that the mark of an end stands over a figure
const NODS = 3 // beats before the mark of a good end comes, with the hop at its highest
export const lengthOf = ({ kind, from }: Act): number => (kind === 'done' || kind === 'failed' ? SHOWN : (from === undefined ? 0 : FLIGHT) + 6)

export type Stance = { step: Step; eyes: Eyes }
/** How a figure stands while nothing happens to it. */
export const restOf = (eyes: Eyes): Stance => ({ step: eyes === 'cross' ? SORRY : eyes === 'shut' ? NAP : REST, eyes })
/** What the last act that means the figure `at` has it do. Undefined where none does. */
export function moveOf(name: string, at: number, acts: readonly Act[]): Stance | undefined {
  const { works, gives, glad } = figureOf(name)
  for (const { at: to, from, kind, beat } of [...acts].reverse()) {
    if (from === at && gives[beat]) return { step: gives[beat], eyes: 'open' }
    if (to !== at) continue
    if (kind === 'failed') return { step: SORRY, eyes: 'cross' }
    const step = (kind === 'gesture' ? works : glad)[beat - (from === undefined ? 0 : FLIGHT)]
    if (step) return { step, eyes: 'open' }
  }
  return undefined
}
/** What an act shows over the heads: how far a moved agent is from one figure to the other, or the mark of an end. */
export function overOf({ kind, from, beat }: Act): { way: number } | 'done' | 'failed' | undefined {
  if (from !== undefined && beat < FLIGHT) return { way: beat / FLIGHT }
  return kind === 'failed' || (kind === 'done' && beat >= NODS) ? kind : undefined
}

/** Of what sleeps. No color is quiet in each theme: in 16 colors `inactive` is as bright as text, and `subtle` is the pane's own ground. */
export const ASLEEP = { dim: true } as const

type Spot = Part & { x: number }
/** Spots from left to right as one row, with the gaps between them. */
function rowOf(spots: readonly Spot[]): Part[] {
  const [runs, sorted] = [[] as Part[], [...spots].sort((a, b) => a.x - b.x)]
  let end = 0
  for (const { x, ...run } of sorted) {
    if (x < end) continue
    runs.push({ text: ' '.repeat(x - end) }, run)
    end = x + run.text.length
  }
  return runs
}

/** The rows of the stage. Over the heads there is one for a hop, for an agent on its way, and for the mark of one that ended. */
export function castRows({ players, isUnder }: Stage, acts: readonly Act[] = []): Part[][] {
  const middle = (one: Player): number => one.x + Math.floor(acrossOf(one.name) / 4)
  const over = acts.flatMap((act): Spot[] => {
    const [shows, player, start] = [overOf(act), players[act.at], players[act.from ?? act.at]]
    if (!shows || !player || !start) return []
    if (typeof shows === 'object') return [{ x: Math.round(middle(start) + (middle(player) - middle(start)) * shows.way), text: '▪', color: ROUTE, strong: true }]
    return [{ x: player.x + acrossOf(player.name) / 2, text: stateMark(shows, 'bars'), color: stateColor(shows) ?? figureOf(player.name).body, strong: true }]
  })
  const rows: Spot[][] = [over, [], [], []]
  for (const [at, player] of players.entries()) {
    const { name, x, isLit, eyes: own, says } = player
    const move = moveOf(name, at, acts)
    const { step, eyes } = move ?? restOf(own)
    const { body } = figureOf(name)
    const isAwake = isLit || !!move
    for (const [row, cells] of cellsOf(name, step, eyes).entries()) {
      for (const [cell, { text, ink }] of cells.entries()) {
        if (text === ' ' && !ink) continue
        rows[row]!.push({ x: x + cell, text, ...(!isAwake ? ASLEEP : ink === 'over' ? { color: INK, back: body } : ink ? { color: body, back: INK } : { color: body }) })
      }
    }
    if (step[2]) rows[0]!.push({ x: x + acrossOf(name) / 2 - 1, text: step[2] > 1 ? '•' : '·', color: body, strong: true })
    for (const [n, words] of says.entries()) {
      const row = isUnder ? 4 + n : 1 + n
      let end = isUnder ? x : x + acrossOf(name) / 2 + 1
      for (const word of words) {
        (rows[row] ??= []).push({ ...word, x: end })
        end += word.text.length
      }
    }
  }
  return rows.map(rowOf)
}
