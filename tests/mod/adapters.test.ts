// What the mod reads of a machine through Claude Code, and what it keeps between sessions.
import assert from 'node:assert/strict'
import { chmodSync, symlinkSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import './load.ts'
import { host, table } from './host.ts'

const { definitionFor } = await import('../../plugins/model-router/hooks/mod/agents.ts')
const { begin, look, loopOf } = await import('../../plugins/model-router/hooks/mod/live.ts')
const { keepCounted } = await import('../../plugins/model-router/hooks/mod/ends.ts')
const { foldersOf, homes, nothingSeen, readMachine, textOf } = await import('../../plugins/model-router/hooks/mod/machine.ts')
const { count, keepOpen, mark, marksIn, openIn, sweep, usageOf, written } = await import('../../plugins/model-router/hooks/mod/storage.ts')
const { NO_AGENT } = await import('../../plugins/model-router/hooks/core/usage.ts')
const { slashed, VARIABLES } = await import('../../plugins/model-router/hooks/core/world.ts')

const NOW = Date.parse('2026-12-23T12:00:00') // noon wherever this runs, since a day of use is the person's own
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
  assert.deepEqual((await read({ files: { 'repo/a/b/.claude/model-router.json': 'not JSON' } })).project, null)
})

test('no more of a file is read than counts, whatever size Claude Code tells for it', async () => {
  const { $ } = host({ files: { 'repo/.claude/model-router.json': `{}${' '.repeat(70_000)}` } })
  const [{ stat, read }, asked] = [$.fs, [] as unknown[]]
  Object.assign($.fs, { stat: async (...how: unknown[]) => ({ ...await stat(...how), size: 0 }), read: async (path: string, range?: { length: number }) => { asked.push(range?.length); return read(path, range) } })
  assert.equal((await readMachine($, nothingSeen(), {})).files.project, null)
  assert.deepEqual(asked.filter(length => length === undefined).length, 1, 'only of its own list of models, which comes with the mod')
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
  settings.user = new Error('no')
  assert.equal((await readMachine($, seen, {})).settings.user, undefined, 'also one that was read before')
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
  assert.equal(await model('kit:kin', offer('plugin', 'kin', 'kit@market')), 'opus')
  assert.equal(await model('kit:far', offer('plugin', 'far', 'kit@market')), 'haiku')
  assert.equal(await model('one', { ...offer('projectSettings', 'one'), description: 'Older text.' }), 'unread')
  assert.equal(await model('one', offer('flagSettings', 'one')), 'unread')
  assert.equal(await model('one', undefined), 'unread')
  assert.equal(await model('general-purpose', offer('built-in', 'general-purpose')), null)
})

test('one file that can\'t be read is passed over, as Claude Code does, and leaves the agents beside it their model', { skip: process.platform === 'win32' || process.getuid?.() === 0 }, async () => {
  for (const [folder, source] of [['home', 'userSettings'], ['repo', 'projectSettings']] as const) {
    const { $, top } = host({ files: { [`${folder}/.claude/agents/one.md`]: agent('one', 'model: sonnet\n'), [`${folder}/.claude/agents/locked.md`]: agent('locked') } })
    chmodSync(join(top, `${folder}/.claude/agents/locked.md`), 0)
    assert.equal((await definitionFor($, nothingSeen(), 'one', offer(source, 'one'))).model, 'sonnet')
    assert.equal((await definitionFor($, nothingSeen(), 'locked', offer(source, 'locked'))).unread, true)
  }
})

test('counts and marks made at once all land, from two sessions too', async () => {
  const { $ } = host()
  const other = { ...$ }
  await Promise.all(Array.from({ length: 12 }, (_, i) => count(i % 2 ? $ : other, NOW, day => ({ ...day, errors: day.errors + 1 }))))
  assert.equal((await usageOf($, NOW, 1))[0]![1].errors, 12)
  await Promise.all(['a:1', 'b:2', 'a:1'].map((server, i) => mark(i ? $ : other, server, marks => ({ ...marks, opus: { fails: (marks.opus?.fails ?? 0) + 1 } }))))
  assert.deepEqual(await marksIn($), { 'a:1': { opus: { fails: 2 } }, 'b:2': { opus: { fails: 1 } } })
})

