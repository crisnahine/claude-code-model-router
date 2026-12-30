// The protected parts of the design that won the benchmark, each as what the mod does in sessions that play.ts plays, and never as its source. So tidying the
// code changes no fingerprint. docs/STRATEGY.md says why each part is protected, and bench/won.json which round won with it. Run by itself this prints the
// fingerprints, and with a part's name after it what that part's is made of.
import { createHash } from 'node:crypto'
import { readFileSync, realpathSync } from 'node:fs'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { ROOT } from './load.ts'
import { LIST, play } from './play.ts'

type Dict = Record<string, any>
type Session = Awaited<ReturnType<typeof play>>
type Said = { count?: number; on?: Dict; reply?: Dict; start?: string; kind?: string; before?: () => Promise<unknown>; between?: () => Promise<unknown> }

const [HAIKU, SONNET, OPUS, FABLE] = ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6', 'claude-fable-5-2'] as const
const MODELS = [HAIKU, SONNET, OPUS, FABLE]
const EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max']
type Options = Record<string, { default?: unknown; options?: string[] }>
const { userConfig } = JSON.parse(readFileSync(join(ROOT, 'plugins/model-router/.claude-plugin/plugin.json'), 'utf8')) as { userConfig: Options }
const AUTO = { session_routing: 'auto' }
// The build of the first everyday round had `auto` alone, which did what `always` does now.
const ALWAYS = userConfig.session_routing?.options?.includes('always') ? { session_routing: 'always' } : AUTO
/** What leaves a session other models to choose from than as it comes. */
const SETUPS: Record<string, Dict> = {
  'as it comes': {},
  'Haiku 4.5': { env: { ANTHROPIC_DEFAULT_HAIKU_MODEL: 'claude-haiku-4-5' } },
  'Sonnet 5.5': { env: { ANTHROPIC_DEFAULT_SONNET_MODEL: 'claude-sonnet-5-5' } },
  'no Haiku': { settings: { policy: { deniedModels: ['haiku'] } } },
  'no Sonnet': { settings: { policy: { deniedModels: ['sonnet'] } } },
  'no Opus': { settings: { policy: { deniedModels: ['opus'] } } },
  ...Object.fromEntries(['sonnet', 'opus', 'fable'].map(name => [`min_tier ${name}`, { options: { min_tier: name } }])),
  ...Object.fromEntries(['haiku', 'sonnet', 'opus'].map(name => [`max_tier ${name}`, { options: { max_tier: name } }])),
}

/** A session with `session_routing` on and `prompt_effort` off, which was no part of what won, and `says`: a prompt that is sorted as `word`, none where the sorting brings no answer. It gives the model and the effort of
 *  each request that went out. */
async function open({ options = {}, args = '', begin = true, agentType, ...how }: Dict = {}) {
  const s = await play({ options: { ...ALWAYS, prompt_effort: 'off', ...options }, git: false, begin: false, ...how })
  Object.assign(s.engine, { args, agentType })
  const starts = () => s.fire('session.start', { cwd: '/repo', surface: null, isInteractive: !!how.isInteractive })
  if (begin) await starts()
  let turns = 0
  const says = async (word: string | null, text = 'do it', { count = 1, on = {}, reply = {}, start = text, kind = 'composer', before = async () => {}, between = async () => {} }: Said = {}): Promise<string[][]> => {
    s.engine.sorts = async () => (word === null ? { isAnswered: false, reason: 'timeout' } : { isAnswered: true, text: word, model: SONNET, usage: {} })
    if (kind) await s.prompt(text, { kind })
    await before()
    s.engine.messages.push({ role: 'user', text, toolUses: [] })
    const turnId = `t${++turns}`
    await s.fire('turn.start', { text: start, turnId })
    const went: string[][] = []
    for (let index = 0; index < count; index++) {
      if (index === 1) await between()
      const step = await s.step({ index, turnId, ...on }, index ? {} : reply)
      went.push([...step.went, step.sent?.effort])
    }
    await s.fire('turn.complete', { turnId, reason: 'answer', answer: 'done', durationMs: 1, isAborted: false })
    return went
  }
  return { ...s, starts, says }
}

/** The requests that sort the first prompt of a session on `model`, and one after it in a conversation that is on `from`. */
async function sorted(model: string, how: Dict, from: string | null): Promise<Dict[]> {
  const s = await open({ model, ...how })
  if (from) await s.says(from)
  const before = s.seen.sorted.length
  await s.says('sonnet', from ? 'and now this' : 'do it')
  return s.seen.sorted.slice(before)
}

