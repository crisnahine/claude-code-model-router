// The models a person's prompt asks for, and the word for more thinking. Who wrote the prompt is the engine's to say (`prompt.submit`'s origin).
import { escaped } from './ids'
import type { Registry } from './registry'

// Tags around pasted text, editor text or Claude Code's own; one with no ">" runs to the next "<".
const FOREIGN = '(?:task-notification|command-[\\w-]+|bash-[\\w-]+|local-command-[\\w-]+|system-reminder|agent-message|pasted_content|ide_selection|ide_opened_file|terminal(?=\\s+name=)|terminal(?<=/\\s*terminal))(?![\\w-])'
const FOREIGN_TAG = new RegExp(`<(/\\s*)?${FOREIGN}[^<>]*>?`, 'g')

/** The person's own text: what stands before the first foreign tag, and what stands after the last when it closes a block. */
function own(text: string): string[] {
  const tags = [...text.matchAll(FOREIGN_TAG)]
  const [first, last] = [tags[0], tags.at(-1)]
  if (!first || !last) return [text]
  return [text.slice(0, first.index), ...(last[1] === undefined ? [] : [text.slice(last.index + last[0].length)])]
}

// A prompt is read clause by clause, and only a clause that opens as a plain ask counts. In doubt none does: a missed ask leaves the
// person's rule standing, and a refusal taken for an ask would overrule it.
const NO_WORDS = /```[^]*?(?:```|(?![^]))|^[ \t]*(?:[-*•]|\d{1,2}[.)])[ \t]+/gm // code, and the marks of a list
const SENTENCE = /(?<=[.!?])\s+|(?<!:)\n\s*\n/
const JOINT = /((?:[,;()\n—–]|:(?=\s))[,;:()\s—–]*|\s-{1,3}\s|\b(?:and|or|but|so|then)\b)/

const NOT = '(?:not|never|cannot|\\w+n[\'’]t|(?:do|does|did|ca|wo|should)nt)'
const NO = `(?:${NOT}|no|none|nothing|nobody|without|instead of|rather than)`
const REFUSAL = new RegExp(`\\b${NO}\\b`)
/** Words that leave what follows them refused or in another's mouth: "do not, under any circumstances, use opus". */
const HANGING = new RegExp(`$(?<=\\b${NOT}(?:\\s+(?:ever|(?:under|for) any \\w+))*)|(?<!\\bi )\\b(?:says?|said|told)\\b`)
/** "Use opus, no wait", "I'd like opus but it's too expensive". */
const TAKEN_BACK = new RegExp(`^(?:(?:but|and) (?:it|i|my)\\b|(?:\\S+\\s+){0,3}(?:no|wait|${NOT})\\W*$)`)

/** A word of an ask that turns nothing down, asks nothing and tells of nothing that was. */
const WORD = `(?!(?:${NO}|stop|i|we|you|they|which|why|how|whether|what|when|if|before|later|been|can|running|works?|costs?|sucks|fails|fewer|less|zero|that\\s+(?!(?:on|with)\\b))\\b)\\S+`
const WORDS = `(?:${WORD}\\s+){0,8}?`
/** A word of the work in "opus for the review", with no verdict on it. */
const PART = `(?!(?:is|was|be|\\w+ed)\\b)${WORD}(?!\\S)`
const THE = '(?:the|this|these|all|every|my|our)'
const WANT = '(?:i (?:want|need|would like)|i[\'’]?d (?:like|prefer))'
/** What may stand before an ask, also what says when or for what: "if this fails use opus". */
const OPENERS = new RegExp(`^(?:(?:please|pls|ok|yes|now|just|also|always|only|first|claude|this time(?! with)|from now on|let['’]?s|(?:can|could) (?:you|u)|(?:you|we) should|${WANT} (?:you to|you|to)|i['’]?d rather|instead of \\S+|/[\\w:-]+`
  + `|(?:for(?:\\s+${WORD}){1,6}?|(?:if|when|once|after)(?:\\s+\\S+){0,5}?\\s+(?:fails?|pass|works?|done|green|it|that|this)(?: again)?)(?=\\s+(?:use|run|have|switch)\\b))\\s+)+`)
const VERB = '(?:do(?! nothing)|redo|review|check|verify|audit|test|fix|debug|write|rewrite|plan|design|implement|build|refactor|search|look|list|investigate|explain|handle|continue|take|make)'
/** What is named like an agent: "the code-reviewer", "two haiku agents", "Explore". A "write-up on opus" is none. */
const AGENT = `(?:(?:the|an?|my|our|your|both|another|two|three|several|some|multiple|\\d+)\\s+)*(?:${WORD}\\s+)?["'\`@]?(?:(?:sub)?agent|explore|plan|scout|architect|[\\w-]+:[\\w:-]+`
  + `|\\w*(?:review|implement|verifi|research|test|plann|debugg|explor)er|[\\w-]+-(?:\\w*(?:er|or|expert)|architect|scientist|specialist|pro|dev|purpose))s?["'\`]?(?:\\s+(?:sub)?agents?)?`
