// What one conversation has on record, and what Claude reads in it as each thing happens: a function that changes the record gives it as it stands
// after. Also how Claude Code was started, read from its command line. Nothing here does I/O.
import { choiceIn, stayIn } from './conversation'
import type { Choice, Stay } from './conversation'
import { guideNote, ruleOf } from './guide'
import { above, highest, isEffort } from './levels'
import { BRIEFS, handOff } from './notes'
import { NO_RUNS } from './records'
import type { Runs } from './records'
import type { Tally } from './report'
import { modelsIn } from './request'
import type { Registry } from './registry'
import type { Options, Setup } from './setup'
import { dicts, isDict, isPlain } from './text'
import type { Dict } from './text'
import { ASK, byClock, checked, EARLY, isUnchecked, isUnwarned, NO_WORK, warned } from './work'
import type { Work } from './work'

/** The effort an agent's requests go out at. `effort` is what the router set for it. One that is only a least (`raiseOnly`) leaves more as it is: a
 *  rule's level, and a workflow stage's, since `agent.spawn` doesn't carry the one its script set. `most` stands where it is certain that nobody
 *  chose the agent's effort: no request takes over more, and what the agent starts has nobody's either. But somebody chose that of the run under
 *  way where `isChosen`, as by a skill. */
export type Want = { effort?: string; raiseOnly?: boolean; most?: string; isChosen?: true }
export type Book = {
  switched: 'auto' | 'off' | null // /model-router on or off
  asked: readonly string[] // the models the person's own words asked for
  rule?: string | null // the rule for choosing a model that Claude read last (`ruleOf`), null for none; not there before it could read one
  stay?: Stay // the model this conversation runs on, not there while nothing chose one
  choice?: Choice // who chooses it, not there while nobody said
  isCompacted?: true // the conversation was compacted while nothing had chosen a model for it, and no request of it was answered since
  isNoted: boolean // the note about handing work to agents was given
  isBriefed?: true // Claude was told what a brief needs
  lines: readonly string[] // for the main conversation, not given yet
  tally: Tally
  runs: Runs
  wants: Readonly<Record<string, Want>> // by agent
  work: Work
}
export const NO_BOOK: Book = {
  switched: null, asked: [], isNoted: false, lines: [], tally: { calls: 0, changed: 0, redos: 0 }, runs: NO_RUNS, wants: {}, work: NO_WORK,
}

const LINES = 8 // lines kept for the main conversation
const LINE = 2_000
const WANTS = 200 // of agents that ended, one of which can be woken, at about 35 characters each in every copy of the record
const ASKED = 8

const count = (value: unknown): number => (Number.isSafeInteger(value) && (value as number) > 0 ? (value as number) : 0)
const numbers = (value: unknown): Record<string, number> =>
  Object.fromEntries(Object.entries(isDict(value) ? value : {}).filter((entry): entry is [string, number] => Number.isFinite(entry[1])))
const time = (raw: Dict, key: string): object => (Number.isFinite(raw[key]) ? { [key]: raw[key] } : {})

const isWant = (value: unknown): value is Want => isDict(value) && !!(value.effort || value.most)
  && [value.effort, value.most].every(effort => effort === undefined || isEffort(effort)) && ['boolean', 'undefined'].includes(typeof value.raiseOnly)

/** The record as it was kept, each part only in the shape it was written in: it lies in the transcript, which anything can edit. */
export function bookIn(raw: unknown): Book {
  if (!isDict(raw)) return NO_BOOK
  const [tally, runs, work] = [raw.tally, raw.runs, raw.work].map(part => (isDict(part) ? part : {})) as [Dict, Dict, Dict]
  return {
    switched: raw.switched === 'auto' || raw.switched === 'off' ? raw.switched : null,
    asked: (Array.isArray(raw.asked) ? raw.asked : []).filter(isPlain).slice(0, ASKED),
    ...(raw.rule === null || (typeof raw.rule === 'string' && /^\w{1,8}$/.test(raw.rule)) ? { rule: raw.rule } : {}),
    ...stayIn(raw.stay), ...choiceIn(raw.choice), ...(raw.isCompacted === true ? { isCompacted: true } : {}),
    isNoted: raw.isNoted === true, ...(raw.isBriefed === true ? { isBriefed: true } : {}),
    lines: (Array.isArray(raw.lines) ? raw.lines : []).filter((line): line is string => typeof line === 'string' && line.startsWith('Model Router: '))
      .map(line => line.slice(0, LINE)).slice(-LINES),
    tally: { calls: count(tally.calls), changed: count(tally.changed), redos: count(tally.redos) },
    runs: { out: dicts(runs.out), done: dicts(runs.done) },
    wants: Object.fromEntries(Object.entries(isDict(raw.wants) ? raw.wants : {}).filter((entry): entry is [string, Want] => isWant(entry[1]))),
    work: { ...time(work, 'edited'), ...time(work, 'settled'), ...time(work, 'warned'), ...(isDict(work.apart) ? { apart: numbers(work.apart) } : {}), wrote: numbers(work.wrote) },
  }
}

