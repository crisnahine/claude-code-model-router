// The main conversation's prompts and turns, and each agent's requests.
import type { ClassicResultOf, EngineInterface, PromptSubmitInput, SessionStartInput, TurnStartInput, TurnStepInput, TurnStepResult } from 'claude-code'
import { asking, atPrompt, atStop, compacted, heldEffort, unread } from '../core/book'
import type { Book } from '../core/book'
import { isEffort } from '../core/levels'
import { notices } from '../core/notes'
import type { Setup } from '../core/setup'
import { ASK } from '../core/work'
import type { Counter } from './delegation'
import { dropGone, takeStock } from './ends'
import { edit, load, look, loopOf, OWN, sceneOf, switches, tell } from './live'
import type { Live } from './live'
import { answered, holdRequest, requestDone } from './requests'
import { firstWant } from './spawns'
import { routeFacts } from './status'
import { sweep } from './storage'

const ROUTE = 'model-router:route'
const PERSONS: readonly string[] = ['composer', 'bridge', 'sdk']

/** Whether an app draws the session, which says of itself that it is not interactive. */
async function isDrawn($: EngineInterface): Promise<boolean> {
  return (await $.session.surfaces()).length > 0
}

/** The session opens: what the person is told of it, and the mark that keeps the settings hooks from doing this mod's work. */
export async function opened($: EngineInterface, live: Live, { isInteractive }: SessionStartInput): Promise<void> {
  live.isInteractive ||= isInteractive || await isDrawn($).catch(() => false)
  await $.process.hookEnv().then(({ CLAUDE_PID }) => $.env.set('MODEL_ROUTER_MOD', CLAUDE_PID ?? '')).catch(() => {})
  live.runsAsAgent = await $.session.info().then(({ agentType }) => !!agentType, () => false)
  await takeStock($, live)
  void sweep($, Date.now())
  const { setup, world } = await look($, live)
  if (world.options.mode === 'auto') for (const line of notices(setup, world.theirs)) $.ui.log(line)
}

/** What Claude reads beside a prompt that enters the main conversation, and the record as it was before that was said. */
export async function beforePrompt($: EngineInterface, live: Live, { text, origin, command }: PromptSubmitInput): Promise<{ said: string[]; before?: Book }> {
  await load($, live)
  const policy = command?.name === ROUTE ? [await routeFacts($, live)] : []
  if (switches(live).mode !== 'auto') return { said: policy }
  const isPersons = PERSONS.includes(origin.kind)
  if (command) {
    // The command's own text is what Claude reads, or nothing at all, as for /cost.
    live.turn.isTyped = true
    if (command.name === 'compact') void edit($, live, compacted)
    const { reg } = (await look($, live)).setup
    if (isPersons) void edit($, live, book => asking(book, reg, text))
    return { said: policy }
  }
  const scene = await sceneOf($, live, OWN)
  let before: Book | undefined
  const said = await tell($, live, book => {
    before = book
    return atPrompt(book, scene, { text, isPersons, isReport: origin.kind === 'task-notification' }, OWN)
  })
  return { said, before }
}

/** Another hook kept the prompt out, so nothing beside it was read. */
export function notRead($: EngineInterface, live: Live, before: Book): void {
  void edit($, live, book => unread(book, before))
}

/** The main conversation's turn begins. */
export async function mainTurn($: EngineInterface, live: Live, counter: Counter): Promise<void> {
  counter.restart()
  live.hasPrompt = true
  live.heardStop = false
  live.turn = { isTyped: live.turn.isTyped, own: null }
  await load($, live)
  void dropGone($, live)
  const { delegates, world } = await sceneOf($, live)
  counter.mode = !delegates ? 'off' : world.options.delegation === 'strict' ? 'strict' : 'on'
}

export function agentTurn($: EngineInterface, live: Live, agentId: string, { text }: TurnStartInput): void {
  Object.assign(loopOf(live, agentId), { models: [], startedAt: Date.now(), hasRead: false })
  firstWant($, live, agentId, text)
}

/** A request of the main conversation: the effort it runs at, which a skill can set for the turn, and whether the conversation lost
 *  its earlier messages. */
export function mainStep($: EngineInterface, live: Live, { effort: sent, messageCount }: TurnStepInput): void {
  const effort = isEffort(sent) ? sent : null
  const { turn } = live
  if (turn.effort === undefined) {
    if (turn.isTyped && live.effort && effort !== live.effort) turn.own = effort
    turn.isTyped = false
    turn.effort = effort
  } else if (effort !== turn.effort) turn.own = effort
  live.effort = effort
  if (messageCount < live.count / 2) void edit($, live, compacted)
  live.count = messageCount
}

type AgentStep = TurnStepInput & { agentId: string }
type Sends = (e: TurnStepInput) => AsyncGenerator<any, TurnStepResult, unknown>

/** A request of an agent, held to the limits and to the effort its call was given. */
export async function* agentStep($: EngineInterface, live: Live, e: AgentStep, next: Sends): AsyncGenerator<any, TurnStepResult, unknown> {
  const held = await holdRequest($, live, e)
  if (held && 'answer' in held) return yield* answered(e, held.answer)
  const loop = loopOf(live, e.agentId)
  const current = isEffort(e.effort) ? e.effort : null
  const effort = heldEffort(live.book.wants[e.agentId], current)
  const model = held?.model ?? e.model
  loop.effort = effort ?? current
  loop.models.push(model)
  const done = yield* next({ ...e, model, ...(effort ? { effort } : {}) } as TurnStepInput)
  if (done?.usage?.model) loop.models.push(done.usage.model)
  requestDone(live, e.agentId, done)
  return done
}

type Stop = { stop_hook_active?: boolean; background_tasks?: readonly { type: string }[] }

/** Claude is about to finish: what its agents changed gets a check first. */
export async function beforeStop($: EngineInterface, live: Live, { stop_hook_active, background_tasks = [] }: Stop, done: ClassicResultOf['classic.Stop']): Promise<ClassicResultOf['classic.Stop']> {
  live.heardStop = true
  const isPaused = !!stop_hook_active || background_tasks.some(({ type }) => type !== 'shell' && type !== 'monitor')
  const said = await tell($, live, book => atStop(book, switches(live), isPaused, Date.now()))
  return said.length ? { ...done, additionalContext: [...(done.additionalContext ?? []), ...said] } : done
}

/** The same where Claude Code passed the Stop event over: the ask comes as a prompt of its own. */
export async function afterTurn($: EngineInterface, live: Live): Promise<void> {
  if (live.heardStop) return
  const isPaused = Object.keys(live.book.runs.out).length > 0
  const said = await tell($, live, book => atStop(book, switches(live), isPaused, Date.now()))
  if (said.includes(ASK)) await $.prompt.submit({ text: said.join('\n'), wait: false })
}
