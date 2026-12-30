// What one load of the mod knows of its session: the conversation's record, kept in $.state with the transcript, and what is only
// needed while it runs. A reload of the mod reads the record back, with what `keepSession` kept and each agent's figures, and starts the rest over.
import { update } from 'claude-code'
import type { AgentInfo, EngineInterface, ModelUsage, PluginOptions, PluginState, TurnStepInput } from 'claude-code'
import type { Offer } from '../core/agents'
import { bookIn, chosenFor, NO_BOOK, runChosen, wanting } from '../core/book'
import type { Book, Said, Want } from '../core/book'
import type { Call } from '../core/call'
import type { Check } from '../core/checks'
import { BUILT_IN } from '../core/claude'
import type { Meant } from '../core/claude'
import { mistyped } from '../core/config'
import { PICKED, stayText } from '../core/conversation'
import type { Choice, Left } from '../core/conversation'
import { bare, isTested } from '../core/ids'
import { NOTHING } from '../core/lean'
import type { Asks } from '../core/lean'
import { above, isEffort } from '../core/levels'
import { ROLE_AGENTS, type Around } from '../core/notes'
import type { Place } from '../core/report'
import { startEffort, sureEffort } from '../core/session'
import { healthOf, marksAt, settled } from '../core/records'
import type { Marks, Servers } from '../core/records'
import type { Hold } from '../core/steps'
import { Setup, switchesOf } from '../core/setup'
import type { Definition } from '../core/types'
import { NO_ASKED } from '../core/usage'
import type { Asked, Spent } from '../core/usage'
import { truthy } from '../core/text'
import { edited, openSince } from '../core/work'
import type { ShellLine } from '../core/work'
import { serverOf, worldOf } from '../core/world'
import type { World } from '../core/world'
import { definitionFor, likelyFrom } from './agents'
import { nothingSeen, readMachine } from './machine'
import type { Seen } from './machine'
import { noSearches } from './searches'
import type { Searches } from './searches'
import { refusesEffort } from './refusals'
import type { Heard } from './refusals'
import { nothingMerged } from './settings'
import type { Merged } from './settings'
import { keepOpen, marksIn, openIn } from './storage'

const BOOK = { plugin: 'model-router', key: 'book' } as const
const SESSION = { plugin: 'model-router', key: 'session' } as const
const KEPT = 500
/** The agents whose figures are kept: a message can wake any of them, and one that is forgotten counts its earlier work again. */
export const AGENTS = 2_000

/** An Agent call the router let start, as its result is judged. */
export type Sent = Meant & {
  call: Call
  from: { parent: string; isNested: boolean } // the conversation it comes from
  was: string | null
  isMoved: boolean // another mod changed the model after this one
  name?: string // what the call named the agent
  agentId?: string // of one that went on in the background
  ranAs?: string // the model that one was started on
  note?: string // what Claude reads after the result
}
/** A check that went to the background, of the project's working copy or of `copy`, a worktree of the agent's own. */
type Started = { check: Check; startedAt: number; copy: string | undefined }
/** A request whose effort Claude Code decides: one that goes to another model and names none, or a later one of a run that asks for another than the
 *  run has. */
