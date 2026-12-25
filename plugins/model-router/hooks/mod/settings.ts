// What Claude Code's settings name a model for and no `turn.step` hears: a hook of type `agent` or `prompt`, and the advisor.
import type { EngineInterface, Settings } from 'claude-code'
import { Setup } from '../core/setup'
import { closedStep, holdStep } from '../core/steps'
import { load, look } from './live'
import type { Live } from './live'
import { capOf, capSet } from './requests'

const OFF = { plugin: 'model-router', key: 'advisor' } as const

type Layers = readonly { source: string; settings: Settings }[]
type Hook = { type?: unknown; model?: unknown }
type Group = { hooks: Hook[] }
/** Of the two kinds of setting, those that something holds for. */
export type Named = { hooks: boolean; advisor: boolean }
const NONE: Named = { hooks: false, advisor: false }
/** What the last merge of the settings came to. `isAsked`: Claude Code asks this mod about them, which it doesn't where the built-in guard is on. */
export type Merged = {
  isAsked: boolean
  over: Named // what names a model above the cap that the person set, whether or not it holds now
  held: Named // what of it Claude Code runs on this mod's answer for
  left: string[] // the models of hooks that stay above it, since none inside is sure to run
  pinned: string[] // those that managed settings name
}
export const nothingMerged = (): Merged => ({ isAsked: false, over: NONE, held: NONE, left: [], pinned: [] })

const names = ({ type, model }: Hook): boolean => (type === 'agent' || type === 'prompt') && typeof model === 'string'
const groupsOf = (hooks: unknown): Group[] => Object.values((hooks ?? {}) as Record<string, Group[]>).flat()

/** The advisor that a project's settings give, null where the person or managed settings name the one that runs. Claude Code takes it as the session
 *  starts and names it among a flag's settings from then on, so the merged value tells whose it is. */
function theirAdvisor(from: (source: string) => Settings, { advisorModel }: Settings): string | null {
  const theirs = from('local').advisorModel ?? from('project').advisorModel
  return typeof theirs === 'string' && theirs === advisorModel && from('policy').advisorModel === undefined ? theirs : null
}

/** What each model above the cap is to be, by the hook's type, null where nothing inside is sure to run. A hook of type `prompt` sends the name as it
 *  stands, and with none it can run on the session's model (measured on 2.1.355 and 2.1.358), so it needs an ID. */
async function insideOf($: EngineInterface, live: Live): Promise<(model: string, type?: unknown) => { isOver: boolean; to: string | null }> {
  const { setup: found, world } = await look($, live)
  const setup = new Setup({ ...found.input, options: { ...found.input.options, floor: null } }) // min_tier holds agents alone
  const held = (model: string) => holdStep(setup, world, { model, first: null, sent: null, again: false })
  return (model, type = 'agent') => {
    const hold = held(model)
    if (!hold) return { isOver: false, to: model }
    const to = 'model' in hold ? hold.model : null
    if (type === 'agent' || !to) return { isOver: true, to }
    const known = [to, ...['opus', 'sonnet', 'haiku'].filter(name => !held(name))].flatMap(name => [name, setup.runsAs(name), setup.input.health.ranAs(name)])
    return { isOver: true, to: known.find(id => !!id && /\d/.test(id) && !held(id)) ?? null }
  }
}

/** The settings as Claude Code is to use them under `max_tier`: a hook that starts a request of its own on a stronger model runs inside it, and a
 *  project's advisor gives way to the person's own, or to none. What managed settings say stays, and so does the person's advisor. Where anything
 *  fails they stay as they came. */
export async function heldSettings($: EngineInterface, live: Live, layers: Layers, value: Settings): Promise<Settings> {
  const isFirst = !live.merged.isAsked
  live.merged = { ...nothingMerged(), isAsked: true }
  const cap = capSet(live)
  if (!cap) return value
  if (isFirst && !live.isTerminal) await holdAdvisor($, live, false) // where the session opened before Claude Code asked
  try {
    const from = (source: string): Settings => layers.find(one => one.source === source)?.settings ?? {}
    const advisor = theirAdvisor(from, value)
    const asked = groupsOf(value.hooks).flatMap(({ hooks }) => hooks).filter(names).map(({ model }) => String(model))
    if (!asked.length && advisor === null) return value
    // By the names alone, which holds where nothing more can be read.
    const over = asked.filter(model => closedStep(model, cap, null))
    const policy = groupsOf(from('policy').hooks)
    const pinned = policy.flatMap(({ hooks }) => hooks).filter(names).map(({ model }) => String(model))
    const left = over.filter(model => !pinned.includes(model))
    live.merged = { isAsked: true, over: { hooks: left.length > 0, advisor: advisor !== null && !!closedStep(advisor, cap, null) }, held: NONE, left, pinned }
    // A reload of the mod asks before anything else read the record.
    await load($, live)
    if (!capOf(live)) {
      live.merged.left = []
      return value
    }
    const inside = await insideOf($, live)
    const kept: string[] = []
    const isPinned = (group: Group): boolean => policy.some(one => JSON.stringify(one) === JSON.stringify(group))
    const lowered = (hook: Hook): Hook => {
      if (!names(hook)) return hook
      const { isOver, to } = inside(String(hook.model), hook.type)
      if (isOver && !to) kept.push(String(hook.model))
      return isOver && to ? { ...hook, model: to } : hook
    }
    const held = value.hooks && Object.fromEntries(Object.entries(value.hooks as Record<string, Group[]>).map(([event, groups]) =>
      [event, groups.map(group => (isPinned(group) ? group : { ...group, hooks: group.hooks.map(lowered) }))]))
    const { advisorModel, ...rest } = value
    const isOut = advisor !== null && inside(advisor).isOver
    const own = isOut ? from('user').advisorModel : advisorModel
    const isLowered = JSON.stringify(held) !== JSON.stringify(value.hooks)
    live.merged = { isAsked: true, over: { hooks: isLowered || kept.length > 0, advisor: isOut }, held: { hooks: isLowered, advisor: isOut }, left: kept, pinned }
    return isLowered || isOut ? { ...rest, ...(held ? { hooks: held } : {}), ...(own === undefined ? {} : { advisorModel: own }) } as Settings : value
  } catch {
    return value
  }
}

/** A session in a terminal takes the advisor from the settings files before it asks a mod about them, and where the built-in guard is on Claude Code
 *  asks none. There a variable that it reads at each request turns a project's advisor off, and on again once nothing holds it. Whether it is off so.
 *  One that the person set stays. */
export async function holdAdvisor($: EngineInterface, live: Live, isAbove: boolean): Promise<boolean> {
  try {
    const { value: isOurs } = await $.state.get(OFF)
    const isOut = isAbove && (live.isTerminal || !live.merged.isAsked) && !!capOf(live)
    if (!isOut === !isOurs) return isOut
    if (isOut && await $.env.get('CLAUDE_CODE_DISABLE_ADVISOR_TOOL')) return true
    if ('deny' in await $.env.set('CLAUDE_CODE_DISABLE_ADVISOR_TOOL', isOut ? '1' : undefined)) return false
    await $.state.set(OFF, isOut)
    return isOut
  } catch {
    return false
  }
}
