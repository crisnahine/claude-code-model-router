// What an agent starts without: the rows of Claude Code's own skills in its list, and the tool for a code review's findings.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import { play } from './play.ts'

const { asksFor, listWithout, ownIn, ownNames, reviews, startsLean } = await import('../../plugins/model-router/hooks/core/lean.ts')
const { definitionOf } = await import('../../plugins/model-router/hooks/core/agents.ts')

const HEAD = 'The following skills are available for use with the Skill tool:\n\n'
const OWN = ['- code-review: Review the diff.\n', '- claude-api: Reference.\nTRIGGER - read first.\nSKIP only then.\n', '- ship-local (ship): On GitHub.\n', '- run: Launch the app.']
const THEIRS = ['- deploy: Ships it.\n', '- kit:own: A plugin\'s.\n', '- apps/web:check: Checks.\n']
const builtin = (...names: string[]) => names.map(name => ({ name, source: 'builtin' }))
const COMMANDS = [...builtin('code-review', 'claude-api', 'ship-local', 'run', 'model', 'compact'), { name: 'deploy', source: 'user' }, { name: 'kit:own', source: 'plugin' }]
const own = ownNames(COMMANDS)
const cut = (list: string, names = own): string | null => listWithout(list, ownIn(list, names))

test('the rows of Claude Code\'s own skills go, with the lines that their texts go on over, and all others stay word for word', () => {
  assert.equal(cut(HEAD + OWN.join('')), null, 'with no other there is no list')
  assert.equal(cut(HEAD + [THEIRS[0], ...OWN.slice(0, 2), ...THEIRS.slice(1), ...OWN.slice(2)].join('')), (HEAD + THEIRS.join('')).trimEnd())
  const theirs = HEAD + THEIRS.join('')
  assert.equal(cut(theirs), theirs)
  for (const text of ['', 'No rows here.', `${HEAD}* run: another mark`]) assert.equal(cut(text), text, 'a text this can\'t read stays')
  assert.equal(cut(`${HEAD}- run\n- deploy\n- code-review`), `${HEAD}- deploy`, 'rows with a name alone')
  assert.equal(cut(`${HEAD}- deploy: Ships.\n- run: Launch.\n\nThis adds to the list above.`), `${HEAD}- deploy: Ships.\n\nThis adds to the list above.`, 'what a blank line sets apart is no row\'s')
  assert.equal(cut(`${HEAD}- run the tests first\n- run: Launch.`), `${HEAD}- run the tests first`, 'a line that only begins like a row')
})

test('a skill that shares its name with one of Claude Code\'s own is never taken out', () => {
  assert.deepEqual([...ownNames([...builtin('run', 'init'), { name: 'run', source: 'user' }])], ['init'])
  assert.deepEqual([...ownNames([...builtin('run'), { name: 'run', source: 'plugin' }, { name: 'init', source: 'mcp' }])], [])
  const twice = `${HEAD}- run: Launch.\n- run: Mine.`
  assert.equal(cut(twice), twice, 'two rows of one name, though the commands tell of one')
})

test('a brief asks for a skill by that word, a slash, quotes or a name of two words, and not by a plain word', () => {
  const names = new Set(['run', 'code-review', 'init'])
  for (const brief of ['Use the right skill.', 'Load your Skills first', 'See .claude/skills/x/SKILL.md', 'Do a code-review of it', 'Start with /code-review.', 'Then /run', 'Type `run` first', 'the "init" one', '/init.']) assert.ok(asksFor(brief, names), brief)
  for (const brief of ['Run the tests and run the linter', 'run', 'Look into src/run/a.ts, ./run and /run/user', 'bin/init.sh', '/init.sh', 'upskilled', 'precode-reviewer', '']) assert.ok(!asksFor(brief, names), brief)
})

test('an agent keeps the whole list where its file speaks of skills or can\'t be read, and a teammate always', () => {
  const file = (text: string) => definitionOf('mine', { source: 'projectSettings', description: 'd' }, [{ path: 'mine.md', text: `---\nname: mine\ndescription: d\n${text}` }])
  assert.ok(startsLean('mine', 'subagent', file('---\nHelp.')))
  for (const text of ['skills: deploy\n---\nHelp.', 'tools: Read, Skill\n---\nHelp.', 'tools: Read, ReportFindings\n---\nHelp.', '---\nUse the deploy skill.']) assert.ok(!startsLean('mine', 'subagent', file(text)), text)
  const builtIn = { source: 'builtin', name: 'general-purpose' }
  assert.deepEqual((['subagent', 'workflow', 'teammate'] as const).map(kind => startsLean('general-purpose', kind, builtIn)), [true, true, false])
  assert.ok(!startsLean('gone', 'subagent', definitionOf('gone', { source: 'plugin', description: 'd' }, [])), 'no file was found')
  assert.deepEqual([startsLean('workflow-subagent', 'workflow', null), startsLean('some-role', 'workflow', null), startsLean('workflow-subagent', 'subagent', null)], [true, false, false])
})

