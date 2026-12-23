// The model a person's prompt names. Who wrote the prompt is the engine's to say (`prompt.submit`'s origin).
import type { Registry } from './registry'

// Tags around pasted text, editor text or Claude Code's own, in code or not; one with no ">" runs to the next "<".
const FOREIGN = '(?:task-notification|command-[\\w-]+|bash-[\\w-]+|local-command-[\\w-]+|system-reminder|pasted_content|ide_selection|ide_opened_file)(?![\\w-])'
const FOREIGN_TAG = new RegExp(`<(/\\s*)?${FOREIGN}[^<>]*>?`, 'gi')
// Editor text, from its opening tag to its closing one, or to the prompt's end when it never closes.
const IDE_BLOCK = /<ide_(?:selection|opened_file)(?![\w-])[^<>]*>?[^]*?(?:<\/ide_(?:selection|opened_file)\s*>|$)/gi
// Code, quotes, slash commands and paths, none of them the person's own words; each runs to its own end or the prompt's.
const NOT_OWN = [
  /(?=[`~])(`{3,}|~{3,})[^]*?(?:\1|$)/g, /`[^`]*(?:`|$)/g, /^(?: {4}|\t)[^\n]*/gm, /^[ \t]*>[^\n]*/gm, /^[ \t]*\/[^\n]*/gm,
  /["\u201c][^"\u201d]*(?:["\u201d]|$)/g, /['\u2018](?<![\p{L}\p{N}_].)[^\n]*?(?:['\u2019](?![\p{L}\p{N}_])|$)/gmu, /(?<!\S)\S*[/\\](?:\S*[^\s.!?])?/g,
]
// A sentence ends at a question mark, at a full stop or exclamation mark before a space, or at a blank line.
const END = /(?=[?.!\n])(?:\?+|(?<![.!])[.!]+(?=\s|$)|\n(?:[ \t\r]*\n)+)/g
const GAP = '[ \\t\\r\\n\\x00]' // inside a sentence a line break is a space; NUL stands for removed text
const FOLLOW = 'for|to|on|here|now|please|and|then|instead|at|with' // words that may come after the model's name
const NEGATED = /(?:\bnot|n't|\bnever|\bwithout|\binstead of|\bavoid|\bno)\s+(?:\w+\s+){0,3}$/

/** Only trusted names: one a project adds could be any word, and the note would put it on calls. */
const names = (reg: Registry): string =>
  reg.names.filter(n => n && reg.trusted(n)).map(n => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')

/** The person's own text: what stands before the first foreign tag, and what stands after the last when it closes a block. */
function own(text: string): string[] {
  const tags = [...text.matchAll(FOREIGN_TAG)]
  const [first, last] = [tags[0], tags.at(-1)]
  if (!first || !last) return [text]
  const before = text.slice(0, first.index).replace(/`+[ \t]*$/, '')
  return last[1] === undefined ? [before] : [before, text.slice(last.index + last[0].length).replace(/^[ \t]*`+/, '')]
}

/** The strongest model the person's own words ask for, which lifts the session bound: a sentence that starts with "use" and the
 *  model's name, after at most one "please", and that is no question. */
export function askedModel(reg: Registry, prompt: string): string | null {
  const known = names(reg)
  if (!known) return null
  // A version (4.7, 4-7, 5) may follow the name.
  const asks = new RegExp(`^${GAP}*(?:please(?:${GAP}*,)?${GAP}+)?use${GAP}+(?:the${GAP}+)?(${known})(?:[ -][0-9]+(?:[.-][0-9]+)?)?`
    + `(?:${GAP}+(?:model|agent|agents|subagent|subagents))?(?=,|${GAP}*$|${GAP}+(?:${FOLLOW})(?=,|${GAP}|$))`)
  const found: string[] = []
  for (const part of own(prompt.replaceAll('\x00', ' '))) {
    const text = NOT_OWN.reduce((left, pattern) => left.replace(pattern, '\x00'), part.toLowerCase())
    let start = 0
    for (const end of [...text.matchAll(END), null]) {
      const asked = end?.[0].startsWith('?') ? null : asks.exec(text.slice(start, end?.index))
      if (asked) found.push(asked[1]!)
      if (end) start = end.index + end[0].length
    }
  }
  return reg.strongest(found)
}

/** A model the prompt may be asking for: the one its own words ask for, else one that ordinary words name, which only prompts
 *  Claude to decide. */
export function namedModel(reg: Registry, prompt: string): string | null {
  const asked = askedModel(reg, prompt)
  if (asked || !names(reg)) return asked
  const text = prompt.replace(IDE_BLOCK, ' ').toLowerCase()
  const naming = new RegExp(`\\b(?:use|using|with|on|via|to)\\s+(?:the\\s+)?(?:claude\\s+)?(${names(reg)})\\b(?!\\s*(?:agent|subagent)s?\\b)`, 'g')
  return [...text.matchAll(naming)].find(found => !NEGATED.test(text.slice(Math.max(0, found.index - 40), found.index)))?.[1] ?? null
}
