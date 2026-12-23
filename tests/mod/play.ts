// A session of Claude Code as the mod hears it: its events in the order Claude Code sends them (seen live on 2.1.357), over the machine
// of host.ts. A test plays prompts, tool calls and agents, and reads what reached Claude Code and Claude.
import { host, table } from './host.ts'
import { register } from './load.ts'

type Hook = { matcher: any; run: (...args: any[]) => any; caught?: (...args: any[]) => any }
type Input = Record<string, any>
export type Played = { sent: Input; steps: Input[]; id: string; context: string[]; deny?: string; result: Input }

const fits = (matcher: any, e: any): boolean => Object.entries(matcher ?? {}).every(([key, want]) =>
  want instanceof RegExp ? typeof e[key] === 'string' && want.test(e[key]) : want && typeof want === 'object' ? fits(want, e[key] ?? {}) : e[key] === want)

export async function play({ options = {}, model = 'claude-opus-5-6', effort = 'medium', guard = false, isInteractive = false, begin = true, ...machine }:
  Parameters<typeof host>[0] & { options?: Record<string, any>; model?: string; effort?: string; guard?: boolean; isInteractive?: boolean; begin?: boolean } = {}) {
  const world = host(machine)
  const { $, top } = world
  const state = table()
  const seen = { toasts: [] as string[], logs: [] as string[], lines: [] as string[], asked: [] as Input[], prompts: [] as string[], commands: [] as Input[], env: {} as Input }
  const engine = { model, effort, agents: [] as Input[], tools: ['Agent', 'Read', 'Bash', 'Edit'], check: 'allow', guard, turns: 0, changes: [] as Input[],
    agentType: undefined as string | undefined, answer: async (_: readonly string[]): Promise<string> => { throw new Error('dismissed') } }
  let [hooks, ids, count] = [new Map<string, Hook[]>(), 0, 2]
  const key = ({ plugin, key }: { plugin: string; key: string }): string => `${plugin}.${key}`
  Object.assign($.session, {
    model: async () => engine.model, cwd: $.session.root, id: async () => 's1', turns: async () => engine.turns, usage: async () => ({ rateLimits: [] }),
    info: async () => ({ transcriptPath: '', platform: 'macos', agentType: engine.agentType }), messages: async () => [],
  })
  Object.assign($, {
    state: { get: async (ref: any) => state.get(key(ref), { isVersioned: true }), set: async (ref: any, value: unknown, how: any) => state.set(key(ref), value, how) },
    ui: { toast: (text: string) => seen.toasts.push(text), log: (text: string) => seen.logs.push(text), status: (text: string) => seen.lines.push(text),
      ask: async (question: string, how: any) => { seen.asked.push({ question, ...how }); return engine.answer(how.options) },
      panes: async () => [], open: async () => ({ isPlaced: false, reason: 'no room' }), close: async () => {} },
    agent: { list: async () => engine.agents }, tool: { list: async () => engine.tools.map(name => ({ name })), check: async () => ({ decision: engine.check }) },
    prompt: { submit: async ({ text }: Input) => { seen.prompts.push(text); return { text } } },
    command: { register: async (spec: Input) => { seen.commands.push(spec) }, run: async () => ({}) },
    config: { list: async () => [], set: async () => ({}) },
  })
  $.clock.every = () => ({ cancel: () => {} })
  $.env.set = async (name: string, value: string) => { seen.env[name] = value }
  $.process.hookEnv = async () => ({ CLAUDE_PID: '4242' })
  $.vcs.status = async () => ({ changes: engine.changes })

  /** Loads the mod, again as after an option changed. */
  const load = (now = options): void => {
    hooks = new Map()
    const on = (event: string, ...rest: any[]) => {
      const hook: Hook = { run: rest.pop(), matcher: rest[0] }
      hooks.set(event, [...hooks.get(event) ?? [], hook])
      return { catch: (caught: Hook['run']) => { hook.caught = caught } }
    }
    register(on as any, now as any)
  }
  /** Fires one event through the mod down to `core`, as Claude Code answers it. */
  const fire = async (event: string, e: Input, core: (e: Input) => any = async e => e, { by = 'engine' } = {}): Promise<any> => {
    const hook = hooks.get(event)?.find(({ matcher }) => fits(matcher, e))
    if (!hook) return core(e)
    let answer: Promise<any> | undefined
    const trace: Input[] = []
    const next: any = (sent: Input) => {
      next.called = true
      trace.push({ plugin: 'engine', received: sent })
      return answer ??= core(sent)
    }
    Object.assign(next, { origin: { plugin: by }, trace })
    try {
      return await hook.run($, e, next)
    } catch (error) {
      if (!hook.caught) throw error
      return hook.caught($, e, next)
    }
  }

  const step = async (e: Input, reply: Input = {}): Promise<Input> => {
    let sent: Input | undefined
    const run = async function* (e: Input) { sent = e; return { answer: 'ok', stopReason: 'end_turn', usage: { model: e.model, input_tokens: 10, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }, ...reply } }
    const hook = hooks.get('turn.step')![0]!
    const next: any = (e: Input) => { next.called = true; return run(e) }
    const event = { turnId: 't', index: 0, model: engine.model, effort: engine.effort, messageCount: count += 2, ...e }
    const drive = async (steps: AsyncGenerator<any, any>): Promise<any> => { for (;;) { const { done, value } = await steps.next(); if (done) return value } }
    const done = await drive(hook.run($, event, next)).catch(() => drive(hook.caught!($, event, next)))
    return { sent, done }
  }

  const tool = async (name: string, input: Input = {}, { agentId, by, text = 'ok', run = async () => {}, ...answer }: Input = {}) => {
    const done = await fire('tool.call', { tool: name, tool_use_id: `toolu_${++ids}`, ...input, ...(agentId ? { agentId } : {}) },
      async () => { await run(); return { result: {}, text, ...answer } }, { by })
    return { ...done, context: (done.context ?? []) as string[] }
  }

  /** One Agent call: its spawn, its run with `work`, and its answer. `runs` is the model it resolves to; a `background` one answers as it starts. */
  const agent = async (input: Input, { runs = (sent: Input) => sent.model ?? engine.model, work = async (_: string) => {}, from, background = false, reason = 'answer', fails, by,
    result = {}, workflow, kind = {} }: any = {}): Promise<Played> => {
    const [tool_use_id, id] = [`toolu_${++ids}`, `a${ids}`]
    const played: any = { sent: null, steps: [], id, context: [] }
    let ending: Promise<void> = Promise.resolve()
    const life = async (sent: Input): Promise<void> => {
      const row: Input = { id, type: sent.subagentType, status: 'running', taskStatus: 'running', startTime: ids, description: sent.description, usage: [] }
      engine.agents.push(row)
      await fire('turn.start', { text: sent.prompt, turnId: id, agentId: id })
      const model = runs(sent)
      const { sent: out } = await step({ agentId: id, model, effort: input.effort ?? engine.effort })
      if (out) played.steps.push(out)
      await work(id)
      Object.assign(row, { lastRequest: out && { model: out.model, effort: out.effort }, usage: [{ model: out?.model ?? model, input_tokens: 100, output_tokens: 10, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }], cost: { usd: 0.01 } })
      await fire('turn.complete', { agentId: id, turnId: id, reason, answer: 'done', durationMs: 1, isAborted: reason === 'aborted' })
      Object.assign(row, { status: 'completed', taskStatus: 'completed' })
    }
    const start = async (e: Input): Promise<Input> => {
      const { model: named, subagent_type = 'general-purpose', prompt = 'do it', description = 'a task' } = e
      await fire('agent.offer', { agent: subagent_type, description: 'x', source: 'built-in', provider: { plugin: 'engine' }, ...kind.offer }, async () => ({ isOffered: true }))
      const spawned = await fire('agent.spawn', { tool_use_id, prompt, description, subagentType: subagent_type, ...(named ? { model: named } : {}), parentModel: kind.parentModel ?? engine.model,
        ...(from ? { parentAgentId: from } : {}), background, fork: subagent_type === 'fork', provider: { plugin: 'engine' }, ...(workflow ? { workflow: { runId: 'wf_1', agentIndex: 1 } } : {}), ...kind.spawn },
      async sent => { played.sent = sent; return fails === 'spawn' ? { deny: 'refused below' } : { agentId: id } }, { by })
      if (spawned.deny !== undefined) return { isError: true, result: spawned.deny, text: spawned.deny }
      if (fails) return { isError: true, result: fails, text: fails }
      ending = life(played.sent)
      if (background) return { result: { status: 'async_launched', agentId: id, resolvedModel: runs(played.sent), ...result }, text: 'started' }
      await ending
      return { result: { status: 'completed', agentId: id, resolvedModel: runs(played.sent), ...result }, text: 'done' }
    }
    const done = workflow ? await start(input) : await fire('tool.call', { tool: 'Agent', tool_use_id, ...input, ...(from ? { agentId: from } : {}) }, start, { by })
    Object.assign(played, { context: done.context ?? [], deny: done.deny ?? (played.sent ? undefined : done.isError ? done.text : undefined), result: done, ending })
    if (background) await ending
    return played
  }

  const prompt = async (text: string, { kind = 'composer', drop = false, ...e }: Input = {}): Promise<string[]> => {
    const done = await fire('prompt.submit', { text, wait: false, origin: { kind }, ...e }, async sent => (drop ? { drop: 'no', kept: sent.context } : sent))
    return done.context ?? done.kept ?? []
  }
  /** One turn of the main conversation: a first request, what `body` does, and the end; what the Stop event answered. */
  const turn = async (body: () => Promise<unknown> = async () => {}, { text = 'go', reason = 'answer', stop = {} }: Input = {}): Promise<string[]> => {
    await fire('turn.start', { text, turnId: 't' })
    await step({})
    await body()
    const said = engine.guard ? {} : await fire('classic.Stop', { hook_event_name: 'Stop', stop_hook_active: false, background_tasks: [], ...stop }, async () => ({}))
    await fire('turn.complete', { turnId: 't', reason, answer: 'done', durationMs: 1, isAborted: false })
    engine.turns++
    return said.additionalContext ?? []
  }
  /** What the record holds once every write to it is done. */
  const book = async (): Promise<any> => {
    await new Promise(done => setTimeout(done, 5))
    return ((await state.get('model-router.book')) ?? {}) as Input
  }
  const day = async (): Promise<any> => world.store.get(`usage:${new Date().toISOString().slice(0, 10)}`)

  load()
  if (begin) await fire('session.start', { cwd: `${top}/repo`, surface: null, isInteractive })
  return { ...world, engine, seen, state, load, fire, step, tool, agent, prompt, turn, book, day }
}