export type Picked = {
  like: string // what the pick goes by: a request with the same runs at the same effort. Empty where that tells nothing of the next
  at: number // when the request went out
  effort: string | null // null until Claude Code tells
}
/** One run of a subagent. */
export type Run = {
  turnId?: string
  startedAt: number
  models: string[] // those its requests and replies named, in order
  went: string[] // the same, but without each that a setting alone sent on to the one that answered, or that another version of it took over from with no answer
  unanswered?: string // the model of its last request, until the answer names one
  hasRead: boolean // it looked at something
  failed?: { at: number; changed: ReadonlySet<string> } // its failed check that settled the work before it: when that started, and the files changed by then
  isStopped?: boolean // the router ended it, since no model it may run on stays inside the limits
  isToldMoved?: boolean // Claude is told that it left the user's limits
  isFiled?: boolean // its end is on the record
  effort?: string | null // what its last request ran at, once the next run began
}
/** What one subagent's requests showed. */
export type Loop = {
  agent: string | null // its type, for one this mod saw start
  first: string | null // the model of its first request
  run: Run // its latest
  past: Run[] // those before it, whose end can still be on its way
  reported?: Run // the one that its call's report tells of, the first it reported on
  effort: string | null // what its last request asked for, which the agents it starts take over
  own: string | null // what Claude Code gave that request
  picked?: Picked | undefined // that request, where it may run at another
  count: number | null // the messages of a request that hasn't been answered
  sent: string | null // the model a hold sent its first request on
  hasChanged: boolean // it changed a project file, or may have before this load of the mod
  isOld?: boolean // it was at work before this load of the mod
  startedOn?: string // the model that its spawn answered
  isForked?: boolean // a skill started it, with no spawn, and neither names a model
  isUntold?: boolean // it began with no spawn, so no start note stands in its brief, nor was it told of one since
  codeAt?: number | undefined // when it last changed code of the project's copy
  apart?: { copy: string; at: number; isBack?: true } | undefined // the same in a worktree of its own, while no check there has covered it. `isBack`: it reached the project then, as the run ended
  heard?: Set<string> // the models of the requests this mod heard of it, and those Claude is told of
  wrote: Set<string> // the files its shell changed
  checks: Map<string, Started> // those it runs in the background, by the id that names the output file
  spent: Spent | null // what it had used at its last stop
  isCounted: boolean
  isWorking: boolean // a request of it went out and its run hasn't ended
  want?: Want | undefined // the effort its requests go out at
  asks?: Asks | undefined // of one that may start without what core/lean.ts names: what its brief and its file ask of skills
  turn?: Turn | undefined // the main conversation's that started it, or that started the agent it comes from
  isListed?: boolean // Claude Code's list was asked whether somebody set its effort
  row?: AgentInfo // how Claude Code listed it after its latest answer or report
  held: Hold | undefined // what its last request was held to; undefined for one this mod saw no request of
  ownHeld?: Hold | undefined // the same of its last one on the model that it begins each run on
  isOver?: boolean | undefined // its own model is above max_tier, unset until a request showed that
  isLeft: boolean // its last compaction left the conversation as it was, since no summary could be asked for
  summaries: (ModelUsage & { model: string }) | null // the tokens of the summaries made for it here
}
/** What the hold of one conversation's requests goes by, from one request to the next. */
export type Held = Pick<Loop, 'first' | 'sent' | 'count' | 'held' | 'isOver'>
/** An agent as Claude Code offers it, with the plugin it comes from. */
type Offered = Offer & { plugin: string }
/** An edit, a shell command or a call of a skill that hasn't answered yet. */
export type Doing = { agentId: string | undefined; path?: string; command?: string; skill?: string }
/** A skill that does its work in an agent which hasn't started yet: that agent's name, whether it has a model without that of the session, and the call that
 *  loaded the skill, null where the person typed it or an agent has it in its file. */
export type Fork = { agent: string | null; isNamed: boolean; call: Doing | null }
/** A spawn under way: the effort its agent is to go out at, and what that is told of skills where it may start without what core/lean.ts names. */
export type Start = { want: Want | null; asks: Asks | null }
/** Whether somebody chose an effort. */
export type Chosen = 'yes' | 'no' | 'unknown'
/** One of the main conversation's: its requests, the model the last one names, and whether a skill or the person's word set its effort, also later on. An
 *  agent that it started goes back to that when it is over, so each turn is an object of its own. */
export type Turn = { steps: number; chosen: Chosen; model?: string
  asks?: string // what a person asked for with it, not there where nobody typed its prompt
  args?: string // the words typed after a command's name
  isNamed?: boolean // a skill names its model, or may
  isOver?: boolean // it ended, or none has begun since this load of the mod or a /clear
  isFreed?: boolean // the person gave the choice of the model back in it
  undo?: (() => void) | undefined // takes back what its prompt chose, there until an answer came
  isLost?: boolean // its last request brought no answer, or one that a safety classifier stopped
  isPlanned?: boolean // plan mode began in it, and its requests were moved for that
  sorted?: string | null // what its prompt was sorted as, null where that failed, not there before somebody asked
  // The rest up to `isKept` is for the option prompt_effort.
  began?: unknown // the effort that Claude Code gave its first request
  from?: string | undefined // `sortedTo` as it began
  isPicked?: boolean // the person chose the session's effort
  names?: Promise<string | null | undefined> // the level that Sonnet names for its prompt, in an Opus session, undefined where nothing was asked
  level?: string | null // the one that its prompt was sorted to, null for the session's own effort
  isJoined?: boolean // the person typed a message over it, which nothing sorts
  isKept?: boolean // its next requests go out as they came: a safety classifier stopped an answer
  tells?: boolean // the person reads in it what `auto` does
  tellsRaise?: boolean // and that it got more effort than their session has
  way?: Way | undefined
  ahead?: Pick<TurnStepInput, 'model' | 'index'> & { way: Promise<To> } | undefined } // where its next request goes, asked before that went out