test('changes that wait behind a write go out as one, again where another session wrote first, and not after an error', async () => {
  const { $, store } = host()
  await count($, NOW, day => ({ ...day }))
  let [writes, busy, isBroken] = [0, 3, false]
  $.store = { ...store, set: async (...args: [string, unknown, any]) => {
    writes++
    if (isBroken) throw new Error('EIO')
    if (busy-- > 0) await store.set(args[0], await store.get(args[0]))
    return store.set(...args)
  } }
  for (let n = 0; n < 40; n++) void count($, NOW, day => ({ ...day, errors: day.errors + 1 }))
  await written()
  assert.equal((await usageOf($, NOW, 1))[0]![1].errors, 40)
  assert.equal(writes, 4)
  isBroken = true
  await count($, NOW, day => ({ ...day, errors: 0 }))
  assert.equal(writes, 5)
})

test('a store that fails costs the count alone', async () => {
  const { $ } = host()
  $.store = { get: async () => { throw new Error('full') }, keys: async () => { throw new Error('full') } }
  await count($, NOW, day => ({ ...day, errors: 1 }))
  await sweep($, NOW)
  assert.deepEqual(await marksIn($), {})
  await assert.rejects(usageOf($, NOW, 7), /full/, 'who asks for the usage hears of it')
})

test('what is damaged in a record counts for nothing and is written over, and the rest stands', async () => {
  const { $, store } = host()
  await count($, NOW, day => ({ ...day, errors: 1 }))
  const key = (await store.keys())[0]!
  const whole = await store.get(key) as object
  const { noPrice: _, ...lacks } = whole as { noPrice: unknown }
  const [row, counts] = [{ ...NO_AGENT, calls: 2 }, { opus: 1 }]
  const damages = { opus: 1, haiku: {}, sonnet: '2', fable: null }
  await store.set(key, { ...whole, runs: damages, tokens: damages, redos: damages, agents: { Explore: { ...row, levels: damages, efforts: damages, ranOn: damages } } })
  assert.deepEqual((await usageOf($, NOW, 1))[0]![1], { ...whole, runs: counts, tokens: counts, redos: counts, agents: { Explore: { ...row, levels: counts, efforts: counts, ranOn: counts } } })
  const cases: [unknown, number][] = [[5, 0], ['x', 0], [[], 0], [{}, 0], [{ ...whole, agents: null }, 1], [{ ...whole, agents: [] }, 1], [lacks, 1]]
  for (const [damaged, errors] of cases) {
    await store.set(key, damaged)
    assert.deepEqual((await usageOf($, NOW, 1))[0]![1], { ...whole, errors }, JSON.stringify(damaged))
    await count($, NOW, day => ({ ...day, errors: day.errors + 1 }))
    assert.deepEqual(await store.get(key), { ...whole, errors: errors + 1 })
  }
  await store.set('health', 5)
  assert.deepEqual(await marksIn($), {})
})

test('a mark counts from the moment it is made, while the one before it is written and where the store refused that one', async () => {
  const { $, store } = host()
  for (const isRefused of [false, true]) {
    const [one, two] = [`one:${isRefused}`, `two:${isRefused}`]
    const lets: (() => void)[] = []
    const waits = [1, 2].map(() => new Promise<void>(done => lets.push(done)))
    let writes = 0
    $.store = { ...store, set: async (...args: Parameters<typeof store.set>) => {
      const at = writes++
      await waits[at]
      if (isRefused && !at) throw new Error('EIO')
      return store.set(...args)
    } }
    const known = async () => { const marks = await marksIn($); return [one, two].map(server => server in marks) }
    const first = mark($, one, marks => ({ ...marks, opus: {} }))
    while (!writes) await new Promise(setImmediate)
    const second = mark($, two, marks => ({ ...marks, opus: {} }))
    assert.deepEqual(await known(), [true, true], `both under way, the first refused: ${isRefused}`)
    lets[0]!()
    await first
    assert.deepEqual(await known(), [true, true], `the second under way, the first refused: ${isRefused}`)
    lets[1]!()
    await second
    assert.deepEqual([await known(), one in (await store.get('health') as object)], [[true, true], !isRefused])
  }
})

