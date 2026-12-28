// About every 30 seconds Claude Code sums up what an agent in the background is at, such as "Running the tests", in a terminal and where an app
// asks for it. That is a request of its own on the agent's own model, whatever the agent's requests are held to, and no `turn.step` hears it. A
// variable that Claude Code reads before each one turns them off, for all agents at once. So it is set only while an agent runs that is held.
import type { EngineInterface } from 'claude-code'
import { closedStep } from '../core/steps'
import { truthy } from '../core/text'
import type { Live } from './live'
import { capOf } from './requests'
import { inLine, inSettings, isInherited } from './searches'
import { ownId } from './settings'

/** Whether an agent whose own model is above the limit runs, by what this mod heard of it and by Claude Code's list. The list has an agent before its
 *  first request, and names no workflow's agent, for which no summary is made (measured on 2.1.355 and 2.1.358). Of one that sent no request under
 *  this limit the name of its model tells. */
async function isAnyHeld($: EngineInterface, live: Live): Promise<boolean> {
  const cap = capOf(live)
  const heard = [...live.loops].filter(([, { isWorking, isOver }]) => isWorking && isOver !== false)
  if (!cap || !heard.length) return false
  const listed = await $.agent.list().catch(() => null)
  return heard.some(([id, { isOver }]) => {
    const agent = listed?.find(one => one.id === id)
    return listed ? agent?.status === 'running' && (isOver ?? !!closedStep(agent.model ?? '', cap, null)) : true
  })
}

/** Takes this mod's value away for what stands in the settings or stood there before. One that somebody set since stays. */
async function release($: EngineInterface, live: Live, was: string | undefined): Promise<void> {
  const { says } = await inSettings($, live, 'CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES').catch(() => ({ says: undefined }))
  if (await $.env.get('CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES') === '1') await $.env.set('CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES', says ?? was)
}

/** Turns the summaries off while a held agent runs, and on again after it, or at once where `isLast`. A value of the person's that turns them off
 *  stays, and any other comes back. The note holds the process ID and that value, so a `claude` that a shell command starts knows that it inherited
 *  both, and drops them. Where that ID can't be read, this load of the mod keeps the note. Never throws. */
export async function holdProgress($: EngineInterface, live: Live, isLast = false): Promise<void> {
  await inLine(live, async () => {
    const [note, isHeld] = [await $.env.get('MODEL_ROUTER_PROGRESS') || live.unwritten, !isLast && await isAnyHeld($, live)]
    if (!note && !isHeld) return
    const own = await ownId($, live)
    const [writer, was] = note?.split(/ (.*)/s) ?? []
    const isOurs = !!note && (note === live.unwritten || writer === own)
    if (note && !(isHeld && isOurs)) {
      if (isOurs || await isInherited($, live, 'MODEL_ROUTER_PROGRESS')) await release($, live, was)
      await $.env.set('MODEL_ROUTER_PROGRESS', undefined)
      Object.assign(live, { isQuiet: false, unwritten: undefined })
    }
    if (!isHeld) return
    const now = await $.env.get('CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES')
    if (truthy(now)) {
      live.isQuiet = isOurs
      return
    }
    // The note comes first, so that a load of the mod that ends between the two leaves nothing unnoted.
    const next = `${own ?? '-'}${now === undefined ? '' : ` ${now}`}`
    if (own) await $.env.set('MODEL_ROUTER_PROGRESS', next)
    else live.unwritten = next
    live.isQuiet = !('deny' in await $.env.set('CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES', '1'))
    if (live.isQuiet) return
    live.unwritten = undefined
    await $.env.set('MODEL_ROUTER_PROGRESS', undefined)
  }).catch(() => {})
}
