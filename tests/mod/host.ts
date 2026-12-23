// What a mod reads this machine through, as Claude Code answers it: real files under a temporary folder, with settings, variables and
// a store the test sets.
import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, statSync, lstatSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { SLOWDOWN } from './load.ts'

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

export function host({ files = {}, at = 'repo', env = {}, settings = {}, git = true, theirs = false }:
  { files?: Record<string, string | object>; at?: string; env?: Record<string, string>; settings?: Record<string, unknown>; git?: boolean; theirs?: boolean } = {}) {
  const top = realpathSync(mkdtempSync(join(tmpdir(), 'mr-host-')))
  made.push(top)
  const write = (path: string, text: string | object): void => {
    mkdirSync(dirname(join(top, path)), { recursive: true })
    writeFileSync(join(top, path), typeof text === 'string' ? text : JSON.stringify(text))
  }
  mkdirSync(join(top, 'home/.claude'), { recursive: true })
  mkdirSync(join(top, at), { recursive: true })
  if (git) execFileSync('git', ['init', '-q', join(top, 'repo')])
  for (const [path, text] of Object.entries(files)) write(path, text)
  const reads: string[] = []
  const store = table()
  const info = (path: string, resolved = false) => {
    const [own, led] = [lstatSync(path), statSync(path)]
    return { kind: led.isFile() ? 'file' : led.isDirectory() ? 'dir' : 'other', size: led.isFile() ? led.size : 0, mtimeMs: led.mtimeMs, isLink: own.isSymbolicLink(),
      ...(resolved ? { realPath: realpathSync(path) } : {}) }
  }
  const variables: Record<string, string> = { HOME: join(top, 'home'), ...env }
  const $: any = {
    plugin: { root: PLUGIN },
    clock: { after: (ms: number, run: () => void) => { const id = setTimeout(run, ms); return { cancel: () => clearTimeout(id) } }, sleep: (ms: number) => new Promise<void>(done => setTimeout(done, ms)) },
    env: { get: async (name: string) => variables[name] },
    settings: { read: async ({ source }: { source: string }) => {
      if (settings[source] instanceof Error) throw settings[source]
      return settings[source] ?? {}
    } },
    session: { root: async () => join(top, at), info: async () => ({ transcriptPath: '', platform: 'macos' }), version: async () => ({ version: '2.1.357' }) },
    vcs: { detect: async () => (git ? { vcs: 'git', root: join(top, 'repo'), mainRoot: join(top, 'repo') } : null) },
    state: { get: async () => ({ value: undefined }) },
    process: { run: async (argv: string[]) => ({ exitCode: argv[0] === 'git' && !theirs ? 0 : 128, stdout: '', stderr: '' }) },
    store,
    fs: {
      stat: async (path: string, how?: { resolve?: boolean }) => info(path, how?.resolve),
      read: async (path: string, range?: { offset: number; length: number }) => {
        reads.push(path)
        const bytes = readFileSync(path)
        return (range ? bytes.subarray(range.offset, range.offset + range.length) : bytes).toString('utf8')
      },
      list: async (path: string) => readdirSync(path, { withFileTypes: true }).map(entry => ({ name: entry.name,
        ...(entry.isSymbolicLink() ? { kind: 'other', size: 0, mtimeMs: 0, isLink: true } : { ...info(join(path, entry.name)), isLink: false }) })),
    },
  }
  return { $, top, write, reads, store, variables, settings }
}

/** A person at the prompt of a `host` session on `model`: what the mod can show, ask and run there, and all it did. `answers` are the
 *  labels picked, one for each question; `switches` are the models a /model lands on where that isn't the one it names. */
export function person($: any, { model = 'claude-opus-5-6', answers = [], switches = {} }: { model?: string | null; answers?: string[]; switches?: Record<string, string> } = {}) {
  const row = { key: 'model-router.session_check', value: 'ask', isLocked: false }
  const did = { model, row, asked: [] as { question: string; options: string[] }[], ran: [] as string[], set: [] as unknown[], toasts: [] as string[],
    lines: [] as string[], fails: null as string | null }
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
      status: (line: string) => { did.lines.push(line) }, toast: (text: string) => { did.toasts.push(text) }, invalidate: () => {}, panes: async () => [],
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