const LIST = HEAD + [...THEIRS, ...OWN].join('')
const SHORT = (HEAD + THEIRS.join('')).trimEnd()
/** A play whose main conversation read `rules`, and what an agent called with `input` gets as its list, first and after a compaction. */
const started = async (how: Parameters<typeof play>[0] = {}, rules = '') => {
  const s = await play(how)
  s.engine.commands = COMMANDS
  if (rules) await s.attached('instructions', rules)
  const lists = async (input: object = {}, more: object = {}, list = LIST): Promise<(string | null)[]> => {
    const got: (string | null)[] = []
    await s.agent(input, { ...more, work: async (id: string) => { for (let n = 0; n < 2; n++) got.push(await s.attached('skill_listing', list, id)) } })
    return got
  }
  return { ...s, lists }
}

test('an agent starts without Claude Code\'s own skills, also after its conversation was compacted, and the main conversation keeps them', async () => {
  const { lists, attached } = await started()
  assert.equal(await attached('skill_listing', LIST), LIST)
  for (const input of [{}, { subagent_type: 'Explore' }, { subagent_type: 'Plan', model: 'haiku' }]) assert.deepEqual(await lists(input), [SHORT, SHORT])
  assert.deepEqual(await lists({}, {}, HEAD + OWN.join('')), [null, null])
  assert.deepEqual(await lists({}, { workflow: true, kind: { spawn: { subagentType: 'workflow-subagent' } } }), [SHORT, SHORT], 'a stage finds its prompt inside a text of Claude Code\'s own')
  const nested = `${HEAD}- sub:check: Of a folder's own.`
  assert.deepEqual(await lists({}, {}, nested), [nested, nested], 'a list that comes as the agent reads there')
})

test('the list stays whole for a brief or a CLAUDE.md that asks for a skill, a fork, a teammate, with routing off, and where nothing tells', async () => {
  const s = await started()
  assert.deepEqual(await s.lists({ prompt: 'Do it, then /run.' }), [LIST, LIST])
  assert.deepEqual(await s.lists({ prompt: 'Do it. Run the tests.' }), [SHORT, SHORT])
  assert.deepEqual(await s.lists({ subagent_type: 'fork' }), [LIST, LIST])
  assert.deepEqual(await s.lists({}, { kind: { spawn: { isTeammate: true } } }), [LIST, LIST])
  assert.deepEqual(await s.lists({ subagent_type: 'kit:helper' }, { kind: { offer: { source: 'plugin', provider: { plugin: 'kit@inline' } } } }), [LIST, LIST], 'a file nobody found')
  assert.equal(await s.attached('skill_listing', LIST, 'unknown'), LIST, 'an agent this load of the mod saw no start of')
  assert.deepEqual(await (await started({}, 'Always use the claude-api skill.')).lists(), [LIST, LIST])
  assert.deepEqual(await (await started({}, 'Write tests.')).lists(), [SHORT, SHORT])
  assert.deepEqual(await (await started({ options: { routing_mode: 'off' } })).lists(), [LIST, LIST])
  Object.defineProperty(s.engine, 'commands', { get: () => { throw new Error('no commands') } })
  assert.deepEqual(await s.lists(), [LIST, LIST])
})

test('of two agents that start at once with one prompt, the one that has to keeps the whole list', async () => {
  const s = await started()
  const [, mates] = await Promise.all([s.lists({ prompt: 'same' }), s.lists({ prompt: 'same' }, { kind: { spawn: { isTeammate: true } } })])
  assert.deepEqual(mates, [LIST, LIST])
})

test('an agent isn\'t shown the tool for a code review\'s findings, unless its brief, its file or a CLAUDE.md speaks of that review', async () => {
  const shown = async (how: Parameters<typeof play>[0] = {}, rules = '', input: object = {}, more: object = {}): Promise<unknown[]> => {
    const s = await started(how, rules)
    const got: unknown[] = []
    // Asked ahead of the first request, and again later, as once the list is there.
    const ask = async (id: string) => got.push((await s.fire('tool.offer', { tool: 'ReportFindings', provider: { plugin: 'core@builtin' }, for: 'list', agentId: id }, async () => ({ isOffered: true }))).isOffered)
    await s.agent(input, { ...more, work: async (id: string) => { await ask(id); await s.attached('skill_listing', LIST, id); await ask(id) } })
    return got
  }
  for (const input of [{}, { subagent_type: 'Explore' }, { prompt: 'Review the code for bugs.' }]) assert.deepEqual(await shown({}, '', input), [false, false])
  for (const prompt of ['Run /code-review.', 'Hand each over with ReportFindings.']) assert.deepEqual(await shown({}, '', { prompt }), [true, true], prompt)
  assert.deepEqual(await shown({}, 'Use code-review before a commit.'), [true, true])
  assert.deepEqual(await shown({}, '', { subagent_type: 'fork' }), [true, true])
  assert.deepEqual(await shown({}, '', {}, { kind: { spawn: { isTeammate: true } } }), [true, true])
  assert.deepEqual(await shown({ options: { routing_mode: 'off' } }), [true, true])
  assert.ok(!reviews('Do the skill of a code review'))
  const { fire } = await started()
  const main = await fire('tool.offer', { tool: 'ReportFindings', provider: { plugin: 'core@builtin' }, for: 'list' }, async () => ({ isOffered: true }))
  assert.ok(main.isOffered, 'the main conversation')
})
