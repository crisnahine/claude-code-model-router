// A web search is a request of its own that no `turn.step` hears. Claude Code reads its model from a variable as the search begins, and without
// one takes the agent's own, whatever the agent's requests are held to. So under `max_tier` the variable names a model inside while an agent searches.
import type { EngineInterface, ToolCallResult } from 'claude-code'
import { PRECEDENCE } from '../core/lists'
import { noSearch, unheldSearch } from '../core/steps'
import type { Hold } from '../core/steps'
import { isDict } from '../core/text'
import { look } from './live'
import type { Live } from './live'
import { topmost } from './machine'
import { capOf, heldBy, hold, modelOf } from './requests'

// The variable is the whole process's and outlives this load of the mod, so what it said before is kept where the next load finds it.
const KEPT = { plugin: 'model-router', key: 'search' } as const

/** What the variable said before, null where it was unset, and what this mod wrote over it. */
type Kept = { was: string | null; set: string }
/** The agents' searches under way that hold the variable, and its last change, since each reads what the one before it wrote. */
export type Searches = { open: number; kept: Kept | null; last: Promise<unknown> }
export const noSearches = (): Searches => ({ open: 0, kept: null, last: Promise.resolve() })

/** Runs a change of a variable once the one before it is done. */
export function inLine<T>({ searches }: Live, change: () => Promise<T>): Promise<T> {
  const done = searches.last.then(change)
  searches.last = done.catch(() => {})
  return done
}

/** What the settings files say of a variable, the highest one that names it, and whether each of them could be read. */
export async function inSettings($: EngineInterface, live: Live, name: string): Promise<{ says: string | undefined; isKnown: boolean }> {
  await look($, live)
  const files = PRECEDENCE.map(source => live.seen.settings[source])
  const says = topmost(live.seen, ({ env }) => (isDict(env) ? env[name] ?? undefined : undefined))
  return { says: says === undefined ? undefined : String(says), isKnown: files.every(isDict) }
}

/** Whether a note that another process wrote came from the `claude` that started this one, with the variable it tells of. A project's settings can
 *  hold such a note too, to have this mod undo what the person set. */
export async function isInherited($: EngineInterface, live: Live, name: string): Promise<boolean> {
  return inSettings($, live, name).then(({ says, isKnown }) => isKnown && says === undefined, () => false)
}

/** What the variable says without this mod. A value that isn't the one this mod wrote is somebody else's newer one. */
async function without($: EngineInterface, kept: Kept | null): Promise<string | null> {
  const now = await $.env.get('CLAUDE_CODE_WEB_SEARCH_MODEL')
  return kept && kept.set === now ? kept.was : now ?? null
}

/** What becomes of the variable for an agent's search: it names this model, since without that the search runs above the cap (`isOver`) or under the floor,
 *  it stays as it is, or no model inside is open and the search is refused. */
type Change = { to: string; isOver: boolean } | 'stays' | 'refused'

/** What managed settings name stays. Where the lists close each model inside to what the variable names, the agent's own can still be one: `inherit`. */
async function changeFor($: EngineInterface, live: Live, agentId: string | undefined, was: string | null): Promise<Change> {
  const named = was?.trim()
  const isNamed = !!named && named.toLowerCase() !== 'inherit'
  const holdOf = (model: string): Promise<Hold> => hold($, live, { model, first: null, sent: null, again: false })
  const theirs = isNamed ? await holdOf(named) : null
  const policy = live.seen.settings.policy as { env?: Record<string, unknown> } | undefined
  if (isNamed && (!theirs || policy?.env?.CLAUDE_CODE_WEB_SEARCH_MODEL)) return 'stays'
  if (theirs && 'model' in theirs) return { to: theirs.model, isOver: theirs.isOver }
  // No request of the agent was held yet where the one that asked for the search went out before the limit did. A model that nothing tells counts as the strongest.
  const { held: last, first } = heldBy(live, agentId)
  const own = last === undefined ? await holdOf(first ?? await modelOf($, agentId) ?? '') : last
  if (!own) return theirs ? { to: 'inherit', isOver: true } : 'stays'
  return 'model' in own ? { to: own.model, isOver: own.isOver } : 'refused'
}

/** Sets the variable, once what it said before is kept, and says whether it is set. */
async function write($: EngineInterface, kept: Kept): Promise<boolean> {
  await $.state.set(KEPT, kept)
  return !('deny' in await $.env.set('CLAUDE_CODE_WEB_SEARCH_MODEL', kept.set))
}

async function putBack($: EngineInterface, live: Live, kept: Kept | null): Promise<void> {
  if (!kept) return
  await $.env.set('CLAUDE_CODE_WEB_SEARCH_MODEL', await without($, kept) ?? undefined)
  live.searches.kept = null
  await $.state.set(KEPT, null)
}

/** Puts back what the variable said before. Never throws. */
export async function giveBack($: EngineInterface, live: Live): Promise<void> {
  await inLine(live, () => putBack($, live, live.searches.kept)).catch(() => {})
}

/** The same for a load of the mod that ended before it could. Never throws. */
export async function giveBackLast($: EngineInterface, live: Live): Promise<void> {
  if (live.searches.kept) return
  await inLine(live, async () => putBack($, live, (await $.state.get(KEPT)).value ?? null)).catch(() => {})
}

/** Runs an agent's search inside `max_tier`. Any other that begins meanwhile runs on that model too: the main conversation's, or that of an agent
 *  held to another one, which is inside the limits as well. */
export async function heldSearch($: EngineInterface, live: Live, agentId: string | undefined, run: () => Promise<ToolCallResult>, signal?: AbortSignal): Promise<ToolCallResult> {
  const cap = capOf(live)
  if (!cap) return run()
  const { searches } = live
  const outcome = await inLine(live, async (): Promise<'held' | 'stays' | 'refused' | 'unheld'> => {
    const was = await without($, searches.kept)
    const change = await changeFor($, live, agentId, was)
    if (typeof change === 'string') return change
    const kept = { was, set: change.to }
    if (!await write($, kept).catch(() => false)) {
      await $.state.set(KEPT, searches.kept).catch(() => {})
      return change.isOver ? 'unheld' : 'stays'
    }
    Object.assign(searches, { kept, open: searches.open + 1 })
    return 'held'
  }).catch(() => 'stays' as const)
  if (outcome === 'refused') return { deny: noSearch(cap) }
  if (outcome === 'unheld') return { deny: unheldSearch(cap) }
  if (outcome === 'stays') return run()
  let isOver = false
  const over = async (): Promise<void> => {
    if (isOver) return
    isOver = true
    // Another one may be setting the variable right now.
    if (!--searches.open) await inLine(live, async () => { if (!searches.open) await putBack($, live, searches.kept) }).catch(() => {})
  }
  // A search that is cut off may never answer, also one that was while it waited for the variable.
  signal?.addEventListener('abort', () => { void over() }, { once: true })
  if (signal?.aborted) void over()
  try {
    return await run()
  } finally {
    await over()
  }
}
