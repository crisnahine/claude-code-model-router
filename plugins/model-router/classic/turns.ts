// The main conversation's prompts, the commands typed in it, and the end of its turns.
import { asking, atRule, atStop, limitsIn, owed, ruled, startedAs, unbriefed } from '../hooks/core/book'
import type { Book, Said } from '../hooks/core/book'
import { guideNote, guideOf, ruleOf } from '../hooks/core/guide'
import { notices } from '../hooks/core/notes'
import { isHandBack, without } from '../hooks/core/records'
import { policyText } from '../hooks/core/report'
import type { Setup } from '../hooks/core/setup'
import { isDict } from '../hooks/core/text'
import { atEnd, checked, isUnchecked } from '../hooks/core/work'
import { afterReport, neverStarted } from './calls'
import { logOf, toldIn } from './log'
import type { Told } from './log'
import { printed } from './machine'
import { endsUntold, ownChecks } from './runs'
import { aroundOf, look, ownAfter, seen, under } from './scene'
import type { Answer, Hook, Look } from './scene'
import { startsSkill } from './skills'
import { OPUSPLAN } from './store'
import type { Session } from './store'

const WEEK = 7 * 86_400_000
const ROUTE = 'model-router:route'
/** The agents the policy names, beside those the person's rules do. */
const AGENTS = ['general-purpose', 'Explore', ...['scout', 'implementer', 'verifier', 'architect', 'reviewer'].map(name => `model-router:${name}`)]
const MODLESS = "Model Router runs from settings hooks here, since its mod isn't loaded: your organization may allow only its own mods, or your settings may give `verify_gate` a value other than true or false, such as one in quotes. Each agent's model and effort, your limits and the check "
  + 'before finishing work as usual. An agent that runs outside your limits is stopped before its next tool call, after one request there. Only the mod holds every request. The pane, `/model-router`, the session check, `session_routing`, the note about agents, and your rules for workflow agents need it too.'
const UNKEPT = "Model Router can't write to its data folder, so it keeps no record of this session: a redo starts as any other agent, and nothing asks for a check before finishing."

// Text Claude Code writes itself or delivers for another session comes as a prompt too.
const DELIVERED = /^\s*Another Claude session sent a message:\s*<(?:teammate|cross-session)-message/
const MACHINE = /^\s*<(?:task-notification|command-[\w-]+|bash-[\w-]+|local-command-[\w-]+|system-reminder|agent-message)(?![\w-])/
const REPORT = /^\s*<task-notification(?![\w-])/
/** What starts Claude Code where no person sees it answer: `claude -p`, the Agent SDK and the GitHub action. */
const ALONE = /^(?:sdk-|claude-code-github-action$)/
const isPersons = (source: unknown, text: string): boolean =>
  (source === undefined || source === 'user' || source === 'sdk') && !DELIVERED.test(text) && !MACHINE.test(text)

// How each note begins that gives a rule or takes it back (`guideNote`).
const RULE = /^Model Router: (?:(?:how to choose|from now on, choose) the `model`|what stands under "Which model")/m
/** The rule that stands in the conversation, as `Book.rule` has it; undefined where none was given or what gave it was taken out. One for
 *  other limits needs no name of its own. */
function standing({ notes, from }: Told, { isOpen, book, stood }: Session, setup: Setup): string | null | undefined {
  if (from === null) return isOpen ? book.rule : undefined // the record says at least what was given
  if (from !== 'note') return from === 'known' ? stood?.rule : undefined
  const gave = [setup, ...[null, ...setup.inside()].map(model => under(setup, model))].find(one => notes.at(-1)!.includes(guideOf(one) ?? '\0'))
  return gave ? ruleOf(gave) : /^Model Router: what stands/m.test(notes.at(-1)!) ? null : 'other'
}
/** Whether a rule for another model will do. Any does until something names the session's own, as in a conversation just forked. One given
 *  before that does after, where it has each line of today's: what it says of a model no cheaper than yours is void by its own words. */
function serves(rule: string | null, setup: Setup): boolean {
  if (rule === null) return false
  if (!setup.input.sessionModel) return setup.inside().some(model => rule === ruleOf(under(setup, model)))
  const [early, now] = [under(setup, null), guideOf(setup)]
  return !!now && rule === ruleOf(early) && now.split('\n').every(line => !line.startsWith('- ') || guideOf(early)!.includes(line))
}

/** Changes the session's record by `change`, which gives Claude something to read. */
async function tell(hook: Hook, change: (was: Session) => Said & Partial<Session>): Promise<string[]> {
  let said: string[] = []
  await hook.store.edit(was => {
    const { said: now, ...next } = change(was)
    said = now
    return { ...seen(hook, was), isOpen: true, ...next }
  })
  return said
}

