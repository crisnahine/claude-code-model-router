// What a transcript shows that no hook is told: the models a run went through, and the tools it used, each with its time.
import { open as openFile } from 'node:fs/promises'
import { isDict } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'

export const TAIL = 4 * 1024 * 1024
const WHOLE = 48 * 1024 * 1024
const OUTPUT = 40_000 // characters of a result that are looked at

/** One tool call that answered. */
export type Step = { tool: string; input: Dict; at: number; end: number; isError: boolean; output: string; cwd: string }
export type Log = { startedAt: number; models: string[]; effort: string | null; steps: Step[] }

/** The last `most` bytes of a file as lines, the first of them left out where it is cut; none for a file that can't be read. */
async function lastLines(path: string, most: number): Promise<string[]> {
  const file = await openFile(path).catch(() => null)
  if (!file) return []
  try {
    const { size } = await file.stat()
    const from = Math.max(0, size - most)
    const { buffer, bytesRead } = await file.read(Buffer.alloc(size - from), 0, size - from, from)
    return buffer.toString('utf8', 0, bytesRead).split('\n').slice(from ? 1 : 0)
  } catch {
    return []
  } finally {
    await file.close()
  }
}

function textIn(content: unknown): string {
  const parts = Array.isArray(content) ? content.map(part => (isDict(part) && typeof part.text === 'string' ? part.text : '')) : [typeof content === 'string' ? content : '']
  const all = parts.join('\n')
  return all.length > OUTPUT ? `${all.slice(0, OUTPUT / 2)}\n${all.slice(-OUTPUT / 2)}` : all
}

/** What the transcript at `path` holds after `since`. */
export async function logOf(path: unknown, since = 0, most = WHOLE): Promise<Log> {
  const log: Log = { startedAt: 0, models: [], effort: null, steps: [] }
  if (typeof path !== 'string') return log
  const open = new Map<string, Omit<Step, 'end' | 'isError' | 'output'>>()
  for (const line of await lastLines(path, most)) {
    // Most of a transcript's text lies in rows of other kinds.
    if (!/"type":\s*"(?:assistant|user)"/.test(line)) continue
    let row: Dict
    try {
      row = JSON.parse(line)
    } catch {
      continue
    }
    const at = Date.parse(String(row.timestamp))
    if (!isDict(row.message) || !(at > since) || (row.type !== 'assistant' && row.type !== 'user')) continue
    log.startedAt ||= at
    if (row.type === 'assistant') {
      for (const model of [row.requestedModel, row.message.model]) if (typeof model === 'string' && !model.startsWith('<')) log.models.push(model)
      log.effort = typeof row.effort === 'string' ? row.effort : null
    }
    for (const part of Array.isArray(row.message.content) ? row.message.content : []) {
      if (!isDict(part)) continue
      if (part.type === 'tool_use') open.set(String(part.id), { tool: String(part.name), input: isDict(part.input) ? part.input : {}, at, cwd: typeof row.cwd === 'string' ? row.cwd : '' })
      const call = part.type === 'tool_result' ? open.get(String(part.tool_use_id)) : undefined
      if (call) log.steps.push({ ...call, end: at, isError: part.is_error === true, output: textIn(part.content) })
    }
  }
  return log
}
