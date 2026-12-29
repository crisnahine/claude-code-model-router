// A machine whose settings hooks a test asks, with real files, and the rows of a transcript that they read.
import assert from 'node:assert/strict'
import { appendFileSync, existsSync, readFileSync, writeFileSync } from 'node:fs'
import { cp } from 'node:fs/promises'
import { join } from 'node:path'
import { DATA, disk, gitCopy, hooksOn, PLUGIN } from './disk.ts'
import './load.ts'
import type { Place } from '../../plugins/model-router/classic/machine.ts'

const HOOKS = '../../plugins/model-router/hooks'
const { answer } = await import(`${HOOKS}/../classic/events.ts`)
const { placeOf } = await import(`${HOOKS}/../classic/machine.ts`)

export type Dict = Record<string, any>
export const NOW = Date.now()
/** The event each hook is asked under, by the word hooks.json hands the script. Claude Code takes an answer under that name alone. */
const ASKED: Dict = Object.fromEntries(Object.entries<Dict[]>(JSON.parse(readFileSync(join(PLUGIN, 'hooks/hooks.json'), 'utf8')).hooks)
  .flatMap(([name, groups]) => groups.flatMap(({ hooks }) => hooks.map(({ args }: Dict) => [args.at(-1), name]))))

/** A machine in a folder of its own: `files` by path under it, with home/, repo/ (a Git copy) and managed/. */
export function machine({ files = {}, env = {}, options = {}, at = 'repo', uid }: { files?: Dict; env?: Dict; options?: Dict; at?: string; uid?: number | null } = {}) {
  const { base: root, write } = disk(files, [DATA, 'managed', at])
  gitCopy(join(root, 'repo'))
  const [data, host] = [join(root, DATA), hooksOn(root, { at, env, options, uid })]
  const common = { session_id: 's1', cwd: join(root, at), prompt_id: 'p1', transcript_path: join(root, 'main.jsonl') }
  const send = async (event: string, input: Dict = {}, now = NOW): Promise<Dict | null> => {
    const out = await answer(event, { ...common, ...input }, host, now)
    if (out?.hookSpecificOutput) assert.equal(out.hookSpecificOutput.hookEventName, ASKED[event])
    return out
  }
  /** The context Claude reads after an event. */
  const said = async (event: string, input: Dict = {}, now = NOW) => (await send(event, input, now))?.hookSpecificOutput?.additionalContext ?? ''
  /** Its row stands in the transcript by the time the hook runs, below the prompt's, unless the test wrote one of its own. */
  const agent = (toolInput: Dict = {}, more: Dict = {}, now = NOW) => {
    const { prompt_id, tool_use_id } = { ...common, tool_use_id: 't1', ...more }
    if (!existsSync(common.transcript_path)) appendFileSync(join(root, 'calls.jsonl'), `${JSON.stringify(user('go', { promptId: prompt_id }))}\n${JSON.stringify(callRow(tool_use_id))}\n`)
    return send('agent', { model: 'claude-opus-5-6', effort: { level: 'high' }, tool_use_id, ...(existsSync(common.transcript_path) ? {} : { transcript_path: join(root, 'calls.jsonl') }),
      tool_input: { description: 'Fix it', prompt: 'x', subagent_type: 'general-purpose', ...toolInput }, ...more }, now)
  }
  const session = () => JSON.parse(readFileSync(join(data, 'sessions/s1.json'), 'utf8'))
  return { root, host, data, write, send, said, agent, session, place: () => placeOf(host, host.env.CLAUDE_PROJECT_DIR!) as Promise<Place> }
}
/** A transcript as Claude Code chains it: each row names the one before, unless it says which. */
export const chain = (rows: Dict[]): string => rows.map((row, n) => ({ parentUuid: n ? `u${n - 1}` : null, isSidechain: false, uuid: `u${n}`, ...row })).map(row => JSON.stringify(row)).join('\n')
export const user = (content: string, more: Dict = {}) => ({ type: 'user', message: { role: 'user', content }, ...more })
/** The row of an Agent call. */
export const callRow = (id: string) => ({ type: 'assistant', message: { model: 'claude-opus-5-6', content: [{ type: 'tool_use', id, name: 'Agent', input: {} }] } })

/** A copy of the plugin whose built file takes any computer for the stand-in one: Linux, with the managed folder that `MANAGED` names. As it
 *  ships it would read what this computer's organization set. */
export async function builtFile(): Promise<string> {
  const folder = join(disk().base, 'plugin')
  await cp(PLUGIN, folder, { recursive: true })
  const path = join(folder, 'scripts/router.mjs')
  const swaps = [['platform: process.platform,', 'platform: "linux",'], ['managed: managedFolder(process.platform),', 'managed: process.env.MANAGED,']] as const
  writeFileSync(path, swaps.reduce((text, [was, now]) => (assert.equal(text.split(was).length, 2, was), text.replace(was, now)), readFileSync(path, 'utf8')))
  return path
}
