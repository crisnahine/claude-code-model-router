// What one load of the mod knows of its session: the conversation's record, kept in $.state with the transcript, and what is only
// needed while it runs. A reload of the mod reads the record back and starts the rest over.
import type { EngineInterface, ModelUsage, PluginOptions } from 'claude-code'
import type { Offer } from '../core/agents'
import { bookIn, delegates, NO_BOOK } from '../core/book'
import type { Book, Said, Scene, Want } from '../core/book'
import type { Call } from '../core/call'
import { healthOf, settled } from '../core/records'
import type { Marks } from '../core/records'
import type { Hold } from '../core/steps'
import { Setup, switchesOf } from '../core/setup'
import type { Definition } from '../core/types'
import type { Spent } from '../core/usage'
import { worldOf } from '../core/world'
import type { World } from '../core/world'
import { definitionFor } from './agents'
import { nothingSeen, readMachine } from './machine'
import type { Seen } from './machine'
import { marksIn } from './storage'

const BOOK = { plugin: 'model-router', key: 'book' } as const
const TRIES = 5
const KEPT = 500
export const OWN: readonly string[] = ['scout', 'implementer', 'verifier', 'architect', 'reviewer'].map(name => `model-router:${name}`)

/** An Agent call the router let start, as its result is judged. */
export type Sent = {
  call: Call
  asked: string | null // the family it was meant to run on
  was: string | null
  version: string | null // the exact model the caller or the agent named, whose failure says nothing of its family
  isMoved: boolean // another mod changed the model after this one
  note?: string // what Claude reads after the result
}
/** What one subagent's requests showed. */
export type Loop = {
  agent: string | null // its type, for one this mod saw start
  first: string | null // the model of its first request
  models: string[] // those its requests and replies named, in order
  effort: string | null // its last request's
  count: number | null // the messages of a request that hasn't been answered
  sent: string | null // the model a hold sent its first request on
  startedAt: number // its latest run's
  hasRead: boolean // that run looked at something
  wrote: Set<string> // the files its shell changed
  spent: Spent | null // what it had used at its last stop
  isCounted: boolean
  held: Hold | undefined // what its last request was held to; undefined for one this mod saw no request of
  heldUsage: ModelUsage | null // the tokens of this turn's held requests
  summaries: (ModelUsage & { model: string }) | null // the tokens of the summaries made for it here
  failed: number | null // summaries that failed in a row, null before the first
}
export type Live = {
  options: PluginOptions
  seen: Seen
  offers: Map<string, Offer & { plugin: string }>
  book: Book
  loading?: Promise<void>
  saving: Promise<void> // the reads and writes of the record, one at a time
  pending: ((book: Book) => Book)[] // the changes not written yet; another conversation starts another list
  named: Map<string, string> // the effort each Agent call names, which its spawn doesn't carry, by tool_use_id
  sent: Map<string, Sent> // by tool_use_id
  waiting: Map<string, (Want | null)[]> // the spawns under way, by the prompt each agent starts with
  calls: Map<string, string> // the Agent call each agent came from
  loops: Map<string, Loop>
  isInteractive: boolean // a person sees the session, in a terminal or in an app
  runsAsAgent: boolean
  hasPrompt: boolean // the conversation got its first prompt, or began a turn
  hasRefused: boolean // the person was told how to turn the refusals off
  heardStop: boolean // `classic.Stop` was heard in this turn, which Claude Code passes over in some setups
  logo: string | null // the effort Claude Code's logo names, which --effort or a saved level set
  effort: string | null // the main conversation's, from its latest request
  turn: { effort?: string | null; isTyped: boolean; own: string | null } // the level the turn began at, and one a skill set in it
  count: number // the messages of the main conversation's latest request
}

export const begin = (options: PluginOptions): Live => ({
  options, seen: nothingSeen(), offers: new Map(), book: NO_BOOK, saving: Promise.resolve(), pending: [], named: new Map(), sent: new Map(), waiting: new Map(), calls: new Map(), loops: new Map(),
  isInteractive: false, runsAsAgent: false, hasPrompt: false, hasRefused: false, heardStop: false, logo: null, effort: null, turn: { isTyped: false, own: null }, count: 0,
})

/** A line for the person alone, where the session can show one. Never throws. */
export function toast($: EngineInterface, text: string): void {
  try {
    $.ui.toast(text)
  } catch {}
}

export function remember<V>(map: Map<string, V>, key: string, value: V): V {
  map.delete(key)
  map.set(key, value)
  if (map.size > KEPT) map.delete(map.keys().next().value!)
  return value
}

export const loopOf = (live: Live, agentId: string): Loop => live.loops.get(agentId) ?? remember(live.loops, agentId, {
  agent: null, first: null, models: [], effort: null, count: null, sent: null, startedAt: 0, hasRead: false, wrote: new Set(), spent: null, isCounted: false, held: undefined, heldUsage: null, summaries: null, failed: null,
})

/** This session's options that need nothing read. */
export const switches = (live: Live): ReturnType<typeof switchesOf> => switchesOf(live.options, live.book.switched)

