// The guide Claude chooses an agent's model by. It stands under the list of agents, which Claude has read as it writes the call, with the work
// in view. The router can't see the work, so it chooses only where nobody did.
import type { Setup } from './setup'
import { hashOf } from './text'

/** The work a weaker model gets, as the guide says it and in a few words for the view. */
const LINES = [
  ['haiku', 'to find one thing, read out what plainly stands in a few files or pages, or run checks and report what they print', 'finding one thing, running checks'],
  ['sonnet', 'to find or list every one of something, apply written rules to records or settings, sort by given criteria, answer what given files settle, check a worked-out answer, figure or quote against the files it came from, or write, move or fix something to a brief that settles the approach (for a fix, the cause too), where tests or a comparison would show a fault', 'full lists, rules, clear briefs'],
  ['opus', 'for all other work, a design, a review or research too', 'builds, designs, reviews'],
] as const

/** The work that stays with the strong one, since nobody else would see what a weaker model misses there. */
const JUDGMENT = 'a design or review and each part of one (a search for defects too, however mechanical, and whether a finding is real), open research, a cause nobody has found (even behind a failing test), a test suite that must catch faults nobody has seen yet, security or concurrency work, and any judgment that no written rule or brief settles'

/** The family of the session's model. The person tells it where the name doesn't: with `session_family`, or a variable of theirs for a family. */
const ownOf = (setup: Setup): string | null => setup.reg.family(setup.input.parent) ?? setup.own()

export type Work = readonly [name: string, work: string, short: string]
/** The open models the guide names, each weaker than `top`, with its work. Where `haiku` is closed, an old one or one no agent reaches, the next
 *  takes its work too. Only a Fable session has a line for `opus`. */
export function worksUnder(setup: Setup, open: readonly string[], top: string | null): Work[] {
  const { reg } = setup
  const own = ownOf(setup)
  const found = LINES.filter(([name]) => open.includes(name) && setup.isReached(name) && reg.stronger(top, name) && !(name === 'haiku' && setup.hasOldHaiku()) && (name !== 'opus' || own === 'fable'))
  const [[, finds], [, writes]] = LINES
  const [first, ...rest] = found
  if (first?.[0] === 'sonnet') return [['sonnet', `${finds}, or ${writes}`, 'finding, rules, clear briefs'], ...rest]
  if (first?.[0] === 'opus') return [['opus', 'to find, list or extract, to apply written rules, and for all other work, a design, a review or research too', 'finding, builds, reviews']]
  return found
}
/** The same for an agent: each weaker than the session's own, or than the strongest where that isn't known. */
function weaker(setup: Setup): Work[] {
  const { reg } = setup
  const [open, own] = [setup.inside(), ownOf(setup)]
  return worksUnder(setup, open, own ? reg.clamp(own, open) : reg.strongest(open))
}

/** The heading the guide stands under. */
export const HEAD = '## Which model'

/** The guide under the limits as they stand, or null where Claude has nothing to choose: with routing off, with one model for every agent, and
 *  where the person's own variable chooses. It names a model by its alias, so a new version changes nothing here. */
