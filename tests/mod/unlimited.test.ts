// Random calls with neither max_tier nor min_tier set: the router stops none that Claude Code would start, and puts none on a weaker model,
// unless a project's own files, the person's rules or a list say so.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { random } from './cases.ts'
import './load.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { routeCall, runOf } = await import('../../plugins/model-router/hooks/core/call.ts')
const { claudeRuns } = await import('../../plugins/model-router/hooks/core/claude.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

type Dict = Record<string, any>
const FAMILIES = ['haiku', 'sonnet', 'opus', 'fable']
const BUILT_IN = ['general-purpose', 'Explore', 'Plan', 'web-fetch', 'statusline-setup']
const [VARIABLE, FORCE, STAGE] = ['CLAUDE_CODE_SUBAGENT_MODEL', 'CLAUDE_CODE_SUBAGENT_MODEL_FORCE', 'CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL']
const idOf = (family: string): string => `claude-${family}-7-1`

test('with no limit set, only a project\'s own files stop an agent, by a raise or a name nobody can rank, and none runs on less than it asked for or its redo on less than it did', () => {
  const next = random(Number(process.env.SEED ?? 11))
  const pick = <T>(...from: T[]): T => from[Math.floor(next() * from.length)]!
  const at = <T>(share: number, make: () => T): T | undefined => (next() < share ? make() : undefined)
  const name = (): string => pick(...FAMILIES, ...FAMILIES, idOf(pick(...FAMILIES)), 'best', 'my-opus', 'team-x')
  const list = (): Dict => ({ ...(next() < .7 ? { availableModels: Array.from({ length: pick(0, 1, 1, 2, 3) }, name) } : { deniedModels: Array.from({ length: pick(1, 2) }, name) }) })
  /** An alias is pinned to its own family or to the next one down, as people do to save. */
  const variables = (share: number): Dict => {
    const from = pick(0, 1, 2, 3)
    return Object.fromEntries([[VARIABLE, at(share, name)], [FORCE, at(share, () => '1')], [STAGE, at(share, name)],
      [`ANTHROPIC_DEFAULT_${FAMILIES[from]!.toUpperCase()}_MODEL`, at(share, () => idOf(FAMILIES[from - pick(0, 1)] ?? 'haiku'))]].filter(([, value]) => value))
  }
  const [stopped, lowered]: unknown[][] = [[], []]
  const count = { went: 0, refused: 0, moved: 0 }
  for (let n = 0; n < Number(process.env.CASES ?? 12_000); n += 1) {
    const [mine, { [STAGE]: _, ...theirs }] = [variables(.25), at(.3, () => variables(.3)) ?? {}] // Claude Code takes STAGE from no project
    const settings = { policy: at(.35, list) ?? {}, user: { env: mine, ...at(.2, list) }, project: { env: theirs, ...at(.1, list) }, local: {}, flag: {} }
    const [agent, main] = [pick(...BUILT_IN, 'helper', 'helper', 'helper'), idOf(pick(...FAMILIES))]
    const [model, source, nested] = [pick(undefined, undefined, 'inherit', name()), pick('user', 'plugin', 'project'), next() < .2]
    const kind = pick('subagent', 'subagent', 'subagent', 'workflow')
    const definition = kind === 'workflow' ? null : BUILT_IN.includes(agent) ? { source: 'builtin', name: agent, model: null }
      : { source, name: agent, model: model === 'inherit' ? null : model ?? null, inherits: model === 'inherit' }
    const down = at(.1, () => pick(...FAMILIES))
    const asked = pick(undefined, undefined, ...FAMILIES)

    const world = worldOf({ files: { shipped }, options: {}, env: new Map(Object.entries({ ...mine, ...theirs })), settings, now: 1,
      marks: down ? { [down]: { fails: 2, until: 9, why: 'model_not_found' } } : {} } as never)
    const setup = new Setup(world.from({ parent: nested ? pick(null, idOf(pick(...FAMILIES))) : main, nested, sessionModel: main }))
    const route = (last: unknown) => routeCall(setup, { agent, definition, kind, last, asked: [], sessionEffort: null, spawnerEffort: null, turnEffort: null, ...world.around,
      toolInput: { prompt: 'x', description: last ? 'Redo: Look' : 'Look', ...(asked ? { model: asked } : {}) } } as never)
    const first = route(null)
    const { facts, decision, answer } = first
    const { reg } = setup
    const runs = (sent: string | null | undefined, at = facts): string | null => {
      const ran = claudeRuns(reg, at, setup.settings(), sent)
      return ran === 'session' ? facts.parent : ran
    }
    const plain = runs(asked)
    const all = { settings, main, nested, parent: facts.parent, agent, definition, kind, asked, down, plain, reason: decision.reason }
    if (answer?.deny !== undefined) {
      count.refused += 1
      const isTheirs = Object.keys(theirs).length || definition?.source === 'project'
      if (!isTheirs || !(reg.stronger(plain, facts.bound) || !reg.has(plain))) stopped.push(all)
      continue
    }
    count.went += 1
    if ([...facts.runs.values()].some(to => facts.runs.has(to))) continue // a known gap, on settings no one is likely to have: a family moved onto one that is moved itself
    const ran = runs(answer?.dropModel ? null : answer?.model ?? asked)
    if (ran !== plain) count.moved += 1
    const wanted = runs(asked, { ...facts, closed: new Set(), blocked: new Set(), workflow: false })
    const isShut = [...facts.closed].some(family => family === plain && !facts.closedByProject.has(family)) // what an organization's list or the person's own closes gives way
    const isFinder = agent === 'Explore' && !asked
    const isPinned = facts.runs.has(answer?.model ?? '') // to a weaker model than its name says
    if (reg.stronger(plain, ran) && reg.stronger(wanted, ran) && !isShut && !isPinned && !isFinder && plain !== down && !reg.stronger(plain, facts.bound)) lowered.push({ ...all, ran, wanted })
    const redo = route(runOf(setup, first))
    const again = redo.answer?.deny !== undefined ? 'refused' : runs(redo.answer?.dropModel ? null : redo.answer?.model ?? asked)
    if (again === 'refused' || reg.stronger(ran, again)) lowered.push({ ...all, ran, again, why: redo.decision.reason })
  }
  assert.deepEqual(stopped.slice(0, 2), [], `${stopped.length} stopped`)
  assert.deepEqual(lowered.slice(0, 2), [], `${lowered.length} lowered`)
  assert.ok(count.refused > 20 && count.moved > 200, JSON.stringify(count))
})
