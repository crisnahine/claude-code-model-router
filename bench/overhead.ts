// What overhead.py measures inside Node.js, with nothing started and no model called: the mod's handlers over the stand-in for Claude
// Code its tests use, and how large what each path keeps grows. Prints JSON. overhead.ts RUNS CALLS
import { mkdirSync, mkdtempSync, readdirSync, realpathSync, rmSync, statSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { play } from '../tests/mod/play.ts'

const PLUGIN = resolve(import.meta.dirname, '../plugins/model-router')
const { answer } = await import(`${PLUGIN}/hooks/classic/events.ts`)
const [runs, calls] = process.argv.slice(2).map(Number) as [number, number]
const top = realpathSync(mkdtempSync(join(tmpdir(), 'mr-overhead-')))
type Input = Record<string, any>

const p = await play()
const nothing = async (e: Input): Promise<Input> => e
const spawn = (n: number): Input => ({ tool_use_id: `u${n}`, prompt: `do part ${n}`, description: `part ${n}`, subagentType: 'general-purpose', parentModel: p.engine.model, background: false, fork: false })
const handlers: Record<string, (n: number) => Promise<unknown>> = {
  'agent.spawn': n => p.fire('agent.spawn', spawn(n), async sent => ({ ...sent, agentId: `s${n}` })),
  'prompt.submit': n => p.prompt(`fix part ${n}`),
  'turn.step': () => p.step({}),
  'tool.call': () => p.tool('Read', { file_path: '/x' }),
}
const times: Record<string, number[]> = {}
for (const [name, run] of Object.entries(handlers)) {
  times[name] = []
  for (let n = -20; n < runs; n++) {
    const from = performance.now()
    await run(n)
    if (n >= 0) times[name]!.push(performance.now() - from)
  }
}

/** Runs `one` for `calls` calls, then twice as many again: the size after the first, and whether it stopped growing. */
async function growth(file: string, one: (n: number) => Promise<unknown>, size: () => Promise<number> | number): Promise<Input> {
  for (let n = 0; n < calls; n++) await one(n)
  const first = await size()
  for (let n = calls; n < 3 * calls; n++) await one(n)
  return { file, bytes_after: first, bytes_after_thrice: await size(), bounded: await size() <= first * 1.25 + 256 }
}
const text = (value: unknown): number => JSON.stringify(value).length

const host = { env: { CLAUDE_PLUGIN_DATA: join(top, 'home/.claude/plugins/data/model-router-x'), CLAUDE_PROJECT_DIR: join(top, 'repo') }, platform: 'linux', uid: process.getuid?.() ?? null,
  plugin: PLUGIN, managed: join(top, 'managed'), home: join(top, 'home') }
for (const folder of [host.env.CLAUDE_PLUGIN_DATA, join(top, 'repo/.git')]) mkdirSync(folder, { recursive: true })
const send = (event: string, n: number, more: Input): Promise<unknown> => answer(event, { session_id: 's1', cwd: join(top, 'repo'), prompt_id: 'p1', tool_use_id: `u${n}`, model: 'claude-opus-5-6',
  effort: { level: 'high' }, tool_name: 'Agent', tool_input: { subagent_type: 'general-purpose', description: `part ${n}`, prompt: 'x' }, ...more }, host)
const folder = join(host.env.CLAUDE_PLUGIN_DATA, 'sessions')
const state = [
  await growth('the transcript\'s book, one row', async n => {
    p.engine.agents.splice(0, p.engine.agents.length - 1)
    await p.agent({ description: `part ${n}` })
  }, async () => text(await p.book())),
  await growth('the store\'s counts, one day', n => p.agent({ description: `more ${n}`, subagent_type: `agent-${n}` }).then(() => p.engine.agents.splice(0)), async () => text(await p.day())),
  await growth('sessions/<id>.json of the settings hooks', async n => {
    await send('agent', n, {})
    await send('answered', n, { tool_response: { status: 'completed', agentId: `a${n}`, resolvedModel: 'claude-sonnet-5-6' } })
  }, () => readdirSync(folder).reduce((sum, name) => sum + statSync(join(folder, name)).size, 0)),
]
for (const path of [top, p.top]) rmSync(path, { recursive: true, force: true })
console.log(JSON.stringify({ times, state }))
