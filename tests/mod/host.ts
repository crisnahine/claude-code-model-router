// What a mod reads this machine through, as Claude Code answers it: real files under a temporary folder, with settings, variables and
// a store the test sets.
import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, statSync, lstatSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve, win32 } from 'node:path'
import { SLOWDOWN } from './load.ts'

const { slashed } = await import('../../plugins/model-router/hooks/core/world.ts')

const PLUGIN = resolve(import.meta.dirname, '../../plugins/model-router')

const made: string[] = []
process.on('exit', () => { for (const folder of made) rmSync(folder, { recursive: true, force: true }) })

/** A versioned table, as `$.store` and `$.state` keep one. */
export function table() {
  const held = new Map<string, { value: unknown; version: number }>()
  const plain = (value: unknown): unknown => (value === undefined ? undefined : JSON.parse(JSON.stringify(value)))
  return {
    held,
    get: async (key: string, how?: { isVersioned?: boolean }) => {
      const { value, version } = held.get(key) ?? { value: undefined, version: 0 }
      return how?.isVersioned ? { value: plain(value), version } : plain(value)
    },
    set: async (key: string, value: unknown, how?: { ifVersion?: number }) => {
      const version = held.get(key)?.version ?? 0
      if (how?.ifVersion !== undefined && how.ifVersion !== version) return { isSet: false, version }
      held.set(key, { value: plain(value), version: version + 1 })
      return { isSet: true, version: version + 1 }
    },
    delete: async (key: string) => { held.delete(key) },
    keys: async () => [...held.keys()],
  }
}

/** Waits for the clock's next millisecond, so that what comes after it is later than all before it. */
export async function moment(): Promise<void> {
  for (const now = Date.now(); Date.now() <= now;) await new Promise(setImmediate)
}

/** `of` as a mod gets it, and a wait until that mod is at rest. All that a mod waits on goes through `$`, so it is at rest once each of
 *  its calls there is answered and each task it put off to right after a hook has run. */
export function watched(of: any): { $: any; rest: () => Promise<void> } {
  const out = new Map<object, string>()
  const during = (name: string, answer: unknown): unknown => {
    if (!(answer instanceof Promise)) return answer
    out.set(answer, name)
    const over = (): void => { out.delete(answer) }
    answer.then(over, over)
    return answer
  }
  const after = (ms: number, run: () => void): { cancel: () => void } => {
    if (ms) return of.clock.after(ms, run)
    const task = {}
    out.set(task, 'clock.after')
    const timer = of.clock.after(ms, () => { out.delete(task); run() })
    return { cancel: () => { out.delete(task); timer.cancel() } }
  }
  const inside = (space: string): any => new Proxy(of[space], { get: (its, name: string) => {
    const found = its[name]
    if (typeof found !== 'function') return found
    return space === 'clock' && name === 'after' ? after : (...args: unknown[]) => during(`${space}.${name}`, found(...args))
  } })
  const rest = async (): Promise<void> => {
    const until = Date.now() + 10_000 * SLOWDOWN
    do {
      await new Promise(setImmediate)
      if (Date.now() > until) throw new Error(`the mod still waits on ${[...out.values()].join(', ')}`)
    } while (out.size)
  }
  return { $: new Proxy(of, { get: (_, space: string) => (of[space] && typeof of[space] === 'object' ? inside(space) : of[space]) }), rest }
}

/** How a Windows machine spells the folder that a test's files lie in: as the session was started there, as Git answers, and where Claude Code
 *  says that a path leads, null for one it leaves as it was asked. */
export type Windows = { session: string; git: string; real: string | null }
const [LONG, SHORT, GITS] = ['C:\\Users\\runneradmin\\w', 'C:\\Users\\RUNNER~1\\w', 'C:/Users/runneradmin/w']
export const WINDOWS: readonly Windows[] = [{ session: LONG, git: GITS, real: LONG }, { session: 'c:\\users\\RunnerAdmin\\W', git: GITS, real: null }, { session: SHORT, git: GITS, real: null }, { session: SHORT, git: GITS, real: LONG }]
const SPELLED = /^c:\/users\/(?:runner~1|runneradmin)\/w(?=\/|$)/i