test('usage is kept by day and dropped after half a year', async () => {
  const { $ } = host()
  const DAY = 86_400_000
  for (const ago of [6, 0, 7, 180, 181]) await count($, NOW - ago * DAY, day => ({ ...day, errors: 1 }))
  assert.deepEqual((await usageOf($, NOW, 7)).map(([day]) => day), ['2026-12-17', '2026-12-23'])
  await $.store.set('health', { kept: true })
  await sweep($, NOW)
  assert.deepEqual(await $.store.get('health'), { kept: true }, 'and what is known of failing models stays')
  assert.deepEqual((await usageOf($, NOW, 365)).map(([day]) => day), ['2026-06-26', '2026-12-16', '2026-12-17', '2026-12-23'])
})

test('open work is kept for the newest fifty sessions, for half a year at most, and what is damaged there counts for nothing', async () => {
  const { $, store } = host()
  const DAY = 86_400_000
  for (const [id, ago] of [['old', 181], ['last', 180], ['new', 0]] as const) await keepOpen($, id, NOW - ago * DAY)
  await sweep($, NOW)
  assert.deepEqual([await openIn($, 'old'), await openIn($, 'last'), await openIn($, 'new'), await openIn($, 'other')], [null, NOW - 180 * DAY, NOW, null])
  await keepOpen($, 'new', null)
  assert.deepEqual(await store.get('open'), { last: NOW - 180 * DAY })
  for (let n = 0; n < 50; n++) await keepOpen($, `s${n}`, NOW)
  const kept = Object.keys(await store.get('open') as object)
  assert.deepEqual([kept.length, kept[0]], [50, 's0'])
  await store.set('open', { text: 'x', none: null, good: NOW })
  assert.deepEqual([await openIn($, 'text'), await openIn($, 'none'), await openIn($, 'constructor'), await openIn($, 'good')], [null, null, null, NOW])
  await sweep($, NOW)
  assert.deepEqual(await store.get('open'), { good: NOW })
  await store.set('open', 5)
  assert.equal(await openIn($, 'good'), null)
})

test('the folders follow the config folder and a linked worktree\'s main copy', async () => {
  const { $, top } = host({ at: 'tree/a', git: false, env: { CLAUDE_CONFIG_DIR: '/elsewhere/' } })
  assert.equal((await homes($)).config, '/elsewhere')
  $.vcs.detect = async () => ({ root: join(top, 'tree'), mainRoot: join(top, 'repo') })
  const [root, tree, main] = ['tree/a', 'tree', 'repo'].map(path => slashed(join(top, path)))
  assert.deepEqual(await foldersOf($, nothingSeen(), ''), { root, near: [root, tree], up: [root, tree], main })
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
  assert.deepEqual([await project(64 * 1024), await project(64 * 1024 + 1)], [{ schema: 1 }, null])
  const { $: big } = host({ files: { 'home/.claude/model-router.json': '{"schema":1}'.padEnd(4 * 1024 * 1024 + 1) } })
  assert.deepEqual((await readMachine(big, nothingSeen(), {})).files.user, null, 'one that is there and can\'t be read')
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
  assert.deepEqual(await near('home/sub/deep', '', 'home'), ['home/sub/deep'], 'nor is one that holds the home folder')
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
  const own = slashed(join(top, 'repo/a'))
  assert.deepEqual((await foldersOf($, nothingSeen(), '')).near, [own])
  $.vcs.detect = async () => { throw new Error('no') }
  const { near, main } = await foldersOf($, nothingSeen(), '')
  assert.deepEqual({ near, main }, { near: [own], main: null })
})

