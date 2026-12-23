// Model IDs: the family and the version one names, whichever provider spells it. No version is known here: each is read from an ID someone
// else gave.
import type { Registry } from './registry'
import { bareName } from './text'

export type Version = readonly number[]

const escaped = (text: string): string => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** The version numbers after the family's name in a model ID, or before it in an ID of the oldest form; empty when it names none. */
export function version(id: string | null | undefined, family: string): Version {
  const [name, text] = [escaped(family), (id ?? '').toLowerCase()]
  const found = new RegExp(`${name}-(\\d{1,2})(?:-(\\d{1,2}))?(?!\\d)`).exec(text)
    ?? new RegExp(`claude-(\\d{1,2})(?:-(\\d{1,2}))?-${name}`).exec(text)
  return found ? found.slice(1).filter(part => part !== undefined).map(Number) : []
}

/** Below zero where `a` is the older version, above it where it is the newer. */
export function compare(a: Version, b: Version): number {
  const at = a.findIndex((part, i) => part !== b[i])
  if (at < 0) return a.length - b.length
  return at < b.length ? a[at]! - b[at]! : 1
}

const afterLast = (text: string, mark: string): string => (text.includes(mark) ? text.slice(text.lastIndexOf(mark) + mark.length) : text)

/** A provider's own ID, with its prefix, its date and its revision, or a profile ARN, in the Claude API form. */
export const claudeForm = (entry: string): string => afterLast(afterLast(entry, '/'), 'anthropic.').replace(/-v\d+(:\d+)?$/, '')
  // One that names a major version alone keeps its date: without it, it would stand for each minor version too.
  .replace(/(-\d{1,2}-\d{1,2})[-@]20\d{6}$/, '$1')

/** What a provider puts before the Claude name, such as a region; '' for the Claude API form and for a name that is no ID. */
export const formOf = (id: string): string => /^(.*)claude-/.exec(id.toLowerCase())?.[1] ?? ''

/** An ID with no date at its end. */
export const undated = (id: string): string => id.replace(/-\d{8}$/, '')
/** Whether two IDs may name one model, whichever way a provider, a date or a suffix spells it. */
export const isSame = (a: string, b: string): boolean => undated(claudeForm(bareName(a))) === undated(claudeForm(bareName(b)))

/** The family of an ID as Claude Code's lists match it, by the family's own name alone. */
export const familyIn = (reg: Registry, id: unknown): string | null => reg.family(id, false)
export { bareName as bare }