export function host({ files = {}, at = 'repo', env = {}, settings = {}, git = true, theirs = false, windows }:
  { files?: Record<string, string | object>; at?: string; env?: Record<string, string>; settings?: Record<string, unknown>; git?: boolean; theirs?: boolean; windows?: Windows } = {}) {
  const base = realpathSync(mkdtempSync(join(tmpdir(), 'mr-host-')))
  made.push(base)
  const top = windows?.session ?? base
  /** Where a path that the mod or Claude Code names lies on this machine. */
  const disk = (path: string): string => {
    if (!windows || path.startsWith(PLUGIN)) return path
    if (!SPELLED.test(slashed(path))) throw new Error(`the look at ${path} failed: ENOENT`)
    return join(base, slashed(path).replace(SPELLED, ''))
  }
  const place = (path: string): string => (windows ? win32 : { join }).join(top, path)
  const landed = (path: string): string => (!windows ? realpathSync(path) : windows.real ? win32.join(windows.real, realpathSync(disk(path)).slice(base.length)) : win32.resolve(path))
  const write = (path: string, text: string | object): void => {
    mkdirSync(dirname(join(base, path)), { recursive: true })
    writeFileSync(join(base, path), typeof text === 'string' ? text : JSON.stringify(text))
  }
  mkdirSync(join(base, 'home/.claude'), { recursive: true })
  mkdirSync(join(base, at), { recursive: true })
  if (git) execFileSync('git', ['init', '-q', join(base, 'repo')])
  for (const [path, text] of Object.entries(files)) write(path, text)
  const reads: string[] = []
  const store = table()
  const info = (path: string, resolved = false) => {
    const [own, led] = [lstatSync(disk(path)), statSync(disk(path))]
    return { kind: led.isFile() ? 'file' : led.isDirectory() ? 'dir' : 'other', size: led.isFile() ? led.size : 0, mtimeMs: led.mtimeMs, isLink: own.isSymbolicLink(),
      ...(resolved ? { realPath: landed(path) } : {}) }
  }
  const variables: Record<string, string> = { [windows ? 'USERPROFILE' : 'HOME']: place('home'), ...env }
  const $: any = {
    plugin: { root: PLUGIN },
    clock: { after: (ms: number, run: () => void) => { const id = setTimeout(run, ms); return { cancel: () => clearTimeout(id) } }, sleep: (ms: number) => new Promise<void>(done => setTimeout(done, ms)) },
    env: { get: async (name: string) => variables[name] },
    settings: { read: async ({ source }: { source: string }) => {
      if (settings[source] instanceof Error) throw settings[source]
      return settings[source] ?? {}
    } },
    session: { root: async () => place(at), info: async () => ({ transcriptPath: '', platform: windows ? 'windows' : 'macos' }), version: async () => ({ version: '2.1.357' }) },
    vcs: { detect: async () => (git ? { vcs: 'git', root: place('repo'), mainRoot: place('repo') } : null) },
    state: { get: async () => ({ value: undefined }) },
    process: { run: async (argv: string[]) => ({ exitCode: argv[0] === 'git' && !theirs ? 0 : 128, stdout: '', stderr: '' }) },
    store,
    fs: {
      stat: async (path: string, how?: { resolve?: boolean }) => info(path, how?.resolve),
      read: async (path: string, range?: { offset: number; length: number }) => {
        reads.push(path)
        const bytes = readFileSync(disk(path))
        return (range ? bytes.subarray(range.offset, range.offset + range.length) : bytes).toString('utf8')
      },
      list: async (path: string) => readdirSync(disk(path), { withFileTypes: true }).map(entry => ({ name: entry.name,
        ...(entry.isSymbolicLink() ? { kind: 'other', size: 0, mtimeMs: 0, isLink: true } : { ...info(join(path, entry.name)), isLink: false }) })),
    },
  }
  return { $, top, base, disk, write, reads, store, variables, settings }
}

/** A person at the prompt of a `host` session on `model`: what the mod can show, ask and run there, and all it did. `answers` are the
 *  labels picked, one for each question; `switches` are the models a /model lands on where that isn't the one it names. */
export function person($: any, { model = 'claude-opus-5-6', answers = [], switches = {} }: { model?: string | null; answers?: string[]; switches?: Record<string, string> } = {}) {
  const row = { key: 'model-router.session_check', value: 'ask', isLocked: false }
  const did = { model, row, asked: [] as { question: string; options: string[] }[], ran: [] as string[], set: [] as unknown[], toasts: [] as string[],
    lines: [] as string[], logged: [] as string[], box: '', fails: null as string | null }
  const state = table()
  Object.assign($.session, {
    surfaces: async () => ['terminal'], model: async () => { if (did.model === null) throw new Error('no model'); return did.model }, id: async () => 's1', turns: async () => 0, cwd: async () => $.session.root(),
  })
  $.clock.every = (ms: number, run: () => void) => { const id = setInterval(run, ms).unref(); return { cancel: () => clearInterval(id) } }
  Object.assign($, {
    state: {
      get: async ({ key }: { key: string }) => state.get(key, { isVersioned: true }),
      set: async ({ key }: { key: string }, value: unknown, how?: { ifVersion?: number }) => state.set(key, value, how),
    },
    agent: { list: async () => [] },
    prompt: {
      read: async () => ({ text: did.box, cursor: did.box.length }),
      fill: async ({ text, mode }: { text: string; mode?: string }) => {
        did.box = mode === 'append' ? did.box + text : text
        return { isFilled: true, text: did.box, cursor: did.box.length }
      },
    },
    config: {
      list: async () => [row],
      set: async ({ value }: { value: string }) => {
        if (row.isLocked) return { deny: 'managed settings own it' }
        did.set.push(value)
        return { value }
      },
    },
    command: { run: async ({ command, args }: { command: string; args: string }) => {
      if (did.fails === command) throw new Error('refused')
      did.ran.push(`/${command} ${args}`)
      if (command === 'model') did.model = switches[args] ?? `claude-${args}-5-6`
    } },
    ui: {
      status: (line: string) => { did.lines.push(line) }, toast: (text: string) => { did.toasts.push(text) }, log: (line: string) => { did.logged.push(line) }, invalidate: () => {}, panes: async () => [],
      open: async () => ({ isPlaced: true }), close: async () => {},
      ask: async (question: string, { options }: { options: string[] }) => {
        did.asked.push({ question, options })
        const picked = answers.shift()
        if (picked === undefined) throw new Error('dismissed')
        return options.find(label => label.startsWith(picked)) ?? picked
      },
    },
  })
  return did
}
