// What the mod reads of a machine through Claude Code, and what it keeps between sessions.
import assert from 'node:assert/strict'
import { symlinkSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import { host } from './host.ts'

const { definitionFor } = await import('../../plugins/model-router/hooks/mod/agents.ts')
const { foldersOf, homes, nothingSeen, readMachine, textOf, within } = await import('../../plugins/model-router/hooks/mod/machine.ts')
const { count, mark, marksIn, sweep, usageOf } = await import('../../plugins/model-router/hooks/mod/storage.ts')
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
  for (const ago of [6, 0, 7, 180, 181]) await count($, NOW - ago * DAY, day => ({ ...day, errors: 1 }))
  assert.deepEqual((await usageOf($, NOW, 7)).map(([day]) => day), ['2026-12-17', '2026-12-23'])
  await sweep($, NOW)
  assert.deepEqual((await usageOf($, NOW, 365)).map(([day]) => day), ['2026-06-26', '2026-12-16', '2026-12-17', '2026-12-23'])
})

test('the folders follow the config folder and a linked worktree\'s main copy', async () => {
  const { $, top } = host({ at: 'tree/a', git: false, env: { CLAUDE_CONFIG_DIR: '/elsewhere/' } })
  assert.equal((await homes($)).config, '/elsewhere')
  $.vcs.detect = async () => ({ root: join(top, 'tree'), mainRoot: join(top, 'repo') })
  assert.deepEqual(await foldersOf($, nothingSeen(), ''), { root: join(top, 'tree/a'), near: [join(top, 'tree/a'), join(top, 'tree')], main: join(top, 'repo') })
})

test('a wait ends when it settles, either way, or when its time is up', async () => {
  const { $ } = host()
  assert.equal(await within($, Promise.reject(new Error('no')), 10_000), true)
  assert.equal(await within($, new Promise(() => {}), 1), false)
  $.clock.after = () => { throw new Error('no clock') }
  assert.equal(await within($, Promise.resolve(), 1), true)
})

test('a settings source that hangs holds one call for its time, and none after it', async () => {
  const { $, settings } = host({ settings: { user: { model: 'opus' } } })
  const [read, after] = [$.settings.read, $.clock.after]
  let [asked, answer] = [0, (_: object) => {}]
  $.settings.read = (how: { source: string }) => (how.source !== 'local' ? read(how) : (asked++, new Promise<object>(resolve => { answer = resolve })))
  const waits: number[] = []
  $.clock.after = (ms: number, run: () => void) => (waits.push(ms), after(0, run))
  const seen = nothingSeen()
  assert.equal((await readMachine($, seen, {})).settings.local, undefined)
  assert.equal(waits[0], 2000)
  $.clock.after = () => ({ cancel: () => {} }) // no time limit ends a wait from here on
  assert.equal((await readMachine($, seen, {})).settings.local, undefined)
  assert.equal(asked, 1, 'asked again only once it answered')
  answer({ model: 'haiku' })
  await new Promise(setImmediate)
  settings.user = { model: 'sonnet' }
  const { settings: found } = await readMachine($, seen, {})
  assert.deepEqual([found.local, found.user, asked], [{ model: 'haiku' }, { model: 'sonnet' }, 2])
})

test('a source that takes a moment is waited for', async () => {
  const { $ } = host({ settings: { user: { model: 'opus' } } })
  const read = $.settings.read
  $.settings.read = async (how: object) => (await new Promise(resolve => setTimeout(resolve, 100)), read(how))
  assert.deepEqual((await readMachine($, nothingSeen(), {})).settings.user, { model: 'opus' })
})

test('a file past its limit is not read, and one read by its head is', async () => {
  const { $, top } = host({ files: { 'a.md': '12345', 'folder/b.md': '' } })
  const text = (path: string, how: object) => textOf($, nothingSeen(), join(top, path), how)
  assert.deepEqual([await text('a.md', { max: 5 }), await text('a.md', { max: 4 }), await text('a.md', { max: 4, head: 3 })], ['12345', null, '123'])
  assert.deepEqual([await text('folder', {}), await text('none.md', {})], [null, null])
  const project = async (size: number) => (await readMachine(host({ files: { 'repo/.claude/model-router.json': '{"schema":1}'.padEnd(size) } }).$, nothingSeen(), {})).files.project
  assert.deepEqual([await project(64 * 1024), await project(64 * 1024 + 1)], [{ schema: 1 }, {}])
  const { $: big } = host({ files: { 'home/.claude/model-router.json': '{"schema":1}'.padEnd(4 * 1024 * 1024 + 1) } })
  assert.deepEqual((await readMachine(big, nothingSeen(), {})).files.user, {})
})