test('Windows paths and variable names are read as Windows writes them', async () => {
  const { $, variables } = host()
  Object.assign(variables, { HOME: '', USERPROFILE: 'C:\\Users\\me' })
  const own = { home: 'C:/Users/me', config: 'C:/Users/me/.claude' }
  assert.deepEqual(await homes($), own)
  variables.HOME = 'H:\\'
  assert.deepEqual(await homes($), own, 'Git\'s own home, which Claude Code doesn\'t read')
  variables.HOME = '/home/me'
  assert.deepEqual(await homes($), { home: '/home/me', config: '/home/me/.claude' }, 'under WSL')
  variables.HOME = ''
  $.session.info = async () => ({ transcriptPath: '', platform: 'windows' })
  $.session.root = async () => 'C:\\link\\a'
  $.vcs.detect = async () => ({ root: 'C:\\work\\repo', mainRoot: 'C:\\work\\main' })
  $.fs.stat = async (path: string) => ({ kind: 'file', size: 0, mtimeMs: 0, realPath: path.replaceAll('/', '\\').replace('C:\\link', 'C:\\work\\repo') })
  $.fs.read = async (path: string) => (path.endsWith('models.json') ? '{}' : '{"schema":1}')
  assert.deepEqual(await foldersOf($, nothingSeen(), ''), { root: 'C:/link/a', near: ['C:/work/repo/a', 'C:/work/repo'], up: ['C:/work/repo/a', 'C:/work/repo'], main: 'C:/work/main' })
  $.vcs.detect = async () => ({ root: 'C:\\work\\repo', mainRoot: 'C:\\work\\repo' })
  assert.equal((await foldersOf($, nothingSeen(), '')).main, null, 'the main copy itself')
  $.vcs.detect = async () => null
  assert.deepEqual((await foldersOf($, nothingSeen(), '')).up, ['C:/work/repo/a', 'C:/work/repo', 'C:/work', 'C:/'])
  $.vcs.detect = async () => ({ root: 'C:\\work\\repo', mainRoot: 'C:\\work\\repo' })
  assert.equal((await readMachine($, nothingSeen(), {})).anyCase, true)
  assert.equal((await readMachine(host().$, nothingSeen(), {})).anyCase, false)
  $.session.root = async () => 'C:\\Users\\me'
  $.vcs.detect = async () => null
  assert.deepEqual(Object.keys((await readMachine($, nothingSeen(), {})).files), ['shipped', 'user'], 'started in the home folder')
})

const found = async ({ $ }: ReturnType<typeof host>, source = 'projectSettings', name = 'one') => {
  const { model, unread, ...from } = await definitionFor($, nothingSeen(), name, offer(source, name))
  return unread ? `unread, ${from.source}` : model
}

test('an agent\'s file is looked for however deep, among five thousand entries, and none is guessed at past that', async () => {
  const own = { 'repo/.claude/agents/one.md': agent('one', 'model: opus\n') }
  assert.equal(await found(host({ files: { [`repo/.claude/agents/${'d/'.repeat(12)}one.md`]: agent('one', 'model: opus\n') } })), 'opus')
  assert.equal(await found(host({ files: { ...own, 'repo/.claude/agents/one.txt': agent('one', 'model: haiku\n'), 'repo/.claude/agents/node_modules/one.md': agent('one', 'model: haiku\n') } })), 'opus', 'only what Claude Code loads')
  const more = (count: number, folder = 'repo') => Object.fromEntries(Array.from({ length: count }, (_, i) => [`${folder}/.claude/agents/${i % 2 ? 'a' : 'b'}/${i}.md`, 'x']))
  assert.equal(await found(host({ files: { ...own, ...more(4997) } })), 'opus')
  assert.equal(await found(host({ files: { ...own, ...more(4998) } })), 'unread, project')
  assert.equal(await found(host({ files: more(5001, 'home') }), 'userSettings'), 'unread, user', 'still the user\'s own')
})

