// An agent's or a skill's file as the router reads it: exact where the file is plain, and unread where it isn't.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { SLOWDOWN } from './load.ts'

const { agentIn, defines, definitionAmong, definitionOf, leafIn, nameIn, skillIn } = await import('../../plugins/model-router/hooks/core/agents.ts')
const { blind } = await import('../../plugins/model-router/hooks/core/claude.ts')

const PROJECT = { source: 'projectSettings', description: 'Reads code' }
const file = (body: string, path = '/repo/.claude/agents/scout.md') =>
  ({ path, text: `---\nname: scout\ndescription: Reads code\n${body}\n---\nLook around.\n` })
const read = (body: string) => definitionOf('scout', PROJECT, [file(body)])

test('a plain file gives its model and effort', () => {
  const { path, text } = file('model: sonnet\neffort: high\ntools: Read, Grep')
  for (const lines of [text, text.replaceAll('\n', '\r\n')]) { // Git on Windows may write either
    assert.deepEqual(definitionOf('scout', PROJECT, [{ path, text: lines }]), { source: 'project', name: 'scout', model: 'sonnet', inherits: false, effort: 'high' })
  }
})

test('a model is read however YAML may write one word', () => {
  for (const [line, model] of [['model: "opus"', 'opus'], ["model: 'opus' # why", 'opus'], ['model: opus # why', 'opus'],
    ['model: claude-opus-5-6[1m]', 'claude-opus-5-6[1m]'], ['model:', null], ['model: null', null], ['color: red', null]] as const) {
    const found = read(line)
    assert.deepEqual([found.model, found.inherits, blind(found)], [model, false, false], line)
  }
  assert.deepEqual([read('model: inherit').model, read('model: Inherit').inherits], [null, true])
})

test('a model this reader cannot be sure of is marked and never guessed', () => {
  for (const body of ['model: >\n  opus', 'model: >-\n  opus\n  haiku', 'model: [opus]', 'model: {a: opus}', 'skills: [a # why\n  b]\nmodel: opus', 'model: opus # why\n\t\ncolor: red', 'model: *name', 'model: opus: x', 'model: yes', 'model: 5', 'model: !!str opus', '? model\n: opus', '<<: {model: opus}',
    'model:\n  a: b\nmodel: opus', 'color: "red\nmodel: opus', 'color: "red\nmodel: opus\nend"\nskills: a', '\tmodel: opus', 'color: "\\q"\nmodel: opus', 'color: &a red\n  and blue\nmodel: opus', 'color: |3\n  red\nmodel: opus',
    'color: a: b\nmodel: opus # why', 'model: @opus', 'stray text\nmodel: opus', 'color: "a" [b]\nmodel: opus', 'color: red\n  a: b\nmodel: opus',
    'color: red\n- a\nmodel: opus', 'color: a: b\nskills: >-\n  a\nmodel: opus', 'color: a: b\nskills: a\n  b\nmodel: opus',
    'skills:\n  - a\n  b\nmodel: opus', 'skills:\n    - a\n  - b\nmodel: opus', 'skills:\n  - a\n b\nmodel: opus', '  model: opus']) {
    const found = read(body)
    assert.deepEqual([blind(found), found.model ?? null], [true, null], body)
  }
})

test('a list or a block of text under another key leaves the model readable', () => {
  for (const body of ['skills:\n  - a\n  - b\nmodel: opus', 'skills:\n- a\n- b\nmodel: opus', 'hooks:\n  - matcher: x\n    run: y\nmodel: opus',
    'hooks:\n  Stop:\n    - run: y\nmodel: opus', 'color: |\n  a: b\nmodel: opus', 'color: red\n  and blue\nmodel: opus', '# note\n\nmodel: opus', 'color: a: b\nmodel: opus'])
    assert.equal(read(body).model, 'opus', body)
})

