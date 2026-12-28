// From parts of a line to a surface's own elements, and the line that says where one call went.
import type { Elements, RenderElement } from 'claude-code'
import { costOf, moveOf, runsOn } from './ladder'
import type { Route } from './ladder'
import { chip, held, joined, lasted, merged } from './marks'
import type { Manner, Part } from './marks'

export type Kit = Elements[keyof Elements]
type Wrap = 'wrap' | 'truncate-end'

/** One line of text. The parts nest in one Text, so a surface lays them out as the one line they are. */
export function line(kit: Pick<Kit, 'Text'>, parts: readonly Part[], wrap: Wrap = 'truncate-end'): RenderElement {
  return kit.Text({
    wrap,
    children: parts.length ? parts.map(({ text, color, back, dim, strong, struck }) => kit.Text({
      ...(color ? { color } : {}), ...(back ? { backgroundColor: back } : {}), ...(dim ? { dimColor: true } : {}), ...(strong ? { weight: 'semibold' as const } : {}), ...(struck ? { strikethrough: true } : {}),
      children: text,
    })) : ' ',
  })
}

/** The same on the ground of a terminal's pane. That is gray in the dark ANSI theme, where only words of the color `text` or dimmed ones can be read. */
export const paneLine = (kit: Pick<Kit, 'Text'>, parts: readonly Part[], wrap?: Wrap): RenderElement =>
  line(kit, parts.map(part => (part.color || part.back || part.dim || !part.text.trim() ? part : { ...part, color: 'text' })), wrap)

/** Rows of a picture, each a line. */
export const rowsIn = (kit: Pick<Elements['terminal'], 'Box' | 'Text'>, rows: readonly (readonly Part[])[]): RenderElement => kit.Box({ flexDirection: 'column', children: rows.map(row => paneLine(kit, merged(row))) })

/** Why a call runs where it does, in a few words: "from Opus: it only reads". */
export function whyParts(route: Route | undefined, manner: Manner, runs?: string): Part[] {
  const move = moveOf(route, runs)
  const why = move?.isLater ? 'moved after the call' : route?.why // the call's own reason is for the model it went out with
  if (!move) return why ? [{ text: why, dim: true }] : []
  return [{ text: 'from ', dim: true }, chip(move.from, manner, true).at(-1)!, ...(why ? [{ text: `: ${why}`, dim: true as const }] : [])]
}

export const effortPart = (effort: string | undefined, manner: Manner): Part[] => (effort ? [{ text: held(`${effort} effort`, manner), dim: true }] : [])

/** The line under an Agent call: the model and its effort, why, and once it has run, for how long and at what cost. */
export function callParts(route: Route | undefined, manner: Manner): Part[] {
  const model = runsOn(route)
  if (!route || !model) return []
  const cost = costOf(route)
  return joined([
    chip(model, manner), whyParts(route, manner), effortPart(route.effort, manner),
    route.ms === undefined ? [] : [{ text: held(lasted(route.ms), manner), dim: true }], cost ? [{ text: held(route.unpriced ? cost : `${cost} est.`, manner), dim: true }] : [],
  ], manner)
}
