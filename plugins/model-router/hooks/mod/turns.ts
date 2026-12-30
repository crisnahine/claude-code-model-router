// The main conversation's prompts and turns, and each agent's requests.
import type { ApiMessage, ClassicResultOf, EngineInterface, HookStream, PromptSubmitInput, SessionStartInput, SkillPromptInput, TurnStartInput, TurnStepInput, TurnStepResult } from 'claude-code'
import { isOfOne, isSentOn } from '../core/after'
import { asking, atGuide, atStop, heldEffort, limitsIn, owed, unread } from '../core/book'
import type { Book, Want } from '../core/book'
import { isId } from '../core/ids'
import { isEffort } from '../core/levels'
import { hookNotice, moverText, notices } from '../core/notes'
import { isHandBack } from '../core/records'
import { hasUltrathink, modelsIn } from '../core/request'
import type { Setup } from '../core/setup'
import { given, isPlain, truthy } from '../core/text'
import { ASK, atEnd, isUnchecked } from '../core/work'
import { hookModels } from '../core/world'
import type { Desk } from './board'
import { beforeShell } from './changes'
import { askedBy, callsOf, findResumed, forkedOn, noteOther, noteSkill } from './conversation'
import { agents, dropGone, keepRow, takeStock } from './ends'
import { hasNewGuide } from './guide'
import { edit, effortNow, keepSession, load, look, loopOf, noteChosen, noteRun, noteTheirs, newRun, optionsAt, switches, tell, unheld, wantFor } from './live'
import type { Chosen, Held, Live, Loop, Picked } from './live'
import { commandLine } from './machine'
import { holdProgress } from './progress'
import { answered, capOf, closedRequest, hasLimits, holdRequest, requestDone } from './requests'
import { afterReport } from './results'
import { firstRun, noteHeld } from './spawns'
import { giveBackLast } from './searches'
import { holdTheirs, theirNotices } from './settings'
import { notice, policyOf, refresh } from './status'
import { sweep } from './storage'

const ROUTE = 'model-router:route'
const PAST = 3 // the runs of an agent whose ends can still be on their way
const PERSONS: readonly string[] = ['composer', 'bridge', 'sdk']

/** Holds a child open that Claude Code ends with this mod, however that goes: hook.sh works again once it is gone. */
async function holdMark($: EngineInterface, own: string): Promise<void> {
  const { token } = await $.process.open({ argv: ['sh', '-c', 'echo $$; read -r line'] })
  const piece = await $.process.read({ token })
  const child = 'text' in piece ? piece.text.trim() : ''
  if (/^\d+$/.test(child)) await $.env.set('MODEL_ROUTER_MOD', `${own} ${child}`)
}

/** Leaves the mark that keeps the settings hooks from doing this mod's work, once in each load of the mod. */
async function leaveMark($: EngineInterface, live: Live): Promise<void> {
  if (live.isMarked) return
  const { CLAUDE_PID: own = '' } = await $.process.hookEnv().catch((): Record<string, string> => ({}))
  live.isMarked = !!own
  await $.env.set('MODEL_ROUTER_MOD', own).catch(() => {})
  if (own) void holdMark($, own).catch(() => {})
}

/** How Claude Code starts a teammate in a pane, below the line with the turns: these flags come first, so a prompt that names them after a flag or in
 *  a later line is none. */
const MATE = /^.*\n(?:(?! --).)* --agent-id (?=\S+@\S)\S+ --agent-name \S+ --team-name /

/** Takes from the command line what nothing else tells: the models of --fallback-model, and whether Claude Code started this session as
 *  a teammate in a terminal pane of its own. A model outside the limits is never used, so words of the prompt that look like the flag do no harm. */
async function readStart($: EngineInterface, live: Live, canBeMate: boolean): Promise<void> {
  const started = await commandLine($)
  live.seen.chain = / --fallback-model[= ](\S+)/.exec(started)?.[1]?.split(',')
  live.mate = canBeMate && MATE.test(started) ? unheld() : undefined
}

/** Whether an app started this session for a person, which it says only later. What runs in such a session has the same variables, a `claude -p` too, and CLAUDECODE besides
 *  (measured on 2.1.358). */
