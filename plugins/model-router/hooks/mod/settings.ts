// What Claude Code's settings name a model for and no `turn.step` hears: a hook of type `agent` or `prompt`, and the advisor.
import type { EngineInterface, Settings } from 'claude-code'
import type { Layer } from '../core/lists'
import { hookNotice, isAbove, notices } from '../core/notes'
import { lateText } from '../core/report'
import { Setup } from '../core/setup'
import { closedStep, holdStep } from '../core/steps'
import { truthy } from '../core/text'
import { load, look, takeSession } from './live'
import type { Live, Look } from './live'
import { capOf, capSet } from './requests'
import { inLine, inSettings, isInherited } from './searches'

type Layers = readonly { source: string; settings: Settings }[]
type Hook = { type?: unknown; model?: unknown }
type Group = { hooks: Hook[] }
/** Of the two kinds of setting, those that something holds for. */
type Named = { hooks: boolean; advisor: boolean }
const NONE: Named = { hooks: false, advisor: false }
/** What the last merge of the settings doesn't fit any more since the routing was turned on or off, in words. */
export function lateNow({ merged: { isAsked, over, held }, isTerminal }: Live, isOn: boolean): string[] {
  const isLate = (kind: keyof Named): boolean => isAsked && (isOn ? over[kind] && !held[kind] : held[kind])
  const late = [isLate('hooks') && "a hook's model", isLate('advisor') && !isTerminal && "a project's advisor"].filter(one => one !== false)
  return late.length ? [lateText(isOn, late)] : []
}

/** What the last merge of the settings came to. `isAsked`: Claude Code asks this mod about them, which it doesn't where the built-in guard is on. */
export type Merged = {
  isAsked: boolean
  over: Named // what names a model above the cap that the person set and can be held, whether or not it is now
  held: Named // what of it Claude Code runs on this mod's answer for
  left: string[] // the models of hooks that stay above it, since none inside is sure to run
  pinned: string[] // those that managed settings name
}
export const nothingMerged = (): Merged => ({ isAsked: false, over: NONE, held: NONE, left: [], pinned: [] })

const names = ({ type, model }: Hook): boolean => (type === 'agent' || type === 'prompt') && typeof model === 'string'
const groupsOf = (hooks: unknown): Group[] => Object.values((hooks ?? {}) as Record<string, Group[]>).flat()

/** The advisor that a project's settings give or gave, null where the person or managed settings name the one that runs, also where the project names the
 *  same. Claude Code names an advisor that runs among a flag's settings, and there it stays once the project's file names none, so the merged value tells
 *  whose it is. */
function theirAdvisor(from: (source: string) => Settings, { advisorModel }: Settings, taken: string | null | undefined): string | null {
  if (typeof advisorModel !== 'string' || from('policy').advisorModel !== undefined || from('user').advisorModel === advisorModel) return null
  return taken === advisorModel || (from('local').advisorModel ?? from('project').advisorModel) === advisorModel ? advisorModel : null
}

/** The settings without `availableModels`, which Claude Code holds no hook to, while it does hold them to `deniedModels` (measured on 2.1.358). */
const unlisted = ({ allow: _, ...rest }: Layer): Layer => rest

/** What each model above the cap is to be, by the hook's type, null where nothing inside is sure to run. A hook of type `prompt` sends the name as it
 *  stands, and with none it can run on the session's model (measured on 2.1.355 and 2.1.358), so it needs an ID. */
async function insideOf($: EngineInterface, live: Live): Promise<{ isVast: boolean; inside: (model: string, type?: unknown) => { isOver: boolean; to: string | null } }> {
  const { setup: found, world } = await look($, live)
  if (world.theirs.vast) return { isVast: true, inside: () => ({ isOver: true, to: null }) }
  const { options, layers, files } = found.input
  const open = Object.fromEntries(Object.entries(layers).map(([source, layer]) => [source, unlisted(layer)]))
  const setup = new Setup({ ...found.input, layers: open, files: files.map(unlisted), options: { ...options, floor: null } }) // min_tier holds agents alone
  const held = (model: string) => holdStep(setup, { ...world, around: { ...world.around, unread: [] } }, { model, first: null, sent: null, again: false })
  const inside = (model: string, type: unknown = 'agent'): { isOver: boolean; to: string | null } => {
    const hold = held(model)
    if (!hold) return { isOver: false, to: model }
    const to = 'model' in hold ? hold.model : null
    if (type === 'agent' || !to) return { isOver: true, to }
    const known = [to, ...['opus', 'sonnet', 'haiku'].filter(name => !held(name))].flatMap(name => [name, setup.runsAs(name), setup.input.health.ranAs(name)])
    return { isOver: true, to: known.find(id => !!id && /\d/.test(id) && !held(id)) ?? null }
  }
  return { isVast: false, inside }
}

