// The model of the main conversation, where the option session_routing is on. It is chosen as the first request of a turn is about to go out, since only
// then is it known what Claude Code sends that one on. Where something here fails, the request goes out as it came.
import type { EngineInterface, HookStream, ModelUsage, SessionAppendInput, SessionMessage, SkillPromptInput, TurnStepInput, TurnStepResult } from 'claude-code'
import { effortIn, modelIn } from '../core/book'
import type { Book } from '../core/book'
import { FREE, SORTER, choicesOf, goesTo, isDefault, isFor, judgeOf, namedIn, namesModel, nameOf, routingText, setIn, sortingText, stayOn, stayText, toSort, unfreed, unsorted, wentOn } from '../core/conversation'
import type { Choice, Stay, Why } from '../core/conversation'
import { bare } from '../core/ids'
import { pickIn } from '../core/ease'
import { above, isEffort } from '../core/levels'
import { autoText } from '../core/report'
import { given, isPlain, unmarked } from '../core/text'
import { startEffort, titled, usualEffort } from '../core/session'
import type { Setup } from '../core/setup'
import { asked, NO_ASKED, withAsked } from '../core/usage'
import type { Desk } from './board'
import { noteChange } from './effort'
import { edit, idOf, isPersons, isRouted, keepSession, leaveWay, leftBy, likely, look, loopOf, noteTheirs, optionsAt, ownOf, pickedOf, remember, switches, wake } from './live'
import type { Doing, Fork, Live, To, Turn } from './live'
import { commandLine, noteFailure } from './machine'
import { notice, refresh } from './status'
import { total } from './requests'
import { count, keepMoved, movedIn, saves } from './storage'

const [TIMEOUT, WORDS] = [4_000, 20] // ms and tokens for an answer of one word
const OTHERS = 50 // prompts nobody typed that may still wait for their turn
const FORKS = 10 // skills whose agent may still have to start
const TOLD = 'auto-told' // in the store once the person read what `auto` does
const PLUGIN = /^\/|^.*:/ // what a call may leave out of a skill's name or put before it
const REVIEWS = 'code-review' // Claude Code's own, which does its work in an agent and doesn't say so (measured on 2.1.358)
const PLUGINS = /^The \S+ plugin sent a message:\n/ // Claude Code opens the turn of a plugin's prompt so, and no hook hears of that prompt (measured on 2.1.358)

/** A prompt that nobody typed enters, such as an agent's report. Its turn goes on with the work at hand. */
export function noteOther(live: Live, text: string): void {
  remember(live.others, text, true, OTHERS)
}

/** The calls of the Skill tool under way that asked for `skill`. The person can type one while Claude or an agent calls another. */
export const callsOf = (live: Live, skill: string): Doing[] => [...live.underWay].filter(({ skill: called }) => called?.replace(PLUGIN, '') === skill.replace(PLUGIN, ''))

/** Claude Code loads a skill, whose text tells what the turn that it may start asks for. One with `context: fork` does its work in an agent. */
export function noteSkill(live: Live, { skill, text, frontmatter: { agent, model, context }, frontmatterProblem }: SkillPromptInput): void {
  const names = namesModel(model, !!frontmatterProblem)
  const isFork = context === 'fork' || (skill === REVIEWS && !names)
  const call = callsOf(live, skill).at(-1) ?? null
  if (!call) {
    const [texts, isNamed] = [live.skills?.text ?? '', live.skills?.isNamed ?? false]
    live.skills = { text: `${texts}${texts && '\n\n'}${text}`, isNamed: isNamed || (!isFork && names) }
  }
  // One that an agent calls goes on that agent's model, which is the person's own only where a skill started that one too.
  const isInside = call?.agentId !== undefined && !live.loops.get(call.agentId)?.isForked
  if (isFork) live.forks = [...live.forks, { agent: given(agent) ? String(agent) : null, isNamed: names || isInside, call }].slice(-FORKS)
}

/** The skill that an agent with no spawn comes from: the first whose call is at work, or else the last that loaded. The others then are left from calls that
 *  are over and from agents that have such a skill in their file, which start none for it. */
function takeFork(live: Live): Fork | undefined {
  const fork = live.forks.find(({ call }) => call && live.underWay.has(call))
  const last = live.forks.at(-1)
  live.forks = fork ? live.forks.filter(one => one !== fork) : []
  return fork ?? last
}

