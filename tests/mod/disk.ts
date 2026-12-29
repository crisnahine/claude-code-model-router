// A machine's files in a temporary folder of their own, one for the tests of the mod's reader and those of the settings hooks'.
import { execFileSync } from 'node:child_process'
import { cpSync, existsSync, mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import type { Host } from '../../plugins/model-router/classic/machine.ts'

export const PLUGIN = fileURLToPath(new URL('../../plugins/model-router', import.meta.url).href)
/** The folder that Claude Code gives the plugin for its data, under a machine's. */
export const DATA = 'home/.claude/plugins/data/model-router-x'
const top = realpathSync.native(mkdtempSync(join(tmpdir(), 'mr-'))) // on Windows the temporary folder can come by its short name, and the router goes by the long one
process.on('exit', () => rmSync(top, { recursive: true, force: true }))
let made = 0

/** The folder of the next machine. */
export const nextBase = (): string => join(top, String(made))

/** A machine with `files` by path under its folder, JSON where one is no text. */
export function disk(files: Readonly<Record<string, unknown>> = {}, folders: readonly string[] = []) {
  const base = nextBase()
  made++
  const write = (path: string, content: unknown): string => {
    mkdirSync(dirname(join(base, path)), { recursive: true })
    // JSON.stringify has no form for the number a file can hold as 1e400.
    const text = typeof content === 'string' ? content : JSON.stringify(content, (_, value) => (value === Infinity ? '<inf>' : value)).replaceAll('"<inf>"', '1e400')
    writeFileSync(join(base, path), text)
    return join(base, path)
  }
  for (const folder of ['home/.claude', ...folders]) mkdirSync(join(base, folder), { recursive: true })
  for (const [path, content] of Object.entries(files)) write(path, content)
  return { base, write }
}

/** Makes the folder a Git copy with no commit, which Git itself takes for one. */
export function gitCopy(folder: string): void {
  for (const name of ['objects', 'refs']) mkdirSync(join(folder, '.git', name), { recursive: true })
  writeFileSync(join(folder, '.git/HEAD'), 'ref: refs/heads/main\n')
}

/** Fills `folder` with a copy of what `make` puts into an empty one, which it does once for each `kind`: on Windows every Git process takes its time. */
export function copyOf(kind: string, folder: string, make: (folder: string) => void): void {
  const first = join(top, `kind-${kind}`)
  if (!existsSync(first)) {
    mkdirSync(first)
    make(first)
  }
  cpSync(first, folder, { recursive: true })
}

/** Makes the folder a repository as `git init` does, on the branch main, without the samples of hooks that Git puts there. */
export function gitInit(folder: string): void {
  const init = (at: string): void => { execFileSync('git', ['init', '-q', '--template=', '-b', 'main', at]) }
  if (existsSync(join(folder, '.git'))) init(folder)
  else copyOf('init', folder, init)
}

/** Has Git refuse each repository as another user's while `run` goes, by the switch of its own tests. No settings of the machine make an exception. */
export async function asOthers<T>(run: () => Promise<T>): Promise<T> {
  const set: Record<string, string> = { GIT_TEST_ASSUME_DIFFERENT_OWNER: '1', GIT_CONFIG_NOSYSTEM: '1', GIT_CONFIG_GLOBAL: join(top, 'none') }
  const before = Object.keys(set).map(name => [name, process.env[name]] as const)
  Object.assign(process.env, set)
  try { return await run() } finally { for (const [name, value] of before) if (value === undefined) delete process.env[name]; else process.env[name] = value }
}

/** Makes tree/ a linked worktree of repo/, by the two files Git links them with. */
export function linkTree({ root, write }: { root: string; write: (path: string, content: string) => unknown }): void {
  write('repo/.git/worktrees/tree/commondir', '../..\n')
  write('repo/.git/worktrees/tree/HEAD', 'ref: refs/heads/tree\n')
  write('repo/.git/worktrees/tree/gitdir', `${root}/tree/.git\n`)
  write('tree/.git', `gitdir: ${root}/repo/.git/worktrees/tree\n`)
}

/** What a settings hook gets of the machine at `base`, for a session in its folder `at`. */
export const hooksOn = (base: string, { at = 'repo', env = {}, options = {}, uid = process.getuid?.() ?? null }:
  { at?: string; env?: Readonly<Record<string, string>>; options?: Readonly<Record<string, unknown>>; uid?: number | null | undefined } = {}): Host => ({
  env: { CLAUDE_PLUGIN_DATA: join(base, DATA), CLAUDE_PROJECT_DIR: join(base, at), ...env,
    ...Object.fromEntries(Object.entries(options).map(([name, value]) => [`CLAUDE_PLUGIN_OPTION_${name.toUpperCase()}`, value as string])) },
  platform: 'linux', uid, plugin: PLUGIN, managed: join(base, 'managed'), home: join(base, 'home'),
})