export function guideOf(setup: Setup): string | null {
  const { reg, input: { parent, isAliasOnly, options: { mode, force, cap, floor, subagentModel } } } = setup
  if (mode !== 'auto' || force || (subagentModel && subagentModel.toLowerCase() !== 'inherit')) return null
  const lines = weaker(setup)
  if (!lines.length) return null
  // With the user's `unnamed` setting, a call that names no model runs on that one.
  const [family, own] = [ownOf(setup), reg.data.unnamed ? 'name your own model' : 'leave `model` out']
  // The built-in Explore goes to the level `lookup`, unless the user has a rule for it, and what it runs on is told where that is one of these. A
  // settings hook may write this before anything names the session's model, and the hook that starts Explore is told that.
  const explores = reg.clamp(reg.modelFor('lookup'), setup.inside(), family ?? reg.strongest(setup.inside()))
  // From a search for every one of something Haiku comes back with much of it missing, so it is never asked for a full list.
  const isHaiku = lines[0]![0] === 'haiku'
  // In a Fable session judgment goes to Opus, which scores as well or better at the same effort on most published tests, for much less.
  const hasOpus = lines.some(([name]) => name === 'opus')
  const isKnown = (family || (isAliasOnly && !parent)) && !setup.hasOldHaiku() && !reg.data.rules.has('Explore')
  const isTold = isKnown && explores !== 'opus' && lines.some(([name]) => name === explores)
  const finds = isTold ? ` The built-in \`Explore\` runs on \`${explores}\`, so don't take it for these${explores === 'haiku' ? ' or a full list' : ''}.` : ''
  const runs = reg.data.unnamed ? '' : ` An agent type with no model of its own, such as \`general-purpose\`, then runs on yours${cap || floor ? ', within the limits the user set' : ''}.`
  // Every agent that can start agents reads the same text, and one on a weaker model must not take such work for its own. The note a settings
  // hook gives reaches the conversation alone.
  const strong = family && reg.clamp(family, setup.inside())
  const agents = strong && !isAliasOnly ? ` If you are an agent on a weaker model than \`${strong}\`, name \`${strong}\` for these.` : ''
  const then = hasOpus ? `${finds} ${own[0]!.toUpperCase()}${own.slice(1)} only for work that one agent carries for hours by itself.${runs}` : `${runs}${reg.data.unnamed ? '' : finds}${agents}`
  return `${HEAD}

If the user, CLAUDE.md, a skill or the agent's file names a model, use it. Otherwise ${hasOpus ? 'name one of these where it is cheaper than yours and fits the work' : `${own}, unless one of these is cheaper than yours and fits the work`}. Where you would name a cheaper model anyway, do${isHaiku ? ', but never `haiku` for a list that must be complete' : ''}.
${lines.map(([name, work]) => `- \`${name}\`: ${work}`).join('\n')}

For ${JUDGMENT}, ${hasOpus ? 'name `opus`' : own}, even where you'd name a cheaper one: what a weaker model misses there nobody else would see.${then}

If an agent's work falls short, send it again with "Redo:" in front of its \`description\` and no \`model\`: it gets a stronger model or more effort.`
}

/** The same for the stages of a workflow script, or null where a variable chooses their model. */
export const stagesGuide = (setup: Setup): string | null => (setup.input.options.workflowModel || !guideOf(setup) ? null
  : 'In a script, `agent()` takes `model` by the rule under "Which model" in the Agent tool\'s description.')

const GONE = 'Model Router: what stands under "Which model", beside the list of agents or in a later note, holds no longer. Choose the `model` of a call as if it weren\'t there.'

/** The whole guide as Claude reads it in a conversation. `isChange`: it has read another one or none, and hears where none holds any more too. */
export function guideNote(setup: Setup, isChange = false): string | null {
  const guide = guideOf(setup)
  if (!guide) return isChange ? GONE : null
  const what = `the \`model\` of an Agent call${setup.input.options.workflowModel ? '' : " and of a workflow script's `agent()`"}`
  return `Model Router: ${isChange ? `from now on, choose ${what} by this, in place of any earlier rule under "Which model"` : `how to choose ${what}`}.\n\n${guide}`
}

/** What tells one guide from another in a conversation's record: a short hash of its text, or null for none. */
export function guideMark(setup: Setup): string | null {
  const guide = guideOf(setup)
  return guide ? hashOf(guide) : null
}

/** The mark of the last guide in what Claude read: null where a note took it back, 'other' for one that isn't today's, undefined where none stands there. */
export function markIn(text: string, setup: Setup): string | null | undefined {
  const last = [...text.matchAll(/Model Router: (?:(?:how to choose|from now on, choose) the `model`|(what stands under "Which model"))/g)].at(-1)
  if (!last) return undefined
  return last[1] ? null : text.slice(last.index).includes(guideOf(setup) ?? '\0') ? guideMark(setup) : 'other'
}

export const UNNAMED = 'agents no model is named for'
/** The work each model gets by the guide, in a few words for the view: a weaker one's own, and the session's model what needs judgment. */
export function worksOf(setup: Setup): Map<string, string> {
  const { reg } = setup
  const works = new Map<string, string>(guideOf(setup) ? weaker(setup).map(([name, , short]) => [name, short]) : [])
  const [open, own] = [setup.inside(), ownOf(setup)]
  if (own && open.length) works.set(reg.clamp(own, open), works.has('opus') ? 'hours of work alone' : works.has('sonnet') ? 'design, review, research' : works.size ? 'everything else' : open.length === 1 ? 'every agent' : UNNAMED)
  return works
}