/** Puts on record what the person said of the model, for the whole session. */
function noteSaid($: EngineInterface, live: Live, choice: Choice, stay?: Stay): Promise<void> {
  live.said = choice
  return edit($, live, book => ({ ...book, choice, ...(stay ? { stay } : {}) }))
}

/** The person gives the choice of the model back: their next prompt makes it, and freely. */
export async function handBack($: EngineInterface, live: Live): Promise<void> {
  const { reg, input: { sessionModel: own } } = (await look($, live)).setup
  const on = reg.family(own)
  live.turn.isFreed = true
  keepSession($, live)
  await noteSaid($, live, { ...live.book.choice, by: 'router' }, own && on ? { on, own, isFree: true } : undefined)
}

/** The person picked a model for this session, as `said` names it, or its default, which is none. `own` is the session's from here on, where that is told, and `seen`
 *  what told of it. */
async function notePick($: EngineInterface, live: Live, desk: Desk, said: string, { isNone = false, own, ...seen }: Choice & { isNone?: boolean; own?: string }): Promise<void> {
  if (seen.row) live.rows.add(seen.row)
  const { setup } = await look($, live)
  const { resumed, book: { stay } } = live
  // After a resume, the model that Claude Code put the session on is theirs once they choose it, also for the next load of the mod, and any other choice leaves them on their own.
  const isTheirs = resumed !== undefined && isFor(setup, said, resumed.on)
  const theirs = own ?? (isTheirs && !isNone ? resumed.on : undefined)
  if (resumed) live.resumed = isTheirs ? undefined : { ...resumed, own: ownOf(live, resumed.on) }
  if (resumed) keepSession($, live)
  const [choice, isPicked] = [{ ...live.book.choice, ...seen }, live.book.choice?.by === 'person']
  await noteSaid($, live, isNone ? choice : { ...choice, by: 'person' }, stay && theirs ? { ...stay, own: theirs } : stay)
  if (isNone && !isPicked) return
  if (isNone) await handBack($, live)
  leaveWay(live)
  refresh($, live, desk)
}

export const ROWS = 4_096 // the most rows Claude Code gives with their IDs, which it leaves out where nobody says how many (measured on 2.1.355 and 2.1.358)
/** Looks up what the person said of the model since the last look: with --model as this process started, and with /model, which an event tells of too, but not in some
 *  setups. That command line can name an effort too. Gives the conversation's rows. */
export async function noteWords($: EngineInterface, live: Live, desk: Desk): Promise<SessionMessage[]> {
  const read = await $.session.messages({ last: ROWS })
  const rows = Array.isArray(read) ? read : []
  const { CLAUDE_PID: pid = '' } = await $.process.hookEnv()
  if (pid !== (live.book.choice?.pid ?? '')) {
    const prompts = [...rows.filter(({ role }) => role === 'user').map(({ text }) => text), live.turn.asks ?? '']
    const started = await commandLine($)
    const [named, effort] = [modelIn(started, prompts), effortIn(started, prompts)]
    if (live.typed === undefined && isEffort(effort)) {
      live.typed = effort
      keepSession($, live) // this line isn't read again
    }
    if (named && named !== 'default') await notePick($, live, desk, named, { pid })
    else await noteSaid($, live, { ...live.book.choice, pid })
  }
  const last = setIn(rows)
  // A rewind can make an older one the last.
  if (last && last.uuid !== live.book.choice?.row && !live.rows.has(last.uuid ?? '')) await notePick($, live, desk, last.text, { row: last.uuid, isNone: isDefault(last.text) })
  return rows
}

/** A row of a command of the person's: the answer of /model tells of a pick also where it leaves the session on the model it had, and only that of a bare /effort what was
 *  chosen in its picker. A project's own command and a prompt can bring a row with the same words (all measured on 2.1.358), so the first after the picker counts, and none
 *  that Claude Code marks as a command's text. */
export async function noteCommand($: EngineInterface, live: Live, desk: Desk, { uuid, message: { content, isMeta } }: SessionAppendInput): Promise<void> {
  const text = content.map(block => (block.type === 'text' ? block.text : '')).join('')
  const [isAnswer, effort] = /^\s*<local-command-stdout>(?:Set effort level to (\w+))?/.exec(text) ?? []
  const isPicked = live.isPicking && !!isAnswer && !isMeta
  if (isPicked) live.isPicking = false
  if (isPicked && effort) {
    await wake($, live)
    noteChange($, live, effort)
    return refresh($, live, desk)
  }
  if (!setIn([{ role: 'user', text }])) return
  await wake($, live)
  if (isMeta) { // read already, for this load of the mod and for later ones, which don't see the mark
    if (uuid) live.rows.add(uuid)
    return noteSaid($, live, { ...live.book.choice, row: uuid })
  }
  if (pickIn([{ role: 'user', text }])) {
    noteTheirs(live)
    keepSession($, live)
  }
  await notePick($, live, desk, text, { row: uuid, isNone: isDefault(text) })
}

