// What one conversation has on record, and what Claude reads in it as each thing happens. Nothing here does I/O: each function gives
// the record as it stands after.
import { above, isEffort } from './levels'
import { BRIEF, FIRST_AGENT, firstTop, handOff, namedNote, stagesNote, tableOf } from './notes'
import type { Around } from './notes'
import { NO_RUNS } from './records'
import type { Runs } from './records'
import type { Tally } from './report'
import { askedModel, namedModel } from './request'
import type { Registry } from './registry'
import type { Options, Setup } from './setup'
import { isPlain } from './text'
import { ASK, checked, EARLY, isUnchecked, isUnwarned, NO_WORK, warned } from './work'
import type { Work } from './work'

/** The effort an agent's requests go out at. `agent.spawn` doesn't carry the one a workflow script set, so a stage's is only raised. */
export type Want = { effort: string; raiseOnly: boolean }
/** What the conversation was told: the table it has, by its mark, and whether the other notes were given. */
export type Told = { table?: string; brief?: true; note?: true }
export type Book = {
  switched: 'auto' | 'off' | null // /model-router on or off
  asked: string | null // the strongest model the person's prompts asked for
  told: Told
  lines: readonly string[] // for the main conversation, not given yet
  tally: Tally
  runs: Runs
  wants: Readonly<Record<string, Want>> // by agent
  work: Work
}
export const NO_BOOK: Book = {
  switched: null, asked: null, told: {}, lines: [], tally: { calls: 0, changed: 0, redos: 0 }, runs: NO_RUNS, wants: {}, work: NO_WORK,
}

const LINES = 8 // lines kept for the main conversation
const LINE = 2_000
const WANTS = 200

type Dict = Record<string, unknown>
const isDict = (value: unknown): value is Dict => !!value && typeof value === 'object' && !Array.isArray(value)
const count = (value: unknown): number => (Number.isSafeInteger(value) && (value as number) > 0 ? (value as number) : 0)
const numbers = (value: unknown): Record<string, number> =>
  Object.fromEntries(Object.entries(isDict(value) ? value : {}).filter((entry): entry is [string, number] => Number.isFinite(entry[1])))
const time = (raw: Dict, key: string): object => (Number.isFinite(raw[key]) ? { [key]: raw[key] } : {})
const dicts = (value: unknown): Record<string, any> => Object.fromEntries(Object.entries(isDict(value) ? value : {}).filter(([, one]) => isDict(one)))

export const isWant = (value: unknown): value is Want => isDict(value) && isEffort(value.effort) && typeof value.raiseOnly === 'boolean'

/** The record as it was kept, each part only in the shape it was written in: it lies in the transcript, which anything can edit. */
export function bookIn(raw: unknown): Book {
  if (!isDict(raw)) return NO_BOOK
  const [told, tally, runs, work] = [raw.told, raw.tally, raw.runs, raw.work].map(part => (isDict(part) ? part : {})) as [Dict, Dict, Dict, Dict]
  return {
    switched: raw.switched === 'auto' || raw.switched === 'off' ? raw.switched : null,
    asked: isPlain(raw.asked) ? raw.asked : null,
    told: { ...(typeof told.table === 'string' ? { table: told.table } : {}), ...(told.brief === true ? { brief: true } : {}), ...(told.note === true ? { note: true } : {}) },
    lines: (Array.isArray(raw.lines) ? raw.lines : []).filter((line): line is string => typeof line === 'string' && line.startsWith('Model Router: '))
      .map(line => line.slice(0, LINE)).slice(-LINES),
    tally: { calls: count(tally.calls), changed: count(tally.changed), redos: count(tally.redos) },
    runs: { out: dicts(runs.out), done: dicts(runs.done) },
    wants: Object.fromEntries(Object.entries(isDict(raw.wants) ? raw.wants : {}).filter((entry): entry is [string, Want] => isWant(entry[1]))),
    work: { ...time(work, 'edited'), ...time(work, 'settled'), ...time(work, 'warned'), wrote: numbers(work.wrote) },
  }
}

/** A prompt of the person's enters: the strongest model it asks for holds for the conversation. */
export const asking = (book: Book, reg: Registry, text: string): Book => ({ ...book, asked: reg.strongest([book.asked, askedModel(reg, text)]) })

/** One call the router saw. */
export const counted = (book: Book, changed: boolean, isRedo: boolean): Book =>
  ({ ...book, tally: { calls: book.tally.calls + 1, changed: book.tally.changed + Number(changed), redos: book.tally.redos + Number(isRedo) } })

export const wanting = (book: Book, agentId: string, want: Want): Book =>
  ({ ...book, wants: Object.fromEntries([...Object.entries(book.wants).filter(([id]) => id !== agentId), [agentId, want] as const].slice(-WANTS)) })

/** The effort a request goes out at when its agent's own isn't what it should run at, else null. */
export function heldEffort(want: Want | undefined, current: string | null): string | null {
  if (!want || !current || want.effort === current) return null
  return !want.raiseOnly || above(want.effort, current) ? want.effort : null
}

export const later = (book: Book, line: string | null): Book =>
  (line && !book.lines.includes(line) ? { ...book, lines: [...book.lines, line].slice(-LINES) } : book)

