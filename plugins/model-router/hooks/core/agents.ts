// An agent file's frontmatter, as far as routing needs it. Claude Code names the definition it uses before each start (the
// `agent.offer` event: its source and description), so this reads the winning file and never works out which one wins.
import { unseen } from './claude'
import { strip } from './text'
import type { Definition } from './types'

/** `description` is null for an agent Claude Code hasn't offered yet. */
export type Offer = { source: string; description: string | null }

const OPENER = /^\ufeff?---[^\S\n]*\n/
const KEY = /^([A-Za-z_][\w-]*):(?:[ \t]+(.*))?$/
const NO_VALUE = /^(?:null|Null|NULL|~)?$/
const BREAKS = /^(?:[@`%,\]}&!]|[-?:](?:\s|$))/ // YAML's own marks, or no value at all
const NESTED = /:(?:\s|$)/ // nor holds this unquoted: Claude Code reads the file again with such values quoted
const WORD = /^[A-Za-z][\w.:/@[\]-]*$/ // a value YAML reads as this very text
const NOT_TEXT = /^(?:true|false|null|yes|no|on|off|y|n)$/i // and these it doesn't
const TOOL = /^[A-Za-z_*][\w*.-]*(?:\([^()]*\))?$/
const SOURCES: Readonly<Record<string, string>> = { 'built-in': 'builtin', plugin: 'plugin', projectSettings: 'project', localSettings: 'project' }

/** One top-level key: the text on its line, whether a comment was cut from it, and the lines under it. */
type Entry = { value: string; cut: boolean; below: string[] }

/** The top-level keys, or null where the lines can't be read for sure, such as a quote left open, which could hold every line after
 *  it. Where Claude Code may read the file again with values quoted, a value with a comment is left unsure. */
function entries(text: string): Map<string, Entry> | null {
  const found = new Map<string, Entry>()
  let last: Entry | undefined
  for (const line of text.split('\n').map(line => line.trimEnd())) {
    if (!line || /^\s*#/.test(line)) continue
    const key = KEY.exec(line)
    if (!key) {
      if (!last || !/^(?: |-(?: |$))/.test(line)) return null
      last.below.push(line)
      continue
    }
    if (found.has(key[1]!)) return null
    const value = uncommented(key[2] ?? '')
    found.set(key[1]!, last = { value, cut: value !== (key[2] ?? '').trim(), below: [] })
  }
  const all = [...found.values()]
  if (!all.every(sound)) return null
  const again = all.some(({ value }) => (/^["']/.test(value) ? value.includes('\\') : /^\*/.test(value) || (!/^[[{]/.test(value) && NESTED.test(value))))
  if (again && all.some(({ value, below }) => /^[|>]/.test(value) || (value && below.length))) return null
  if (again) for (const entry of all) if (entry.cut) entry.value = '?'
  return found
}

/** Whether YAML takes the value and the lines under it as they stand, or once the value is quoted. */
function sound({ value, below }: Entry): boolean {
  if (BREAKS.test(value)) return false
  if (/^["'[{]/.test(value)) return closed(value) && !below.length
  if (/^[|>]/.test(value)) return /^[|>][+-]?$/.test(value)
  if (value) return !below.some(line => NESTED.test(line) || !line.startsWith(' '))
  const [first] = below
  const indent = (line: string): number => line.search(/\S/)
  return !first || !/^\s*-/.test(first) || below.every(line => (/^\s*-(?:\s|$)/.test(line) ? indent(line) >= indent(first) : indent(line) > indent(first)))
}

// A value in quotes or brackets, whole.
const TOKEN = /^(?:"(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|\[(?:[^[\]{}"']|"[^"\\]*"|'[^']*')*\]|\{[^[\]{}"']*\})/
const closed = (value: string): boolean => TOKEN.exec(value)?.[0] === value

/** The value without a YAML comment: a # at the start or after a blank, outside quotes. */
function uncommented(text: string): string {
  const value = text.trim()
  const token = TOKEN.exec(value)?.[0]
  if (token) return /^\s+#/.test(value.slice(token.length)) ? token : value
  return value.replace(/(?:^|\s+)#.*$/, '')
}

/** The text of a one-line value, or null where it goes on below or has an escape this reader doesn't take. */
function textOf(entry: Entry | undefined): string | null {
  if (!entry?.value || entry.below.length || /^[[{|>*?]/.test(entry.value)) return null
  if (entry.value.startsWith("'")) return entry.value.slice(1, -1).replaceAll("''", "'")
  if (!entry.value.startsWith('"')) return entry.value
  try {
    return JSON.parse(entry.value) as string
  } catch {
    return null
  }
}

/** A key's one word: null where it has none, undefined where this reader can't tell. */
function word(entry: Entry | undefined): string | null | undefined {
  if (!entry) return null
  if (entry.below.length) return undefined
  if (NO_VALUE.test(entry.value)) return null
  const quoted = /^["']/.test(entry.value)
  const text = quoted ? entry.value.slice(1, -1) : entry.value
  return WORD.test(text) && (quoted || !NOT_TEXT.test(text)) ? text : undefined
}

/** The tools a key lists, as `a, b`, `[a, b]` or `- a` lines; null where it has none or this reader can't tell. */
function toolsIn(entry: Entry | undefined): string[] | null {
  if (!entry) return null
  let items: string[]
  if (!entry.value) items = entry.below.map(line => (/^\s*-\s/.test(line) ? uncommented(line.replace(/^\s*-\s+/, '')) : '?'))
  else if (entry.below.length || /^[|>&*!{]/.test(entry.value)) return null
  else items = entry.value.replace(/^(\[|["'])(.*)[\]"']$/, '$2').split(/,(?![^()]*\))/)
  items = items.map(item => item.trim().replace(/^(["'])(.*)\1$/, '$2')).filter(item => item)
  return items.length && items.every(item => TOOL.test(item) && !NOT_TEXT.test(item)) ? items : null
}

/** A file's frontmatter: null for a file with none, undefined for one it opens in and never closes. */
function headIn(raw: string): string | null | undefined {
  const text = raw.replaceAll('\r\n', '\n')
  const opener = OPENER.exec(text)
  if (!opener) return null
  const rest = text.slice(opener[0].length)
  const close = rest.indexOf('---') // Claude Code closes it at the first ---, mid-line too
  return close < 0 ? undefined : rest.slice(0, close)
}

// A skill with one of these leaves its name to another until a file it waits for is read, or where only a person or only Claude may start it.
const YIELDS = ['paths', 'disable-model-invocation', 'user-invocable']

/** What a skill's or a command's file says of how it runs, and whether it `yields` its name to another copy at times. Null is a key it doesn't have, and undefined one this reader can't be sure of. */
export type Skill = { name: string | null | undefined; forks: boolean; yields: boolean; agent: string | null | undefined; model: string | null | undefined; effort: string | null | undefined }
export function skillIn(text: string): Skill {
  const head = headIn(text)
  const keys = head ? entries(head) : head === undefined ? null : new Map<string, Entry>()
  if (!keys) return { name: undefined, forks: head === undefined || /fork/i.test(head!), yields: true, agent: undefined, model: undefined, effort: undefined }
  const [name, context] = [keys.get('name'), word(keys.get('context'))]
  return { name: name ? textOf(name) ?? undefined : null, forks: context === undefined || context?.toLowerCase() === 'fork', yields: YIELDS.some(key => keys.has(key)),
    agent: word(keys.get('agent')), model: word(keys.get('model')), effort: word(keys.get('effort')) }
}

/** What one agent file says, its description where that is one line. A value this reader can't be sure of is marked, never guessed. */
function readAgent(text: string): { name: string | null; description: string | null; definition: Definition } {
  const head = headIn(text)
  const keys = head ? entries(head) : new Map<string, Entry>()
  const [model, effort] = [word(keys?.get('model')), word(keys?.get('effort'))]
  const inherits = model?.toLowerCase() === 'inherit'
  return {
    name: keys ? word(keys.get('name')) ?? null : null, description: textOf(keys?.get('description')),
    definition: {
      model: inherits ? null : model ?? null, inherits, effort: effort ?? null, tools: toolsIn(keys?.get('tools')),
      disallowed: toolsIn(keys?.get('disallowedTools')), memory: !keys || keys.has('memory'),
      ...(keys && model !== undefined ? {} : { modelUnread: true }),
    },
  }
}

/** Whether a key holds text, as an agent's description must; undefined where this reader can't tell. */
function isText(entry: Entry | undefined): boolean | undefined {
  if (!entry) return false
  const { value, below } = entry
  if (!value && below.some(line => /^\s*-(?:\s|$)/.test(line) || NESTED.test(line))) return undefined
  if (!value || /^[|>]/.test(value) || below.length) return below.length > 0
  if (/^["']/.test(value)) return value.length > 2
  if (/^[[{]/.test(value) || NO_VALUE.test(value) || /^(?:true|false)$/i.test(value) || !Number.isNaN(Number(value))) return false
  return NOT_TEXT.test(value) ? undefined : true
}

/** Whether a file defines the agent `name`, undefined where it may. Claude Code skips a file with no name, or with no text as its
 *  description, and runs the next one of that name. */
export function defines(text: string, name: string): boolean | undefined {
  const head = headIn(text)
  if (head === undefined) return undefined
  const keys = head === null ? null : entries(head)
  const own = keys ? word(keys.get('name')) : head === null ? null : undefined
  // Only an escape hides a name from a search for it.
  if (own === undefined) return head!.includes(name) || /\\[xuU\n]/.test(head!) ? undefined : false
  return own === name && isText(keys!.get('description'))
}

/** The definition Claude Code runs for `agent`: of the files its source may hold, the one with the offer's name and description. An
 *  agent that comes from no file, or that these can't tell apart, gives the stand-in, whose model the router takes as unknown. */
export function definitionOf(agent: string, offer: Offer, files: readonly { path: string; text: string }[]): Definition {
  const source = SOURCES[offer.source] ?? 'user'
  const leaf = agent.split(':').at(-1)!
  if (source === 'builtin') return { source, name: agent, model: null, effort: null }
  const stem = (path: string): string => path.split(/[\\/]/).at(-1)!.replace(/\.md$/i, '')
  const named = files.map(({ path, text }) => ({ ...readAgent(text), stem: stem(path) }))
    .filter(file => file.name === leaf || (source === 'plugin' && file.stem === leaf))
  const plain = (text: string): string => strip(text.replaceAll('\\n', '\n')) // Claude Code reads \n in a description as a line break
  const offered = offer.description === null ? null : plain(offer.description)
  const same = named.filter(file => offered === null || (file.description !== null && plain(file.description) === offered))
  // A description this reader can't take whole says nothing; another one is a file Claude Code hasn't loaded as it is now.
  const fits = same.length ? same : named.filter(file => file.description === null)
  const [first, ...others] = fits.map(file => file.definition)
  const alike = others.every(other => ['model', 'inherits', 'effort', 'modelUnread'].every(key =>
    other[key as keyof Definition] === first![key as keyof Definition]))
  return first && alike ? { ...first, source, name: leaf } : { ...unseen(agent), source }
}