/** The model for a request of an agent. One that a skill with `context: fork` started has no spawn, and after a resume Claude Code puts it on the model the
 *  conversation had been moved to (measured on 2.1.358). It gets the person's own, unless the skill or the file of the agent it names has a model. */
export async function forkedOn($: EngineInterface, live: Live, desk: Desk, { agentId, model }: { agentId: string; model: string }): Promise<string> {
  const loop = loopOf(live, agentId)
  if (loop.isForked === undefined && loop.first === null && loop.agent === null) {
    const fork = takeFork(live)
    loop.isForked = false
    if (fork && !fork.isNamed && ownOf(live, model) !== model) {
      await noteWords($, live, desk)
      const file = fork.agent === null ? null : await likely($, live, fork.agent).catch(() => null)
      // Of an agent that none or no readable file defines, Claude Code takes no model.
      loop.isForked = !namesModel(file?.model, !!(file?.unread ? file.among?.length : file?.modelUnread))
    }
  }
  return loop.isForked ? ownOf(live, model) : model
}

/** What the main conversation's turn that begins asks for, and whether a skill names its model. Nothing is asked where nobody typed its text. */
export function askedBy(live: Live, text: string): Pick<Live['turn'], 'asks' | 'args' | 'isNamed'> {
  const { skills } = live
  live.skills = undefined
  // The turn's own text has the skill's name and the words typed after it.
  if (/^\s*<command-message>/.test(text)) {
    const [args = '', ...rest] = /<command-args>([^]*)/.exec(text)?.[1]!.split('</command-args>') ?? []
    return { asks: skills ? `${text}\n\n${skills.text}` : '', args: rest.length ? args : '', isNamed: !!skills?.isNamed }
  }
  return text.trim() && !live.others.has(text) && !PLUGINS.test(text) ? { asks: text } : {}
}

/** The session's model changed. Claude Code puts a session that is resumed on the model of its last answer, which can be one that was chosen here (measured on 2.1.358).
 *  It also changes it by itself, and tells the same for each change of the plan mode on `opusplan`, where the session's model stays. Any other change is the person's. */
export async function noteSwitch($: EngineInterface, live: Live, desk: Desk, { source, requested_model: asked, to_model: own }: { source: string; requested_model: string | null; to_model: string }): Promise<void> {
  live.resumed = source === 'resume' ? { on: own } : undefined
  keepSession($, live)
  leaveWay(live)
  live.fell = source === 'auto' ? own : undefined
  if (source !== 'auto' && source !== 'resume') await notePick($, live, desk, own, { own, isNone: asked === null })
}

/** The same as a session opens or /resume brings another conversation, where Claude Code's guard keeps that switch from the mod: the record tells of the person's own
 *  model, and the command line that no other was named for this session. Never throws. */
export async function findResumed($: EngineInterface, live: Live): Promise<void> {
  if (!isPersons(live)) return
  // Claude Code stores the record only as a turn ends, so a session killed in its first one has none. Any other has a `choice`, and what it says stands.
  const kept = live.book.stay || live.book.choice ? undefined : await $.session.id().then(id => movedIn($, id))
  if (kept) await edit($, live, book => ({ ...book, stay: book.stay ?? kept }))
  const { stay } = live.book
  if (!stay) return
  const { reg, input: { sessionModel: on, ownNames } } = (await look($, live)).setup
  // Where the person's settings or variables name that model, the session is on it by their own choice.
  if (!on || reg.family(on) !== stay.on || bare(on) === bare(stay.own) || [...ownNames].some(name => reg.family(name) === stay.on)) return
  const started = await commandLine($)
  if (started.trimEnd().includes('\n') && modelIn(started) === null) live.resumed = { on }
}

/** Puts on record where a request takes the conversation. An answer makes that so. Where the turn ends with none, no prompt cache holds the conversation there, so it is again
 *  where it was, and the person reads `said` then. */