test('a project\'s agent files are looked at up to a bound in all its folders together, the nearest first, and the person\'s own have none for their frontmatter', async () => {
  const [near, far] = ['repo/a/.claude/agents', 'repo/.claude/agents']
  const own = { [`${far}/one.md`]: agent('one', 'model: haiku\n') }
  const more = (count: number, text = 'x', name = '') => Object.fromEntries(Array.from({ length: count }, (_, i) => [`${near}/${name}${i}.md`, text]))
  const long = `---\n${'a: b\n'.repeat(4_800)}---\n` // some 24,000 characters to go through
  const at = async (files: Record<string, string>, name = 'one') => found(host({ at: 'repo/a', files: { ...own, ...files } }), 'projectSettings', name)
  assert.deepEqual([await at(more(4_999)), await at(more(5_000))], ['haiku', 'unread, project'])
  assert.deepEqual([await at(more(150, long)), await at(more(200, long))], ['haiku', 'unread, project'], 'frontmatter is slow to read')
  assert.deepEqual([await at(more(200, `---\n${'a'.repeat(30_000)}`)), await at(more(1_000, agent('part', 'model: opus\n') + 'Prose. '.repeat(3_500)))], ['unread, project', 'haiku'], 'and so is one that never ends, but not the text below it')
  assert.equal(await at({ ...more(400, long), [`${near}/0.md`]: agent('two', 'model: opus\n'), [`${near}/z.md`]: agent('two', 'model: fable\n') }, 'two'), 'unread, project', 'another of its name may lie past the bound')
  assert.equal(await at({ ...more(5_000), [`${near}/two.txt`]: '' }, 'two'), 'unread, project')
  assert.equal(await at({ [`${near}/two.md`]: agent('two', 'model: opus\n'), ...Object.fromEntries(Array.from({ length: 5_000 }, (_, i) => [`${far}/${i}.txt`, ''])) }, 'two'), 'opus', 'one in a folder nearer than that')
  assert.equal(await at({ [`${near}/two.md`]: agent('two', 'model: opus\n'), ...Object.fromEntries(Array.from({ length: 200 }, (_, i) => [`${far}/${i}.md`, long])) }, 'two'), 'opus')
  const mine = Object.fromEntries(Array.from({ length: 250 }, (_, i) => [`home/.claude/agents/${i}.md`, long]))
  assert.equal(await found(host({ files: { ...mine, 'home/.claude/agents/one.md': agent('one', 'model: haiku\n') } }), 'userSettings'), 'haiku')
  const its = host({ files: { 'last/.claude/agents/one.md': agent('one', 'model: haiku\n') } })
  const added = async (count: number) => {
    its.$.state = { get: async () => ({ value: { directories: [...Array.from({ length: count }, (_, i) => ({ path: join(its.top, `none${i}`) })), { path: join(its.top, 'last') }] } }) }
    return found(its)
  }
  assert.deepEqual([await added(998), await added(999)], ['haiku', 'unread, project'], 'a thousand folders with the session\'s own')
})

test('of a plugin\'s agents with too many files beside them none is told apart', async () => {
  const at = async (count: number) => {
    const { $, top, write } = host({ files: { 'kit/agents/one.md': agent('one', 'model: opus\n'), 'kit/.claude-plugin/plugin.json': { agents: ['./more'] }, ...Object.fromEntries(Array.from({ length: count }, (_, i) => [`kit/more/${i}.txt`, ''])) } })
    write('home/.claude/plugins/installed_plugins.json', { plugins: { 'kit@market': [{ installPath: join(top, 'kit') }] } })
    return (await definitionFor($, nothingSeen(), 'kit:one', offer('plugin', 'one', 'kit@market'))).model ?? 'unread'
  }
  assert.deepEqual([await at(4_999), await at(5_000)], ['opus', 'unread'])
})