/** Where a request goes, null for the model Claude Code sends it on, and at what effort where nobody chose one for the turn: at no more than `most`, and at the second of
 *  `efforts` where it asks for the first. `own` is the session's own family, there where it goes to a weaker one. */
export type To = { to: string | null; own?: string; most?: string | null; efforts?: readonly [string | null, string | null] }
/** Where the requests go that Claude Code sends on `from`. `count` is the messages of one that hasn't been answered there. */
type Way = To & { from: string; count?: number | undefined }
/** The tracked files of a working copy that differ from its commit, each with the agent that alone changed it, or null for the person's own work,
 *  Claude's, and where nothing tells. `revision` is that commit and `branch` the one it is on, if any. `moved` says which agent's own commands alone led
 *  there, and `from` the last commit there that isn't its own. */
export type Listed = { revision: string | undefined; branch: string | null | undefined; moved: { by: string; from: string } | undefined; changes: Map<string, { isGone: boolean; by: string | null }> }

export type Live = {
  options: PluginOptions // as Claude Code gives them
  mistyped?: Record<string, string> // what counts for each option that is on by default and has a value it doesn't take in the settings, at the last look
  agentEffort?: string // the most effort that an agent takes over, at the last look
  server?: string // where its models come from, at the last look
  heard: Heard // what the transcript told of the requests
  seen: Seen
  reading?: Promise<Reads> // what a look reads, while it is read
  offers: Map<string, Offered>
  book: Book
  loading?: Promise<void>
  id: string | null // the session's, once its record was read
  open: number | null // since when the store has its work as open
  saving: Promise<void> // the reads and writes of the record, one at a time
  look: PluginState['model-router']['look'] | undefined // the one chosen in this window
  lookSoon?: { cancel: () => void } | undefined // the save of the pane's look that waits for the last press
  lookSaved: Promise<void> // those under way, one at a time
  pending: ((book: Book) => Book)[] // the changes not written yet; another conversation starts another list
  named: Map<string, unknown> // the effort each Agent call names, which its spawn doesn't carry, by tool_use_id
  sent: Map<string, Sent> // by tool_use_id
  underWay: Set<Doing>
  shellLine?: ShellLine // the last one said or waiting
  byShells: Map<string, number> // when each project file was found changed by an agent's shell
  listed: Map<string, Promise<Listed | null>> // by working copy, as Git last told, null where it can't say
  slow: Set<string> // the working copies that Git took too long to list
  early: Map<string, number> // when Claude itself last edited each file while no agent had worked, as the call named it
  waiting: Map<string, Start[]> // the spawns under way, by the prompt each agent starts with
  loops: Map<string, Loop>
  rules: Asks // what the CLAUDE.md files ask of skills, as Claude Code last handed them on
  searches: Searches // the web searches of agents under way
  merged: Merged // what this mod made of Claude Code's settings
  advisor?: string | null | undefined // the project's advisor that Claude Code may have taken, null for none, unset until somebody looked
  isUnnoted?: boolean // this mod turned the advisor off and couldn't note that
  isInteractive: boolean // a person sees the session, in a terminal or in an app
  isApps?: boolean // an app started it, which says only later that it draws it
  isTerminal: boolean
  runsAsAgent: boolean
  isQuiet?: boolean // this mod turned the summaries of what agents are at off
  unwritten?: string // the note on that, where it couldn't be written
  noticed: Set<string> // the notices the person got in this session
  mate?: Held | undefined // this session is a teammate in a terminal pane of its own, whose requests are held as an agent's
  isCompacted: boolean // the conversation was, and the list of agents that Claude Code gives again after that is still to come
  pid: string | null // the ID of this process, once it was read
  isMarked: boolean // the settings hooks were told that this load of the mod does their work
  // What the last prompt typed over a turn carries, until Claude Code hands it over, and how many messages the conversation had by then.
  queued?: { said: string; before: Book; from: number } | undefined
  heardStop: boolean // `classic.Stop` was heard in this turn, which Claude Code passes over in some setups
  logo: string | null // the effort Claude Code's logo names, which --effort or a saved level set
  effort: string | null // the main conversation's, from its latest request
  turn: Turn // nothing tells who chose its effort where none began here
  hearsSkills: boolean // a skill's loading was heard, which Claude Code passes over in some setups
  isAsked: boolean // the person typed `ultrathink`, ahead of the next request. It raises the effort of the turn from there on, but not everywhere
  loaded: Chosen | null // whether one of the skills loaded since the last turn sets an effort; null where none was
  isShown: boolean // that request still shows the effort: no other was set since, nor another model, and no skill set it for a turn that is over
  own?: string | null | undefined // the effort of its latest request that no skill set one for, until another is set
  typed?: string | null | undefined // the effort that the person set with /effort, --effort or an app's own control, null once they took that back
  isPicking?: boolean // a bare /effort opened its picker, and the row that tells what the person chose there hasn't come yet
  others: Map<string, true> // the latest prompts that nobody typed
  ids: Map<string, string> // the model that each family's name ran on here, as its answers tell
  asked: Asked // the conversation's requests that the day's usage doesn't have yet
  skills?: { text: string; isNamed: boolean } | undefined // those loaded since the last turn, and whether one names a model or may
  forks: Fork[]
  rows: Set<string> // the answers of /model that were read
  said?: Choice | undefined // what the person said last of the model, which holds for the session, whatever record a rewind or a /clear puts in place
  isTold?: boolean | undefined // whether the person read what `auto` does and got an answer, undefined before the store was asked
  isRaiseTold?: boolean | undefined // the same of a prompt that got more effort than the session has
  pick?: PluginState['model-router']['session']['pick'] // the session's effort as its last prompt had it, whether the person chose it, and `before` a /clear the level that the rows told of
  logoOf?: string // the model that Claude Code's logo names
  sortedTo?: string | undefined // what the last prompt was sorted to, for the option prompt_effort: the level in an Opus session, and else the model
  resumed?: { on: string; own?: string } | undefined // the model Claude Code put the session on as it resumed, and the person's own where the record doesn't tell
  fell?: string | undefined // the model Claude Code last put the session on by itself
  flagged?: unknown // the effort in the settings given for this session alone, as Claude Code last read them
}

