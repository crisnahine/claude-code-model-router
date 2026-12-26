// What an agent can start without: the tool that hands over a code review's findings, and in the list of skills it is given the rows of the ones Claude Code ships. Each agent reads that list anew, since it
// stands behind its brief, where no other finds it in the prompt cache. The Skill tool stays, and runs one that is not listed too.
import type { Call } from './call'
import type { Definition } from './types'

/** The type Claude Code gives a stage whose script names none. */
const STAGE = 'workflow-subagent'

/** Whether a text speaks of skills at all, or of the tool that one of them hands its findings over with. */
export const saysSkill = (text: string): boolean => /\bskills?\b|\bReportFindings\b/i.test(text)

/** Whether an agent told this may need `ReportFindings`, which its own description keeps for the instructions of the `code-review` skill. Few briefs should count: agents
 *  that differ in their tools share no prompt cache. */
export const reviews = (told: string): boolean => /ReportFindings|code-review/i.test(told)

/** Whether an agent of this kind may start without them: one of Claude Code's own types, or one whose file was read and speaks of no skill. A teammate goes on to
 *  work that its first brief doesn't tell of, and a fork has its conversation's list. */
export const startsLean = (agent: string, kind: Call['kind'], definition: Definition | null): boolean =>
  kind !== 'teammate' && (definition ? !definition.unread && !definition.isLost && !definition.saysSkill : kind === 'workflow' && agent === STAGE)

/** The names that Claude Code's own commands and skills alone have. One of the person's, a project's or a plugin's stands over them. */
export function ownNames(commands: readonly { name: string; source: string }[]): Set<string> {
  const theirs = new Set(commands.filter(({ source }) => source !== 'builtin').map(({ name }) => name))
  return new Set(commands.filter(({ name, source }) => source === 'builtin' && !theirs.has(name)).map(({ name }) => name))
}

const ROW = /^- (\S+?)(?: \([^)\n]*\))?(?::\s|:?\n|:?$)/
/** The list in its parts: what stands before the first row, each row with the lines its text goes on over, and what a blank line sets apart. */
const partsOf = (list: string): string[] => list.split(/(?<=\n)(?=- |\n)/)
const nameOf = (part: string): string | undefined => ROW.exec(part)?.[1]

/** The names in the list that are Claude Code's own. One that stands there twice is left out, since nothing tells which row is whose. */
export function ownIn(list: string, own: ReadonlySet<string>): Set<string> {
  const names = partsOf(list).map(nameOf).filter(name => name !== undefined)
  return new Set(names.filter((name, at) => own.has(name) && names.indexOf(name) === at && names.lastIndexOf(name) === at))
}

/** The list without the rows of `names`, null where no row is left. */
export function listWithout(list: string, names: ReadonlySet<string>): string | null {
  const parts = partsOf(list)
  const left = parts.filter(part => !names.has(nameOf(part) ?? ''))
  return left.length === parts.length ? list : left.some(part => part.startsWith('- ')) ? left.join('').trimEnd() : null
}

/** Whether a brief asks for a skill: by that word, or by the name of one of `names`. A name of one word, such as `run`, counts only after a slash or in quotes. */
export function asksFor(brief: string, names: ReadonlySet<string>): boolean {
  if (saysSkill(brief)) return true
  return [...names].some(name => {
    const word = name.replace(/[^\w]/g, '\\$&')
    return new RegExp(/^[a-z]+$/i.test(name) ? `(?<![\\w./~:-])/${word}(?!\\.?[\\w/-])|(["'\`])${word}\\1` : `(?<![\\w-])${word}(?![\\w-])`).test(brief)
  })
}