function settle($: EngineInterface, live: Live, stay: Stay, said: string | null = null): void {
  const { turn, turn: { undo }, book: { stay: was } } = live
  if (JSON.stringify(stay) === JSON.stringify(was)) return
  void edit($, live, book => ({ ...book, stay }))
  if (!was && live.id !== null && !bare(stay.own).includes(stay.on)) void keepMoved($, live.id, stay)
  turn.undo = () => {
    // What the person said of the model since stands, and so does a compaction.
    if (JSON.stringify(live.book.stay) === JSON.stringify(stay)) {
      leaveWay(live)
      void edit($, live, ({ stay: _, ...book }) => ({ ...book, ...(was ? { stay: was } : {}) }))
      if (said && live.book.choice?.by !== 'person') $.ui.log(said)
    }
    undo?.()
  }
}

/** The same, and tells the person where the conversation runs on another model from here on. */
async function leave($: EngineInterface, live: Live, desk: Desk, setup: Setup, stay: Stay): Promise<void> {
  const { stay: was } = live.book
  const isMoved = stay.on !== was?.on
  // With the option off the next prompt goes there again.
  settle($, live, stay, was && isMoved && isRouted(live, setup) ? stayText(setup, was, true) : null)
  if (!isMoved) return
  const said = stayText(setup, stay, true)
  if (said) $.ui.log(said)
  refresh($, live, desk)
}

/** An answer tells which model a family's name runs on. */
function noteId(live: Live, { reg }: Setup, id: string | undefined): void {
  const family = reg.family(id)
  if (!id || !family || id === family || live.ids.get(family) === id) return
  live.ids.set(family, id)
}
/** The same of a request that went out under such a name. Never throws. */
async function noteAnswer($: EngineInterface, live: Live, id: string): Promise<void> {
  const to = live.turn.way?.to
  if (!to || to === id || live.ids.get(to) === id) return
  await look($, live).then(({ setup }) => { if (setup.reg.family(id) === to) noteId(live, setup, id) }, () => {})
}

/** Adds a request to those that `countAsked` puts into the day's usage as the turn ends. */
function noteAsked(live: Live, kind: 'main' | 'sorts', model: string, usage: ModelUsage): void {
  live.asked = asked(live.asked, kind, model, total(usage))
}

export function countAsked($: EngineInterface, live: Live): void {
  const { asked: more } = live
  if (more === NO_ASKED) return
  live.asked = NO_ASKED
  void count($, Date.now(), day => withAsked(day, more))
}

/** Puts a prompt to Sonnet with the question `system`. Gives the text of the answer, or why there is none. */
export async function askSorter($: EngineInterface, live: Live, setup: Setup, system: string, prompt: string, signal: AbortSignal): Promise<{ text: string | null; why: string }> {
  const reply = await $.model.complete({ model: SORTER, system, prompt, maxTokens: WORDS, effort: 'low', timeoutMs: TIMEOUT }, { signal }).catch(() => null)
  if (!reply?.isAnswered) return { text: null, why: reply?.reason ?? 'refused' }
  noteId(live, setup, reply.model)
  noteAsked(live, 'sorts', reply.model ?? SORTER, reply.usage)
  return { text: reply.text, why: 'no clear answer' }
}

type Asked = { asks: string; words: string; last: string; own: string; from: string | null; least: string | null }
/** Has a prompt sorted. It names none where that fails, takes too long or brings no clear answer. `why` is for a conversation that this leaves on the session's own model. */
export async function sort($: EngineInterface, live: Live, setup: Setup, { asks, last, own, from, least }: Omit<Asked, 'words'>, signal: AbortSignal): Promise<{ name: string | null; why: Why }> {
  const { turn } = live
  if (switches(live).sessionRouting === 'auto' && isRouted(live, setup) && !setup.isClosed(SORTER)) await tellFirst($, live, own) // blocked, it sorts nothing
  const [choices, began] = [choicesOf(setup, least), Date.now()]
  const { text, why } = await askSorter($, live, setup, sortingText(setup, choices, own, from), toSort(asks, last), signal)
  const name = text === null ? null : namedIn(setup, text, own)
  if (choices.some(([one]) => setup.reg.stronger(judgeOf(choicesOf(setup), own), one))) turn.sorted = name // else its list had no name for ordinary work
  $.ui.log(`Model Router: the prompt was sorted as ${name ?? `none (${why})`} in ${Date.now() - began} ms`, { to: 'debug' })
  return { name, why: name ? 'hard' : unsorted(why) }
}

export function isPlanning($: EngineInterface): Promise<boolean> {
  return $.state.get({ plugin: 'engine', key: 'mode' }).then(({ value }) => value === 'plan', () => false)
}

