// About every 30 seconds Claude Code sums up what an agent in the background is at, such as "Running the tests", in a terminal and where an app
// asks for it. That is a request of its own on the agent's own model, whatever the agent's requests are held to, and no `turn.step` hears it. A
// variable that Claude Code reads before each one turns them off, for all agents at once. So it is set only while an agent runs that is held.
import type { EngineInterface } from 'claude-code'
import { truthy } from '../core/text'
import type { Live } from './live'
import { capOf } from './requests'
import { inLine } from './searches'

/** Whether an agent at work has a model of its own above the limit. One that sent no request under this limit may. */
const isAnyHeld = (live: Live, running: ReadonlySet<string> | undefined): boolean =>
  !!capOf(live) && [...live.loops].some(([id, loop]) => loop.isWorking && loop.isOver !== false && (!running || running.has(id)))

/** Turns the summaries off while a held agent runs, and on again after it. Of the agents that seem at work only those of `running` count, where
 *  that is given. A value of the person's that turns them off stays, and any other comes back. The note holds the process ID and that value, so a
 *  `claude` that a shell command starts knows that it inherited both, and drops them. Never throws. */
export async function holdProgress($: EngineInterface, live: Live, running?: ReadonlySet<string>): Promise<void> {
  await inLine(live, async () => {
    const [note, isHeld] = [await $.env.get('MODEL_ROUTER_PROGRESS'), isAnyHeld(live, running)]
    if (!note && !isHeld) return
    const { CLAUDE_PID: own = '' } = await $.process.hookEnv()
    const [writer, was] = note?.split(/ (.*)/s) ?? []
    const isOurs = !!note && writer === own
    if (note && !(isHeld && isOurs)) {
      await $.env.set('CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES', isOurs ? was : undefined)
      await $.env.set('MODEL_ROUTER_PROGRESS', undefined)
      live.isQuiet = false
    }
    if (!isHeld) return
    const now = await $.env.get('CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES')
    if (truthy(now)) {
      live.isQuiet = isOurs
      return
    }
    // The note comes first, so that a load of the mod that ends between the two leaves nothing unnoted.
    await $.env.set('MODEL_ROUTER_PROGRESS', now === undefined ? own : `${own} ${now}`)
    live.isQuiet = !('deny' in await $.env.set('CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES', '1'))
  }).catch(() => {})
}
