// Reading the loosely typed values a call, a settings file or an agent file can hold.
const HIDDEN = 'not a plain name' // shown in place of a name that isn't plain
const PLAIN_NAME = /^[A-Za-z0-9._:/@[\]-]{1,100}$/

export type Dict = Record<string, unknown>
export const isDict = (value: unknown): value is Dict => !!value && typeof value === 'object' && !Array.isArray(value)

export const isPlain = (value: unknown): value is string => typeof value === 'string' && PLAIN_NAME.test(value)

/** `value` when it is a short plain name, else HIDDEN: an agent file can come with a repository. */
export const plain = (value: unknown): string => (isPlain(value) ? value : HIDDEN)

/** Whether a value sets anything: not absent, empty, zero or false. */
export const given = (value: unknown): boolean => !!value

export const strip = (value: string): string => value.replace(/^[\s\x1c-\x1f\x85]+|[\s\x1c-\x1f\x85]+$/g, '')
export const truthy = (value: unknown): boolean =>
  typeof value === 'string' && ['1', 'true', 'yes', 'on'].includes(strip(value).toLowerCase())

/** A model name as the tables key it: lower case, with no [1m] or other suffix. */
export const bareName = (model: unknown): string => (typeof model === 'string' ? strip(model).toLowerCase().split('[')[0]! : '')

export const withNote = (held: string | null, note: string): string => (held ? `${held}; ${note}` : note)

export const listed = (items: readonly string[]): string =>
  items.length < 3 ? items.join(' and ') : `${items.slice(0, -1).join(', ')} and ${items.at(-1)}`

/** Every way to take `size` of `items`, in order. */
export function choose<T>(items: readonly T[], size: number): T[][] {
  if (size === 0) return [[]]
  return items.flatMap((item, at) => choose(items.slice(at + 1), size - 1).map(rest => [item, ...rest]))
}
