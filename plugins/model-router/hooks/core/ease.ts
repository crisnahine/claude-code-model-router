// Whose the main conversation's effort is, by its rows, and what the person reads of the option prompt_effort. A level that they chose in this conversation stands over that.
import { choicesOf, judgeOf, unsortable } from './conversation'
import type { Row } from './conversation'
import { isEffort } from './levels'
import { titled } from './session'
import type { Setup } from './setup'

/** What an ordinary prompt runs at. */
export const EASED = 'medium'

/** The person typed /effort. In `claude -p` this row stands alone, and at a terminal the answer comes after it (measured on 2.1.358). */
const TYPED = /^\s*<command-name>\/effort<\/command-name>[^]*<command-args>\s*(\w+)\s*<\/command-args>/
/** That answer, also of its picker, and the one of the picker of /model. */
const SAID = /^\s*<local-command-stdout>Set (?:effort level to (\w+)|model to [^\n]* with `(\w+)` effort)/

/** Whether the last row that tells of it has a level they chose, false where that gives it back with `auto`. */
export function pickIn(rows: readonly Row[]): boolean | undefined {
  for (const { role, text } of [...rows].reverse()) {
    if (role !== 'user') continue
    const [, typed, set, picked] = [...(TYPED.exec(text) ?? ['', '']), ...(SAID.exec(text) ?? []).slice(1)]
    const level = (typed || set || picked || '').toLowerCase()
    if (isEffort(level) || level === 'auto') return level !== 'auto'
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
export type Held = keyof typeof SINCE | 'theirs' | 'low'
const SINCE = {
  agent: 'this session runs as an agent',
  managed: 'your organization set it',
  cache: 'this model can lose its prompt cache with each new one',
  unread: "this conversation can't be read",
  none: 'Claude Code sends no effort level',
  ultra: 'ultracode was on at the last prompt, and only as long as it stays on',
  plan: 'plan mode is on',
} as const
/** How the option stands for this conversation, whose own effort is `effort`, in a line for the person. */
export function easeText(setup: Setup, held: Held | null, effort: string | null): string {
  const is = 'Prompt effort is `on`'
  const none = unordinary(setup)
  const why = none ?? (held && held in SINCE ? SINCE[held as keyof typeof SINCE] : null)
  const model = titled(setup.reg.family(setup.input.sessionModel) ?? '')
  // Session routing can put a prompt on a model of which these don't hold.
  const where = !none && (held === 'managed' || held === 'cache' || held === 'none') ? `on ${model}` : 'here'
  if (why) return `${is}, but it leaves the effort of your prompts alone ${where}, since ${why}.`
  if (held === 'theirs') return `${is}. You chose the effort of this conversation yourself, so the option leaves it alone until \`/effort auto\` or a new session.`
  if (held === 'low') return `${is}, which acts only above \`${EASED}\` effort.`
  return `${is}. On ${titled(setup.reg.family(setup.input.sessionModel)!)} an ordinary prompt runs at \`${EASED}\` at most, but not while ultracode is on, nor where \`ultrathink\` or a skill sets the effort. Any other has the effort it would have without the option, which is \`${effort}\` there.`
}
