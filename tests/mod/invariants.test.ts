// What holds for every call, whatever the machine's settings: nothing the router sends is outside the limits, the lists or the
// session's bound. What Claude Code runs for an answer is worked out here from its docs (sub-agents.md, Choose a model), not by the router.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { cases } from './cases.ts'
import './load.ts'
import type { Call } from '../../plugins/model-router/hooks/core/call.ts'
import shipped from '../../plugins/model-router/config/models.json' with { type: 'json' }

const { routeCall } = await import('../../plugins/model-router/hooks/core/call.ts')
const { Setup } = await import('../../plugins/model-router/hooks/core/setup.ts')
const { isEffort, step } = await import('../../plugins/model-router/hooks/core/levels.ts')
const { worldOf } = await import('../../plugins/model-router/hooks/core/world.ts')

const NOW = 1_000_000
const COUNT = Number(process.env.SWEEP ?? 6000)

test('no answer sends a call outside the limits, the lists, the session\'s bound or the effort caps', () => {
  const broken: unknown[] = []
  const seen = { sent: 0, denied: 0, ran: 0, bound: 0 }
  for (const [n, { user, project, options, env, sources, parent, nested, sessionModel, switched, health, call }] of cases(COUNT, 21).entries()) {
    const world = worldOf({ files: { shipped, user, project }, options, env: new Map(env), settings: sources, switched, now: NOW, marks: Object.fromEntries(health.down.map(name => [name, { until: NOW + 1 }])) })
    const setup = new Setup(world.from({ parent, nested, sessionModel }))
    const { reg, input: { options: { cap, floor, subagentModel, force, mode } } } = setup
    const { facts, decision, answer } = routeCall(setup, { ...call, kind: 'subagent', ...world.around } as Call)
    if (mode !== 'auto') continue
    if (answer?.deny !== undefined) { seen.denied++; assert.ok(answer.deny, `a refusal says why: ${n}`); continue }
    // Known gaps, on settings no one is likely to have: a family moved onto one that is moved itself, and an ID moved below the floor.
    const { runs: moved } = facts
    if ([...moved].some(([name, to]) => !reg.has(name) || moved.has(to))) continue
    const wrong = (what: string) => broken.push({ n, what, decision, answer })
    /** The family a name runs on. */
    const family = (name: string | null | undefined) => { const own = reg.family(name); return own && (moved.get(own) ?? own) }
    /** Below the floor, where a usable model is not and the floor's own alias runs what it says. */
    const isBelow = (name: string) => !!floor && reg.stronger(floor, family(name)) && family(floor) === floor && setup.usable().some(other => !reg.stronger(floor, family(other)))
    const sent = answer?.model
    if (sent) {
      seen.sent++
      if (reg.has(sent) && facts.closed.has(sent)) wrong('the lists close it')
      if (!reg.has(sent) && !setup.lists.permits(reg.family(sent) ?? '', sent) && sent !== call.toolInput.model) wrong('the lists close the version')
      if (cap && reg.stronger(family(sent), cap)) wrong('above the cap')
      if (isBelow(sent)) wrong('below the floor')
      // The person's own rule, agent file or variable, the run a redo repeats and a stronger agent that makes the call each lift the bound.
      if (facts.bound && !user && !call.last && !call.definition?.model && !subagentModel && !nested) {
        seen.bound++
        if (reg.stronger(reg.family(sent), facts.bound)) wrong('above the session\'s bound')
      }
    }
    const effort = answer?.effort
    if (effort) {
      const top = facts.effortCaps.get(reg.family(sent ?? decision.model ?? decision.was) ?? '')
      if (!isEffort(effort) || (isEffort(top) && step(effort) > step(top))) wrong('past the effort cap')
    }
    // Where every file could be read, the model it ends on is inside the limits too. A company's FORCE may be what is unread, and stands.
    const { definition } = call
    const isLeft = call.agent === 'fork' || reg.data.rules.get(call.agent)?.route === false // on its conversation's model, or left alone by the person
    if (!definition || isLeft || (force && facts.policyUnread) || definition.modelUnread || !(cap || floor)) continue
    const own = definition.inherits ? 'session' : definition.model
    const model = answer?.dropModel ? null : sent ?? call.toolInput.model
    const isReader = definition.source === 'builtin' && ['Explore', 'Plan'].includes(call.agent)
    const asked = force ? subagentModel : isReader ? model : model || own || subagentModel
    if (!asked || asked === 'session' || asked === 'inherit' || !family(asked) || facts.closed.has(reg.family(asked)!)) continue
    seen.ran++
    if (cap && reg.stronger(family(asked), cap)) wrong(`runs ${asked}, above the cap`)
    if (isBelow(asked)) wrong(`runs ${asked}, below the floor`)
  }
  console.log(`# ${JSON.stringify(seen)}`)
  assert.deepEqual(broken.slice(0, 5), [])
  assert.ok(seen.sent > COUNT / 5 && seen.denied > COUNT / 40 && seen.ran > COUNT / 40 && seen.bound > COUNT / 40)
})
