// Reading the loosely typed values a call, a settings file or an agent file can hold.
const HIDDEN = 'not a plain name' // shown in place of a name that isn't plain
/** Where the person sets max_tier and the others, in words that hold wherever they read them: VS Code's own /config is another one. */
export const OPTIONS = "Model Router's options (/config in a terminal)"
const PLAIN_NAME = /^[A-Za-z0-9._:/@[\]-]{1,100}$/

export type Dict = Record<string, unknown>
export const isDict = (value: unknown): value is Dict => !!value && typeof value === 'object' && !Array.isArray(value)
/** The entries of a table that are tables themselves. */
export const dicts = (value: unknown): Record<string, any> => Object.fromEntries(Object.entries(isDict(value) ? value : {}).filter(([, one]) => isDict(one)))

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

/** A setting's value as the text that Claude Code makes a variable of, null for a list, a map or nothing: a repository's can be nested so deep that
 *  `String` fails on it, or name a `toString` of its own. */
export const asText = (value: unknown): string | null => (['string', 'number', 'boolean'].includes(typeof value) ? String(value) : null)

/** Whether a value sets anything: not absent, empty, zero or false. */
export const given = (value: unknown): boolean => !!value

export const truthy = (value: unknown): boolean =>
  typeof value === 'string' && ['1', 'true', 'yes', 'on'].includes(value.trim().toLowerCase())

export const withNote = (held: string | null, note: string): string => (held ? `${held}; ${note}` : note)

export const listed = (items: readonly string[]): string =>
  items.length < 3 ? items.join(' and ') : `${items.slice(0, -1).join(', ')} and ${items.at(-1)}`
