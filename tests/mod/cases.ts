// Random calls on random machines, the same ones for the same seed: what each settings source, variable, option and override file holds,
// the conversation the call comes from, and the call.

type Dict = Record<string, any>
export type Case = {
  user: unknown; project: unknown // the two model-router.json files, null where there is none
  options: Dict
  env: [string, string][]
  sources: Dict // each settings source
  pins: [string, string][]; ownPins: [string, string][] // the alias variables, and those of them no project's settings set
  parent: string | null; nested: boolean; sessionModel: string | null
  switched: string | null
  health: { down: string[] }
  call: Dict
}

const NAMES = ['haiku', 'sonnet', 'opus', 'fable']
const EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max']
const LEVELS = ['lookup', 'standard', 'complex', 'hardest', 'frontier']
const IDS = ['claude-opus-5-6', 'claude-opus-4-5-20251101', 'claude-sonnet-5-6', 'claude-sonnet-4-5', 'claude-haiku-5-5', 'claude-haiku-4-5-20251001',
  'claude-fable-5-2', 'claude-mythos-5-2', 'claude-opus-5-6[1m]', 'us.anthropic.claude-opus-5-6', 'anthropic.claude-sonnet-5', 'claude-opus-4-5@20251101']
const OTHERS = ['gpt-5', 'my-deployment', 'team-opus-prod', 'best', 'opusplan', 'default', 'inherit', 'Opus', ' sonnet ', 'mythos', 'claude-', 'bad name!']
const AGENTS = ['general-purpose', 'general-purpose', 'worker', 'worker', 'code-reviewer', 'Explore', 'Plan', 'fork', 'web-fetch',
  'model-router:implementer', 'model-router:reviewer', 'model-router:architect']
const PINS = ['CLAUDE_CODE_SUBAGENT_MODEL', 'CLAUDE_CODE_SUBAGENT_EFFORT', 'CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL', 'CLAUDE_CODE_EFFORT_LEVEL', 'CLAUDE_CODE_SUBAGENT_MODEL_FORCE']

/** Numbers from 0 up to 1, by the mulberry32 generator. */
function random(seed: number): () => number {
  let state = seed >>> 0
  return () => {
    state = (state + 0x6d2b79f5) >>> 0
    let mixed = Math.imul(state ^ (state >>> 15), state | 1)
    mixed ^= mixed + Math.imul(mixed ^ (mixed >>> 7), mixed | 61)
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 2 ** 32
  }
}

