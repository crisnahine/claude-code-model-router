// What overhead.py measures inside Node.js, with nothing started and no model called: the mod's handlers over the stand-in for Claude
// Code its tests use, how large what each path keeps grows, and how long the texts Claude reads are. Prints JSON. overhead.ts RUNS CALLS
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { LIST, play } from '../tests/mod/play.ts'

const PLUGIN = resolve(import.meta.dirname, '../plugins/model-router')
const { answer } = await import(`${PLUGIN}/classic/events.ts`)
const { BRIEFS, handOff, startNote } = await import(`${PLUGIN}/hooks/core/notes.ts`)
const { ASK, EARLY, shellLine } = await import(`${PLUGIN}/hooks/core/work.ts`)
const [runs, calls] = process.argv.slice(2).map(Number) as [number, number]
const top = realpathSync(mkdtempSync(join(tmpdir(), 'mr-overhead-')))
type Input = Record<string, any>
type Session = Awaited<ReturnType<typeof play>>

const opened: Session[] = []
/** A session of its own, so that what one part leaves behind weighs on no other. */
async function session(setting: Parameters<typeof play>[0] = {}): Promise<Session> {
  const one = await play(setting)
  opened.push(one)
  return one
}

const spawn = (p: Session, n: number): Promise<Input> => p.fire('agent.spawn', { tool_use_id: `u${n}`, prompt: `do part ${n}`, description: `part ${n}`,
  subagentType: 'general-purpose', parentModel: p.engine.model, background: false, fork: false }, async sent => ({ ...sent, agentId: `s${n}` }))
