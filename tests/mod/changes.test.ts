// What a session shows and counts after the person changed something in it: the effort, the model, the conversation or the plugin itself.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { chmodSync, existsSync, readFileSync, rmSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { WINDOWS } from './host.ts'
import { SLOWDOWN } from './load.ts'
import { breaks, play } from './play.ts'

const { movesIn } = await import('../../plugins/model-router/hooks/mod/changes.ts')

/** What `/model-router` says the session runs at, and whether that is estimated. */
const says = async ({ fire }: Awaited<ReturnType<typeof play>>): Promise<string> => {
  const { text } = await fire('command.run', { command: 'model-router', args: '' })
  return `${/ at (\w+) effort/.exec(text)?.[1]}${text.includes('estimated until the next request') ? ', estimated' : ''}`
}

test('in an app an effort that /effort set holds until /effort names another', async () => {
  const session = await play({ isInteractive: true })
  const { clear, fire, step, engine } = session
  const effort = (args: string) => fire('command.run', { command: 'effort', args })
  await effort('max')
  await step({ effort: 'max' })
  assert.equal(await says(session), 'max')
  for (const change of [() => effort(''), () => effort('nonsense'), () => { engine.model = 'claude-sonnet-5-6'; return fire('classic.PostModelSwitch', {}) }, clear]) {
    await change()
    assert.equal(await says(session), 'max, estimated', change.toString())
    await step({ effort: 'max' })
  }
  await effort('auto')
  assert.equal(await says(session), 'medium, estimated')
})

/** An agent at work: what Claude Code lists of it after each answer, and its last answer. */
async function atWork(session: Awaited<ReturnType<typeof play>>, body: (used: (tokens: number) => void) => Promise<void>): Promise<void> {
  const { agent, engine, step, book } = session
  await agent({ model: 'haiku' }, { background: true, work: async (id: string) => {
    const row = engine.agents.find(one => one.id === id)!
    const used = (tokens: number): void => { Object.assign(row, { usage: [{ model: 'haiku', input_tokens: tokens, output_tokens: 0, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }], cost: { usd: tokens / 1e6 }, lastRequest: { model: 'haiku' } }) }
    used(40)
    await step({ agentId: id, model: 'haiku' })
    await body(used)
  } })
  await book()
}

test('an agent whose last answer comes as the session closes counts once', async () => {
  const session = await play()
  await atWork(session, async () => {
    session.$.agent.list = async () => []
    await session.fire('session.end', { reason: 'other', sessionId: 's1', resume: {} })
  })
  const { tokens, runs } = await session.day()
  assert.deepEqual([tokens, runs], [{ haiku: 40 }, { haiku: 1 }])
})