test('a folder of agents that a link leads back to is looked through once', async () => {
  const its = host({ files: { 'repo/.claude/agents/one.md': agent('one', 'model: opus\n'), 'repo/.claude/agents/sub/x.md': 'x', 'pack/two.md': agent('two', 'model: haiku\n') } })
  for (const [name, to] of [['l0', '.'], ['l1', '../agents'], ['sub/up', '..'], ['pack', join(its.top, 'pack')], ['pack2', join(its.top, 'pack')]]) symlinkSync(to!, join(its.top, 'repo/.claude/agents', name!))
  let listings = 0
  const { list } = its.$.fs
  its.$.fs.list = (path: string) => { listings++; return list(path) }
  assert.deepEqual([await found(its), listings], ['opus', 3])
  assert.equal(await found(its, 'projectSettings', 'two'), 'haiku', 'and a link that leads elsewhere is followed')
})

test('a file of agents is read again only once it changed, however many lie beside it', async () => {
  const { $, reads, write } = host({ files: Object.fromEntries(Array.from({ length: 1200 }, (_, i) => [`repo/.claude/agents/a${i}.md`, agent(`a${i}`, 'model: haiku\n')])) })
  const seen = nothingSeen()
  const model = async () => (await definitionFor($, seen, 'a7', offer('projectSettings', 'a7'))).model
  // The agent's own is read once more as it starts, for what its text asks of skills.
  assert.deepEqual([await model(), await model(), reads.length], ['haiku', 'haiku', 1200 + 1])
  write('repo/.claude/agents/a7.md', agent('a7', 'model: opus\n# changed\n'))
  assert.deepEqual([await model(), reads.length], ['opus', 1201 + 2])
})

test('agents that start at once have their files looked for and read once', async () => {
  const { $, reads } = host({ files: Object.fromEntries(Array.from({ length: 40 }, (_, i) => [`repo/.claude/agents/a${i}.md`, agent(`a${i}`, `model: ${i % 2 ? 'haiku' : 'opus'}\n`)])) })
  const [seen, { list }] = [nothingSeen(), $.fs]
  let listings = 0
  $.fs.list = async (path: string) => { listings++; return list(path) }
  const all = () => Promise.all(Array.from({ length: 40 }, async (_, i) => (await definitionFor($, seen, `a${i}`, offer('projectSettings', `a${i}`))).model))
  assert.deepEqual([(await all()).slice(0, 2), reads.length, listings], [['opus', 'haiku'], 40 + 40, 1], 'each once for the look, and once more for what its text asks of skills')
  await all()
  assert.deepEqual([reads.length, listings], [80, 2], 'a later one looks at what stands then')
})

test('a project\'s agents are those of each folder up to the repository\'s root, or to the home folder where there is none', async () => {
  const files = Object.fromEntries([['home', 'athome'], ['home/w', 'up'], ['home/w/a', 'mid'], ['home/w/a/b', 'here'], ['repo', 'root'], ['', 'above']]
    .map(([folder, name]) => [`${folder}/.claude/agents/${name}.md`, agent(name!, 'model: haiku\n')]))
  const known = async (how: Parameters<typeof host>[0], top?: string) => {
    const its = host({ files, ...how })
    if (top !== undefined) its.$.vcs.detect = async () => ({ root: join(its.top, top) })
    const models = await Promise.all(['here', 'mid', 'up', 'athome', 'root', 'above'].map(async name => [name, await found(its, 'projectSettings', name)]))
    return models.filter(([, model]) => model === 'haiku').map(([name]) => name).join(' ')
  }
  assert.equal(await known({ at: 'home/w/a/b', git: false }), 'here mid up')
  assert.equal(await known({ at: 'home/w/a/b' }, 'home'), 'here mid up', 'the home folder is kept in Git')
  assert.equal(await known({ at: 'home/w/a/b' }, 'home/w/a'), 'here mid')
  assert.equal(await known({ at: 'home/w/a/b', theirs: true }, 'home/w'), 'here mid up', 'Claude Code loads them from another user\'s repository too')
  assert.equal(await known({ at: 'repo/x', git: false }), 'root above', 'outside the home folder')
  assert.equal(await known({ at: 'home', git: false }), 'athome')
})

