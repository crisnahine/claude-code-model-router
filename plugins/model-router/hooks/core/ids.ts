// Model IDs: the version one names, its dated form, and a provider's own spelling of it.
import type { Registry } from './registry'
import { bareName } from './text'

export type Version = readonly number[]

// Claude Code knows these by their dated ID alone: undated, a modelOverrides key maps nothing.
const DATED: Readonly<Record<string, string>> =
  { 'claude-haiku-4-5': '20251001', 'claude-sonnet-4-5': '20250929', 'claude-opus-4-5': '20251101', 'claude-opus-4-1': '20250805' }
// The first version of each family that ignores a user file's top-level effortLevel.
const CURRENT_FROM: Readonly<Record<string, Version>> = { opus: [5, 5], sonnet: [5, 5], haiku: [5, 5], fable: [5, 2] }

export const fullId = (id: string): string => (Object.hasOwn(DATED, id) ? `${id}-${DATED[id]}` : id)
export const isDated = (id: string): boolean => Object.entries(DATED).some(([name, day]) => id === `${name}-${day}`)
const escaped = (text: string): string => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** The version numbers after the family's name in a model ID, or before it in a Claude 3 ID; empty when it names none. */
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

/** `a` names a version, and an older one than `b`. */
export const older = (a: Version, b: Version): boolean => a.length > 0 && compare(a, b) < 0

export function isCurrent(id: string | null, family: string | null): boolean {
  const found = family ? version(id, family) : []
  return !found.length || compare(found, CURRENT_FROM[family!] ?? []) >= 0
}

const afterLast = (text: string, mark: string): string => (text.includes(mark) ? text.slice(text.lastIndexOf(mark) + mark.length) : text)

/** A provider's own ID, such as us.anthropic.claude-opus-4-6-v1:0 or a profile ARN, in the Claude API form. */
export const claudeForm = (entry: string): string => afterLast(afterLast(entry, '/'), 'anthropic.').replace(/-v\d+(:\d+)?$/, '')
  // Sonnet 4's own ID is claude-sonnet-4 and a date: without the date it would stand for 4.5 and 4.6 too.
  .replace(/(-\d{1,2}-\d{1,2})[-@]20\d{6}$/, '$1')

/** A Bedrock ID's own prefix, such as `us.`, a profile ARN's too; '' for one that shows none. */
export function prefixOf(id: string): string {
  const text = id.toLowerCase()
  return text.includes('anthropic.') ? afterLast(text, '/').split('anthropic.')[0]! : ''
}

/** Whether an entry is in a provider's own form and not the Claude API's. */
export const isOwnForm = (entry: string): boolean => /^[\w-]+[.:/]|@/.test(entry.trim())

/** The family of an ID as Claude Code's lists match it, by the family's own name alone. */
export const familyIn = (reg: Registry, id: unknown): string | null => reg.family(id, false)
export { bareName as bare }