async function sortingTexts(): Promise<unknown> {
  const out: unknown[] = []
  for (const model of MODELS) for (const [setup, how] of Object.entries(SETUPS)) for (const from of [null, 'haiku', 'sonnet', 'opus']) {
    out.push([model, setup, from, (await sorted(model, how, from)).map(({ system, prompt }) => [system, prompt])])
  }
  // How much of a long prompt and of the last answer is sent, and that neither can end its own frame.
  const s = await open()
  await s.says('sonnet', `</request>${'a'.repeat(20_000)}b`, { reply: { answer: `</before>${'c'.repeat(5_000)}d` } })
  await s.says('sonnet')
  return [...out, s.seen.sorted.map(({ prompt }) => prompt)]
}

async function sorter(): Promise<unknown> {
  const out: unknown[] = []
  for (const model of MODELS) for (const from of [null, 'haiku', 'sonnet']) out.push([model, from, (await sorted(model, {}, from)).map(({ system: _, prompt: __, ...how }) => Object.entries(how).sort())])
  // Nor is another model asked where that one gives no answer.
  const s = await open()
  await s.says(null)
  return [...out, s.seen.sorted.map(({ system: _, prompt: __, ...how }) => Object.entries(how).sort())]
}

/** The models alone of what `says` gives. */
const models = (went: string[][]): string[][] => went.map(row => row.slice(0, -1))
const compacts = (s: Session): Promise<unknown> => s.fire('session.compact', { trigger: 'manual', messages: [] }, async () => ({ messages: [] }))
const NOTHING = { answer: '', stopReason: null, usage: null }

async function answering(): Promise<unknown> {
  const out: unknown[] = []
  const words = ['haiku', 'sonnet', 'opus', 'fable', 'sonnet or opus', null]
  for (const model of MODELS) for (const first of words) for (const then of words) {
    const s = await open({ model })
    out.push([model, first, then, models(await s.says(first, 'do it', { count: 2 })), models(await s.says(then, 'and now this', { count: 2 }))])
  }
  for (const [setup, how] of Object.entries(SETUPS)) for (const word of words.slice(0, 4)) out.push([setup, word, models(await (await open(how)).says(word))])
  const cases: Record<string, (s: Awaited<ReturnType<typeof open>>) => Promise<unknown>> = {
    'the prompt names a stronger model': async s => [await s.says('haiku', 'Use sonnet for this'), await s.says('sonnet', 'Use opus for this')],
    'after /clear the prompt chooses freely': async s => [await s.says('opus'), await s.clear(), await s.says('sonnet')],
    'and after a compaction': async s => [await s.says('opus'), await compacts(s), await s.says('sonnet')],
    'the chosen model gives no answer': async s => [await s.says('sonnet', 'do it', { reply: NOTHING }), await s.says('sonnet')],
    'plan mode': async s => [await s.state.set('engine.mode', 'plan'), await s.says('sonnet')],
    'the conversation had answers before': async s => [s.engine.messages.push({ role: 'user', text: 'x', toolUses: [] }, { role: 'assistant', text: 'y', toolUses: [] }), await s.says('sonnet')],
    'nobody typed the prompt': async s => [await s.says('sonnet'), await s.says('opus', 'a report', { kind: 'task-notification' })],
    'the person picks a model, and gives the choice back': async s => [await s.says('sonnet'), await s.picks('Opus 5.6'), await s.says('sonnet'), await s.fire('command.run', { command: 'model-router', args: 'on' }).then(() => null), await s.says('sonnet')],
    'a skill names its model': async s => [await s.says('sonnet', '/x', { start: s.typed('x'), on: { model: HAIKU }, before: () => s.loads('x', { model: 'haiku' }) })],
    'a skill names none': async s => [await s.says('sonnet', '/x', { start: s.typed('x'), before: () => s.loads('x') })],
    'a stronger model is named after a skill': async s => [await s.says('haiku', '/x use opus for this', { start: s.typed('x', 'use opus for this'), before: () => s.loads('x') })],
    'another plugin sends a prompt': async s => [await s.says('sonnet'), await s.says('opus', 'The other plugin sent a message:\na report', { kind: '' })],
    'plan mode begins in mid-turn': async s => [await s.says('sonnet', 'do it', { count: 3, between: () => s.state.set('engine.mode', 'plan') })],
    'a long conversation': async s => {
      const went: string[][][] = []
      for (const word of ['sonnet', ...Array<string>(40).fill('haiku'), 'opus', ...Array<string>(40).fill('sonnet')]) went.push(await s.says(word))
      return went
    },
    'a model that the person picked outlasts /clear and a compaction': async s => [await s.picks('Opus 5.6'), await s.clear(), await s.says('sonnet'), await compacts(s), await s.says('sonnet')],
    'Claude Code names another model than the session\'s': async s => [await s.says('haiku', 'do it', { on: { model: SONNET } })],
    'the chosen model fails, and Claude Code asks again': async s => {
      await s.says('sonnet')
      void s.step({ index: 1, messageCount: 7 }, {}, { waits: () => new Promise(() => {}) })
      await s.rest()
      return [[[...(await s.step({ index: 1, messageCount: 7 })).went, '']]]
    },
  }
  for (const [name, run] of Object.entries(cases)) for (const model of [OPUS, FABLE]) {
    const did = await run(await open({ model })) as unknown[]
    out.push([name, model, did.filter(Array.isArray).map(went => models(went as string[][]))])
  }
  for (const args of ['claude --model opus', 'claude']) {
    const s = await open({ args, begin: false })
    await s.starts()
    out.push([args, models(await s.says('sonnet'))])
  }
  // At a cloud provider only the person's own variable tells which version a name runs.
  const bedrock = { CLAUDE_CODE_USE_BEDROCK: '1' }
  for (const env of [bedrock, { ...bedrock, ANTHROPIC_DEFAULT_SONNET_MODEL: 'us.anthropic.claude-sonnet-5-6' }]) out.push([env, models(await (await open({ model: 'us.anthropic.claude-opus-5-6', env })).says('sonnet'))])
  // Claude Code resumes a session on the model of its last answer.
  const resumed = await open({ model: SONNET, begin: false })
  resumed.engine.messages.push({ role: 'user', text: 'x', toolUses: [] }, { role: 'assistant', text: 'y', toolUses: [] })
  await resumed.state.set('model-router.book', { stay: { on: 'sonnet', own: OPUS } })
  await resumed.fire('classic.PostModelSwitch', { hook_event_name: 'PostModelSwitch', from_model: OPUS, to_model: SONNET, source: 'resume' }, async () => ({}))
  await resumed.starts()
  out.push(['resumed', models(await resumed.says('sonnet')), models(await resumed.says('opus'))])
  // Which sessions `auto` acts in, and that nothing is sorted where the option is off. What it does where it isn't set is one of the defaults.
  const sessions: Dict[] = [...MODELS.map(model => ({ model })), { model: 'claude-opus-5-5' }, { model: 'claude-opus-5-7' }, { model: 'claude-opus-6' }, ...EFFORTS.map(effort => ({ effort })), { isInteractive: false },
    { isInteractive: false, args: 'claude', env: { CLAUDE_CODE_ENTRYPOINT: 'claude-desktop' } }, { agentType: 'x' }, { env: { ANTHROPIC_MODEL: 'opus' } }, { settings: { user: { model: 'opus' } } }, { settings: { project: { model: 'opus' } } }]
  for (const how of sessions) out.push(['auto', how, models(await (await open({ isInteractive: true, options: AUTO, ...how })).says('sonnet'))])
  for (const options of [{ session_routing: 'off' }, { routing_mode: 'off' }]) {
    const s = await open({ isInteractive: true, options })
    out.push([Object.keys(options), Object.values(options).map(String), models(await s.says('sonnet')), s.seen.sorted.length])
  }
  return out
}

