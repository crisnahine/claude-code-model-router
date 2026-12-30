// Model Router's mod: hears Claude Code's events and hands each to the part that answers it. Where a part fails, the event goes on as
// it came. Claude Code silently drops the whole mod if $ is passed to anything but a function declaration at the top level of a file.
import type { Caught, EngineInterface, Register } from 'claude-code'
import { unmarked } from './core/text'
import { reset, switchTo } from './mod/actions'
import type { Outcome } from './mod/actions'
import { bringBack, focusOn, forget, keepClosed, labelNow, leaveStages, openAtStart, openGroup, PANE, putAway, shut, takeBoard, unfold, woke } from './mod/board'
import type { Desk } from './mod/board'
import { ARGUMENTS, COMMAND, DESCRIPTION, runCommand } from './mod/command'
import { compactAgent, notCompacted } from './mod/compaction'
import { countAsked, findResumed, mainRequest, noteCommand, noteSwitch } from './mod/conversation'
import { eased, keepTheirs, nameAhead } from './mod/ease'
import { noteChange, noteFlag, noteLogo } from './mod/effort'
import { countSoFar, keepCounted, keepTypes, reports, runEnded, waits } from './mod/ends'
import { compacted, described, listed } from './mod/guide'
import { attached, offered } from './mod/lean'
import { begin, edit, effortNow, forgetSession, keepSession, load, ownOf, switches, wake } from './mod/live'
import type { Live } from './mod/live'
import { noteFailure } from './mod/machine'
import { lookOf, nextLook, settleLook, takeUnsaved } from './mod/looks'
import { signed, told } from './mod/names'
import { isOffered, offer, withdraw } from './mod/offer'
import { holdProgress } from './mod/progress'
import { answered, blindHold, isLimited } from './mod/requests'
import { giveBack } from './mod/searches'
import { notStarted, spawn, withSkillsNote } from './mod/spawns'
import { heldSettings, holdAdvisor, lateNow } from './mod/settings'
import { again, notice, refresh, tellGone, watchModel } from './mod/status'
import { written } from './mod/storage'
import { toolCall } from './mod/tools'
import { afterTurn, agentStep, agentTurn, beforePrompt, beforeStop, checkAdvisor, handedOver, mainStep, mainTurn, mateStep, notRead, opened, skillLoaded, turnOver } from './mod/turns'
import { drawAnswer, drawCall, drawOffer, drawPane, drawStatus, labelled } from './view/draw'
import type { Acts } from './view/facts'
import { plainLook } from './view/looks/index'

/** The `.catch` of a hook that holds no limit: the event goes on as it came. */
function passed<E, R>($: EngineInterface, e: E, next: ((e: E) => R) & Caught): R {
  noteFailure($, next.error)
  return next(e)
}

/** Runs `task` once the calling hook has returned, so nothing waits on it. */
function afterwards($: EngineInterface, task: () => Promise<unknown>): void {
  $.clock.after(0, () => { task().catch((error: unknown) => noteFailure($, { kind: 'throw', message: String(error) })) })
}

/** What a person at the prompt gets as the session opens: the status line and the pane. */
async function greet($: EngineInterface, live: Live, desk: Desk): Promise<void> {
  await takeUnsaved($, live).catch(() => {})
  refresh($, live, desk)
  await openAtStart($, desk).then(() => offer($, live))
  await tellGone($, live)
}

/** Draws the pane again after a button's work, and says in a toast what it can't show: that nothing changed, or that something does only later. */
async function pressed($: EngineInterface, live: Live, desk: Desk, work: Promise<Outcome>): Promise<void> {
  const { unseen } = await work
  refresh($, live, desk)
  if (unseen) $.ui.toast(unmarked(unseen))
}

/** What the pane's buttons do. Each is drawn again by what it changed. */
function actsOf($: EngineInterface, live: Live, desk: Desk): Acts {
  return {
    route: to => pressed($, live, desk, switchTo($, live, desk, to)).then(() => focusOn($, `route-${to === 'off' ? 'auto' : 'off'}`)),
    retry: () => pressed($, live, desk, reset($)),
    close: () => shut($, desk).then(() => offer($, live)),
    unfold: id => unfold($, id),
    open: (key, isDesktop) => openGroup($, key, isDesktop),
    putAway: sights => putAway($, sights),
    look: isUnnamed => nextLook($, live, isUnnamed),
  }
}

