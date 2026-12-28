// What brings the ask for a check and what settles it: one table, played through the mod and through the settings hooks.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, realpathSync, rmSync, utimesSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { after, test } from 'node:test'
import type { Host } from '../../plugins/model-router/classic/machine.ts'
import { ROOT } from './load.ts'
import { play } from './play.ts'

const { answer } = await import('../../plugins/model-router/classic/events.ts')
const { Store } = await import('../../plugins/model-router/classic/store.ts')

/** One tool call. `writes` and `removes` are files that it changes. `beside` is what another agent does from its start to its end while the call goes on, once it has written, and
 *  `ahead` the same before it writes. */
type Step = { tool: string; path?: string; command?: string; output?: string; writes?: string; removes?: string; beside?: Step[]; ahead?: Step[] }
type Who = 'Claude' | 'agent' | 'reviewer'
/** What came of a row: whether Claude is asked for a check as its turn ends, and the last command, or the review, that settled the work before it. */
type Seen = { asks: boolean; settledBy?: string | undefined }
/** `but`: where one of the two gives another answer on purpose, and why. */
type Row = Seen & { when: string; life: [Who, ...Step[]][]; but?: Partial<Record<Path, Seen>> & { why: string } }
type Path = 'mod' | 'hooks'

const runs = (command: string, output = 'ok', more: Partial<Step> = {}): Step => ({ tool: 'Bash', command, output, ...more })
const saves = (path: string): Step => ({ tool: 'Write', path, writes: path })
const reads = (path: string, output = 'x'): Step => ({ tool: 'Read', path, output })
const [FAILED, MISSING, PASSED] = ['Exit code 1\n1 failing', 'Exit code 127\nsh: npm: command not found', '1\t# pass 1\n2\t# fail 0\n3\t\n4\t[exited with code 0]']
const AWAY = 'Command running in background with ID: b1. Output is being written to: /t/b1.output. If it exits'

const [passes, fails] = [runs('npm test'), runs('npm test', FAILED)]
/** An agent that changes code before the rest of its row, so that something waits for a check. */
const open: [Who, Step] = ['agent', saves('a.ts')]

