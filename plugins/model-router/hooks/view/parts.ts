// The parts of the lines that say where one call went, and why.
import { costOf, moveOf, runsOn } from './ladder'
import type { Route } from './ladder'
import { chip, held, joined, lasted } from './marks'
import type { Manner, Part } from './marks'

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