/** What the person is told at a session's first prompt. That the mod isn't running they hear once a week. */
async function greeting({ store, now }: Hook, { setup, world }: Look): Promise<string[]> {
  const lines = notices(setup, world.theirs, { steps: false, hooks: false, advisor: null })
  await store.editShared(was => {
    if (Math.abs(now - was.told) < WEEK) return was
    lines.push(MODLESS)
    return { ...was, told: now }
  })
  return lines.map(line => (line.startsWith('Model Router') ? line : `Model Router: ${line}`))
}

/** The record with what the conversation itself checked counted, so nothing is asked for that was done. */
async function withOwnChecks(hook: Hook, { book }: Session): Promise<readonly number[]> {
  return isUnchecked(book.work) ? ownChecks(hook, book) : []
}
const counting = (was: Session, checks: readonly number[]): Session['book'] => ({ ...was.book, work: checks.reduce((work, startedAt) => checked(work, startedAt), was.book.work) })

/** A prompt enters the main conversation. */
export async function onPrompt(hook: Hook): Promise<Answer> {
  const { input: { prompt, source, transcript_path }, store } = hook
  const text = typeof prompt === 'string' ? prompt : ''
  const found = await look(hook)
  const { setup, session, session: { isOpen }, world: { options: { mode, verifyGate } } } = found
  // The record can't tell what became of a prompt after its hook: a rewind, an Esc or another hook may have kept it out.
  const told = await toldIn(transcript_path, session.stood?.at ?? null, note => RULE.test(note))
  const rule = standing(told, session, setup)
  const lost = told.from ? session.brought.filter(line => !told.notes.some(note => note.includes(line))) : []
  const stood = told.last ? { at: told.last, ...(rule === undefined ? {} : { rule }) } : null
  const isServed = rule !== undefined && serves(rule, setup)
  const guide = (book: Book): Said => (rule === undefined ? { book: ruled(book, setup), said: [guideNote(setup) ?? []].flat() }
    : isServed ? { book: { ...book, rule }, said: [] } : atRule({ ...book, rule }, setup))
  // Claude may have read a rule before the routing was switched off.
  if (mode !== 'auto') return isOpen || rule !== undefined ? { said: await tell(hook, ({ book }) => ({ ...guide(book), stood, brought: lost })) } : null
  const greeted = isOpen ? [] : await greeting(hook, found)
  const isReport = REPORT.test(text) || isHandBack(text)
  const offers = isReport ? await afterReport(hook, found, text) : []
  const after = isReport ? await store.load() : session // the report can put a run on record
  const [checks, refused] = isReport ? await Promise.all([withOwnChecks(hook, after), verifyGate ? neverStarted(hook, after) : []]) : [[], []]
  const said = await tell(hook, was => {
    // Not as the session starts, when nothing tells yet whether the mod runs, which writes the rule elsewhere.
    const book = counting(was, checks)
    const read = guide({ ...book, runs: without(book.runs, refused) })
    const due = owed(isPersons(source, text) ? asking(read.book, setup.reg, text) : read.book, verifyGate, isReport, hook.now)
    const brought = [...new Set([...offers, ...lost, ...due.said])]
    return { book: due.book, said: [...read.said, ...brought], stood, brought }
  })
  // Where the data folder takes no file, each prompt looks like the first one but for the transcript.
  const shown = !isOpen && (store.isKept || !told.last) ? [...greeted, ...(store.isKept ? [] : [UNKEPT])] : []
  return { said, ...(shown.length ? { shown: shown.join('\n') } : {}) }
}

/** The model a session starts on or was switched to. A typed command tells none, and it may start an agent on it. */
export async function onModel(hook: Hook): Promise<Answer> {
  const { to_model: to } = hook.input
  if (typeof to === 'string' && to) await hook.store.edit(was => ({ ...was, model: to, other: null, isResumed: false }))
  return null
}

/** A session starts. This hook runs before the mod says that it is here, so only it can clear up beside the mod. */
export async function onOpen(hook: Hook): Promise<Answer> {
  const { store, host: { env: { CLAUDE_PID: process = null } }, input: { source }, model, effort } = hook
  await store.sweep(hook.now)
  // /clear and /branch start another conversation in the same Claude Code, while --fork-session names no model. After /clear nothing names
  // the model either, which is still the last one's, and a branch goes on with all that is on record.
  const isBranch = source === 'fork' && !!model
  const last = process && (source === 'clear' || isBranch) ? await store.before(process) : null
  await store.edit(was => {
    const from = isBranch && last ? last : was
    return { ...from, process, model: model ?? last?.model ?? from.model, other: model ? OPUSPLAN : last?.other ?? null, effort: effort ?? last?.effort ?? from.effort,
      // Started with --resume or --continue, a session may run on another model than before, and this hook isn't told which.
      isResumed: source === 'resume' && !model }
  })
  return null
}

