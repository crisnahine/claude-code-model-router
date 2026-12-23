// The agent file Claude Code says it uses, as the router reads it: exact where the file is plain, and unread where it isn't.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'

const { definitionOf } = await import('../../plugins/model-router/hooks/core/agents.ts')
const { blind, readOnly } = await import('../../plugins/model-router/hooks/core/claude.ts')

const PROJECT = { source: 'projectSettings', description: 'Reads code' }
const file = (body: string, path = '/repo/.claude/agents/scout.md') =>
  ({ path, text: `---\nname: scout\ndescription: Reads code\n${body}\n---\nLook around.\n` })
const read = (body: string) => definitionOf('scout', PROJECT, [file(body)])

test('a plain file gives its model, effort and tools', () => {
  const found = read('model: sonnet\neffort: high\ntools: Read, Grep, Bash(git log:*)\ndisallowedTools: [Write, "Edit"]')
  assert.deepEqual(found, { source: 'project', name: 'scout', model: 'sonnet', inherits: false, effort: 'high',
    tools: ['Read', 'Grep', 'Bash(git log:*)'], disallowed: ['Write', 'Edit'], memory: false })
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
  for (const body of ['model: >-\n  opus', 'model: [opus]', 'model: *name', 'model: &name opus', 'model: opus: x', 'model: yes', 'model: 5',
    'model: opus\nmodel: haiku', 'color: "red\nmodel: opus', 'color: "red\nmodel: opus\nend"\nskills: a', 'model:\n  opus', '\tmodel: opus',
    'color: a: b\nmodel: opus # why', 'model: @opus', 'stray text\nmodel: opus', 'color: @red\nmodel: opus', 'color: red\n  a: b\nmodel: opus',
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

test('a file with no end to its frontmatter gives nothing', () => {
  const text = '---\ndescription: Reads code\nmodel: opus\n'
  const found = definitionOf('lab:scout', { ...PROJECT, source: 'plugin' }, [{ path: '/lab/agents/scout.md', text }])
  assert.deepEqual([found.model, blind(found)], [null, false]) // Claude Code loads the agent, with no field of the file
})

test('a colon in the description, which Claude Code reads on a second try, leaves the model readable', () => {
  const text = '---\nname: scout\ndescription: Use this: when lost\nmodel: haiku\n---\n'
  assert.equal(definitionOf('scout', { ...PROJECT, description: 'Use this: when lost' }, [{ path: '/a.md', text }]).model, 'haiku')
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

test('tools it cannot read count as every tool, so an agent is taken as read-only only when its file says so', () => {
  for (const [body, only] of [['tools: Read, Grep', true], ['tools:\n  - Read\n  - "Grep" # both', true], ['tools:\n- Read', true], ['tools: [Read,', false],
    ['tools: Read\n  Edit', false], ['tools:\n  Read\n  Grep', false], ['tools: Read, no', false], ['tools: Read, 5', false], ['tools: true', false],
    ['tools:\n  - Read\n  - [Edit]', false], ['tools: []', false], ["tools: 'Read, Grep'", true], ['tools: Agent(a, b), Read', true], ['tools: Read, Edit', false], ['color: red', false], ['disallowedTools: Edit, Write, NotebookEdit, Bash, PowerShell, Monitor', true],
    ['tools: Read\nmemory: user', false], ['tools: "*"', false]] as const) {
    assert.equal(readOnly(read(body)), only, body)
  }
})