/** The model for a prompt's first request, and why where that is the session's own. Null where the person stopped the turn meanwhile. */
async function choose($: EngineInterface, live: Live, setup: Setup, asked: Asked, signal: AbortSignal): Promise<Pick<Stay, 'on' | 'why'> | null> {
  const { asks, words, own, least } = asked
  const choices = least === own ? [] : choicesOf(setup, least)
  const { stay } = live.book
  if (!choices.length || !asks) return { on: own, why: least !== own ? undefined : stay ? stay.why : 'late' }
  const isPlan = await isPlanning($)
  const { name, why } = isPlan ? { name: judgeOf(choices, own), why: 'plan' as const } : await sort($, live, setup, asked, signal)
  if (signal.aborted) return null
  const on = goesTo(setup, choices, own, name, words)
  if (on !== own) return { on }
  return { on, why: goesTo(setup, choices, own, name, '') === own ? why : 'named' }
}

/** Tells the person once what `auto` does, with the first prompt that it has sorted. Escape before the answer takes the line off the screen, so only an answer settles that
 *  (`mainRequest`). The store isn't asked after that, since it answers behind its writes. Never throws. */
async function tellFirst($: EngineInterface, live: Live, own: string): Promise<void> {
  const { turn } = live
  if (live.isTold) return
  live.isTold = !!await $.store.get(TOLD).catch(() => false)
  if (live.isTold) return
  turn.tells = true
  $.ui.log(unmarked(autoText(own, await optionsAt($))))
}

export const answersIn = (rows: readonly SessionMessage[]): SessionMessage[] => rows.filter(({ role }) => role === 'assistant')
/** Whether the conversation with these rows had an answer. Where a first request failed they hold a line of Claude Code's own as one, which Claude isn't given (measured
 *  on 2.1.358). */
async function hasAnswer($: EngineInterface, { book: { stay, isCompacted } }: Live, rows: readonly SessionMessage[]): Promise<boolean> {
  if (!answersIn(rows).length || stay || isCompacted) return answersIn(rows).length > 0
  return $.session.messages({ as: 'api' }).then(given => given.some(({ role }) => role === 'assistant'), () => true)
}
/** The text of Claude's last answer among these rows, '' for none. A line that tells of a failure stands there as one too, whatever it says, and also after a resume. Claude
 *  isn't given it, and each other text as the row has it (measured on 2.1.358). */
export async function lastAnswer($: EngineInterface, rows: readonly SessionMessage[]): Promise<string> {
  const last = answersIn(rows).filter(({ text }) => text.trim()).at(-1)?.text ?? ''
  const given = last ? await $.session.messages({ as: 'api' }).catch(() => []) : []
  const texts = given.flatMap(({ role, content }) => (role === 'assistant' ? content.flatMap(({ type, text }) => (type === 'text' && typeof text === 'string' && text.trim() ? [text] : [])) : []))
  return texts.some(text => text.trim() === last.trim()) ? last : texts.at(-1) ?? last
}
/** The model that the conversation's prompt cache is on as its next prompt comes, null for none, and the weakest that this prompt can choose, null for any. One that had
 *  answers before anything chose here has it on the session's own, until it is compacted. */
function cacheOf({ stay, isCompacted }: Book, own: string, hasAnswers: boolean): { from: string | null; least: string | null } {
  const from = stay && (hasAnswers || !stay.isFree) ? stay.on : hasAnswers ? own : null
  return { from, least: (stay ? stay.isFree : isCompacted) ? null : from }
}

/** How the option stands for the conversation with these rows, in a line for the person, null where it is off. */
export async function routingOf($: EngineInterface, live: Live, setup: Setup, rows: readonly SessionMessage[]): Promise<string | null> {
  const { book, book: { stay } } = live
  const [by, own] = [leftBy(live, setup), setup.reg.family(setup.input.sessionModel)]
  if (by === 'off') return null
  // Giving the choice back helps only where nothing else keeps the prompts from it.
  const left = by === 'person' ? leftBy(live, setup, 'router') ?? by : by
  const least = own && cacheOf(book, own, await hasAnswer($, live, rows)).least
  return left === 'off' ? null : routingText(setup, left, by === 'person', stay, least)
}

