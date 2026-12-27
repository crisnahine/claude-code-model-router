// What an agent can start without: the tool that hands over a code review's findings, and in the list of skills it is given the rows of Claude Code's own that it
// has no use for. Each agent reads that list anew, since it stands behind its brief, where no other finds it in the prompt cache. The Skill tool stays. It runs a
// skill that isn't listed too, but tells the model to take only names from the list.
import type { Call } from './call'
import type { Definition } from './types'

/** The type Claude Code gives a stage whose script names none. */
const STAGE = 'workflow-subagent'

/** What a text asks of Claude Code's own skills: `all` where it speaks of skills, or of the tool that one of them hands its findings over with. `names` are the words in
 *  it that can be a skill's name, and `topics` the skills whose topic it touches. No more of the text is kept. */
export type Asks = { all: boolean; names: readonly string[]; topics: readonly string[] }
export const NOTHING: Asks = { all: false, names: [], topics: [] }
export const ANYTHING: Asks = { all: true, names: [], topics: [] }

/** The skills whose row says when to use them, with what a text on that says. Such a row brings an agent to a skill that nobody names, so it goes only where the text
 *  is on something else. Claude Code itself, its folder and its CLAUDE.md, which stand in most briefs and rules, say nothing of the Claude API. */
const TOPICS = new Map(Object.entries({
  'claude-api': /(?<![a-z.])claude(?![a-z]|\.md|\.local|\.ai\/code|[\s-]code)|platform\.claude|(?<![a-z])(?:anthropic(?!-ai\/claude-code)|fable|opus|sonnet|haiku)(?![a-z])|\b(?:LLMs?|language models?|RAG|MCP)\b/i,
  dataviz: /\b(?:charts?|graphs?|plot(?:s|ted|ting)?|dashboards?|visuali[sz]\w*|data[ -]?viz|analytics|sparklines?|heat ?maps?|histograms?|stat tiles?|KPIs?|legends?|ax[ei]s|tooltips?|matplotlib|plotly|recharts|d3)\b/i,
  'update-config': /\bsettings(?:\.local)?\.json\b|\bclaude code(?:'s)? (?:hooks?|settings|permissions?)\b|\b(?:Pre|Post)ToolUse\b/i,
  'keybindings-help': /\bkey[ -]?bindings?\b|\bkeyboard shortcuts?\b|\brebind/i,
  loop: /\brecurring\b|\bevery (?:\d+ ?|few |other )?(?:seconds?|minutes?|hours?|[smh])\b|\bpoll(?:s|ing)? (?:for|until|every)\b|\bon an interval\b/i,
  run: /\bscreenshots?\b|\breal app\b|\b(?:run|start|launch|open|drive|try)(?:s|ing)? (?:up )?(?:(?:the|this|our|your|its|an?) )?(?:[\w-]+ )?(?:app|application|site|website|server|cli|tui|ui|game)\b/i,
  'workflow-authoring': /\bworkflow (?:tool|scripts?)\b|\bscripts? for (?:a|the) workflow\b/i,
  'plugin-authoring': /(?<![\w./-])mods?(?![\w/-]|\.\w)|\bhooks? module|\bstatus ?line\b|\bslash commands?\b|\bclaude code plugins?\b/i,
  'artifact-design': /\bartifacts?\b/i,
  'artifact-diagramming': /\bartifacts?\b/i,
  'artifact-capabilities': /\bartifacts?\b/i,
  'claude-approvals': /\bapprovals\.yml\b|\bclaude approvals\b|\bapprovals? policy\b|\.claude\/classifiers\b|\bcustom classifiers?\b/i,
  schedule: /\bcron\b|\bschedul(?:es?|ed|ing)\b|\broutines?\b/i,
  'eval-builder': /\bevals?\b/i,
}))
/** How a row says when to use its skill. One that TOPICS doesn't know always stays, since nothing here tells its topic. */
const SAYS_WHEN = /\bTRIGGER|\bTriggers on\b|\b(?:use|load|read|call|invoke)(?: this skill| this| it)? (?:when|whenever|before|first)\b|\bUse to\b/i

/** The other names that run one of Claude Code's own skills, which its list of commands doesn't give. */
const ALIASES = new Map(Object.entries({ review: 'code-review', 'ship:review': 'code-review', proactive: 'loop', routines: 'schedule', ship: 'ship-local', 'ship:steward': 'steward' }))

/** A word that can name a skill: after a slash, in quotes, or of two words. A plain one such as `run` doesn't count, but the tool that `code-review` hands its findings over with does. */
const CALLED = /(?<![\w./~:-])\/([a-z][\w-]*(?::[\w-]+)*)(?![\w/-]|[.:]\w)|(["'`])\/?([a-z][\w-]*(?::[\w-]+)*)\2|(?<![\w-])([a-z]\w*(?:-\w+)+)(?![\w-])|\b(ReportFindings)\b/gi

export const asksIn = (text: string): Asks => ({
  all: /\bskills?\b|\bReportFindings\b/i.test(text),
  names: [...new Set(Array.from(text.matchAll(CALLED), ([, typed, , quoted, compound, tool]) => (typed ?? quoted ?? compound ?? tool)!.toLowerCase()))],
  topics: [...TOPICS].filter(([, says]) => says.test(text)).map(([name]) => name),
})

export const together = (all: readonly (Asks | undefined)[]): Asks => {
  const some = all.filter(one => one !== undefined)
  return { all: some.some(one => one.all), names: [...new Set(some.flatMap(({ names }) => names))], topics: [...new Set(some.flatMap(({ topics }) => topics))] }
}

/** Whether an agent told this may need `ReportFindings`, which its own description keeps for the instructions of the `code-review` skill. Few texts should count: agents
 *  that differ in their tools share no prompt cache. */
export const reviews = ({ names }: Asks): boolean => names.some(name => name === 'reportfindings' || (ALIASES.get(name) ?? name) === 'code-review')

/** Whether an agent of this kind may start without them: one of Claude Code's own types, or one whose file was read to its end and speaks of no skill. A teammate goes on to
 *  work that its first brief doesn't tell of, and a fork has its conversation's list. */
export const startsLean = (agent: string, kind: Call['kind'], definition: Definition | null): boolean =>
  kind !== 'teammate' && (definition ? !definition.unread && !definition.isLost && !definition.asks?.all : kind === 'workflow' && agent === STAGE)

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

/** Whether a text asks for the whole list: by the word "skill", or by the name of one of `names`. */
export const asksFor = ({ all, names }: Asks, own: ReadonlySet<string>): boolean => all || names.some(name => own.has(ALIASES.get(name) ?? name))

/** Those of `own` that the list can go without: not one whose topic the agent was told of, nor one whose row says when to use it and nothing here tells its topic. */
export const spareIn = (list: string, own: ReadonlySet<string>, { topics }: Asks): Set<string> => new Set(partsOf(list).flatMap(part => {
  const name = nameOf(part)
  return name !== undefined && own.has(name) && !(TOPICS.has(name) ? topics.includes(name) : SAYS_WHEN.test(part)) ? [name] : []
}))
