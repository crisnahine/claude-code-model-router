// The frontmatter of an agent's or a skill's file, as far as routing needs it. The mod is told which definition Claude Code uses (the
// `agent.offer` event: its source and description) and finds its file by that; the settings hooks work out which file wins themselves.
import { unseen } from './claude'
import type { Definition } from './types'

/** `description` is null for an agent Claude Code hasn't offered yet. */
export type Offer = { source: string; description: string | null }

export const HEAD = 24_000 // bytes of an agent file that are read for what stands at its top
export const LARGEST = 1_048_576 // bytes in the largest agent file Claude Code loads (measured, case `agent-file-size`)
const OPENER = /^\ufeff?---[^\S\n]*\n/
const KEY = /^(?:([A-Za-z_][\w-]*)|"([\w-]+)"|'([\w-]+)')([ \t]*):(?:[ \t]+(?![ \t])(.*))?$/ // a long run of blanks is taken whole, not tried again at each length
const BLOCK = /(?:^|[: -])[|>](?:[+-]?[1-9]?|[1-9][+-])(?:[ \t]+#[^]*)?$/ // a text that goes on below, with how far in it stands and how it ends
const ANCHOR = /^&([\w-]+)[ \t]+(?=[\w"'])/
const UNSURE = '? ' // stands for a value that is text on one try and none on the next, and before one that is text either way
const NO_VALUE = /^(?:null|Null|NULL|~)?$/
const BREAKS = /^(?:[,\]}&!]|[-?:](?:\s|$))/ // YAML's own marks, or no value at all
const NESTED = /:(?:\s|$)/ // nor holds this unquoted: Claude Code reads the file again with such values quoted
const WORD = /^[A-Za-z][\w.:/@[\]-]*$/ // a value YAML reads as this very text
const NOT_TEXT = /^(?:true|false|null|yes|no|on|off|y|n)$/i // and these it doesn't
const NUMBER = /^[-+]?(?:0x[\da-fA-F]+|0o[0-7]+|(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?|\.(?:inf|Inf|INF|nan|NaN|NAN))$/
const SOURCES: Readonly<Record<string, string>> = { 'built-in': 'builtin', plugin: 'plugin', projectSettings: 'project', localSettings: 'project' }

/** One top-level key: the text on its line, whether a comment or an anchor was cut from it, whether Claude Code quotes it where YAML breaks, and
 *  the lines under it, for text in quotes or brackets those it goes on over. A blank row is among them only where a text below begins with it. */
type Entry = { value: string; isCut: boolean; isMarked: boolean; below: string[] }

/** The text without the blanks at its end that YAML passes over, which are fewer than `trimEnd` takes. */
function cut(text: string): string {
  let end = text.length
  while (text[end - 1] === ' ' || text[end - 1] === '\t') end--
  return text.slice(0, end)
}

/** The top-level keys, or null where the lines can't be read for sure, such as a quote left open, which could hold every line after
 *  it. The last of two with one name counts. Where Claude Code reads the file again with values quoted, a value with a comment is left unsure. It
 *  quotes only one with a mark in it, none of a key with a digit or of one that is itself quoted or has a blank after it, and, as `isInner`
 *  says, none further in (measured). */
function entries(text: string, isInner = false): Map<string, Entry> | null {
  if (/[\0\r]/.test(text)) return null
  const [found, all, anchors] = [new Map<string, Entry>(), [] as Entry[], new Map<string, Entry>()]
  let last: Entry | undefined
  // The column of a key or a dash whose text goes on below, that of the text, whether a comment ended the value, and the quote that is open.
  // Whether a blank row stands before that text, too.
  let [block, first, isOver, open, isLow] = [-1, 0, false, '', false]
  for (const raw of text.split('\n')) {
    const line = cut(raw)
    if (open) {
      if (line && !line.startsWith(' ')) return null
      last!.below.push(line)
      if (ends(open, line)) open = ''
      continue
    }
    if (!line && raw && last && ((block >= 0 && !(first && last.below.length)) || raw.includes('\t'))) return null // blanks before a text say how far in it stands
    if (!line) {
      isLow ||= block >= 0 && !!last && !last.below.length && /^[|>]/.test(last.value)
      continue
    }
    if (last && /^[[{]/.test(last.value) && /^(?: |[\]}][\]} ]*(?:$| #))/.test(line)) {
      last.below.push(line)
      continue
    }
    if (last && block >= 0 && indent(line) > block) {
      first ||= indent(line)
      if (isOver || indent(line) < first) return null
      last.below.push(...(isLow ? [''] : []), line)
      isLow = false
      continue
    }
    if (/^[ \t]*#/.test(line)) {
      isOver = block >= 0 || !!last?.value
      continue
    }
    isLow = false
    const opener = BLOCK.exec(line)
    block = opener ? line.search(/[^ -]/) : -1
    first = block ? 0 : Number(/\d/.exec(opener![0].slice(0, 4))?.[0] ?? 0)
    const key = KEY.exec(line)
    if (!key) {
      if (!last || isOver || /^[|>]/.test(last.value) || !/^(?: |-(?: |$))/.test(line)) return null
      last.below.push(line)
      continue
    }
    isOver = false
    const [name, written] = [key[1] ?? key[2] ?? key[3]!, key[5] ?? '']
    if (found.has(name) && (isInner || found.get(name)!.below.length)) return null
    const anchor = ANCHOR.exec(written)
    const value = uncommented(written.slice(anchor?.[0].length ?? 0))
    last = anchors.get(value.slice(1)) && value.startsWith('*') ? { ...anchors.get(value.slice(1))!, isCut: true }
      : { value, isCut: value !== written, isMarked: key[1] !== undefined && !key[4] && !/\d/.test(name) && /[{}[\]*&#!|>%@`]|: /.test(raw.slice(raw.indexOf(':') + 2)), below: [] }
    if (anchor) anchors.set(anchor[1]!, last)
    found.set(name, last)
    all.push(last)
    if (/^["']/.test(value) && !ends(value[0]!, value.slice(1))) open = value[0]!
  }
  if (open || !all.every(sound) || all.some(({ value, isCut, below }) => (isCut || isInner) && /^[^|>"'[{]/.test(value) && below.length)) return null
  const again = all.filter(({ value, below }) => needsQuotes(value) && !(below.length && /^[[{]/.test(value)))
  if (again.length && all.some(({ value, below }) => /^[|>]/.test(value) || (value && below.length))) return null
  if (again.some(({ isMarked }) => isInner || !isMarked)) return null
  if (again.length) for (const entry of all) if (entry.isCut || /^[[{]/.test(entry.value)) entry.value = isText(entry) ? `${UNSURE}text` : UNSURE
  return found
}

/** Whether a line holds the end of a text in quotes. */
const ends = (quote: string, line: string): boolean => (quote === '"' ? /^(?:[^"\\]|\\.)*"/ : /^(?:[^']|'')*'(?!')/).test(line)

/** Whether YAML takes the value and the lines under it as they stand, or once the value is quoted. */
function sound({ value, below }: Pick<Entry, 'value' | 'below'>): boolean {
  if (BREAKS.test(value)) return false
  if (/^["']/.test(value)) return WRITTEN.test([value, ...below].join('\n'))
  if (/^[[{]/.test(value)) return !below.length || isFlow([value, ...below].join('\n'))
  if (/^[|>]/.test(value)) return /^.(?:[+-]?[1-9]?|[1-9][+-])$/.test(value)
  if (value) return !below.some((line, n) => NESTED.test(line) || !line.startsWith(' ') || (/[ \t]#/.test(line) && n < below.length - 1))
  const [first] = below
  return !first || !/^\s*-/.test(first) || below.every(line => (/^\s*-(?:\s|$)/.test(line) ? indent(line) >= indent(first) : indent(line) > indent(first)))
}

const indent = (line: string): number => line.search(/[^ ]/)
/** Whether YAML may break at a value unless it is in quotes, as at text after a closed bracket. */
const needsQuotes = (value: string): boolean => /^[*@`%]/.test(value) || (/^[[{]/.test(value) ? !isFlow(value) : !/^["']/.test(value) && NESTED.test(value))
// Text in quotes, in double ones with the escapes for which YAML doesn't take the whole file for broken.
const STRING = /"(?:[^"\\]|\\(?:[0abt\tnvfre "/\\N_LP\n]|x[\da-fA-F]{2}|u(?![dD][89a-fA-F])[\da-fA-F]{4}|u[dD][89abAB][\da-fA-F]{2}\\u[dD][c-fC-F][\da-fA-F]{2}))*"|'(?:[^']|'')*'/
const WRITTEN = new RegExp(`^(?:${STRING.source})(?:[ \\t]+#.*)?$`)
const QUOTED = /"(?:[^"\\]|\\[^])*(?:"|\\?$)|'(?:[^']|'')*'/g // whatever its escapes, and to the end where nothing closes it
// What can stand in a list or a map in brackets, and one that holds no other. Each text in quotes is `""` there.
const ITEM = String.raw`(?:"" *|(?:[\w$/.~(]|-(?=[\w-]))(?:[^\0,:#[\]{}"']|:(?=[\w*/]))*)`
const PAIR = String.raw`(?:"" *:|[\w-]+ *:(?= )) *${ITEM}`
const FLOW = new RegExp(String.raw`\[ *(?:${ITEM}(?:, *${ITEM})*(?:, *)?)?\]|\{ *(?:${PAIR}(?:, *${PAIR})*(?:, *)?)?\}`, 'g')
const DEEP = 12 // maps inside maps that are read, in brackets or by their blanks: a hook with headers in an agent's file has 5
/** Whether YAML surely takes a list or a map in brackets, over any number of lines. It is read from the inside out. A comment, `\0` here, can stand
 *  beside a comma or a bracket, and breaks a word off that goes on after it. */
function isFlow(text: string): boolean {
  let now = text.replace(QUOTED, own => (WRITTEN.test(own) && !/\n[^ \n]/.test(own) ? '""' : '?'))
    .replace(/(^|[ \t\n])#.*/g, '$1\0').replace(/[ \t\n]+/g, ' ').replace(/(?:\0 ?)+/g, '\0').replace(/([,[{] ?)\0|\0(?=[,\]}]|$)/g, '$1').replace(/ $/, '')
  for (let n = 0; n < DEEP && now !== '""'; n++) now = now.replace(FLOW, '""')
  return now === '""'
}

/** The value without a YAML comment: a # at the start or after a blank, outside quotes. Text whose quote or bracket closes further down keeps its own. */
function uncommented(text: string): string {
  if (/^["'[{]/.test(text)) {
    const token = TOKEN.exec(text)?.[0]
    return token && /^[ \t]+#/.test(text.slice(token.length)) ? token : text
  }
  return cut(text.replace(/(?:^|[ \t])#[^]*/, ''))
}
const TOKEN = new RegExp(`^(?:${STRING.source}|${/\[(?:[^[\]{}"']|"[^"\\]*"|'[^']*')*\]|\{[^[\]{}"']*\}/.source})`)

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

/** A key's one word, on its line or alone on the next: null where it has none, undefined where this reader can't tell. Claude Code trims a
 *  model alone, so any other word that begins with a blank row is none that it knows (measured). */
function word(entry: Entry | undefined, isModel = false): string | null | undefined {
  if (!entry) return null
  if (isModel && entry.below[0] === '') return word({ ...entry, below: entry.below.slice(1) })
  if (entry.below.length) return entry.below.length === 1 && /^(?:[|>]-)?$/.test(entry.value) ? word({ ...entry, value: entry.below[0]!.trim(), below: [] }) ?? undefined : undefined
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
    agent: word(keys.get('agent')), model: word(keys.get('model'), true), effort: word(keys.get('effort')) }
}

// What can keep a key or its value from standing in the text in its own letters: a comment before the colon, and an alias of an anchor.
const [COLON, ANCHORED, ALIASED] = [/\n[ \t]*:/, /(?:^|[\s,[{:])&[\w-]/, /\*[\w-]+ *:/]
/** The first word of each value that `key` can have in lines this reader can't take, and whether another word follows: null where one may be hidden. */
function wordsAfter(head: string, key: 'name' | 'model'): { word: string; isMore: boolean }[] | null {
  const hasAnchor = ANCHORED.test(head)
  if ((COLON.test(head) && head.includes('#')) || (hasAnchor && ALIASED.test(head))) return null
  const search = new RegExp(String.raw`(?<![\w-])${key}["']?\s*:(?=\s*(?:[&!|>][^\s:,{}"']*\s+)*["']?\s*([^\s:,{}"']*)([ \t]+[A-Za-z])?)`, 'g')
  const all = [head, spelled(head)].flatMap(text => [...text.matchAll(search)].map(([, word, more]) => ({ word: word!, isMore: !!more })))
  return hasAnchor && all.some(({ word }) => word.startsWith('*')) ? null : all
}
/** The text with the letters that an escape stands for. */
const spelled = (head: string): string => head.replace(/\\(?:\\|x([\da-fA-F]{2})|u([\da-fA-F]{4})|U0{3}([\da-fA-F]{5})|\n[ \t]*)/g, (own, ...codes: (string | undefined)[]) => {
  const code = codes.slice(0, 3).find(Boolean)
  return code ? String.fromCodePoint(parseInt(code, 16)) : own === '\\\\' ? own : ''
})
/** The models such a file can name, null where nothing tells. No model's name has two words. */
function modelsIn(head: string): string[] | null {
  const all = wordsAfter(head, 'model')?.filter(({ word, isMore }) => word && !isMore && word.toLowerCase() !== 'inherit')
  return all ? [...new Set(all.map(({ word }) => word))] : null
}
/** Whether its agent may be `name`. */
const mayName = (head: string, name: string): boolean =>
  wordsAfter(head, 'name')?.some(({ word }) => loose(name).startsWith(loose(word))) ?? loose(spelled(head)).includes(loose(name))

/** What one agent file says, its description where that is one line. A value this reader can't be sure of is marked, never guessed. For a file
 *  whose name it can't tell, `may` says which it could be. `isSound`: YAML surely takes all of it.
 *  `isSure`: Claude Code surely loads it. `isSkipped`: it doesn't, for want of a description, but for a plugin's (measured). `length`: how much of the text was
 *  gone through. */
export type AgentFile = { length: number; stem: string; name: string | null | undefined; may?: (name: string) => boolean; description: string | null; isSound: boolean; isSure: boolean; isSkipped: boolean; definition: Definition }
export function agentIn(path: string, text: string): AgentFile {
  const head = headIn(text)
  const keys = head ? entries(head) : new Map<string, Entry>()
  const [name, model, effort] = [keys ? ownName(keys.get('name')) : undefined, keys ? word(keys.get('model'), true) : undefined, keys ? word(keys.get('effort')) : undefined]
  const inherits = model?.toLowerCase() === 'inherit'
  const among = model === undefined && modelsIn(head!)
  const isDescribed = keys ? isText(keys.get('description')) : undefined
  return {
    length: head === undefined ? text.length : head?.length ?? 0, stem: path.split(/[\\/]/).at(-1)!.replace(/\.md$/i, ''), name, ...(name === undefined ? { may: other => mayName(head!, other) } : {}),
    description: textOf(keys?.get('description')), isSound: isWhole(keys), isSure: !!keys && isDescribed === true && isLoaded(keys), isSkipped: isDescribed === false,
    definition: {
      model: inherits ? null : model ?? null, inherits, effort: effort ?? null, ...(model === undefined ? { modelUnread: true } : {}), ...(among ? { among } : {}), ...(effort === undefined ? { effortUnread: true } : {}),
    },
  }
}

/** Whether a key holds text, as an agent's description must; undefined where this reader can't tell. */
function isText(entry: Entry | undefined): boolean | undefined {
  if (!entry) return false
  const { value, below } = entry
  if (!value && below.length) {
    // A list, a map and a value that is no text are none on the lines below either (measured).
    const first = uncommented(below[0]!.trim())
    const isQuoted = /^["']/.test(first)
    if (/^(?:[-?](?:\s|$)|[[{])/.test(first) || (isQuoted ? KEY : NESTED).test(first)) return false
    if (below.length === 1) return BREAKS.test(first) || (isQuoted && !WRITTEN.test(first)) ? undefined : isText({ ...entry, value: first, below: [] })
    if (below.some(line => /^\s*-(?:\s|$)/.test(line) || NESTED.test(line))) return undefined
  }
  if (value === UNSURE) return undefined
  if (/^[[{]/.test(value)) return false
  if (!value || /^[|>]/.test(value) || below.length) return below.length > 0 || (value.includes('+') ? undefined : false) // which keeps blank lines
  if (/^["']/.test(value)) return value.length > 2
  if (NO_VALUE.test(value) || /^(?:true|True|TRUE|false|False|FALSE)$/.test(value) || NUMBER.test(value)) return false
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
const isTaken = (entry: Pick<Entry, 'value' | 'below'>): boolean => sound(entry) && (!/^[[{]/.test(entry.value) || isFlow([entry.value, ...entry.below].join('\n')))
/** Whether YAML surely takes a map, all the way in. One with more maps inside it counts as unsure, since each is read again for all around it. */
const isWhole = (keys: Map<string, Entry> | null, depth = 0): boolean => !!keys && depth < DEEP && [...keys.values()].every(entry => (entry.value ? entry.value.startsWith(UNSURE) || isTaken(entry) : !entry.below.length || areWhole(entry.below, depth + 1)))
/** The same of the lines under a key. */
function areWhole(below: readonly string[], depth: number): boolean {
  const isAlone = (item: readonly string[]): boolean => item.length === 1 && !KEY.test(item[0]!.trim())
  const isOne = (value: string, more: string[] = []): boolean => isTaken({ value, below: more }) && !needsQuotes(value)
  const isTextBelow = ([line = '', ...more]: readonly string[]): boolean => {
    const [first, value] = [line.trim(), uncommented(line.trim())]
    return !KEY.test(first) && !/^[|>]/.test(first) && (!more.length || value === first) && isOne(value, more)
  }
  return itemsOf(below)?.every(item => (isAlone(item) ? isOne(uncommented(item[0]!.trim())) : isWhole(inner(item), depth))) ?? (isTextBelow(below) || isWhole(inner(below), depth))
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
  if (!hooks?.below.length || hooks.value) return !hooks || (!hooks.below.length && (NO_VALUE.test(hooks.value) || /^\{ *\}$/.test(hooks.value)))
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
  return head === undefined || mayName(head!, name) ? undefined : false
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

/** Whether the file may be that of `leaf`, an agent's name without its plugin's. */
export const isOf = (file: AgentFile, leaf: string, isPlugin = false): boolean => (isPlugin ? file.name === leaf || file.stem === leaf : !file.isSkipped && (file.name === leaf || !!file.may?.(leaf)))

/** The definition Claude Code runs for `agent`: of the files its source may hold, the one with the offer's name and description, from the
 *  first of `folders` that has one. An agent that comes from no file, or that one folder's files can't tell apart, gives the stand-in,
 *  whose model the router takes as unknown, with the models that these files can name. */
export function definitionAmong(agent: string, offer: Offer, folders: readonly (readonly AgentFile[])[]): Definition {
  const source = SOURCES[offer.source] ?? 'user'
  const leaf = agent.split(':').at(-1)!
  if (source === 'builtin') return { source, name: agent, model: null, effort: null }
  const named = folders.map(files => files.filter(file => isOf(file, leaf, source === 'plugin')))
  const plain = (text: string): string => text.replaceAll('\\n', '\n').trim() // Claude Code reads \n in a description as a line break
  const offered = offer.description === null ? null : plain(offer.description)
  // Past files that Claude Code may skip, the next folder's count too.
  const last = (files: readonly AgentFile[]): boolean => files.some(({ isSure }) => isSure || source === 'plugin')
  const nearest = (fits: (description: string | null) => boolean): AgentFile[] | undefined => {
    const own = named.map(files => files.filter(file => fits(file.description))).filter(files => files.length)
    const end = own.findIndex(last)
    return own.length ? own.slice(0, end < 0 ? undefined : end + 1).flat() : undefined
  }
  // A description this reader can't take whole says nothing; another one is a file Claude Code hasn't loaded as it is now.
  const near = nearest(own => offered === null || (own !== null && plain(own) === offered)) ?? nearest(own => own === null) ?? []
  const isKnown = near.every(file => file.name !== undefined || source === 'plugin')
  const fits = (isKnown ? near : named.flat().filter(file => near.includes(file) || file.description === null || offered === null))
    // Claude Code runs a plugin's agent on no model of its file where YAML breaks at anything in that (measured).
    .map(({ definition, isSound }): Definition => (!isSound && source === 'plugin' ? { model: null, effort: null, modelUnread: true, effortUnread: true } : definition))
  const [first, ...others] = fits
  const alike = others.every(other => ['model', 'inherits', 'effort', 'among', 'modelUnread', 'effortUnread'].every(key =>
    String(other[key as keyof Definition]) === String(first![key as keyof Definition])))
  if (first && alike && isKnown) return { ...first, source, name: leaf }
  const models = fits.flatMap(({ model, modelUnread, among }) => modelUnread ? among ?? [] : model ?? [])
  return { ...unseen(agent, source), ...(first && !fits.some(({ modelUnread, among }) => modelUnread && !among) ? { among: models } : {}) }
}

/** The same from the text of files that lie in one folder. */
export const definitionOf = (agent: string, offer: Offer, files: readonly { path: string; text: string }[]): Definition =>
  definitionAmong(agent, offer, [files.map(({ path, text }) => agentIn(path, text))])
