// What the mod reads of a machine through Claude Code, and what it keeps between sessions.
import assert from 'node:assert/strict'
import { symlinkSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import { host } from './host.ts'

const { definitionFor } = await import('../../plugins/model-router/hooks/adapters/agents.ts')
const { foldersOf, homes, nothingSeen, readMachine } = await import('../../plugins/model-router/hooks/adapters/machine.ts')
const { count, mark, marksIn, sweep, usageOf } = await import('../../plugins/model-router/hooks/adapters/storage.ts')
const { VARIABLES } = await import('../../plugins/model-router/hooks/core/world.ts')

const NOW = Date.parse('2026-12-23T12:00:00Z')
const agent = (name: string, more = '') => `---\nname: ${name}\ndescription: Does ${name}.\n${more}---\nBody.\n`
const offer = (source: string, name: string, plugin = 'engine') => ({ source, description: `Does ${name}.`, plugin })

test('every variable the router reads is read', async () => {
  const { $ } = host({ env: Object.fromEntries(VARIABLES.map(name => [name, `v-${name}`])) })
  const { env } = await readMachine($, nothingSeen(), {})
  assert.deepEqual([...env].sort(), VARIABLES.map(name => [name, `v-${name}`]).sort())
})

test('the nearest project file is used, up to the repository\'s root', async () => {
  const files = { 'repo/.claude/model-router.json': { schema: 1 }, 'home/.claude/model-router.json': { agents: {} } }
  const read = async (more: object = {}) => (await readMachine(host({ files, at: 'repo/a/b', ...more }).$, nothingSeen(), {})).files
  assert.deepEqual((await read()).project, { schema: 1 })
  assert.deepEqual((await read()).user, { agents: {} })
  assert.deepEqual((await read({ files: { ...files, 'repo/a/.claude/model-router.json': { schema: 2 } } })).project, { schema: 2 })
  assert.equal((await read({ theirs: true })).project, undefined, 'a repository Git takes for another user\'s')
  assert.equal((await read({ git: false })).project, undefined)
  assert.deepEqual((await read({ files: { 'repo/a/b/.claude/model-router.json': 'not JSON' } })).project, {})
})

test('a session started in the home folder has the user\'s file alone', async () => {
  const { $ } = host({ files: { 'home/.claude/model-router.json': { agents: {} } }, at: 'home' })
  assert.deepEqual(Object.keys((await readMachine($, nothingSeen(), {})).files), ['shipped', 'user'])
})

test('a settings source that fails counts as unread, and a file is read again only once it changed', async () => {
  const { $, settings, reads, write } = host({ files: { 'home/.claude/model-router.json': { agents: {} } }, settings: { user: { model: 'opus' }, local: new Error('no') } })
  const seen = nothingSeen()
  assert.deepEqual(Object.keys((await readMachine($, seen, {})).settings).sort(), ['flag', 'policy', 'project', 'user'])
  const before = reads.length
  settings.local = {}
  assert.deepEqual(Object.keys((await readMachine($, seen, {})).settings).length, 5)
  assert.equal(reads.length, before)
  write('home/.claude/model-router.json', { agents: { scout: { model: 'haiku' } } })
  assert.deepEqual((await readMachine($, seen, {})).files.user, { agents: { scout: { model: 'haiku' } } })
})

test('the AWS profile\'s region is read only where Bedrock takes it from there', async () => {
  const files = { 'home/.aws/config': '[default]\nregion = us-east-1\n[profile eu]\nregion=eu-west-1 # near\n' }
  const region = async (env: Record<string, string>) => (await readMachine(host({ files, env }).$, nothingSeen(), {})).awsRegion
  assert.equal(await region({ CLAUDE_CODE_USE_BEDROCK: '1' }), 'us-east-1')
  assert.equal(await region({ CLAUDE_CODE_USE_BEDROCK: '1', AWS_PROFILE: 'eu' }), 'eu-west-1')
  assert.equal(await region({ CLAUDE_CODE_USE_BEDROCK: '1', AWS_PROFILE: 'none' }), '')
  assert.equal(await region({ CLAUDE_CODE_USE_BEDROCK: '1', AWS_REGION: 'us-west-2' }), undefined)
  assert.equal(await region({}), undefined)
})

test('an agent\'s file is the one its offer says', async () => {
  const { $, top, write } = host({ at: 'repo/pkg', files: {
    'repo/.claude/agents/deep/one.md': agent('one', 'model: opus\n'), 'repo/pkg/.claude/agents/two.md': agent('two', 'model: haiku\n'),
    'home/.claude/agents/one.md': agent('one', 'model: sonnet\n'), 'other.md': agent('three', 'model: haiku\n'),
    'cache/kit/1.0/agents/kin.md': agent('kin', 'model: opus\n'), 'cache/kit/1.0/extra/far.md': agent('far', 'model: haiku\n'),
    'cache/kit/1.0/.claude-plugin/plugin.json': { name: 'kit', agents: ['./extra/far.md'] } } })
  write('home/.claude/plugins/installed_plugins.json', { version: 2, plugins: { 'kit@market': [{ installPath: join(top, 'cache/kit/1.0') }] } })
  symlinkSync(join(top, 'other.md'), join(top, 'repo/.claude/agents/three.md'))
  const seen = nothingSeen()
  const model = async (name: string, from: ReturnType<typeof offer> | undefined) => {
    const found = await definitionFor($, seen, name, from)
    return found.unread ? 'unread' : found.model
  }
  assert.equal(await model('one', offer('projectSettings', 'one')), 'opus')
  assert.equal(await model('one', offer('userSettings', 'one')), 'sonnet')
  assert.equal(await model('two', offer('projectSettings', 'two')), 'haiku')
  assert.equal(await model('three', offer('projectSettings', 'three')), 'haiku', 'a linked file')
  assert.equal(await model('kit:kin', offer('plugin', 'kin', 'kit')), 'opus')
  assert.equal(await model('kit:far', offer('plugin', 'far', 'kit')), 'haiku')
  assert.equal(await model('one', { ...offer('projectSettings', 'one'), description: 'Older text.' }), 'unread')
  assert.equal(await model('one', offer('flagSettings', 'one')), 'unread')
  assert.equal(await model('one', undefined), 'unread')
  assert.equal(await model('general-purpose', offer('built-in', 'general-purpose')), null)
})

test('counts and marks made at once all land, from two sessions too', async () => {
  const { $ } = host()
  const other = { ...$ }
  await Promise.all(Array.from({ length: 12 }, (_, i) => count(i % 2 ? $ : other, NOW, day => ({ ...day, errors: day.errors + 1 }))))
  assert.equal((await usageOf($, NOW, 1))[0]![1].errors, 12)
  await mark($, marks => ({ ...marks, opus: { fails: 1 } }))
  assert.deepEqual(await marksIn($), { opus: { fails: 1 } })
})

test('a store that fails costs the count alone', async () => {
  const { $ } = host()
  $.store = { get: async () => { throw new Error('full') }, keys: async () => { throw new Error('full') } }
  await count($, NOW, day => ({ ...day, errors: 1 }))
  await sweep($, NOW)
  assert.deepEqual([await marksIn($), await usageOf($, NOW, 7)], [{}, []])
})

test('usage is kept by day and dropped after half a year', async () => {
  const { $ } = host()
  const DAY = 86_400_000
  for (const ago of [0, 6, 7, 200]) await count($, NOW - ago * DAY, day => ({ ...day, errors: 1 }))
  assert.deepEqual((await usageOf($, NOW, 7)).map(([day]) => day), ['2026-12-17', '2026-12-23'])
  await sweep($, NOW)
  assert.equal((await usageOf($, NOW, 365)).length, 3)
})

test('the folders follow the config folder and a linked worktree\'s main copy', async () => {
  const { $, top } = host({ at: 'tree/a', git: false, env: { CLAUDE_CONFIG_DIR: '/elsewhere/' } })
  assert.equal((await homes($)).config, '/elsewhere')
  $.vcs.detect = async () => ({ root: join(top, 'tree'), mainRoot: join(top, 'repo') })
  assert.deepEqual(await foldersOf($, nothingSeen(), ''), { root: join(top, 'tree/a'), near: [join(top, 'tree/a'), join(top, 'tree')], main: join(top, 'repo') })
})
