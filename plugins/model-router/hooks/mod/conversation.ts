// The model of the main conversation, where the option session_routing is on. It is chosen as the first request of a turn is about to go out, since only
// then is it known what Claude Code sends that one on. Where something here fails, the request goes out as it came.
import type { EngineInterface, HookStream, SkillPromptInput, TurnStepInput, TurnStepResult } from 'claude-code'
import { startedAs } from '../core/book'
import { SORTER, choicesOf, goesTo, isFor, judgeOf, namedIn, namesModel, nameOf, pickIn, sortingText, stayText, toSort, wentOn } from '../core/conversation'
import type { Stay } from '../core/conversation'
import { bare } from '../core/ids'
import { given } from '../core/text'
import { titled } from '../core/session'
import type { Setup } from '../core/setup'
import type { Desk } from './board'
import { edit, isPersons, isRouted, likely, look, loopOf, ownOf, remember, wake } from './live'
import type { Fork, Live } from './live'
import { refresh } from './status'

const [TIMEOUT, WORDS] = [4_000, 20] // ms and tokens for an answer of one word
const OTHERS = 50 // prompts nobody typed that may still wait for their turn
const FORKS = 10 // skills whose agent may still have to start
const PLUGIN = /^\/|^.*:/ // what a call may leave out of a skill's name or put before it
const REVIEWS = 'code-review' // Claude Code's own, which does its work in an agent and doesn't say so (measured on 2.1.358)
const PLUGINS = /^The \S+ plugin sent a message:\n/ // Claude Code opens the turn of a plugin's prompt so, and no hook hears of that prompt (measured on 2.1.358)

/** A prompt that nobody typed enters, such as an agent's report. Its turn goes on with the work at hand. */
export function noteOther(live: Live, text: string): void {
  remember(live.others, text, true, OTHERS)
}