test('a project folder that leads to the user\'s own files holds no project file', async () => {
  const { $, top } = host({ files: { 'home/.claude/model-router.json': { agents: {} } } })
  symlinkSync(join(top, 'home/.claude'), join(top, 'repo/.claude'))
  assert.deepEqual(Object.keys((await readMachine($, nothingSeen(), {})).files), ['shipped', 'user'])
})

test('a home folder kept in Git is no project, and links lead to the same folders', async () => {
  const { $, top } = host({ files: { 'home/sub/x': '', 'repo/a/x': '' }, at: 'home/sub' })
  symlinkSync(join(top, 'home'), join(top, 'me'))
  symlinkSync(join(top, 'repo'), join(top, 'link'))
  const near = async (at: string, root: string, home: string) => {
    $.session.root = async () => join(top, at)
    $.vcs.detect = async () => ({ root: join(top, root) })
    return (await foldersOf($, nothingSeen(), home && join(top, home))).near.map(folder => folder.slice(top.length + 1))
  }
  assert.deepEqual(await near('home/sub', 'home', 'home'), ['home/sub'])
  assert.deepEqual(await near('home/sub', 'home', 'me'), ['home/sub'])
  assert.deepEqual(await near('home/sub', 'home', ''), ['home/sub', 'home'])
  assert.deepEqual(await near('link/a', 'repo', 'home'), ['repo/a', 'repo'])
})

test('the folders are found once for each folder the session is in, and alone where Git can\'t be asked', async () => {
  const { $, top } = host({ files: { 'repo/a/x': '' }, at: 'repo/a' })
  const [detect, seen] = [$.vcs.detect, nothingSeen()]
  let asked = 0
  $.vcs.detect = (how: object) => (asked++, detect(how))
  for (const root of ['repo/a', 'repo/a', 'repo']) {
    $.session.root = async () => join(top, root)
    await foldersOf($, seen, '')
  }
  assert.equal(asked, 2)
  $.session.root = async () => join(top, 'repo/a')
  $.process.run = async () => { throw new Error('no git') }
  assert.deepEqual((await foldersOf($, nothingSeen(), '')).near, [join(top, 'repo/a')])
  $.vcs.detect = async () => { throw new Error('no') }
  assert.deepEqual(await foldersOf($, nothingSeen(), ''), { root: join(top, 'repo/a'), near: [join(top, 'repo/a')], main: null })
})

test('Windows paths and variable names are read as Windows writes them', async () => {
  const { $, variables } = host()
  Object.assign(variables, { HOME: '', USERPROFILE: 'C:\\Users\\me' })
  assert.deepEqual(await homes($), { home: 'C:/Users/me', config: 'C:/Users/me/.claude' })
  $.session.info = async () => ({ transcriptPath: '', platform: 'windows' })
  $.session.root = async () => 'C:\\link\\a'
  $.vcs.detect = async () => ({ root: 'C:\\work\\repo', mainRoot: 'C:\\work\\main' })
  $.fs.stat = async (path: string) => ({ kind: 'file', size: 0, mtimeMs: 0, realPath: path.replaceAll('/', '\\').replace('C:\\link', 'C:\\work\\repo') })
  $.fs.read = async (path: string) => (path.endsWith('models.json') ? '{}' : '{"schema":1}')
  assert.deepEqual(await foldersOf($, nothingSeen(), ''), { root: 'C:/link/a', near: ['C:/work/repo/a', 'C:/work/repo'], main: 'C:/work/main' })
  $.vcs.detect = async () => ({ root: 'C:\\work\\repo', mainRoot: 'C:\\work\\repo' })
  assert.equal((await foldersOf($, nothingSeen(), '')).main, null, 'the main copy itself')
  const { anyCase, folder } = await readMachine($, nothingSeen(), {})
  assert.deepEqual([anyCase, folder], [true, 'C:/link/a'])
  assert.equal((await readMachine(host().$, nothingSeen(), {})).anyCase, false)
  $.session.root = async () => 'C:\\Users\\me'
  $.vcs.detect = async () => null
  assert.deepEqual(Object.keys((await readMachine($, nothingSeen(), {})).files), ['shipped', 'user'], 'started in the home folder')
})

const deep = (levels: number) => `repo/.claude/agents/${'d/'.repeat(levels)}one.md`
const many = (count: number, folder: string) => Object.fromEntries(Array.from({ length: count }, (_, i) => [`repo/.claude/agents/${folder}/${i}.md`, 'x']))

