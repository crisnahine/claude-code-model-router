// What a transcript shows that no hook is told: the models a run went through, and the tools it used, each with its time.
import { open as openFile } from 'node:fs/promises'
import { setTimeout as sleep } from 'node:timers/promises'
import { hasUltrathink } from '../hooks/core/request'
import { isDict } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'

export const TAIL = 4 * 1024 * 1024
const WHOLE = 48 * 1024 * 1024
const NEAR = 1024 * 1024 // holds most turns
const OUTPUT = 40_000 // characters of a result that are looked at
const LATE = 400 // ms at most that the last rows of a transcript are waited for: they came up to 72 ms after the word that a run is over, and a call's up to 70 ms after its hook looked for it (measured on 2.1.355 and 2.1.358)
const PAUSE = 20
const CUT = /^\[Request interrupted by user/ // what a run that was stopped ends with
const MESSAGE = /"type":\s*"(?:assistant|user)"/
const CAUSE = /"type":"(?:user|command_permissions)"|"subtype":"model_fallback"/
const ASKED = /"type":"(?:user|ultrathink_effort|queued_command)"/
const ENDS = /"type":"(?:assistant|user)"|"hookEvent":"SessionStart"/ // what a conversation can end with as a prompt enters: a hook's note after a compaction, too

/** One tool call. `end` is when it answered, `Infinity` for one still under way. */
export type Step = { id: string; tool: string; input: Dict; at: number; end: number; isError: boolean; output: string; cwd: string }
/** `models`: for each reply the model its request asked for (`isAsked`), then the one that answered. `isOver`: it ends with the row that Claude Code closes a
 *  failed or a stopped run with. */
export type Log = { startedAt: number; models: { name: string; isAsked: boolean }[]; effort: string | null; prompts: string[]; steps: Step[]; underWay: Step[]; isOver: boolean }

/** The Agent calls that came back with an error, such as one that another hook or a permission rule refused: no hook tells of those. */
export const failedIn = ({ steps }: Log): string[] => steps.filter(({ tool, isError }) => tool === 'Agent' && isError).map(({ id }) => id)

/** The last `most` bytes of a file as lines, the first of them left out where it is cut; null for a file that can't be read. */
async function lastLines(path: string, most: number): Promise<{ lines: string[]; isCut: boolean } | null> {
  const file = await openFile(path).catch(() => null)
  if (!file) return null
  try {
    const { size } = await file.stat()
    const from = Math.max(0, size - most)
    const { buffer, bytesRead } = await file.read(Buffer.alloc(size - from), 0, size - from, from)
    return { lines: buffer.toString('utf8', 0, bytesRead).split('\n').slice(from ? 1 : 0), isCut: from > 0 }
  } catch {
    return null
  } finally {
    await file.close()
  }
}

function rowOf(line: string): Dict | null {
  try {
    const row: unknown = JSON.parse(line)
    return isDict(row) ? row : null
  } catch {
    return null
  }
}

function textIn(content: unknown): string {
  const parts = Array.isArray(content) ? content.map(part => (isDict(part) && typeof part.text === 'string' ? part.text : '')) : [typeof content === 'string' ? content : '']
  const all = parts.join('\n')
  return all.length > OUTPUT ? `${all.slice(0, OUTPUT / 2)}\n${all.slice(-OUTPUT / 2)}` : all
}

/** What the transcript at `path` holds after `since`. */
export async function logOf(path: unknown, since = 0, most = WHOLE): Promise<Log> {
  const log: Log = { startedAt: 0, models: [], effort: null, prompts: [], steps: [], underWay: [], isOver: false }
  if (typeof path !== 'string') return log
  const open = new Map<string, Step & { message: unknown }>()
  const lastEnd = new Map<unknown, number>() // by message, when the last of its calls so far answered
  for (const line of (await lastLines(path, most))?.lines ?? []) {
    // Most of a transcript's text lies in rows of other kinds.
    const row = MESSAGE.test(line) ? rowOf(line) : null
    if (!row) continue
    const at = Date.parse(String(row.timestamp))
    if (!isDict(row.message) || !(at > since) || (row.type !== 'assistant' && row.type !== 'user')) continue
    log.startedAt ||= at
    if (row.type === 'assistant') {
      for (const [name, isAsked] of [[row.requestedModel, true], [row.message.model, false]] as const) if (typeof name === 'string' && !name.startsWith('<')) log.models.push({ name, isAsked })
      log.effort = typeof row.effort === 'string' ? row.effort : null
    } else log.prompts.push(textIn(row.message.content))
    log.isOver = row.isApiErrorMessage === true || (row.type === 'user' && CUT.test(log.prompts.at(-1)!))
    for (const part of Array.isArray(row.message.content) ? row.message.content : []) {
      if (!isDict(part)) continue
      if (part.type === 'tool_use') open.set(String(part.id), { id: String(part.id), tool: String(part.name), input: isDict(part.input) ? part.input : {}, at, end: Infinity, isError: false, output: '', cwd: typeof row.cwd === 'string' ? row.cwd : '', message: row.message.id })
      const call = part.type === 'tool_result' ? open.get(String(part.tool_use_id)) : undefined
      if (!call) continue
      const { message, ...step } = call
      // Of the calls in one message, one that may change something waits for those before it.
      const begun = typeof message === 'string' ? Math.max(step.at, lastEnd.get(message) ?? 0) : step.at
      lastEnd.set(message, at)
      log.steps.push({ ...step, at: begun, end: at, isError: part.is_error === true, output: textIn(part.content) })
      open.delete(String(part.tool_use_id))
    }
  }
  log.underWay = [...open.values()]
  return log
}

/** The model that an agent was started on, by the answer to its call in the conversation's transcript at `path`; null where none tells. */
export async function resolvedFor(path: unknown, agentId: string): Promise<string | null> {
  const { lines = [] } = typeof path === 'string' ? await lastLines(path, WHOLE) ?? {} : {}
  for (const line of lines) {
    const result = line.includes('"resolvedModel"') && line.includes(agentId) ? rowOf(line)?.toolUseResult : null
    if (isDict(result) && result.agentId === agentId && typeof result.resolvedModel === 'string') return result.resolvedModel
  }
  return null
}

type Cause = { own: string | null } | null
/** What gave the turn of the prompt `id` a model that isn't the session's own, by its rows in the transcript at `path`: a typed skill or command that
 *  names one, or a fallback, whose row tells the `own` it stood in for. Null for neither, undefined where the transcript can't tell. By the end of a
 *  turn its rows are written, and a prompt typed meanwhile goes by the same `id` (measured on 2.1.355 and 2.1.358). */
export async function causeOf(path: unknown, id: unknown): Promise<Cause | undefined> {
  for (const most of typeof path === 'string' ? [NEAR, 8 * NEAR, WHOLE] : []) {
    const part = await lastLines(path as string, most)
    if (!part) break
    let [found, cause]: [Cause, Cause | undefined] = [null, undefined] // a cause counts once a row of its own turn stands above it
    for (const line of part.lines.reverse()) {
      const row = CAUSE.test(line) ? rowOf(line) : null
      if (!row || row.isSidechain) continue
      const { type, model } = isDict(row.attachment) ? row.attachment : {}
      // The first of a turn's counts: a skill's model can fall over too, and one in a chain again.
      if (type === 'command_permissions' && model) found = { own: null }
      if (row.subtype === 'model_fallback' && typeof row.originalModel === 'string') found = { own: row.originalModel }
      if (row.type !== 'user' || typeof row.promptId !== 'string') continue
      if (row.promptId !== id) return cause
      cause = found
    }
    if (!part.isCut) return cause
  }
  return undefined
}

/** What `read` finds once a transcript's last rows are there, else what it finds last. */
export async function late<T>(read: () => Promise<T>, isWhole: (found: T) => boolean): Promise<T> {
  for (const until = Date.now() + LATE; ; await sleep(PAUSE)) {
    const found = await read()
    if (isWhole(found) || Date.now() >= until) return found
  }
}

const isWord = ({ type, commandMode, prompt }: Dict): boolean => type === 'ultrathink_effort' || (type === 'queued_command' && commandMode === 'prompt' && hasUltrathink(JSON.stringify(prompt)))

/** Whether the person typed `ultrathink` in the turn of the prompt `id`, by the row Claude Code writes where it takes the word for its keyword, or by
 *  their own words in a prompt over that turn, where it writes none if the effort is as high. Each stands above the row of any `call` that follows. Undefined where the transcript can't tell, as where that row isn't there yet. */
export async function askedIn(path: unknown, id: unknown, call: unknown): Promise<boolean | undefined> {
  for (const most of typeof path === 'string' ? [NEAR, WHOLE] : []) {
    const { lines = [], isCut = false } = await lastLines(path as string, most) ?? {}
    const at = lines.reverse().findIndex(line => line.includes(`"id":"${call}"`))
    if (at < 0) return undefined
    let isAsked = false // of the turn whose row comes next, upwards
    for (const line of lines.slice(at)) {
      const row = ASKED.test(line) ? rowOf(line) : null
      if (!row || row.isSidechain) continue
      if (isDict(row.attachment) && isWord(row.attachment)) isAsked = true
      else if (row.type === 'user' && typeof row.promptId === 'string' && (isAsked || row.promptId !== id)) return row.promptId === id
    }
    if (!isCut) return isAsked
  }
  return undefined
}

/** What hooks told the main conversation, as far as it still holds it. `last` is the message it ends with, `notes` what stands above that,
 *  the newest first, and `from` where the search ended: at a note that was enough, at a message `known` before, or where the conversation
 *  or its last compaction starts; null where the transcript can't tell. */
export type Told = { last: string | null; notes: string[]; from: 'note' | 'known' | 'start' | null }

function toldBy({ lines, isCut }: { lines: string[]; isCut: boolean }, known: string | null, isEnough: (note: string) => boolean): Told {
  const notes: string[] = []
  let last: string | null = null
  let next = '' // the row above, by its uuid
  for (const line of lines.reverse()) {
    if (!(last ? line.includes(`"uuid":"${next}"`) : ENDS.test(line))) continue
    const row = rowOf(line)
    const { type, content, hookEvent } = isDict(row?.attachment) ? row.attachment : {}
    if (!row || (last ? row.uuid !== next : row.isSidechain || !(row.type === 'user' || row.type === 'assistant' || hookEvent === 'SessionStart'))) continue
    if (typeof row.uuid !== 'string') return { last, notes, from: null }
    last ??= row.uuid
    if (row.uuid === known) return { last, notes, from: 'known' }
    if (type === 'hook_additional_context') notes.push([content].flat().join('\n\n'))
    if (notes.length && isEnough(notes.at(-1)!)) return { last, notes, from: 'note' }
    // After a rewind to the first prompt, the new one names a row that was taken out as the one before it (measured on 2.1.355 and 2.1.358). Its
    // `promptIndex` won't do: that is 1 also for the first prompt typed in a session that `claude -p` or a skill's agent began.
    const isFirst = row.type === 'user' && isDict(row.turnPosition) && row.turnPosition.turnIndex === 1
    if (isFirst || typeof row.parentUuid !== 'string') return { last, notes, from: 'start' }
    next = row.parentUuid
  }
  return { last, notes, from: last || isCut ? null : 'start' }
}

/** Goes back through the transcript at `path`, whose rows each name the one before. So a prompt that a rewind, an Esc or another hook took
 *  out of the conversation isn't found, though the file still holds it, nor is one that Claude hasn't answered yet. */
export async function toldIn(path: unknown, known: string | null, isEnough: (note: string) => boolean): Promise<Told> {
  let told: Told = { last: null, notes: [], from: null }
  for (const most of typeof path === 'string' ? [NEAR, 8 * NEAR, WHOLE] : []) {
    const part = await lastLines(path as string, most)
    if (!part) break
    told = toldBy(part, known, isEnough)
    if (told.from || !part.isCut) break
  }
  return told
}
