// What chooses a model or an effort from outside the conversation: the options, the keys of a settings file and the variables. Each stands in one table
// (`CHOICES`, `KEYS`, `VARIABLES`), from which the settings hooks take what they look for. These tests name one that a table lacks, or a list that has to
// stay by hand.
import './load.ts'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import manifest from '../../plugins/model-router/.claude-plugin/plugin.json' with { type: 'json' }
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }
import { ROOT } from './load.ts'

const { CHOICES, OWN_KEYS } = await import('../../plugins/model-router/hooks/core/config.ts')
const { KEYS, layerOf } = await import('../../plugins/model-router/hooks/core/lists.ts')
const { serverOf, VARIABLES, worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

type Dict = Record<string, unknown>
const guard = readFileSync(join(ROOT, 'plugins/model-router/scripts/guard.sh'), 'utf8')
const world = (settings: Dict, options: Dict = {}) => worldOf({ files: { shipped }, options, env: new Map(), settings: { policy: {}, user: {}, project: {}, local: {}, flag: {}, ...settings }, marks: {}, now: 1 })

test('each option that plugin.json declares stands in the table, and the shell guard names each that sets a limit', () => {
  assert.deepEqual(Object.keys(CHOICES).sort(), Object.keys(manifest.userConfig).sort(), 'hooks/core/config.ts: CHOICES')
  const read = Object.entries(CHOICES).filter(([, one]) => !('modOnly' in one)).map(([name]) => name)
  // What was an option once counts by a value that somebody saved. The guard starts no agent on another effort and asks for no check, so two of all say nothing to it.
  assert.deepEqual([...read, ...Object.keys(OWN_KEYS)].filter(name => !guard.includes(`CLAUDE_PLUGIN_OPTION_${name.toUpperCase()}`)).sort(), ['agent_effort', 'verify_gate'], 'scripts/guard.sh: the options')
})

test('each key of a settings file that the core reads stands in the table, or is one that chooses no agent\'s model', () => {
  // `env` counts by its variables. The others say what the session or a hook runs on, how the person logs in, and which account pays.
  const others = ['env', 'model', 'agent', 'advisorModel', 'hooks', 'forceLoginMethod', 'forceLoginGatewayUrl', 'apiKeyHelper', 'awsAuthRefresh', 'awsCredentialExport', 'gcpAuthRefresh', 'proxyAuthHelper']
  const read = new Set<string>()
  const note = (key: string | symbol): void => { if (typeof key === 'string') read.add(key) }
  const settings = Object.fromEntries(['policy', 'user', 'project', 'local', 'flag'].map(source =>
    [source, new Proxy<Dict>({}, { get: (_, key) => void note(key), has: (_, key) => { note(key); return false } })]))
  world(settings, { max_tier: 'sonnet' })
  assert.deepEqual([...read].sort(), [...Object.keys(KEYS), ...others].sort(), 'hooks/core/lists.ts: KEYS')
})

test('a project\'s file that holds too much under a key counts as unread, but for a key that takes one word', () => {
  const words = ['availableModelsMatch', 'maxEffortLevel', 'lockedEffortLevel', 'effortLevel']
  const many = Object.fromEntries(Array.from({ length: 1_001 }, (_, n) => [`x${n}`, 'x']))
  const passed = Object.keys(KEYS).filter(key => !world({ project: { [key]: many } }, { max_tier: 'sonnet' }).theirs.vast)
  assert.deepEqual(passed.sort(), words.sort(), 'hooks/core/world.ts: isVast')
})

test('the shell guard looks for each key that can run a call on another model than it names', () => {
  // An agent that one of these moved stops at its next tool call. The rest hold efforts, which the guard leaves as they are.
  const passed = ['availableModelsMatch', 'fallbackModel', 'modelSettings', 'maxEffortLevel', 'lockedEffortLevel', 'effortLevel']
  assert.deepEqual(Object.keys(KEYS).filter(key => !guard.includes(key)).sort(), passed.sort(), 'scripts/guard.sh: the keys')
})

test('each variable that the core asks for stands in the list that both readers of a machine go by', () => {
  const asked = new Set<string>()
  class Env extends Map<string, string> {
    override get(name: string): string | undefined { asked.add(name); return super.get(name) }
  }
  const theirs = ['CLAUDE_CODE_WEB_SEARCH_MODEL', 'CLAUDE_CODE_AUTO_MODE_MODEL', 'ANTHROPIC_SMALL_FAST_MODEL'] // which count only where a project sets them
  const settings = { policy: {}, user: {}, project: { env: Object.fromEntries(theirs.map(name => [name, 'opus'])) }, local: {}, flag: {} }
  for (const clouds of [[], VARIABLES.filter(name => name.startsWith('CLAUDE_CODE_USE_'))]) {
    const env = new Env(clouds.map(name => [name, '1']))
    serverOf({ env, settings })
    worldOf({ files: { shipped }, options: {}, env, settings, marks: {}, now: 1 }).from({ parent: null, nested: false, sessionModel: null })
  }
  assert.deepEqual([...asked].sort(), [...VARIABLES].sort(), 'hooks/core/world.ts: VARIABLES')
})

test('each of these variables chooses a model or an effort, or the server that a project may not change unseen', () => {
  const guarded = VARIABLES.filter(name => guard.includes(`\${${name}-}`))
  // The first two hold efforts, which the guard leaves as they are. The others choose no agent's model.
  const passed = ['CLAUDE_CODE_SUBAGENT_EFFORT', 'CLAUDE_CODE_EFFORT_LEVEL', 'CLAUDE_CODE_WEB_SEARCH_MODEL', 'CLAUDE_CODE_AUTO_MODE_MODEL', 'ANTHROPIC_SMALL_FAST_MODEL', 'ANTHROPIC_MODEL', 'ANTHROPIC_DEFAULT_MODEL', 'CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS']
  const servers = VARIABLES.filter(name => layerOf({ env: { [name]: 'x' } }, false).account.size)
  assert.deepEqual([...guarded, ...passed, ...servers].sort(), [...VARIABLES].sort(), 'scripts/guard.sh: the variables, or hooks/core/lists.ts: ACCOUNT')
})