test('an agent is looked for six folders down, among five hundred entries, and none is guessed at past that', async () => {
  const found = async (files: Record<string, string>) => {
    const { model, source, unread } = await definitionFor(host({ files }).$, nothingSeen(), 'one', offer('projectSettings', 'one'))
    return unread ? `unread, ${source}` : model
  }
  const own = { [deep(0)]: agent('one', 'model: opus\n') }
  assert.deepEqual([await found({ [deep(6)]: agent('one', 'model: opus\n') }), await found({ [deep(7)]: agent('one', 'model: opus\n') })], ['opus', 'unread, project'])
  assert.equal(await found({ ...own, 'repo/.claude/agents/one.txt': agent('one', 'model: haiku\n') }), 'opus', 'only Markdown files')
  assert.deepEqual([await found({ ...own, ...many(250, 'a'), ...many(247, 'b') }), await found({ ...own, ...many(250, 'a'), ...many(248, 'b') })], ['opus', 'unread, project'])
  const texts = Object.fromEntries(Array.from({ length: 500 }, (_, i) => [`repo/.claude/agents/${i}.txt`, '']))
  assert.equal(await found({ ...own, ...texts }), 'unread, project')
  delete texts['repo/.claude/agents/0.txt']
  assert.equal(await found({ ...own, ...texts }), 'opus')
  const theirs = Object.fromEntries(Array.from({ length: 501 }, (_, i) => [`home/.claude/agents/a/${i}.md`, 'x']))
  assert.equal((await definitionFor(host({ files: theirs }).$, nothingSeen(), 'one', offer('userSettings', 'one'))).source, 'user', 'still the user\'s own')
})

test('links that lead back to their own folder end the search after five hundred entries', async () => {
  const { $, top } = host({ files: { [deep(0)]: agent('one', 'model: opus\n') } })
  for (let i = 0; i < 6; i++) symlinkSync('.', join(top, `repo/.claude/agents/l${i}`))
  let listings = 0
  const { list } = $.fs
  $.fs.list = (path: string) => { listings++; return list(path) }
  assert.equal((await definitionFor($, nothingSeen(), 'one', offer('projectSettings', 'one'))).unread, true)
  assert.ok(listings <= 500, `${listings} listings`)
})

test('two calls that read the settings at the same moment both have them', async () => {
  const { $ } = host({ settings: { user: { model: 'opus' } } })
  const { read } = $.settings
  $.settings.read = async (from: { source: string }) => { await new Promise(done => setTimeout(done, 5)); return read(from) }
  const seen = nothingSeen()
  const both = await Promise.all([readMachine($, seen, {}), readMachine($, seen, {})])
  assert.deepEqual(both.map(({ settings }) => settings.user), [{ model: 'opus' }, { model: 'opus' }])
})

test('a plugin\'s agents come from its own folder and the files its manifest names inside it', async () => {
  const { $, top, write } = host({ files: {
    'kit/agents/kin.md': agent('kin', 'model: opus\n'), 'kit/extra/far.md': agent('far', 'model: haiku\n'), 'out.md': agent('out', 'model: fable\n'),
    'kit/.claude-plugin/plugin.json': { agents: [5, './extra/far.md', '../out.md'] } } })
  write('home/.claude/plugins/installed_plugins.json', { plugins: { 'kit@market': [{ installPath: 5 }, { installPath: join(top, 'kit') }] } })
  const model = async (name: string) => (await definitionFor($, nothingSeen(), `kit:${name}`, offer('plugin', name, 'kit'))).model ?? 'unread'
  assert.deepEqual([await model('kin'), await model('far'), await model('out')], ['opus', 'haiku', 'unread'])
  const own = await definitionFor($, nothingSeen(), 'model-router:scout', { source: 'plugin', description: null, plugin: 'model-router' })
  assert.deepEqual([own.model, own.effort], ['haiku', 'medium'])
  write('home/.claude/plugins/installed_plugins.json', { plugins: null })
  assert.deepEqual(await definitionFor($, nothingSeen(), 'kit:kin', offer('plugin', 'kin', 'kit')), { source: 'plugin', name: 'kit:kin', unread: true })
})

test('a linked worktree also has the agents of its main copy', async () => {
  const { $, top } = host({ at: 'tree', files: { 'repo/.claude/agents/one.md': agent('one', 'model: haiku\n') } })
  $.vcs.detect = async () => ({ root: join(top, 'tree'), mainRoot: join(top, 'repo') })
  assert.equal((await definitionFor($, nothingSeen(), 'one', offer('projectSettings', 'one'))).model, 'haiku')
})

test('a write that other sessions keep beating is tried five times', async () => {
  const { $, store } = host()
  const landed = async (lost: number) => {
    let left = lost
    $.store = { ...store, set: async (...args: Parameters<typeof store.set>) => (left-- > 0 ? { isSet: false, version: 0 } : store.set(...args)) }
    await mark($, marks => ({ ...marks, [`lost${lost}`]: {} }))
    return `lost${lost}` in await marksIn($)
  }
  assert.deepEqual([await landed(4), await landed(5)], [true, false])
})