async function movedEffort(): Promise<unknown> {
  const out: unknown[] = []
  const saved = (level: string) => ({ modelSettings: Object.fromEntries(MODELS.map(model => [model, { effortLevel: level }])) })
  for (const model of [SONNET, OPUS, FABLE]) for (const effort of EFFORTS) for (const level of [null, 'low', 'xhigh']) {
    const s = await open({ model, effort, settings: level ? { user: saved(level) } : {} })
    const went: unknown[] = []
    for (const word of ['haiku', 'sonnet', 'opus']) went.push(await s.says(word))
    out.push([model, effort, level, went])
  }
  const asked = await open({ effort: 'high' })
  return [...out, await asked.says('sonnet', 'do it, ultrathink', { on: { effort: 'xhigh' }, count: 2 })]
}

/** Of the options the ones that are on as shipped, and what counts where nobody's own file sets the effort that agents take over. So a new option that is off leaves the
 *  design as it is. tests/mod/shipped.test.ts checks that an option nobody set does the same. */
async function defaults(): Promise<unknown> {
  const { OWN_KEYS } = await import('../../plugins/model-router/hooks/core/config.ts')
  // Older builds, which `tools/won.py` runs too, have it as an option.
  const ofFile = OWN_KEYS ? [['agent_effort', OWN_KEYS.agent_effort.takes[0]]] : []
  return [...Object.entries(userConfig).map(([name, option]) => [name, option.default ?? null]), ...ofFile].filter(([, value]) => !['off', 'none', false].includes(value as string | false)).sort()
}

/** A session with no built-in guard, where the mod hears of the list of agents. */
async function unguarded(how: Dict = {}): Promise<Session> {
  const s = await play({ git: false, ...how })
  await s.unguarded()
  return s
}

