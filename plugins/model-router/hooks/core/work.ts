// What agents changed in the project and whether anything has checked it since, with the lines that say so. Nothing here does I/O.
import { newest } from './records'

/** Claude Code's tools that write files, that run a command and that look at something. */
export const EDITS: readonly string[] = ['Edit', 'Write', 'NotebookEdit']
export const SHELLS: readonly string[] = ['Bash', 'PowerShell']
export const LOOKS: readonly string[] = ['Read', 'Grep', 'Glob', ...SHELLS]
const KEPT = 100 // files a tool wrote, whose times tell them from a shell's
const TICK = 20 // ms a file's time can lie before the clock's: Linux stamps a write with the time of its last timer tick
const SHOWN = 8 // file names in one line
const PLAIN_PATH = /^[\w.@+-][\w.@+/-]{0,199}$/ // a file name is text an agent or a script chose, and one with blanks could read as a sentence
/** Folders a build or an install fills, which are no one's work. */
const NOT_WORK = /(?:^|\/)(?:node_modules|__pycache__|venv|target|dist|build|vendor)(?:\/|$)/i
/** What an agent notes for itself. */
const MEMORY = /(?:^|\/)\.claude\/agent-memory(?:-local)?(?:\/|$)/
/** A name that starts with a dot. Tools leave their caches and reports there, so one Git doesn't track yet counts only under `.github`. */
const HIDDEN = /(?:^|\/)\.(?!github(?:\/|$))[^/]*[^./][^/]*(?:\/|$)/i

/** Files a project's own check can cover: code, and the files that say how it is built. The rest (a document, data, an answer) has none to
 *  run, and an ask there only started reviews that changed nothing. */
const CODE = new RegExp('\\.(?:[cm]?[jt]sx?|vue|svelte|astro|pyi?|ipynb|rb|php|go|rs|java|kts?|scala|sbt|groovy|gradle|c|h|cc|cpp|cxx|hpp|hh|cu|mm?|swift|cs|fs|vb|(?:cs|fs|vb)proj|dart|exs?|erl|hs|mli?|clj[cs]?|lua|p[lm]|r|jl|'
  + 'sh|bash|zsh|fish|psm?1|bat|cmd|sql|tf|hcl|proto|graphql|gql|sol|zig|nim|sv|vhdl?|gleam|cr|elm|[fc]sx|pyx|f90|hxx|ino|nix|rkt|tcl|lisp)$|(?:^|/)(?:package\\.json|tsconfig[\\w.-]*\\.json|pyproject\\.toml|setup\\.cfg|requirements[\\w.-]*\\.txt|Cargo\\.toml|go\\.mod|CMakeLists\\.txt|pom\\.xml|composer\\.json|Gemfile|Rakefile|Makefile|justfile|Dockerfile(?:\\.(?!md$)[\\w-]+)?)$', 'i')

export type Work = {
  edited?: number // when an agent last changed code
  apart?: Readonly<Record<string, number>> // the same by the worktree of an agent's own, for each that had no check of its own since
  settled?: number // when the last check started, or the last ask was made
  warned?: number // when the line beside an agent's report was last said
  wrote: Readonly<Record<string, number>> // the time each file had once a file tool wrote it
}
export const NO_WORK: Work = { wrote: {} }

export const isCode = (path: string): boolean => CODE.test(path)

/** The record as the clock stands. Where that went back, what lies ahead of it moves to just before `now`, and all else as far, so the order stays. */
export function byClock(work: Work, now: number): Work {
  const ahead = Math.max(changedAt(work), work.settled ?? 0, work.warned ?? 0) - now
  if (ahead <= 0) return work
  const moved = (at: number): number => at - ahead - 1
  const { edited, apart, settled, warned } = work
  return { wrote: work.wrote, ...(edited === undefined ? {} : { edited: moved(edited) }), ...(settled === undefined ? {} : { settled: moved(settled) }), ...(warned === undefined ? {} : { warned: moved(warned) }),
    ...(apart ? { apart: Object.fromEntries(Object.entries(apart).map(([copy, at]) => [copy, moved(at)])) } : {}) }
}