const ROWS: Row[] = [
  { when: 'an agent changed code', life: [open], asks: true },
  { when: 'an agent changed a document', life: [['agent', saves('notes.md')]], asks: false },
  { when: 'Claude changed code itself', life: [['Claude', saves('a.ts')]], asks: false },
  { when: "an agent's command wrote code", life: [['agent', runs('./gen.sh', 'ok', { writes: 'b.ts' })]], asks: true },
  { when: "an agent's command wrote a document", life: [['agent', runs('./gen.sh', 'ok', { writes: 'notes.md' })]], asks: false },
  { when: "an agent's command deleted code", life: [['agent', runs('./clean.sh', 'ok', { removes: 'c.ts' })]],
    asks: true, but: { hooks: { asks: false }, why: 'the settings hooks look only once the agent stops, and by then a file that is gone has no time to go by' } },

  // Whose check it is, and how it went.
  { when: 'the agent checks its own work', life: [['agent', saves('a.ts'), passes]], asks: false, settledBy: 'npm test' },
  { when: 'its check fails', life: [['agent', saves('a.ts'), fails]], asks: true },
  { when: 'its check fails and then passes', life: [['agent', saves('a.ts'), fails, runs('npm run lint')]], asks: false, settledBy: 'npm run lint' },
  { when: 'it changes the code again after its check', life: [['agent', saves('a.ts'), passes, saves('a.ts')]], asks: true, settledBy: 'npm test' },
  { when: "another agent's check of it never began", life: [open, ['agent', runs('npm test', MISSING)]], asks: true },
  { when: 'its check fails behind a pipe', life: [['agent', saves('a.ts'), runs('npm test | tail', '1 failing')]], asks: true },
  { when: 'Claude runs the check', life: [open, ['Claude', passes]], asks: false, settledBy: 'npm test' },
  { when: "Claude's check fails", life: [open, ['Claude', fails]], asks: false, settledBy: 'npm test' },
  { when: 'Claude runs something else', life: [open, ['Claude', runs('npm run build')]], asks: true },
  { when: 'another agent does nothing', life: [open, ['agent']], asks: true },
  { when: 'the check of another agent passes', life: [open, ['agent', passes]], asks: false, settledBy: 'npm test' },
  { when: 'the check of another agent fails', life: [open, ['agent', fails]], asks: false, settledBy: 'npm test' },
  { when: 'a reviewer reads the code', life: [open, ['reviewer', reads('a.ts')]], asks: false, settledBy: 'the review' },

  // An agent's failed check settles nothing once that agent has changed something itself.
  { when: 'another agent writes a document, and its check fails', life: [open, ['agent', saves('notes.md'), fails]], asks: true },
  { when: "another agent's command writes a document, and its check fails", life: [open, ['agent', runs('./gen.sh', 'ok', { writes: 'notes.md' }), fails]], asks: true },
  { when: 'another agent writes a document in the command whose check fails, and fails again once more code was changed',
    life: [open, ['agent', runs('echo x > notes.md && npm test', FAILED, { writes: 'notes.md', beside: [saves('c.ts')] }), fails]], asks: true, settledBy: 'echo x > notes.md && npm test' },
  { when: "another agent's command writes code, and its check fails", life: [open, ['agent', runs('./gen.sh', 'ok', { writes: 'b.ts' }), fails]], asks: true },
  { when: 'another agent fails one check, and one that passes follows', life: [open, ['agent', saves('notes.md'), fails, runs('npm run lint')]], asks: false, settledBy: 'npm run lint' },

  // What a check writes itself.
  { when: 'a failed check writes a report', life: [open, ['agent', runs('npm test', FAILED, { writes: 'report.csv' })]], asks: false, settledBy: 'npm test' },
  { when: 'a failed check writes a snapshot that is code', life: [open, ['agent', runs('npm test', FAILED, { writes: 'snap.ts' })]], asks: false, settledBy: 'npm test' },
  { when: 'a failed check writes a snapshot, and another one fails', life: [open, ['agent', runs('npm test', FAILED, { writes: 'snap.ts' }), runs('npm run lint', FAILED)]], asks: false, settledBy: 'npm run lint' },
  { when: 'a failed check writes code again that a command of its agent wrote before', life: [open, ['agent', runs('./gen.sh', 'ok', { writes: 'snap.ts' }), runs('npm test', FAILED, { writes: 'snap.ts' })]], asks: true,
    but: { hooks: { asks: false, settledBy: 'npm test' }, why: 'the settings hooks look only once the agent stops, and a file has just the time of its last write, which is then that of the check' } },
  { when: 'a command changes code, and the check in it fails', life: [open, ['agent', runs('sed -i s/1/2/ b.ts && npm test', FAILED, { writes: 'b.ts' })]], asks: true, settledBy: 'sed -i s/1/2/ b.ts && npm test' },
  { when: 'a command changes code, and the check in it passes', life: [open, ['agent', runs('sed -i s/1/2/ b.ts && npm test', 'ok', { writes: 'b.ts' })]], asks: false, settledBy: 'sed -i s/1/2/ b.ts && npm test' },

  // In the background a check says how it went only in its output.
  { when: 'a check goes to the background, and nobody reads on', life: [open, ['agent', runs('npm test', AWAY)]], asks: true },
  { when: 'its agent reads there that it passed', life: [open, ['agent', runs('npm test', AWAY), reads('/t/b1.output', PASSED)]], asks: false, settledBy: 'npm test' },
  { when: 'its agent reads there that it goes on', life: [open, ['agent', runs('npm test', AWAY), reads('/t/b1.output', '1\t# pass 1')]], asks: true },
  { when: 'its agent reads there that it failed', life: [open, ['agent', runs('npm test', AWAY), reads('/t/b1.output', '1\t# fail 1\n2\t[exited with code 1]')]], asks: true },
  { when: 'its agent reads the output of another command', life: [open, ['agent', runs('npm test', AWAY), reads('/t/b2.output', PASSED)]], asks: true },
  { when: 'code is changed after it began', life: [['agent', runs('npm test', AWAY), saves('a.ts'), reads('/t/b1.output', PASSED)]], asks: true, settledBy: 'npm test' },
  { when: 'a check of its own goes to the background', life: [['agent', saves('a.ts'), runs('npm test', AWAY), runs('tail -5 /t/b1.output', '# fail 0\n\n[exited with code 0]')]], asks: false, settledBy: 'npm test' },
  { when: 'a check of Claude goes to the background', life: [open, ['Claude', runs('npm test', AWAY)]], asks: false, settledBy: 'npm test' },

  // To run the very file that was changed is a check too.
  { when: 'an agent runs the script it wrote', life: [['agent', saves('ok.py'), runs('python3 ok.py')]], asks: false, settledBy: 'python3 ok.py' },
  { when: 'an agent runs the script that its command wrote', life: [['agent', runs('./gen.sh', 'ok', { writes: 'ok.py' }), runs('python3 ok.py')]], asks: false, settledBy: 'python3 ok.py' },
  { when: 'an agent writes a script that rewrites code', life: [['agent', saves('fix.py'), runs('python3 fix.py', 'ok', { writes: 'b.ts' })]], asks: true, settledBy: 'python3 fix.py' },
  { when: "an agent's check fails, and it changes code and runs a script that another agent wrote", life: [['agent', saves('ok.py')], ['agent', fails, saves('b.ts'), runs('python3 ok.py')]], asks: false, settledBy: 'python3 ok.py' },
  { when: 'the same, where that script came from a command and the check that fails changes the code', life: [['agent', runs('./gen.sh', 'ok', { writes: 'ok.py' })], ['agent', runs('sed -i s/1/2/ b.ts && npm test', FAILED, { writes: 'b.ts' }), runs('python3 ok.py')]], asks: false, settledBy: 'python3 ok.py' },
  { when: 'the same, where the script fails', life: [['agent', saves('ok.py')], ['agent', fails, saves('b.ts'), runs('python3 ok.py', FAILED)]], asks: true, settledBy: 'npm test' },
  { when: 'the same, where that check passes', life: [['agent', saves('ok.py')], ['agent', passes, saves('b.ts'), runs('python3 ok.py')]], asks: true, settledBy: 'npm test' },
  { when: 'the same, where a check passes after the one that fails', life: [['agent', saves('ok.py')], ['agent', fails, runs('npm run lint'), saves('b.ts'), runs('python3 ok.py')]], asks: true, settledBy: 'npm run lint' },
  { when: 'the same, where another agent runs that check', life: [['agent', saves('ok.py')], ['agent', fails], ['agent', saves('b.ts'), runs('python3 ok.py')]], asks: true, settledBy: 'npm test' },
  { when: 'the same, where Claude runs that check', life: [['agent', saves('ok.py')], ['Claude', fails], ['agent', saves('b.ts'), runs('python3 ok.py')]], asks: true, settledBy: 'npm test',
    but: { hooks: { asks: false, settledBy: 'python3 ok.py' }, why: "the settings hooks read Claude's own commands only as its turn ends, so its check hasn't settled the script when the agent runs it" } },
  { when: "Claude runs the script that an agent's command wrote", life: [['agent', runs('./gen.sh', 'ok', { writes: 'ok.py' })], ['Claude', runs('python3 ok.py')]], asks: false, settledBy: 'python3 ok.py' },
  { when: 'Claude runs a script that it wrote before', life: [['Claude', saves('ok.py')], open, ['Claude', runs('python3 ok.py')]], asks: false, settledBy: 'python3 ok.py' },
  { when: 'an agent runs a script that Claude wrote before', life: [['Claude', saves('ok.py')], ['agent', saves('a.ts'), runs('python3 ok.py')]], asks: false, settledBy: 'python3 ok.py',
    but: { hooks: { asks: true }, why: "the settings hooks look for what was changed in the agent's own transcript and on record, and Claude's own edits stand in neither. That costs one ask" } },

  // Side by side.
  { when: 'another agent checks once a long command has written code', life: [['agent', runs('./gen.sh', 'ok', { writes: 'b.ts', beside: [passes] })]], asks: false, settledBy: 'npm test' },
  { when: 'another agent checks before a long command writes code', life: [['agent', runs('./gen.sh', 'ok', { writes: 'b.ts', ahead: [passes] })]], asks: true, settledBy: 'npm test' },
  { when: "another agent's command writes code while a check runs", life: [['agent', runs('npm test', 'ok', { beside: [runs('./gen.sh', 'ok', { writes: 'b.ts' })] })]], asks: true, settledBy: 'npm test' },
  { when: 'another agent changes code while a check runs', life: [['agent', runs('npm test', 'ok', { beside: [saves('a.ts')] })]], asks: true, settledBy: 'npm test' },
]