const AS_IS: To = { to: null }
/** After a resume Claude Code sends the effort it has for `model`, which it put the session on, where nobody chose another. One that the person set holds on each. */
const homeOf = ({ typed }: Live, setup: Setup, model: string, to: string): To => (typed ? { to } : { to, efforts: [startEffort(setup, model), startEffort(setup, to)] })
type Step = Pick<TurnStepInput, 'model' | 'index'>
/** Where a request of the main conversation goes. On another model than the session's own it runs at the effort that one has by itself, and never above the session's. */
async function wayOf($: EngineInterface, live: Live, desk: Desk, { model, index }: Step, signal: AbortSignal): Promise<To> {
  const isAlways = switches(live).sessionRouting === 'always'
  if (!isAlways && !live.book.stay && !live.resumed && !isRouted(live, (await look($, live)).setup)) return AS_IS
  const { turn } = live
  const rows = await noteWords($, live, desk)
  const { setup } = await look($, live)
  const { reg, input: { sessionModel } } = setup
  // Under managed settings nothing else tells that Claude Code put the session there, and at a terminal its model can show that later.
  if (turn.isLost) live.fell = model
  // It changed with nothing that told of it, as where somebody typed /model in the desktop app.
  const isFallen = turn.isLost || bare(live.fell ?? '') === bare(sessionModel ?? '')
  if (sessionModel && live.book.stay && bare(live.book.stay.own) !== bare(sessionModel) && !isFallen) await notePick($, live, desk, sessionModel, { own: sessionModel })
  const [{ stay, choice }, own, named, isOpen] = [live.book, reg.family(sessionModel), ownOf(live, model), isRouted(live, setup)]
  const isResumed = bare(named) !== bare(model)
  const theirs = isResumed ? homeOf(live, setup, model, named) : AS_IS
  // Where `auto` moved nothing the person reads nothing of it.
  const picked = isAlways || stay ? pickedOf(live, setup) : null
  if (picked) void notice($, live, [picked])
  if (!isOpen && !live.turn.isNamed && sessionModel) {
    // The option is off again, or the person picked the model. A resumed conversation goes back to their own.
    if (stay && choice?.by === 'person') settle($, live, { on: own ?? sessionModel, own: sessionModel })
    else if (stay) await leave($, live, desk, setup, wentOn(reg, stay, named))
    return theirs
  }
  // On a model that nothing places, or on one that a skill, a fallback or `opusplan` names, it goes as it came.
  if (!isOpen || !sessionModel || !own || live.turn.isNamed || bare(named) !== bare(sessionModel)) {
    if (stay) settle($, live, wentOn(reg, stay, model, turn.isFreed))
    return AS_IS
  }
  /** For a request on family `on`. After a resume, the session's own has to be named too, and the other one not. */
  const goes = (on: string): To => {
    if (on === own) return on === reg.family(model) ? AS_IS : homeOf(live, setup, model, sessionModel)
    const to = nameOf(setup, on)
    const [most, theirs] = [to && usualEffort(setup, idOf(live, setup, on)), startEffort(setup, sessionModel)]
    return { to: on === reg.family(model) ? null : to, own, most, ...(isResumed && !live.typed ? { efforts: [startEffort(setup, model), above(most, theirs) ? theirs : most] } : {}) }
  }
  const asks = index === 0 ? live.turn.asks : undefined
  if (asks === undefined) {
    if (!stay) return theirs
    const choices = choicesOf(setup, stay.on)
    const stays = choices.some(([name]) => name === stay.on) ? stay.on : own
    // Plan mode can begin in mid-turn.
    const on = stays !== own && await isPlanning($) ? judgeOf(choices, own) : stays
    // They can have given the choice back in this turn, which is for their next prompt.
    const isFree = stay.isFree && turn.isFreed
    const kept = stay.isFree && !isFree && index === 0 ? unfreed(stay) : stay
    const why = on !== own ? undefined : on === stay.on ? kept.why : stays === own ? undefined : 'plan'
    await leave($, live, desk, setup, stayOn(on, sessionModel, { isFree, why }))
    return goes(on)
  }
  const { from, least } = cacheOf(live.book, own, await hasAnswer($, live, rows))
  const sorted = await choose($, live, setup, { asks, words: turn.args ?? asks, last: from && least !== own ? await lastAnswer($, rows) : '', own, from, least }, signal)
  if (!sorted || live.turn !== turn) return AS_IS // its turn is over
  if (live.book.choice?.by === 'person') return wayOf($, live, desk, { model, index }, signal) // they picked one meanwhile
  // A choice that they gave back while this one was made is for their next prompt.
  const { on, why } = sorted
  const chosen = stayOn(on, sessionModel, { isFree: turn.isFreed, why })
  const isMoved = on !== (from ?? own)
  const said = isMoved ? stayText(setup, chosen, !!from) : null
  settle($, live, chosen, said && (stay && !stay.isFree ? stayText(setup, stay, true) : FREE))
  if (said) $.ui.log(said)
  if (isMoved) refresh($, live, desk)
  return goes(on)
}