async function isApps($: EngineInterface, live: Live): Promise<boolean> {
  if (!['settings', 'plugins'].includes(await optionsAt($)) || truthy(await $.env.get('CLAUDECODE'))) return false
  const started = `${await commandLine($)} `
  const effort = / --effort[= ](\S+) /.exec(started)?.[1]
  if (live.typed === undefined && isEffort(effort)) live.typed = effort // an app draws no logo that names it
  return !/ (?:-p|--print) /.test(started)
}

/** The session opens: what the person is told of it, and the settings hooks stand aside. */
export async function opened($: EngineInterface, live: Live, { isInteractive }: SessionStartInput): Promise<void> {
  // A session that an app draws says of itself that it is not interactive.
  live.isTerminal = isInteractive
  live.isInteractive ||= isInteractive || await $.session.surfaces().then(({ length }) => length > 0, () => false)
  if (!isInteractive && (switches(live).sessionRouting === 'auto' || switches(live).promptEffort === 'on')) live.isApps = await isApps($, live).catch(() => false)
  await leaveMark($, live)
  await giveBackLast($, live)
  $.ui.invalidate('tool.describe') // the answer of a load before this one
  live.runsAsAgent = await $.session.info().then(({ agentType }) => !!agentType, () => false)
  const canBeMate = isInteractive && truthy(await $.env.get('CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS').catch(() => undefined)) // whose prompts choose neither model nor effort
  if (hasLimits(live) || (canBeMate && (switches(live).sessionRouting !== 'off' || switches(live).promptEffort === 'on'))) { // also with the routing off, which /model-router on can turn on
    const read = readStart($, live, canBeMate).catch(() => {})
    if (canBeMate) await read // its first request is held too
  }
  await findResumed($, live).catch(() => {})
  keepSession($, live)
  await takeStock($, live)
  await holdProgress($, live)
  void sweep($, Date.now())
  const found = await look($, live)
  const off = await holdTheirs($, live, found)
  keepSession($, live) // with the advisor that a terminal started with
  if (found.world.options.mode === 'auto') await notice($, live, theirNotices(live, found, off))
}

/** Before a request: a project's advisor can come while the session runs, and Claude Code's merge of its settings can write over the variable that
 *  turns one off. Asks nothing where neither can be. Never throws. */
export async function checkAdvisor($: EngineInterface, live: Live): Promise<void> {
  const isOut = !live.isTerminal && live.merged.isAsked // of the settings, as Claude Code merges them
  if (!capOf(live) || (!live.advisor && (live.isTerminal || isOut))) return
  await look($, live).then(async found => {
    const { setup, world: { theirs: { advisor, vast } } } = found
    const off = await holdTheirs($, live, found)
    if (advisor && off !== 'theirs' && (off || isOut)) await notice($, live, notices(setup, { advisor, ...(vast ? { vast } : {}) }, { steps: true, hooks: live.merged.isAsked, advisor: off ? 'off' : 'out' }))
  }).catch(() => {})
}

/** What Claude reads beside a prompt that enters the main conversation, and the record as it was before that was said. */
export async function beforePrompt($: EngineInterface, live: Live, { text, origin, command, turnId }: PromptSubmitInput): Promise<{ said: string[]; before?: Book }> {
  const { queued } = live
  if (queued) handedOver(live, (await messagesNow($)).slice(queued.from))
  if (queued && live.queued === queued) notRead($, live, queued.before)
  const isPersons = PERSONS.includes(origin.kind)
  // Claude Code notes the word in a row of its own. It writes none in a turn under way that the word doesn't raise, and in some setups this mod
  // hears of none.
  if (isPersons && hasUltrathink(text)) live.isAsked = true
  if (!isPersons) noteOther(live, text)
  else live.others.delete(text)
  if (isPersons && turnId !== undefined) [live.turn.isJoined, live.sortedTo] = [true, undefined]
  // Its own skill loads after this. One that loaded before started an agent, or is in the file of one, and no turn here took it (measured on 2.1.358).
  if (command) Object.assign(live, { skills: undefined, loaded: null })
  await load($, live)
  const policy = command?.name === ROUTE ? [`Model Router's policy here:\n\n${await policyOf($, live)}`] : [] // under the line the skill's text names
  const { mode, verifyGate } = switches(live)
  const isOn = mode === 'auto'
  const { setup } = await look($, live)
  if (isOn && isPersons && modelsIn(setup.reg, text).length) void edit($, live, book => asking(book, setup.reg, text))
  const isReport = isOn && (origin.kind === 'task-notification' || (origin.kind === 'peer' && isHandBack(text)))
  const offers = isReport ? await afterReport($, live, text) : []
  const isMoved = await hasNewGuide($, live, setup)
  if (!isReport && !live.book.lines.length && !isMoved) return { said: policy }
  let before: Book | undefined
  const said = await tell($, live, book => {
    before = book
    const guide = atGuide(book, setup)
    const due = owed(guide.book, verifyGate, isReport, Date.now())
    return { book: due.book, said: [...guide.said, ...due.said] }
  })
  if (before && said.length && isPersons && turnId !== undefined) live.queued = { said: said.at(-1)!, before, from: (await messagesNow($)).length || Infinity }
  return { said: [...policy, ...offers, ...said], before }
}