const [FILES, PAUSE] = [['a.ts', 'c.ts'], 25] // ms, more than a file's time may lie before that of the command that wrote it
const pause = (): Promise<void> => new Promise(done => setTimeout(done, PAUSE))
const isAsk = (said: string): boolean => said.includes('no check has passed on it since')
const isError = ({ output = '' }: Step): boolean => /^Exit code [1-9]/.test(output)
const TYPES = { agent: 'general-purpose', reviewer: 'code-reviewer' }
type Span = { name: string; from: number; to: number }
/** The narrowest of the `spans` that a time on record lies in. */
const spanOf = (spans: Span[], at = 0): string | undefined => spans.filter(({ from, to }) => at >= from && at <= to).sort((a, b) => (a.to - a.from) - (b.to - b.from))[0]?.name

async function throughMod(life: Row['life']): Promise<Seen> {
  const { agent, turn, tool, write, top, engine, book } = await play()
  for (const file of FILES) write(`repo/${file}`, '1')
  const [spans, changes]: [Span[], Map<string, string>] = [[], new Map()]
  const act = async (steps: Step[], agentId?: string): Promise<void> => {
    for (const step of steps) {
      const { tool: name, path = '', command, output, writes, removes, beside, ahead } = step
      await pause()
      const from = Date.now()
      await tool(name, command === undefined ? { file_path: path.startsWith('/') ? path : `${top}/repo/${path}` } : { command }, { agentId, text: output, isError: isError(step), run: async () => {
        if (ahead) await lives('agent', ahead)
        await pause()
        if (writes) write(`repo/${writes}`, String(changes.size))
        if (removes) rmSync(join(top, 'repo', removes))
        if (writes || removes) changes.set(writes ?? removes!, removes ? 'deleted' : FILES.includes(writes!) ? 'modified' : 'untracked')
        engine.changes = [...changes].map(([path, state]) => ({ path, state }))
        if (beside) await lives('agent', beside)
      } })
      if (command) spans.push({ name: command, from, to: Date.now() })
    }
  }
  const lives = async (who: Who, steps: Step[]): Promise<void> => {
    await pause()
    const from = Date.now()
    if (who === 'Claude') return act(steps)
    await agent({ subagent_type: TYPES[who] }, { work: (id: string) => act(steps, id) })
    if (who === 'reviewer') spans.push({ name: 'the review', from, to: Date.now() })
  }
  let settled: number | undefined
  const said = await turn(async () => {
    for (const [who, ...steps] of life) await lives(who, steps)
    settled = (await book()).work?.settled
  })
  return { asks: isAsk(said.join('\n')), settledBy: spanOf(spans, settled) }
}

