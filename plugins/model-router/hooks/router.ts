// Model Router's mod: hears Claude Code's events and hands each to the part that answers it. Where a part fails, the event goes on as
// it came. Claude Code silently drops the whole mod if $ is passed to anything but a function declaration at the top level of a file.
import type { EngineInterface, Register } from 'claude-code'
import { reset, switchTo } from './mod/actions'
import { again, closedByHand, forget, openAtStart, PANE, shut, unfold, woke } from './mod/board'
import type { Desk } from './mod/board'
import { askAtStart, noteLogo } from './mod/check'
import { ARGUMENTS, COMMAND, DESCRIPTION, runCommand } from './mod/command'
import { compactAgent, notCompacted } from './mod/compaction'
import { Counter } from './mod/delegation'
import { runEnded } from './mod/ends'
import { begin, forgetSession, switches, wake } from './mod/live'
import type { Live } from './mod/live'
import { answered, closedRequest, isLimited } from './mod/requests'
import { spawn } from './mod/spawns'
import { refresh } from './mod/status'
import { canStartAgent, FETCHER, isOwn, toolCall } from './mod/tools'
import { afterTurn, agentStep, agentTurn, beforePrompt, beforeStop, mainStep, mainTurn, notRead, opened } from './mod/turns'
import { drawAnswer, drawCall, drawPane, drawQuestion, drawStatus, labelled } from './view/draw'
import type { Acts } from './view/facts'

/** Runs `task` once the calling hook has returned, so nothing waits on it. Never throws. */
function afterwards($: EngineInterface, task: () => Promise<unknown>): void {
  try {
    $.clock.after(0, () => { task().catch(() => {}) })
  } catch {}
}

/** The pane shows no count toward a refusal while the main conversation can't start an agent, since none can come. */
async function seeAgents($: EngineInterface, desk: Desk): Promise<void> {
  desk.agentless = !await canStartAgent($)
}

/** What a person at the prompt gets as the session opens: the status line, the view and the session check. */
async function greet($: EngineInterface, live: Live, desk: Desk): Promise<void> {
  refresh($, live, desk)
  await Promise.all([seeAgents($, desk), askAtStart($, live, desk), openAtStart($, desk)])
}

/** What the pane's buttons do. Each is drawn again by what it changed. */
function actsOf($: EngineInterface, live: Live, desk: Desk): Acts {
  return {
    route: () => switchTo($, live, switches(live).mode === 'auto' ? 'off' : 'auto').then(() => refresh($, live, desk)),
    retry: () => reset($).then(() => refresh($, live, desk)),
    close: () => shut($, desk),
    unfold: id => unfold($, id),
  }
}