test('of two project folders with an agent of one name, the nearer one\'s file runs', async () => {
  const one = (model: string, description = 'Does one.') => `---\nname: one\ndescription: ${description}\nmodel: ${model}\n---\nx`
  const [near, far] = ['repo/a/.claude/agents/one.md', 'repo/.claude/agents/one.md']
  const its = (files: Record<string, string>) => found(host({ at: 'repo/a/b', files }))
  assert.equal(await its({ [near]: one('sonnet'), [far]: one('haiku') }), 'sonnet')
  assert.equal(await its({ [near]: one('sonnet', 'Does it otherwise.'), [far]: one('haiku') }), 'haiku', 'the one whose description Claude Code gives')
  assert.equal(await its({ [near]: one('sonnet', '|\n  Does one.'), [far]: one('haiku') }), 'haiku', 'before one whose description can\'t be read')
  assert.equal(await its({ [near]: one('sonnet', '|\n  Does one.'), [far]: one('haiku', '|\n  Does one.') }), 'sonnet')
  assert.equal(await its({ [near]: one('sonnet'), 'repo/a/.claude/agents/sub/one.md': one('haiku'), [far]: one('haiku') }), 'unread, project', 'nothing tells which of two in one folder runs')
  // Claude Code skips a file for what YAML breaks at further in, and one that this reader can't take leaves a sound one alone.
  assert.equal(await its({ [near]: one('sonnet\nskills:\n  - *'), [far]: one('haiku') }), 'unread, project')
  assert.equal(await its({ [near]: one('haiku\nskills:\n  - *'), [far]: one('haiku') }), 'haiku', 'either way')
  for (const odd of [one('sonnet', '"Does" one.'), one('sonnet', '"Does" one.').replace('name: one', 'name: one-more')]) assert.equal(await its({ [near]: odd, [far]: one('haiku') }), 'haiku', odd)
  const many = Object.fromEntries(Array.from({ length: 5001 }, (_, i) => [`repo/a/.claude/agents/${i}.txt`, '']))
  assert.equal(await its({ ...many, [far]: one('haiku') }), 'unread, project', 'it could be among those too many to look at')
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
  const model = async (name: string) => (await definitionFor($, nothingSeen(), `kit:${name}`, offer('plugin', name, 'kit@market'))).model ?? 'unread'
  assert.deepEqual([await model('kin'), await model('far'), await model('out')], ['opus', 'haiku', 'unread'])
  const own = await definitionFor($, nothingSeen(), 'model-router:scout', { source: 'plugin', description: null, plugin: 'model-router@inline' })
  assert.deepEqual([own.model, own.effort], ['haiku', 'medium'])
  write('kit2/agents/kin.md', agent('kin', 'model: haiku\n'))
  write('home/.claude/plugins/installed_plugins.json', { plugins: { 'kit@market': [{ installPath: join(top, 'kit') }, { installPath: join(top, 'kit2') }] } })
  assert.equal(await model('kin'), 'unread', 'two copies of it, and nothing tells which one runs')
  // Two marketplaces can hold a plugin of one name, so another one's copy isn't read for it.
  assert.equal((await definitionFor($, nothingSeen(), 'kit:kin', offer('plugin', 'kin', 'kit@other'))).unread, true)
  write('home/.claude/plugins/installed_plugins.json', { plugins: null })
  assert.deepEqual(await definitionFor($, nothingSeen(), 'kit:kin', offer('plugin', 'kin', 'kit@market')), { source: 'plugin', name: 'kit:kin', unread: true })
})

test('a linked worktree has the agents of its main copy, unless it has a folder of its own for them', async () => {
  const { $, top, write } = host({ at: 'tree', files: { 'repo/.claude/agents/one.md': agent('one', 'model: haiku\n') } })
  $.vcs.detect = async () => ({ root: join(top, 'tree'), mainRoot: join(top, 'repo') })
  const model = async () => (await definitionFor($, nothingSeen(), 'one', offer('projectSettings', 'one'))).model
  assert.equal(await model(), 'haiku')
  write('tree/.claude/agents/two.md', agent('two'))
  assert.equal(await model(), undefined)
})

