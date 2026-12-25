// One hook: what Claude Code told it, and this machine and conversation as they stand for it.
import { join } from 'node:path'
import type { Call } from '../hooks/core/call'
import { isEffort } from '../hooks/core/levels'
import { healthOf, marksAt, settled } from '../hooks/core/records'
import type { Marks } from '../hooks/core/records'
import { Setup } from '../hooks/core/setup'
import type { SetupInput } from '../hooks/core/setup'
import { isDict } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import { serverOf, worldOf } from '../hooks/core/world'
import type { World } from '../hooks/core/world'
import { finder } from './agents'
import type { Agents } from './agents'
import { causeOf } from './log'
import { placeOf, readMachine } from './machine'
import type { Host, Place } from './machine'
import { Store } from './store'
import type { Session } from './store'

/** `input` as the hook got it, with what every handler needs of it. */
export type Hook = {
  host: Host
  input: Dict
  store: Store
  place: Place
  now: number
  agentId: string | null // the subagent the event comes from
  model: string | null // the model of the conversation the event comes from
  effort: string | null
  tell: (answer: Answer) => void // hands out the answer before the hook's own work is done
}
export async function hookOf(host: Host, input: Dict, now: number, tell: Hook['tell'] = () => {}): Promise<Hook> {
  const text = (value: unknown): string | null => (typeof value === 'string' && value ? value : null)
  const place = await placeOf(host, host.env.CLAUDE_PROJECT_DIR || process.cwd())
  const level = isDict(input.effort) ? input.effort.level : host.env.CLAUDE_EFFORT
  return {
    host, input, place, now, store: new Store(host.env.CLAUDE_PLUGIN_DATA || join(place.plugins, 'data/model-router'), input.session_id),
    agentId: text(input.agent_id), model: text(input.model), effort: isEffort(level) ? level : null, tell,
  }
}

/** `server` is where its models come from, and `marks` what runs showed of them there. */
export type Look = { machine: Awaited<ReturnType<typeof readMachine>>; world: World; setup: Setup; session: Session; server: string; marks: Marks } & Agents
/** The router's view of this machine and session, for a call from the conversation the hook comes from. With `isSure`, the model a resumed
 *  session last ran on doesn't stand in for one that no hook has named since. */
export async function look({ host, store, place, now, agentId, model }: Hook, isSure = false): Promise<Look> {
  const [machine, session, shared] = await Promise.all([readMachine(host, place), store.load(), store.loadShared()])
  const server = serverOf(machine)
  const marks = settled(marksAt(shared.marks, server), now)
  const last = isSure ? (session.isResumed ? null : session.model) : (session.isResumed && session.other) || (session.model ?? session.other)
  const sessionModel = agentId ? last : model ?? last
  const world = worldOf({ ...machine, marks, now, switched: session.book.switched, sessionModel })
  const from: SetupInput = { ...world.from({ parent: agentId ? model : sessionModel, nested: !!agentId, sessionModel }), isAliasOnly: true }
  return { machine, world, setup: new Setup(from), session, server, marks, ...finder(host, place, machine.settings) }
}

/** The same for a call of the main conversation while a typed skill or a fallback runs the turn on another model: a project's files may raise the call as far as
 *  the session's own. Where the transcript doesn't tell that yet, the turn's stays the most, since a `/model` names another too. */
export async function lookOwn(hook: Hook): Promise<Look> {
  const found = await look(hook)
  const { input: { transcript_path, prompt_id }, agentId, model } = hook
  const { setup: { input }, session: { model: own, isResumed } } = found
  if (agentId || !model || !own || isResumed || model === own || input.options.cap) return found
  const cause = await causeOf(transcript_path, prompt_id)
  return cause ? { ...found, setup: new Setup({ ...input, sessionModel: cause.own ?? own }) } : found
}

/** The setup with another record of what earlier runs showed. */
export const withMarks = ({ setup }: Look, marks: Marks, now: number): Setup => new Setup({ ...setup.input, health: healthOf(marks, now) })

/** What any call of this conversation has, whatever it asks for. */
export function aroundOf({ input, agentId, model, effort }: Hook, { world, session }: Look): Omit<Call, 'agent' | 'toolInput' | 'definition' | 'kind' | 'last'> {
  const turn = session.turn?.prompt === input.prompt_id ? session.turn : null
  return {
    // What the main conversation last ran at can be from before a skill set this turn's.
    sessionEffort: agentId ? turn?.effort ?? session.effort : effort ?? session.effort, spawnerEffort: agentId ? effort : null, turnEffort: turn?.effort ?? null,
    // No hook tells whether somebody chose the effort of a subagent that calls, so `spawnerEffort` counts as chosen but for a redo.
    isUnchosen: !!effort && !turn, isGuessed: !model && session.isResumed, asked: session.book.asked, ...world.around,
  }
}

/** The setup as it would be for a conversation on `model`. */
export const under = ({ input }: Setup, model: string | null): Setup => new Setup({ ...input, parent: model, sessionModel: model })

/** The record with what this hook tells of the main conversation. A model it names can be this turn's alone, and so can an effort that comes with such a
 *  one or with a skill: only `ownAfter` says whose it is. */
export const seen = ({ input, agentId, model, effort }: Hook, session: Session): Session => {
  if (agentId) return session
  const isOwn = !model || model === session.model
  const isTurns = session.turn?.prompt === input.prompt_id || (!isOwn && session.model !== null)
  const [other, now] = [!model ? session.other : isOwn ? null : model, isTurns ? session.effort : effort ?? session.effort]
  return other === session.other && now === session.effort ? session : { ...session, other, effort: now }
}

/** Whose model it is that a turn ended on. A skill or command that the person typed can name one for its turn, and a fallback can stand in for the
 *  session's own; the next prompt is back on that. Of any other, `/model` or plan mode for one, a hook has told already. */
export async function ownAfter({ input, model }: Hook, { model: own, isResumed }: Session): Promise<Partial<Session>> {
  if (!model || (model === own && !isResumed)) return {}
  const cause = await causeOf(input.transcript_path, input.prompt_id)
  if (cause && !cause.own) return { other: null }
  return { model: cause?.own ?? model, other: cause === undefined ? own : null, isResumed: false }
}

/** What one hook answers with; null leaves everything as it is. */
export type Answer = {
  deny?: string // no agent and no skill starts
  updated?: Dict // the call as it goes out
  said?: readonly string[] // for Claude
  shown?: string // for the person
} | null
