// Whose the main conversation's effort is, by its rows, and what the person reads of the option prompt_effort. A level that they chose in this conversation stands over that.
import { choicesOf, judgeOf, unsortable } from './conversation'
import type { Row } from './conversation'
import { above, capped, isEffort } from './levels'
import { titled } from './session'
import type { Setup } from './setup'

/** What an ordinary prompt runs at, and in an Opus session each other one at least. */
const [EASED, RAISED] = ['medium', 'xhigh']
/** Whether a request for `model` can get more than it came with: only on the session's own Opus, the one model that was measured so. */
export const raises = ({ reg, input: { sessionModel } }: Setup, model: string | null): boolean => [sessionModel, model].every(one => reg.family(one) === 'opus')
/** What a request runs at that came with `effort`, held to `cap`. */
export function easedTo(isRaised: boolean, isOrdinary: boolean, effort: string, cap: string | null): string {
  if (isOrdinary) return isRaised || above(effort, EASED) ? capped(EASED, cap)[0]! : effort
  return isRaised && above(RAISED, effort) ? capped(RAISED, cap)[0]! : effort
}

/** The person typed /effort. In `claude -p` this row stands alone, and at a terminal the answer comes after it (measured on 2.1.358). */
const TYPED = /^\s*<command-name>\/effort<\/command-name>[^]*<command-args>\s*(\w+)\s*<\/command-args>/
/** That answer, also of its picker, and the one of the picker of /model. */
const SAID = /^\s*<local-command-stdout>Set (?:effort level to (\w+)|model to [^\n]* with `(\w+)` effort)/

/** The level they chose by the last row that tells of one, null where that gives it back with `auto`. */
export function pickIn(rows: readonly Row[]): string | null | undefined {
  for (const { role, text } of [...rows].reverse()) {
    if (role !== 'user') continue
    const [, typed, set, picked] = [...(TYPED.exec(text) ?? ['', '']), ...(SAID.exec(text) ?? []).slice(1)]
    const level = (typed || set || picked || '').toLowerCase()
    if (isEffort(level) || level === 'auto') return level === 'auto' ? null : level
  }
  return undefined
}

/** Whether Claude Code last told Claude that ultracode is on, in a line of its own (measured on 2.1.358). */
export const isUltra = (texts: readonly string[]): boolean => [...texts.join('\n').matchAll(/^Ultracode is (on|off)(?::| —)/gm)].at(-1)?.[1] === 'on'

/** Why no prompt of the session can be found ordinary, null where one can: that is work for a weaker model than the one the hardest prompts go to. */
export function unordinary(setup: Setup): string | null {
  const { reg, input: { sessionModel } } = setup
  const [own, choices] = [reg.family(sessionModel), choicesOf(setup)]
  const judge = own && judgeOf(choices, own)
  return unsortable(setup) ?? (choices.some(([name]) => reg.stronger(judge, name)) ? null : `no model weaker than ${titled(judge!)} is open`)
}

/** What keeps the option from changing the effort of a conversation, beside prompts that can't be sorted. */
export type Held = keyof typeof SINCE | keyof typeof WHILE | 'theirs' | 'low'
const SINCE = {
  agent: 'this session runs as an agent',
  managed: 'your organization set it',
  cache: 'this model can lose its prompt cache with each new one',
  hipaa: 'your organization has a HIPAA configuration, with which each new one loses the prompt cache',
  refused: 'your gateway or provider refuses an effort in a message, so each new one would lose the prompt cache',
  unread: "this conversation can't be read",
  none: 'Claude Code sends no effort level',
  capped: 'a limit on the effort leaves none higher for a hard one',
} as const
/** What makes each prompt a hard one. */
const WHILE = { ultra: 'ultracode is on, as it was at the last prompt', plan: 'plan mode is on' } as const
/** How the option stands for this conversation, in a line for the person: `low` is what its ordinary prompts run at, and `top` each other one. */
export function easeText(setup: Setup, held: Held | null, low: string | null, top: string | null): string {
  const is = 'Prompt effort is `on`'
  const none = unordinary(setup)
  const why = none ?? (held && held in SINCE ? SINCE[held as keyof typeof SINCE] : null)
  const { sessionModel } = setup.input
  const model = titled(setup.reg.family(sessionModel) ?? '')
  // Session routing can put a prompt on a model of which these don't hold.
  const where = !none && (held === 'managed' || held === 'cache' || held === 'none' || held === 'capped') ? `on ${model}` : 'here'
  if (why) return `${is}, but it leaves the effort of your prompts alone ${where}, since ${why}.`
  if (held === 'theirs') return `${is}. You chose the effort of this conversation yourself, so the option leaves it alone until \`/effort auto\` or a new session.`
  if (held === 'low') return `${is}, which acts on ${model} only above \`${EASED}\` effort.`
  if (held && held in WHILE) return `${is}. Each prompt runs at \`${top}\` here as long as ${WHILE[held as keyof typeof WHILE]}.`
  return `${is}. On ${model} an ordinary prompt runs at \`${low}\` and any other at \`${top}\`${raises(setup, sessionModel) ? ', whatever effort your session shows' : ''}. \`ultrathink\`, a skill and your own \`/effort\` stand over that.`
}
