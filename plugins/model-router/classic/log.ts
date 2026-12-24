// What a transcript shows that no hook is told: the models a run went through, and the tools it used, each with its time.
import { open as openFile } from 'node:fs/promises'
import { isDict } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'

export const TAIL = 4 * 1024 * 1024
const WHOLE = 48 * 1024 * 1024
const NEAR = 1024 * 1024 // holds most turns
const OUTPUT = 40_000 // characters of a result that are looked at
const CUT = /^\[Request interrupted by user/ // what a run that was stopped ends with
const MESSAGE = /"type":\s*"(?:assistant|user)"/
const ENDS = /"type":"(?:assistant|user)"|"hookEvent":"SessionStart"/ // what a conversation can end with as a prompt enters: a hook's note after a compaction, too

/** One tool call. `end` is when it answered, `Infinity` for one still under way. */
export type Step = { id: string; tool: string; input: Dict; at: number; end: number; isError: boolean; output: string; cwd: string }
/** `isOver`: it ends with the row that Claude Code closes a failed or a stopped run with. */
export type Log = { startedAt: number; models: string[]; effort: string | null; prompts: string[]; steps: Step[]; underWay: Step[]; isOver: boolean }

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
      for (const model of [row.requestedModel, row.message.model]) if (typeof model === 'string' && !model.startsWith('<')) log.models.push(model)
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
    if (typeof row.parentUuid !== 'string') return { last, notes, from: 'start' }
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