/** The conversation as Claude gets it, none where it can't be read. */
async function messagesNow($: EngineInterface): Promise<ApiMessage[]> {
  return $.session.messages({ as: 'api' }).catch(() => [])
}

/** Claude Code hands Claude what hooks put beside a prompt. One typed over a turn waits until then, and the person can take it back. A row tells of
 *  it, which this mod doesn't hear of in some setups. There the messages since then show it at the next prompt, and not those before, where the
 *  same may have been said. */
export function handedOver(live: Live, content: unknown): void {
  if (live.queued && JSON.stringify(content).includes(JSON.stringify(live.queued.said).slice(1, -1))) live.queued = undefined
}

/** The prompt never reached Claude, so nothing beside it was read. */
export function notRead($: EngineInterface, live: Live, before: Book): void {
  live.queued = undefined
  void edit($, live, book => unread(book, before))
}

/** The main conversation's turn is over, and with it the effort a skill set for it: the next one runs at the session's own again. What its prompt chose goes where no
 *  answer came. */
export function turnOver(live: Live): void {
  live.turn.undo?.()
  if (live.turn.chosen !== 'no') Object.assign(live, live.own === undefined ? { isShown: false } : { effort: live.own })
  Object.assign(live, { turn: { ...live.turn, chosen: 'no', isOver: true, undo: undefined }, loaded: null, skills: undefined })
}

/** The main conversation's turn begins. The text of one that skills start opens with the name of the last, and each was loaded just before. */
export async function mainTurn($: EngineInterface, live: Live, { text }: TurnStartInput): Promise<void> {
  live.heardStop = false
  const chosen = /^\s*<command-message>/.test(text) ? live.loaded ?? 'unknown' : 'no'
  const asked = askedBy(live, text)
  turnOver(live)
  // The choice that the person gave back is for the next prompt of theirs that gets an answer, and not for a turn that nobody typed.
  const undo = (): void => { live.turn.isFreed = true }
  live.turn = { steps: 0, chosen, ...asked, ...(!live.turn.isFreed ? {} : asked.asks === undefined ? { isFreed: true } : { undo }) }
  live.listed.clear()
  await load($, live)
  void dropGone($, live)
  if (live.isQuiet) void holdProgress($, live) // in case nothing told of an agent's end
}

export function agentTurn($: EngineInterface, live: Live, agentId: string, { text, turnId }: TurnStartInput): void {
  const loop = loopOf(live, agentId)
  const { run } = loop
  if (!run.startedAt) firstRun($, live, agentId, text)
  if (run.startedAt || run.models.length) {
    run.effort = effortNow(loop)
    loop.past = [...loop.past, run].slice(-PAST)
  }
  loop.run = { ...newRun(), turnId, startedAt: Date.now() }
  loop.held = loop.ownHeld // a chain's model was for the last run alone
  void beforeShell($, live, agentId)
}

/** Claude Code loads a skill: for the turn that it starts, for what calls the Skill tool now, or for an agent whose file lists it, where its effort
 *  doesn't count. One with `context: fork` sets it for an agent of its own. */