/** Fired by itself: `play`'s own `tool` waits a millisecond before and after each call. */
const call = (p: Session, n: number, input: Input): Promise<Input> => p.fire('tool.call', { tool_use_id: `t${n}`, ...input }, async () => ({ result: {}, text: 'ok' }))
const capped = { options: { max_tier: 'opus' } }
const handlers: [string, Parameters<typeof play>[0], (p: Session, n: number) => Promise<unknown>][] = [
  ['tool.describe, of the Agent tool', {}, p => p.described('Agent')],
  ['prompt.submit, a prompt of the person', {}, (p, n) => p.prompt(`fix part ${n}`)],
  ['agent.spawn, an agent starts', {}, spawn],
  ['turn.step, a request of the main conversation', {}, p => p.step({})],
  ['turn.step, a request of an agent under max_tier', capped, p => p.step({ agentId: 's0' })],
  ['tool.call, a Read of the main conversation', {}, (p, n) => call(p, n, { tool: 'Read', file_path: '/x' })],
  ['tool.call, a Bash of an agent', {}, (p, n) => call(p, n, { tool: 'Bash', command: 'make part', agentId: 's0' })],
]
const times: Record<string, number[]> = {}
for (const [name, setting, run] of handlers) {
  const p = await session(setting)
  // Claude Code tells the commit too, unless the branch has an odd name. Without it the mod asks Git once more.
  const { status } = p.$.vcs
  p.$.vcs.status = async (how: Input) => ({ revision: 'a'.repeat(40), ...await status(how) })
  if (name.includes('an agent') && !name.startsWith('agent.spawn')) await spawn(p, 0)
  times[name] = []
  for (let n = -20; n < runs; n++) {
    const from = performance.now()
    await run(p, n)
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
const transcript = join(top, 'agent.jsonl')
writeFileSync(transcript, `${JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message: { model: 'claude-sonnet-5-6', content: [] } })}\n`)
const send = (event: string, n: number, more: Input): Promise<unknown> => answer(event, { session_id: 's1', cwd: join(top, 'repo'), prompt_id: 'p1', tool_use_id: `u${n}`, model: 'claude-opus-5-6',
  effort: { level: 'high' }, tool_name: 'Agent', tool_input: { subagent_type: 'general-purpose', description: `part ${n}`, prompt: 'x', model: 'sonnet' }, ...more }, host)
const folder = join(host.env.CLAUDE_PLUGIN_DATA, 'sessions')
/** One call after another, each of whose agents ends before the next starts. */
const agents = (p: Session) => async (n: number): Promise<void> => {
  p.engine.agents.splice(0, p.engine.agents.length - 1)
  await p.agent({ description: `part ${n}`, model: 'sonnet' })
}
const [kept, counted, turns] = [await session(), await session(), await session()]
const state = [
  await growth('the transcript\'s book, one row', agents(kept), async () => text(await kept.book())),
  await growth('the store\'s counts, one day', n => counted.agent({ description: `more ${n}`, subagent_type: `agent-${n}` }).then(() => counted.engine.agents.splice(0)), async () => text(await counted.day())),
  await growth('sessions/<id>.json of the settings hooks', async n => {
    await send('agent', n, {})
    await send('stopped', n, { agent_id: `a${n}`, agent_type: 'general-purpose', agent_transcript_path: transcript, last_assistant_message: 'done', model: 'claude-sonnet-5-6', effort: { level: 'medium' } })
    await send('answered', n, { tool_response: { status: 'completed', agentId: `a${n}`, resolvedModel: 'claude-sonnet-5-6' } })
  }, () => readdirSync(folder).reduce((sum, name) => sum + statSync(join(folder, name)).size, 0)),
]
// Claude Code adds the record to the transcript once in each turn that changed it, and a transcript only grows.
let rows = 0
for (let n = 0; n < 100; n++) {
  await agents(turns)(n)
  rows += text(await turns.book())
}

/** What the router adds to a tool's description. */
const added = async (tool: string, setting?: Parameters<typeof play>[0]): Promise<number> => (await (await session(setting)).described(tool)).length - `What ${tool} does.`.length
/** What it adds under the list of agents. */
const underList = async (setting?: Parameters<typeof play>[0]): Promise<number> => {
  const p = await session(setting)
  await p.unguarded() // the built-in guard keeps the list from the mod
  return (await p.listed()).length - LIST.length - '\n\n'.length
}
const [command, under] = [await session(), await session(capped)]
for (const p of [command, under]) await p.described('Agent') // what it switches is then on record
const typed = async (e: Input, p = command): Promise<number> => ((await p.fire('prompt.submit', { text: 'x', origin: { kind: 'composer' }, ...e }, async sent => sent)).context ?? []).join('').length
const switched = async (args: string, p = command): Promise<number> => {
  await p.fire('command.run', { command: 'model-router', args })
  return typed({}, p)
}
const front = (name: string, key: string): string => new RegExp(`^${key}: "?(.*?)"?$`, 'm').exec(readFileSync(join(PLUGIN, 'agents', name), 'utf8'))?.[1] ?? ''
const texts = {
  'the plugin\'s agents, by name, description and tools': readdirSync(join(PLUGIN, 'agents')).reduce((sum, name) =>
    sum + `- model-router:${name.slice(0, -3)}: ${front(name, 'description')} (Tools: ${front(name, 'tools') || 'All tools except Agent'})\n`.length, 0),
  'the guide, under the list of agents': await underList(),
  'the guide under max_tier opus': await underList(capped),
  'the guide under max_tier sonnet': await underList({ options: { max_tier: 'sonnet' } }),
  'the line on scripts, in the Workflow tool\'s description': await added('Workflow'),
  'start note, general-purpose': startNote('general-purpose', true).length,
  'start note, general-purpose with verify_gate off': startNote('general-purpose', false).length,
  'start note, Plan': startNote('Plan', true).length,
  'start note, any other agent': startNote('Explore', true).length,
  'what a brief needs': BRIEFS.length,
  'delegation note': handOff(false).length,
  'ask for a check': ASK.length,
  'no check has passed': EARLY.length,
  'files an agent\'s shell changed, without the names': shellLine(null, 'a1', ['a.ts'])!.line.length - '`a.ts`'.length,
  '/model-router off, at the next prompt': await switched('off'),
  '/model-router on, at the next prompt': await switched('on'),
  '/model-router on under max_tier opus, at the next prompt': (await switched('off', under), await switched('on', under)),
  '/model-router:route, the skill': readFileSync(join(PLUGIN, 'skills/route/SKILL.md'), 'utf8').split('---\n').slice(2).join('---\n').trim().length,
  '/model-router:route, the policy': await typed({ command: { name: 'model-router:route' } }),
}
for (const path of [top, ...opened.map(one => one.top)]) rmSync(path, { recursive: true, force: true })
console.log(JSON.stringify({ times, state, transcript: { turns: 100, bytes: rows }, texts }))
