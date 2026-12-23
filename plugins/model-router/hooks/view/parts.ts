// From parts of a line to a surface's own elements, and the line that says where one call went.
import type { Elements, RenderElement } from 'claude-code'
import { costOf, moveOf, runsOn } from './ladder'
import type { Route } from './ladder'
import { chip, held, joined, lasted } from './marks'
import type { Look, Part } from './marks'

export type Kit = Elements[keyof Elements]
type Wrap = 'wrap' | 'truncate-end'

const MARK = /^([▁▃▅▇◆]) $/

/** One line of text. The parts nest in one Text, so a surface lays them out as the one line they are. A model's mark keeps to its name
 *  where the line breaks. */
export function line(kit: Pick<Kit, 'Text'>, parts: readonly Part[], wrap: Wrap = 'truncate-end'): RenderElement {
  return kit.Text({
    wrap,
    children: parts.length ? parts.map(({ text, color, dim, strong, struck }) => kit.Text({
      ...(color ? { color } : {}), ...(dim ? { dimColor: true } : {}), ...(strong ? { weight: 'semibold' as const } : {}), ...(struck ? { strikethrough: true } : {}),
      children: text.replace(MARK, '$1\u00a0'),
    })) : ' ',
  })
}

/** Why a call runs where it does, in a few words: "from Opus: it only reads". */
export function whyParts(route: Route | undefined, look: Look, runs?: string): Part[] {
  const move = moveOf(route, runs)
  const why = move?.isLater ? 'moved after the call' : route?.why // the call's own reason is for the model it went out with
  if (!move) return why ? [{ text: why, dim: true }] : []
  return [{ text: 'from ', dim: true }, chip(move.from, look, true).at(-1)!, ...(why ? [{ text: `: ${why}`, dim: true as const }] : [])]
}

export const effortPart = (effort: string | undefined, look: Look): Part[] => (effort ? [{ text: held(`${effort} effort`, look), dim: true }] : [])

/** The line under an Agent call: the model and its effort, why, and once it has run, for how long and at what cost. */
export function callParts(route: Route | undefined, look: Look): Part[] {
  const model = runsOn(route)
  if (!route || !model) return []
  const cost = costOf(route)
  return joined([
    chip(model, look), whyParts(route, look), effortPart(route.effort, look),
    route.ms === undefined ? [] : [{ text: held(lasted(route.ms), look), dim: true }], cost ? [{ text: held(route.unpriced ? cost : `${cost} est.`, look), dim: true }] : [],
  ], look)
}