/** A file tool wrote `path`, which then had the time `mtime`; only code an agent wrote waits for a check. */
export function wrote(work: Work, path: string, mtime: number, now: number, byAgent: boolean): Work {
  const isOpen = byAgent && isCode(path)
  return { ...(isOpen ? byClock(work, now) : work), wrote: newest(work.wrote, path, mtime, KEPT), ...(isOpen ? { edited: now } : {}) }
}

export const isMemory = (path: string): boolean => MEMORY.test(path)
/** Whether a changed file can be a shell's work on the project. `isNew`: Git doesn't track it. */
export const isWork = (path: string, isNew: boolean): boolean => !NOT_WORK.test(path) && !isMemory(path) && !(isNew && HIDDEN.test(path))

/** The options of Git that set each filter and file monitor of a repository's settings to nothing, so that a look at its files starts no program they
 *  name. `names` are all its settings. `-c` ends a name at the first `=`, which a filter's own can hold, and a Git before 2.31 refuses the other
 *  option. That one takes its value from a variable, `NOTHING`. */
export const noPrograms = (names: readonly string[]): string[] =>
  ['core.fsmonitor', ...names.filter(name => name.startsWith('filter.'))].flatMap(name => (name.includes('=') ? [`--config-env=${name}=NOTHING`] : ['-c', `${name}=`]))

export type Changed = { path: string; mtime: number }

/** Tells of a path whether a command line names the file there, whatever folder it runs in. A path that starts above the project holds more than the
 *  file's own does. The line is split once for all files, since a long one can stand beside hundreds of them. */