/** The settings as Claude Code is to use them under `max_tier`: a hook that starts a request of its own on a stronger model runs inside it, and a
 *  project's advisor gives way to the person's own, or to none. What managed settings say stays, and so does the person's advisor. Where anything
 *  fails they stay as they came. */
export async function heldSettings($: EngineInterface, live: Live, layers: Layers, value: Settings): Promise<Settings> {
  const isFirst = !live.merged.isAsked
  live.merged = { ...nothingMerged(), isAsked: true }
  const cap = capSet(live)
  if (!cap) return value
  // A new load reads what the last one noted. Where the session opened before Claude Code asked, the variable has done its work.
  if (isFirst) await (live.loading ?? takeSession($, live))
  if (isFirst && live.advisor === undefined) await noted($, live).then(({ model }) => { live.advisor = model }, () => {})
  else if (isFirst && !live.isTerminal) await holdAdvisor($, live)
  try {
    const from = (source: string): Settings => layers.find(one => one.source === source)?.settings ?? {}
    const advisor = theirAdvisor(from, value, live.advisor)
    if (advisor !== null) take(live, advisor, model => !!closedStep(model, cap, null))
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
    const { isVast, inside } = await insideOf($, live)
    const kept: string[] = []
    const isPinned = (group: Group): boolean => policy.some(one => JSON.stringify(one) === JSON.stringify(group))
    // Where a project's file holds too much to work through, no name is sure to stay inside, so no hook runs that names one.
    const lowered = (hook: Hook): Hook[] => {
      if (!names(hook)) return [hook]
      if (isVast) return []
      const { isOver, to } = inside(String(hook.model), hook.type)
      if (isOver && !to) kept.push(String(hook.model))
      return [isOver && to ? { ...hook, model: to } : hook]
    }
    const held = value.hooks && Object.fromEntries(Object.entries(value.hooks as Record<string, Group[]>).map(([event, groups]) =>
      [event, groups.map(group => (isPinned(group) ? group : { ...group, hooks: group.hooks.flatMap(lowered) }))]))
    const { advisorModel, ...rest } = value
    const isOut = advisor !== null && inside(advisor).isOver
    const own = isOut ? from('user').advisorModel : advisorModel
    const isLowered = JSON.stringify(held) !== JSON.stringify(value.hooks)
    const [found, isOn] = [{ hooks: isLowered, advisor: isOut }, !!capOf(live)]
    live.merged = { isAsked: true, over: found, held: isOn ? found : NONE, left: kept, pinned }
    return isOn && (isLowered || isOut) ? { ...rest, ...(held ? { hooks: held } : {}), ...(own === undefined ? {} : { advisorModel: own }) } as Settings : value
  } catch {
    return value
  }
}

/** What the person is told of the hooks that stay above their `max_tier`. */
const unheldHooks = (live: Live, setup: Setup): string[] => hookNotice(setup, "your settings or the project's", live.merged.left)

/** Claude Code goes on with an advisor whatever the files say later: in a terminal with the one it started with, elsewhere with one that came later
 *  too (measured on 2.1.355 and 2.1.358). Where a project named several, one above the limit counts. */
function take(live: Live, named: string | undefined, isOver: (model: string) => boolean): void {
  if (live.isTerminal && live.advisor !== undefined) return
  const all = [live.advisor, named].filter(one => !!one) as string[]
  live.advisor = all.find(isOver) ?? all[0] ?? null
}

/** What this process noted of a project's advisor: its model, and whether the variable that turns it off is this mod's. The note is a variable too, to
 *  last as long as that one and as the advisor do: over /clear, a resume and a reload of the mod. One that another process wrote tells nothing. */
async function noted($: EngineInterface, live: Live): Promise<{ note: string; isOurs: boolean; model?: string; isOther?: boolean }> {
  const note = await $.env.get('MODEL_ROUTER_ADVISOR') ?? ''
  const [, pid, turned, model = '-'] = /^(\d+) (on|off) (\S+)$/.exec(note) ?? []
  const isOurs = turned === 'off'
  if (!pid) return { note, isOurs }
  const own = await ownId($, live)
  return pid === own ? { note, isOurs, ...(model === '-' ? {} : { model }) } : { note, isOurs: false, ...(own ? { isOther: true } : {}) }
}