// Each of these files ran on Opus at low effort with 2.1.355 and 2.1.358, in a session on another model and level.
test('a file is read in the other forms that YAML has for a key, a text and a list', () => {
  const plain = 'model: opus\neffort: low'
  for (const body of ['model : opus\neffort : low', '"model": opus\n\'effort\': low', 'model: haiku\neffort: max\nmodel: opus\neffort: low', 'model:\n  opus\neffort: >-\n  low', 'model: &m opus\neffort: &e low', 'x: &m opus\nmodel: *m\neffort: low',
    ...['"Reads the code\n  and # says\n\n  more"', '"one \\\n  two" # why', "'it''s\n  model: haiku'", '[\n  Write, # why\n  # so\n  "a, b" # and\n]', '[a, [b, {c: d}]]', '{"a": {"command": "x", "args": ["y"]}}', '{a: b,\n  model: haiku}', '|2\n  a', '>-2\n    a', '| # note\n  a: b'].map(value => `x: ${value}\n${plain}`)]) {
    const found = read(body)
    assert.deepEqual([blind(found), found.model, found.effort], [false, 'opus', 'low'], body)
  }
  assert.equal(definitionOf('scout', { ...PROJECT, source: 'plugin' }, [{ path: '/lab/agents/scout.md', text: '---\ndescription: "Reads\n  code"\nmodel: opus\n---\n' }]).model, 'opus')
})

// Each form went through 2.1.358, on an agent that a project's file and the user's own both define, and in a skill.
test('a description that is a list, a map or a number has its file skipped, on the key\'s line or below it', () => {
  const text = (line: string) => `---\nname: scout\n${line}\nmodel: opus\n---\n`
  const own = { path: '/me/.claude/agents/scout.md', text: file('model: haiku').text }
  const says = (line: string) => [nameIn(text(line)), defines(text(line), 'scout', true), agentIn('/a.md', text(line)).isSure]
  for (const line of ['color: red', 'description:', 'description: null', 'description: ~', 'description: 5', 'description: .inf', 'description: true', 'description: ""', "description: ''", 'description: >-', 'description: # why', 'description: [a, b]', 'description: {a: b}', 'description: []', 'description:\n  - a\n  - b', 'description:\n- a', 'description:\n  - a: b\n    c: d', 'description:\n  a: b', 'description:\n  a: b\n  c: d', 'description:\n  Use this: when',
    "description:\n  'a': b", 'description:\n  ? a\n  : b', 'description:\n  [a, b]', 'description:\n  {a: b}', 'description:\n  5', 'description:\n  true', 'description:\n  null', 'description:\n  # why\n  - a', 'description:\n  - a\ncolor: a: b']) {
    assert.deepEqual(says(line), [null, false, false], line)
    const among = [text(line), own.text].map((text, n) => [agentIn(`/${n}.md`, text)])
    for (const offer of [PROJECT, { ...PROJECT, description: null }]) assert.equal(definitionAmong('scout', offer, among).model, 'haiku', line)
    const block = agentIn('/b.md', '---\nname: scout\ndescription: >-\n  Reads code\nmodel: fable\n---\n')
    assert.equal(definitionAmong('scout', PROJECT, [among[0]!, [block]]).model, 'fable', line)
  }
  assert.equal(definitionOf('lab:scout', { source: 'plugin', description: null }, [{ path: '/lab/agents/scout.md', text: text('color: red') }]).model, 'opus', 'a plugin\'s file is loaded all the same')
  for (const line of ['description: a', 'description:\n  a', 'description:\n  "quoted: text"', 'description:\n  "quoted\n  text"', 'description:\n  https://a.b/c', 'description:\n  a:b', 'description: >-\n\n  text', 'description:\n  a # why: so', 'description:\n  5\n  a']) assert.deepEqual(says(line), ['scout', true, true], line)
  for (const line of ['description:\n  Reads code\n  - and lists', 'description:\n  Reads code\n  note: this', 'description:\n  "a: b\n  c"', 'description:\n  "a b": c', 'description:\n  yes']) assert.deepEqual(says(line).slice(1), [undefined, false], line)
})