/** Claude Code loads a skill, whose text tells what the turn that it may start asks for. One with `context: fork` does its work in an agent. */
export function noteSkill(live: Live, { skill, text, frontmatter: { agent, model, context }, frontmatterProblem }: SkillPromptInput): void {
  const names = namesModel(model, !!frontmatterProblem)
  const isFork = context === 'fork' || (skill === REVIEWS && !names)
  // The person can type one while Claude or an agent calls another.
  const call = [...live.underWay].filter(({ skill: called }) => called?.replace(PLUGIN, '') === skill.replace(PLUGIN, '')).at(-1) ?? null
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

/** Looks up what the person chose last. After a resume, the model that Claude Code put the session on is theirs once they choose it, and any other choice they made
 *  leaves them on their own. */
async function notePick($: EngineInterface, live: Live) {
  const rows = await $.session.messages()
  const [pick, { resumed }] = [pickIn(rows, !!live.book.stay), live]
  if (resumed && pick !== null) live.resumed = isFor((await look($, live)).setup, pick, resumed.on) ? undefined : { ...resumed, own: ownOf(live, resumed.on) }
  return { rows, isPicked: pick !== null }
}

/** The model for a request of an agent. One that a skill with `context: fork` started has no spawn, and after a resume Claude Code puts it on the model the
 *  conversation had been moved to (measured on 2.1.358). It gets the person's own, unless the skill or the file of the agent it names has a model. */
export async function forkedOn($: EngineInterface, live: Live, { agentId, model }: { agentId: string; model: string }): Promise<string> {
  const loop = loopOf(live, agentId)
  if (loop.isForked === undefined && loop.first === null && loop.agent === null) {
    const fork = takeFork(live)
    loop.isForked = false
    if (fork && !fork.isNamed && ownOf(live, model) !== model) {
      await notePick($, live)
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
  if (/^\s*<command-message>/.test(text)) return { asks: skills ? `${text}\n\n${skills.text}` : '', args: /<command-args>([^]*?)<\/command-args>/.exec(text)?.[1] ?? '', isNamed: !!skills?.isNamed }
  return text.trim() && !live.others.has(text) && !PLUGINS.test(text) ? { asks: text } : {}
}

/** Claude Code puts a session that is resumed on the model of its last answer, which can be one that was chosen here (measured on 2.1.358). */
export function noteSwitch(live: Live, { source, to_model: on }: { source: string; to_model: string }): void {
  live.resumed = source === 'resume' ? { on } : undefined
  live.turn.way = undefined
}

/** The same as a session opens where Claude Code's guard keeps that switch from the mod: the record tells of the person's own model, and the command line that no
 *  other was named for this session. Never throws. */
export async function findResumed($: EngineInterface, live: Live): Promise<void> {
  const { stay } = live.book
  if (!stay || stay.isPicked || live.resumed || !isPersons(live)) return
  const { reg, input: { sessionModel: on, ownNames } } = (await look($, live)).setup
  // Where the person's settings or variables name that model, the session is on it by their own choice.
  if (!on || reg.family(on) !== stay.on || bare(on) === bare(stay.own) || [...ownNames].some(name => reg.family(name) === stay.on)) return
  const { CLAUDE_PID: own = '' } = await $.process.hookEnv()
  const started = await startedAs(own, argv => $.process.run(argv).then(({ stdout }) => stdout, () => ''))
  if (/\n\s*\S/.test(started) && !/ --model[= ]/.test(started)) live.resumed = { on }
}

/** Puts on record where the conversation is. */
function settle($: EngineInterface, live: Live, stay: Stay): void {
  if (JSON.stringify(stay) !== JSON.stringify(live.book.stay)) void edit($, live, book => ({ ...book, stay }))
}

/** The same, and tells the person where the conversation runs on another model from here on. */
async function leave($: EngineInterface, live: Live, desk: Desk, setup: Setup, stay: Stay, why = ''): Promise<void> {
  const was = live.book.stay?.on
  settle($, live, stay)
  if (stay.on === was) return
  const said = stayText(setup, stay, true)
  if (said) $.ui.log(`${why}${said}`)
  refresh($, live, desk)
}

type Asked = { asks: string; words: string; last: string; own: string; from: string | null; least: string | null }
/** Has a prompt sorted. Null where that fails, takes too long or brings no clear answer. */
async function sort($: EngineInterface, setup: Setup, { asks, last, own, from, least }: Asked, signal: AbortSignal): Promise<string | null> {
  const [choices, began] = [choicesOf(setup, least), Date.now()]
  const reply = await $.model.complete({ model: SORTER, system: sortingText(setup, choices, own, from), prompt: toSort(asks, last), maxTokens: WORDS, effort: 'low', timeoutMs: TIMEOUT }, { signal }).catch(() => null)
  const name = reply?.isAnswered ? namedIn(setup, reply.text, own) : null
  const why = !reply ? 'refused' : reply.isAnswered ? 'no clear answer' : reply.reason
  $.ui.log(`Model Router: the prompt was sorted as ${name ?? `none (${why})`} in ${Date.now() - began} ms`, { to: 'debug' })
  return name
}

function isPlanning($: EngineInterface): Promise<boolean> {
  return $.state.get({ plugin: 'engine', key: 'mode' }).then(({ value }) => value === 'plan', () => false)
}

/** The model for a prompt's first request, null where the person stopped the turn meanwhile. */
async function choose($: EngineInterface, setup: Setup, asked: Asked, signal: AbortSignal): Promise<string | null> {
  const { asks, words, own, least } = asked
  const choices = least === own ? [] : choicesOf(setup, least)
  if (!choices.length || !asks) return own
  const name = await isPlanning($) ? judgeOf(choices, own) : await sort($, setup, asked, signal)
  return signal.aborted ? null : goesTo(setup, choices, own, name, words)
}

/** What a request of the main conversation goes out on, null for what Claude Code sends it on. */
async function wayOf($: EngineInterface, live: Live, desk: Desk, { model, index }: TurnStepInput, signal: AbortSignal): Promise<string | null> {
  const { rows, isPicked } = await notePick($, live)
  const { setup } = await look($, live)
  const { reg, input: { sessionModel } } = setup
  const [{ stay }, own, named] = [live.book, reg.family(sessionModel), ownOf(live, model)]
  const theirs = bare(named) === bare(model) ? null : named
  const picked: Stay = { on: reg.family(named) ?? own ?? named, own: named, isPicked: true }
  if (!isRouted(live) && !live.turn.isNamed && sessionModel) {
    // The option is off again. A resumed conversation goes back to the person's own model.
    if (stay && !stay.isPicked && isPicked) settle($, live, picked)
    else if (stay) await leave($, live, desk, setup, wentOn(reg, stay, named))
    return theirs
  }
  // On a model that nothing places, or on one that a skill, a fallback or `opusplan` names, it goes as it came.
  if (!isRouted(live) || !sessionModel || !own || live.turn.isNamed || bare(named) !== bare(sessionModel)) {
    if (stay) settle($, live, wentOn(reg, stay, model))
    return null
  }
  if (stay?.isPicked) return theirs
  if (stay && (bare(stay.own) !== bare(sessionModel) || isPicked)) {
    settle($, live, picked)
    refresh($, live, desk)
    return theirs
  }
  /** The name for a request on family `on`. After a resume, the session's own has to be named too. */
  const goes = (on: string): string | null => (on === reg.family(model) ? null : on === own ? sessionModel : nameOf(setup, on))
  const asks = index === 0 ? live.turn.asks : undefined
  if (asks === undefined) {
    if (!stay) return null
    const choices = choicesOf(setup, stay.on)
    const stays = choices.some(([name]) => name === stay.on) ? stay.on : own
    // Plan mode can begin in mid-turn.
    const on = stays !== own && await isPlanning($) ? judgeOf(choices, own) : stays
    await leave($, live, desk, setup, { on, own: sessionModel })
    return goes(on)
  }
  // One that had answers before anything chose here has its prompt cache on the session's own.
  const answers = rows.filter(({ role }) => role === 'assistant')
  const last = answers.filter(({ text }) => text.trim()).at(-1)?.text ?? ''
  const from = stay?.on ?? (answers.length ? own : null)
  const on = await choose($, setup, { asks, words: `${live.turn.args ?? ''}\n\n${asks}`, last: from ? last : '', own, from, least: stay?.isFree ? null : from }, signal)
  if (on === null) return null
  settle($, live, { on, own: sessionModel })
  if (on !== (from ?? own)) {
    const said = stayText(setup, { on, own: sessionModel }, !!from)
    if (said) $.ui.log(said)
    refresh($, live, desk)
  }
  return goes(on)
}

type Sends = ((e: TurnStepInput) => HookStream<any, TurnStepResult>) & { signal: AbortSignal }

/** A request of the main conversation, on the model its prompt was sorted to. Where it gets no answer there, it goes out on the session's own, and the
 *  conversation stays on that. */
export async function* mainRequest($: EngineInterface, live: Live, desk: Desk, e: TurnStepInput, next: Sends): AsyncGenerator<any, TurnStepResult, unknown> {
  await wake($, live)
  if (!isRouted(live) && !live.book.stay && !live.resumed) return yield* next(e)
  const { turn } = live
  /** After a failure: the session's own model, which Claude Code may not name again, and what the person reads once that answers. */
  const back = async (): Promise<{ own: string; said: string | null; other: string | null }> => {
    const { setup } = await look($, live)
    const own = setup.input.sessionModel ?? e.model
    const [was, on] = [live.book.stay?.on, setup.reg.family(own) ?? own]
    settle($, live, { on, own })
    refresh($, live, desk)
    turn.way = { from: e.model, to: own }
    const failed = was && was !== on ? `${titled(was)} gave no answer.` : null
    const other = setup.reg.family(e.model)
    return { own, said: failed && `${failed} ${stayText(setup, { on, own }, true)}`, other: failed && other && `${failed} This one is from ${titled(other)}, your fallback model.` }
  }
  let { way } = turn
  if (way?.count === e.messageCount) {
    // Claude Code asks again with the same messages: for an older version, where the API knows no such model, or for the person's fallback model (measured on
    // 2.1.358). The session's own comes first, and where that fails too, what Claude Code asks for.
    const failed = way.to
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
      const done = yield* next({ ...e, model: own })
      if (said && done.usage) $.ui.log(said)
      if (done.usage || done.stopReason || next.signal.aborted) return done
    } catch (error) {
      if (next.signal.aborted) throw error
    }
    return yield* asIs(other)
  }
  const { stay } = live.book
  const isLeft = e.index > 0 && !!stay && !stay.isPicked && !turn.isPlanned && isRouted(live) && await isPlanning($)
  if (isLeft) turn.isPlanned = true
  if (way?.from !== e.model || e.index === 0 || isLeft) way = turn.way = { from: e.model, to: await wayOf($, live, desk, e, next.signal).catch(() => null) }
  const { to } = way
  if (to === null || to === e.model) return yield* next(e)
  way.count = e.messageCount
  const done = yield* next({ ...e, model: to })
  way.count = undefined
  if (done.usage || done.stopReason || next.signal.aborted) return done
  const { own, said } = await back()
  if (bare(own) === bare(to)) return done
  const again = yield* next({ ...e, model: own })
  if (said && again.usage) $.ui.log(said)
  return again
}
