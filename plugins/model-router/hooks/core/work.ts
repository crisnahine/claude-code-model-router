// What agents changed in the project and whether anything has checked it since, with the lines that say so. Nothing here does I/O.

const KEPT = 100 // files a tool wrote, whose times tell them from a shell's
const TICK = 20 // ms a file's time can lie before the clock's: Linux stamps a write with the time of its last timer tick
const SHOWN = 8 // file names in one line
const PLAIN_PATH = /^[\w.@+-][\w.@+/ -]{0,199}$/ // a file name is text an agent or a script chose
/** Folders a build or an install fills, which are no one's work. */
const NOT_WORK = /(?:^|\/)(?:node_modules|__pycache__|venv|target|dist|build|vendor|\.[^/]*[^./][^/]*)(?:\/|$)/i

export type Work = {
  edited?: number // when an agent last changed a project file
  settled?: number // when the last check started, or the last ask was made
  warned?: number // when the line beside an agent's report was last said
  wrote: Readonly<Record<string, number>> // the time each file had once a file tool wrote it
}
export const NO_WORK: Work = { wrote: {} }

/** A file tool wrote `path`, which then had the time `mtime`; only an agent's own edit waits for a check. */
export function wrote(work: Work, path: string, mtime: number, now: number, byAgent: boolean): Work {
  const kept = Object.fromEntries([...Object.entries(work.wrote).filter(([other]) => other !== path), [path, mtime] as const].slice(-KEPT))
  return { ...work, wrote: kept, ...(byAgent ? { edited: now } : {}) }
}

export const isWork = (path: string): boolean => !NOT_WORK.test(path)

/** The project files that changed after `since` and hold no file tool's write: an agent's shell changed them. */
export const byShell = (work: Work, files: readonly { path: string; mtime: number }[], since: number): string[] =>
  files.filter(({ path, mtime }) => mtime >= since - TICK && work.wrote[path] !== mtime && isWork(path)).map(({ path }) => path).sort()

/** The files a file tool wrote since the last check. */
export const unsettled = (work: Work): string[] => Object.entries(work.wrote).filter(([, mtime]) => mtime > (work.settled ?? 0)).map(([path]) => path)

export const edited = (work: Work, now: number): Work => ({ ...work, edited: Math.max(work.edited ?? 0, now) })
/** A check covers what was changed before it started. */
export const checked = (work: Work, startedAt: number): Work => ({ ...work, settled: Math.max(work.settled ?? 0, startedAt) })
export const warned = (work: Work, now: number): Work => ({ ...work, warned: now })

export const isUnchecked = (work: Work): boolean => (work.edited ?? 0) > (work.settled ?? 0)
/** Whether an agent's work came back unchecked and nothing has said so. */
export const isUnwarned = (work: Work): boolean => isUnchecked(work) && work.edited! > (work.warned ?? 0)

/** Whether an agent reviews, by the last part of its name: `code-reviewer`, `lab:review`, not `preview-builder`. */
export const isReviewer = (agent: string): boolean => /(?:^|[^a-z])review/i.test(agent.split(':').at(-1)!)

export const ASK = 'Model Router: an agent changed project files and nothing has checked them yet, so its report is the only word on them. '
  + "The work's own check comes next: for code, the project's tests, type check or linter, and model-router:verifier for a check that takes more than one command; "
  + 'for figures or a spreadsheet, a recompute or a diff against known values. Work with no check to run (a document, an analysis, code that no test covers) gets a review '
  + "instead: model-router:reviewer, briefed with the request and the files, reads the work itself against its sources, and what it finds wrong goes back to the writer as a redo. A compare against the agent's report "
  + "leaves the files themselves unread, and this conversation wrote the brief, so the review goes to an agent that didn't. Work that isn't finished or that waits on the user "
  + 'ends the turn with one line saying so.'
export const EARLY = 'Model Router: no check has run on what the agent changed. Once the work is all in, and before the reply that ends the turn, run the tests, type check or linter '
  + 'that cover it, or where none does, start model-router:reviewer on it. Reading it over yourself counts as neither.'

/** The line beside a report about files the agent's shell changed: a report that names a file can still say it is untouched. */
export function shellNote(agentId: string, files: readonly string[]): string | null {
  if (!files.length) return null
  const shown = files.filter(file => PLAIN_PATH.test(file)).slice(0, SHOWN)
  const more = files.length - shown.length
  const listed = shown.length ? shown.map(file => `\`${file}\``).join(', ') + (more ? ` and ${more} more` : '') : `${more} whose names can't be shown here`
  return `Model Router: while ${/^[\w-]{1,80}$/.test(agentId) ? `agent \`${agentId}\`` : 'an agent'} ran shell commands, these project files changed and no file tool wrote them: `
    + `${listed}. Its report may leave them out, so count them among what changed and look at any its brief didn't ask for.`
}