test('a text that begins with a blank row is no effort and no other word, while a model is trimmed', () => {
  for (const mark of ['>-', '|-']) for (const gap of ['\n', '\n\n']) {
    const found = read(`model: ${mark}\n${gap}  opus\neffort: ${mark}\n${gap}  low`)
    assert.deepEqual([found.model, blind(found), found.effort, found.effortUnread], ['opus', false, null, true], JSON.stringify(mark + gap))
    const { model, effort, agent, forks } = skillIn(`---\nname: x\nmodel: ${mark}\n\n  haiku\neffort: ${mark}\n\n  low\nagent: ${mark}\n\n  scout\ncontext: fork\n---\n`)
    assert.deepEqual([model, effort, agent, forks], ['haiku', undefined, undefined, true], mark)
  }
  for (const effort of ['\n\n  low', ' >-\n  low\n\n']) assert.equal(read(`effort:${effort}`).effort, 'low', effort)
})

test('a file that can\'t be read tells which models it can name, and none where one may be hidden', () => {
  const among = (body: string) => { const { among, model } = agentIn('/a.md', file(`color: !x red\n${body}`).text).definition; return [model, among && [...among].sort()] }
  for (const [body, models] of [['model: opus', ['opus']], ['tools: Read', []], ['model: inherit', []], ['model: "opus" # why', ['opus']], ['"model": opus', ['opus']], ['model: !!str opus', ['opus']], ['? model\n: opus', ['opus']], ['model: opus\nx: {model: fable}', ['fable', 'opus']], ['<<: {model: opus}', ['opus']], ['"mod\\x65l": opus', ['opus']],
    ['model: >-\n  opus', ['opus']], ['x: a model: b here', []], ['x: &a fable\nmodel: *a', undefined], ['x: &a model\n*a : opus', undefined], ['? model # why\n: fable', undefined]] as const) assert.deepEqual(among(body), [null, models], body)
  assert.equal(among('model: "f\\x61ble"')[1]!.includes('fable'), true)
})

test('a broken file leaves a sound one of another name its model, and only its own name unsure', () => {
  const broken = (name: string, stem = 'code-scout') => ({ path: `/repo/.claude/agents/${stem}.md`, text: `---\nname: ${name}\ndescription: "Reads" it\nmodel: fable\n---\nAsk scout.\n` })
  const sound = file('model: haiku')
  for (const name of ['code-scout', 'scouting: x', '"code-scout"', 'other # scout']) assert.equal(definitionOf('scout', PROJECT, [sound, broken(name)]).model, 'haiku', name)
  for (const [name, stem] of [['scout', 'scout'], ['Scout', 'b'], ['"sc\\x6fut"', 'b'], ['!!str scout', 'b'], ['{a: scout', 'b']] as const) {
    assert.equal(defines(broken(name, stem).text, 'scout'), undefined, name)
    assert.deepEqual(definitionOf('scout', PROJECT, [broken(name, stem)]), { source: 'project', name: 'scout', unread: true, among: ['fable'] }, name)
  }
  // Claude Code gives the sound file's description, and skips the broken one.
  assert.equal(definitionOf('scout', PROJECT, [sound, broken('scout', 'b')]).model, 'haiku')
})

test('files of which Claude Code may run any give the models that they can name together', () => {
  const [haiku, opus, odd] = [file('model: haiku'), file('model: opus', '/repo/.claude/agents/b.md'), file('color: !x red\nmodel: sonnet', '/repo/.claude/agents/c.md')]
  const unsure = (...files: (typeof haiku)[]) => definitionOf('scout', { ...PROJECT, description: null }, files)
  assert.deepEqual(unsure(haiku, opus), { source: 'project', name: 'scout', unread: true, among: ['haiku', 'opus'] })
  assert.deepEqual(unsure(haiku, odd).among, ['haiku', 'sonnet'])
  assert.equal(unsure(haiku, file('x: &a fable\nmodel: *a\ncolor: !x red', '/d.md')).among, undefined, 'one of them may name any')
  // Claude Code skips the first for its hooks, and one it may skip is the one that runs where there is no other.
  const near = (body: string) => definitionAmong('scout', PROJECT, [[file(`model: haiku\n${body}`)], [opus]].map(files => files.map(({ path, text }) => agentIn(path, text))))
  assert.deepEqual([near('hooks: []').among, near('hooks:').model, read('model: haiku\nhooks: []').model], [['haiku', 'opus'], 'haiku', 'haiku'])
})

