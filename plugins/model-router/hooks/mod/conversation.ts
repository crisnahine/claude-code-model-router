// The model of the main conversation, where the option session_routing is on. It is chosen as the first request of a turn is about to go out, since only
// then is it known what Claude Code sends that one on. Where something here fails, the request goes out as it came.
import type { EngineInterface, HookStream, SkillPromptInput, TurnStepInput, TurnStepResult } from 'claude-code'
import { startedAs } from '../core/book'
import { choicesOf, goesTo, hasPick, judgeOf, namedIn, namesModel, nameOf, sortingText, stayText, toSort, wentOn } from '../core/conversation'
import type { Stay } from '../core/conversation'
import { bare } from '../core/ids'
import type { Setup } from '../core/setup'
import type { Desk } from './board'
import { edit, isRouted, look, ownOf, remember, wake } from './live'
import type { Live } from './live'
import { refresh } from './status'

const [TIMEOUT, WORDS] = [4_000, 20] // ms and tokens for an answer of one word
const OTHERS = 50 // prompts nobody typed that may still wait for their turn
const PLUGINS = /^The \S+ plugin sent a message:\n/ // Claude Code opens the turn of a plugin's prompt so, and no hook hears of that prompt (measured on 2.1.358)

/** A prompt that nobody typed enters, such as an agent's report. Its turn goes on with the work at hand. */
export function noteOther(live: Live, text: string): void {
  remember(live.others, text, true, OTHERS)
}

/** Claude Code loads a skill, whose text tells what the turn that it may start asks for. One with `context: fork` does its work in an agent. */
export function noteSkill(live: Live, { text, frontmatter: { model, context }, frontmatterProblem }: SkillPromptInput): void {
  const [texts, isNamed] = [live.skills?.text ?? '', live.skills?.isNamed ?? false]
  live.skills = { text: `${texts}${texts && '\n\n'}${text}`, isNamed: isNamed || (context !== 'fork' && namesModel(model, !!frontmatterProblem)) }
}

/** What the main conversation's turn that begins asks for, and whether a skill names its model. Nothing is asked where nobody typed its text. */
export function askedBy(live: Live, text: string): Pick<Live['turn'], 'asks' | 'isNamed'> {
  const { skills } = live
  live.skills = undefined
  // The turn's own text has the skill's name and the words typed after it.
  if (/^\s*<command-message>/.test(text)) return { asks: skills ? `${text}\n\n${skills.text}` : '', isNamed: !!skills?.isNamed }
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
  if (!stay || stay.isPicked || live.resumed || !isRouted(live)) return
  const { reg, input: { sessionModel: on } } = (await look($, live)).setup
  if (!on || reg.family(on) !== stay.on || bare(on) === bare(stay.own)) return
  const { CLAUDE_PID: own = '' } = await $.process.hookEnv()
  const started = await startedAs(own, argv => $.process.run(argv).then(({ stdout }) => stdout, () => ''))
  if (/\n\s*\S/.test(started) && !/ --model[= ]/.test(started)) live.resumed = { on }
}

/** Puts on record where the conversation is. */
function settle($: EngineInterface, live: Live, stay: Stay): void {
  if (JSON.stringify(stay) !== JSON.stringify(live.book.stay)) void edit($, live, book => ({ ...book, stay }))
}

type Asked = { asks: string; last: string; own: string; from: string | null; least: string | null }
/** Has the small model sort a prompt. Null where that fails, takes too long or brings no clear answer. */
async function sort($: EngineInterface, setup: Setup, { asks, last, own, from, least }: Asked, signal: AbortSignal): Promise<string | null> {
  const [choices, began] = [choicesOf(setup, least), Date.now()]
  const reply = await $.model.complete({ model: 'haiku', system: sortingText(choices, own, from), prompt: toSort(asks, last), maxTokens: WORDS, effort: 'low', timeoutMs: TIMEOUT }, { signal }).catch(() => null)
  const name = reply?.isAnswered ? namedIn(setup, reply.text, own) : null
  const why = !reply ? 'refused' : reply.isAnswered ? 'no clear answer' : reply.reason
  $.ui.log(`Model Router: the prompt was sorted as ${name ?? `none (${why})`} in ${Date.now() - began} ms`, { to: 'debug' })
  return name
}

