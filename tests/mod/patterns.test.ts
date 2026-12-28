// How long each regular expression of the plugin takes over a text made to be slow for it. A repository, a tool's output and a conversation can hold any text.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

// The ones that the code puts together are heard as it does, and those that stand in it are read out of the files below.
const Native = RegExp
const built = new Map<string, RegExp>()
globalThis.RegExp = new Proxy(Native, { construct(target, args) {
  const made = Reflect.construct(target, args) as RegExp
  built.set(String(made), made)
  return made
} })
const { filesUnder, ROOT } = await import('./load.ts')
const { build } = await import('../../plugins/model-router/hooks/core/config.ts')
const { modelsIn } = await import('../../plugins/model-router/hooks/core/request.ts')
const { defines, leafIn } = await import('../../plugins/model-router/hooks/core/agents.ts')
modelsIn(build(shipped).registry, 'Use opus for the tests.')
for (const read of [leafIn, defines]) read('---\nname: x\nmodel: !y opus\n---\n', 'x', true)
globalThis.RegExp = Native

/** The regular expressions that stand in TypeScript. */
function patternsIn(code: string): string[] {
  const token = /\/\/[^\n]*|\/\*[^]*?\*\/|'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*"|\/(?:[^/\\[\n]|\\.|\[(?:[^\]\\\n]|\\.)*\])+\/[a-z]*|[\w$)\]]+|\s+|[^]/y
  const [found, open]: [string[], string[]] = [[], []]
  let before = ''
  for (let at = 0; at < code.length; at += token.lastIndex - at) {
    token.lastIndex = at
    if (open.at(-1) === '`') { // the text of a template, up to its end or the next value in it
      const [text] = /(?:[^`\\$]|\\[^]|\$(?!\{))*(?:`|\$\{)/y[Symbol.match](code.slice(at))!
      token.lastIndex = at + text.length
      if (text.endsWith('`')) open.pop()
      else open.push('{')
      before = text.endsWith('`') ? ')' : '('
      continue
    }
    const [part] = token.exec(code)!
    if (/^(?:\s|\/[/*])/.test(part)) continue
    if (/^\/./.test(part)) {
      if (/[\w$)\]]$/.test(before) && !/^(?:return|case|of|in)$/.test(before)) token.lastIndex = at + 1 // a division
      else found.push(part)
    }
    if (part === '`' || part === '{') open.push(part)
    if (part === '}') open.pop()
    before = part
  }
  return found
}

type Part = { kind: 'any' | 'row' | 'look'; of: Part[] } | { kind: 'times'; of: [Part]; least: number; most: number } | { kind: 'one'; text: string } | { kind: 'mark' }
/** A pattern as a tree: a choice, a row, what is only looked at, what is repeated, one character and a place such as `^`. */
function treeOf(source: string): Part {
  let at = 0
  const take = (what: RegExp): RegExpExecArray | null => {
    const found = what.exec(source.slice(at))
    at += found?.[0].length ?? 0
    return found
  }
  const any = (): Part => {
    const of = [row()]
    while (take(/^\|/)) of.push(row())
    return { kind: 'any', of }
  }
  const row = (): Part => {
    const of: Part[] = []
    while (at < source.length && !/[|)]/.test(source[at]!)) {
      const one = part()
      const [times, from, comma, to] = take(/^(?:[*+?]|\{(\d+)(,?)(\d*)\})\??/) ?? []
      of.push(times === undefined ? one : { kind: 'times', of: [one], least: Number(from ?? (times[0] === '+' ? 1 : 0)), most: Number(from ? to || (comma ? Infinity : from) : times[0] === '?' ? 1 : Infinity) })
    }
    return { kind: 'row', of }
  }
  const part = (): Part => {
    const group = take(/^\((?:\?(?:<?[=!]|:|<\w+>))?/)
    if (group) {
      const inside = any()
      take(/^\)/)
      return /[=!]$/.test(group[0]) ? { kind: 'look', of: [inside] } : inside
    }
    const [text] = take(/^(?:\[(?:[^\]\\]|\\[^])*\]|\\u[\da-f]{4}|\\x[\da-f]{2}|\\p\{[^}]*\}|\\[^]|[^])/i)!
    return /^(?:[$^]|\\[bB\d])$/.test(text) ? { kind: 'mark' } : { kind: 'one', text }
  }
  return any()
}

/** What can be slow for a pattern: each thing that it takes again and again, repeated behind what has to stand before it, or together with that. */
function slowFor({ source, flags }: RegExp): [head: string, piece: string][] {
  const characters = [...new Set([...'a1 \t\n\r-_.,:;/\\()[]{}<>"\'`#$&|=!?*+@~%^\u2028A', ...source])]
  const known = new Map<string, string[]>()
  const fits = (text: string): string[] => {
    const one = new Native(`^${text}$`, flags.replace(/[gmy]/g, ''))
    return known.get(text) ?? (known.set(text, characters.filter(character => one.test(character))), known.get(text)!)
  }
  const rows = new Map<string, [string, string]>()
  for (const [isWhole, choice] of [[true, 0], [true, -1], [false, 0], [false, -1]] as const) {
    const like = (part: Part, whole = isWhole): string => (part.kind === 'one' ? fits(part.text)[0] ?? '' : part.kind === 'row' ? part.of.map(one => like(one, whole)).join('') : part.kind === 'any' ? like(part.of.at(choice)!, whole)
      : part.kind === 'times' ? like(part.of[0], whole).repeat(Math.max(part.least, whole ? 1 : 0)) : '')
    const walk = (part: Part, head: string): void => {
      if (part.kind === 'times' && part.most > 40) {
        const [body] = part.of
        for (const piece of body.kind === 'one' ? fits(body.text) : (body.kind === 'any' ? body.of : [body]).flatMap(one => [like(one, true), like(one, false)])) {
          if (piece) for (const row of [[head, piece], ['', head + piece]] as const) rows.set(JSON.stringify(row), [...row])
        }
      }
      if ('of' in part) for (const one of part.of) {
        walk(one, head)
        if (part.kind === 'row') head += like(one)
      }
    }
    walk(treeOf(source), '')
  }
  return [...rows.values()]
}

/** The milliseconds that one look takes, the least of so many `tries`, each over as many rounds as fill `least` milliseconds. */
const spent = (one: RegExp, text: string, tries = 1, least = 0): number => Math.min(...Array.from({ length: tries }, () => {
  const start = process.cpuUsage()
  for (let rounds = 1; ; rounds++) {
    one.lastIndex = 0
    if (one.global) for (const _ of text.matchAll(one));
    else one.test(text)
    const ms = process.cpuUsage(start).user / 1000
    if (ms >= least) return ms / rounds
  }
}))
/** The first text over which the pattern's time grows by more than the length does, null for none. A busy machine slows both lengths alike. What takes long
 *  over a short text can double with each piece more, so the lengths go up in small steps and end there. */
function slowed(one: RegExp): string | null {
  for (const [head, piece] of slowFor(one)) for (const end of ['\u2028', '\0x', '\u2028x y z']) {
    const of = (times: number): string => head + piece.repeat(times) + end
    const text = (length: number): string => of(Math.ceil(length / piece.length))
    const slow = (ms: number, { length }: string): string => `${Math.round(ms)} ms for ${length} characters: ${[head, piece, end].map(part => JSON.stringify(part)).join(', ')}, the second again and again`
    for (const short of [of(14), of(18), of(22), of(26), text(1_000)]) if (spent(one, short) > 5 && spent(one, short, 3) > 5) return slow(spent(one, short), short)
    if (spent(one, text(10_000)) < 1.5) continue
    const [short, long] = [spent(one, text(10_000), 2), spent(one, text(40_000), 2)]
    // Windows counts this time in steps of 15.6 ms, each for whichever process runs as it ends, so a short one can read 0. Before a pattern is called slow, it is measured over many of them.
    if (long > 25 && long > 9 * short && spent(one, text(40_000), 2, 400) > 9 * spent(one, text(10_000), 2, 400)) return slow(long, text(40_000))
  }
  return null
}

test('no pattern takes a time that grows by the square of the text, whatever a repository, a tool or a conversation puts into it', () => {
  const all = new Map(built)
  for (const file of ['hooks', 'classic'].flatMap(folder => filesUnder(join(ROOT, 'plugins/model-router', folder)))) for (const text of file.endsWith('.ts') ? patternsIn(readFileSync(file, 'utf8')) : []) {
    const [, source, flags] = /^\/([^]*)\/(\w*)$/.exec(text)!
    all.set(text, new Native(source!, flags))
  }
  assert.ok(all.size > 480, `${all.size} patterns`)
  assert.deepEqual([...all].flatMap(([text, one]) => slowed(one)?.concat(' in ', text.slice(0, 200)) ?? []), [])
})

test('and one that does is found', () => {
  // Each is slow on Node.js 22 and on 24, which looks behind faster. So a pattern of the plugin can pass above on 24 and be slow on 22: CI runs both.
  for (const one of [/(?:^|[: -])[|>](?:[+-]?[1-9]?|[1-9][+-])(?:[ \t]+#.*)?$/, /^(?:\W*|Result: )(?:OK|PASS)(?: \(.*\))?\W*$/, /<(\/\s*)?(?:command-[\w-]+|\s*terminal)(?![\w-])[^<>]*>?/g, /^(?:\[a\]|[^\w]|a\b)*?1/]) assert.ok(slowed(one), String(one))
  assert.deepEqual([/^\s+x/, /(?<!\s)\s+$/, /[^<>]*>?/g].map(slowed), [null, null, null])
  assert.deepEqual(patternsIn("const a = b / c / d, e = `it's ${f.replace(/x'/g, '/y/')} /z/`; // /w/\nreturn /[/`]/.test(g)"), ["/x'/g", '/[/`]/'])
})