/** The person typed a skill or a command, which no tool call carries. */
export async function onCommand(hook: Hook): Promise<Answer> {
  const name = String(hook.input.command_name ?? '')
  const refused = await startsSkill(hook, name)
  if (refused) return { deny: refused }
  if (name !== ROUTE) return null
  const found = await look(hook)
  const about = aroundOf(hook, found)
  const calls = await Promise.all([...new Set([...AGENTS, ...found.setup.reg.data.rules.keys()])].map(async agent => ({ ...about, agent,
    toolInput: { subagent_type: agent, prompt: '', description: '' }, definition: await found.define(agent), kind: 'subagent' as const, last: null })))
  return { said: [`Model Router's policy here:\n\n${policyText(found.setup, about, calls)}`] }
}

export async function onSkill(hook: Hook): Promise<Answer> {
  const { tool_input: toolInput } = hook.input
  const refused = isDict(toolInput) && typeof toolInput.skill === 'string' ? await startsSkill(hook, toolInput.skill.replace(/^\//, '')) : null
  return refused ? { deny: refused } : null
}

/** The conversation lost its earlier messages, and the rule for choosing a model with them. */
export async function onCompact(hook: Hook): Promise<Answer> {
  if (hook.agentId) return null // an agent's own conversation
  const { setup } = await look(hook)
  await hook.store.edit(was => ({ ...seen(hook, was), isOpen: true, book: ruled(unbriefed(was.book), setup), stood: null, brought: [] }))
  const guide = guideNote(setup)
  return guide ? { said: [guide] } : null
}

/** Whether the run ends at a number of turns or dollars. How much of that is used nothing tells here, so an ask could always cost it its answer. */
async function isLimited({ host: { env: { CLAUDE_PID = '' } }, input: { transcript_path } }: Hook): Promise<boolean> {
  const run = async ([command, ...args]: string[]): Promise<string> => await printed(command!, args) ?? ''
  const [started, { prompts }] = await Promise.all([startedAs(CLAUDE_PID, run), logOf(transcript_path)])
  const { turns, usd } = limitsIn(started, prompts)
  return Math.min(turns, usd) < Infinity
}

/** Claude is about to finish: what its agents changed gets a check first. */
export async function onStop(hook: Hook): Promise<Answer> {
  const { host: { env: { CLAUDE_CODE_ENTRYPOINT: from = '' } }, input: { background_tasks }, agentId } = hook
  if (agentId) return null
  const found = await look(hook)
  const tasks = (Array.isArray(background_tasks) ? background_tasks : []).filter(isDict)
  // A teammate stays on this list while it waits for work, under an id of the list's own.
  const mates = tasks.some(({ type }) => type === 'teammate') ? Object.entries(found.session.mates) : []
  const isAlone = ALONE.test(from)
  // While an agent works, one it waits for isn't on that list (measured on 2.1.358), so no other can be told to be over.
  const isBusy = mates.some(([, { isWorking }]) => isWorking) || tasks.some(({ type }) => !['shell', 'monitor', 'teammate'].includes(String(type)))
  const working = new Set([...tasks.map(({ id }) => id), ...mates.map(([id]) => id)])
  const isOver = (id: string): boolean => !isBusy && !working.has(id)
  // Nothing else tells of an agent that was cut off, by Esc or with the one that started it, or that ended with its process.
  const left = Object.keys(found.session.book.runs.out).filter(isOver)
  await Promise.all(left.map(id => endsUntold(hook, { ...(Object.hasOwn(found.session.sent, id) ? { call: id } : { agentId: id }), isBack: false, calls: 0 })))
  const session = left.length ? await hook.store.load() : found.session
  const isPaused = isBusy || (isAlone && isUnchecked(session.book.work) && await isLimited(hook))
  const checks = isPaused ? [] : await withOwnChecks(hook, session)
  const own = await ownAfter(hook, session)
  const said = await tell(hook, was => {
    const book = counting(was, checks)
    // Nor of a call that was refused.
    const runs = without(book.runs, Object.keys(book.runs.out).filter(isOver))
    return { ...atStop({ ...book, runs }, found.world.options, isPaused, hook.now), ...own }
  })
  // An ask that isn't on record would come again at every end of the turn.
  return hook.store.isKept ? { said: atEnd(said, !isAlone) } : null
}