/** A prompt of the person's enters: the models it asks for hold for the conversation. */
export const asking = (book: Book, reg: Registry, text: string): Book => ({ ...book, asked: [...new Set([...book.asked, ...modelsIn(reg, text)])] })

/** One call the router saw. */
export const counted = (book: Book, changed: boolean, isRedo: boolean): Book =>
  ({ ...book, tally: { calls: book.tally.calls + 1, changed: book.tally.changed + Number(changed), redos: book.tally.redos + Number(isRedo) } })

/** Past `WANTS` the oldest goes, but never one whose agent is still out. */
export function wanting(book: Book, agentId: string, want: Want): Book {
  const wants = [...Object.entries(book.wants).filter(([id]) => id !== agentId), [agentId, want] as const]
  const back = wants.slice(0, -1).filter(([id]) => !Object.hasOwn(book.runs.out, id)).slice(0, Math.max(0, wants.length - WANTS))
  return { ...book, wants: Object.fromEntries(wants.filter(entry => !back.includes(entry))) }
}

/** The agent's effort is somebody's from here on, such as a skill's that it ran, so nothing holds it any more. */
export function chosenFor(book: Book, agentId: string): Book {
  const { [agentId]: { most, ...want } = {}, ...wants } = book.wants
  return most ? { ...book, wants: want.effort ? { ...wants, [agentId]: want } : wants } : book
}

/** A skill chose the effort of the agent's run that begins or is under way, so nothing holds that one. The next is held again. */
export function runChosen(book: Book, agentId: string, isChosen: boolean): Book {
  const { isChosen: was, ...want } = book.wants[agentId] ?? {}
  return want.most && !!was !== isChosen ? { ...book, wants: { ...book.wants, [agentId]: { ...want, ...(isChosen ? { isChosen } : {}) } } } : book
}

/** The effort a request goes out at when its agent's own isn't what it should run at, else null. */
export function heldEffort({ effort, raiseOnly, most, isChosen }: Want = {}, current: string | null): string | null {
  if (!current) return null
  const own = effort && (!raiseOnly || above(effort, current)) ? effort : current
  const top = most && !isChosen && highest([most, effort ?? most]) // what the router set may be more than an agent takes over
  const held = top && above(own, top) ? top : own
  return held === current ? null : held
}

export const later = (book: Book, line: string | null): Book =>
  (line && !book.lines.includes(line) ? { ...book, lines: [...book.lines, line].slice(-LINES) } : book)

/** The prompt that carried what `before` still had to say was kept out, so all of that waits again. */
export const unread = ({ rule: _, ...book }: Book, before: Book): Book =>
  book.lines.reduce(later, { ...book, ...(before.rule === undefined ? {} : { rule: before.rule }), lines: before.lines, work: { ...book.work, warned: before.work.warned ?? 0 } })

/** Whether the session gets the note about handing work to agents: not where one model is forced on all of them, nor in a session that
 *  runs as an agent (`--agent`, or a teammate in a pane of its own), which has that agent's job. */
export const delegates = ({ mode, delegation, force }: Options, runsAsAgent: boolean): boolean => mode === 'auto' && delegation === 'on' && !force && !runsAsAgent

export type Said = { book: Book; said: string[] }

/** What a compaction took out of the conversation is told again when its time comes. */
export const unbriefed = ({ isBriefed: _, ...book }: Book): Book => book
/** The conversation was compacted, so its next prompt may choose its model anew. */
export const freed = (book: Book): Book => (book.stay ? { ...book, stay: { ...book.stay, isFree: true } } : { ...book, isCompacted: true })

/** Claude has read the rule for choosing a model as it stands now. */
export const ruled = (book: Book, setup: Setup): Book => ({ ...book, rule: ruleOf(setup) })
/** The rule as a prompt enters, where another one holds than the one Claude read last: the session's model, a limit or a switch changed. */
export function atRule(book: Book, setup: Setup): Said {
  const isSame = book.rule === undefined || book.rule === ruleOf(setup)
  return { book: isSame ? book : ruled(book, setup), said: isSame ? [] : [guideNote(setup, true)!] }
}

