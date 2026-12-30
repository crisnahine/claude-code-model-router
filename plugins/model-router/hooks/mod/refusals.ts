// Whether the server refuses an effort in a message, as some gateways do. Claude Code then sends that request again without it, and for as long as it runs each new effort
// is one of the whole request, which loses the prompt cache. No event tells a mod. The transcript does: it has a row for each request as it went out, ahead of the
// answer's (tools/facts.py, refused-effort). Its form is Claude Code's own, so a row that says nothing here changes nothing.
import type { EngineInterface } from 'claude-code'
import { marksAt } from '../core/records'
import { isDict } from '../core/text'
import type { Live } from './live'
import { mark, marksIn } from './storage'

const STATES = /^per-turn-control/ // what a request with an effort in a message names among its `betas`
const SINCE = Date.now() // a row from before the mod was loaded can be of another process, which had another server
const MOST = 4 * 1024 ** 2 // the bytes that one read gives at most

/** What the rows of this process told. `at` is how far the transcript at `path` was read, and `stated` the model of a request with an effort in a message that has no answer yet. */
export type Heard = { path: string; at: number; stated?: string | undefined; isRefused?: boolean }

function rowOf(line: string): Record<string, any> | null {
  try {
    const row: unknown = JSON.parse(line)
    return isDict(row) ? row : null
  } catch {
    return null
  }
}

/** Takes up what was added to the transcript since the last look. */
async function hear($: EngineInterface, heard: Heard): Promise<void> {
  const { transcriptPath: path } = await $.session.info()
  const { size } = await $.fs.stat(path)
  if (path !== heard.path || size < heard.at) Object.assign(heard, { path, at: 0 })
  if (size === heard.at) return
  const offset = Math.max(heard.at, size - MOST)
  const text = await $.fs.read(path, { offset, length: size - offset })
  for (const line of text.split('\n')) {
    if (!/"type":"(?:api-request|assistant)"/.test(line)) continue
    const { type, timestamp, params, isApiErrorMessage } = rowOf(line) ?? {}
    if (type === 'assistant' && !isApiErrorMessage) {
      if (heard.stated) heard.isRefused = false
      heard.stated = undefined
    }
    if (type !== 'api-request' || !(Date.parse(timestamp) >= SINCE) || !Array.isArray(params?.betas)) continue
    const isStated = params.betas.some((beta: unknown) => STATES.test(String(beta)))
    if (!isStated && heard.stated && heard.stated === params.model) heard.isRefused = true
    heard.stated = isStated ? params.model : undefined
  }
  if (text.endsWith('\n')) heard.at = size // else its last row is still being written
}

/** Whether it does so with `family`. Until this process has an answer that tells, what the last one before it showed counts. Claude Code tries again as each session begins, so
 *  a server that was mended shows by the second prompt. */
export async function refusesEffort($: EngineInterface, { heard, server }: Live, family: string): Promise<boolean> {
  await hear($, heard).catch(() => {}) // a session can keep no transcript
  const was = !!marksAt(await marksIn($), server!)[family]?.refusesEffort
  const is = heard.isRefused ?? was
  if (is !== was) void mark($, server!, marks => ({ ...marks, [family]: { ...marks[family], refusesEffort: is } }))
  return is
}