/** The conversation lost its earlier messages, the table and the notes with them. */
export const compacted = (book: Book): Book => ({ ...book, told: book.told.note ? { note: true } : {} })

/** The prompt that carried what `before` still had to say was kept out, so all of that waits again. */
export const unread = (book: Book, before: Book): Book =>
  book.lines.reduce(later, { ...book, told: before.told, lines: before.lines, work: { ...book.work, warned: before.work.warned ?? 0 } })

/** A short mark of a text, which another text doesn't share. */
export function markOf(text: string): string {
  let [a, b] = [0xdeadbeef, 0x41c6ce57]
  for (let at = 0; at < text.length; at++) {
    a = Math.imul(a ^ text.charCodeAt(at), 2654435761)
    b = Math.imul(b ^ text.charCodeAt(at), 1597334677)
  }
  return `${(a >>> 0).toString(36)}${(b >>> 0).toString(36)}`
}

/** Whether the session is told to hand its work to agents: not where one model is forced on all of them, nor in a session that runs as
 *  an agent (`--agent`, or a teammate in a pane of its own), which has that agent's job. */
export const delegates = ({ mode, delegation, force }: Options, runsAsAgent: boolean): boolean => mode === 'auto' && delegation !== 'off' && !force && !runsAsAgent

export type Said = { book: Book; said: string[] }
/** The main conversation as it stands. `around` names the model it asked for as of now. */
export type Scene = { setup: Setup; around: Around; now: number; delegates: boolean }

/** What waits to be said, and with an agent's work back and no agent still out, that nothing has checked it. */
function waiting(book: Book, { setup, now }: Scene, isBack: boolean): Said {
  const { verifyGate } = setup.input.options
  const early = isBack && verifyGate && isUnwarned(book.work) && !Object.keys(book.runs.out).length
  return { book: { ...book, lines: [], work: early ? warned(book.work, now) : book.work }, said: [...book.lines, ...(early ? [EARLY] : [])] }
}

/** The table of models by kind of work, where the conversation doesn't have it as it stands now. */
function owedTable(book: Book, { setup, around }: Scene): Said {
  const table = tableOf(setup, firstTop(setup, around))
  const mark = markOf(table)
  if (book.told.table === mark) return { book, said: [] }
  return { book: { ...book, told: { ...book.told, table: mark } }, said: [book.told.table === undefined ? `${table}\n${stagesNote(setup)}` : table] }
}

export type Prompt = { text: string; isPersons: boolean; isReport: boolean }
/** A prompt enters the main conversation: the person's own, an agent's report (`isReport`), or another's. A session that isn't told to
 *  delegate has the table from its first. */
export function atPrompt(before: Book, scene: Scene, { text, isPersons, isReport }: Prompt, others: readonly string[]): Said {
  const { setup, around, delegates } = scene
  const { reg, input: { options } } = setup
  if (options.mode !== 'auto') return { book: before, said: [] }
  let { book, said } = waiting(isPersons ? asking(before, reg, text) : before, scene, isReport)
  const { asked } = book
  const named = isPersons ? namedModel(reg, text) : null
  const note = named && namedNote(setup, { ...around, asked }, named, others)
  if (note) said = [...said, note]
  if (delegates) return { book, said }
  const table = owedTable(book, { ...scene, around: { ...around, asked } })
  said = [...said, ...table.said]
  if (!book.told.brief) said = [...said, BRIEF]
  return { book: { ...table.book, told: { ...table.book.told, brief: true } }, said }
}

/** An Agent or a Workflow call of the main conversation answered. `isBack`: the agent's work came back with it. */
export function atResult(before: Book, scene: Scene, { agent, isBack }: { agent: string | null; isBack: boolean }): Said {
  if (scene.setup.input.options.mode !== 'auto') return { book: before, said: [] }
  let { book, said } = waiting(before, scene, isBack)
  // A page read or a fork is no hand-off, so it brings neither the table nor the rule about briefs.
  if (agent === 'web-fetch' || agent === 'fork') return { book, said }
  if (agent && !book.told.brief) {
    said = [...said, FIRST_AGENT]
    book = { ...book, told: { ...book.told, brief: true } }
  }
  const table = owedTable(book, scene)
  return { book: table.book, said: [...said, ...table.said] }
}

/** The note that hands the session's work to agents, or null where it had its one and no refusal follows. */
export function atHandOff(book: Book, { setup, around }: Scene, acted: boolean): Said {
  if (book.told.note && setup.input.options.delegation !== 'strict') return { book, said: [] }
  const held = firstTop(setup, around)
  const mark = markOf(tableOf(setup, held))
  return { book: { ...book, told: { table: mark, brief: true, note: true } }, said: [handOff(setup, held, acted, book.told.table !== mark)] }
}

/** The turn is about to end, where a word to Claude starts more work, so only the ask for a check goes. `isPaused`: a background agent
 *  still runs, or a Stop hook has had its say already. */
export function atStop(book: Book, { mode, verifyGate }: Pick<Options, 'mode' | 'verifyGate'>, isPaused: boolean, now: number): Said {
  if (mode !== 'auto' || !verifyGate || isPaused || !isUnchecked(book.work)) return { book, said: [] }
  return { book: { ...book, lines: [], work: checked(book.work, now) }, said: [...book.lines, ASK] }
}