// Measured with 2.1.355 and 2.1.358: the first ran on the session's model and level, and the others on their own.
test('a plugin\'s file that YAML breaks at further in gives no model, as Claude Code runs its agent on none of the file\'s', () => {
  const inPlugin = (body: string) => definitionOf('lab:scout', { ...PROJECT, source: 'plugin' }, [file(body, '/lab/agents/scout.md')])
  for (const body of ['tools:\n  - *', 'x:\n  a: b: c', 'x:\n  - @a', 'tools:\n  - "\\q"', 'mcpServers:\n  - lab:\n      args: ["-y" "x"]']) {
    const found = inPlugin(`model: haiku\neffort: low\n${body}`)
    assert.deepEqual([found.model, found.effort, blind(found), found.effortUnread], [null, null, true, true], body)
  }
  for (const body of ['tools:\n  - Read', 'hooks:\n  PreToolUse:\n    - matcher: 3', 'mcpServers:\n  - lab:\n      args: ["-y", "x"]', 'color: a: b']) assert.deepEqual([inPlugin(`model: haiku\n${body}`).model, blind(inPlugin(`model: haiku\n${body}`))], ['haiku', false], body)
})

test('an apostrophe that single quotes double is one, as Claude Code gives it', () => {
  const text = "---\nname: scout\ndescription: 'The project''s reviewer'\nmodel: haiku\n---\n"
  assert.equal(definitionOf('scout', { ...PROJECT, description: "The project's reviewer" }, [{ path: '/a.md', text }]).model, 'haiku')
})

test('three dashes inside a line close the frontmatter, so what comes after them is none of it', () => {
  const found = read('color: red --- blue\nmodel: opus')
  assert.deepEqual([found.model, blind(found)], [null, false])
})

test('a name with a colon is none, and a plugin\'s file with no name of its own goes by the file\'s', () => {
  const named = (name: string) => `---\nname: ${name}\ndescription: Reads code\n---\n`
  assert.deepEqual([nameIn(named('a:b'), true), nameIn(named('"a:b"'), true), nameIn(named('ab'), true)], [null, null, 'ab'])
  assert.deepEqual(['~', 'null', '', 'other'].map(name => leafIn(named(name), 'scout')), ['scout', 'scout', 'scout', 'other'])
})

test('a file with no end to its frontmatter gives nothing', () => {
  const text = '---\ndescription: Reads code\nmodel: opus\n'
  const found = definitionOf('lab:scout', { ...PROJECT, source: 'plugin' }, [{ path: '/lab/agents/scout.md', text }])
  assert.deepEqual([found.model, blind(found)], [null, false]) // Claude Code loads the agent, with no field of the file
})

test('a colon in the description, which Claude Code reads on a second try, leaves the model readable', () => {
  const text = '---\nname: scout\ndescription: Use this: when lost\nmodel: haiku\n---\n'
  assert.equal(definitionOf('scout', { ...PROJECT, description: 'Use this: when lost' }, [{ path: '/a.md', text }]).model, 'haiku')
})

test('a value that YAML breaks at, which Claude Code reads on a second try, hides no other key', () => {
  // Each of these ran on Haiku with 2.1.357. The first is the example of its docs.
  for (const value of ['[filename] [format]', '[file] <format>', '[file]...', '[a, b] c', '[WIP] does it', '{a} b', '@file', '%name', '`code` first']) {
    const { forks, model } = skillIn(`---\ndescription: x\nargument-hint: ${value}\ncontext: fork\nmodel: haiku\n---\nGo.\n`)
    assert.deepEqual([forks, model, read(`color: ${value}\nmodel: haiku`).model], [true, 'haiku', 'haiku'], value)
  }
})

