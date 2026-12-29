// Each call through the settings hooks and through the core directly. It stands apart from classic.test.ts, since both take long and Node.js runs files side by side.
import assert from 'node:assert/strict'
import { execFile } from 'node:child_process'
import { readdirSync, readFileSync, rmSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { PLUGIN } from './disk.ts'
import { builtFile, callRow, chain, machine, NOW } from './hooked.ts'
import type { Dict } from './hooked.ts'

const HOOKS = '../../plugins/model-router/hooks'
const { rewritten, routed } = await import(`${HOOKS}/../classic/calls.ts`)
const { answer } = await import(`${HOOKS}/../classic/events.ts`)
const { definitionOf } = await import(`${HOOKS}/core/agents.ts`)
const { unseen } = await import(`${HOOKS}/core/claude.ts`)
const { taskOf } = await import(`${HOOKS}/core/call.ts`)
const { Setup } = await import(`${HOOKS}/core/setup.ts`)
const { serverOf, worldOf } = await import(`${HOOKS}/core/world.ts`)

// The same calls through the settings hooks and through the core directly: each call below on each machine below, and one call in each
// `BUILT` through the built file in a process of its own.
const BUILT = 9
const FULL = { opus: 'claude-opus-5-6', sonnet: 'claude-sonnet-5-6', haiku: 'claude-haiku-5-5' }
type Machines = Record<string, { options?: Dict; env?: Dict; user?: Dict; project?: Dict; policy?: Dict; mine?: Dict; theirs?: Dict; local?: Dict; down?: string[]; switched?: string
  moves?: Dict; pins?: Dict }> // what a name runs as here, where that is another family
const MACHINES: Machines = {
  'nothing set': {},
  'a cap': { options: { max_tier: 'sonnet' } },
  'a cap on the weakest': { options: { max_tier: ' Haiku ' } },
  'a floor': { options: { min_tier: 'opus' } },
  'a cap and a floor': { options: { max_tier: 'opus', min_tier: 'sonnet' } },
  'a cap under the floor': { options: { max_tier: 'sonnet', min_tier: 'fable' } },
  'routing off': { options: { routing_mode: 'off', max_tier: 'haiku' } },
  'routing off in this session': { switched: 'off', options: { max_tier: 'haiku' } },
  'routing on in this session': { switched: 'auto', options: { routing_mode: 'off' } },
  'a version listed': { policy: { availableModels: ['claude-opus-5-5', 'haiku'] } },
  'only stronger models listed': { policy: { availableModels: ['opus'] }, options: { max_tier: 'sonnet' } },
  'nothing listed': { policy: { availableModels: [] } },
  'a family denied': { policy: { deniedModels: ['sonnet', 'claude-opus-5-6'] } },
  'lists of three files': { mine: { availableModels: ['haiku'] }, theirs: { availableModels: ['sonnet'] }, local: { availableModels: ['claude-fable-5-2'] } },
  'an override of the person\'s': { mine: { modelOverrides: { [FULL.sonnet]: FULL.opus } }, options: { max_tier: 'sonnet' }, moves: { sonnet: 'opus' } },
  'an override of the project\'s': { theirs: { modelOverrides: { [FULL.haiku]: FULL.opus } }, options: { max_tier: 'sonnet' }, moves: { haiku: 'opus' } },
  'a pin of the person\'s': { env: { ANTHROPIC_DEFAULT_SONNET_MODEL: FULL.opus }, options: { max_tier: 'sonnet' }, pins: { sonnet: 'opus' } },
  'a pin of the project\'s': { env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-fable-5-2' }, theirs: { env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-fable-5-2' } }, options: { max_tier: 'opus' }, pins: { haiku: 'fable' } },
  'a pin on a deployment': { env: { ANTHROPIC_DEFAULT_OPUS_MODEL: 'team-large' } },
  'a model for every subagent': { env: { CLAUDE_CODE_SUBAGENT_MODEL: FULL.opus } },
  'the project\'s model for every subagent': { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' }, local: { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'opus' } }, mine: { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'haiku' } }, options: { max_tier: 'sonnet' } },
  'a forced model': { env: { CLAUDE_CODE_SUBAGENT_MODEL_FORCE: '1', CLAUDE_CODE_SUBAGENT_MODEL: 'fable' } },
  'all of the session\'s effort': { options: { agent_effort: 'session' } },
  'at most medium of it': { options: { agent_effort: 'medium' } },
  'an effort for every subagent': { env: { CLAUDE_CODE_SUBAGENT_EFFORT: 'low' } },
  'the project\'s effort for every subagent': { env: { CLAUDE_CODE_SUBAGENT_EFFORT: 'low' }, theirs: { env: { CLAUDE_CODE_SUBAGENT_EFFORT: 'low' } } },
  'efforts in the settings': { policy: { maxEffortLevel: 'medium' }, theirs: { effortLevel: 'high' }, mine: { modelSettings: { opus: { effortLevel: 'xhigh' } } } },
  'a model that fails': { down: ['sonnet'] },
  'all inside the cap fail': { down: ['haiku', 'sonnet'], options: { max_tier: 'sonnet' } },
  'the person\'s own table': { user: { models: { titan: { strength: 5, cost: 5 }, opus: { cost: 9 } }, levels: { standard: { needs: 3 } }, unnamed: { needs: 1, effort: 'high' } } },
  'the project\'s own table': { project: { models: { sonnet: { strength: 9 }, small: { strength: 0.5, cost: 0.1 } }, levels: { lookup: { needs: 2, effort: 'high' } } }, options: { max_tier: 'opus' } },
}
/** The agent files, in the person's folder or, for `their-`, the project's. */
const AGENTS: Dict = {
  plain: {}, reader: { tools: 'Read, Grep' }, strong: { model: 'opus' }, exact: { model: FULL.opus }, same: { model: 'inherit', effort: 'low' }, odd: { model: '[a, b]' }, unknown: { model: 'team-model' },
  'their-strong': { model: 'fable', effort: 'xhigh' }, 'their-plain': { memory: 'project', tools: 'Read' },
}
const CALLS: { agent: string; model?: unknown; effort?: string; description?: string; from?: string; level?: string; nested?: string; asked?: string[]; turn?: string; last?: Dict }[] = [
  ...['general-purpose', 'Explore', 'fork', 'model-router:scout', 'model-router:architect', 'nowhere', ...Object.keys(AGENTS)].map(agent => ({ agent })),
  { agent: 'general-purpose', model: 'haiku' }, { agent: 'general-purpose', model: 'opus', effort: 'max' }, { agent: 'plain', model: 'claude-opus-5-5' }, { agent: 'reader', model: 'best' },
  { agent: 'their-strong', model: 'sonnet' }, { agent: 'general-purpose', model: 'team-model' }, { agent: 'plain', model: 7 }, { agent: 'plain', effort: 'xhigh' },
  { agent: 'plain', from: 'claude-haiku-5-5' }, { agent: 'strong', from: 'claude-sonnet-5-6', level: 'max' }, { agent: 'plain', from: 'claude-opus-5-6[1m]' }, { agent: 'plain', level: 'xhigh' }, { agent: 'strong', level: 'max' }, { agent: 'plain', level: 'xhigh', turn: 'xhigh' }, { agent: 'plain', level: 'max', nested: FULL.opus }, { agent: 'same', from: 'team-model' },
  { agent: 'plain', model: 'opus', nested: 'claude-haiku-5-5' }, { agent: 'same', nested: 'claude-sonnet-5-6' }, { agent: 'plain', asked: ['fable'] }, { agent: 'plain', turn: 'low' },
  { agent: 'plain', description: 'Redo: Fix it', last: { level: 'standard', model: 'sonnet', effort: 'medium' } }, { agent: 'plain', description: 'Redo: Fix it', last: { level: 'frontier', model: 'fable', effort: 'xhigh' } },
  { agent: 'reader', model: 'haiku', description: 'Redo: Fix it', last: { level: 'lookup', model: 'haiku', effort: 'medium' } }, { agent: 'plain', description: 'Redo: Fix it' },
]
const RANK: Dict = { haiku: 1, sonnet: 2, opus: 3, fable: 4 }

