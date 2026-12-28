// What an agent starts without: the rows of Claude Code's own skills in its list, and the tool for a code review's findings.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import { breaks, play } from './play.ts'

const { asksFor, asksIn, listWithout, NOTHING, ownIn, ownNames, reviews, spareIn, startsLean } = await import('../../plugins/model-router/hooks/core/lean.ts')
const { definitionOf } = await import('../../plugins/model-router/hooks/core/agents.ts')

const HEAD = 'The following skills are available for use with the Skill tool:\n\n'
const OWN = ['- code-review: Review the diff.\n', '- claude-api: Reference.\nTRIGGER - read first.\nSKIP only then.\n', '- ship-local (ship): On GitHub.\n', '- dataviz: Use this skill whenever you draw.\n', '- run: Launch the app.']
const THEIRS = ['- deploy: Ships it.\n', '- kit:own: A plugin\'s.\n', '- apps/web:check: Checks.\n']
const builtin = (...names: string[]) => names.map(name => ({ name, source: 'builtin' }))
const COMMANDS = [...builtin('code-review', 'claude-api', 'ship-local', 'dataviz', 'run', 'model', 'compact'), { name: 'deploy', source: 'user' }, { name: 'kit:own', source: 'plugin' }]
const own = ownNames(COMMANDS)
const cut = (list: string, names = own): string | null => listWithout(list, spareIn(list, ownIn(list, names), NOTHING))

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
  for (const brief of ['Use the right skill.', 'Load your Skills first', 'See .claude/skills/x/SKILL.md', 'Do a code-review of it', 'Start with /code-review.', 'Then /run', 'Type `run` first', 'the "init" one', '/init.']) assert.ok(asksFor(asksIn(brief), names), brief)
  for (const brief of ['Run the tests and run the linter', 'run', 'Look into src/run/a.ts, ./run and /run/user', 'bin/init.sh', '/init.sh', 'upskilled', 'precode-reviewer', '']) assert.ok(!asksFor(asksIn(brief), names), brief)
})

test('an agent keeps the whole list where its file speaks of skills or can\'t be read, and a teammate always', () => {
  const file = (text: string) => ({ source: 'projectSettings', name: 'mine', model: null, asks: asksIn(`---\nname: mine\ndescription: d\n${text}`) })
  assert.ok(startsLean('mine', 'subagent', file('---\nHelp.')))
  for (const text of ['skills: deploy\n---\nHelp.', 'tools: Read, Skill\n---\nHelp.', 'tools: Read, ReportFindings\n---\nHelp.', '---\nUse the deploy skill.']) assert.ok(!startsLean('mine', 'subagent', file(text)), text)
  const builtIn = { source: 'builtin', name: 'general-purpose' }
  assert.deepEqual((['subagent', 'workflow', 'teammate'] as const).map(kind => startsLean('general-purpose', kind, builtIn)), [true, true, false])
  assert.ok(!startsLean('gone', 'subagent', definitionOf('gone', { source: 'plugin', description: 'd' }, [])), 'no file was found')
  assert.deepEqual([startsLean('workflow-subagent', 'workflow', null), startsLean('some-role', 'workflow', null), startsLean('workflow-subagent', 'subagent', null)], [true, false, false])
})

const LIST = HEAD + [...THEIRS, ...OWN].join('')
const SHORT = (HEAD + THEIRS.join('')).trimEnd()
/** The list with some of Claude Code's own rows still in it. */
const shortWith = (...names: string[]): string => (HEAD + [...THEIRS, ...OWN.filter(row => names.some(name => row.startsWith(`- ${name}:`)))].join('')).trimEnd()
/** An agent of the project's, by its file's text. */
const filed = (name: string, text: string, more = '') => ({ files: { [`repo/.claude/agents/${name}.md`]: `---\nname: ${name}\ndescription: x\n${more}---\n${text}\n` } })
const [MINE, AS_MINE] = [{ subagent_type: 'mine' }, { kind: { offer: { source: 'projectSettings' } } }]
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
  breaks(/no commands/)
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