export function skillLoaded($: EngineInterface, live: Live, e: SkillPromptInput): void {
  const { skill, frontmatter, frontmatterProblem } = e
  const { effort, context, hooks } = frontmatter
  noteSkill(live, e)
  // One of type `agent` is told of once it ran, by a settings hook. Nothing else tells of one of type `prompt`.
  const models = hooks && capOf(live) ? hookModels(hooks, ['prompt']) : []
  if (models.length) void look($, live).then(({ setup }) => notice($, live, hookNotice(setup, isPlain(skill) ? `the skill ${skill}` : 'a skill', models))).catch(() => {})
  const sets = context === 'fork' ? 'no' : given(effort) ? 'yes' : frontmatterProblem ? 'unknown' : 'no'
  live.hearsSkills = true
  const calls = callsOf(live, skill)
  if (!calls.length && (!live.loaded || live.loaded === 'no')) live.loaded = sets
  if (sets !== 'no') for (const { agentId } of calls) skillSets($, live, agentId, sets)
}

/** A skill that the Skill tool loaded sets the effort of what called it, or may do so. */
function skillSets($: EngineInterface, live: Live, agentId: string | undefined, sets: Chosen): void {
  if (agentId === undefined) live.turn.chosen = sets
  else noteRun($, live, agentId, true)
}

/** The Skill tool ran. Where the mod doesn't hear of a skill's loading, nothing tells what that one set. */
export function skillRan($: EngineInterface, live: Live, agentId: string | undefined): void {
  if (!live.hearsSkills) skillSets($, live, agentId, 'unknown')
}

/** A request of the main conversation: how many the turn has, and the effort it runs at. Where nothing else set another one since the last, a
 *  skill did, such as one of Claude Code's own, which tells nothing of its effort. Or somebody edited a settings file, so what the session had
 *  before doesn't count on. */
export function mainStep(live: Live, { effort: sent, index, model }: TurnStepInput): void {
  const effort = isEffort(sent) ? sent : null
  Object.assign(live.turn, { steps: index + 1, model })
  if (live.isAsked && live.turn.chosen === 'no') live.turn.chosen = 'unknown'
  live.isAsked = false
  // An effort that changed since the last prompt is the person's. A command can set one and not say so, as /team-onboarding does (measured on 2.1.358).
  if (index === 0 && live.turn.chosen === 'no' && live.turn.args === undefined) {
    if (live.pick?.model === model && live.pick.effort !== effort) noteTheirs(live)
    // The rows count again on another model, since the guard can hide that its level was picked with it.
    const isGiven = !!live.pick?.isGiven && (!live.pick.model || live.pick.model === model)
    live.pick = { isTheirs: false, ...live.pick, isGiven, model, effort }
  }
  const isOther = live.isShown && effort !== live.effort
  if (live.turn.chosen === 'no') live.own = isOther ? undefined : effort
  if (isOther) live.turn.chosen = 'yes'
  live.effort = effort
  live.isShown = true
}

type AgentStep = TurnStepInput & { agentId: string }
type Sends = ((e: TurnStepInput) => HookStream<any, TurnStepResult>) & { trace?: readonly { plugin: string; received: { model?: string } }[] }

/** Shows the effort Claude Code picked for a request. Its list has the request once the reply begins. */
async function notePick($: EngineInterface, live: Live, desk: Desk, agentId: string, picked: Picked): Promise<void> {
  const last = (await agents($)).find(({ id }) => id === agentId)?.lastRequest
  if (!last || last.at < picked.at) return
  const effort = isEffort(last.effort) ? last.effort : null
  if (effort === picked.effort) return
  picked.effort = effort
  refresh($, live, desk)
}

/** A reply as it streams, with `begun` called at its first piece. */
async function* streamed(reply: HookStream<any, TurnStepResult>, begun: () => void): AsyncGenerator<any, TurnStepResult, unknown> {
  let isFirst = true
  for await (const piece of reply) {
    if (isFirst) begun()
    isFirst = false
    yield piece
  }
  return reply.result
}