/** What waits to be said, as a prompt enters the main conversation or an agent's call answers. `isBack`: an agent's work came back with it,
 *  and with none still out, Claude hears that nothing has checked it. */
export function owed(book: Book, verifyGate: boolean, isBack: boolean, now: number): Said {
  const work = byClock(book.work, now)
  const early = isBack && verifyGate && isUnwarned(work) && !Object.keys(book.runs.out).length
  return { book: { ...book, lines: [], work: early ? warned(work, now) : work }, said: [...book.lines, ...(early ? [EARLY] : [])] }
}

/** The note about handing work to agents, once in a conversation. It says what a brief needs too, where Claude hasn't read that yet. */
export const atHandOff = (book: Book, acted: boolean): Said =>
  (book.isNoted ? { book, said: [] } : { book: { ...book, isNoted: true, isBriefed: true }, said: [handOff(acted, book.isBriefed)] })

/** What a brief needs, once in a conversation: with the answer to its first call that starts agents, behind what else is due then. */
export const atBrief = ({ book, said }: Said): Said => (book.isBriefed ? { book, said } : { book: { ...book, isBriefed: true }, said: [...said, BRIEFS] })

/** The command that prints how the Claude Code with this process ID was started, and the turns its environment allows as a flag would. A project can
 *  set that variable, so only the digits it begins with are printed, and no flag it adds. Git Bash numbers processes its own way, so on Windows
 *  `/proc` can hold another one under this ID. */
export const howStarted = (pid: string): string[] => ['sh', '-c', `echo "--max-turns=\${CLAUDE_CODE_MAX_TURNS%%[!0-9]*}"
{ [ "$OS" = Windows_NT ] && powershell.exe -NoProfile -Command "(Get-CimInstance Win32_Process -Filter ProcessId=$1).CommandLine" 2>/dev/null; } ||
  tr '\\0' ' ' 2>/dev/null <"/proc/$1/cmdline" || ps -ww -o args= -p "$1" 2>/dev/null`, 'sh', pid]
/** What that command prints by `run`, '' where it fails. A busy Windows can take longer over it than it may, so it gets a second try. */
export async function startedAs(pid: string, run: (argv: string[]) => Promise<string>): Promise<string> {
  const told = await run(howStarted(pid))
  return !pid || told.trimEnd().includes('\n') ? told : run(howStarted(pid))
}
const PRINTED = /[^ !#-[\]-~]+/ // what a system may print another way than it was typed: line ends, quotes, backslashes and all beyond ASCII
/** The line without what looks like such a `flag` in the prompt that it can hold, one of `prompts`. */
function flagsIn(started: string, prompts: readonly string[], flag: RegExp): string {
  const typed = [...new Set(prompts)].map(text => text.split(PRINTED)).filter(pieces => pieces.every(piece => started.includes(piece))).flat()
  return typed.filter(piece => flag.test(piece)).reduce((line, piece) => line.replace(piece, ''), started)
}
/** What --model names for this session, null where it isn't there. */
export const modelIn = (started: string, prompts: readonly string[] = []): string | null => / --model[= ]\s*"?([^\s"]+)/.exec(flagsIn(started, prompts, /--model\b/))?.[1] ?? null
/** What --effort names for it, null where it isn't there. */
export const effortIn = (started: string, prompts: readonly string[] = []): string | null => / --effort[= ]\s*"?([^\s"]+)/.exec(flagsIn(started, prompts, /--effort\b/))?.[1] ?? null
/** The most turns and dollars such a run may take, Infinity for no limit. One that reaches its limit ends with an error in place of the
 *  answer it had, and an ask takes it closer. */
export function limitsIn(started: string, prompts: readonly string[]): { turns: number; usd: number } {
  const flags = flagsIn(started, prompts, /--max-[\w-]{1,40}[= ][\d.]/)
  const most = (flag: string): number => Math.min(...[...flags.matchAll(new RegExp(`--max-${flag}[= ]([\\d.]+)`, 'g'))].map(([, limit]) => Number(limit)))
  return { turns: most('turns'), usd: most('budget-usd') }
}

/** The turn is about to end, where a word to Claude starts more work, so only the ask for a check goes. `isPaused`: a background agent
 *  still runs. */
export function atStop(book: Book, { mode, verifyGate }: Pick<Options, 'mode' | 'verifyGate'>, isPaused: boolean, now: number): Said {
  if (mode !== 'auto' || !verifyGate || isPaused || !isUnchecked(book.work)) return { book, said: [] }
  return { book: { ...book, lines: [], work: checked(byClock(book.work, now), now) }, said: [...book.lines, ASK] }
}
