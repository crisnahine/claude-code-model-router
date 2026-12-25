// A Workflow call: whether its script plainly starts a stage outside the limits. No hook can change a stage as it starts, and a line added to the
// script would land in the file that Claude Code keeps of it and shows for an edit (measured on 2.1.358). So such a call is refused, with what to write.
import { readdir } from 'node:fs/promises'
import { join } from 'node:path'
import { strayedTo } from '../hooks/core/after'
import { leftAlone } from '../hooks/core/pick'
import { isDict, listed, OPTIONS, plain } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import { textOf } from './machine'
import { look } from './scene'
import type { Answer, Hook } from './scene'

const LARGEST = 1_048_576 // bytes of a script that are looked through
const STAGE = 'workflow-subagent' // the type Claude Code gives a stage that names none
/** A quoted text, and after what a slash begins a pattern instead of dividing. */
const QUOTED = /'(?:\\[\s\S]|[^'\\\n])*'|"(?:\\[\s\S]|[^"\\\n])*"/y
const PATTERN = /\/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n[])+\/[a-z]*/y
const BEFORE_PATTERN = /(?:^|[(,=:[!&|?{};+\-*%~^<>]|\b(?:return|typeof|case|in|of|do|else|void|await|yield))\s*$/

/** What a stage's options say of its model: a name, or null for none. */
export type Stage = { line: number; model: string | null }

const blank = (text: string): string => text.replace(/[^\n]/g, ' ')

/** A script in two forms, each as long as the script: with its comments blanked, and with its texts and patterns blanked too, their quotes left. Null
 *  for one that doesn't close what it opens. */
function read(script: string): { code: string; bare: string } | null {
  let [code, bare] = ['', '']
  const open: string[] = [] // each brace not yet closed, or the template that a brace stands in
  const take = (text: string, shown = text, kept = text): number => { code += kept; bare += shown; return text.length }
  const sticky = (pattern: RegExp, at: number): string | null => { pattern.lastIndex = at; return pattern.exec(script)?.[0] ?? null }
  for (let at = 0, isText = false; at < script.length;) {
    const [one, two] = [script[at]!, script.slice(at, at + 2)]
    if (isText) {
      if (two === '${') { at += take(two, ' {'); open.push('`'); isText = false }
      else if (one === '`') { at += take(one); isText = false }
      else at += take(one === '\\' ? two : one, blank(one === '\\' ? two : one))
    } else if (two === '//' || two === '/*') {
      const end = two === '//' ? script.indexOf('\n', at) : script.indexOf('*/', at + 2) + 2
      if (two === '/*' && end < at + 4) return null
      const text = script.slice(at, end < 0 ? undefined : end)
      at += take(text, blank(text), blank(text))
    } else if (one === "'" || one === '"') {
      const text = sticky(QUOTED, at)
      if (!text) return null
      at += take(text, one + blank(text.slice(1, -1)) + one)
    } else if (one === '/' && BEFORE_PATTERN.test(bare.slice(-40))) {
      const text = sticky(PATTERN, at)
      if (!text) return null
      at += take(text, blank(text))
    } else {
      if (one === '`') isText = true
      else if (one === '{') open.push(one)
      else if (one === '}') {
        if (!open.length) return null
        isText = open.pop() === '`'
      }
      at += take(one)
    }
  }
  return open.length || code.length !== script.length ? null : { code, bare }
}

/** The parts between the commas of the bracket that opens at `from`, as places in the text, and where it closes; null where it doesn't. */
function partsIn(bare: string, from: number): { parts: [number, number][]; end: number } | null {
  const parts: [number, number][] = []
  for (let at = from, depth = 0, start = from + 1; at < bare.length; at++) {
    const one = bare[at]!
    if ('([{'.includes(one)) depth++
    else if (')]}'.includes(one)) depth--
    if (depth && (one !== ',' || depth > 1)) continue
    if (bare.slice(start, at).trim()) parts.push([start, at])
    if (!depth) return { parts, end: at }
    start = at + 1
  }
  return null
}

/** The stages of a script whose model is plain to see: `agent()` with no options, or with options written out there that name one or none. One with an
 *  agent's type and no model isn't, since that agent's file may name one, nor is any stage of a script with an `agent` of its own. */
export function stagesIn(script: string): Stage[] {
  const text = read(script)
  if (!text) return []
  const { code, bare } = text
  // Handed on, given anew or taken as a parameter: then the name may stand for something else.
  if (/(?<![\w$.])agent(?![\w$])(?!\s*[(:])/.test(bare)) return []
  const found: Stage[] = []
  for (const { index, 0: call } of bare.matchAll(/(?<![\w$.])agent\s*\(/g)) {
    const given = partsIn(bare, index + call.length - 1)
    if (!given) return []
    if (/^\s*\{/.test(bare.slice(given.end + 1))) return [] // a function or a method of that name
    const [prompt, options] = given.parts
    if (!prompt || given.parts.some(([from, to]) => bare.slice(from, to).trim().startsWith('...'))) continue
    const model = options ? modelIn(code, bare, options) : null
    if (model !== undefined) found.push({ line: code.slice(0, index).split('\n').length, model })
  }
  return found
}

/** The model that options written out in the script name, null for none, undefined where only a run would show it. */
function modelIn(code: string, bare: string, [from, to]: [number, number]): string | null | undefined {
  const start = from + bare.slice(from, to).search(/\S/)
  const fields = bare[start] === '{' ? partsIn(bare, start) : null
  if (!fields || bare.slice(fields.end + 1, to).trim()) return undefined
  let [model, isTyped]: [string | null, boolean] = [null, false]
  for (const [at, end] of fields.parts) {
    const [, , quoted, plain, value] = /^\s*(?:(['"])([\w$-]+)\1|([\w$]+))\s*(?::([\s\S]*))?$/.exec(code.slice(at, end)) ?? []
    const key = quoted ?? plain
    if (!key) return undefined // spread in, or a key worked out as it runs
    if (key === 'agentType') isTyped = true
    if (key !== 'model') continue
    const [, , name] = /^\s*(['"`])([^'"`$\\]+)\1\s*$/.exec(value ?? '') ?? []
    if (!name) return undefined
    model = name
  }
  return model === null && isTyped ? undefined : model
}

/** The script a call runs, and the file it comes from: the one it gives, or one of its name in the project's folders or the person's own. */
async function scriptOf({ place }: Hook, given: Dict): Promise<{ script: string; path: string | null } | null> {
  if (typeof given.script === 'string') return given.script.length > LARGEST ? null : { script: given.script, path: null }
  const from = async (path: string) => { const script = await textOf(path, LARGEST).catch(() => null); return script === null ? null : { script, path } }
  if (typeof given.scriptPath === 'string') return from(given.scriptPath)
  if (typeof given.name !== 'string') return null
  for (const folder of [...place.near.map(one => join(one, '.claude')), place.config].map(one => join(one, 'workflows'))) {
    for (const file of (await readdir(folder).catch(() => [])).filter(one => /\.m?js$/.test(one)).sort()) {
      const found = await from(join(folder, file))
      if (found && /\bname\s*:\s*(['"`])(.*?)\1/.exec(found.script)?.[2] === given.name) return found
    }
  }
  return null
}

/** Refuses a workflow with a stage that would plainly run outside the limits. The step guard stops what this can't see. A run that is taken up again
 *  goes on: a stage whose options change runs anew, and so does all after it. */
export async function beforeWorkflow(hook: Hook): Promise<Answer> {
  const given = hook.input.tool_input
  if (hook.agentId || !isDict(given) || given.resumeFromRunId) return null
  const { setup, world, world: { options } } = await look(hook, true)
  const own = setup.input.sessionModel
  const strays = (model: string): string | null => strayedTo(setup, world, model)
  if (options.mode !== 'auto' || !(options.cap || options.floor) || options.workflowModel || options.force || leftAlone({ agent: STAGE, definition: null }, setup.reg)) return null
  const found = await scriptOf(hook, given)
  const variable = options.subagentModel?.toLowerCase() === 'inherit' ? null : options.subagentModel
  const outside = new Map<string, Set<string>>()
  for (const { line, model } of found ? stagesIn(found.script) : []) {
    const runs = (model?.toLowerCase() === 'inherit' ? own : model ?? (variable || own))
    const where = runs && strays(runs)
    if (!where) continue
    const what = `${model ? `\`${plain(model)}\`` : 'no model'}, so it would run on ${where}`
    outside.set(what, (outside.get(what) ?? new Set()).add(`${line}`))
  }
  if (!outside.size) return null
  const names = setup.inside().filter(name => setup.reg.trusted(name) && !strays(name))
  const which = [...outside].map(([what, lines]) => `\`agent()\` on line ${listed([...lines])} names ${what}`).join('; ')
  const change = names.length ? `Give each of these stages the model that fits its work in its options, ${names.map(name => `\`model: '${name}'\``).join(' or ')}, and call Workflow again`
    + (found!.path ? ` with the whole text as \`script\`. Leave ${found!.path} as it is unless the user wants it changed.` : '.') : `Ask the user to change the limits in ${OPTIONS}.`
  return { deny: `Model Router: in this workflow's script, ${which}. ${change}` }
}
