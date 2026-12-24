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
}
export async function hookOf(host: Host, input: Dict, now: number): Promise<Hook> {
  const text = (value: unknown): string | null => (typeof value === 'string' && value ? value : null)
  const place = await placeOf(host, host.env.CLAUDE_PROJECT_DIR || process.cwd())
  const level = isDict(input.effort) ? input.effort.level : host.env.CLAUDE_EFFORT
  return {
    host, input, place, now, store: new Store(host.env.CLAUDE_PLUGIN_DATA || join(place.plugins, 'data/model-router'), input.session_id),
    agentId: text(input.agent_id), model: text(input.model), effort: isEffort(level) ? level : null,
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
  const last = isSure && session.isResumed ? null : session.model
  const sessionModel = agentId ? last : model ?? last
  const world = worldOf({ ...machine, marks, now, switched: session.book.switched, sessionModel })
  const from: SetupInput = { ...world.from({ parent: agentId ? model : sessionModel, nested: !!agentId, sessionModel }), isAliasOnly: true }
  return { machine, world, setup: new Setup(from), session, server, marks, ...finder(host, place, machine.settings) }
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

/** The main conversation's model and effort, as far as this hook tells them. */
export const seen = ({ agentId, model, effort }: Hook, session: Session): Session => {
  if (agentId || ((!model || (model === session.model && !session.isResumed)) && (!effort || effort === session.effort))) return session
  return { ...session, model: model ?? session.model, effort: effort ?? session.effort, isResumed: session.isResumed && !model }
}

/** What one hook answers with; null leaves everything as it is. */
export type Answer = {
  deny?: string // no agent and no skill starts
  updated?: Dict // the call as it goes out
  said?: readonly string[] // for Claude
  shown?: string // for the person
} | null