/** The same for the next request, whether that asks or something before it, such as the row that names its model. A prompt is sorted once for both. */
function wayAhead($: EngineInterface, live: Live, desk: Desk, { model, index }: Step, signal: AbortSignal): Promise<To> {
  const { turn } = live
  if (turn.ahead && turn.ahead.index === index && bare(turn.ahead.model) === bare(model)) return turn.ahead.way
  // A choice that was cut short is none: an agent can have asked, and its end isn't the turn's.
  const way = wayOf($, live, desk, { model, index }, signal).finally(() => { if (signal.aborted) turn.ahead = undefined })
  turn.ahead = { model, index, way }
  return way
}

function isOff(live: Live): boolean {
  const { mode, sessionRouting } = switches(live)
  return mode === 'off' || sessionRouting === 'off'
}

/** Whether the option leaves the conversation alone, and nothing it did before is left. */
function isIdle(live: Live): boolean {
  const { resumed, book: { stay } } = live
  return isOff(live) && !resumed && (!stay || bare(stay.own).includes(stay.on))
}

/** A model's ID or its family's name as Claude may read it: a project's settings can give a model a name of any words. */
export function readable(live: Live, setup: Setup, model: string): string | null {
  const { reg } = setup
  const id = reg.has(model) ? idOf(live, setup, model) : model
  return isPlain(id) ? id : reg.has(model) ? model : reg.family(model)
}

/** The model that the main conversation's next request goes out on where Claude Code names `model`, null for that one. */
export async function goesOut($: EngineInterface, live: Live, desk: Desk, model: string, signal: AbortSignal): Promise<string | null> {
  await wake($, live)
  if (isIdle(live)) return null
  const { turn: { steps, way, isNamed, isOver }, book: { stay } } = live
  if (isNamed && !isOver) return null // the model of a command, which only the turn's own requests tell
  const { setup } = await look($, live)
  // Between two turns an agent asks, and that chooses nothing.
  const stays = (): To => ({ to: stay && isRouted(live, setup) && stay.on !== setup.reg.family(model) ? stay.on : null })
  const { to } = steps && bare(way?.from) === bare(model) ? way! : isOver ? stays() : await wayAhead($, live, desk, { model, index: steps }, signal)
  return !to || bare(to) === bare(model) ? null : readable(live, setup, to)
}

export type Sends = ((e: TurnStepInput) => HookStream<any, TurnStepResult>) & { signal: AbortSignal }

/** A request of the main conversation. */
export async function* mainRequest($: EngineInterface, live: Live, desk: Desk, e: TurnStepInput, next: Sends): AsyncGenerator<any, TurnStepResult, unknown> {
  await wake($, live)
  const { turn } = live
  const isAlone = isIdle(live)
  const done = yield* isAlone ? next(e) : routed($, live, desk, e, next)
  turn.isLost = !done.usage || done.stopReason === 'refusal'
  if (!done.usage) return done
  if (live.turn.tells && !live.isTold) {
    live.isTold = true
    void saves(() => $.store.set(TOLD, true))
  }
  if (live.turn.undo) {
    live.turn.undo = undefined
    keepSession($, live) // the choice that the person gave back is used up
  }
  // `auto` leaves many a conversation alone, and those aren't counted.
  if (!isOff(live) && (live.book.stay || switches(live).sessionRouting === 'always')) noteAsked(live, 'main', done.usage.model, done.usage)
  // Claude Code drops the tool calls of a stopped answer once it has this result, and until then they can begin to run (measured on 2.1.358). So nothing waits before that.
  if (done.stopReason === 'refusal') return done
  if (live.book.isCompacted) await edit($, live, ({ isCompacted: _, ...book }) => book) // its prompt cache is there again
  // Nor does the next prompt choose freely then, unless the person turned the routing on meanwhile.
  if (isAlone && isIdle(live) && live.book.stay?.isFree) await edit($, live, book => (book.stay ? { ...book, stay: unfreed(book.stay) } : book))
  await noteAnswer($, live, done.usage.model)
  return done
}

/** The request at the effort that its way gives it, where nobody chose one for the turn. */
function sentAt({ chosen }: Turn, { most, efforts }: To, e: TurnStepInput): TurnStepInput {
  const [was, is] = efforts ?? []
  const effort = chosen !== 'no' ? null : e.effort === was ? is : typeof e.effort === 'string' && above(e.effort, most) ? most : null
  return effort ? { ...e, effort } as TurnStepInput : e
}