/** Runs one read or write of the record after those before it. What it finds stands, with the changes still to be written on top.
 *  Never throws, since every later one waits on it. */
function inTurn(live: Live, run: () => Promise<Book | null>): Promise<void> {
  const { pending } = live
  return live.saving = live.saving.then(async () => {
    if (live.pending !== pending) return
    const kept = await run()
    if (kept && live.pending === pending) live.book = pending.reduce((book, change) => change(book), kept)
  }).catch(() => {})
}

/** Reads the record as it is kept. A rewind or a resume puts back an older one, so each prompt and turn reads it again. Never throws. */
export function load($: EngineInterface, live: Live): Promise<void> {
  return inTurn(live, () => $.state.get(BOOK).then(({ value }) => bookIn(value), () => null))
}

/** Reads the record once per load of the mod, ahead of the first hook that needs it. */
export function wake($: EngineInterface, live: Live): Promise<void> {
  return live.loading ??= load($, live)
}

/** Changes the record: at once for this load of the mod, then in $.state on what stands there, which an older load that still has a
 *  call out can have changed. Never throws. */
export function edit($: EngineInterface, live: Live, change: (book: Book) => Book): Promise<void> {
  const { pending } = live
  live.book = change(live.book)
  pending.push(change)
  return inTurn(live, async () => {
    const kept = await save($, change)
    pending.shift()
    return kept
  })
}

/** The same for a change that gives Claude something to read: what the record as it was written still held to say. */
export async function tell($: EngineInterface, live: Live, change: (book: Book) => Said): Promise<string[]> {
  let said: string[] = []
  await edit($, live, book => {
    const done = change(book)
    said = done.said
    return done.book
  })
  return said
}

/** The record as it was written, or null where it couldn't be. */
async function save($: EngineInterface, change: (book: Book) => Book): Promise<Book | null> {
  for (let tries = 0; tries < TRIES; tries++) {
    try {
      const { value, version } = await $.state.get(BOOK)
      const next = change(bookIn(value))
      if ((await $.state.set(BOOK, next, { ifVersion: version, lasts: 'transcript' })).isSet) return next
    } catch {
      return null
    }
  }
  return null
}

/** Another conversation begins in this process, by /clear or /resume: what stays is what was read of the machine. */
export function forgetSession(live: Live): void {
  Object.assign(live, { ...begin(live.options), loading: undefined, hasPrompt: true, seen: live.seen, offers: live.offers, saving: live.saving, isInteractive: live.isInteractive, runsAsAgent: live.runsAsAgent, logo: live.logo })
}

export type Look = { world: World; setup: Setup; marks: Marks; now: number }
/** This machine and session as they stand now, for a call from a conversation on `parent`: a subagent's when `isNested`, else the
 *  main one's. */
export async function look($: EngineInterface, live: Live, { parent, isNested = false }: { parent?: string; isNested?: boolean } = {}): Promise<Look> {
  const [machine, marks, sessionModel] = await Promise.all([readMachine($, live.seen, live.options), marksIn($), $.session.model().catch(() => null)])
  const now = Date.now()
  const kept = settled(marks, now)
  const world = worldOf({ ...machine, marks: kept, now, switched: live.book.switched })
  return { world, setup: new Setup(world.from({ parent: parent || (isNested ? null : sessionModel), nested: isNested, sessionModel })), marks: kept, now }
}

/** The setup with another record of what earlier runs showed. */
export const withMarks = ({ setup }: Look, marks: Marks, now: number): Setup => new Setup({ ...setup.input, health: healthOf(marks, now) })

/** What any call has, whatever it asks for. `spawner` is the effort of the subagent it comes from. */
export const aroundOf = (live: Live, world: World, spawner: string | null = null): Omit<Call, 'agent' | 'toolInput' | 'definition' | 'kind' | 'last'> => ({
  sessionEffort: live.effort, spawnerEffort: spawner, turnEffort: live.turn.own, asked: live.book.asked, ...world.around,
})

/** The definitions of `names`. Claude Code offers an agent before a request lists it, so one not offered yet is taken for its own. */
export async function definitionsOf($: EngineInterface, live: Live, names: readonly string[]): Promise<Map<string, Definition>> {
  const offer = (name: string) => live.offers.get(name) ?? (OWN.includes(name) ? { source: 'plugin', description: null, plugin: 'model-router' }
    : name === 'general-purpose' ? { source: 'built-in', description: null, plugin: 'engine' } : undefined)
  return new Map(await Promise.all([...new Set(names)].map(async name => [name, await definitionFor($, live.seen, name, offer(name))] as const)))
}

/** The main conversation as it stands, for what it is told. */
export async function sceneOf($: EngineInterface, live: Live, names: readonly string[] = []): Promise<Scene & Look> {
  const found = await look($, live)
  const known = await definitionsOf($, live, ['general-purpose', ...names, ...found.setup.reg.data.rules.keys()])
  return { ...found, around: { ...aroundOf(live, found.world), define: name => known.get(name) ?? null }, delegates: delegates(found.world.options, live.runsAsAgent) }
}