// Each fact of `Live` stands in one of the next three, which says what it outlives. For one in none, or in two, the type check fails.
type Facts = { [K in keyof Required<Live>]: Live[K] }
type Session = PluginState['model-router']['session']
type Kept = Exclude<keyof Session, 'isFreed' | 'isMate'> | 'mate'
const facts = <K extends Exclude<keyof Live, Kept>>(those: Pick<Facts, K>): Pick<Facts, K> => those

/** Those of one conversation: a /clear or a resume starts them over. */
const ofConversation = () => facts({
  book: NO_BOOK, loading: undefined, id: null, open: null, pending: [], said: undefined, queued: undefined, noticed: new Set(), named: new Map(), sent: new Map(), byShells: new Map(), listed: new Map(), slow: new Set(), early: new Map(), waiting: new Map(), loops: new Map(), rules: NOTHING, others: new Map(), asked: NO_ASKED, forks: [], rows: new Set(), fell: undefined, sortedTo: undefined,
  isCompacted: false, heardStop: false, effort: null, turn: { steps: 0, chosen: 'unknown', isOver: true }, hearsSkills: false, isAsked: false, loaded: null, isShown: false,
})
/** Those that outlive it, but no reload of the mod. */
const ofLoad = (options: PluginOptions): Omit<Facts, keyof ReturnType<typeof ofConversation> | Kept> => ({
  options, look: undefined, lookSoon: undefined, lookSaved: Promise.resolve(), mistyped: undefined, agentEffort: undefined, server: undefined, heard: { path: '', at: 0 }, seen: nothingSeen(), reading: undefined, offers: new Map(), saving: Promise.resolve(), underWay: new Set(), shellLine: undefined, searches: noSearches(), merged: nothingMerged(), isInteractive: false, isApps: undefined, isTerminal: false, runsAsAgent: false, pid: null, isUnnoted: undefined, isQuiet: undefined, unwritten: undefined, isMarked: false, isPicking: undefined, skills: undefined, isTold: undefined, isRaiseTold: undefined, logoOf: undefined,
})
/** Those that a reload leaves too: `keepSession` keeps them. */
const ofSession = (): Pick<Facts, Kept> => ({ resumed: undefined, own: undefined, pick: undefined, logo: null, typed: undefined, flagged: undefined, mate: undefined, advisor: undefined, ids: new Map() })
export const begin = (options: PluginOptions): Live => ({ ...ofConversation(), ...ofLoad(options), ...ofSession() })

export function remember<V>(map: Map<string, V>, key: string, value: V, most = KEPT): V {
  map.delete(key)
  map.set(key, value)
  if (map.size > most) map.delete(map.keys().next().value!)
  return value
}

/** The model behind a family's name, or that name where nothing tells. */
export function idOf({ ids, resumed }: Live, setup: Setup, family: string): string {
  return ids.get(family) ?? (resumed && setup.reg.family(resumed.on) === family ? resumed.on : setup.runsAs(family)) ?? family
}