/** The ID of this process, null where it couldn't be read yet. */
export async function ownId($: EngineInterface, live: Live): Promise<string | null> {
  return live.pid ??= await $.process.hookEnv().then(({ CLAUDE_PID }) => CLAUDE_PID || null, () => null)
}

/** Takes the variable away again, for what stands in the settings. One that somebody set since stays. */
async function letAdvisor($: EngineInterface, live: Live): Promise<void> {
  const { says } = await inSettings($, live, 'CLAUDE_CODE_DISABLE_ADVISOR_TOOL').catch(() => ({ says: undefined }))
  if (await $.env.get('CLAUDE_CODE_DISABLE_ADVISOR_TOOL') === '1') await $.env.set('CLAUDE_CODE_DISABLE_ADVISOR_TOOL', says)
}

/** A `claude` that a shell command starts inherits the variable and the note of the one that started it, and drops both. */
async function dropInherited($: EngineInterface, live: Live, note: string): Promise<void> {
  if (/^\d+ off /.test(note) && await isInherited($, live, 'MODEL_ROUTER_ADVISOR')) await letAdvisor($, live)
  await $.env.set('MODEL_ROUTER_ADVISOR', undefined)
}

/** Whose variable turns the advisor off where it has to be: this mod's or one that the person set. Null where it isn't turned off so. */
type Off = 'ours' | 'theirs' | null

/** Holds the advisor that a project's settings name, as they stand. Where one of its files holds too much to work through, that may run any name on another model. */
export async function holdTheirs($: EngineInterface, live: Live, { setup, world: { theirs: { advisor, vast } } }: Look): Promise<Off> {
  return holdAdvisor($, live, advisor?.model, model => !!vast || isAbove(setup, model))
}

/** What the person is told of the variables and the project's settings that move a model past what the router holds, as a session opens with the routing on or
 *  as they turn it on. `off` is what `holdTheirs` said. Nothing is said of an advisor that they turned off themselves, nor of one that the next merge of the
 *  settings leaves out, which the answer to /model-router on tells. */
export function theirNotices(live: Live, { setup, world: { theirs } }: Look, off: Off): string[] {
  const { isAsked, over, held } = live.merged
  const { session, advisor, ...rest } = theirs
  const isTold = off === 'ours' || (!off && !(over.advisor && !held.advisor))
  // The session of a teammate in a pane is held.
  return [...notices(setup, { ...rest, ...(session && !live.mate ? { session } : {}), ...(advisor && isTold ? { advisor } : {}) }, { steps: true, hooks: isAsked, advisor: off ? 'off' : isAsked ? 'out' : null }), ...unheldHooks(live, setup)]
}

/** Turns a project's advisor off by a variable that Claude Code reads at each request, since a terminal takes the advisor from the settings files and may ask
 *  no mod about it. One that the person set stays. `named` is the project's as the files stand now, and with no `isOver` nothing is held. */
export async function holdAdvisor($: EngineInterface, live: Live, named?: string, isOver: (model: string) => boolean = () => false): Promise<Off> {
  return inLine(live, async () => {
    const { note, isOurs: isNoted, model, isOther } = await noted($, live)
    const isOurs = isNoted || !!live.isUnnoted
    if (isOther) await dropInherited($, live, note)
    if (model) live.advisor ??= model
    take(live, named, isOver)
    const { advisor } = live
    const isOut = !!advisor && isOver(advisor) && (live.isTerminal || !live.merged.isAsked) && !!capOf(live)
    const isOff = isOut && truthy(await $.env.get('CLAUDE_CODE_DISABLE_ADVISOR_TOOL'))
    const isNowOurs = isOut && (isOurs || !isOff)
    if (!isOut && isOurs) await letAdvisor($, live)
    const off = !isOut ? null : isNowOurs ? 'ours' : 'theirs'
    if (!isOurs && !isNowOurs && !(advisor && capSet(live))) return off
    const own = await ownId($, live)
    const now = own ? `${own} ${isNowOurs ? 'off' : 'on'} ${advisor && /^\S{1,200}$/.test(advisor) ? advisor : '-'}` : note
    // The note comes first, so that a load of the mod that ends between the two leaves nothing unnoted.
    if (now !== note) await $.env.set('MODEL_ROUTER_ADVISOR', now)
    live.isUnnoted = !own && isNowOurs
    if (!isOut || isOff || !('deny' in await $.env.set('CLAUDE_CODE_DISABLE_ADVISOR_TOOL', '1'))) return off
    live.isUnnoted = false
    if (now !== note) await $.env.set('MODEL_ROUTER_ADVISOR', isOther ? undefined : note || undefined)
    return null
  }).catch(() => null)
}
