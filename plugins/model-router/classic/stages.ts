// A Workflow call: whether its script plainly starts a stage outside the limits. No hook can change a stage as it starts, and a line added to the
// script would land in the file that Claude Code keeps of it and shows for an edit (measured on 2.1.358). So such a call is refused, with what to write.
import { readdir } from 'node:fs/promises'
import native, { join } from 'node:path'
import { strayedTo, unrankedAs } from '../hooks/core/after'
import { bare } from '../hooks/core/ids'
import { leftAlone } from '../hooks/core/pick'
import { isDict, listed, OPTIONS, plain } from '../hooks/core/text'
import type { Dict } from '../hooks/core/text'
import { textOf } from './machine'
import { look } from './scene'
import type { Answer, Hook } from './scene'
import { PLAIN } from './skills'

const LARGEST = 1_048_576 // bytes of a script that are looked through
const SHOWN = 5 // models a refusal names, and lines of each
const STAGE = 'workflow-subagent' // the type Claude Code gives a stage that names none
/** A quoted text, and after what a slash begins a pattern instead of dividing. */
const QUOTED = /'(?:\\[\s\S]|[^'\\\n])*'|"(?:\\[\s\S]|[^"\\\n])*"/y
const PATTERN = /\/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n[])+\/[a-z]*/y
const BEFORE_PATTERN = /(?:^|[(,=:[!&|?{};+\-*%~^<>]|\b(?:return|typeof|case|in|of|do|else|void|await|yield))\s*$/

/** What a stage's options name: a model and an agent's type, null for none. */
export type Stage = { line: number; model: string | null; type: string | null }

const blank = (text: string): string => text.replace(/[^\n]/g, ' ')

/** A script in two forms, each as long as the script: with its comments blanked, and with its texts and patterns blanked too, their quotes left. Null
 *  for one that doesn't close what it opens. */
function read(script: string): { code: string; bare: string } | null {
  let [code, bare] = ['', '']
  let last = '' // the end of `bare` with each run of blanks as one: a look at `bare` itself would copy all of it, for each slash
  const open: string[] = [] // each brace not yet closed, or the template that a brace stands in
  const take = (text: string, shown = text, kept = text): number => {
    const seen = shown.trimEnd()
    last = (seen ? last + seen : last.trimEnd()).slice(-40) + (seen === shown ? '' : ' ')
    code += kept
    bare += shown
    return text.length
  }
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
    } else if (one === '/' && BEFORE_PATTERN.test(last)) {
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

/** Where each bracket of a text closes, by the place it opens at: 0 for one that doesn't, and for anything else. */
function endsIn(bare: string): Uint32Array {
  const [ends, open] = [new Uint32Array(bare.length), [] as number[]]
  for (let at = 0; at < bare.length; at++) {
    if ('([{'.includes(bare[at]!)) open.push(at)
    else if (')]}'.includes(bare[at]!) && open.length) ends[open.pop()!] = at
  }
  return ends
}

/** The parts between the commas of the bracket that opens at `from`, as places in the text, and where it closes; null where it doesn't. A bracket
 *  inside is passed over at once, so that calls in calls are each read once. */
function partsIn(bare: string, ends: Uint32Array, from: number): { parts: [number, number][]; end: number } | null {
  const [parts, end]: [[number, number][], number] = [[], ends[from]!]
  if (!end) return null
  for (let at = from + 1, start = at; at <= end; at++) {
    at = ends[at] || at
    if (at < end && bare[at] !== ',') continue
    if (bare.slice(start, at).trim()) parts.push([start, at])
    start = at + 1
  }
  return { parts, end }
}

/** The stages of a script whose model is plain to see: `agent()` with no options, or with options written out there that name one or none. One with an
 *  agent's type and no model isn't, since that agent's file may name one, nor is any stage of a script with an `agent` of its own. */
export function stagesIn(script: string): Stage[] {
  const text = read(script)
  if (!text) return []
  const { code, bare } = text
  // Handed on, given anew or taken as a parameter: then the name may stand for something else.
  if (/(?<![\w$.])agent(?![\w$])(?!\s*[(:])/.test(bare)) return []
  const [found, ends]: [Stage[], Uint32Array] = [[], endsIn(bare)]
  let [line, counted] = [1, 0]
  for (const { index, 0: call } of bare.matchAll(/(?<![\w$.])agent\s*\(/g)) {
    for (; counted < index; counted++) if (bare[counted] === '\n') line++
    const given = partsIn(bare, ends, index + call.length - 1)
    if (!given) return []
    if (/^\s*\{/.test(bare.slice(given.end + 1))) return [] // a function or a method of that name
    const [prompt, options] = given.parts
    if (!prompt || given.parts.some(([from, to]) => bare.slice(from, to).trim().startsWith('...'))) continue
    const names = options ? namesIn(code, bare, ends, options) : { model: null, type: null }
    if (names) found.push({ line, ...names })
  }
  return found
}

/** What options written out in the script name, null where only a run would show it. */
function namesIn(code: string, bare: string, ends: Uint32Array, [from, to]: [number, number]): Omit<Stage, 'line'> | null {
  const start = from + bare.slice(from, to).search(/\S/)
  const fields = bare[start] === '{' ? partsIn(bare, ends, start) : null
  if (!fields || bare.slice(fields.end + 1, to).trim()) return null
  const names: Omit<Stage, 'line'> = { model: null, type: null }
  for (const [at, end] of fields.parts) {
    const field = code.slice(at, end)
    const [head = '', , quoted, plain] = /^\s*(?:(['"])([\w$-]+)\1|([\w$]+))\s*(?::|$)/.exec(field) ?? []
    const key = quoted ?? plain
    if (!key) return null // spread in, or a key worked out as it runs
    if (key !== 'model' && key !== 'agentType') continue
    const [, , name] = /^\s*(['"`])([^'"`$\\]+)\1\s*$/.exec(field.slice(head.length)) ?? []
    if (!name) return null
    names[key === 'model' ? key : 'type'] = name
  }
  return names.model === null && names.type !== null ? null : names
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

/** A script's file as a refusal can name it. A repository names its files, and one with blanks could read as a sentence of the router's. The names of
 *  `folders` are the person's. */
export function fileName(path: string, folders: readonly string[], { relative, isAbsolute } = native): string {
  const own = folders.map(one => relative(one, path)).find(one => !one.startsWith('..') && !isAbsolute(one)) ?? path
  return PLAIN.test(own.replaceAll('\\', '/')) ? `\`${path}\`` : 'its file'
}

/** Refuses a workflow with a stage that would plainly run outside the limits. The step guard stops what this can't see. A run that is taken up again
 *  goes on: a stage whose options change runs anew, and so does all after it. */
export async function beforeWorkflow(hook: Hook): Promise<Answer> {
  const given = hook.input.tool_input
  if (hook.agentId || !isDict(given) || given.resumeFromRunId) return null
  const { setup, world, world: { options }, nameOf, define } = await look(hook, true)
  if (options.mode !== 'auto' || !(options.cap || options.floor) || options.workflowModel || options.force) return null
  /** Where each family that `model` may run on stands outside the limits, null for one inside. */
  const ends = (model: string | null): (string | null)[] => [true, false].flatMap(isNamed => [...setup.mayRun(model, isNamed).keys()]).map(family => strayedTo(setup, world, family))
  const found = await scriptOf(hook, given)
  const variable = options.subagentModel?.toLowerCase() === 'inherit' ? null : options.subagentModel
  const outside = new Map<string, Set<string>>()
  for (const { line, model, type } of found ? stagesIn(found.script) : []) {
    const agent = type === null ? STAGE : await nameOf(type)
    if (leftAlone({ agent, definition: type === null ? null : await define(agent) }, setup.reg)) continue
    // Where a project's settings may not have been loaded there can be several. The first is what the name itself stands for.
    const isInherited = model?.toLowerCase() === 'inherit' // the session's model, whatever the variable says (measured on 2.1.358)
    const isUnknown = !!model && !isInherited && !setup.reg.family(model) && !setup.placed(model) && !setup.blocks(model)
    const isSession = isUnknown && bare(model) === bare(setup.input.sessionModel) // whose family `session_family` can tell
    const all = ends(isInherited || isSession ? null : model ?? (variable || null))
    // An Agent call that names a model nobody can place goes to another. Nothing stops a stage on a gateway's name later, since a setting that no hook sees could give it.
    const counts = isUnknown && !isSession ? unrankedAs(setup, false) : null
    if (!counts && (!all.length || all.includes(null))) continue
    const what = `${model ? `\`${plain(model)}\`` : 'no model'}, ${counts ? `a name the router can't rank, ${counts}` : `so it would run on ${all[0]}`}`
    outside.set(what, (outside.get(what) ?? new Set()).add(`${line}`))
  }
  if (!outside.size) return null
  const names = setup.inside().filter(name => setup.reg.trusted(name) && ends(name).every(one => !one))
  // Claude Code cuts a long text, and what to write stands at the end.
  const on = (lines: string[]): string => listed(lines.length > SHOWN ? [...lines.slice(0, SHOWN), `${lines.length - SHOWN} more`] : lines)
  const rest = [...outside.values()].slice(SHOWN).reduce((sum, lines) => sum + lines.size, 0)
  const which = [...outside].slice(0, SHOWN).map(([what, lines]) => `\`agent()\` on line ${on([...lines])} names ${what}`).join('; ') + (rest ? `; and ${rest} more ${rest > 1 ? 'lines name' : 'line names'} others` : '')
  const change = names.length ? `Give each of these stages the model that fits its work in its options, ${names.map(name => `\`model: '${name}'\``).join(' or ')}, and call Workflow again`
    + (found!.path ? ` with the whole text as \`script\`. Leave ${fileName(found!.path, [hook.place.near.at(-1)!, hook.place.config, hook.host.home])} as it is unless the user wants it changed.` : '.') : `Ask the user to change the limits in ${OPTIONS}.`
  return { deny: `Model Router: in this workflow's script, ${which}. ${change}` }
}
