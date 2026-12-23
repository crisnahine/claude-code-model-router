// What agents change in the project and what checks it: the files a tool or an agent's shell wrote, and the check commands that ran.
import type { EngineInterface } from 'claude-code'
import { neverRan, runsCheck } from '../core/checks'
import { byShell, checked, edited, unsettled, wrote } from '../core/work'
import { slashed } from '../core/world'
import { edit, loopOf, switches } from './live'
import type { Live } from './live'
import { homes } from './machine'
import type { Answered } from './results'

export const EDITS: readonly string[] = ['Edit', 'Write', 'NotebookEdit']
export const SHELLS: readonly string[] = ['Bash', 'PowerShell']
const LOOKS: readonly string[] = ['Read', 'Grep', 'Glob', 'NotebookRead', ...SHELLS]
const MOST = 200 // changed files looked at after one shell call

type Ran = { tool: string; agentId?: string; isReadOnly?: boolean; command?: unknown; file_path?: unknown; notebook_path?: unknown }

/** The project's root: the working copy's, else the folder the session started in, with links followed. */
async function rootOf($: EngineInterface): Promise<{ root: string; isCopy: boolean }> {
  const start = await $.session.root()
  const copy = await $.vcs.detect({ path: start }).catch(() => null)
  const root = copy?.root ?? start
  return { root: slashed(await $.fs.stat(root, { resolve: true }).then(({ realPath }) => realPath ?? root, () => root)), isCopy: !!copy }
}

async function afterEdit($: EngineInterface, live: Live, path: string, agentId: string | undefined, now: number): Promise<void> {
  const [{ root }, { realPath, mtimeMs }] = await Promise.all([rootOf($), $.fs.stat(path, { resolve: true })])
  const full = slashed(realPath ?? path)
  if (full.startsWith(`${root}/`)) await edit($, live, book => ({ ...book, work: wrote(book.work, full.slice(root.length + 1), mtimeMs, now, agentId !== undefined) }))
}

async function afterShell($: EngineInterface, live: Live, { tool, command, agentId }: Ran, output: string, startedAt: number, isReadOnly: boolean): Promise<void> {
  const line = typeof command === 'string' ? command : ''
  const { root, isCopy } = await rootOf($)
  const [cwd, { home }] = await Promise.all([$.session.cwd(), homes($)])
  const changed = new Set(unsettled(live.book.work).map(path => `${root}/${path}`))
  if (runsCheck(line, { cwd: slashed(cwd), root, home, changed }, tool === 'Bash') && !neverRan(output)) await edit($, live, book => ({ ...book, work: checked(book.work, startedAt) }))
  if (agentId === undefined || isReadOnly || !isCopy) return
  const { changes = [] } = await $.vcs.status({ path: root })
  const files = await Promise.all(changes.filter(({ state }) => state !== 'deleted').slice(0, MOST).map(async ({ path }) =>
    ({ path, mtime: await $.fs.stat(`${root}/${path}`).then(({ mtimeMs }) => mtimeMs, () => 0) })))
  const found = byShell(live.book.work, files, startedAt)
  if (!found.length) return
  for (const path of found) loopOf(live, agentId).wrote.add(path)
  await edit($, live, book => ({ ...book, work: edited(book.work, Date.now()) }))
}

/** One tool call that ran. What it changed is found before its result goes on, so the next call or the report sees it. Never throws. */
export async function afterTool($: EngineInterface, live: Live, e: Ran, done: Answered & { isReadOnly?: true }, startedAt: number): Promise<void> {
  const { mode, verifyGate } = switches(live)
  if (mode !== 'auto' || !verifyGate || done.deny !== undefined) return
  try {
    if (e.agentId !== undefined && LOOKS.includes(e.tool)) loopOf(live, e.agentId).hasRead = true
    if (SHELLS.includes(e.tool)) await afterShell($, live, e, done.text ?? '', startedAt, !!done.isReadOnly)
    const path = e.file_path ?? e.notebook_path
    if (EDITS.includes(e.tool) && !done.isError && typeof path === 'string') await afterEdit($, live, path, e.agentId, Date.now())
  } catch {}
}
