// What a mod reads this machine through, as Claude Code answers it: real files under a temporary folder, with settings, variables and
// a store the test sets.
import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, statSync, lstatSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'

const PLUGIN = resolve(import.meta.dirname, '../../plugins/model-router')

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

export function host({ files = {}, at = 'repo', env = {}, settings = {}, git = true, theirs = false }:
  { files?: Record<string, string | object>; at?: string; env?: Record<string, string>; settings?: Record<string, unknown>; git?: boolean; theirs?: boolean } = {}) {
  const top = realpathSync(mkdtempSync(join(tmpdir(), 'mr-host-')))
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
    clock: { after: (ms: number, run: () => void) => { const id = setTimeout(run, ms); return { cancel: () => clearTimeout(id) } } },
    env: { get: async (name: string) => variables[name] },
    settings: { read: async ({ source }: { source: string }) => {
      if (settings[source] instanceof Error) throw settings[source]
      return settings[source] ?? {}
    } },
    session: { root: async () => join(top, at), info: async () => ({ transcriptPath: '', platform: 'macos' }), version: async () => ({ version: '2.1.357' }) },
    vcs: { detect: async () => (git ? { vcs: 'git', root: join(top, 'repo'), mainRoot: join(top, 'repo') } : null) },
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