export const register: Register = (on, options) => {
  const live = begin(options)
  const counter = new Counter()
  let isResting = false // a turn of the main conversation ended and none has started since
  const desk: Desk = { routes: new Map(), calls: live.calls, seen: new Map(), gauge: () => counter.gauge(isResting), routing: () => switches(live).mode === 'auto', sent: {} }

  on('session.start', async ($, e, next) => {
    const done = await next(e)
    await wake($, live)
    await $.command.register({ name: COMMAND, description: DESCRIPTION, argumentHint: ARGUMENTS, immediate: true }).catch(() => {})
    await opened($, live, e)
    if (live.isInteractive) afterwards($, () => greet($, live, desk))
    return done
  }).catch(($, e, next) => next(e))

  // An app joins the session after it started, or a phone beside the terminal.
  on('session.attach', async ($, e, next) => {
    const done = await next(e)
    if (live.isInteractive) refresh($, live, desk)
    else {
      live.isInteractive = true
      afterwards($, () => greet($, live, desk))
    }
    return done
  }).catch(($, e, next) => next(e))

  on('session.end', async ($, e, next) => {
    await live.saving
    const done = await next(e)
    if (e.reason !== 'clear' && e.reason !== 'resume') return done
    forgetSession(live)
    counter.restart()
    forget(desk)
    refresh($, live, desk)
    return done
  }).catch(($, e, next) => next(e))

  on('prompt.submit', async ($, e, next) => {
    live.hasPrompt = true
    await wake($, live)
    const { said, before } = await beforePrompt($, live, e)
    const done = await next(said.length ? { ...e, context: [...(e.context ?? []), ...said] } : e)
    if (before && done.drop !== undefined) notRead($, live, before)
    return done
  }).catch(($, e, next) => next(e))

  on('agent.offer', ($, e, next) => {
    live.offers.set(e.agent, { source: e.source, description: e.description, plugin: e.provider.plugin })
    return next(e)
  })

  on('tool.call', ($, e, next) => {
    const agent = e.tool === 'Agent' ? (e as { subagent_type?: string }).subagent_type : undefined
    // A fork runs on the session's own model, so it is no hand-off, and neither is a page read or another mod's call.
    const isHandOff = e.tool === 'Agent' && isOwn(e.agentId, next) && agent !== 'fork' && agent !== FETCHER
    return counter.holding(isHandOff, e.tool_use_id, () => toolCall($, live, counter, e, next))
  }).catch(($, e, next) => next(e))

  on('agent.spawn', ($, e, next) => {
    const isHandOff = !e.fork && isOwn(e.parentAgentId, next) && e.subagentType !== FETCHER
    return counter.spawning(isHandOff, e.tool_use_id || (e.workflow ? 'workflow' : ''), async () => {
      await wake($, live)
      const done = await spawn($, live, desk, e, next)
      refresh($, live, desk)
      return done
    })
  }).catch(($, e, next) => next(e))

  on('turn.start', async ($, e, next) => {
    await wake($, live)
    if (e.agentId !== undefined) {
      agentTurn($, live, e.agentId, e)
      woke(desk, e.agentId, Date.now())
      refresh($, live, desk)
    } else {
      isResting = false
      if (live.isInteractive) afterwards($, () => seeAgents($, desk))
      await mainTurn($, live, counter)
    }
    return next(e)
  }).catch(($, e, next) => next(e))

  on('turn.step', async function* ($, e, next) {
    const { agentId } = e
    if (agentId === undefined) {
      counter.stepped()
      mainStep($, live, e)
      return yield* next(e)
    }
    await wake($, live)
    return yield* agentStep($, live, { ...e, agentId }, next)
  }).catch(async function* ($, e, next) {
    const held = e.agentId === undefined || next.called ? null : closedRequest(live, e.model)
    if (held && 'answer' in held) return yield* answered(e, held.answer)
    return yield* next(held ? { ...e, model: held.model } : e)
  })

  on('turn.complete', async ($, e, next) => {
    const { agentId } = e
    if (agentId !== undefined) {
      await wake($, live)
      await runEnded($, live, desk, { ...e, agentId })
      refresh($, live, desk)
      return next(e)
    }
    isResting = true
    const done = await next(e)
    if (e.reason === 'answer') await afterTurn($, live)
    refresh($, live, desk)
    return done
  }).catch(($, e, next) => next(e))

  on('classic.PostModelSwitch', async ($, e, next) => {
    const done = await next(e)
    refresh($, live, desk)
    return done
  }).catch(($, e, next) => next(e))

  on('classic.Stop', async ($, e, next) => {
    await wake($, live)
    return beforeStop($, live, e, await next(e))
  }).catch(($, e, next) => next(e))

  on('session.compact', { agentId: /./ }, async ($, e, next) => {
    const { agentId } = e
    if (agentId === undefined) return next(e)
    await wake($, live)
    return compactAgent($, live, { ...e, agentId }, next)
  }).catch(($, e, next) => (next.called || !isLimited(live) ? next(e) : { skip: notCompacted('the plugin failed') }))

  // Answered here, with no model turn. The text is for the person, and Claude Code puts the plugin's name before it.
  on('command.run', { command: COMMAND }, async ($, e, next) => {
    await wake($, live)
    const { text, isSwitched } = await runCommand($, live, desk, e.args)
    if (isSwitched) refresh($, live, desk)
    return { text, isTextDisplayOnly: true }
  }).catch(($, e, next) => next(e))

  on('ui.render', { component: 'Welcome' }, ($, e, next) => {
    noteLogo(live, e.props)
    return next(e)
  }).catch(($, e, next) => next(e))
  // Drawn for the person only.
  on('ui.render', { component: 'ToolUse', props: { tool: 'Agent' } }, async ($, e, next) => drawCall($, e, await next(e)))
    .catch(($, e, next) => next(e))
  on('ui.render', { component: 'Pane', requestId: PANE }, ($, e) => drawPane($, e, actsOf($, live, desk), () => again($, desk)))
    .catch(($, e, next) => next(e))
  on('ui.render', { component: 'StatusLine' }, async ($, e, next) => drawStatus($, e, await next(e)))
    .catch(($, e, next) => next(e))
  on('ui.render', { component: 'AgentRow' }, async ($, e, next) => next({ ...e, props: { ...e.props, label: await labelled($, e) } }))
    .catch(($, e, next) => next(e))
  on('ui.render', { component: 'CommandOutput', props: { command: COMMAND } }, async ($, e, next) => await drawAnswer($, e) ?? next(e))
    .catch(($, e, next) => next(e))
  on('ui.render', { component: 'AskUserQuestion' }, async ($, e, next) => drawQuestion($, e, desk.asking, await next(e)))
    .catch(($, e, next) => next(e))
  on('ui.close', async ($, e, next) => {
    const done = await next(e)
    if (e.id === PANE && e.origin.kind === 'person') afterwards($, () => closedByHand($, desk))
    return done
  }).catch(($, e, next) => next(e))
}