test('a description with a written line break is the one that Claude Code gives with a real one', () => {
  const text = '---\nname: scout\ndescription: Reads code\\nand tests\nmodel: haiku\n---\n'
  assert.equal(definitionOf('scout', { ...PROJECT, description: 'Reads code\nand tests' }, [{ path: '/a.md', text }]).model, 'haiku')
})

test('of two files with one name, the one whose description Claude Code gives is used', () => {
  const other = { path: '/repo/.claude/agents/b.md', text: '---\nname: scout\ndescription: "Reads \\"all\\" code"\nmodel: opus\n---\n' }
  const files = [file('model: haiku'), other]
  assert.equal(definitionOf('scout', PROJECT, files).model, 'haiku')
  assert.equal(definitionOf('scout', { ...PROJECT, description: 'Reads "all" code' }, files).model, 'opus')
})

test('files it cannot tell apart, a file not loaded as it is now and an agent with no file give the stand-in', () => {
  const twins = [file('model: haiku'), file('model: opus', '/repo/.claude/agents/b.md')]
  assert.equal(definitionOf('scout', PROJECT, twins).unread, true)
  assert.equal(definitionOf('scout', PROJECT, [twins[0]!, file('model: haiku', '/b.md')]).model, 'haiku')
  assert.equal(definitionOf('scout', { ...PROJECT, description: 'An older line' }, [twins[0]!]).unread, true)
  assert.deepEqual(definitionOf('scout', { source: 'flagSettings', description: 'x' }, []), { source: 'user', name: 'scout', unread: true })
})

test('a built-in needs no file, and a plugin agent goes by its file name too', () => {
  assert.deepEqual(definitionOf('Explore', { source: 'built-in', description: 'x' }, []), { source: 'builtin', name: 'Explore', model: null, effort: null })
  const text = '---\ndescription: Reads code\nmodel: haiku\n---\n'
  assert.equal(definitionOf('lab:deep:scout', { ...PROJECT, source: 'plugin' }, [{ path: 'C:\\lab\\agents\\deep\\scout.md', text }]).model, 'haiku')
  assert.equal(definitionOf('scout', PROJECT, [{ path: '/repo/.claude/agents/scout.md', text }]).unread, true)
})

test('a skill that forks is seen however its front matter spells it, and one that can\'t be read for another reason is no fork', () => {
  const skill = (head: string) => skillIn(`---\ndescription: x\n${head}\n---\nGo.\n`)
  for (const head of ['context: fork', '"context": "f\\x6frk"', '"context": "\\U00000066ork"', 'context: "fo\\\n  rk"', '? context\n: "fo\\\n  rk"', '? context\n: "fo\\\r  rk"', 'x: &a "f\\u006frk"\ncontext: *a', '? "cont\\x65xt"\n: fork', '<<: {context: fork}']) {
    assert.equal(skill(head).forks, true, head)
  }
  for (const head of ['argument-hint: "a" b', 'context: inline', '"context": other', 'context: other\nargument-hint: "a" b']) assert.equal(skill(head).forks, false, head)
  // Claude Code forks for the exact word alone, whatever YAML writes it in (measured in skills, commands and plugins).
  for (const head of ['context: "fork"', "context: 'fork'", 'context: fork # note', 'context: fork \t', 'context: >-\n  fork', 'context:\n  fork', 'context: !!str fork', 'context: other\ncontext: fork', 'x: a: b\ncontext: fork']) assert.equal(skill(head).forks, true, head)
  for (const head of ['context: Fork', 'context: FORK # note', 'context: "Fork"', 'CONTEXT: fork', 'x: "a" b\ncontext: Fork', 'x: "a" b\nContext: fork']) assert.equal(skill(head).forks, false, head)
})

test('a skill that only a person can start, or that waits for a file, is told from one that Claude can', () => {
  const how = (head: string): boolean[] => { const { typed, waits } = skillIn(`---\ndescription: x\n${head}\n---\nGo.\n`); return [typed, waits] }
  assert.deepEqual(['x: y', 'disable-model-invocation: false', 'disable-model-invocation: true', 'paths: "*.ts"'].map(how), [[false, false], [false, false], [true, false], [false, true]])
  assert.deepEqual(how('x: *a\n&a y: z'), [true, true], 'one that can\'t be read may be both')
  assert.deepEqual(skillIn('Go.\n'), { name: null, forks: false, waits: false, typed: false, agent: null, model: null, effort: null }, 'a file with no front matter')
})

