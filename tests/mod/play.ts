// A session of Claude Code as the mod hears it: its events in the order Claude Code sends them (seen live on 2.1.357), over the machine
// of host.ts. A test plays prompts, tool calls and agents, and reads what reached Claude Code and Claude.
import { AsyncLocalStorage } from 'node:async_hooks'
import { execFileSync } from 'node:child_process'
import { host, moment, table, watched } from './host.ts'
import { register } from './load.ts'

const { dayOf } = await import('../../plugins/model-router/hooks/mod/storage.ts')

type Hook = { matcher: any; run: (...args: any[]) => any; caught?: (...args: any[]) => any }
type Input = Record<string, any>
export type Played = { sent: Input; steps: Input[]; id: string; context: string[]; deny?: string; result: Input; report: (how?: Input) => Promise<string[]> }

/** The agent whose event a hook answers: what the session says of its folder goes by that. */
const caller = new AsyncLocalStorage<string | undefined>()
const git = (at: string, ...args: string[]): string => execFileSync('git', ['-C', at, '-c', 'user.name=x', '-c', 'user.email=x@x', ...args], { encoding: 'utf8' })

const fits = (matcher: any, e: any): boolean => Object.entries(matcher ?? {}).every(([key, want]) =>
  (Array.isArray(want) ? want : [want]).some(one => (one instanceof RegExp ? typeof e[key] === 'string' && one.test(e[key]) : one && typeof one === 'object' ? fits(one, e[key] ?? {}) : e[key] === one)))