/** Asks Claude Code once, before an agent is first held, whether somebody set its effort after all, such as another mod. */
async function askList($: EngineInterface, live: Live, agentId: string, loop: Loop): Promise<void> {
  loop.isListed = true
  if (given((await agents($)).find(({ id }) => id === agentId)?.effort)) noteChosen($, live, agentId)
}

/** What a request of an agent on `model` is to go out at now: the options may have changed since its call, Claude Code may have moved the agent to
 *  another model, and with routing off nothing is held. */
async function wantNow($: EngineInterface, live: Live, { want, first }: Loop, model: string): Promise<Want | undefined> {
  if (!want?.most) return want
  const { most, ...set } = want
  if (switches(live).mode !== 'auto') return set
  const agentEffort = live.agentEffort ?? await look($, live).then(({ world }) => world.options.agentEffort, () => null)
  if (!agentEffort) return want
  if (agentEffort === 'session') return set
  if (agentEffort === most && first === model) return want
  const reg = await look($, live).then(({ setup }) => setup.reg, () => null)
  return { ...want, most: reg?.takesOn(reg.family(model), agentEffort) ?? most }
}

/** Tells the person of a mod after this one that took a request outside the limits. */
async function tellMover($: EngineInterface, live: Live, sent: string, trace: Sends['trace'] = []): Promise<void> {
  const at = trace.findIndex(({ received }) => received?.model !== undefined && received.model !== sent)
  if (at > 0 && closedRequest(live, trace.at(-1)!.received.model ?? sent)) await notice($, live, [moverText(trace[at - 1]!.plugin, !live.merged.isAsked)])
}

/** What this machine's settings say of the models of a run; no where they can't be read. */
function isSo($: EngineInterface, live: Live, asks: (setup: Setup) => boolean): Promise<boolean> {
  return look($, live).then(({ setup }) => asks(setup), () => false)
}

/** A request of an agent, held to the limits and to the effort its call was given. */
export async function* agentStep($: EngineInterface, live: Live, desk: Desk, asked: AgentStep, next: Sends): AsyncGenerator<any, TurnStepResult, unknown> {
  const e = { ...asked, model: await forkedOn($, live, desk, asked) }
  const held = await holdRequest($, live, e)
  const loop = loopOf(live, e.agentId)
  const { run } = loop
  if (held && 'answer' in held) {
    run.isStopped = true
    return yield* answered(e, held.answer)
  }
  if (held && !loop.startedOn) await noteHeld($, live, desk, e.agentId, e.model, held)
  const current = isEffort(e.effort) ? e.effort : null
  loop.isWorking = true
  if (loop.isOver || live.isQuiet) await holdProgress($, live)
  loop.want = wantFor(live, e.agentId)
  const model = held?.model ?? e.model
  let want = await wantNow($, live, loop, model)
  if (heldEffort(want, current) && !loop.isListed && want?.most) {
    await askList($, live, e.agentId, loop)
    want = await wantNow($, live, loop, model)
  }
  const effort = heldEffort(want, current)
  const [shown, was, asks] = [effortNow(loop), loop.picked, `${e.model} ${model} ${current}`]
  // Claude Code picks the effort of a request that the router moves and sets none for. And it sends each later request of a run at the effort the
  // run has, whatever that one asks for, but on an older model, on one it fell back to, and after a skill, a stopped answer or a `SubagentStop` hook (measured
  // on 2.1.358). Its list tells.
  const isLater = e.index > 0
  const isSure = (model === e.model || !!effort) && (!isLater || (effort ?? current) === shown)
  const isLike = was?.like === asks
  const picked = isSure ? undefined : { like: isLater && !isLike ? '' : asks, at: Date.now(), effort: isLater ? (run.models.includes(model) ? shown : null) : isLike ? was.effort : null }
  Object.assign(loop, { effort: effort ?? current, own: current, picked })
  if (run.models.at(-1) !== model || effortNow(loop) !== shown) refresh($, live, desk)
  const before = run.unanswered
  if (before && before !== model && await isSo($, live, setup => isOfOne(setup, before, model))) run.went.pop()
  run.models.push(model)
  run.went.push(model)
  run.unanswered = model
  loop.heard = (loop.heard ?? new Set()).add(model)
  const reply = next({ ...e, model, ...(effort ? { effort } : {}) } as TurnStepInput)
  const done = yield* picked ? streamed(reply, () => { void notePick($, live, desk, e.agentId, picked) }) : reply
  const ran = done.usage?.model // another one where Claude Code fell back
  if (ran) {
    const isOn = ran !== model && (isId(model) || !ran.includes(model)) && await isSo($, live, setup => isSentOn(setup, model, ran))
    run.unanswered = undefined
    run.models.push(ran)
    if (isOn) run.went.pop()
    run.went.push(ran)
    loop.heard.add(ran)
    if (ran !== model) refresh($, live, desk)
  }
  requestDone(live, e.agentId, done)
  await tellMover($, live, model, next.trace)
  await keepRow($, live, e.agentId)
  return done
}

