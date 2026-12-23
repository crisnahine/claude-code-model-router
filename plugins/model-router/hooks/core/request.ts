// The models a person's prompt names. Who wrote the prompt is the engine's to say (`prompt.submit`'s origin).
import { escaped } from './ids'
import type { Registry } from './registry'

// Tags around pasted text, editor text or Claude Code's own; one with no ">" runs to the next "<".
const FOREIGN = '(?:task-notification|command-[\\w-]+|bash-[\\w-]+|local-command-[\\w-]+|system-reminder|pasted_content|ide_selection|ide_opened_file)(?![\\w-])'
const FOREIGN_TAG = new RegExp(`<(/\\s*)?${FOREIGN}[^<>]*>?`, 'gi')
/** Where the clause that holds a name begins: "That didn't work, use opus" asks for Opus. */
const CLAUSE = /(?:[^,;:.!?\n]|\n(?!\s*\n))*$/
/** A joined instruction starts anew: "don't use haiku and run it on opus", but not "never run reviews and tests on haiku" or "don't go and use opus". */
const JOINED = /^[^]*\b(?:but|so|then|(?<!\b(?:go(?: ahead)?|try|give up|(?:be|get) \w+)\s+)and(?=\s+(?:please\s+|just\s+)?(?:use|run|do|redo|give|hand|let|have|put|set|try|switch|move|send|leave|start|spawn|launch|pick|choose|make)\b))\b/
/** What turns a model down, unless it proposes one, as "why not use opus" does. */
const TURNED_DOWN = /\b(?:not|never|cannot|no|none|nothing|nobody|without|stop|quit|refus\w*|avoid\w*|prevent\w*|keep\b[^]*\bfrom|instead of|rather than)\b|\b(?:do|does|did|is|are|was|were|has|have|ca|wo|should|would|could|must)n['’]?t\b/
const PROPOSED = /\b(?:why (?:not|don['’]?t)|(?:should|could|can)n?['’]?t (?:we|you|i|it))\b/
/** A clause that opens so asks about a model, and doesn't ask for one. */
const QUESTION = /^\s*(?:(?:and|so|but|ok|hey)\s+)?(?:why(?! not| don)|did|does|do (?:you|we|they|i)|is(?! it (?:ok|fine|possible|worth))|are|was|were|has|have you|had|which|who|where|when (?:do|did|does|is|was)|what(?! about| if|ever)|how(?! about))\b/
/** What tells of a run that was, or of one that others make, right before the word that names a model. */
const TOLD = /\b(?:(?:ran|was|were|went|been|used|did|started|spawned|launched|switched|moved|upgraded|changed)(?:\s+(?:it|them|this|that|over|up|\w+ing|\w+ed))?|(?:[ai]m|[wa]re|['’](?:m|re)|session|session is|session runs)(?:\s+(?:currently|already|still|now))?)\s+$/
const WANTED = /\b(?:be|get|getting|have|want|need)\s+(?:[\w'’-]+\s+){0,3}$/
/** What has to stand before a word, or may not, for the model after it to be one that work is put on. */
const ONLY_AFTER = new Map([
  ['to', /\b(?:switch|change|move|hand|give|send|delegate|route|go|upgrade|escalate|set|leave|assign|stick|bump|offload|pass|default|limit|restrict|dispatch|revert|raise|lower|drop|be \w+ed)\b/],
  ['have', /(?:^|\b(?:and|then|please|just|now|or|to|you|we could|we should|let['’]s|rather|['’]d))\s*$/], ['be', /\b(?:should|must|has to|have to|needs? to)\s+$/],
])
const NOT_AFTER = new Map([
  ['on', /\b(?:happen|fail|crash|break|broke|chok|time[sd]? out)\w*\s+$/],
  ['with', /\b(?:compar\w*\s+(?:[\w'’-]+\s+){0,5}|(?:happen|fail|crash|break|broke|work[se]|do|does|done|happy|unhappy|fed up|problem|trouble|issue|wrong|better|cheaper)\w*\s+)$/],
])

/** The person's own text: what stands before the first foreign tag, and what stands after the last when it closes a block. */
function own(text: string): string[] {
  const tags = [...text.matchAll(FOREIGN_TAG)]
  const [first, last] = [tags[0], tags.at(-1)]
  if (!first || !last) return [text]
  return [text.slice(0, first.index), ...(last[1] === undefined ? [] : [text.slice(last.index + last[0].length)])]
}

/** The models the person's own words ask for, such as "use opus" and "run the search on haiku". Only trusted names count, since one that a
 *  project adds could be any word. */
export function modelsIn(reg: Registry, prompt: string): string[] {
  const names = reg.names.filter(n => reg.trusted(n)).map(escaped).join('|')
  // A version may follow the name, and a name that goes on, such as an agent's, is another.
  const one = `["'\`]?(?:claude[ -])?(${names})(?![\\w/]|-[a-z]|\\.[a-z])`
  const cue = 'use|using|with|w/|on|via|by|to|have|let|get|ask|want|need|like|try|pick|prefer|choose|put|be|model\\s*[:=]'
  const naming = new RegExp(`(?<![\\w-])(${cue})\\s*(?<=[\\s/:=])(?:(?:the|only|just|model|latest|newest)\\s+){0,2}${one}(?:\\s+(?:and|or)\\s+(${names})(?![\\w/]|-[a-z]|\\.[a-z]))?`
    + `|(?<![\\w-])(${cue}|from|give|send|start|spawn|launch|run|kick off|spin up|fire up|fan out)\\s+(?:[\\w'’-]+\\s+){0,3}(?:claude[ -])?(${names})(?=(?:[ -]\\d[\\d.]*)?\\s+(?:(?:sub)?agents?|model)\\b)`
    + `|(?:^|[,;:.!?\\n]|\\b(?:and|then|but))\\s{0,8}(?:claude[ -])?(${names})(?=(?:[ -]\\d[\\d.]*)?\\s+(?:(?:for|as)\\s+(?:the|this|that|all|any|every|each|my|our|your)|(?:should|must|has to|needs to)\\s+(?:do|redo|review|handle|write|take|look|check|design|plan|fix|build|make|decide))\\b)`, 'g')
  const other = new RegExp(`\\b(?:(?:instead of|rather than|not|no|without)\\s+(?:using\\s+|on\\s+|with\\s+)?(?:${names})\\b|(?:with no|without)\\s+(?!us)\\w+)`, 'g') // "instead of haiku" turns down that one alone, "with no shortcuts" none
  const asks = (text: string, word: string, at: number): boolean => {
    const before = CLAUSE.exec(text.slice(Math.max(0, at - 160), at))![0]
    const clause = before.slice(JOINED.exec(before + word)?.[0].length ?? 0).replace(other, '') // "and use opus" joins by the word itself
    return (PROPOSED.test(clause) || !TURNED_DOWN.test(clause)) && !QUESTION.test(before) && !(TOLD.test(clause) && !WANTED.test(clause))
      && ONLY_AFTER.get(word)?.test(clause) !== false && !NOT_AFTER.get(word)?.test(clause)
  }
  const found = own(prompt.toLowerCase()).flatMap(text => [...text.matchAll(naming)].flatMap(({ index, 1: word, 2: first, 3: also, 4: verb, 5: agents, 6: subject }) =>
    (asks(text, word ?? verb ?? '', index) ? [first ?? agents ?? subject, also].filter(name => name !== undefined) : [])))
  return [...new Set(found)]
}