export function namedIn(line: string): (path: string) => boolean {
  const words = new Set(line.split(/[\s'"`;&|()<>=]+/).map(word => word.replaceAll('\\', '/').replace(/^\.\//, '')).filter(Boolean))
  const above = [...words].filter(word => /^(?:[/~$]|\.\.\/|[a-z]:\/)/i.test(word))
  return path => path.split('/').some((_, n, parts) => words.has(parts.slice(n).join('/'))) || above.some(word => word.endsWith(`/${path}`))
}

/** The project files that changed from `since` to `until` and hold no file tool's write: an agent's shell changed them. */
export const byShell = (work: Work, files: readonly Changed[], since: number, until: number): string[] =>
  files.filter(({ path, mtime }) => mtime >= since - TICK && mtime <= until + TICK && work.wrote[path] !== mtime).map(({ path }) => path).sort()

/** The files a file tool wrote since the last check. */
export const unsettled = (work: Work): string[] => Object.entries(work.wrote).filter(([, mtime]) => mtime > (work.settled ?? 0)).map(([path]) => path)

/** An agent changed code, in the project's working copy or in `apart`, a worktree of its own. */
export function edited(work: Work, now: number, apart?: string): Work {
  if (apart === undefined) return { ...work, edited: Math.max(work.edited ?? 0, now) }
  const others = Object.entries(work.apart ?? {}).filter(([copy, at]) => copy !== apart && at > (work.settled ?? 0))
  return { ...work, apart: Object.fromEntries([...others, [apart, Math.max(work.apart?.[apart] ?? 0, now)]]) }
}
/** A check covers what was changed before it started, and one that an agent ran in `apart`, a worktree of its own, only what was changed
 *  there. */
export function checked(work: Work, startedAt: number, apart?: string): Work {
  if (apart === undefined) return { ...work, settled: Math.max(work.settled ?? 0, startedAt) }
  return { ...work, ...(work.apart ? { apart: Object.fromEntries(Object.entries(work.apart).filter(([copy, at]) => copy !== apart || at > startedAt)) } : {}) }
}
export const warned = (work: Work, now: number): Work => ({ ...work, warned: now })

const changedAt = ({ edited = 0, apart = {} }: Work): number => Math.max(edited, ...Object.values(apart))
export const isUnchecked = (work: Work): boolean => changedAt(work) > (work.settled ?? 0)
/** When an agent last changed code, where no check covers that yet and no ask was made, else null. */
export const openSince = (work: Work): number | null => (isUnchecked(work) ? changedAt(work) : null)
/** Whether an agent's work came back unchecked and nothing has said so. */
export const isUnwarned = (work: Work): boolean => isUnchecked(work) && changedAt(work) > (work.warned ?? 0)

/** Whether an agent reviews, by the last part of its name: `code-reviewer`, `codeReviewer`, `APIReviewer`, `lab:review`, not `preview-builder`. */
export const isReviewer = (agent: string): boolean => /(?:^|[^a-z])review/i.test(agent.split(':').at(-1)!.replace(/([a-z])([A-Z])|([A-Z])(?=[A-Z][a-z])/g, '$1$3-$2'))

export const ASK = 'Model Router: an agent changed code and no check has passed on it since, so its report is the only word on it. '
  + "Run the project's own check that covers it before the turn ends: its tests, type check or linter. A build alone, or reading it over, is no check. "
  + 'Where none covers it, a change to security, data, a public API or concurrency goes to model-router:reviewer, and for any other one line to the user says that it is unchecked. '
  + 'Work that is not finished, or that waits on the user, ends the turn with a line saying so.'
export const WHOLE = 'Only your last message is delivered here, so after the check end with your whole answer again, in the form that was asked for, and add such a line only where that form has room for it.'
/** What Claude reads as its turn ends. The ask makes it answer once more, and where nobody watches, what started the run gets that last message
 *  alone: a script would lose the answer it waits for. */
export const atEnd = (said: readonly string[], isWatched: boolean): string[] => said.map(line => (line === ASK && !isWatched ? `${ASK} ${WHOLE}` : line))
export const EARLY = 'Model Router: no check has passed on code an agent changed. Once the work is all in, run the tests, type check or linter that cover it, before your final answer.'

const isId = (agentId: string): boolean => /^[\w-]{1,80}$/.test(agentId)
function whose(agentIds: readonly string[]): string {
  if (agentIds.length === 1) return isId(agentIds[0]!) ? `agent \`${agentIds[0]}\`` : 'an agent'
  const shown = agentIds.filter(isId).slice(0, SHOWN)
  const more = agentIds.length - shown.length
  return `${agentIds.length} agents${shown.length ? ` (${shown.map(id => `\`${id}\``).join(', ')}${more ? ` and ${more} more` : ''})` : ''}`
}

/** The line beside a report about files the shell of an agent, or of several, changed: a report that names a file can still say it is
 *  untouched. */
function shellNote(agentIds: readonly string[], files: readonly string[]): string {
  const shown = files.filter(file => PLAIN_PATH.test(file)).slice(0, SHOWN)
  const more = files.length - shown.length
  const listed = shown.length ? shown.map(file => `\`${file}\``).join(', ') + (more ? ` and ${more} more` : '') : `${more} whose names can't be shown here`
  const isOne = agentIds.length === 1
  return `Model Router: while ${whose(agentIds)} ran shell commands, these project files changed, and not through a file tool: `
    + `${listed}. ${isOne ? 'Its report' : 'Their reports'} may leave them out, so count them among what changed and look at any ${isOne ? 'its brief' : 'the briefs'} didn't ask for.`
}

export type ShellLine = { line: string; by: readonly string[]; files: readonly string[] }
/** The line about what an agent's shell changed. It takes in the agents and files of `waits`, the one Claude hasn't read yet: only a few
 *  lines are kept, and dozens of agents can end before Claude reads again. */
export function shellLine(waits: ShellLine | null, agentId: string, changed: Iterable<string>): ShellLine | null {
  const files = [...changed]
  if (!files.length) return null
  const [by, all] = [[...new Set([...waits?.by ?? [], agentId])], [...new Set([...waits?.files ?? [], ...files])]]
  return { line: shellNote(by, all), by, files: all }
}