test('each call on each machine gets the answer the core gives it, inside the person\'s cap', async () => {
  const counts = { denied: 0, rewritten: 0, left: 0, built: 0 }
  const script = await builtFile()
  const text = (name: string) => `---\n${Object.entries({ name, description: 'Does it.', ...AGENTS[name] }).map(pair => pair.join(': ')).join('\n')}\n---\nBody.\n`
  const own = readdirSync(join(PLUGIN, 'agents')).map(name => ({ path: name, text: readFileSync(join(PLUGIN, 'agents', name), 'utf8') }))
  const isTheirs = (name: string) => name.startsWith('their-')
  const definition = (agent: string) => agent === 'fork' ? null : agent === 'nowhere' ? { ...unseen(agent), source: 'user' } : agent.startsWith('model-router:') ? definitionOf(agent, { source: 'plugin', description: null }, own)
    : agent in AGENTS ? definitionOf(agent, { source: isTheirs(agent) ? 'projectSettings' : 'userSettings', description: null }, [{ path: 'it.md', text: text(agent) }])
      : { source: 'builtin', name: agent, model: null, effort: null }

  let n = 0
  for (const [name, { options = {}, env = {}, user, project, policy = {}, mine = {}, theirs = {}, local = {}, down = [], switched = null, moves = {}, pins = {} }] of Object.entries(MACHINES)) {
    const m = machine({ env, options, files: {
      ...(user ? { 'home/.claude/model-router.json': user } : {}), ...(project ? { 'repo/.claude/model-router.json': project } : {}), 'managed/managed-settings.json': policy,
      'home/.claude/settings.json': mine, 'repo/.claude/settings.json': theirs, 'repo/.claude/settings.local.json': local,
      ...Object.fromEntries(Object.keys(AGENTS).map(agent => [`${isTheirs(agent) ? 'repo' : 'home'}/.claude/agents/${agent}.md`, text(agent)])),
    } })
    const marks = Object.fromEntries(down.map(family => [family, { until: NOW + 3_600_000 }]))
    const shipped = JSON.parse(readFileSync(join(PLUGIN, 'config/models.json'), 'utf8'))
    const world = worldOf({ files: { shipped, ...(user ? { user } : {}), ...(project ? { project } : {}) }, options, env: new Map(Object.entries(env)),
      settings: { policy, user: mine, project: theirs, local }, switched, marks, now: NOW })
    const transcriptPath = m.write('main.jsonl', chain([{ type: 'user', promptId: 'p1', message: { content: 'go' } }, callRow('t1')]))
    for (const { agent, model, effort, description = 'Fix it', from = FULL.opus, level = 'high', nested, asked = [], turn, last = null } of CALLS) {
      const toolInput = { description, prompt: 'x', subagent_type: agent, ...(model === undefined ? {} : { model }), ...(effort ? { effort } : {}) }
      const setup = new Setup({ ...world.from({ parent: nested ?? from, nested: !!nested, sessionModel: from }), isAliasOnly: true })
      const wanted = routed(setup, { agent, toolInput, definition: definition(agent), kind: 'subagent', sessionEffort: nested ? null : level, spawnerEffort: nested ? level : null,
        turnEffort: turn ?? null, isUnchosen: !nested && !turn, asked, last, ...world.around })
      const updated = rewritten(setup, wanted)
      const { deny, note } = wanted.answer ?? {}
      const want = world.options.mode === 'off' ? null : deny !== undefined ? { permissionDecision: 'deny', permissionDecisionReason: deny }
        : updated ? { updatedInput: updated } : null

      m.write('home/.claude/plugins/data/model-router-x/health.json', { marks: { [serverOf({ env: new Map(Object.entries(env)), settings: { policy, user: mine } })]: marks }, told: NOW })
      m.write('home/.claude/plugins/data/model-router-x/sessions/s1.json', { model: from, turn: turn ? { prompt: 'p1', effort: turn } : null,
        book: { switched, asked, runs: { out: {}, done: last ? { [taskOf(agent, toolInput)]: { ...last, at: NOW - 1000 } } : {} } } })
      const input = { session_id: 's1', cwd: join(m.root, 'repo'), transcript_path: transcriptPath, prompt_id: 'p1', tool_use_id: 't1', tool_name: 'Agent', tool_input: toolInput, model: nested ?? from, effort: { level },
        ...(nested ? { agent_id: 'a1' } : {}) }
      const isBuilt = n++ % BUILT === 0
      const got = isBuilt ? await new Promise<Dict | null>((done, fail) => execFile('node', [script, 'agent'], { env: { PATH: process.env.PATH, HOME: m.host.home, MANAGED: m.host.managed, ...m.host.env } },
        (error, out, err) => (error ? fail(new Error(err)) : done(out ? JSON.parse(out) : null))).stdin!.end(JSON.stringify(input))) : await answer('agent', input, m.host, NOW)
      const at = `${name}: ${JSON.stringify(toolInput)}${isBuilt ? ', built' : ''}`
      assert.deepEqual(got, want && { hookSpecificOutput: { hookEventName: 'PreToolUse', ...JSON.parse(JSON.stringify(want)) } }, at)
      if (world.options.mode !== 'off') assert.equal(m.session().sent.t1?.note, deny === undefined ? note ?? undefined : undefined, `${at}: what waits for its result`)
      counts[!want ? 'left' : deny !== undefined ? 'denied' : 'rewritten']++
      if (isBuilt) counts.built++

      // Without the core: only an alias is written, and what starts is a model inside the cap.
      if (updated && updated.model !== model) assert.ok(updated.model === undefined || updated.model in RANK || updated.model === 'titan', at)
      const cap = String(options.max_tier ?? '').trim().toLowerCase()
      if (!cap || world.options.mode === 'off' || deny !== undefined || agent === 'fork') continue
      const runs = String((updated ?? toolInput).model ?? nested ?? from).replace('best', 'opus') // with no model on its conversation's, where the lists close the rest
      const family = Object.keys(RANK).find(one => runs.includes(one))
      // A pin moves no alias of the family its conversation runs on.
      assert.ok(family && RANK[moves[family] ?? (!(nested ?? from).includes(family) && pins[family] || family)] <= RANK[cap], `${at} runs on ${runs}`)
    }
    rmSync(m.root, { recursive: true, force: true })
  }
  assert.equal(n, Object.keys(MACHINES).length * CALLS.length)
  assert.ok(Object.values(counts).every(count => count > 30), JSON.stringify(counts))
})