test('a skill whose row says when to use it stays for an agent that is told of its topic, and alone', async () => {
  const s = await started()
  for (const prompt of ['Write a script that calls Claude through the Anthropic SDK.', 'Use claude-opus-5-6 for it.', 'Set ANTHROPIC_API_KEY.', 'Compare two LLMs.']) assert.deepEqual(await s.lists({ prompt }), Array(2).fill(shortWith('claude-api')), prompt)
  for (const prompt of ['Draw a chart of the results.', 'Build the dashboards.', 'A page that visualizes the day']) assert.deepEqual(await s.lists({ prompt }), Array(2).fill(shortWith('dataviz')), prompt)
  assert.deepEqual(await s.lists({ prompt: 'Start the app, take a screenshot, and plot what Haiku said.' }), Array(2).fill(shortWith('claude-api', 'dataviz', 'run')))
  const topics = { 'claude-approvals': ['Tighten the custom classifier for auth.', 'Read .claude/classifiers/security.md first.', 'Edit .claude/approvals.yml.'], 'workflow-authoring': ['Write a script for a workflow that reviews each file.', 'Mend the workflow script.'],
    'update-config': ['Find out why our PreToolUse hook no longer runs.', 'Add a PostToolUse hook.', 'Edit settings.json.'], 'keybindings-help': ['Add a key binding for save.', 'Rebind Ctrl+S.'],
    loop: ['Look at the deploy every 5 minutes.', 'Poll until the build is through.'], 'plugin-authoring': ['Write a mod that shows the time.', 'Add a slash command.'], schedule: ['Add a cron job for the report.', 'Run it on a schedule.'],
    'artifact-design': ['Publish it as an artifact.'], 'artifact-diagramming': ['Publish it as an artifact.'], 'artifact-capabilities': ['Publish it as an artifact.'], 'eval-builder': ['Run the evals again.'] }
  for (const [skill, prompts] of Object.entries(topics)) for (const prompt of prompts) assert.ok(asksIn(prompt).topics.includes(skill), prompt)
  for (const prompt of ['Train the classifier on the new data.', 'Write a script for the release.', 'Call the hook after each use of the tool.']) assert.deepEqual(asksIn(prompt).topics, [], prompt)
  // Claude Code, its files and its folder stand in most briefs and rules.
  for (const prompt of ['Read CLAUDE.md and .claude/rules.', 'This file guides Claude Code (claude.ai/code).', 'See ~/.claude/plans and CLAUDE.local.md', 'Run the tests and start on the parser.']) assert.deepEqual(await s.lists({ prompt }), [SHORT, SHORT], prompt)
  assert.deepEqual(await (await started({}, 'Contents of /repo/CLAUDE.md:\n\nEach chart goes to docs.')).lists(), Array(2).fill(shortWith('dataviz')))
  assert.deepEqual(await (await started(filed('mine', 'You draw graphs.', 'model: haiku\n'))).lists(MINE, AS_MINE), Array(2).fill(shortWith('dataviz')), 'not by the model its file names')
})

test('a row that says when to use its skill stays where nothing here tells its topic', () => {
  const list = `${HEAD}- fresh: Does a thing. Use when the user asks for frobs.\n- plain: Does another.\n- run: Launch.`
  const names = new Set(['fresh', 'plain', 'run'])
  assert.deepEqual([...spareIn(list, names, NOTHING)], ['plain', 'run'])
  for (const row of ['TRIGGER - always', 'Load before writing a page', 'Load it before a page', 'Use this skill whenever asked', 'Triggers on: "x"', 'Use to make one']) assert.equal(spareIn(`${HEAD}- fresh: ${row}`, names, NOTHING).size, 0, row)
  for (const row of ['Use the max level only when asked. It reuses the level you typed last', 'Never call it yourself: only a line that the user types starts it']) assert.equal(spareIn(`${HEAD}- fresh: ${row}`, names, NOTHING).size, 1, row)
})

test('an agent\'s file asks for a skill as a brief does, and one that is read in part keeps the whole list', async () => {
  const lists = async (text: string) => (await started(filed('mine', text))).lists(MINE, AS_MINE)
  assert.deepEqual(await lists('Finish the work. Then run /code-review on the diff.'), [LIST, LIST])
  assert.deepEqual(await lists('Finish the work.'), [SHORT, SHORT])
  assert.deepEqual(await lists('Do it well. '.repeat(2_100)), [LIST, LIST], 'more than is read of a file')
  assert.deepEqual(await lists('Do it well. '.repeat(1_900)), [SHORT, SHORT])
})

test('the other names of a skill ask for it too', async () => {
  const s = await started()
  for (const prompt of ['Then run /review on the branch.', 'End with /ship:review.', 'Then /ship.']) assert.deepEqual(await s.lists({ prompt }), [LIST, LIST], prompt)
  for (const [typed, skill] of [['/proactive 5m look', 'loop'], ['/routines', 'schedule'], ['/ship:steward', 'steward']] as const) assert.ok(asksFor(asksIn(typed), new Set([skill])), typed)
  assert.deepEqual(await s.lists({ prompt: 'Do a review.' }), [SHORT, SHORT])
})

test('of a brief no more is kept than what can name a skill, and of that no more than its topics once the run is over', async () => {
  const text = `Look at the chart in \`run\`, then the well-known part. ${'Secret words. '.repeat(500)}`
  assert.deepEqual(asksIn(text), { all: false, names: ['run', 'well-known'], topics: ['dataviz'] })
  const s = await started()
  let id = ''
  await s.agent({ prompt: 'Draw a chart, then /run.' }, { work: async (its: string) => { id = its } })
  assert.equal(await s.attached('skill_listing', LIST, id), shortWith('dataviz'), 'an agent that was given no list while it ran')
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
  assert.deepEqual(await shown(filed('mine', 'Then hand it over with ReportFindings.'), '', MINE, AS_MINE), [true, true])
  assert.deepEqual(await shown(filed('mine', 'Finish the work. Then run /code-review.'), '', MINE, AS_MINE), [true, true])
  assert.deepEqual(await shown(filed('mine', 'Finish the work.'), '', MINE, AS_MINE), [false, false])
  for (const text of ['Do the skill of a code review', 'Ask the code-reviewer']) assert.ok(!reviews(asksIn(text)), text)
  for (const text of ['/review', '`code-review`', 'ReportFindings']) assert.ok(reviews(asksIn(text)), text)
  const { fire } = await started()
  const main = await fire('tool.offer', { tool: 'ReportFindings', provider: { plugin: 'core@builtin' }, for: 'list' }, async () => ({ isOffered: true }))
  assert.ok(main.isOffered, 'the main conversation')
})