const top = realpathSync.native(mkdtempSync(join(tmpdir(), 'asks-')))
after(() => rmSync(top, { recursive: true, force: true }))
let made = 0

/** Time is made here: the hooks go by what the transcripts and the files say. */
async function throughHooks(life: Row['life']): Promise<Seen> {
  const root = join(top, String(made++))
  const [repo, data, main] = [join(root, 'repo'), join(root, 'data'), join(root, 'main.jsonl')]
  for (const folder of [repo, data, join(root, 'managed'), join(root, 'agents')]) mkdirSync(folder, { recursive: true })
  for (const file of FILES) writeFileSync(join(repo, file), '1')
  for (const args of [['init', '-q'], ['add', '.'], ['commit', '-qm', 'x']]) execFileSync('git', ['-C', repo, '-c', 'user.name=x', '-c', 'user.email=x@x', '-c', 'commit.gpgsign=false', ...args])
  const host: Host = { env: { CLAUDE_PLUGIN_DATA: data, CLAUDE_PROJECT_DIR: repo }, platform: 'linux', uid: process.getuid?.() ?? null, plugin: join(ROOT, 'plugins/model-router'), managed: join(root, 'managed'), home: join(root, 'home') }
  const common = { session_id: 's1', cwd: repo, prompt_id: 'p1', transcript_path: main }
  let [clock, ids] = [Date.now() - 60_000, 0]
  const later = (): number => clock += 100
  const spans: Span[] = []
  const row = (type: string, at: number, message: object): string => JSON.stringify({ type, timestamp: new Date(at).toISOString(), cwd: repo, message })
  const act = async (steps: Step[], rows: string[]): Promise<void> => {
    for (const step of steps) {
      const { tool, path = '', command, output = 'ok', writes, removes, beside, ahead } = step
      const [id, from] = [`u${++ids}`, later()]
      rows.push(row('assistant', from, { id: `m${id}`, model: 'claude-opus-5-6', content: [{ type: 'tool_use', id, name: tool, input: command === undefined ? { file_path: path.startsWith('/') ? path : join(repo, path) } : { command } }] }))
      if (ahead) await lives('agent', ahead)
      if (writes) {
        writeFileSync(join(repo, writes), id)
        utimesSync(join(repo, writes), later() / 1000, clock / 1000)
      }
      if (removes) rmSync(join(repo, removes))
      if (beside) await lives('agent', beside)
      rows.push(row('user', later(), { content: [{ type: 'tool_result', tool_use_id: id, content: output, is_error: isError(step) }] }))
      if (command) spans.push({ name: command, from, to: clock })
    }
  }
  const mains: string[] = []
  const lives = async (who: Who, steps: Step[]): Promise<void> => {
    if (who === 'Claude') await act(steps, mains)
    writeFileSync(main, mains.join('\n'))
    if (who === 'Claude') return
    const [id, from] = [`a${++ids}`, later()]
    const rows = [row('user', from, { content: 'go' })]
    await act(steps, rows)
    const path = join(root, `agents/agent-${id}.jsonl`)
    writeFileSync(path, rows.join('\n'))
    await answer('stopped', { ...common, agent_id: id, agent_type: TYPES[who], model: 'claude-opus-5-6', last_assistant_message: 'Done.', agent_transcript_path: path }, host, later())
    if (who === 'reviewer') spans.push({ name: 'the review', from, to: clock })
  }
  for (const [who, ...steps] of life) await lives(who, steps)
  const settled = async (): Promise<number | undefined> => (await new Store(data, 's1').load()).book.work.settled
  const before = await settled()
  const asks = isAsk(JSON.stringify(await answer('stop', common, host, later())))
  // Claude's own checks are read as its turn ends, and there the ask goes on record as well.
  return { asks, settledBy: spanOf(spans, asks ? before : await settled()) }
}