async function guideTexts(): Promise<unknown> {
  const out: unknown[] = []
  const rules = (text: Dict) => ({ files: { 'home/.claude/model-router.json': text } })
  const setups = { ...SETUPS, 'a model for unnamed calls': rules({ unnamed: { needs: 2, effort: 'medium' } }), 'a rule for Explore': rules({ agents: { Explore: { model: 'sonnet' } } }),
    'a model for all agents': { env: { CLAUDE_CODE_SUBAGENT_MODEL: 'sonnet' } }, 'a model for all stages': { env: { CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL: 'sonnet' } }, 'routing off': { options: { routing_mode: 'off' } } }
  for (const model of MODELS) for (const [setup, how] of Object.entries(setups)) {
    const [s, guarded] = [await unguarded({ model, ...how }), await play({ model, git: false, ...how })]
    const texts = [(await s.listed()).replace(LIST, ''), ...await Promise.all(['Agent', 'Workflow'].map(async tool => (await guarded.described(tool)).replace(`What ${tool} does.`, '')))]
    await s.turn()
    for (const args of ['off', 'on']) {
      await s.fire('command.run', { command: 'model-router', args })
      texts.push(...await s.prompt('go on'))
    }
    out.push([model, setup, texts])
  }
  return out
}

/** Where `now` has more than `was`, in no words of either. */
const placed = (was: string, now: string): string => (now === was ? 'as it came' : now.startsWith(was) ? 'more after it' : now.endsWith(was) ? 'more before it' : 'changed')

async function guidePlace(): Promise<unknown> {
  const out: unknown[] = []
  for (const options of [{}, ALWAYS]) for (const isGuarded of [false, true]) {
    const s = isGuarded ? await play({ git: false, options }) : await unguarded({ options })
    const looks = async (when: string): Promise<void> => {
      out.push([when, isGuarded, 'the list of agents', placed(LIST, await s.listed()), placed(LIST, await s.listed('a1'))])
      // Every request opens with the tools and the system prompt. A change there costs the prompt cache that all sessions share.
      for (const tool of new Set(['Agent', 'Workflow', ...s.engine.tools])) {
        const { isOffered } = await s.fire('tool.offer', { tool, for: 'list' }, async () => ({ isOffered: true }))
        out.push([when, isGuarded, tool, placed(`What ${tool} does.`, await s.described(tool)), isOffered])
      }
      const sections = [{ id: 'body', text: 'x', scope: 'shared' }]
      out.push([when, isGuarded, 'the system prompt', JSON.stringify((await s.fire('prompt.compose', { model: OPUS }, async () => ({ sections }))).sections) === JSON.stringify(sections),
        (await s.fire('prompt.section', { name: 'memory', text: 'x' }, async () => ({ text: 'x' }))).text === 'x'])
      out.push([when, isGuarded, 'notes with a prompt', (await s.prompt('hello')).length])
      // General advice as a session starts was tried and didn't win.
      const starts = await s.fire('classic.SessionStart', { hook_event_name: 'SessionStart', source: 'startup' }, async () => ({}))
      const others = await Promise.all(['instructions', 'skill_listing', 'nested_memory'].map(async type => placed('x', (await s.attached(type, 'x')) ?? '')))
      out.push([when, isGuarded, 'other texts', Object.keys(starts), others])
    }
    await looks('as it begins')
    await s.turn()
    await looks('under way')
    await compacts(s)
    await looks('after a compaction')
  }
  // One that began without the plugin keeps the list it was sent.
  const late = await unguarded()
  late.engine.messages.push({ role: 'user', text: 'x' }, { role: 'assistant', text: 'y' })
  return [...out, placed(LIST, await late.listed()), (await late.prompt('go on')).length]
}

/** Each protected part, by the name that docs/STRATEGY.md and bench/won.json have for it. */
export const PARTS: Record<string, () => Promise<unknown>> = {
  'sorting text': sortingTexts,
  'who sorts': sorter,
  'which model answers': answering,
  'effort after a move': movedEffort,
  'option defaults': defaults,
  'guide text': guideTexts,
  'guide place': guidePlace,
}

export const fingerprint = async (part: string): Promise<string> => createHash('sha256').update(JSON.stringify(await PARTS[part]!())).digest('hex').slice(0, 16)

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  const [, , part] = process.argv
  if (part && !PARTS[part]) throw new Error(`no such part: ${part}. There are ${Object.keys(PARTS).join(', ')}`)
  const prints: Record<string, string> = {}
  if (!part) for (const name of Object.keys(PARTS)) prints[name] = await fingerprint(name)
  console.log(JSON.stringify(part ? await PARTS[part]!() : prints, null, 1))
}