export function cases(count: number, seed: number): Case[] {
  const next = random(seed)
  const chance = (p: number): boolean => next() < p
  const one = <T>(pool: readonly T[]): T => pool[Math.floor(next() * pool.length)]!
  const some = <T>(p: number, make: () => T): T | null => (chance(p) ? make() : null)
  const several = <T>(pool: readonly T[], most: number): T[] => pool.filter(() => chance(most / pool.length))
  /** The keys whose chance came up. */
  const maybe = (p: number, made: Dict): Dict => Object.fromEntries(Object.entries(made).filter(() => chance(p)))
  const model = (): string => one([...NAMES, ...NAMES, ...NAMES, ...IDS, ...OTHERS])
  const spec = (): Dict => ({ needs: one([1, 2, 3, 4]), effort: one(EFFORTS) })
  const rule = (): unknown => one([{ model: model() }, { level: one(LEVELS) }, { route: false }, { model: model(), level: one(LEVELS) }, 'x'])

  const file = (agent: string): unknown => (chance(0.05) ? one([[], 'x', null]) : maybe(0.4, {
    agents: { [agent]: rule(), ...(chance(0.3) ? { Explore: rule() } : {}) },
    levels: { [one(LEVELS)]: spec(), ...(chance(0.1) ? { standard: { needs: '2' } } : {}) },
    models: { titan: { strength: one([2.5, 3, 5]), cost: one([1, 3]), twins: ['gpt-5'] }, ...(chance(0.2) ? { opus: { strength: one([1, 5]) } } : {}) },
    aliases: { best: one(NAMES) }, unnamed: spec(),
  }))
  const level = (): unknown => one([...EFFORTS, 'turbo', 3])
  const listed = (most: number): unknown[] => (chance(0.97) ? Array.from({ length: Math.floor(next() * (most + 1)) }, model) : [5, null, 'opus'])
  const settings = (source: string): unknown => (chance(0.01) ? one([null, 5]) : {
    ...(chance(0.22) ? { availableModels: chance(0.96) ? listed(5) : 'opus' } : {}),
    ...(chance(source === 'policy' ? 0.3 : 0.05) ? { deniedModels: listed(3) } : {}),
    ...maybe(0.1, { availableModelsMatch: one(['exact', 'prefix']), maxEffortLevel: level(), effortLevel: level(), lockedEffortLevel: level() }),
    ...maybe(0.12, { modelOverrides: { [one(IDS)]: one([...IDS, 'my-deployment', 'gpt-5']) }, modelSettings: { [model()]: one<unknown>([{ maxEffortLevel: level() }, 5]) } }),
  })
  const definition = (agent: string): Dict | null => {
    if (['general-purpose', 'Explore', 'Plan', 'fork', 'web-fetch'].includes(agent)) return { source: 'builtin', name: agent, model: null }
    if (chance(0.08)) return null
    const named = some(0.55, model)
    return { source: agent.startsWith('model-router:') ? 'plugin' : one(['user', 'project']), name: agent, model: named, inherits: !named && chance(0.3), effort: some(0.3, () => one(EFFORTS)),
      tools: some(0.4, () => one([['Read'], ['Read', 'Edit'], ['Bash(git:*)'], ['*']])), disallowed: some(0.15, () => ['Edit', 'Write']), memory: some(0.08, () => 'project'), modelUnread: chance(0.06) }
  }

  return Array.from({ length: count }, () => {
    const agent = one(AGENTS)
    const nested = chance(0.3)
    const pins = some(0.3, () => several(NAMES, 1.3).map(name => [name, one([...IDS, 'my-deployment', ...NAMES])] as [string, string])) ?? []
    const limits = { max_tier: one([...NAMES, 'none', ' Opus ']), min_tier: one([...NAMES, 'none']), routing_mode: one(['off', 'auto', 'auto', 'x']),
      delegation: one(['on', 'off', 'x']), verify_gate: one(['false', 'true']), session_family: one(NAMES) }
    const variables = { [PINS[0]!]: model(), [PINS[1]!]: one(EFFORTS), [PINS[2]!]: model(), [PINS[3]!]: one([...EFFORTS, 'auto']), [PINS[4]!]: one(['1', '0']) }
    const sources = Object.fromEntries((chance(0.8) ? ['policy', 'user', 'project', 'local'] : []).map(source => [source, settings(source)]))
    return {
      user: some(0.3, () => file(agent)), project: some(0.3, () => file(agent)), options: maybe(0.25, limits),
      env: Object.entries({ ...maybe(0.1, variables), ...Object.fromEntries(pins.map(([name, value]) => [`ANTHROPIC_DEFAULT_${name.toUpperCase()}_MODEL`, value])) }) as [string, string][],
      sources, pins, ownPins: pins.filter(() => chance(0.6)), parent: some(0.8, () => one([...IDS, 'gpt-5', 'opus'])), nested, sessionModel: some(0.9, () => one([...IDS, 'gpt-5'])),
      switched: one([null, null, null, 'off', 'auto']), health: { down: several([...NAMES, ...IDS], 0.5) },
      call: {
        agent, definition: definition(agent),
        toolInput: { prompt: 'x', description: `${chance(0.25) ? one(['Redo: ', 'redo:redo: ', ' REDO:']) : ''}Fix the bug`, ...maybe(0.35, { model: model(), effort: one(EFFORTS) }) },
        sessionEffort: some(0.3, () => one(EFFORTS)), spawnerEffort: nested ? some(0.3, () => one(EFFORTS)) : null, turnEffort: some(0.06, () => one(EFFORTS)), asked: some(0.12, () => one(NAMES)),
        last: some(0.3, () => ({ level: one([...LEVELS, null]), model: one(NAMES), effort: one([...EFFORTS, null]) })),
      },
    }
  })
}
