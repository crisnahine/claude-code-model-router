// From parts of a line to a surface's own elements, and the line that says where one call went.
import type { Elements, RenderElement } from 'claude-code'
import { movedFrom, runsOn } from './ladder'
import type { Route } from './ladder'
import { chip, joined, lasted, money } from './marks'
import type { Look, Part } from './marks'

export type Kit = Elements[keyof Elements]
type Wrap = 'wrap' | 'truncate-end'

/** One line of text. The parts nest in one Text, so a surface lays them out as the one line they are. */
export function line(kit: Pick<Kit, 'Text'>, parts: readonly Part[], wrap: Wrap = 'truncate-end'): RenderElement {
  return kit.Text({
    wrap,
    children: parts.length ? parts.map(({ text, color, dim, strong }) => kit.Text({
      ...(color ? { color } : {}), ...(dim ? { dimColor: true } : {}), ...(strong ? { weight: 'semibold' as const } : {}), children: text,
    })) : ' ',
  })
}

/** Why a call runs where it does, in a few words: "from Opus: it only reads". */
export function whyParts(route: Route | undefined, look: Look, runs?: string): Part[] {
  const was = movedFrom(route, runs)
  if (!was) return route?.why ? [{ text: route.why, dim: true }] : []
  return [{ text: 'from ', dim: true }, chip(was, look, true).at(-1)!, ...(route?.why ? [{ text: `: ${route.why}`, dim: true as const }] : [])]
}

export const effortPart = (effort: string | undefined): Part[] => (effort ? [{ text: `${effort} effort`, dim: true }] : [])

export const costPart = (usd: number | undefined, isUnpriced: boolean | undefined): Part[] =>
  isUnpriced ? [{ text: 'no price', dim: true }] : usd ? [{ text: money(usd), dim: true }] : []

/** The line under an Agent call: the model and its effort, why, and once it has run, for how long and at what cost. */
export function callParts(route: Route | undefined, look: Look): Part[] {
  const model = runsOn(route)
  if (!route || !model) return []
  const cost = costPart(route.usd, route.unpriced)
  return joined([
    chip(model, look), whyParts(route, look), effortPart(route.effort),
    route.ms === undefined ? [] : [{ text: lasted(route.ms), dim: true }], cost.length && !route.unpriced ? [...cost, { text: ' est.', dim: true }] : cost,
  ], look)
}