test('a skill\'s name that YAML reads as a number is the one Claude Code writes for it', () => {
  const name = (value: string) => skillIn(`---\nname: ${value}\ndescription: x\n---\n`).name
  for (const [value, own] of [['0x10', '16'], ['0o17', '15'], ['010', '10'], ['+7', '7'], ['-0', '0'], ['1.50', '1.5'], ['5.', '5'], ['.5', '0.5'], ['1e3', '1000'], ['1E2', '100'], ['1e21', '1e+21']] as const) assert.equal(name(value), own, value)
  for (const value of ['7', '1.5', '1_000', '1:30', '2026-01-02', 'v1.50', '0b11', '0X1A', 'e3', '3d-print']) assert.equal(name(value), value)
  for (const value of ['.inf', '-.INF', '.nan', '-0x10']) assert.equal(name(value), undefined, value)
  assert.equal(name('"0x10"'), '0x10')
})

test('a file a repository made to be slow to read takes no longer than another', () => {
  const [N, FAR] = [24_000, 200_000]
  const spent = (line: string): number => {
    const [text, from] = [`---\nname: x\ndescription: d\n${line}\n---\n`, process.cpuUsage()]
    definitionOf('x', { source: 'projectSettings', description: '' }, [{ path: 'x.md', text }])
    skillIn(text)
    leafIn(text, 'x')
    defines(text, 'x', true)
    const { user, system } = process.cpuUsage(from)
    return (user + system) / 1000
  }
  spent('model: opus')
  for (const line of [`model: a${' '.repeat(N)}b`, `model: a${'\t'.repeat(N)}b`, `model:${'\t'.repeat(N)}\u2028b`, `name: ${'1'.repeat(N)}x`, `tools:\n  - a${' #'.repeat(N * 2)}\u2028b`, `x: ${'-> #'.repeat(N * 2)}\u2028`, `hooks:\n  PreToolUse:\n    - ${'-> #'.repeat(N * 2)}\u2028`]) assert.ok(spent(line) < 300 * SLOWDOWN, line.slice(0, 12))
  // Quotes, brackets, names and marks that nothing closes, each as often as a file of that length can hold them.
  for (const [start, piece, end = ''] of [['x: [', '"\\'], ['x: [', '" \\'], ['x: ["', '\\"', '\\q"'], ['x: "', '\\"'], ['x: [', '[a, '], ['x: [', '[]'], ['x: ', '{a: '], ['x: "a\n', '  \\"\n'], ['x: !y a\n', 'model: '], ['x: !y a\n', 'name:\n'], ['x: !y a\nmodel: ', '&a '], ['x: |\n', '  a\n'], ['', 'a: b\n'], ['x: a: b\n', '"a": b\n'], ['x: !y ', '\\u0041']] as const) {
    const line = start + piece.repeat(Math.ceil(FAR / piece.length)) + end
    assert.ok(spent(line) < 2_000 * SLOWDOWN, `${start}${piece} ${spent(line)}`)
  }
  const nested = maps(800)
  assert.ok(spent(nested) < 300 * SLOWDOWN, `800 maps inside maps ${spent(nested)}`)
})

/** Maps inside maps, each on a line of its own and one blank further in. */
const maps = (deep: number): string => Array.from({ length: deep }, (_, n) => `${' '.repeat(n)}k:`).join('\n')

