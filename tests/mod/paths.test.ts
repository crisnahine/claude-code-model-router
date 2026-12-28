// The mod and the settings hooks read the same machine and send the same call: an agent runs on one model whichever of them is there.
// What Claude Code runs for a call is worked out here from its docs (sub-agents.md, Choose a model). Forks and exact versions are left out, since
// GUIDE.md says how the paths differ there.
import assert from 'node:assert/strict'
import { writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { random } from './cases.ts'
import { hooksOn } from './disk.ts'
import { play } from './play.ts'

const { answer } = await import('../../plugins/model-router/classic/events.ts')
type Dict = Record<string, any>
const NAMES = ['haiku', 'sonnet', 'opus', 'fable']
const IDS: Dict = { haiku: 'claude-haiku-5-5', sonnet: 'claude-sonnet-5-6', opus: 'claude-opus-5-6', fable: 'claude-fable-5-2' }

/** One made machine and call: the options, a variable, both override files, an agent's file, the lists, and what the call names. */
function made(next: () => number): Dict {
  const one = <T>(pool: readonly T[]): T => pool[Math.floor(next() * pool.length)]!
  const maybe = (p: number, key: string, value: unknown): Dict => (next() < p ? { [key]: value } : {})
  const rule = (): Dict => one<Dict>([{ model: one(NAMES) }, { level: one(['lookup', 'standard', 'complex', 'hardest', 'frontier']) }, { route: false }])
  const agent = one(['general-purpose', 'Explore', 'mine', 'theirs'])
  const list = (): string[] => { const closed = one(NAMES); return NAMES.filter(name => name !== closed) }
  return {
    agent, session: one(NAMES), call: maybe(0.45, 'model', one(NAMES)), own: maybe(0.6, 'model', one([...NAMES, 'inherit'])),
    options: { ...maybe(0.4, 'max_tier', one(NAMES)), ...maybe(0.25, 'min_tier', one(NAMES.slice(1))) },
    env: maybe(0.2, 'CLAUDE_CODE_SUBAGENT_MODEL', one(NAMES)),
    user: maybe(0.35, 'agents', { [agent]: rule() }), project: maybe(0.25, 'agents', { [agent]: rule() }),
    policy: { ...maybe(0.1, 'availableModels', list()), ...maybe(0.1, 'deniedModels', [one(NAMES)]) }, last: next() < 0.25 ? one(NAMES) : null,
  }
}

/** The model Claude Code runs a call on: the one it names, else its file's, else the variable's, which the built-in Explore doesn't take. A closed one gives way to the session's. */
function ranOn({ agent, session, own, env, policy }: Dict, sent: Dict): string {
  const open = (name?: string): string | undefined => (!name || name === 'inherit' ? undefined
    : (policy.availableModels && !policy.availableModels.includes(name)) || policy.deniedModels?.includes(name) ? session : name)
  const file = ['mine', 'theirs'].includes(agent) ? own.model : undefined
  const last = agent === 'Explore' ? (session === 'fable' ? open('opus') : session) : open(env.CLAUDE_CODE_SUBAGENT_MODEL)
  return IDS[open(sent.model) ?? (file === 'inherit' ? session : open(file)) ?? last ?? session]
}

/** What the call comes to on each path: the model of the agent's first request that may use a tool, or that it has none. */
async function outcomes(at: Dict): Promise<[mod: string, hooks: string]> {
  const { agent, session, own, options, env, user, project, policy, last } = at
  const file = (name: string): string => `---\nname: ${name}\ndescription: d\n${own.model ? `model: ${own.model}\n` : ''}---\nWork.\n`
  const s = await play({ options, env, model: IDS[session], isInteractive: true, settings: { policy }, files: { 'home/.claude/agents/mine.md': file('mine'), 'repo/.claude/agents/theirs.md': file('theirs'),
    'home/.claude/model-router.json': user, 'repo/.claude/model-router.json': project, 'managed/managed-settings.json': policy } })
  const offer = { mine: { source: 'userSettings', description: 'd' }, theirs: { source: 'projectSettings', description: 'd' } }[agent as string] ?? {}
  const calls = [...(last ? [{ model: last, description: 'Fix it' }] : []), { ...at.call, description: `${last ? 'Redo: ' : ''}Fix it` }]
  const path = join(s.base, 'main.jsonl')
  writeFileSync(path, '')
  const common = { session_id: 's1', cwd: join(s.base, 'repo'), prompt_id: 'p1', transcript_path: path, effort: { level: 'medium' } }
  const host = hooksOn(s.base, { env, options })
  let [mod, hooks] = ['', '']
  for (const [n, given] of calls.entries()) {
    const input: Dict = { subagent_type: agent, prompt: 'x', ...given }
    const ran = await s.agent(input, { runs: (sent: Dict) => ranOn(at, sent), kind: { offer } })
    mod = ran.deny !== undefined ? 'none' : String(ran.steps[0]?.model ?? 'none')
    const about = { ...common, tool_name: 'Agent', tool_use_id: `t${n}` }
    const out = (await answer('agent', { ...about, model: IDS[session], tool_input: input }, host) as Dict | null)?.hookSpecificOutput
    if (out?.permissionDecision === 'deny') { hooks = 'none'; continue }
    const sent = out?.updatedInput ?? input
    const inside = { ...common, agent_id: `a${n}`, agent_type: agent, model: ranOn(at, sent) }
    await answer('started', inside, host)
    hooks = (await answer('step', { ...inside, tool_name: 'Read', tool_use_id: `r${n}`, tool_input: {} }, host) as Dict | null)?.continue === false ? 'none' : inside.model
    const time = new Date().toISOString()
    const rows = [{ type: 'user', timestamp: time, message: { content: 'x' } }, { type: 'assistant', timestamp: time, requestedModel: inside.model, effort: 'medium', message: { model: inside.model, content: [{ type: 'text', text: 'done' }] } }]
    writeFileSync(join(s.base, `${n}.jsonl`), rows.map(row => JSON.stringify(row)).join('\n'))
    await answer('stopped', { ...inside, agent_transcript_path: join(s.base, `${n}.jsonl`), last_assistant_message: 'done', background_tasks: [] }, host)
    await answer('answered', { ...about, tool_input: sent, tool_response: { status: 'completed', agentId: `a${n}`, agentType: agent, resolvedModel: inside.model, content: [] } }, host)
  }
  return [mod, hooks]
}

test('an agent runs on the same model with the mod and with the settings hooks', async () => {
  const next = random(1)
  const told: string[] = []
  for (let n = 0; n < Number(process.env.SWEEP ?? 80); n++) {
    const at = made(next)
    const [mod, hooks] = await outcomes(at)
    // A limit holds each request of an agent that the user's rule leaves alone with the mod only, as GUIDE.md says of where mods are blocked.
    if (mod !== hooks && at.user.agents?.[at.agent]?.route !== false) told.push(`${mod} with the mod and ${hooks} with the hooks: ${JSON.stringify(at)}`)
  }
  assert.deepEqual(told, [])
})