/** The model for a prompt's first request, null where the person stopped the turn meanwhile. */
async function choose($: EngineInterface, setup: Setup, asked: Asked, signal: AbortSignal): Promise<string | null> {
  const { asks, own, least } = asked
  const choices = least === own ? [] : choicesOf(setup, least)
  if (!choices.length || !asks) return own
  const mode = await $.state.get({ plugin: 'engine', key: 'mode' }).then(({ value }) => value, () => undefined)
  const name = mode === 'plan' ? judgeOf(choices, own) : await sort($, setup, asked, signal)
  return signal.aborted ? null : goesTo(setup, choices, own, name, asks)
}

/** What a request of the main conversation goes out on, null for what Claude Code sends it on. */
async function wayOf($: EngineInterface, live: Live, desk: Desk, { model, index }: TurnStepInput, signal: AbortSignal): Promise<string | null> {
  const { setup } = await look($, live)
  const { reg, input: { sessionModel } } = setup
  const [{ stay }, own] = [live.book, reg.family(sessionModel)]
  // With the option or routing off again, on a model that nothing places, or on one that a skill, a fallback or `opusplan` names, it goes as it came.
  if (!isRouted(live) || !sessionModel || !own || live.turn.isNamed || bare(ownOf(live, model)) !== bare(sessionModel)) {
    if (stay) settle($, live, wentOn(reg, stay, model))
    return null
  }
  if (stay?.isPicked) return null
  const rows = await $.session.messages()
  if (stay && (bare(stay.own) !== bare(sessionModel) || hasPick(rows))) {
    live.resumed = undefined
    settle($, live, { on: reg.family(model) ?? own, own: model, isPicked: true })
    refresh($, live, desk)
    return null
  }
  /** The name for a request on family `on`. After a resume, the session's own has to be named too. */
  const goes = (on: string): string | null => (on === reg.family(model) ? null : on === own ? sessionModel : nameOf(setup, on))
  const asks = index === 0 ? live.turn.asks : undefined
  if (asks === undefined) {
    if (!stay) return null
    const on = choicesOf(setup, stay.on).some(([name]) => name === stay.on) ? stay.on : own
    settle($, live, { on, own: sessionModel })
    return goes(on)
  }
  // One that had answers before anything chose here has its prompt cache on the session's own.
  const answers = rows.filter(({ role }) => role === 'assistant')
  const last = answers.filter(({ text }) => text.trim()).at(-1)?.text ?? ''
  const from = stay?.on ?? (answers.length ? own : null)
  const on = await choose($, setup, { asks, last: from ? last : '', own, from, least: stay?.isFree ? null : from }, signal)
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
  if (!isRouted(live) && !live.book.stay) return yield* next(e)
  const { turn } = live
  /** After a failure: the session's own model, which Claude Code may not name again. */
  const back = async (): Promise<string> => {
    const { reg, input: { sessionModel } } = (await look($, live)).setup
    const own = sessionModel ?? e.model
    settle($, live, { on: reg.family(own) ?? own, own })
    turn.way = { from: e.model, to: own }
    refresh($, live, desk)
    return own
  }
  let { way } = turn
  // Claude Code asks again with the same messages, and for an older version, where the API knows no such model (measured on 2.1.358).
  if (way?.count === e.messageCount) way = { from: e.model, to: await back() }
  else if (way?.from !== e.model || e.index === 0) way = turn.way = { from: e.model, to: await wayOf($, live, desk, e, next.signal).catch(() => null) }
  const { to } = way
  if (to === null || to === e.model) return yield* next(e)
  way.count = e.messageCount
  const done = yield* next({ ...e, model: to })
  way.count = undefined
  if (done.usage || done.stopReason || next.signal.aborted) return done
  const own = await back()
  return bare(own) === bare(to) ? done : yield* next({ ...e, model: own })
}