/** A request of a teammate that Claude Code runs in a terminal pane: a session of its own, whose main conversation is the agent. With another model
 *  from /model it begins anew, and only a fallback has moved it. */
export async function* mateStep($: EngineInterface, live: Live, mate: Held, e: TurnStepInput, next: Sends): AsyncGenerator<any, TurnStepResult, unknown> {
  if (mate.first !== null && mate.first !== e.model && await $.session.model().catch(() => null) === e.model) Object.assign(mate, { first: null, sent: null, count: null })
  const held = await holdRequest($, live, e)
  if (held && 'answer' in held) return yield* answered(e, held.answer)
  const model = held?.model ?? e.model
  const done = yield* next({ ...e, model })
  requestDone(live, undefined, done)
  await tellMover($, live, model, next.trace)
  return done
}

type Task = { type: string }
type Stop = { background_tasks?: readonly Task[] }

/** Whether an agent still works. A teammate stands among the tasks as long as it is there, so the list of agents tells whether each one
 *  waits for a message. */
async function hasOthers($: EngineInterface, tasks: readonly Task[]): Promise<boolean> {
  const agents = tasks.filter(({ type }) => type !== 'shell' && type !== 'monitor')
  if (!agents.length || agents.some(({ type }) => type !== 'teammate')) return agents.length > 0
  const listed = await $.agent.list().catch(() => [])
  const mates = listed.filter(({ kind, taskStatus }) => kind === 'in_process_teammate' && (taskStatus === 'running' || taskStatus === 'pending'))
  return mates.length < agents.length || mates.some(({ status }) => status !== 'idle')
}

/** Whether an ask could cost what started this run its answer: half of what the run may take is used. Below that, a check and the answer after
 *  it always fit. */
async function isShort($: EngineInterface, live: Live): Promise<boolean> {
  if (live.isInteractive || !isUnchecked(live.book.work)) return false
  const [started, { cost }, messages] = await Promise.all([commandLine($), $.session.usage(), $.session.messages()])
  const { turns, usd } = limitsIn(started, messages.filter(({ role }) => role === 'user').map(({ text }) => text))
  return live.turn.steps * 2 >= turns || (cost?.usd ?? 0) * 2 >= usd
}

/** Claude is about to finish: what its agents changed gets a check first. An ask counts as the check, so it can't come twice for the same
 *  work, also where another Stop hook, such as a /goal's, sends Claude back each time. */
export async function beforeStop($: EngineInterface, live: Live, { background_tasks = [] }: Stop, done: ClassicResultOf['classic.Stop']): Promise<ClassicResultOf['classic.Stop']> {
  live.heardStop = true
  const isPaused = await hasOthers($, background_tasks) || await isShort($, live).catch(() => false)
  const said = atEnd(await tell($, live, book => atStop(book, switches(live), isPaused, Date.now())), live.isInteractive)
  return said.length ? { ...done, additionalContext: [...(done.additionalContext ?? []), ...said] } : done
}

/** The same where Claude Code passed the Stop event over: the ask comes as a prompt of its own. */
export async function afterTurn($: EngineInterface, live: Live): Promise<void> {
  if (live.heardStop) return
  const isPaused = Object.keys(live.book.runs.out).length > 0 || await isShort($, live).catch(() => false)
  const said = await tell($, live, book => atStop(book, switches(live), isPaused, Date.now()))
  if (said.includes(ASK)) await $.prompt.submit({ text: atEnd(said, live.isInteractive).join('\n'), wait: false })
}
