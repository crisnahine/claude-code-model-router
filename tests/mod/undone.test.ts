// What puts code back to a commit, and whose change that undoes. It stands apart from changes.test.ts, since both take long and Node.js runs files side by side.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { copyOf, gitInit } from './disk.ts'
import { ASKS, play } from './play.ts'

test('code that an agent puts back to a commit brings the ask, but not where it undoes its own change', async () => {
  const me = '-c user.name=x -c user.email=x@x -c commit.gpgsign=false'
  const [mine, edits, checks, back, reset] = ['echo mine > src/a.ts', 'echo 3 > src/a.ts', 'npm test', 'git checkout -- src/a.ts', 'git reset -q --hard HEAD~1']
  const [commits, again, twoBack] = [`${edits}; git ${me} commit -qam more`, `echo 4 > src/a.ts; git ${me} commit -qam again`, 'git reset -q --hard HEAD~2']
  const [spare, remote] = ['git branch spare', 'git update-ref refs/remotes/origin/feature feature; git branch -qD feature']
  const apart = `echo main > src/main.ts; git add -A; GIT_COMMITTER_DATE=2021-01-01T00:00:00Z git ${me} commit -qm main`
  type Other = { mine?: string; other?: string[]; claude?: string; isApart?: boolean; onBranch?: boolean }
  /** The commits that a row starts from. */
  const starts = (folder: string, onBranch = false): void => {
    const commit = (file: string, text: string, date: string, name: string): void => {
      writeFileSync(join(folder, 'src', file), text)
      // Git tidies up in the background after a commit, and a file that it takes away meanwhile ends the copy of this folder.
      execFileSync('sh', ['-c', `git add -A; GIT_COMMITTER_DATE=${date}-01-01T00:00:00Z git ${me} -c maintenance.auto=false commit -qm ${name}`], { cwd: folder })
    }
    mkdirSync(join(folder, 'src'), { recursive: true })
    writeFileSync(join(folder, 'src/keep.ts'), 'keep')
    for (const text of ['1', '2']) commit('a.ts', text, '2020', text)
    if (!onBranch) return
    execFileSync('git', ['switch', '-q', '-c', 'feature'], { cwd: folder })
    commit('theirs.ts', 'theirs', '2021', 'theirs')
    execFileSync('git', ['switch', '-q', 'main'], { cwd: folder })
  }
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
    const { path } = isApart ? s.isolate('one') : { path: `${s.top}/repo` }
    s.engine.copies.set('project', `${s.top}/repo`)
    const { run } = s.$.process
    const compared: string[] = []
    s.$.process.run = async (argv: string[], how: object) => { if (argv.includes('diff')) compared.push(argv.at(-1)!); return run(argv, how) }
    const at = path.slice(s.top.length + 1)
    const sh = (line: string): void => { if (line !== checks) execFileSync('sh', ['-c', line.replace('./undo.sh', back).replace('./slow.sh', `git ${me} commit -qam mine`).replace('gh pr checkout', 'git switch -q feature')], { cwd: path }) }
    if (isApart) starts(path)
    else copyOf(onBranch ? 'feature' : 'two', path, folder => { gitInit(folder); starts(folder, onBranch) })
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