export const register: Register = (on, options) => {
  const live = begin(options)
  const asked: Desk['asked'] = id => {
    const loop = live.loops.get(id)
    return loop && { models: loop.run.models, effort: effortNow(loop) }
  }
  const desk: Desk = { load: Date.now(), routes: new Map(), calls: new Map(), seen: new Map(), past: [], routing: () => switches(live).mode === 'auto', asked, own: model => ownOf(live, model), sent: {}, isQuiet: () => !!live.isQuiet }

  on('session.start', async ($, e, next) => {
    const done = await next(e)
    await takeBoard($, desk)
    await wake($, live)
    await settleLook($, live).catch(() => {})
    // Not `immediate`: Claude reads the answer of a command that ran during its turn.
    await $.command.register({ name: COMMAND, description: DESCRIPTION, argumentHint: ARGUMENTS }).catch(() => {})
    await opened($, live, e)
    if (live.isInteractive) afterwards($, () => greet($, live, desk))
    return done
  }).catch(passed)

  // An app joins the session after it started, or a phone beside the terminal.
  on('session.attach', async ($, e, next) => {
    const done = await next(e)
    if (live.isInteractive) refresh($, live, desk)
    else {
      live.isInteractive = true
      afterwards($, () => greet($, live, desk))
    }
    return done
  }).catch(passed)

  on('session.end', async ($, e, next) => {
    const isLast = e.reason !== 'clear' && e.reason !== 'resume'
    countAsked($, live)
    // Turned off, and maybe on again, while an agent is on its first run: that run is counted whole once it ends.
    const listed = await (e.reason === 'unload' ? leaveStages($) : countSoFar($, live, isLast)) ?? []
    await live.saving
    if (e.reason === 'unload') await Promise.all([giveBack($, live), holdAdvisor($, live), holdProgress($, live, true)]) // no variable stays as this mod set it
    if (isLast) {
      await written()
      return next(e)
    }
    // Before the others hear it, since nothing runs after one that takes longer than Claude Code waits. The store's writes go on by themselves. Claude Code
    // never lists a workflow's agent, so after a reload only its kept type tells of one that may still be at work.
    if (e.reason === 'clear') await keepTheirs($, live).catch(() => {})
    forgetSession(live, e.reason === 'clear', (id, { isWorking, isOld, agent, isCounted }) => isWorking || waits(listed, id) || (!!isOld && !!agent && !isCounted))
    forget(desk, listed)
    const done = await next(e)
    refresh($, live, desk)
    return done
  }).catch(passed)

  // A rewind, a resume or a branch puts another record in place, and with it whether routing is on. Where another mod read its own record in
  // this event, each read until the event is over finds what stood before.
  on('session.load', async ($, e, next) => {
    const done = await next(e)
    if (done.skip === undefined) {
      live.sortedTo = undefined // it can be from after the point that a rewind goes back to
      if (live.typed === null) live.pick = { isTheirs: false, ...live.pick, isGiven: !e.messages || e.messages.length > 0 }
      afterwards($, () => {
        // Of the agents that go on in another conversation.
        keepCounted($, live)
        keepTypes($, live)
        // An event of one of them can have woken the mod before the new conversation was there.
        if (done.id && done.id !== live.id) Object.assign(live, { loading: undefined, id: null, open: null })
        return (live.loading ? load($, live) : wake($, live)).then(async () => {
          if (e.id !== undefined && !e.messages) { // by /resume, and not a rewind
            await findResumed($, live).catch(() => {})
            // Whose model the conversation before was on says nothing of one that was never moved.
            if (live.resumed && !live.book.stay) live.resumed = { on: live.resumed.on }
          }
          keepSession($, live)
          await keepClosed($, desk)
          await settleLook($, live)
          if (live.said?.by) await edit($, live, book => book) // what the person picked, which the record that was read may lack
          refresh($, live, desk)
          // The conversation before may have had the routing off as Claude Code merged its settings.
          if (switches(live).mode === 'auto') await notice($, live, lateNow(live, true))
        })
      })
    }
    return done
  }).catch(passed)

  on('prompt.submit', async ($, e, next) => {
    await wake($, live)
    const { said, before } = await beforePrompt($, live, e)
    const done = await next(said.length ? { ...e, context: [...(e.context ?? []), ...said] } : e)
    if (before && done.drop !== undefined) notRead($, live, before)
    return done
  }).catch(passed)

  on('session.append', { door: ['hook-context', 'attachment', 'command'] }, async ($, e, next) => {
    if (e.door === 'hook-context') handedOver(live, e.message.content)
    else if (e.agentId === undefined && e.door === 'command') await noteCommand($, live, desk, e)
    else if (e.message.name === 'ultrathink_effort' && e.agentId === undefined) live.isAsked = true
    return next(e)
  }).catch(passed)

  on('agent.offer', ($, e, next) => {
    live.offers.set(e.agent, { source: e.source, description: e.description, plugin: e.provider.plugin })
    return next(e)
  })

  on('tool.describe', { tool: /^(?:Agent|Workflow)$/ }, async ($, e, next) => described($, live, e.tool, await next(e)))
    .catch(passed)

  on('tool.offer', { tool: 'ReportFindings', for: 'list' }, ($, e, next) => offered($, live, e, next)).catch(passed)

  on('prompt.attachment', { type: ['instructions', 'skill_listing'] }, ($, e, next) => attached($, live, e, next)).catch(passed)

  on('attribution.text', ($, e, next) => {
    nameAhead($, live, next.signal)
    return signed($, live, desk, e, next)
  }).catch(passed)
  on('prompt.attachment', { type: 'remote_session_change' }, ($, e, next) => {
    nameAhead($, live, next.signal)
    return told($, live, desk, e, next)
  }).catch(passed)
  on('prompt.attachment', { type: 'agent_listing_delta' }, ($, e, next) => listed($, live, e, next)).catch(passed)

  on('tool.call', ($, e, next) => toolCall($, live, e, next)).catch(passed)

  on('agent.spawn', async ($, e, next) => {
    await wake($, live)
    const done = await spawn($, live, desk, e, next)
    if (e.workflow && done?.deny === undefined && done.agentId) keepTypes($, live, [done.agentId])
    refresh($, live, desk)
    return done
    // Each request of a run that goes on is held by itself.
  }).catch(($, e, next) => {
    noteFailure($, next.error)
    return next.called || e.resume || !isLimited(live) ? next(e) : { deny: notStarted }
  })

  on('skill.prompt', async ($, e, next) => {
    await wake($, live)
    skillLoaded($, live, e)
    return next(e)
  }).catch(passed)

  on('turn.start', async ($, e, next) => {
    await wake($, live)
    if (e.agentId !== undefined) {
      agentTurn($, live, e.agentId, e)
      woke(desk, e.agentId, e.text, Date.now())
      refresh($, live, desk)
    } else {
      await mainTurn($, live, e)
    }
    return next(e)
  }).catch(passed)

  on('turn.step', async function* ($, e, next) {
    const { agentId } = e
    await wake($, live)
    await checkAdvisor($, live)
    if (agentId === undefined) {
      mainStep(live, e)
      return yield* live.mate ? mateStep($, live, live.mate, e, next) : mainRequest($, live, desk, e, eased($, live, e, next))
    }
    return yield* agentStep($, live, desk, { ...e, agentId }, next)
  }).catch(async function* ($, e, next) {
    noteFailure($, next.error)
    const held = next.called || (e.agentId === undefined && !live.mate) ? null : await blindHold($, live, e.model, next.budget.remainingMs)
    if (held && 'answer' in held) return yield* answered(e, held.answer)
    return yield* next(held ? { ...e, model: held.model } : e)
  })

  on('agent.report', async ($, e, next) => {
    await wake($, live)
    await reports($, live, e)
    return next(e)
  }).catch(passed)

  on('turn.complete', async ($, e, next) => {
    const { agentId } = e
    if (agentId !== undefined) {
      await wake($, live)
      try {
        await runEnded($, live, desk, { ...e, agentId })
      } finally {
        if (isLimited(live)) await holdProgress($, live)
      }
      refresh($, live, desk)
      return next(e)
    }
    const done = await next(e)
    turnOver(live)
    countAsked($, live)
    keepSession($, live)
    if (e.reason === 'answer') await afterTurn($, live)
    refresh($, live, desk)
    return done
  }).catch(passed)

  on('classic.PostModelSwitch', async ($, e, next) => {
    const done = await next(e)
    noteChange($, live)
    await noteSwitch($, live, desk, e)
    refresh($, live, desk)
    return done
  }).catch(passed)

  // A setting changed while the session is open counts in the pane at once, such as the one for less motion.
  on('classic.ConfigChange', async ($, e, next) => {
    const done = await next(e)
    refresh($, live, desk)
    return done
  }).catch(passed)

  // `agent.spawn` tells of every agent but one that a skill runs in.
  on('classic.SubagentStart', async ($, e, next) => {
    await wake($, live)
    return withSkillsNote(live, e, await next(e))
  }).catch(passed)

  on('classic.Stop', async ($, e, next) => {
    await wake($, live)
    return beforeStop($, live, e, await next(e))
  }).catch(passed)

  on('session.compact', async ($, e, next) => {
    const { agentId, trigger } = e
    if (agentId === undefined) {
      const done = await (live.mate ? compactAgent($, live, e, next) : next(e))
      // The one made ahead of time installs nothing.
      if (done.skip === undefined && trigger !== 'precompute') await compacted($, live)
      return done
    }
    await wake($, live)
    return compactAgent($, live, e, next)
  }).catch(($, e, next) => {
    noteFailure($, next.error)
    return next.called || (e.agentId === undefined && !live.mate) || !isLimited(live) ? next(e) : { skip: notCompacted('the plugin failed') }
  })

  // One hook with a list of the two names. With a second hook, Claude Code shows /model-router without the words typed after it, and with a
  // pattern or no filter it leaves out those of every other plugin's command.
  on('command.run', { command: [COMMAND, 'effort'] }, async ($, e, next) => {
    if (e.command === 'effort') {
      const done = await next(e)
      noteChange($, live, e.args)
      live.isPicking = !e.args.trim()
      refresh($, live, desk)
      return done
    }
    // Answered here, with no model turn. The text is for the person, and Claude Code puts the plugin's name before it.
    await load($, live)
    const { text, isSwitched } = await runCommand($, live, desk, e.args)
    if (isSwitched) refresh($, live, desk)
    return { text, isTextDisplayOnly: true }
  }).catch(passed)

  // Claude Code reads its settings again once one changed. An app's own control for the effort sets it there, and nothing else tells of it.
  on('settings.read', async ($, e, next) => {
    const done = await next(e)
    if (next.origin.plugin !== 'engine') return done
    if (noteFlag($, live, e.layers.find(({ source }) => source === 'flag')?.settings.effortLevel)) refresh($, live, desk)
    return done.value ? { value: await heldSettings($, live, e.layers, done.value) } : done
  }).catch(passed)

  on('ui.render', { component: 'Welcome' }, ($, e, next) => {
    if (noteLogo($, live, e.props)) refresh($, live, desk)
    return next(e)
  }).catch(passed)
  // Drawn for the person only.
  on('ui.render', { component: 'ToolUse', props: { tool: 'Agent' } }, async ($, e, next) => drawCall($, e, await next(e), await lookOf($, live)))
    .catch(passed)
  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    if (e.surface === 'desktop') watchModel($, live, desk)
    withdraw($, desk)
    const look = await lookOf($, live)
    return drawPane($, e, actsOf($, live, desk), () => again($, desk), look.name === desk.faulted ? plainLook(look) : look)
  })
    .catch(async ($, e, next) => {
      noteFailure($, next.error)
      return drawPane($, e, actsOf($, live, desk), () => again($, desk), plainLook(await lookOf($, live)))
    })
  // What moves a picture runs apart from the mod, so no `.catch` hears of its failure. Claude Code draws the pane again after this.
  on('ui.fault', async ($, e, next) => {
    desk.faulted = e.element // the look's name, which is the key of its picture. Another look can be on by now
    $.ui.log(`Model Router: the pane goes on without its picture, since ${e.module} failed (${e.phase}): ${e.reason}`, { to: 'debug' })
    return next(e)
  }).catch(passed)
  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const under = await next(e)
    return await isOffered($, desk, e.props) ? drawOffer($, e, desk.plain, () => bringBack($, desk), under) : under
  })
    .catch(passed)
  on('ui.render', { component: 'StatusLine' }, async ($, e, next) => drawStatus($, e, await next(e), await lookOf($, live)))
    .catch(passed)
  on('ui.render', { component: 'AgentRow' }, async ($, e, next) => {
    const props = { ...e.props, label: labelNow(desk, e.props) }
    return next({ ...e, props: { ...props, label: await labelled($, { ...e, props }) } })
  })
    .catch(passed)
  on('ui.render', { component: 'CommandOutput', props: { command: COMMAND } }, async ($, e, next) => await drawAnswer($, e) ?? next(e))
    .catch(passed)
  on('ui.close', async ($, e, next) => {
    const done = await next(e)
    if (e.id === PANE && e.origin.kind === 'person') afterwards($, () => keepClosed($, desk, true).then(() => offer($, live)))
    return done
  }).catch(passed)
}