test('a file with more than 12 maps inside maps keeps its model, and counts as one that Claude Code may skip', () => {
  for (const [deep, isSure] of [[12, true], [13, false]] as const) {
    const { path, text } = file(`model: opus\n${maps(deep)}`)
    const { isSound, isSure: own, definition } = agentIn(path, text)
    assert.deepEqual([isSound, own, definition.model, defines(text, 'scout'), defines(text, 'scout', true)], [isSure, isSure, 'opus', true, isSure || undefined], `${deep}`)
    // A plugin's file that YAML may not take runs on no model of its own.
    assert.equal(blind(definitionOf('lab:scout', { ...PROJECT, source: 'plugin' }, [{ path: '/lab/agents/scout.md', text }])), !isSure, `${deep}`)
  }
  assert.equal(agentIn('/a.md', '---\nname: a\ndescription: b\nhooks:\n  PreToolUse:\n    - matcher: Bash\n      hooks:\n        - type: http\n          url: https://a.b\n          headers:\n            X-A: b\n---\n').isSure, true, 'a hook with headers')
})

test('a file of the project\'s local settings is a project\'s, one with a byte order mark reads, and two that differ in effort alone are unsure', () => {
  assert.equal(definitionOf('scout', { ...PROJECT, source: 'localSettings' }, [file('model: haiku')]).source, 'project')
  const { path, text } = file('model: haiku')
  assert.equal(definitionOf('scout', PROJECT, [{ path, text: `\ufeff${text}` }]).model, 'haiku')
  assert.equal(definitionOf('scout', PROJECT, [file('model: haiku\neffort: low'), file('model: haiku\neffort: max', '/b.md')]).unread, true)
})

// Each of these files was given to 2.1.357, which says in its first line which agents it has.
test('a file Claude Code skips for its hooks, or for YAML it can\'t take further in, is no proof of an agent, and one with sound hooks is', () => {
  const is = (body: string) => defines(`---\nname: dev\ndescription: x\nmodel: haiku\n${body}\n---\n`, 'dev', true)
  const hook = (lines: string, matcher = 'matcher: Bash', event = 'PreToolUse') => `hooks:\n  ${event}:\n    - ${matcher}\n      hooks:\n        - ${lines.replaceAll('\n', '\n          ')}`
  const RUN = 'type: command\ncommand: "./x.sh \\"$F\\""'
  const loaded = [
    'hooks:', 'hooks: {}', 'hooks: null', 'hooks:\n  PreToolUse:', 'hooks:\n  PreToolUse: []', hook(RUN), hook(RUN, 'matcher: "Edit|Write"'), hook(RUN, 'matcher: ""'), hook(`${RUN}\ntimeout: 5\nonce: true\nif: Bash(git *)\nshell: bash\nargs: ["a"]`),
    hook('type: prompt\nprompt: Is it ok?'), hook('type: http\nurl: https://x.invalid/\nheaders:\n  A: b\nallowedEnvVars: [A]'), hook('type: mcp_tool\nserver: a\ntool: b'), hook('type: command\ncommand: |\n  set -e\n  # go\n  ./x: y'),
    'hooks:\n  Stop:\n  - hooks:\n    - type: command\n      command: ./x.sh', hook('type: nope', 'matcher: 3', 'Stop'), // only the hooks that decide on a tool cost a file its agent
    'mcpServers:\n  - lab:\n      command: npx\n      args: ["-y", "x"]\n      env:\n        A: "b"\n  - other', 'tools:\n  - Read\n  - Bash(git *)', 'tools: [Read, "Bash(git *)"]', 'initialPrompt: |\n  Do:\n  - x', 'color: blue # x', 'color:\n  a b', 'color:\n  a\n  b # x', 'color:\n  "a: b"',
  ]
  const skipped = [
    'hooks: []', 'hooks: 3', 'hooks: true', 'hooks: x', 'hooks:\n  - type: command\n    command: x', 'hooks:\n  PreToolUse: x', 'hooks:\n  PreToolUse:\n    - matcher: Bash', 'hooks:\n  PreToolUse:\n    - type: command\n      command: x',
    ...['3', 'true', 'null', '~', '[Bash]', '*', '.inf', ''].map(name => hook(RUN, `matcher: ${name}`)), hook('command: x'), hook('type: nope\ncommand: x'), hook('type: command'), hook('type: command\ncommand: 3'), hook('type: http\nurl: x'),
    ...['timeout: 0', 'timeout: "5"', 'once: 3', 'async: x', 'if: 3', 'shell: nope', 'args: 3', 'args: [3]', 'args:\n  a: b', 'rewakeMessage: 3'].map(line => hook(`${RUN}\n${line}`)), hook('type: nope', undefined, 'PermissionRequest'),
    hook(RUN).replace('hooks:', 'hoks:'), 'PreToolUse: x', 'x:\n  a:\n    PreToolUse: x', 'hooks:\n  Stop:\n  - hooks:\n    - type: command\n      command: x\n    PermissionRequest:\n    - matcher: Bash',
    'x: "\\ud800"', 'x: "\\q"', 'tools:\n  - "\\ud800"', 'x: a\0b', 'mcpServers:\n  - lab:\n      args: ["-y" "x"]', 'x:\n  a: |\n    b\n   c: d', 'x:\n  a: |\n    b\n# note\n    c', 'color:\n  a # x\n  b', 'color:\n  a: b: c', 'color:\n  "a" b', 'color: blue #\n x', 'x1: a: b',
  ]
  assert.deepEqual(loaded.filter(body => is(body) !== true), [])
  assert.equal(is(hook(`${RUN}\ntimeout: 1`)), true)
  assert.deepEqual(skipped.filter(body => is(body) !== undefined), [])
  const [about, name] = [(value: string) => defines(`---\nname: dev\ndescription: ${value}\n---\n`, 'dev', true), (value: string) => defines(`---\nname: ${value}\ndescription: x\n---\n`, 'dev', true)]
  assert.deepEqual(['.inf', '.nan', '0x10', '"\\ud800"', 'Use when:'].filter(value => about(value) === true), [])
  // On YAML's first try the list is sound and this is a comment, and on the second it would be text.
  assert.equal(defines('---\nname: dev\ndescription: #12\nx: {k:1}\n---\n', 'dev', true), undefined)
  assert.deepEqual(['0b1', '"\\ud83d\\ude80 go"', 'Use it: when asked', 'Use it # so:'].filter(value => about(value) !== true), [])
  const of = (lines: string) => defines(`---\nname: dev\n${lines}\n---\n`, 'dev', true)
  assert.deepEqual(['description: |', 'description: |+', 'description: >+\n  x'].map(of), [false, undefined, true], 'an empty text, one that may hold blank lines, and one with words')
  assert.deepEqual([256, 257].map(length => defines(`---\nname: ${'a'.repeat(length)}\ndescription: x\n---\n`, 'a'.repeat(length), true)), [true, false], 'the longest name')
  assert.deepEqual(['dev\u00a0', '\u00a0dev', 'dev\u2003', 'dev\v'].filter(value => name(value) === true), [], 'blanks that belong to the name')
})

