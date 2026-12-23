// The main conversation's prompts, the commands typed in it, and the end of its turns.
import { atPrompt, atStop, compacted } from '../hooks/core/book'
import type { Said } from '../hooks/core/book'
import { notices } from '../hooks/core/notes'
import { policyText } from '../hooks/core/report'
import { isDict } from '../hooks/core/text'
import { checked, isUnchecked } from '../hooks/core/work'
import { ownChecks } from './runs'
import { look, OWN, sceneOf, seen } from './scene'
import type { Answer, Hook, Look } from './scene'
import { startsSkill } from './skills'
import type { Session } from './store'

const WEEK = 7 * 86_400_000
const ROUTE = 'model-router:route'
const MODLESS = "Model Router runs from settings hooks here, since its mod isn't loaded: your organization may allow only its own mods. Each agent's model and effort, your limits and the check "
  + 'before finishing work as usual. The pane, the session check, the note that hands work to agents and the hold on agents already running need the mod.'

// Text Claude Code writes itself or delivers for another session comes as a prompt too.
const DELIVERED = /^\s*Another Claude session sent a message:\s*<(?:teammate|cross-session)-message/
const MACHINE = /^\s*<(?:task-notification|command-[\w-]+|bash-[\w-]+|local-command-[\w-]+|system-reminder)(?![\w-])/
const REPORT = /^\s*<task-notification(?![\w-])/
const isPersons = (source: unknown, text: string): boolean =>
  (source === undefined || source === 'user' || source === 'sdk') && !DELIVERED.test(text) && !MACHINE.test(text)

/** Changes the session's record by `change`, which gives Claude something to read. */
async function tell(hook: Hook, change: (was: Session) => Said): Promise<string[]> {
  let said: string[] = []
  await hook.store.edit(was => {
    const done = change(was)
    said = done.said
    return { ...seen(hook, was), isOpen: true, book: done.book }
  })
  return said
}

/** What the person is told at a session's first prompt. That the mod isn't running they hear once a week. */
async function greeting({ store, now }: Hook, { setup, world }: Look): Promise<string | undefined> {
  void store.sweep(now)
  const lines = notices(setup, world.theirs, false)
  await store.editShared(was => {
    if (Math.abs(now - was.told) < WEEK) return was
    lines.push(MODLESS)
    return { ...was, told: now }
  })
  return lines.length ? lines.map(line => (line.startsWith('Model Router') ? line : `Model Router: ${line}`)).join('\n') : undefined
}

/** The record with what the conversation itself checked counted, so nothing is asked for that was done. */
async function withOwnChecks(hook: Hook, { book }: Session): Promise<readonly number[]> {
  return isUnchecked(book.work) ? ownChecks(hook, book) : []
}
const counting = (was: Session, checks: readonly number[]): Session['book'] => ({ ...was.book, work: checks.reduce(checked, was.book.work) })

/** A prompt enters the main conversation. */
export async function onPrompt(hook: Hook): Promise<Answer> {
  const { input: { prompt, source } } = hook
  const text = typeof prompt === 'string' ? prompt : ''
  const found = await look(hook)
  if (found.world.options.mode !== 'auto') return null
  const shown = found.session.isOpen ? undefined : await greeting(hook, found)
  const isReport = REPORT.test(text)
  const [scene, checks] = await Promise.all([sceneOf(hook, found, OWN), isReport ? withOwnChecks(hook, found.session) : []])
  const said = await tell(hook, was => atPrompt(counting(was, checks), scene, { text, isPersons: isPersons(source, text), isReport }, OWN))
  return { said, ...(shown ? { shown } : {}) }
}

/** The model a session starts on or was switched to. A typed command tells none, and it may start an agent on it. */
export async function onModel(hook: Hook): Promise<Answer> {
  const { to_model: to } = hook.input
  await hook.store.edit(was => seen(typeof to === 'string' && to ? { ...hook, model: to } : hook, was))
  return null
}

/** The person typed a skill or a command, which no tool call carries. */
export async function onCommand(hook: Hook): Promise<Answer> {
  const name = String(hook.input.command_name ?? '')
  const refused = await startsSkill(hook, name)
  if (refused) return { deny: refused }
  if (name !== ROUTE) return null
  const found = await look(hook)
  const { around: { define, ...around } } = await sceneOf(hook, found, OWN)
  const calls = [...new Set(['general-purpose', ...OWN, ...found.setup.reg.data.rules.keys()])].map(agent =>
    ({ ...around, agent, toolInput: { subagent_type: agent, prompt: '', description: '' }, definition: define(agent), kind: 'subagent' as const, last: null }))
  return { said: [`Model Router's policy here:\n\n${policyText(found.setup, calls)}`] }
}

export async function onSkill(hook: Hook): Promise<Answer> {
  const { tool_input: toolInput } = hook.input
  const refused = isDict(toolInput) && typeof toolInput.skill === 'string' ? await startsSkill(hook, toolInput.skill.replace(/^\//, '')) : null
  return refused ? { deny: refused } : null
}

/** The conversation lost its earlier messages. A session that isn't told to delegate gets its table again at once. */
export async function onCompact(hook: Hook): Promise<Answer> {
  const found = await look(hook)
  const scene = await sceneOf(hook, found)
  return { said: await tell(hook, was => {
    const book = compacted(was.book)
    return scene.delegates ? { book, said: [] } : atPrompt(book, scene, { text: '', isPersons: false, isReport: false }, [])
  }) }
}

/** Claude is about to finish: what its agents changed gets a check first. */
export async function onStop(hook: Hook): Promise<Answer> {
  const { input: { stop_hook_active, background_tasks }, agentId } = hook
  if (agentId) return null
  const found = await look(hook)
  const tasks = (Array.isArray(background_tasks) ? background_tasks : []).filter(isDict)
  const isPaused = !!stop_hook_active || tasks.some(({ type }) => type !== 'shell' && type !== 'monitor')
  const checks = isPaused ? [] : await withOwnChecks(hook, found.session)
  const working = new Set(tasks.map(({ id }) => id))
  return { said: await tell(hook, was => {
    const book = counting(was, checks)
    // Nothing else tells of an agent that ended with its process, or of a call that was refused.
    const out = Object.fromEntries(Object.entries(book.runs.out).filter(([id]) => working.has(id)))
    return atStop({ ...book, runs: { ...book.runs, out } }, found.world.options, isPaused, hook.now)
  }) }
}