/** The person chose the session's effort while it runs. */
export function noteTheirs(live: Live): void {
  live.pick = { ...live.pick, isTheirs: true }
  live.turn.isPicked = true
}

/** What the turn's next request goes out on is asked anew. */
export function leaveWay({ turn }: Live): void {
  Object.assign(turn, { way: undefined, ahead: undefined })
}

export const newRun = (): Run => ({ startedAt: 0, models: [], went: [], hasRead: false })
export function loopOf(live: Live, agentId: string): Loop {
  const { loops } = live
  const known = loops.get(agentId)
  if (known) return known
  // One whose agent still works is never dropped.
  const old = loops.size >= AGENTS ? [...loops].find(([, { isWorking }]) => !isWorking) : undefined
  if (old) loops.delete(old[0])
  const loop: Loop = { agent: null, first: null, run: newRun(), past: [], effort: null, own: null, count: null, sent: null, hasChanged: false, wrote: new Set(), checks: new Map(), spent: null, isCounted: false, isWorking: false,
    held: undefined, isLeft: false, summaries: null }
  loops.set(agentId, loop)
  return loop
}

/** The effort an agent's last request runs at; null where that is not known. */
export const effortNow = ({ effort, picked }: Loop): string | null => (picked ? picked.effort : effort)

/** The plugin's options as they count. */
const optionsNow = ({ options, mistyped }: Live): PluginOptions => ({ ...options, ...mistyped })
/** This session's options that need nothing read. */
export const switches = (live: Live): ReturnType<typeof switchesOf> => switchesOf(optionsNow(live), live.book.switched)

/** Whether the main conversation is a person's. An agent with a session of its own runs on the model it was started on. */
export const isPersons = (live: Live): boolean => !live.mate && !live.runsAsAgent
/** The effort of the person's own model where the session showed `effort`: after a resume Claude Code sends what it has for the model it put the session on, unless the
 *  person set one. */
export function homeEffort({ resumed, typed }: Live, setup: Setup, effort: string | null): string | null {
  const { sessionModel: own } = setup.input
  return resumed && !typed && own && effort === startEffort(setup, resumed.on) ? startEffort(setup, own) : effort
}
/** The effort that the session itself runs at on `model`, whatever one turn runs at. An estimate until a request shows it. */
export const ownEffort = (live: Live, setup: Setup, model: string): string | null => homeEffort(live, setup, live.own ?? live.logo ?? startEffort(setup, model, live.typed))
/** The one that the latest request ran at, which tells nothing of the next one's once `isShown` is off. */
export const shownEffort = (live: Live, setup: Setup): string | null => homeEffort(live, setup, live.effort)

/** Why each new effort loses the prompt cache on a model of `family` that could keep it, null where it doesn't. Where the rules aren't known, as with a gateway or at a cloud
 *  provider, Claude Code keeps the cache (tools/facts.py, hipaa-effort) unless the server refuses. */
export async function effortCost($: EngineInterface, live: Live, family: string): Promise<'cache' | 'hipaa' | 'refused' | null> {
  if (truthy(await $.env.get('CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS'))) return 'cache'
  if ((await $.session.info()).dataRules?.includes('hipaa')) return 'hipaa'
  return await refusesEffort($, live, family) ? 'refused' : null
}

/** Whether nobody sees the session, as with `claude -p`. */
export const isPrint = ({ isInteractive, isApps }: Live): boolean => !(isInteractive || isApps)
const MOST = 'medium' // the effort of a session up to which `session_routing: auto` was tested
/** Why the prompts of the main conversation don't choose its model, null where they do, and `by` says who does. `auto` leaves every session alone but one at a person's
 *  prompt for which nobody named a model, on what it was tested on. */
export function leftBy(live: Live, setup: Setup, by = live.book.choice?.by): Left | null {
  const { options: { mode, sessionRouting }, sessionModel: own, isNamed } = setup.input
  if (mode !== 'auto' || sessionRouting === 'off') return 'off'
  if (!isPersons(live)) return 'agent'
  if (by === 'person') return 'person'
  if (sessionRouting === 'always') return null
  if (isPrint(live)) return 'print'
  if (isNamed && by !== 'router') return 'named'
  if (!own || !isTested(own)) return 'model'
  const effort = ownEffort(live, setup, own)
  return isEffort(effort) && !above(effort, MOST) ? null : 'effort'
}
export const isRouted = (live: Live, setup: Setup, by = live.book.choice?.by): boolean => leftBy(live, setup, by) === null
/** What the person reads of where that was moved to, null on the session's own model. */
export const staysOf = (live: Live, setup: Setup): string | null => (isRouted(live, setup) && live.book.stay ? stayText(setup, live.book.stay) : null)
/** The same of a model they picked where the prompts would choose one, else null. */
export const pickedOf = (live: Live, setup: Setup): string | null => (live.book.choice?.by === 'person' && isRouted(live, setup, 'router') ? PICKED : null)
/** What the router says of a call. One from the main conversation goes by the session's own model, which isn't its conversation's where that was moved. A
 *  fork from one that is resumed there does run on its conversation's. */