test('the map or list of a hook reads the same on lines of its own as on one line', () => {
  const is = (lines: string) => defines(`---\nname: dev\ndescription: x\nhooks:\n  PreToolUse:\n    - hooks:\n        - ${lines.replaceAll('\n', '\n          ')}\n---\n`, 'dev', true)
  const [http, tool] = [(more: string) => is(`type: http\nurl: https://x.invalid/\n${more}`), (more: string) => is(`type: mcp_tool\nserver: a\ntool: b\n${more}`)]
  for (const headers of ['headers: {A: b}', 'headers:\n  A: b', 'headers: {}']) assert.equal(http(headers), true, headers)
  for (const list of ['allowedEnvVars: [A, B]', 'allowedEnvVars:\n  - A\n  - B', 'allowedEnvVars: []']) assert.equal(http(list), true, list)
  for (const input of ['input: {a: b}', 'input:\n  a: b']) assert.equal(tool(input), true, input)
  for (const wrong of ['headers: 3', 'headers:\n  - A', 'headers: {A: {b: c}}', 'allowedEnvVars:\n  A: b', 'allowedEnvVars:\n  - a: b']) assert.equal(http(wrong), undefined, wrong)
  for (const wrong of ['input: abc', 'input:\n  - a']) assert.equal(tool(wrong), undefined, wrong)
})
