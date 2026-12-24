// The frontmatter of an agent's or a skill's file, as far as routing needs it. The mod is told which definition Claude Code uses (the
// `agent.offer` event: its source and description) and finds its file by that; the settings hooks work out which file wins themselves.
import { unseen } from './claude'
import { strip } from './text'
import type { Definition } from './types'

/** `description` is null for an agent Claude Code hasn't offered yet. */
export type Offer = { source: string; description: string | null }

const OPENER = /^\ufeff?---[^\S\n]*\n/
const KEY = /^([A-Za-z_][\w-]*):(?:[ \t]+(?![ \t])(.*))?$/ // a long run of blanks is taken whole, not tried again at each length
const NO_VALUE = /^(?:null|Null|NULL|~)?$/
const BREAKS = /^(?:[,\]}&!]|[-?:](?:\s|$))/ // YAML's own marks, or no value at all
const NESTED = /:(?:\s|$)/ // nor holds this unquoted: Claude Code reads the file again with such values quoted
const WORD = /^[A-Za-z][\w.:/@[\]-]*$/ // a value YAML reads as this very text
const NOT_TEXT = /^(?:true|false|null|yes|no|on|off|y|n)$/i // and these it doesn't
const NUMBER = /^[-+]?(?:0x[\da-fA-F]+|0o[0-7]+|(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?|\.(?:inf|Inf|INF|nan|NaN|NAN))$/
const SOURCES: Readonly<Record<string, string>> = { 'built-in': 'builtin', plugin: 'plugin', projectSettings: 'project', localSettings: 'project' }

/** One top-level key: the text on its line, whether a comment was cut from it, whether Claude Code quotes it where YAML breaks, and the
 *  lines under it. */
type Entry = { value: string; isCut: boolean; isMarked: boolean; below: string[] }

/** The text without the blanks at its end that YAML passes over, which are fewer than `trimEnd` takes. */
function cut(text: string): string {
  let end = text.length
  while (text[end - 1] === ' ' || text[end - 1] === '\t') end--
  return text.slice(0, end)
}

/** The top-level keys, or null where the lines can't be read for sure, such as a quote left open, which could hold every line after
 *  it. Where Claude Code reads the file again with values quoted, a value with a comment is left unsure. It quotes only one with a mark in
 *  it, none of a key with a digit and, as `isInner` says, none further in (measured). */
function entries(text: string, isInner = false): Map<string, Entry> | null {
  if (/[\0\r]/.test(text)) return null
  const found = new Map<string, Entry>()
  let last: Entry | undefined
  // The column of a key or a dash whose text goes on below, that of the text, and whether a comment ended the value.
  let [block, first, isOver] = [-1, 0, false]
  for (const raw of text.split('\n')) {
    const line = cut(raw)
    if (!line) continue
    if (last && block >= 0 && indent(line) > block) {
      first ||= indent(line)
      if (isOver || indent(line) < first) return null
      last.below.push(line)
      continue
    }
    if (/^[ \t]*#/.test(line)) {
      isOver = block >= 0 || !!last?.value
      continue
    }
    block = /(?:^|[: -])[|>][+-]?$/.test(line) ? line.search(/[^ -]/) : -1
    first = 0
    const key = KEY.exec(line)
    if (!key) {
      if (!last || isOver || /^[|>]/.test(last.value) || !/^(?: |-(?: |$))/.test(line)) return null
      last.below.push(line)
      continue
    }
    isOver = false
    if (found.has(key[1]!)) return null
    const value = uncommented(key[2] ?? '')
    found.set(key[1]!, last = { value, isCut: value !== (key[2] ?? ''), isMarked: /[{}[\]*&#!|>%@`]|: /.test(raw.slice(key[1]!.length + 2)), below: [] })
  }
  const all = [...found.values()]
  if (!all.every(sound) || all.some(({ value, isCut, below }) => (isCut || isInner) && /^[^|>]/.test(value) && below.length)) return null
  const again = [...found].filter(([, { value }]) => needsQuotes(value))
  if (again.length && all.some(({ value, below }) => /^[|>]/.test(value) || (value && below.length))) return null
  if (again.some(([key, { isMarked }]) => isInner || !isMarked || /\d/.test(key))) return null
  if (again.length) for (const entry of all) if (entry.isCut || /^[[{]/.test(entry.value)) entry.value = '?'
  return found
}

/** Whether YAML takes the value and the lines under it as they stand, or once the value is quoted. */
function sound({ value, below }: Pick<Entry, 'value' | 'below'>): boolean {
  if (BREAKS.test(value)) return false
  if (/^["'[{]/.test(value)) return (closed(value) || needsQuotes(value)) && !below.length
  if (/^[|>]/.test(value)) return /^[|>][+-]?$/.test(value)
  if (value) return !below.some(line => NESTED.test(line) || !line.startsWith(' '))
  const [first] = below
  return !first || !/^\s*-/.test(first) || below.every(line => (/^\s*-(?:\s|$)/.test(line) ? indent(line) >= indent(first) : indent(line) > indent(first)))
}

const indent = (line: string): number => line.search(/[^ ]/)
/** Whether YAML breaks at a value unless it is in quotes, as at text after a closed bracket. */
const needsQuotes = (value: string): boolean =>
  /^[*@`%]/.test(value) || (/^[[{]/.test(value) ? TOKEN.test(value) && !closed(value) : !/^["']/.test(value) && NESTED.test(value))
// Text in double quotes, with the escapes for which YAML doesn't take the whole file for broken.
const STRING = /"(?:[^"\\]|\\(?:[0abt\tnvfre "/\\N_LP]|x[\da-fA-F]{2}|u(?![dD][89a-fA-F])[\da-fA-F]{4}|u[dD][89abAB][\da-fA-F]{2}\\u[dD][c-fC-F][\da-fA-F]{2}))*"/
// A value in quotes or brackets, whole.
const TOKEN = new RegExp(`^(?:${STRING.source}|${/'(?:[^']|'')*'|\[(?:[^[\]{}"']|"[^"\\]*"|'[^']*')*\]|\{[^[\]{}"']*\}/.source})`)
const closed = (value: string): boolean => TOKEN.exec(value)?.[0] === value

/** The value without a YAML comment: a # at the start or after a blank, outside quotes. */
function uncommented(text: string): string {
  const token = TOKEN.exec(text)?.[0]
  if (token) return /^[ \t]+#/.test(text.slice(token.length)) ? token : text
  return cut(text.replace(/(?:^|[ \t])#.*$/, ''))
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

/** A file's frontmatter: null for a file with none, undefined for one it opens in and never closes. */
function headIn(raw: string): string | null | undefined {
  const text = raw.replaceAll('\r\n', '\n')
  const opener = OPENER.exec(text)
  if (!opener) return null
  const rest = text.slice(opener[0].length)
  const close = rest.indexOf('---') // Claude Code closes it at the first ---, mid-line too
  return close < 0 ? undefined : rest.slice(0, close)
}

/** The name a skill's file gives it: null where it has none, undefined where this reader can't tell. YAML reads 0x10 as a number, which
 *  Claude Code writes as 16. */
function nameOf(entry: Entry | undefined): string | null | undefined {
  if (!entry) return null
  if (!NUMBER.test(entry.value) || entry.below.length) return textOf(entry) ?? undefined
  const number = Number(entry.value)
  return Number.isNaN(number) ? undefined : String(number)
}

/** What a skill's or a command's file says of how it runs. One that `waits` for a file of its `paths` to be read, or that is only `typed`, may
 *  leave its name to another copy. Null is a key it doesn't have, and undefined one this reader can't be sure of. */
export type Skill = { name: string | null | undefined; forks: boolean; waits: boolean; typed: boolean; agent: string | null | undefined; model: string | null | undefined; effort: string | null | undefined }
export function skillIn(text: string): Skill {
  const head = headIn(text)
  const keys = head ? entries(head) : head === undefined ? null : new Map<string, Entry>()
  // Claude Code takes both words in these very letters (measured). In lines this reader can't take, only an escape or a word broken over two
  // lines hides them from a search.
  if (!keys) return { name: undefined, forks: head === undefined || (/context|\\[xuU\r\n]/.test(head!) && /fork|\\[xuU\r\n]/.test(head!)), waits: true, typed: true, agent: undefined, model: undefined, effort: undefined }
  const context = word(keys.get('context'))
  const typed = keys.get('disable-model-invocation')
  return { name: nameOf(keys.get('name')), forks: context === undefined || context === 'fork', waits: keys.has('paths'),
    typed: !!typed && (typed.value !== 'false' || typed.below.length > 0),
    agent: word(keys.get('agent')), model: word(keys.get('model')), effort: word(keys.get('effort')) }
}

/** What one agent file says, its description where that is one line. A value this reader can't be sure of is marked, never guessed. */
export type AgentFile = { stem: string; name: string | null; description: string | null; definition: Definition }
export function agentIn(path: string, text: string): AgentFile {
  const head = headIn(text)
  const keys = head ? entries(head) : new Map<string, Entry>()
  const [model, effort] = [word(keys?.get('model')), word(keys?.get('effort'))]
  const inherits = model?.toLowerCase() === 'inherit'
  return {
    stem: path.split(/[\\/]/).at(-1)!.replace(/\.md$/i, ''), name: ownName(keys?.get('name')) ?? null, description: textOf(keys?.get('description')),
    definition: {
      model: inherits ? null : model ?? null, inherits, effort: effort ?? null, ...(keys && model !== undefined ? {} : { modelUnread: true }), ...(effort === undefined ? { effortUnread: true } : {}),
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
  if (/^[[{]/.test(value) || NO_VALUE.test(value) || /^(?:true|True|TRUE|false|False|FALSE)$/.test(value) || NUMBER.test(value)) return false
  return NOT_TEXT.test(value) ? undefined : true
}

/** The text a file has as its name: null where it has none or one Claude Code skips the file for (measured), undefined where this reader
 *  can't tell. */
function ownName(entry: Entry | undefined): string | null | undefined {
  if (!entry || (NO_VALUE.test(entry.value) && !entry.below.length)) return null
  const text = isText(entry) ? textOf(entry) : null
  return text === null ? undefined : text.startsWith('-') || text.normalize('NFKC').includes(':') || text.length > 256 ? null : text
}

/** The name of the agent a file defines: null where Claude Code skips the file, which it does with no name or no text as its description,
 *  undefined where this reader can't tell. `isWhole` says that the text is all of the file. */
export function nameIn(text: string, isWhole = false): string | null | undefined {
  const head = headIn(text)
  if (typeof head !== 'string') return isWhole ? null : head
  const keys = entries(head)
  return !keys ? undefined : isText(keys.get('description')) === false ? null : ownName(keys.get('name'))
}

/** What lies under a key: the lines of each item of a list, its dash taken for a blank, or null for no list. */
function itemsOf(below: readonly string[]): string[][] | null {
  const items: string[][] = []
  for (const line of below) {
    const isFirst = indent(line) === indent(below[0]!)
    if (isFirst !== /^ *- /.test(line) && (isFirst || !items.length)) return null
    if (isFirst) items.push([line.replace('-', ' ')])
    else items.at(-1)!.push(line)
  }
  return items
}
/** The keys of a map there. */
function inner(lines: readonly string[]): Map<string, Entry> | null {
  const at = indent(lines[0] ?? '')
  return lines.every(line => indent(line) >= at) ? entries(lines.map(line => line.slice(at)).join('\n'), true) : null
}
// A list or a map on one line, of words and quoted text.
const ITEM = String.raw`(?:(?:${STRING.source}|'(?:[^']|'')*') *|(?:[\w$/.~(]|-(?=[\w-]))(?:[^,:#[\]{}"']|:(?=[\w*]))*)`
const FLOW = new RegExp(String.raw`^(?:\[ *(?:${ITEM}(?:, *${ITEM})*)?\]|\{ *(?:[\w-]+: +${ITEM}(?:, *[\w-]+: +${ITEM})*)?\})$`)
const isTaken = (value: string): boolean => sound({ value, below: [] }) && (!/^[[{]/.test(value) || FLOW.test(value))
/** Whether YAML surely takes a map, all the way in. */
const isWhole = (keys: Map<string, Entry> | null): boolean => !!keys && [...keys.values()].every(({ value, below }) => (value ? value === '?' || isTaken(value) : !below.length || areWhole(below)))
/** The same of the lines under a key. */
function areWhole(below: readonly string[]): boolean {
  const isAlone = (item: readonly string[]): boolean => item.length === 1 && !KEY.test(item[0]!.trim())
  const isOne = (value: string): boolean => isTaken(value) && !needsQuotes(value)
  return itemsOf(below)?.every(item => (isAlone(item) ? isOne(uncommented(item[0]!.trim())) : isWhole(inner(item)))) ?? isWhole(inner(below))
}

// What a hook of each type has to have, and what each key of a hook or its group holds. Claude Code skips the file for another kind (measured).
const HOOKS = new Map(Object.entries({ command: ['command'], prompt: ['prompt'], agent: ['prompt'], http: ['url'], mcp_tool: ['server', 'tool'] }))
const isWritten = (entry: Entry | undefined): boolean => isText(entry) === true || /^(?:""|'')$/.test(entry?.value ?? '')
const isWord = (text: string): boolean => !needsQuotes(uncommented(text.trim())) && isWritten({ value: uncommented(text.trim()), isCut: false, isMarked: false, below: [] })
const areWords = ({ value, below }: Entry): boolean => (below.length ? !!itemsOf(below)?.every(item => item.length === 1 && isWord(item[0]!)) : value === '[]' || (/^\[/.test(value) && value.slice(1, -1).split(',').every(isWord)))
const areNamed = ({ value, below }: Entry): boolean => (below.length ? [...inner(below)?.values() ?? [undefined]].every(isWritten) : value === '{}' || (/^\{/.test(value) && value.slice(1, -1).split(',').every(part => isWord(part.replace(/^[^:]*:/, '')))))
const KINDS: readonly [RegExp, (entry: Entry) => boolean][] = [
  [/^(?:type|matcher|command|prompt|server|tool|if|statusMessage|model)$/, isWritten],
  [/^rewake(?:Message|Summary)$/, entry => isText(entry) === true],
  [/^hooks$/, () => true], // looked at by itself
  [/^url$/, ({ value }) => /^["']?https?:\/\/./.test(value)],
  [/^(?:once|async|asyncRewake|continueOnBlock)$/, ({ value }) => /^(?:true|false)$/.test(value)],
  [/^timeout$/, ({ value }) => NUMBER.test(value) && Number(value) > 0],
  [/^shell$/, ({ value }) => /^(?:bash|powershell)$/.test(value)],
  [/^(?:args|allowedEnvVars)$/, areWords],
  [/^headers$/, areNamed],
  [/^input$/, ({ value, below }) => (below.length ? !!inner(below) : value.startsWith('{'))],
]
/** Whether a key holds a list of maps that each pass, with no key in them that this doesn't know or that holds another kind. */
const areAll = ({ value, below }: Entry, passes: (keys: Map<string, Entry>) => boolean): boolean => (below.length ? !!itemsOf(below)?.every(item => {
  const keys = inner(item)
  return !!keys && [...keys].every(([key, entry]) => KINDS.some(([named, isKind]) => named.test(key) && isKind(entry))) && passes(keys)
}) : value === '[]')

const DECIDING = /(?:PreToolUse|PermissionRequest)["']? *:/i
/** Whether Claude Code surely loads an agent's file. It skips one that YAML doesn't take, and one whose hooks that decide on a tool have a
 *  part it can't take or stand outside `hooks` (measured). */
function isLoaded(keys: Map<string, Entry>): boolean {
  const { hooks, ...others } = Object.fromEntries(keys)
  const holds = ({ value, below }: Entry, mark: RegExp): boolean => [/^[[{]/.test(value) ? value : '', ...below].some(text => mark.test(text))
  if (!isWhole(keys) || Object.entries(others).some(([name, entry]) => DECIDING.test(`${name}:`) || holds(entry, DECIDING) || holds(entry, /hooks["']? *:/))) return false
  if (!hooks?.below.length) return !hooks || NO_VALUE.test(hooks.value) || /^\{ *\}$/.test(hooks.value)
  const isHook = (keys: Map<string, Entry>): boolean => !!HOOKS.get(word(keys.get('type')) ?? '')?.every(key => isWritten(keys.get(key)))
  return [...inner(hooks.below) ?? [['hooks', hooks] as const]].every(([name, event]) => name !== 'hooks' && /^ *-|^$/.test(event.below[0] ?? '') && !holds(event, DECIDING)
    && (!DECIDING.test(`${name}:`) || (!event.value && !event.below.length) || areAll(event, group => !!group.get('hooks') && areAll(group.get('hooks')!, isHook))))
}

/** Whether a file defines the agent `name`, undefined where it may. Claude Code runs the next file of that name for one it skips. Where
 *  `isSure` is asked for, a file it may skip for anything else in it is one that may. */
export function defines(text: string, name: string, isSure = false): boolean | undefined {
  const own = nameIn(text)
  if (own !== undefined && own !== name) return false
  if (own !== undefined) {
    const keys = entries(headIn(text)!)!
    return isSure && !isLoaded(keys) ? undefined : isText(keys.get('description'))
  }
  const head = headIn(text)
  // Only an escape hides a name from a search for it.
  return head === undefined || loose(head!).includes(loose(name)) || /\\[xuU\n]/.test(head!) ? undefined : false
}

/** The last part of the name that a plugin's file gives its agent, `stem` where it names none: undefined where this reader can't tell. Claude
 *  Code loads such a file whatever else is wrong with it, but then on no model of its own (measured). */
export function leafIn(text: string, stem: string): string | undefined {
  const head = headIn(text)
  const keys = head ? entries(head) : null
  const name = keys?.get('name')
  if (!isWhole(keys)) return undefined
  return !name || (NO_VALUE.test(name.value) && !name.below.length) ? stem : isText(name) ? textOf(name) ?? undefined : undefined
}

/** A name as Claude Code compares one that no agent has to the letter: `General_Purpose` starts general-purpose. */
export const loose = (name: string): string => name.normalize('NFKC').toLowerCase().replace(/[\p{White_Space}\p{Pd}_]/gu, '')

/** The definition Claude Code runs for `agent`: of the files its source may hold, the one with the offer's name and description, from the
 *  first of `folders` that has one. An agent that comes from no file, or that one folder's files can't tell apart, gives the stand-in,
 *  whose model the router takes as unknown. */
export function definitionAmong(agent: string, offer: Offer, folders: readonly (readonly AgentFile[])[]): Definition {
  const source = SOURCES[offer.source] ?? 'user'
  const leaf = agent.split(':').at(-1)!
  if (source === 'builtin') return { source, name: agent, model: null, effort: null }
  const named = folders.map(files => files.filter(file => file.name === leaf || (source === 'plugin' && file.stem === leaf)))
  const plain = (text: string): string => strip(text.replaceAll('\\n', '\n')) // Claude Code reads \n in a description as a line break
  const offered = offer.description === null ? null : plain(offer.description)
  const nearest = (fits: (description: string | null) => boolean) => named.map(files => files.filter(file => fits(file.description))).find(files => files.length)
  // A description this reader can't take whole says nothing; another one is a file Claude Code hasn't loaded as it is now.
  const fits = nearest(own => offered === null || (own !== null && plain(own) === offered)) ?? nearest(own => own === null) ?? []
  const [first, ...others] = fits.map(file => file.definition)
  const alike = others.every(other => ['model', 'inherits', 'effort', 'modelUnread', 'effortUnread'].every(key =>
    other[key as keyof Definition] === first![key as keyof Definition]))
  return first && alike ? { ...first, source, name: leaf } : { ...unseen(agent), source }
}

/** The same from the text of files that lie in one folder. */
export const definitionOf = (agent: string, offer: Offer, files: readonly { path: string; text: string }[]): Definition =>
  definitionAmong(agent, offer, [files.map(({ path, text }) => agentIn(path, text))])