export function saidOf(live: Live, setup: Setup, text: string): string {
  const { reg, input: { nested, parent } } = setup
  const isOwn = !nested && staysOf(live, setup) !== null && reg.family(parent) !== live.book.stay!.on
  return isOwn ? text.replaceAll("its conversation's", "your session's") : text
}
/** The person's own model where Claude Code names `model` for the session: another one where a resume put it on what this conversation had been moved to. So it is
 *  also once the option is off again, or the conversation would stay on the weaker one for good. */
export function ownOf<M extends string | null>(live: Live, model: M): M | string {
  const { resumed, book: { stay } } = live
  if (!resumed || !model || bare(model) !== bare(resumed.on) || !isPersons(live)) return model
  return stay?.own ?? resumed.own ?? model
}

/** Runs one read or write of the record after those before it. What it finds stands, with the changes still to be written on top.
 *  Never throws, since every later one waits on it. */
function inTurn($: EngineInterface, live: Live, run: () => Promise<Book | null>): Promise<void> {
  const { pending } = live
  return live.saving = live.saving.then(async () => {
    if (live.pending !== pending) return
    const kept = await run()
    if (live.pending !== pending) return
    if (kept) live.book = pending.reduce((book, change) => change(book), kept)
    live.said = live.book.choice
    const at = openSince(live.book.work)
    if (live.id === null || !at === !live.open) return
    live.open = at
    void keepOpen($, live.id, at)
  }).catch(() => {})
}

/** The record as it was kept, but with what the person said of the model since. */
const bookOf = ({ said }: Live, raw: unknown): Book => ({ ...bookIn(raw), ...(said ? { choice: said } : {}) })

/** Reads the record as it is kept. A rewind or a resume puts back an older one, so each prompt and turn reads it again. Never throws. */
export function load($: EngineInterface, live: Live): Promise<void> {
  return inTurn($, live, () => $.state.get(BOOK).then(({ value }) => bookOf(live, value), () => null))
}

/** Reads the record once per load of the mod, ahead of the first hook that needs it. */
export function wake($: EngineInterface, live: Live): Promise<void> {
  return live.loading ??= Promise.all([load($, live), takeSession($, live)]).then(() => void takeOpen($, live))
}

/** Requests that are held to a limit from the next one on. */
export const unheld = (): Held => ({ first: null, sent: null, count: null, held: undefined })

/** Keeps for the next load of the mod what Claude Code tells only once, the version behind each model's name too, and whether the person gave the choice of the
 *  model back. A /clear empties this, so it is written again after it. It waits for the record, since a resume can still put that back. Never throws. */
export function keepSession($: EngineInterface, live: Live): void {
  void live.loading?.then(() => {
    const { resumed, own, pick, logo, typed, flagged, mate, turn: { isFreed }, isTerminal, advisor, ids } = live
    return $.state.set(SESSION, JSON.parse(JSON.stringify({ resumed, own, pick, logo, typed, flagged, isFreed, isMate: !!mate, ids: Object.fromEntries(ids), ...(isTerminal ? { advisor } : {}) })))
  }).catch(() => {})
}

/** Takes that back, but for what an event told since. Never throws. */
export async function takeSession($: EngineInterface, live: Live): Promise<void> {
  const { value } = await $.state.get(SESSION).catch(() => ({ value: undefined }))
  if (!value) return
  // The person can set an effort before this is read, and then neither the one before holds nor what the requests showed. Claude Code can tell a new load of its settings
  // before it too. An effort that stood there already is no news.
  if (live.typed === undefined || (live.flagged !== undefined && live.flagged === value.flagged)) {
    live.typed = value.typed
    live.own ??= value.own
  }
  live.resumed ??= value.resumed
  live.logo ??= value.logo ?? null
  live.pick ??= value.pick
  live.flagged ??= value.flagged
  live.ids = new Map([...Object.entries(value.ids ?? {}), ...live.ids])
  if (value.isMate) live.mate ??= unheld()
  if (value.isFreed) live.turn.isFreed = true
  if (value.advisor === undefined || live.advisor !== undefined) return
  Object.assign(live, { advisor: value.advisor, isTerminal: true }) // null too: a terminal that started with none takes none later
}