for (const [path, played] of [['mod', throughMod], ['hooks', throughHooks]] as const) {
  test(`through the ${path} Claude is asked for a check where the table says so, and the record has what settled the work before`, async () => {
    // A few at a time: with all of them at once, `git` takes longer on a busy machine than the hooks wait for it.
    for (let at = 0; at < ROWS.length; at += 6) {
      await Promise.all(ROWS.slice(at, at + 6).map(async ({ when, life, but, asks, settledBy }) => assert.deepEqual(await played(life), { settledBy: undefined, ...but?.[path] ?? { asks, settledBy } }, when)))
    }
  })
}

test('through the mod code that a command changed just before its check failed waits for one, also where the time of the file lies before that of the command, as it can on Linux', async () => {
  const s = await play()
  s.write('repo/b.ts', '1')
  const said = await s.turn(() => s.agent({}, { work: async (agentId: string) => {
    await pause()
    await s.tool('Bash', { command: 'sed -i s/1/2/ b.ts && npm test' }, { agentId, text: FAILED, isError: true, run: async () => {
      s.write('repo/b.ts', '2')
      const before = (Date.now() - 10) / 1000
      utimesSync(join(s.top, 'repo/b.ts'), before, before)
      s.engine.changes = [{ path: 'b.ts', state: 'modified' }]
    } })
  } }))
  assert.equal(isAsk(said.join('\n')), true)
})
