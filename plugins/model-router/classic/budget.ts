// What one search for an agent or a skill may take. A repository can hold any number of folders, and links that lead from each to all the others, and
// Claude Code lets a call through once its hook has taken 10 seconds. So every loop of the search asks before each step, and the router
// answers by itself.
import type { Host } from './machine'

const STEPS = 40_000 // the most folders and files looked at
const SEARCH_MS = 3_500
const AT_ONCE = 100 // files and folders open at a time

/** The search took more than it may. */
export class Spent extends Error {}
/** Takes a number of steps from the budget, or ends the search. */
export type Spend = (steps: number) => void

export function budget(steps = STEPS, ms = SEARCH_MS): Spend {
  const until = performance.now() + ms
  let left = steps
  return taken => {
    left -= taken
    if (left < 0 || performance.now() > until) throw new Spent('a search took too long')
  }
}

/** The budget of a search that a hook begins now, which leaves the router the time to answer without what it finds. */
export const budgetOf = ({ until = Infinity }: Pick<Host, 'until'>): Spend => budget(STEPS, Math.min(SEARCH_MS, until - performance.now()))

/** What `work` makes of each, some at a time. */
export async function each<T, R>(all: readonly T[], spend: Spend, work: (one: T) => Promise<R>): Promise<R[]> {
  const made: R[] = []
  for (let n = 0; n < all.length; n += AT_ONCE) {
    const now = all.slice(n, n + AT_ONCE)
    spend(now.length)
    made.push(...await Promise.all(now.map(work)))
  }
  return made
}