test('an agent on its first run as the plugin is turned off and on again counts once', async () => {
  const session = await play()
  const { reload, fire, engine, day } = session
  await atWork(session, async used => {
    await fire('session.end', { reason: 'unload', sessionId: 's1', resume: {} })
    await reload()
    used(100)
    const { id } = engine.agents[0]!
    await fire('turn.complete', { agentId: id, turnId: id, reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
  })
  const { tokens, runs } = await day()
  assert.deepEqual([tokens, runs], [{ haiku: 110 }, { haiku: 1 }])
})

test('in a terminal the effort the logo shows anew counts from the moment it is drawn', async () => {
  const session = await play({ isInteractive: true })
  const logo = (model: string) => session.fire('ui.render', { component: 'Welcome', props: { model, agent: null, isLive: true } })
  await session.step({ effort: 'medium' })
  await logo('Opus 5.6 with high effort')
  assert.equal(await says(session), 'high, estimated')
  await session.step({ effort: 'high' })
  assert.equal(await says(session), 'high')
  await logo('Opus 5.6')
  assert.equal(await says(session), 'medium, estimated')
})

test('what an agent changes in a copy of another repository is no work on this project', async () => {
  for (const isOther of [true, false]) {
    const { $, agent, turn, tool, write, isolate, top } = await play()
    const { detect } = $.vcs
    const asked = await turn(async () => {
      await agent({}, { work: async (id: string) => {
        const { path } = isolate(id, 'copies/one')
        if (isOther) $.vcs.detect = async (how: { path: string }) => (how.path === path ? { vcs: 'git', root: path, mainRoot: `${top}/other` } : detect(how))
        await tool('Write', { file_path: `${path}/a.py` }, { agentId: id, run: async () => write('copies/one/a.py', '1') })
      } })
    })
    assert.equal(asked.some(line => line.includes('no check has passed on it since')), !isOther, String(isOther))
  }
})

test('code that an agent edits while its own long command and a check go on still waits for a check, also over a /clear and in a worktree of its own', async () => {
  const pause = (): Promise<void> => new Promise(done => setTimeout(done, 30))
  for (const isApart of [false, true]) {
    const s = await play()
    const said = await s.turn(() => s.agent({}, { background: true, work: async (agentId: string) => {
      const at = isApart ? s.isolate(agentId).path.slice(s.top.length + 1) : 'repo'
      let [wrote, edited] = [(): void => {}, (): void => {}]
      const [hasWritten, hasEdited] = [new Promise<void>(done => { wrote = done }), new Promise<void>(done => { edited = done })]
      const command = s.tool('Bash', { command: './gen.sh' }, { agentId, run: async () => {
        s.write(`${at}/b.ts`, '1')
        s.engine.changes = [{ path: 'b.ts', state: 'untracked' }]
        wrote()
        await hasEdited
      } })
      await hasWritten
      await pause()
      await s.tool('Bash', { command: 'npm test' }, { agentId, run: async () => {
        await pause()
        await s.tool('Edit', { file_path: `${s.top}/${at}/a.ts` }, { agentId, run: async () => s.write(`${at}/a.ts`, '1') })
        edited()
        await command
      } })
      await s.rest()
      if (isApart) await s.tool('Bash', { command: 'npm test' })
      else await s.clear()
    } }))
    assert.ok(said.some(line => line.includes(ASKS)), isApart ? 'in a worktree' : 'over a /clear')
  }
})

test('code that an agent\'s command committed is noticed whatever the command is called, and among hundreds of other changes', async () => {
  const lives: [string, boolean, (put: (path: string) => void, git: (...args: string[]) => string) => void][] = [
    ['git cherry-pick feat', true, (put, git) => { put('a.py'); git('add', '-A'); git('commit', '-qm', 'done') }],
    ['sh scripts/save.sh', true, (put, git) => { put('.eslintrc.js'); git('add', '-A'); git('commit', '-qm', 'done') }],
    ['./gen.sh', true, put => { for (let n = 0; n < 250; n++) put(`doc${n}.md`); put('z.py') }],
    ['./gen.sh', true, put => { for (let n = 0; n < 250; n++) put(`dist/made${n}.js`); put('z.py') }],
    ['./gen.sh', false, put => { for (let n = 0; n < 250; n++) put(`doc${n}.md`) }],
  ]
  for (const [command, isAsked, change] of lives) {
    const { agent, turn, tool, write, isolate } = await play()
    const asked = await turn(() => agent({}, { work: async (id: string) => {
      const { git } = isolate(id, 'copies/one')
      await tool('Bash', { command }, { agentId: id, run: async () => change(path => write(`copies/one/${path}`, '1'), git) })
    } }))
    assert.equal(asked.some(line => line.includes('no check has passed on it since')), isAsked, `${command}: ${change}`)
  }
})

/** What Claude reads beside the report of an agent that did `work`, and at the end of the turn, on Windows. */
async function onWindows(windows: typeof WINDOWS[number], work: (session: Awaited<ReturnType<typeof play>>, id: string) => Promise<unknown>): Promise<{ beside: string; isAsked: boolean }> {
  const session = await play({ windows })
  let beside: string[] = []
  const asked = await session.turn(async () => { beside = (await session.agent({}, { work: (id: string) => work(session, id) })).context })
  return { beside: beside.join('\n'), isAsked: asked.some(line => line.includes('no check has passed on it since')) }
}
const named = (beside: string): string | undefined => /not through a file tool: `(.*?)`\. /.exec(beside)?.[1]

test('on Windows an agent\'s change is noticed however the session, Git and Claude Code spell its path', async () => {
  for (const windows of WINDOWS) {
    const [about, top] = [JSON.stringify(windows), windows.session]
    const gitBash = top.replaceAll('\\', '/').replace(/^(\w):/, (_, drive: string) => `/${drive.toLowerCase()}`)
    for (const path of [`${top}\\repo\\src\\a.py`, `${windows.git}/repo/src/a.py`, `${gitBash}/repo/src/a.py`]) {
      const { isAsked } = await onWindows(windows, ({ tool, write }, id) => tool('Write', { file_path: path }, { agentId: id, run: async () => write('repo/src/a.py', '1') }))
      assert.ok(isAsked, `${path} ${about}`)
    }
    const { beside, isAsked } = await onWindows(windows, ({ tool, write, engine }, id) => tool('PowerShell', { command: '.\\gen.ps1' }, { agentId: id, run: async () => {
      write('repo/src/a.py', '1')
      engine.changes = [{ path: 'src/a.py', state: 'untracked' }]
    } }))
    assert.deepEqual([named(beside), isAsked], ['src/a.py', true], about)
  }
})

test('on Windows an agent\'s work in a worktree of its own is noticed however its path is spelled, and only its own check covers it', async () => {
  breaks(/Command failed: git/)
  for (const windows of WINDOWS) {
    for (const at of ['repo/.claude/worktrees/agent-a1', 'copies/one']) {
      for (const how of at === 'copies/one' ? ['shell', 'gone'] : ['tool', 'shell', 'commit', 'gone', 'checked']) {
        const { beside, isAsked } = await onWindows(windows, async ({ tool, write, isolate, base }, id) => {
          const { path, git } = isolate(id, at)
          const [name, input] = how === 'tool' ? ['Write', { file_path: `${path}/a.py`.replaceAll('/', '\\') }] : ['Bash', { command: 'sed -i s/1/2/ a.py && git commit -am done' }]
          await tool(name, input, { agentId: id, run: async () => {
            write(`${at}/a.py`, '1')
            if (how === 'commit') git('add', '-A'), git('commit', '-qm', 'done')
          } })
          if (how === 'gone') await tool('Bash', { command: 'git worktree remove' }, { agentId: id, run: async () => { git('-C', `${base}/repo`, 'worktree', 'remove', '--force', `${base}/${at}`) } })
          await tool('Bash', { command: 'npm test' }, how === 'checked' ? { agentId: id } : { text: 'sh: npm: command not found', isError: true })
        })
        const about = `${how} at ${at} ${JSON.stringify(windows)}`
        assert.equal(isAsked, how !== 'checked', about)
        assert.equal(named(beside), how === 'tool' ? undefined : `${at === 'copies/one' ? '' : '.claude/worktrees/agent-a1/'}a.py`, about)
      }
    }
  }
})

test('on Windows to run the file an agent wrote is its check, however the command spells its path', async () => {
  for (const windows of WINDOWS) {
    const isAsked = async (shell: string, command: string) => (await onWindows(windows, async ({ tool, write, top }, id) => {
      await tool('Write', { file_path: `${top}\\repo\\src\\made.py` }, { agentId: id, run: async () => write('repo/src/made.py', '1') })
      await tool(shell, { command }, { agentId: id })
    })).isAsked
    for (const [shell, command] of [['Bash', 'python3 src/made.py'], ['Bash', `python3 "${windows.session}\\repo\\src\\made.py"`], ['Bash', `cd ${windows.git}/repo/src && python3 made.py`],
      ['Bash', `python3 ${windows.git.replace('C:', '/c')}/repo/src/made.py`], ['PowerShell', 'python .\\src\\made.py'], ['PowerShell', `python "${windows.session}\\repo\\src\\made.py"`], ['PowerShell', 'cd SRC; python made.py']] as const) {
      assert.equal(await isAsked(shell, command), false, `${command} ${JSON.stringify(windows)}`)
    }
    assert.equal(await isAsked('PowerShell', 'python .\\src\\other.py'), true)
  }
})

const ASKS = 'no check has passed on it since'

test('code that an agent deletes or moves brings the ask, and what was gone before its command does not', async () => {
  const commits = '-c user.name=x -c user.email=x@x -c commit.gpgsign=false commit -qm more'
  const [passed, failed] = [{ text: '# pass 1' }, { text: 'Exit code 1\n# fail 1', isError: true }]
  for (const [command, isAsked, { before = '', ...result } = {}] of [
    ['rm src/a.ts', true], ['git rm -q src/a.ts', true], ['mv src/a.ts lib/c.ts', true], ['git mv src/a.ts lib/c.ts', true], ['rm -r src', true],
    [`git rm -q src/a.ts && git ${commits}`, true], [`git mv src/a.ts lib/c.ts && git ${commits}`, true], [`rm -r src && git ${commits} -a`, true],
    ['rm src/a.ts && npm test', true, failed], ['rm src/a.ts && npm test', false, passed], ['npm test', false, failed],
    ['rm notes.md', false], ['rm -r dist', false], ['rm src/new.ts', false],
    ['mkdir src/__pycache__', false, { before: 'rm src/a.ts' }], ['touch log.txt', false, { before: 'rm -r src' }], [`touch src/log.txt; git ${commits} -a`, false, { before: 'rm src/a.ts' }],
    ['rm src/b.ts', true, { before: 'rm src/a.ts' }],
  ] as [string, boolean, { before?: string; text?: string; isError?: boolean }?][]) {
    const s = await play()
    const said = await s.turn(() => s.agent({}, { background: true, work: async (id: string) => {
      const { path, git } = s.isolate(id)
      const at = path.slice(s.top.length + 1)
      for (const file of ['src/a.ts', 'src/b.ts', 'lib/keep.ts', 'dist/out.js', 'notes.md']) s.write(`${at}/${file}`, file)
      const runs = (line: string): void => { execFileSync('sh', ['-c', line.replace('npm test', 'rm -f lib/keep.ts')], { cwd: path }) }
      git('add', '-Af')
      runs(`GIT_COMMITTER_DATE=2020-01-01T00:00:00Z git ${commits}`)
      s.write(`${at}/src/new.ts`, 'new')
      if (before) runs(before)
      await new Promise(done => setTimeout(done, 30)) // a file's time counts from 20 ms before the command
      await s.tool('Bash', { command }, { agentId: id, ...result, run: async () => runs(command) })
    } }))
    assert.equal(said.some(line => line.includes(ASKS)), isAsked, `${before ? `${before}, then ` : ''}${command}: ${result.text}`)
  }
})

test('code that an agent puts back to a commit brings the ask, but not where it undoes its own change', async () => {
  const me = '-c user.name=x -c user.email=x@x -c commit.gpgsign=false'
  const [mine, edits, checks, back, reset] = ['echo mine > src/a.ts', 'echo 3 > src/a.ts', 'npm test', 'git checkout -- src/a.ts', 'git reset -q --hard HEAD~1']
  const [commits, again, twoBack] = [`${edits}; git ${me} commit -qam more`, `echo 4 > src/a.ts; git ${me} commit -qam again`, 'git reset -q --hard HEAD~2']
  const [spare, remote] = ['git branch spare', 'git update-ref refs/remotes/origin/feature feature; git branch -qD feature']
  const apart = `echo main > src/main.ts; git add -A; GIT_COMMITTER_DATE=2021-01-01T00:00:00Z git ${me} commit -qm main`
  type Other = { mine?: string; other?: string[]; claude?: string; isApart?: boolean; onBranch?: boolean }
  for (const [lines, isAsked, { mine: own = '', other = [], claude, isApart = false, onBranch = false } = {}] of [
    [[back], true, { mine }], [['git restore src/a.ts'], true, { mine }], [[`git ${me} stash`], true, { mine }], [['git reset -q --hard'], true, { mine }],
    [[back], true, { mine: 'rm src/a.ts' }], [['git reset -q --hard'], true, { mine: 'echo 1 > src/new.ts; git add src/new.ts' }], [[back], false], [['ls'], false, { mine }],
    [[reset, 'touch log.txt', 'touch log.txt'], true], [['git checkout -q HEAD~1'], true], [[reset], false, { isApart: true }], [['git reset -q --soft HEAD~1'], false], [['git checkout -q -b other'], false, { mine }],
    [['git add src', `git ${me} commit -qm mine`], false, { mine }], [[`git ${me} commit -qam mine`], false, { mine: 'rm src/a.ts' }],
    [[edits, checks, back], false], [['Edit', back], true], [['Edit', checks, back], false],
    // Whose commit goes. The person makes theirs in a terminal of their own, also while a command of the agent runs.
    [[commits, checks, reset], false], [[commits, checks, 'touch log.txt', reset], false], [[commits, again, checks, twoBack], false],
    [['touch log.txt', 'person commits', reset], true], [['touch log.txt', 'person commits', 'touch log.txt', reset], true], [['touch log.txt', 'person commits', 'git add src', reset], true],
    [['touch log.txt', 'person commits', commits, checks, twoBack], true], [['./slow.sh', reset], true, { mine }], [[commits, checks, 'person commits', reset], true], [[reset], true, { other: [commits, checks] }], [[again, checks, twoBack], true, { other: [commits, checks] }],
    // The person's commit stands on a branch of theirs, which a switch leaves as it is and a reset shortens.
    ...[['git switch -q feature', reset], ['git switch -q feature', 'git reset -q --hard main'], [`git switch -q feature && ${reset}`], ['git switch -q feature && git reset -q --hard main'], ['git checkout -q feature', commits, checks, twoBack],
      [`git switch -q feature; ${commits}`, checks, twoBack]].map((lines): [string[], boolean, Other] => [lines, true, { onBranch: true }]),
    ...[['git switch -q feature', 'git switch -q main'], ['git switch -q feature && git switch -q main'], ['git switch -q feature', commits, checks, reset], ['git switch -q feature', commits, checks, 'git switch -q main'],
      [`git switch -q feature; ${commits}; ${reset}`], ['git merge -q feature', reset]].map((lines): [string[], boolean, Other] => [lines, false, { onBranch: true }]),
    // Another branch of theirs holds the commit too, as one made from the tip or that of an agent's worktree does. It still goes from the branch it was on.
    ...[[reset], [commits, checks, twoBack], ['git switch -q spare', 'git switch -q main', reset], ['git switch -q spare', `git switch -q main && ${reset}`], [`git switch -q spare && git switch -q main && ${reset}`],
      ['git switch -q spare', `git switch -q main && ${reset} && git switch -q -`]].map((lines): [string[], boolean, Other] => [lines, true, { mine: spare }]),
    ...[[commits, checks, reset], ['git switch -q spare', 'git switch -q main'], [commits, checks, 'git switch -q -c own', 'git switch -q main', reset], [commits, checks, 'sleep 1', `git switch -q -c own && ${reset}`], [`${commits}; git switch -q -c own && ${reset}`],
      [`${commits}; git switch -q -c own; ${again}`, checks, twoBack], ['git checkout -q --detach', commits, checks, reset]]
      .map((lines): [string[], boolean, Other] => [lines, false, { mine: spare }]),
    ...[['git switch -q feature', reset], [`git switch -q feature && ${reset}`]].map((lines): [string[], boolean, Other] => [lines, true, { mine: `${spare} feature`, onBranch: true }]),
    [['git switch -q feature', 'git switch -q main; git branch -qD feature'], true, { onBranch: true }], [['git switch -q feature && git switch -q main; git branch -qD feature'], true, { onBranch: true }],
    // The two have gone apart, and what the agent brought in itself it may take out again.
    ...[['git switch -q feature'], ['git switch -q feature', 'git switch -q main'], ['git switch -q feature && git switch -q main'], ['git switch -q feature', commits, checks, reset], [`git switch -q feature; ${commits}`, checks, reset],
      ['gh pr checkout', 'git switch -q main'], [`git ${me} merge -q feature`, reset]].map((lines): [string[], boolean, Other] => [lines, false, { mine: apart, onBranch: true }]),
    ...[['git merge -q origin/feature', reset], ['git checkout -q -b feature origin/feature', 'git switch -q main'], ['git merge -q origin/feature', commits, checks, twoBack]]
      .map((lines): [string[], boolean, Other] => [lines, false, { mine: remote, onBranch: true }]),
    [['git merge -q origin/feature', commits, checks, 'git reset -q --hard HEAD~3'], true, { mine: remote, onBranch: true }],
    // Claude Code tells neither the commit nor the branch where that has such a name.
    ...["'fix#12'", "'stra\u00DFe'"].flatMap(name => [[['touch log.txt', 'person commits', reset], true], [[commits, checks, reset], false], [['git switch -q main', `git switch -q ${name}`], false], [['git switch -q main', reset], true]]
      .map(([lines, isAsked]) => [lines, isAsked, { mine: `git branch -m ${name}; git branch main` }] as [string[], boolean, Other])),
    [[edits, checks, back], true, { mine }], [['Edit', checks, back], true, { mine }],
    [[back], true, { other: [edits, checks] }], [[back], true, { other: ['Edit', checks] }], [['touch log.txt', checks, back], true, { other: ['Edit'] }],
    [['Claude', './undo.sh'], true, { other: ['ls'] }], [['touch log.txt', 'person', back], true], [['Edit', 'Claude', checks, back], true], [['sleep 0.1'], false, { mine, claude: back }],
  ] as [string[], boolean, Other?][]) {
    const s = await play()
    const { path, git } = isApart ? s.isolate('one') : { path: `${s.top}/repo`, git: (...args: string[]) => execFileSync('git', args, { cwd: `${s.top}/repo`, encoding: 'utf8' }) }
    s.engine.copies.set('project', `${s.top}/repo`)
    const { run } = s.$.process
    const compared: string[] = []
    s.$.process.run = async (argv: string[], how: object) => { if (argv.includes('diff')) compared.push(argv.at(-1)!); return run(argv, how) }
    const at = path.slice(s.top.length + 1)
    const sh = (line: string): void => { if (line !== checks) execFileSync('sh', ['-c', line.replace('./undo.sh', back).replace('./slow.sh', `git ${me} commit -qam mine`).replace('gh pr checkout', 'git switch -q feature')], { cwd: path }) }
    for (const text of ['1', '2']) { s.write(`${at}/src/a.ts`, text); s.write(`${at}/src/keep.ts`, 'keep'); git('add', '-A'); sh(`GIT_COMMITTER_DATE=2020-01-01T00:00:00Z git ${me} commit -qm ${text}`) }
    if (onBranch) { git('switch', '-q', '-c', 'feature'); s.write(`${at}/src/theirs.ts`, 'theirs'); git('add', '-A'); sh(`GIT_COMMITTER_DATE=2021-01-01T00:00:00Z git ${me} commit -qm theirs`); git('switch', '-q', 'main') }
    if (own) sh(own)
    const works = (all: string[], beside?: string) => async (id: string): Promise<void> => {
      if (isApart) s.engine.copies.set(id, path)
      for (const line of all) {
        await new Promise(done => setTimeout(done, 30)) // a file's time counts from 20 ms before the command
        const writes = async (): Promise<void> => { s.write(`${at}/src/a.ts`, line) }
        if (line === 'person') await writes()
        else if (line === 'person commits') { await writes(); sh(`GIT_COMMITTER_DATE='@${Math.floor(Date.now() / 1000) - 5} +0000' git ${me} commit -qam mine`) }
        else if (line === 'Edit' || line === 'Claude') await s.tool('Edit', { file_path: `${path}/src/a.ts` }, { ...(line === 'Edit' ? { agentId: id } : {}), run: writes })
        else await s.tool('Bash', { command: line }, { agentId: id, text: line === checks ? '# pass 1' : '', run: async () => { sh(line); if (beside) await s.tool('Bash', { command: beside }, { run: async () => { sh(beside) } }) } })
      }
    }
    const said = await s.turn(async () => {
      if (other.length) await s.agent({ description: 'other' }, { background: true, work: works(other) })
      await s.agent({}, { background: true, work: works(lines, claude) })
    })
    const name = `${own && `${own}, then `}${other.length ? `another agent's ${other.join(', ')}, then ` : ''}${lines.join(', ')}${claude ? ` beside Claude's own ${claude}` : ''}${isApart ? ' in a worktree' : ''}${onBranch ? " where the person's commit is on feature" : ''}`
    assert.equal(said.some(line => line.includes(ASKS)), isAsked, name)
    assert.equal(new Set(compared).size, compared.length, `${name}: two commits are compared once`)
    assert.ok(compared.every(pair => new Set(pair.split('...')).size === 2), `${name}: none is compared with itself`)
  }
})

test('how often a line can move the commit is counted, and however long it is in no time', () => {
  for (const [line, count] of [['git switch feature', 1], ['git -C x reset --hard && git status', 1], ['git fetch; reset', 1], ['reset; git fetch', 0], ['git status', 0], ['gitk merge', 0], ['git committed', 0], ['git commit -m "merge and reset"', 1],
    ['git switch feature && git reset --hard HEAD~1', 2], ['git add .\ngit commit -m x\ngit pull', 2]] as const) assert.equal(movesIn(line), count, line)
  for (const line of [`git commit ${'commit '.repeat(10_000)}${'git x '.repeat(10_000)}`, 'git '.repeat(25_000), 'commit '.repeat(15_000), 'git commit '.repeat(10_000), 'cherry-'.repeat(15_000), 'a'.repeat(100_000)]) {
    const from = process.cpuUsage()
    movesIn(line)
    assert.ok(process.cpuUsage(from).user / 1000 < 200 * SLOWDOWN, line.slice(0, 30))
  }
})

test('where Claude Code says nothing of a working copy, Git is asked itself, starts nothing that the repository names and is left alone once it takes too long', async () => {
  const me = '-c user.name=x -c user.email=x@x -c commit.gpgsign=false'
  /** The project with a repository inside that `.gitmodules` doesn't name, both with programs in their settings. */
  const embeds = async (env: Record<string, string> = {}) => {
    const s = await play({ env })
    const [at, inner, log] = [`${s.top}/repo`, `${s.top}/repo/vendor/x`, join(s.top, 'started')]
    const sh = (line: string, cwd = at): void => { execFileSync('sh', ['-c', line], { cwd, stdio: 'ignore' }) }
    const names = (cwd: string, key: string, then = 'cat'): void => { execFileSync('git', ['config', key, `sh -c 'echo ${key} >> "${log}"; ${then}'`], { cwd }) }
    s.write('repo/vendor/x/c.ts', '1')
    s.write('repo/vendor/x/.gitattributes', '*.ts filter=inner')
    sh(`git init -q; git add -A; git ${me} commit -qm 1`, inner)
    s.write('repo/.gitattributes', '*.ts filter=own\n*.py filter=a=b\n*.js filter=long')
    for (const text of ['1', '2']) {
      for (const file of ['a.ts', 'a.py', 'a.js']) s.write(`repo/src/${file}`, text)
      sh(`git add -A; GIT_COMMITTER_DATE=2020-01-01T00:00:00Z git ${me} commit -qm ${text}`)
    }
    // As long as before, so that Git has to read them.
    for (const file of ['src/a.py', 'src/a.js', 'vendor/x/c.ts']) s.write(`repo/${file}`, '3')
    const plants = (): void => {
      for (const key of ['filter.own.clean', 'filter.a=b.clean', 'filter.long.process']) names(at, key)
      sh('git config filter.own.required true')
      names(at, 'core.fsmonitor', 'false')
      names(inner, 'filter.inner.clean')
    }
    s.engine.copies.set('project', at)
    const { detect } = s.$.vcs
    s.$.vcs.detect = async (how: { path: string }) => ({ ...await detect(how), revision: execFileSync('git', ['rev-parse', 'HEAD'], { cwd: at, encoding: 'utf8' }).trim() })
    s.$.vcs.status = async () => ({ unknown: 'the working copy could not be read' })
    const agent = (lines: string[]) => s.turn(() => s.agent({}, { background: true, work: async (id: string) => {
      for (const line of lines) {
        await new Promise(done => setTimeout(done, 30)) // a file's time counts from 20 ms before the command
        await s.tool('Bash', { command: line }, { agentId: id, run: async () => { sh(line) } })
      }
    } }))
    const started = (): string[] => (existsSync(log) ? [...new Set(readFileSync(log, 'utf8').trim().split('\n'))].sort() : [])
    return { ...s, sh, plants, agent, started }
  }
  const plain = await embeds()
  plain.plants()
  plain.sh('printf 4 > src/a.ts; git status')
  assert.deepEqual(plain.started(), ['core.fsmonitor', 'filter.a=b.clean', 'filter.inner.clean', 'filter.long.process', 'filter.own.clean'], 'what a plain look starts')
  for (const [line, isAsked] of [['touch log.txt', false], ['printf 4 > src/a.ts', true], ['rm src/a.ts', true], ['mkdir lib; echo 1 > lib/new.ts', true], ['git checkout -- src/a.py', true], ['git reset -q --hard HEAD~1', true]] as const) {
    const s = await embeds()
    if (line.includes('reset')) s.sh(`git ${me} commit -qam 3`) // so that the commit alone tells
    if (!line.startsWith('git')) s.plants() // the agent's own git starts them
    assert.equal((await s.agent([line])).some(said => said.includes(ASKS)), isAsked, line)
    assert.deepEqual(s.started(), [], line)
  }
  const partial = await embeds()
  partial.sh(`git config remote.origin.url "ext::sh -c echo% fetch% >>% ${partial.top.replaceAll('\\', '/')}/started"; git config remote.origin.promisor true; git config protocol.ext.allow always; git config extensions.partialClone origin; git config core.repositoryformatversion 1`)
  partial.sh(`GIT_COMMITTER_DATE=2035-01-01T00:00:00Z git ${me} commit -qam 3`) // so that the look reads it
  partial.sh(`tree=$(git rev-parse 'HEAD^{tree}'); rm -f .git/objects/$(echo $tree | cut -c1-2)/$(echo $tree | cut -c3-)`)
  await partial.agent(['printf 4 > src/a.ts'])
  assert.deepEqual(partial.started(), [], 'an object that is not there')
  if (process.platform !== 'win32') { // nor with an older Git, which doesn't know the variable for that
    const [path, real] = [process.env.PATH!, execFileSync('sh', ['-c', 'command -v git'], { encoding: 'utf8' }).trim()]
    partial.write('older/git', `#!/bin/sh\nunset GIT_NO_LAZY_FETCH\nexec "${real}" "$@"\n`)
    chmodSync(`${partial.top}/older/git`, 0o755)
    process.env.PATH = `${partial.top}/older:${path}`
    await partial.agent(['printf 5 > src/a.ts']).finally(() => { process.env.PATH = path })
    assert.deepEqual(partial.started(), [], 'with an older Git')
  }
  partial.sh('git log --name-only; true')
  assert.deepEqual(partial.started(), ['fetch'])
  /** How often Git is asked for its list where it answers `word` in its own way. */
  const asked = async (word: string, answers: () => object): Promise<number> => {
    const s = await embeds()
    const { run } = s.$.process
    let count = 0
    s.$.process.run = async (argv: string[], how: object) => { count += Number(argv.includes('status')); return argv.includes(word) ? answers() : run(argv, how) }
    await s.agent(['touch log.txt', 'printf 4 > src/a.ts', 'touch log.txt'])
    return count
  }
  assert.equal(await asked('status', () => { throw new Error('still running') }), 1)
  assert.equal(await asked('config', () => ({ exitCode: 1, stdout: '' })), 0, 'where the settings are not known')
  assert.equal(await asked('config', () => ({ exitCode: 0, stdout: 'filter.own.cl', isStdoutTruncated: true })), 0, 'or not all of them')
  const hidden = await embeds({ GIT_CONFIG: process.platform === 'win32' ? 'nul' : '/dev/null' })
  hidden.plants()
  await hidden.agent(['printf 4 > src/a.ts'])
  assert.deepEqual(hidden.started(), [], 'or a variable hides them from the list alone')
})

test('Git is asked once as agents start and once after each command that writes, and again only where Claude ran one meanwhile', async () => {
  const s = await play()
  const { $, engine, top, tool, write, rest } = s
  const { status } = $.vcs
  let asked = 0
  const counted = $.vcs.status = async (how: { path: string }) => { asked++; return status(how) }
  const lists = (...gone: string[]): void => { engine.changes = gone.map(path => ({ path, state: 'deleted' })) }
  const deletes = (path: string) => async (): Promise<void> => { rmSync(join(top, 'repo', path)); lists(...engine.changes.map(({ path }) => path), path) }
  const since = (): number => { const was = asked; asked = 0; return was }
  for (const path of ['src/a.ts', 'src/b.ts', 'src/c.ts', 'src/d.ts', 'src/e.ts']) write(`repo/${path}`, path)
  await s.turn(() => Promise.all(['a', 'b', 'c'].map(description => s.agent({ description }, { background: true, work: async () => { await rest() } }))))
  assert.equal(since(), 1, 'three agents at once')
  const settled = async (): Promise<unknown> => tool('Bash', { command: 'npm test' })
  const waits = async (): Promise<boolean> => { const { work } = await s.book(); return (work.edited ?? 0) > (work.settled ?? 0) }
  await s.agent({}, { background: true, work: async (id: string) => {
    const runs = (command: string, run: () => Promise<void>, more = {}) => tool('Bash', { command }, { agentId: id, run, ...more })
    await runs('ls', async () => {}, { isReadOnly: true })
    assert.deepEqual([since(), await waits()], [0, false], 'one that only reads')
    await runs('./gen.sh', deletes('src/a.ts'))
    assert.deepEqual([since(), await waits()], [1, true], 'the first that deletes')
    await settled()
    since()
    await tool('Bash', { command: 'rm src/b.ts' }, { run: deletes('src/b.ts') })
    await runs('./log.sh', async () => { write('repo/src/log.txt', '1') })
    assert.deepEqual([since(), await waits()], [2, false], "after a command of Claude's own")
    await runs('./log.sh', async () => { write('repo/src/more.txt', '1') })
    assert.deepEqual([since(), await waits()], [1, false], 'what the last look told')
    await runs('./log.sh', () => tool('Bash', { command: 'rm src/e.ts' }, { run: deletes('src/e.ts') }))
    assert.equal(await waits(), false, "a file that a command of Claude's own deletes beside it")
    const { run } = $.process
    $.vcs.status = async () => ({ unknown: 'no answer' })
    $.process.run = async () => { throw new Error('still running') }
    await runs('./log.sh', async () => {})
    $.vcs.status = counted
    $.process.run = run
    await runs('./gen.sh', deletes('src/c.ts'))
    assert.equal(await waits(), false, 'where Git gave no answer before')
    await runs('./gen.sh', deletes('src/d.ts'))
    assert.equal(await waits(), true)
  } })
  since()
  await s.turn(() => s.agent({}, { background: true, work: async () => { await rest() } }))
  assert.equal(since(), 1, 'an agent of the next turn')
  const off = await play({ options: { verify_gate: false } })
  off.$.vcs.status = $.vcs.status
  await off.agent({}, { background: true, work: (id: string) => off.tool('Bash', { command: './gen.sh' }, { agentId: id }) })
  assert.equal(since(), 0, 'with verify_gate off')
})