/** The ways to ask, up to the model. "Fix the bug with opus" may tell which bug, so it asks for nothing. */
const ASKS = [
  `(?:use|try|pick|choose|run|spawn|start|launch|kick off|spin up|fan out|(?:go|stick|this time) with|but (?:on|with)|make it|put|get|ask|${WANT})`,
  `(?!(?:write|build|make) an?\\b)${VERB}\\s+${WORDS}(?<!\\b(?:runs|\\w+ed|written|(?:the|an) (?:bug|issue|problem|error)s?)\\s+)(?:with|using)`,
  `(?:use|launch|start|spawn|kick off|spin up|(?:review|audit|plan)\\s+${WORDS}(?:with|using))\\s+${AGENT}\\s+(?:on|with)`,
  `(?:run(?! into)|rerun|do(?!.{0,80} run )|redo|try|(?:put|keep|have|let|make|be sure|${WANT})(?!\\s+(?:an?|me)\\b))\\s+${WORDS}(?:on|with|by|uses?)`,
  `(?:switch|move|change|hand|give|send|delegate|leave|assign|set|upgrade|bump|escalate|offload|pass|default|limit|restrict|dispatch|stick|go)(?!.{0,80}(?:[._][a-z]|\\b(?:me|access)\\b))\\s+${WORDS}to`,
  `${WORDS}(?:should|must|ha(?:s|ve) to|needs? to)(?:\\s+(?:be|run|use|on|by|\\w+ed(?: to)?|written|done))+`,
].join('|')
/** What may follow the model of an ask. "Use opus codec" and "use opus less" ask for none. */
const AFTER = '(?=\\W*$|\\s+(?:please|pls|thanks|now|here|today|again|instead|over|before|(?:when|if)(?! i\\b)|unless|until|because|since|(?:with|at) \\w+ effort|on|it[\'’]?s|not|this|in (?:this|parallel)|from now|as (?:the|an?)(?! (?:last|example)\\b)|(?:only )?for(?! (?:nothing|as)\\b)|to(?! (?:be|stop)\\b))\\b)'

/** The models the person's own words ask for, such as "use opus" and "run the search on haiku". Only trusted names count, since one that a
 *  project adds could be any word. */
export function modelsIn(reg: Registry, prompt: string): string[] {
  const names = reg.names.filter(n => reg.trusted(n)).map(escaped).join('|')
  const named = new RegExp(names)
  // An article goes with "an opus agent" and "the opus model"; "the opus agents" are at work already.
  const one = `(?:(?:only|model|latest)[\\s=]+|the\\s+(?!\\S+\\s+(?:sub)?agent)){0,3}(?:(?:an?|one|two|three|another|several|multiple|some|up to|\\d+)\\s+(?:[\\w-]+\\s+){0,2}(?=\\S+(?: [\\d.]+)?\\s+(?:sub)?agent))?`
    + `["'\`*]*(?:claude[ -])?(${names})(?:[ -]\\d+(?:[.-]\\d+)*)?["'\`*]*(?!["'\`*])(?:\\s+(?:(?:sub)?agents?|model)\\b)?`
  const ask = new RegExp(`^(?:but )?(?:(?:${ASKS})\\s+${one}${AFTER}|(?:have|let)\\s+${one}\\s+(?:${VERB}|read|go|decide|double|find|explore|research|summari[sz]e|analy[sz]e|run(?! (?:on|into)\\b))\\b)`)
  /** Without such words: "opus for the review", "opus should review this", "with opus please". */
  const bare = new RegExp(`^${one}\\s+(?:for|(?:should|must)\\s+${VERB})\\s+${THE}(?:\\s+${PART}){0,2}\\W*$|^(?:(?:on|with)\\s+)?${one}\\s+(?:please|pls|instead)\\W*$`)
  /** What an ask's sentence goes on with: "opus for review", "the tests on sonnet". */
  const more = new RegExp(`^(?:but )?(?:(?:${THE}\\s+${PART}\\s+)?(?:on|with|to)\\s+)?${one}(?:\\s+(?:for|to|as|on)\\s+(?:(?:${PART}\\s+)?(?:${THE}|of)\\s+)?${PART}(?:\\s+${PART})?)?\\W*$`)
  const found: string[] = []
  let last: string | undefined // the model that the clause before asked for
  for (const sentence of own(prompt.toLowerCase()).flatMap(text => text.replace(NO_WORDS, '').split(SENTENCE))) {
    if (!last && !named.test(sentence)) continue
    const parts = sentence.split(JOINT)
    const lastOr = parts.lastIndexOf('or')
    let isShut = sentence.endsWith('?') && (lastOr > 0 || !/\b(?:can|could) (?:you|u)\b/.test(sentence))
    let [isRefused, joint] = [false, '']
    for (let i = 0; i < parts.length; i += 2) {
      const [clause, next] = [parts[i]!.trim(), parts[i + 1] ?? '']
      if (!clause) { joint += next; continue }
      if (last && TAKEN_BACK.test(`${joint} ${clause}`.replace(/^\W+/, ''))) found.pop()
      const isListed = /and|or/.test(joint) // a "don't" reaches over these: "don't commit, push or run it on opus"
      const isOpen = named.test(clause) && !isShut && !(isRefused && (isListed || i < lastOr))
      const said = isOpen ? `${joint.includes('but') ? 'but ' : ''}${clause.replace(OPENERS, '')}` : ''
      last = (ask.exec(said) ?? (last ? more.exec(said) : null) ?? (isRefused || isListed || next === 'and' ? null : bare.exec(said)))?.slice(1).find(name => name)
      if (last) found.push(last)
      const isRefusal = REFUSAL.test(clause)
      isShut ||= (/^\W/.test(next) && HANGING.test(clause)) || (next[0] === ':' && (isRefusal || !next.includes('\n')))
      isRefused ||= isRefusal
      joint = next
    }
  }
  return [...new Set(found)]
}

/** Whether a prompt has the word that asks Claude Code for more thinking. */
export const hasUltrathink = (prompt: string): boolean => /\bultrathink\b/i.test(prompt)
