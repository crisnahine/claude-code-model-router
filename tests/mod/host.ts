// What a mod reads this machine through, as Claude Code answers it: real files under a temporary folder, with settings, variables and
// a store the test sets.
import { execFileSync } from 'node:child_process'
import { readdirSync, readFileSync, realpathSync, statSync, lstatSync } from 'node:fs'
import { join, win32 } from 'node:path'
import { disk as machine } from './disk.ts'
import { ROOT, SLOWDOWN } from './load.ts'

const { slashed } = await import('../../plugins/model-router/hooks/core/world.ts')

const PLUGIN = join(ROOT, 'plugins/model-router')

/** A versioned table, as `$.store` and `$.state` keep one. */
export function table() {
  const held = new Map<string, { value: unknown; version: number; lasts?: string }>()
  const plain = (value: unknown): unknown => (value === undefined ? undefined : JSON.parse(JSON.stringify(value)))
  return {
    held,
    get: async (key: string, how?: { isVersioned?: boolean }) => {
      const { value, version } = held.get(key) ?? { value: undefined, version: 0 }
      return how?.isVersioned ? { value: plain(value), version } : plain(value)
    },
    set: async (key: string, value: unknown, how?: { ifVersion?: number; lasts?: string }) => {
      const version = held.get(key)?.version ?? 0
      if (how?.ifVersion !== undefined && how.ifVersion !== version) return { isSet: false, version }
      held.set(key, { value: plain(value), version: version + 1, lasts: how?.lasts })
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
  const { base, write: put } = machine(files, [at])
  const write = (path: string, text: string | object): void => void put(path, text)
  const top = windows?.session ?? base
  /** Where a path that the mod or Claude Code names lies on this machine. */
  const disk = (path: string): string => {
    if (!windows || path.startsWith(PLUGIN)) return path
    if (!SPELLED.test(slashed(path))) throw new Error(`the look at ${path} failed: ENOENT`)
    return join(base, slashed(path).replace(SPELLED, ''))
  }
  const place = (path: string): string => (windows ? win32 : { join }).join(top, path)
  const landed = (path: string): string => (!windows ? realpathSync(path) : windows.real ? win32.join(windows.real, realpathSync(disk(path)).slice(base.length)) : win32.resolve(path))
  if (git) execFileSync('git', ['init', '-q', '-b', 'main', join(base, 'repo')])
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
    clock: { after: (ms: number, run: () => void) => {
      const id = setTimeout(run, ms)
      // The look at the model goes on as long as the pane is open, and must not keep the tests from ending.
      if (ms >= 1_000) id.unref()
      return { cancel: () => clearTimeout(id) }
    }, sleep: (ms: number) => new Promise<void>(done => setTimeout(done, ms)) },
    env: { get: async (name: string) => variables[name] },
    settings: { read: async ({ source }: { source: string }) => {
      if (settings[source] instanceof Error) throw settings[source]
      return settings[source] ?? {}
    } },
    session: { root: async () => place(at), info: async () => ({ transcriptPath: '', platform: windows ? 'windows' : 'macos' }) },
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

/** A person at the prompt of a `host` session on `model`: what the mod can show there, and all it did. */
export function person($: any, { model = 'claude-opus-5-6' }: { model?: string | null } = {}) {
  const did = { model, toasts: [] as string[], lines: [] as string[], logged: [] as string[] }
  const state = table()
  Object.assign($.session, {
    surfaces: async () => ['terminal'], model: async () => { if (did.model === null) throw new Error('no model'); return did.model }, id: async () => 's1', turns: async () => 0, cwd: async () => $.session.root(),
  })
  Object.assign($, {
    state: {
      get: async ({ key }: { key: string }) => state.get(key, { isVersioned: true }),
      set: async ({ key }: { key: string }, value: unknown, how?: { ifVersion?: number }) => state.set(key, value, how),
    },
    agent: { list: async () => [] },
    config: { list: async () => [{ key: 'model-router.routing_mode' }] },
    ui: {
      status: (line: string) => { did.lines.push(line) }, toast: (text: string) => { did.toasts.push(text) }, log: (line: string) => { did.logged.push(line) }, invalidate: () => {}, panes: async () => [],
      open: async () => ({ isPlaced: true }), close: async () => {},
    },
  })
  return did
}
