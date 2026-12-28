// Reading the loosely typed values a call, a settings file or an agent file can hold.
const HIDDEN = 'not a plain name' // shown in place of a name that isn't plain
/** Where the person sets max_tier and the others, in words that hold wherever they read them: VS Code's own /config is another one. */
export const OPTIONS = "Model Router's options (/config in a terminal)"
/** The person's own override file, in a text that says what to write into it. */
export const OWN_FILE = '~/.claude/model-router.json'
const PLAIN_NAME = /^[A-Za-z0-9._:/@[\]-]{1,100}$/

export type Dict = Record<string, unknown>
export const isDict = (value: unknown): value is Dict => !!value && typeof value === 'object' && !Array.isArray(value)
/** The entries of a table that are tables themselves. */
export const dicts = (value: unknown): Record<string, any> => Object.fromEntries(Object.entries(isDict(value) ? value : {}).filter(([, one]) => isDict(one)))

/** A reason of the router's, which it writes for Claude, in words for the person it is about: `you`, and the names that their options have. The bound of a call
 *  is left out where the model just named is it. */
export const toPerson = (reason: string): string => reason.replace(/^Model Router: /, '')
  .replace(/Call it again and name ([^,]{1,400}), or ask the user to /, 'A way out is to name $1, or to ').replace(/(?:Call it again, or where that doesn't help, a|A)sk the user to /, 'A way out is to ').replace(/\btheir (?=environment|own settings)/g, 'your ')
  .replaceAll('the floor the user set', 'the min_tier you set').replaceAll('the user set', 'you set').replaceAll("the user's", 'your')
  .replace(/((?:runs on ([\w-]+), the next one up|you set \(([\w-]+)\))), inside the bound, ([\w-]+)(?!, which|[\w-])/g, (whole, before: string, on?: string, set?: string, top?: string) => (top === (on ?? set) ? before : whole))
  .replaceAll(', inside the bound, ', ', no higher than ')

/** A text for where Claude Code draws no Markdown: a line in the chat, what a settings hook tells the person (both seen live on 2.1.358), a toast and the pane.
 *  In a command's answer it does. */
export const unmarked = (text: string): string => text.replaceAll('`', '')

/** A short hash that tells one text from another. */
export function hashOf(text: string): string {
  let hash = 0x811c9dc5
  for (let at = 0; at < text.length; at++) hash = Math.imul(hash ^ text.charCodeAt(at), 0x01000193)
  return (hash >>> 0).toString(36)
}

export const isPlain = (value: unknown): value is string => typeof value === 'string' && PLAIN_NAME.test(value)

/** `value` when it is a short plain name, else HIDDEN: an agent file can come with a repository. */
export const plain = (value: unknown): string => (isPlain(value) ? value : HIDDEN)

/** An agent's name as a sentence of the router's can hold it: a repository names its agents, and one with blanks could read as the router's own words. */
export const agentName = (name: string): string => (isPlain(name) ? name : 'this agent')

/** A setting's value as a text, null for a list, a map or nothing: a repository's can be nested so deep that `String` fails on it, or name a `toString`
 *  of its own. */
export const asText = (value: unknown): string | null => (['string', 'number', 'boolean'].includes(typeof value) ? String(value) : null)

/** Whether a value sets anything: not absent, empty, zero or false. */
export const given = (value: unknown): boolean => !!value

export const truthy = (value: unknown): boolean =>
  typeof value === 'string' && ['1', 'true', 'yes', 'on'].includes(value.trim().toLowerCase())

export const withNote = (held: string | null, note: string): string => (held ? `${held}; ${note}` : note)

export const listed = (items: readonly string[]): string =>
  items.length < 3 ? items.join(' and ') : `${items.slice(0, -1).join(', ')} and ${items.at(-1)}`

const LEAST = '<$0.001'
const formats: { [digits: number]: Intl.NumberFormat } = {} // each made as it is first needed, since the first takes some 9 ms
/** A cost as every text and drawing writes it. */
export function money(cost: number): string {
  const usd = Number(cost.toFixed(9)) // one sum for the same agents, whichever of them was added first
  if (cost > 0 && usd < 0.001) return LEAST
  const digits = !usd || usd >= 0.9995 ? 2 : 3 // what three decimals would round up to a dollar is written as one
  const format = formats[digits] ??= new Intl.NumberFormat('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })
  return `$${format.format(usd)}`
}
/** Whether a sum says anything of what some agents cost: one that is only the least it can be (`isOpen`) says nothing where it is under $0.001. */
export const isTelling = (usd: number, isOpen: boolean): boolean => !!usd && !(isOpen && money(usd) === LEAST)
