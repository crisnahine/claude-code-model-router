// What a look draws from: the session as it stands, worked out, so that no look reads the board's records itself.
import { counts, total, wholeOf } from '../facts'
import type { Shown } from '../facts'
import { endOf, ladderOf, modelOf, routeOf, rungOf, sightOf } from '../ladder'
import type { Agent, Bead, Rung } from '../ladder'
import { stateOf } from '../marks'
import type { Manner, State } from '../marks'

export const RECENT_MS = 2_000 // for as long an app draws a change of a state or a count as new

/** One model with what ran on it, also the agents that have no row any more. */
export type Model = Rung
/** An agent that has a row. `at` and `from` count `models`, and `from` is there where it was moved. */
export type Actor = Bead & { id: string; name: string; started?: number; ended?: number; isSeen?: true }
/** An agent from its first start to its end, also one that has no row any more. `rests`: when it was idle in between, until a message woke it. */
export type Run = { at: number; state: State; started: number; ended?: number; rests?: readonly [from: number, to: number][]; isSeen?: true }

/** `models` go from the strongest to the weakest, `agents` from the first that started to the last. `isWorking`: the pane is drawn again each second. `isColorless`: the
 *  terminal shows no color, so shape or word has to tell what a color would. */
export type Scene = { manner: Manner; isColorless: boolean; now: number; isWorking: boolean; models: Model[]; agents: Actor[]; counts: ReturnType<typeof counts>; cost: string; whole: ReturnType<typeof wholeOf>; runs: Run[] }

const spanOf = (agent: Agent): Pick<Actor, 'started' | 'ended'> => {
  const ended = agent.ms === undefined ? undefined : endOf(agent)
  return { ...(agent.started === undefined ? {} : { started: agent.started }), ...(ended === undefined ? {} : { ended }) }
}

/** `runs` has those with no row only where they were read, which a look asks for with `isOverTime`. */
export function sceneOf(shown: Pick<Shown, 'view' | 'board' | 'gone' | 'seen' | 'manner'> & { now?: number }): Scene {
  const { view, board, gone = [], seen = [], manner } = shown
  const { agents = [], past, now } = board ?? {}
  const { rungs, beads } = ladderOf(view, agents, past)
  const named = agents.filter(agent => modelOf(agent, routeOf(view, agent)))
  const actors = beads.map((bead, at): Actor => {
    const agent = named[at]!
    return { ...bead, id: agent.id, name: agent.name, ...spanOf(agent), ...(seen.includes(sightOf(agent)) ? { isSeen: true as const } : {}) }
  })
  const own = new Set(agents.map(({ id }) => id))
  const runs = [...gone.map(({ row }) => row).filter(({ id }) => !own.has(id)), ...named].flatMap((agent): Run[] => {
    const [model, { started, ended }] = [modelOf(agent, routeOf(view, agent)), spanOf(agent)]
    if (!model || started === undefined) return []
    const idle = (agent.rests ?? []).reduce((sum, [from, to]) => sum + to - from, 0)
    return [{ at: rungOf(rungs, model), state: stateOf(agent.status), started: started - idle, ...(ended === undefined ? {} : { ended }), ...(agent.rests ? { rests: agent.rests } : {}), ...(seen.includes(sightOf(agent)) ? { isSeen: true } : {}) }]
  })
  return { manner, isColorless: !!view?.colorless, now: shown.now ?? now ?? 0, isWorking: now !== undefined, models: rungs, agents: actors, counts: counts(agents, past), cost: total(agents, past), whole: wholeOf(agents, past), runs }
}
