// One hook: what Claude Code told it, and this machine and conversation as they stand for it.
import { join } from 'node:path'
import { delegates } from '../hooks/core/book'
import type { Scene } from '../hooks/core/book'
import type { Call } from '../hooks/core/call'
import { isEffort } from '../hooks/core/levels'
import { healthOf, settled } from '../hooks/core/records'
import type { Marks } from '../hooks/core/records'
import { Setup } from '../hooks/core/setup'
import type { SetupInput } from '../hooks/core/setup'
import { isDict } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import type { Definition } from '../hooks/core/types'
import { worldOf } from '../hooks/core/world'
import type { World } from '../hooks/core/world'
import { finder } from './agents'
import { placeOf, readMachine } from './machine'
import type { Host, Place } from './machine'
import { Store } from './store'
import type { Session } from './store'

export const OWN: readonly string[] = ['scout', 'implementer', 'verifier', 'architect', 'reviewer'].map(name => `model-router:${name}`)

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
  const place = await placeOf(host, host.env.CLAUDE_PROJECT_DIR || text(input.session_root_dir) || text(input.cwd) || process.cwd())
  const level = isDict(input.effort) ? input.effort.level : host.env.CLAUDE_EFFORT
  return {
    host, input, place, now, store: new Store(host.env.CLAUDE_PLUGIN_DATA || join(place.config, 'plugins/data/model-router'), input.session_id),
    agentId: text(input.agent_id), model: text(input.model), effort: isEffort(level) ? level : null,
  }
}

export type Look = { world: World; setup: Setup; session: Session; marks: Marks; define: (agent: string) => Promise<Definition | null> }
/** The router's view of this machine and session, for a call from the conversation the hook comes from. */
export async function look({ host, store, place, now, agentId, model }: Hook): Promise<Look> {
  const [machine, session, shared] = await Promise.all([readMachine(host, place), store.load(), store.loadShared()])
  const marks = settled(shared.marks, now)
  const world = worldOf({ ...machine, marks, now, switched: session.book.switched })
  const sessionModel = agentId ? session.model : model ?? session.model
  const from: SetupInput = world.from({ parent: agentId ? model : sessionModel, nested: !!agentId, sessionModel })
  return { world, setup: new Setup(from), session, marks, define: finder(host, place) }
}

/** The setup with another record of what earlier runs showed. */
export const withMarks = ({ setup }: Look, marks: Marks, now: number): Setup => new Setup({ ...setup.input, health: healthOf(marks, now) })

/** What any call of this conversation has, whatever it asks for. */
export const aroundOf = ({ input, agentId, effort }: Hook, { world, session }: Look): Omit<Call, 'agent' | 'toolInput' | 'definition' | 'kind' | 'last'> => ({
  sessionEffort: agentId ? null : effort ?? session.effort, spawnerEffort: agentId ? effort : null,
  turnEffort: session.turn && session.turn.prompt === input.prompt_id ? session.turn.effort : null, asked: session.book.asked, ...world.around,
})

/** The main conversation as it stands, for what it is told. */
export async function sceneOf(hook: Hook, found: Look, names: readonly string[] = []): Promise<Scene> {
  const { setup, world, define } = found
  const known = new Map(await Promise.all([...new Set(['general-purpose', ...names, ...setup.reg.data.rules.keys()])].map(async name => [name, await define(name)] as const)))
  return { setup, now: hook.now, around: { ...aroundOf(hook, found), define: name => known.get(name) ?? null }, delegates: delegates(world.options, !hook.agentId && !!hook.input.agent_type) }
}

/** The main conversation's model and effort, as far as this hook tells them. */
export const seen = ({ agentId, model, effort }: Hook, session: Session): Session => {
  if (agentId || ((!model || model === session.model) && (!effort || effort === session.effort))) return session
  return { ...session, model: model ?? session.model, effort: effort ?? session.effort }
}

/** What one hook answers with; null leaves everything as it is. */
export type Answer = {
  deny?: string // no agent and no skill starts
  updated?: Dict // the call as it goes out
  said?: readonly string[] // for Claude
  shown?: string // for the person
} | null
