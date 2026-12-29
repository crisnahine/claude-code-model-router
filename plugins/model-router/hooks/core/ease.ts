// Whose the main conversation's effort is, by its rows, and what the person reads of the option prompt_effort. A level that they chose in this conversation stands over that.
import { choicesOf, SORTER } from './conversation'
import { isEffort } from './levels'
import { titled } from './session'
import type { Setup } from './setup'

/** What an ordinary prompt runs at. */
export const EASED = 'medium'

type Row = { role: string; text: string; uuid?: string }
/** The person typed /effort. In `claude -p` this row stands alone, and at a terminal the answer comes after it (measured on 2.1.358). */
const TYPED = /^\s*<command-name>\/effort<\/command-name>[^]*<command-args>\s*(\w+)\s*<\/command-args>/
/** That answer, also of its picker, and the one of the picker of /model. */
const SAID = /^\s*<local-command-stdout>Set (?:effort level to (\w+)|model to [^\n]* with `(\w+)` effort)/

/** The last row that tells of a level they chose, or that they gave it back with `auto`. */
export function pickIn(rows: readonly Row[]): { key: string; isLevel: boolean } | undefined {
  for (const { role, text, uuid } of [...rows].reverse()) {
    if (role !== 'user') continue
    const [, typed, set, picked] = [...(TYPED.exec(text) ?? ['', '']), ...(SAID.exec(text) ?? []).slice(1)]
    const level = (typed || set || picked || '').toLowerCase()
    if (isEffort(level) || level === 'auto') return { key: uuid ?? text, isLevel: level !== 'auto' }
  }
  return undefined
}

/** Whether Claude Code last told Claude that ultracode is on. */
export const isUltra = (texts: readonly string[]): boolean => [...texts.join('\n').matchAll(/\bUltracode is (on|off)\b/g)].at(-1)?.[1] === 'on'

/** What keeps the option from changing the effort of a conversation, beside a sorting that can't be. */
export type Held = 'agent' | 'theirs' | 'low' | 'managed' | 'cache'
const SINCE: Partial<Record<Held, string>> = {
  agent: 'this session runs as an agent',
  managed: 'your organization set it',
  cache: 'this model can lose its prompt cache with each new one',
}
/** How the option stands for this conversation, whose own effort is `effort`, in a line for the person. */
export function easeText(setup: Setup, held: Held | null, effort: unknown): string {
  const is = 'Prompt effort is `on`'
  if (held === 'theirs') return `${is}. You chose the effort of this conversation yourself, so no prompt changes it. The option acts again in your next session.`
  if (held === 'low') return `${is}, which acts only above \`${EASED}\` effort.`
  const own = setup.reg.family(setup.input.sessionModel)
  const why = !own ? "the name of this session's model doesn't tell which one it is" : held ? SINCE[held] : !choicesOf(setup).length ? `no model weaker than ${titled(own)} is open` : setup.isClosed(SORTER) ? 'Sonnet, which sorts them, is blocked' : null
  return why ? `${is}, but no prompt changes the effort here, since ${why}.` : `${is}: an ordinary prompt runs at \`${EASED}\`, and a hard one at \`${effort}\`.`
}
