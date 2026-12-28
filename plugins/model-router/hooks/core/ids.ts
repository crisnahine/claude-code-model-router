// Model IDs: the family and the version one names, whichever provider spells it. No version of a model is listed here: each is read from an ID
// someone else gave.
import type { Registry } from './registry'

type Version = readonly number[]

/** The families, the weakest first, as in `config/models.json`, for where nothing can read that. `families.test.ts` holds the two together. */
export const TIERS: readonly string[] = ['haiku', 'sonnet', 'opus', 'fable']

const PLANS = new Map([['sonnet', 'opus'], ['haiku', 'sonnet']]) // of a session on `opusplan` and of one on `haiku` (measured on 2.1.358)
/** The family that a session may run on in plan mode where Claude Code names `family` for it, or null. Nothing tells `opusplan` from `sonnet` there, nor `haiku` from its full ID. */
export const inPlanMode = (family: string | null): string | null => PLANS.get(family ?? '') ?? null

/** A model name as the tables key it: lower case, with no blanks around it and no [1m] at its end. Claude Code cuts nothing else off one in a list
 *  (measured on 2.1.358). */
export const bare = (model: unknown): string => (typeof model === 'string' ? model.trim().toLowerCase().replace(/\[1m\]$/, '') : '')

/** The name of a model to run with any [1m] in it at its end: Claude Code cuts it out wherever it stands, and goes by what is left (measured on 2.1.355 and
 *  2.1.358). */
export function tidy(model: string): string {
  const name = model.replace(/\[1m\]/gi, '')
  return name === model ? model : `${name}[1m]`
}

/** `text` for a place in a pattern, where it matches itself. */
export const escaped = (text: string): string => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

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

const UNDATED = [4, 6] // from here on a model's ID has no date
/** Whether `id` can be the whole ID of a model of `family`: one that names no minor version may be none's, and an older one lacks its date. */
export function isWhole(id: string, family: string): boolean {
  const own = version(id, family)
  return /[-@]20\d{6}/.test(id) || (own.length > 1 && compare(own, UNDATED) >= 0)
}

const STEADY = [5, 2] // from here on every version of each family starts at the same effort, and passes over a level at the top of the person's own file
/** Whether `id` names a version of `family` from before Claude Code gave each new one the same default effort: these start at others, which
 *  nothing here knows. A new release changes nothing about it (measured on 2.1.357). */
export function isOlder(id: string | null, family: string): boolean {
  const own = version(id, family)
  return own.length > 0 && compare(own, STEADY) < 0
}

/** Whether Claude Code sends one effort for a whole request to `id`, a version of `family`. Another one then finds none of the conversation in the
 *  prompt cache. Later versions get a new effort in a message after it, and keep the cache (measured on 2.1.355 and 2.1.358). */
export function hasOneEffort(id: string, family: string): boolean {
  const own = version(id, family)
  return own.length > 0 && compare(own, family === 'fable' ? [5, 1] : [5, 5]) < 0
}

/** Whether `id` names the one version of Opus that `session_routing: auto` was tested on. */
export const isTested = (id: string): boolean => compare(version(id, 'opus'), [5, 6]) === 0

const afterLast = (text: string, mark: string): string => (text.includes(mark) ? text.slice(text.lastIndexOf(mark) + mark.length) : text)

/** A provider's own ID, with its prefix, its date and its revision, or a profile ARN, in the Claude API form. */
export const claudeForm = (entry: string): string => afterLast(afterLast(entry, '/'), 'anthropic.').replace(/-v\d+(:\d+)?$/, '')
  // One that names a major version alone keeps its date: without it, it would stand for each minor version too.
  .replace(/(-\d{1,2}-\d{1,2})[-@]20\d{6}$/, '$1')

/** Whether two names can be one model. A reply can spell it otherwise than the request did, as Amazon Bedrock and gateways do: with a prefix, a
 *  date or a dot in its version, or by a name of their own that tells no version. `family` tells whose a name is. */
export function isSame(a: string, b: string, family: (name: string) => string | null): boolean {
  const [one, other] = [a, b].map(name => claudeForm(bare(name).replace(/(\d)[._](?=\d)/g, '$1-'))) as [string, string]
  const own = family(a)
  if (one === other || !own || own !== family(b)) return one === other
  const [was, now] = [one, other].map(name => (name.includes('claude') ? version(name, own) : []).join().replace(/,0$/, ''))
  return !was || !now || was === now
}

/** What a provider puts before the Claude name, such as a region; '' for the Claude API form and for a name that is no ID. */
export const formOf = (id: string): string => /^(.*)claude-/.exec(id.toLowerCase())?.[1] ?? ''

const AREAS = new Map([['us', 'us'], ['eu', 'eu'], ['apac', 'ap'], ['jp', 'ap'], ['au', 'ap'], ['us-gov', 'us-gov']])
/** The part of the world where Amazon Bedrock serves the IDs that have `form` before the Claude name; null for `global.`, for a prefix nothing here
 *  knows and for none. */
export const areaOf = (form: string | null): string | null => AREAS.get(/(?<![a-z-])([a-z-]+)\.anthropic\.$/.exec(form ?? '')?.[1] ?? '') ?? null

/** The family of an ID as Claude Code's lists match it, by the family's own name alone. */
export const familyIn = (reg: Registry, id: unknown): string | null => reg.family(id, false)

const WHOLE = /^(?:(?:[a-z-]+\.)?anthropic\.)?claude-(?:[a-z]+-\d{1,2}(?:-\d{1,2})?|\d{1,2}(?:-\d{1,2})?-[a-z]+)(?:[-@]20\d{6})?(?:-v\d+(?::\d+)?)?$/
/** Whether a name is the whole ID of one of Claude's models, of a family known here or not, in the form of the Claude API, of Amazon Bedrock or of Google Cloud. */
export const isId = (name: string): boolean => WHOLE.test(bare(name))
/** The family of a name that tells by itself which model it is: a family's own name, or a whole ID. Null for every other one, such as a mode, a deployment's name or an ID with anything around it. */
export function plainly(reg: Registry, name: string): string | null {
  const text = bare(name)
  const family = reg.has(text) || isId(text) ? reg.family(text) : null
  return reg.trusted(family) ? family : null
}