/** Takes up the open work of a session that goes on after it was killed, which the record it left doesn't have. Nothing waits for it, since the store
 *  answers behind its writes: the times say what a check meanwhile covers. Never throws. */
async function takeOpen($: EngineInterface, live: Live): Promise<void> {
  const { pending } = live
  const id = await $.session.id().catch(() => null)
  const at = id === null ? null : await openIn($, id)
  if (live.pending !== pending) return
  Object.assign(live, { id, open: at })
  await (at ? edit($, live, book => ({ ...book, work: edited(book.work, at) })) : inTurn($, live, async () => null))
}

/** Changes the record: at once for this load of the mod, then in $.state on what stands there, which an older load that still has a
 *  call out can have changed. Never throws. */
export function edit($: EngineInterface, live: Live, change: (book: Book) => Book): Promise<void> {
  const { pending } = live
  live.book = change(live.book)
  pending.push(change)
  return inTurn($, live, async () => {
    // Null where it couldn't be written.
    const kept = await update($, BOOK, was => change(bookOf(live, was)), { lasts: 'transcript' }).then(bookIn, () => null)
    pending.shift()
    return pending.length ? null : kept // `live.book` has those that wait already, and the last of them brings what stands by then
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

/** Another conversation begins in this process, by /clear (`isClear`) or /resume: what stays is what was read of the machine, and what is known of
 *  the agents that `goesOn` tells of. */
export function forgetSession(live: Live, isClear: boolean, goesOn: (agentId: string, loop: Loop) => boolean): void {
  const { settled: checkedAt = 0 } = live.book.work
  for (const loop of live.loops.values()) {
    if ((loop.codeAt ?? 0) <= checkedAt) loop.codeAt = undefined
    if (loop.apart?.isBack && loop.apart.at <= checkedAt) loop.apart = undefined
  }
  const { loops, book, resumed } = live
  Object.assign(live, { ...ofConversation(), turn: { steps: 0, chosen: 'no', isOver: true }, loops: new Map([...loops].filter(one => goesOn(...one))), said: isClear ? book.choice : undefined, resumed: resumed && { ...resumed, own: ownOf(live, resumed.on) } })
}

type Reads = [machine: Awaited<ReturnType<typeof readMachine>>, marks: Servers, sessionModel: string | null]
function readAll($: EngineInterface, live: Live): Promise<Reads> {
  return Promise.all([readMachine($, live.seen, live.options), marksIn($), $.session.model().catch(() => null)])
}

/** Reads that overlap, as with thirty agents that start at once, are one. Where that one fails, as with the event it belongs to, each reads alone. */
function readTogether($: EngineInterface, live: Live): Promise<Reads> {
  live.reading ??= readAll($, live).finally(() => { live.reading = undefined })
  return live.reading.catch(() => readAll($, live))
}

/** `server` is where its models come from, and `marks` what runs showed of them there. */
export type Look = { world: World; setup: Setup; server: string; marks: Marks; now: number }
/** This machine and session as they stand now, for a call from a conversation on `parent`: a subagent's when `isNested`, else the
 *  main one's. */
export async function look($: EngineInterface, live: Live, { parent, isNested = false }: { parent?: string; isNested?: boolean } = {}): Promise<Look> {
  const [machine, all, named] = await readTogether($, live)
  const { settings: { policy, flag, user } } = machine
  live.mistyped = mistyped([policy, flag, user], live.options)
  const sessionModel = ownOf(live, named)
  const now = Date.now()
  const server = live.server = serverOf(machine)
  const marks = settled(marksAt(all, server), now)
  const world = worldOf({ ...machine, options: optionsNow(live), marks, now, switched: live.book.switched, sessionModel })
  live.agentEffort = world.options.agentEffort
  return { world, setup: new Setup(world.from({ parent: parent || (isNested ? null : sessionModel), nested: isNested, sessionModel })), server, marks, now }
}

/** The setup with another record of what earlier runs showed. */
export const withMarks = ({ setup }: Look, marks: Marks, now: number): Setup => new Setup({ ...setup.input, health: healthOf(marks, now) })

/** What an agent's requests go out at. The record keeps that of the latest agents only. */
export const wantFor = (live: Live, agentId: string): Want | undefined => live.book.wants[agentId] ?? live.loops.get(agentId)?.want

/** Somebody chose the agent's effort after all, so nothing holds it from here on. */
export function noteChosen($: EngineInterface, live: Live, agentId: string): void {
  if (!wantFor(live, agentId)?.most) return
  void edit($, live, book => chosenFor(book, agentId))
  loopOf(live, agentId).want = live.book.wants[agentId]
}

/** Whether somebody chose the effort of the agent's run that begins or is under way. */
export function noteRun($: EngineInterface, live: Live, agentId: string, isChosen: boolean): void {
  const want = wantFor(live, agentId)
  if (!want?.most || !!want.isChosen === isChosen) return
  // After a clear the record is new and has none for it yet.
  void edit($, live, book => runChosen(book.wants[agentId] ? book : wanting(book, agentId, want), agentId, isChosen))
  loopOf(live, agentId).want = live.book.wants[agentId]
}

/** What any call has, whatever it asks for. `from` is the subagent it comes from. Where nobody chose that one's effort it hands on none: Claude Code
 *  hands on what somebody set for an agent, and not what a mod sends in its requests. */
export function aroundOf(live: Live, world: World, from?: string): Omit<Call, 'agent' | 'toolInput' | 'definition' | 'kind' | 'last'> {
  const spawner = from ? wantFor(live, from) : undefined
  const isFree = !!spawner?.most && !spawner.isChosen
  return {
    sessionEffort: live.effort, spawnerEffort: from && !isFree ? loopOf(live, from).effort : null, turnEffort: live.turn.chosen === 'yes' && !isFree ? live.effort : null,
    isUnchosen: live.turn.chosen === 'no' && (!from || isFree), asked: live.book.asked, ...world.around,
  }
}

/** Where `agent` comes from. Claude Code offers its agents before the first request lists them, so until then its own are taken for its own. */
export const offerOf = (live: Live, agent: string): Offered | undefined => live.offers.get(agent)
  ?? (ROLE_AGENTS.includes(agent) ? { source: 'plugin', description: null, plugin: 'model-router' }
    : agent === 'general-purpose' || (agent === 'Explore' && !live.offers.size) ? { source: 'built-in', description: null, plugin: 'engine' } : undefined)

/** What an agent runs by, for a dry run and for a skill's own agent. Claude Code names its agents only with the first request, so before that the files of a project's and the
 *  person's own tell, in the order in which it takes them, one that can't be read too, and then the names of its built-in ones, which such a
 *  file stands over. */
export async function likely($: EngineInterface, live: Live, name: string): Promise<Definition> {
  if (live.offers.size || ROLE_AGENTS.includes(name)) return definitionFor($, live.seen, name, offerOf(live, name))
  for (const source of ['projectSettings', 'userSettings']) {
    const found = await likelyFrom($, live.seen, name, source)
    if (found) return { ...found, isLost: true, ...(found.unread ? { modelUnread: true } : {}) }
  }
  return definitionFor($, live.seen, name, BUILT_IN.includes(name) ? { source: 'built-in', description: null, plugin: 'engine' } : undefined)
}

async function definitionsOf($: EngineInterface, live: Live, names: readonly string[]): Promise<Map<string, Definition>> {
  return new Map(await Promise.all([...new Set(names)].map(async name => [name, await likely($, live, name)] as const)))
}

/** Where the person can set the plugin's options from here. The /config of an app has none of them, though Claude Code can list them there too. */
export async function optionsAt($: EngineInterface): Promise<Place> {
  const surfaces = await $.session.surfaces().catch((): string[] => [])
  // At a session's first message an app hasn't said yet that it draws.
  const app = surfaces.length ? '' : String(await $.env.get('CLAUDE_CODE_ENTRYPOINT').catch(() => ''))
  if (!surfaces.includes('terminal')) {
    if (surfaces.includes('desktop') || app.startsWith('claude-desktop')) return 'settings'
    if (surfaces.includes('vscode') || app === 'claude-vscode') return 'plugins'
  }
  return $.config.list().then(rows => (rows.some(({ key }) => key.startsWith('model-router.')) ? 'config' : 'terminal'), () => 'config')
}

/** The main conversation as it stands, for a dry run of its calls. */
export async function sceneOf($: EngineInterface, live: Live, names: readonly string[] = []): Promise<Look & { around: Around }> {
  const found = await look($, live)
  const known = await definitionsOf($, live, ['general-purpose', ...names, ...found.setup.reg.data.rules.keys()])
  const { setup, world } = found
  const model = setup.input.sessionModel
  const sessionEffort = live.isShown ? shownEffort(live, setup) : model ? sureEffort(setup, model, live.logo ?? live.typed) : null
  return { ...found, around: { ...aroundOf(live, world), sessionEffort, define: name => known.get(name) ?? null } }
}