/** A safety classifier stopped the chosen model's answer. Claude Code asks once more (measured on 2.1.358), and from that request on the conversation runs on the session's
 *  own model. Never waits: see `mainRequest`. */
function leaveStopped($: EngineInterface, live: Live, desk: Desk, { own }: To): void {
  const { stay, choice } = live.book
  // The person can have picked a model meanwhile, or given that choice back.
  if (!own || !stay || stay.on === own || choice?.by === 'person') return
  leaveWay(live)
  void edit($, live, book => ({ ...book, stay: { on: own, own: stay.own, why: 'failed' } }))
  $.ui.log(`${titled(stay.on)}'s answer was stopped. This conversation now runs on ${titled(own)}, the session's own model.`)
  refresh($, live, desk)
}

/** The same on the model its prompt was sorted to. Where it gets no answer there, it goes out on the session's own, and the conversation stays on that once it answers. */
async function* routed($: EngineInterface, live: Live, desk: Desk, e: TurnStepInput, next: Sends): AsyncGenerator<any, TurnStepResult, unknown> {
  const { turn } = live
  /** After a failure: the session's own model, which Claude Code may not name again, and what the person reads once that answers. */
  const back = async (): Promise<{ own: string; said: string | null; other: string | null }> => {
    const { setup } = await look($, live)
    const own = setup.input.sessionModel ?? e.model
    const [{ stay }, on] = [live.book, setup.reg.family(own) ?? own]
    const was = stay?.on !== on ? stay?.on : undefined
    settle($, live, stayOn(on, own, { why: was ? 'failed' : stay?.why }))
    refresh($, live, desk)
    turn.way = { from: e.model, ...(bare(ownOf(live, e.model)) === bare(e.model) ? { to: own } : homeOf(live, setup, e.model, own)) }
    const failed = was ? `${titled(was)} gave no answer.` : null
    const other = setup.reg.family(e.model)
    return { own, said: failed && `${failed} ${stayText(setup, { on, own }, true)}`, other: failed && other && `${failed} This one is from ${titled(other)}, your fallback model.` }
  }
  let { way } = turn
  if (way?.count === e.messageCount) {
    // Claude Code asks again with the same messages: for an older version, where the API knows no such model, or for the person's fallback model (measured on
    // 2.1.358). The session's own comes first, and where that fails too, what Claude Code asks for.
    const failed = way.to ?? way.from
    const { own, said, other } = await back()
    /** What Claude Code asks for now. */
    const asIs = async function* (line: string | null): AsyncGenerator<any, TurnStepResult, unknown> {
      turn.way = { from: e.model, to: null }
      const done = yield* next(e)
      if (line && done.usage) $.ui.log(line)
      return done
    }
    if (bare(own) === bare(e.model)) return yield* asIs(said)
    if (bare(own) === bare(failed)) return yield* asIs(other)
    try {
      const done = yield* next({ ...sentAt(turn, turn.way!, e), model: own })
      if (said && done.usage) $.ui.log(said)
      if (done.usage || done.stopReason || next.signal.aborted) return done
    } catch (error) {
      if (next.signal.aborted) throw error
    }
    return yield* asIs(other)
  }
  const isLeft = e.index > 0 && !!live.book.stay && !turn.isPlanned && await isPlanning($)
  if (isLeft) turn.isPlanned = true
  if (way?.from !== e.model || e.index === 0 || isLeft) way = turn.way = { from: e.model, ...await wayAhead($, live, desk, e, next.signal).catch((error: unknown) => { noteFailure($, { kind: 'throw', message: String(error) }); return AS_IS }) }
  turn.ahead = undefined
  const [at, to] = [sentAt(turn, way, e), way.to ?? e.model]
  // After a resume Claude Code can name the chosen model itself.
  if (to === e.model && (turn.isNamed || bare(ownOf(live, to)) === bare(to))) return yield* next(at)
  way.count = e.messageCount
  const done = yield* next({ ...at, model: to })
  way.count = undefined
  if (done.stopReason === 'refusal') leaveStopped($, live, desk, way)
  if (done.usage || done.stopReason || next.signal.aborted) return done
  const { own, said } = await back()
  if (bare(own) === bare(to)) return done
  const again = yield* next({ ...sentAt(turn, turn.way!, e), model: own })
  if (said && again.usage) $.ui.log(said)
  return again
}