test('an agent file too large for Claude Code leaves its name to the next one', async () => {
  const [near, far] = ['haiku', 'sonnet'].map(model => agent('one', `model: ${model}\n`))
  const model = async (size: number) => (await definitionFor(host({ at: 'repo/a', files: { 'repo/.claude/agents/one.md': far!, 'repo/a/.claude/agents/one.md': near!.padEnd(size) } }).$, nothingSeen(), 'one', offer('projectSettings', 'one'))).model
  assert.deepEqual([await model(1_048_576), await model(1_048_577)], ['haiku', 'sonnet'])
})

test('a folder added to the session has agents too', async () => {
  const { $, top } = host({ files: { 'extra/.claude/agents/one.md': agent('one', 'model: haiku\n') } })
  const added = { value: { directories: [{ path: join(top, 'extra'), source: 'cli' }] } }
  for (const [rules, model] of [[async () => added, 'haiku'], [async () => ({ value: undefined }), undefined], [async () => { throw new Error('no') }, undefined]] as const) {
    $.state = { get: rules }
    assert.equal((await definitionFor($, nothingSeen(), 'one', offer('projectSettings', 'one'))).model ?? undefined, model)
  }
})

test('looks that overlap share one read, and each reads alone where that one fails', async () => {
  const { $ } = host()
  let [reads, fails] = [0, 0]
  $.session.model = async () => 'claude-opus-5-6'
  const { info } = $.session
  $.session.info = async () => { reads++; if (fails-- > 0) throw new Error('aborted'); return info() }
  const live = begin({})
  const all = () => Promise.all(Array.from({ length: 30 }, () => look($, live)))
  assert.equal((await all())[29]!.setup.input.sessionModel, 'claude-opus-5-6')
  assert.equal(reads, 1)
  await look($, live)
  assert.equal(reads, 2, 'a later one reads what stands then')
  fails = 1
  assert.equal((await all()).length, 30)
})

test('what is known of an agent at work is never dropped for the number of others', () => {
  const live = begin({})
  loopOf(live, 'works').isWorking = true
  for (let n = 0; n < 2_100; n++) loopOf(live, `a${n}`)
  assert.deepEqual([live.loops.has('works'), live.loops.has('a0'), live.loops.has('a2099'), live.loops.size], [true, false, true, 2_000])
})

test('an agent that a message woke is kept as a new one is, before those that ended since its first run', async () => {
  const [state, live] = [table(), begin({})]
  const $: any = { state: { get: async ({ key }: any) => state.get(key, { isVersioned: true }), set: async ({ key }: any, value: unknown, how: any) => state.set(key, value, how) } }
  const ends = async (id: string, usd: number): Promise<void> => {
    loopOf(live, id).spent = { tokens: {}, usd, noPrice: false, plan: false }
    keepCounted($, live, [id])
    await live.saving
  }
  await state.set('counted', Object.fromEntries(Array.from({ length: 1_999 }, (_, n) => [`a${n}`, { usd: 1 }])))
  for (const [id, usd] of [['a0', 2], ['b', 1], ['c', 1]] as const) await ends(id, usd)
  const now = await state.get('counted') as Record<string, { usd: number }>
  assert.deepEqual([Object.keys(now).length, now.a0?.usd, 'a1' in now, 'a2' in now, 'c' in now], [2_000, 2, false, true, true])
})

test('a write that other sessions keep beating is tried eight times', async () => {
  const { $, store } = host()
  const landed = async (lost: number) => {
    let left = lost
    $.store = { ...store, set: async (...args: Parameters<typeof store.set>) => (left-- > 0 ? { isSet: false, version: 0 } : store.set(...args)) }
    await mark($, `lost:${lost}`, marks => ({ ...marks, opus: {} }))
    return `lost:${lost}` in (await store.get('health') as object)
  }
  assert.deepEqual([await landed(7), await landed(8)], [true, false])
})