export async function play({ options = {}, model = 'claude-opus-5-6', effort = 'medium', guard = false, isInteractive = false, begin = true, ...machine }:
  Parameters<typeof host>[0] & { options?: Record<string, any>; model?: string; effort?: string; guard?: boolean; isInteractive?: boolean; begin?: boolean } = {}) {
  const world = host(machine)
  const { $, top } = world
  const { $: heard, rest } = watched($)
  const state = table()
  const seen = { toasts: [] as string[], logs: [] as string[], lines: [] as string[], asked: [] as Input[], prompts: [] as string[], commands: [] as Input[], stale: [] as string[], env: {} as Input, children: [] as string[][] }
  const engine = { model, effort, efforts: {} as Record<string, string>, agents: [] as Input[], tools: ['Agent', 'Read', 'Bash', 'Edit'], check: 'allow', guard, turns: 0, changes: [] as Input[], copies: new Map<string, string>(), messages: [] as Input[],
    agentType: undefined as string | undefined, answer: async (_: readonly string[]): Promise<string> => { throw new Error('dismissed') } }
  let [hooks, ids, count] = [new Map<string, Hook[]>(), 0, 2]
  const key = ({ plugin, key }: { plugin: string; key: string }): string => `${plugin}.${key}`
  Object.assign($.session, {
    surfaces: async () => (isInteractive ? ['terminal'] : []), model: async () => engine.model, cwd: async () => engine.copies.get(caller.getStore() ?? '') ?? $.session.root(), id: async () => 's1', turns: async () => engine.turns, usage: async () => ({ rateLimits: [] }),
    info: async () => ({ transcriptPath: '', platform: 'macos', agentType: engine.agentType }), messages: async () => engine.messages,
  })
  Object.assign($, {
    state: { get: async (ref: any) => state.get(key(ref), { isVersioned: true }), set: async (ref: any, value: unknown, how: any) => state.set(key(ref), value, how) },
    ui: { toast: (text: string) => seen.toasts.push(text), log: (text: string) => seen.logs.push(text), status: (text: string) => seen.lines.push(text), invalidate: (event: string) => { seen.stale.push(event) },
      ask: async (question: string, how: any) => { seen.asked.push({ question, ...how }); return engine.answer(how.options) },
      panes: async () => [], open: async () => ({ isPlaced: false, reason: 'no room' }), close: async () => {} },
    agent: { list: async () => engine.agents }, tool: { list: async () => engine.tools.map(name => ({ name })), check: async () => ({ decision: engine.check }) },
    prompt: { submit: async ({ text }: Input) => { seen.prompts.push(text); return { text } } },
    command: { register: async (spec: Input) => { seen.commands.push(spec) }, run: async () => ({}) },
    config: { list: async () => [{ key: 'model-router.session_check', value: 'ask', isLocked: false }], set: async () => ({}) },
  })
  $.clock.every = () => ({ cancel: () => {} })
  $.env.set = async (name: string, value: string) => { seen.env[name] = value }
  Object.assign($.process, {
    hookEnv: async () => ({ CLAUDE_PID: '4242' }), open: async ({ argv }: Input) => { seen.children.push(argv); return { token: String(seen.children.length) } },
    run: async (argv: string[]) => ({ exitCode: 0, stdout: argv.includes('log') ? execFileSync('git', argv.slice(1), { encoding: 'utf8' }) : '', stderr: '' }),
    read: async ({ token }: Input) => ({ stream: 'stdout', text: `900${token}\n` }),
  })
  const { detect } = $.vcs
  const isCopy = (path: string): boolean => [...engine.copies.values()].includes(path)
  $.vcs.detect = async (how: Input) => (isCopy(how.path) ? { vcs: 'git', root: how.path, mainRoot: `${top}/repo` } : detect(how))
  $.vcs.status = async ({ path }: Input) => ({ changes: isCopy(path)
    ? git(path, 'status', '--porcelain', '-z').split('\0').filter(Boolean).map(row => ({ path: row.slice(3), state: row.startsWith('??') ? 'untracked' : 'modified' })) : engine.changes })
  /** Gives an agent a worktree of its own at `at`, and runs git there. */
  const isolate = (id: string, at = `repo/.claude/worktrees/agent-${id}`) => {
    const path = `${top}/${at}`
    try { git(`${top}/repo`, 'rev-parse', 'HEAD') } catch { git(`${top}/repo`, 'commit', '-q', '--allow-empty', '-m', 'first') }
    git(`${top}/repo`, 'worktree', 'add', '-q', path)
    engine.copies.set(id, path)
    return { path, git: (...args: string[]) => git(path, ...args) }
  }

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
  const fire = async (event: string, e: Input, core: (e: Input) => any = async e => e, { by = 'engine', moved = (e: Input) => e } = {}): Promise<any> => {
    const hook = hooks.get(event)?.find(({ matcher }) => fits(matcher, e))
    if (!hook) return core(e)
    let answer: Promise<any> | undefined
    const trace: Input[] = []
    const next: any = (sent: Input) => {
      next.called = true
      trace.push({ plugin: 'engine', received: moved(sent) })
      return answer ??= core(sent)
    }
    Object.assign(next, { origin: { plugin: by }, trace })
    try {
      return await caller.run(e.agentId, () => hook.run(heard, e, next))
    } catch (error) {
      if (!hook.caught) throw error
      return hook.caught(heard, e, next)
    }
  }

  /** One request, which the hook hears; one that `isLate` ran out of its time, so its `.catch` is asked. Where a hook moves it to another
   *  model and leaves the effort as it was, it goes out at what `engine.efforts` has for that model. `waits` holds the reply back. */
  const step = async (e: Input, reply: Input = {}, { isLate = false, waits = async () => {} } = {}): Promise<Input> => {
    if (e.agentId === undefined && !engine.messages.length) await described('Agent')
    if (e.agentId === undefined) engine.messages.push({ role: 'assistant', text: 'ok', toolUses: [] })
    let sent: Input | undefined
    const run = (e: Input) => {
      let end = (_: Input): void => {}
      const result = new Promise<Input>(done => { end = done })
      const reply = async function* () { const done = await answer(e); yield { kind: 'engine' }; end(done); return done }
      return Object.assign(reply(), { result })
    }
    const answer = async (e: Input): Promise<Input> => {
      sent = e
      const [row, at] = [e.agentId === undefined ? undefined : engine.agents.find(({ id }) => id === e.agentId), Date.now()]
      await waits()
      const effort = e.model !== event.model && e.effort === event.effort ? engine.efforts[e.model] ?? e.effort : e.effort
      if (row) row.lastRequest = { at, model: e.model, effort } // listed once the reply begins
      return { answer: 'ok', stopReason: 'end_turn', usage: { model: e.model, input_tokens: 10, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }, ...reply }
    }
    const hook = hooks.get('turn.step')![0]!
    const next: any = (e: Input) => { next.called = true; return run(e) }
    const event = { turnId: 't', index: 0, model: engine.model, effort: engine.effort, messageCount: count += 2, ...e }
    const drive = async (steps: AsyncGenerator<any, any>): Promise<any> => { for (;;) { const { done, value } = await steps.next(); if (done) return value } }
    const done = await (isLate ? Promise.reject(new Error('timeout')) : drive(hook.run(heard, event, next))).catch(() => drive(hook.caught!(heard, event, next)))
    return { sent, done }
  }

  /** One tool call. A model's reply stands before each and after it, so it shares no millisecond with what comes before or next. */
  const tool = async (name: string, input: Input = {}, { agentId, by, text = 'ok', run = async () => {}, ...answer }: Input = {}) => {
    await moment()
    const done = await fire('tool.call', { tool: name, tool_use_id: `toolu_${++ids}`, ...input, ...(agentId ? { agentId } : {}) },
      async () => { await run(); return { result: {}, text, ...answer } }, { by })
    await moment()
    return { ...done, context: (done.context ?? []) as string[] }
  }

  /** One Agent call: its spawn, its run with `work`, and its answer. `runs` is the model it resolves to; a `background` one answers as it starts,
   *  also where it `fails` later, and its `report` is the prompt that comes once it ended. `moved` is what a later mod makes of the spawn. */
  const agent = async (input: Input, { runs = (sent: Input) => sent.model ?? engine.model, work = async (_: string) => {}, waits, from, background = false, fails, reason = fails ? 'error' : 'answer', by,
    result = {}, workflow, kind = {}, moved }: any = {}): Promise<Played> => {
    const [tool_use_id, id] = [`toolu_${++ids}`, `a${ids}`]
    const played: any = { sent: null, steps: [], id, context: [] }
    let ending: Promise<void> = Promise.resolve()
    const life = async (sent: Input): Promise<void> => {
      const row: Input = { id, type: sent.subagentType, status: 'running', taskStatus: 'running', startTime: ids, description: sent.description, usage: [] }
      // Claude Code lists no workflow's agent, and drops one Claude waited for once its report is in.
      if (!workflow) engine.agents.push(row)
      await fire('turn.start', { text: sent.prompt, turnId: id, agentId: id })
      const model = runs(sent)
      const { sent: out } = await step({ agentId: id, model, effort: input.effort ?? engine.effort }, {}, { waits })
      if (out) played.steps.push(out)
      await work(id)
      const usage = { model: out?.model ?? model, input_tokens: 100, output_tokens: 10, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
      Object.assign(row, { usage: [usage], cost: { usd: 0.01 } })
      if (!workflow) await fire('agent.report', { agentId: id, subagentType: sent.subagentType, status: { answer: 'completed', aborted: 'stopped' }[reason as string] ?? 'failed', text: 'done' }, async e => ({ text: e.text }))
      if (!background) engine.agents = engine.agents.filter(one => one !== row)
      await fire('turn.complete', { agentId: id, turnId: id, reason, answer: 'done', durationMs: 1, isAborted: reason === 'aborted', usage })
      Object.assign(row, { status: 'completed', taskStatus: 'completed' })
    }
    const start = async (e: Input): Promise<Input> => {
      const { model: named, subagent_type = 'general-purpose', prompt = 'do it', description = 'a task' } = e
      await fire('agent.offer', { agent: subagent_type, description: 'x', source: 'built-in', provider: { plugin: 'engine' }, ...kind.offer }, async () => ({ isOffered: true }))
      const spawned = await fire('agent.spawn', { tool_use_id, prompt, description, subagentType: subagent_type, ...(named ? { model: named } : {}), parentModel: kind.parentModel ?? engine.model,
        ...(from ? { parentAgentId: from } : {}), background, fork: subagent_type === 'fork', provider: { plugin: 'engine' }, ...(workflow ? { workflow: { runId: 'wf_1', agentIndex: 1 } } : {}), ...kind.spawn },
      async sent => { played.sent = sent; return fails === 'spawn' ? { deny: 'refused below' } : { agentId: id } }, { by, ...(moved ? { moved } : {}) })
      if (spawned.deny !== undefined) return { isError: true, result: spawned.deny, text: spawned.deny }
      if (fails && !background) return { isError: true, result: fails, text: fails }
      ending = life(played.sent)
      if (background) return { result: { status: 'async_launched', agentId: id, resolvedModel: runs(played.sent), ...result }, text: 'started' }
      await ending
      return { result: { status: 'completed', agentId: id, resolvedModel: runs(played.sent), ...result }, text: 'done' }
    }
    const done = workflow ? await start(input) : await fire('tool.call', { tool: 'Agent', tool_use_id, ...input, ...(from ? { agentId: from } : {}) }, start, { by })
    Object.assign(played, { context: done.context ?? [], deny: done.deny ?? (played.sent ? undefined : done.isError ? done.text : undefined), result: done, ending,
      report: (how: Input = {}) => prompt(`<task-notification>\n<task-id>${id}</task-id>\n<tool-use-id>${tool_use_id}</tool-use-id>\n<output-file>/tmp/${id}.output</output-file>\n<status>${fails ? 'failed' : 'completed'}</status>\n`
        + `<summary>Agent "${input.description ?? 'a task'}" ${fails ? `failed: ${fails}` : 'finished'}</summary>\n${fails ? '' : '<result>done</result>\n'}</task-notification>`, { kind: 'task-notification', ...how }) })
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
  /** A tool's description as Claude reads it. */
  const described = async (tool: string): Promise<string> => (await fire('tool.describe', { tool }, async () => ({ description: `What ${tool} does.` }))).description
  /** What the record holds once every write to it is done. */
  const book = async (): Promise<any> => {
    await rest()
    return ((await state.get('model-router.book')) ?? {}) as Input
  }
  const day = async (): Promise<any> => world.store.get(`usage:${dayOf(Date.now())}`)

  load()
  if (begin) await fire('session.start', { cwd: `${top}/repo`, surface: null, isInteractive })
  return { ...world, rest, engine, isolate, seen, state, load, fire, step, tool, agent, prompt, turn, described, book, day }
}
