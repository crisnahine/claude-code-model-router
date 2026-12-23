// What the router decided, in the few plain words a drawing has room for. The full reason is the router's own.
import { LEVELS } from '../core/levels'
import type { Level } from '../core/levels'
import { whyOut } from '../core/records'
import type { Marks } from '../core/records'
import { atLevel, stateOf } from '../core/report'
import type { Setup } from '../core/setup'
import type { Decision } from '../core/types'
import type { Routes } from './ladder'
import { modelName } from './marks'

const WORK: Readonly<Record<Level, string>> = {
  lookup: 'finding and reading', standard: 'everyday work', complex: 'work that needs judgment', hardest: 'the hardest work', frontier: 'when the others fall short',
}
const CHOSE = { caller: 'Claude picked it', rule: 'a rule picks it', pin: "the agent's own model" } as const
const OUT: Readonly<Record<string, string>> = {
  above_cap: 'above your limit', below_floor: 'below your minimum', project_model_under_cap: 'not used while a limit is set',
  project_model_under_floor: 'not used while a minimum is set', not_permitted: 'not allowed here', routed_around: 'resting after failed calls',
}

/** Why a call runs on the model it does, or undefined where only the full reason says it. */
export function whyOf({ reg, input: { options: { cap, floor } } }: Setup, { was, model, level, source, escalatedFrom }: Decision, marks: Marks, now: number): string | undefined {
  if (escalatedFrom) return 'a second try, one step up'
  if (was && model && was !== model) {
    if (cap && reg.stronger(was, cap)) return `your limit is ${modelName(cap)}`
    if (floor && reg.stronger(floor, was)) return `your minimum is ${modelName(floor)}`
    if (whyOut(marks, was, now)) return `${modelName(was)} is resting after failed calls`
    if (source === 'caller') return 'no stronger than this session'
  }
  return source === 'router' ? (level ? WORK[level] : undefined) : source ? CHOSE[source] : undefined
}

/** The models from the weakest up, with the work each one gets, or why it gets none. */
export function rungsOf(setup: Setup, marks: Marks, now: number): NonNullable<Routes['rungs']> {
  const works = new Map<string | null, string>([...LEVELS].reverse().map(level => [atLevel(setup, level).model, WORK[level]]))
  return setup.reg.byStrength().map(name => {
    const [status] = stateOf(setup, marks, name, now)
    const [out, work] = [OUT[status], works.get(name)]
    return { name, ...(out ? { out } : work ? { work } : {}), ...(status === 'routed_around' ? { retry: true as const } : {}) }
  })
}
