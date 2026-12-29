// Which look the pane has. The option says what a session starts with. A press or the command changes it in the picture drawn next, and saves it.
import { update } from 'claude-code'
import type { EngineInterface, PluginState } from 'claude-code'
import { CHOICES } from '../core/config'
import type { LookName } from '../core/config'
import { toSet } from '../core/report'
import { chosen } from '../core/setup'
import { listed, unmarked } from '../core/text'
import { lookNamed } from '../view/looks/index'
import type { Look } from '../view/looks/look'
import { focusOn, isUp } from './board'
import { optionsAt } from './live'
import type { Live } from './live'
import { saves } from './storage'

/** `on` is the look that the person chose here, over an option that is in `over`: what they set there later counts again. The one being saved stands there
 *  too, since saving it loads the mod again. `isHeld`: it couldn't be saved. */
type Kept = PluginState['model-router']['look']

const LOOK = { plugin: 'model-router', key: 'look' } as const
const ROW = 'model-router.look' // the option's /config row
const SAVE_MS = 400 // after the last press, so that quick ones are saved once. A press while the mod loads again is lost
const ENDED_MS = 1000 // a session that can still do something this long after a save was refused wasn't ending, which refuses each
// In the store: what the person chose, until it is saved. A session that ends before leaves it to the next one. Where Claude Code has no row for the option,
// as in both apps, it stays there, and each new session starts with it.
const UNSAVED = 'look-unsaved'
const NAMES: readonly LookName[] = CHOICES.look.takes

const named = (name: string | null): LookName => NAMES.find(one => one === name) ?? NAMES[0]!
const optionOf = ({ options }: Live): LookName => named(chosen(options, 'look'))
const onNow = (kept: Kept | undefined, option: LookName): LookName => (kept?.over.includes(option) ? named(kept.on) : option)
const nextTo = (name: LookName): LookName => NAMES[(NAMES.indexOf(name) + 1) % NAMES.length]!

/** The look as it is now, for a drawing. Reading it has the drawing made again once it changes. */
export async function lookOf($: EngineInterface, live: Live): Promise<Look> {
  return lookNamed(onNow((await $.state.get(LOOK)).value, optionOf(live)))
}

/** Turns to the look that `to` gives for the one that is on, and says which that is. */
async function turn($: EngineInterface, live: Live, to: (now: LookName) => LookName): Promise<LookName> {
  const option = optionOf(live)
  const kept = live.look = await update($, LOOK, (was?: Kept) => ({ ...(was?.over.includes(option) ? was : { over: [option] }), on: to(onNow(was, option)) }))
  return named(kept.on)
}

/** Puts what the person chose into the store, for new sessions, and says whether that worked. */
function leave($: EngineInterface, kept: Kept): Promise<boolean> {
  return saves(() => $.store.set(UNSAVED, kept))
}

/** Writes the option. Null once it is saved, else why it isn't and what can be done. */
async function whyNotSaved($: EngineInterface, value: LookName, rows: Awaited<ReturnType<EngineInterface['config']['list']>> | null): Promise<string | null> {
  const row = rows?.find(({ key }) => key === ROW)
  if (rows && !row) return `To keep it for new ones, ${toSet(`\`look\` to \`${value}\``, await optionsAt($))}.`
  if (row?.isLocked) return 'A locked setting names the look of new ones.'
  try {
    const { deny } = await $.config.set({ key: ROW, value })
    return deny === undefined ? null : `Claude Code didn't save it: ${deny}`
  } catch {
    return "Claude Code didn't save it."
  }
}

/** Saves the look that is on where the option names another. What it gives is for the person: why it stays in this session alone. `isNew`: the person chose it
 *  just now. One from before is in the store already, or another window has put a later one there. */
async function save($: EngineInterface, live: Live, isNew = true): Promise<string | null> {
  const option = optionOf(live)
  const on = onNow((await $.state.get(LOOK)).value, option)
  if (on === option) {
    await saves(() => $.store.delete(UNSAVED))
    return null
  }
  const rows = await $.config.list().catch(() => null)
  if (rows && !rows.some(({ key }) => key === ROW) && (!isNew || await leave($, { on, over: [option] }))) return null
  const change = (made: (was: Kept) => Kept): Promise<unknown> => update($, LOOK, (was?: Kept) => (live.look = made(was ?? { on, over: [option] })))
  await change(was => ({ ...was, over: [option, on] }))
  const why = await whyNotSaved($, on, rows)
  if (why === null) live.options = { ...live.options, look: on }
  await change(was => (why === null ? { on: was.on, over: [on] } : { ...was, over: [option], isHeld: true }))
  if (why !== null) $.clock.after(ENDED_MS, () => { void saves(() => $.store.delete(UNSAVED)) })
  return why === null ? null : `Only this session shows ${lookNamed(on).title}. ${why}`
}

/** Saves once no other press came for a moment, one save after the other. Where it can't, the person is told once. `isUnnamed`: nothing in the pane names
 *  the look, so a line does. */
function saveSoon($: EngineInterface, live: Live, { isUnnamed = false, isNew = true } = {}): void {
  live.lookSoon?.cancel()
  live.lookSoon = $.clock.after(SAVE_MS, () => {
    live.lookSaved = live.lookSaved.then(async () => {
      const { value: kept } = await $.state.get(LOOK)
      if (isUnnamed && kept) $.ui.toast(`The pane shows ${lookNamed(kept.on).title} now.`)
      const why = await save($, live, isNew)
      if (why && !kept?.isHeld) $.ui.toast(unmarked(why))
    }).catch(() => {})
  })
}

/** The pane's own button: the next look, at once. */
export async function nextLook($: EngineInterface, live: Live, isUnnamed?: boolean): Promise<void> {
  const on = await turn($, live, nextTo)
  if (live.look && !live.look.isHeld) void leave($, live.look)
  saveSoon($, live, { isUnnamed })
  focusOn($, `look-${on}`)
}

/** `/model-router look` with the name of one, or without for the next. */
export async function setLook($: EngineInterface, live: Live, name: string | undefined): Promise<string> {
  const to = NAMES.find(one => one === name)
  if (name !== undefined && !to) return `There is no look of that name. The looks are ${listed(NAMES.map(one => `\`${one}\``))}. \`/model-router look\` alone goes to the next one.`
  const on = await turn($, live, to ? () => to : nextTo)
  live.lookSoon?.cancel()
  const saved = live.lookSaved.then(() => save($, live))
  live.lookSaved = saved.then(() => {}, () => {})
  const { title } = lookNamed(on)
  return await saved ?? (await isUp($).catch(() => true) ? `The pane shows ${title} now, and in new sessions too.` : `The pane isn't open. It shows ${title} once it is, and in new sessions too.`)
}

/** After a load of the mod, or of another conversation, which empties $.state: what was chosen before stands, and is saved where the load came first. A look that
 *  the person set in the option since counts in place of it. */
export async function settleLook($: EngineInterface, live: Live): Promise<void> {
  const kept = (await $.state.get(LOOK)).value ?? live.look
  if (!kept) return
  const option = optionOf(live)
  const on = onNow(kept, option)
  const isHeld = on !== option && !!kept.isHeld
  live.look = { on, over: [option], ...(isHeld ? { isHeld } : {}) }
  await $.state.set(LOOK, live.look)
  if (on !== option && !isHeld) saveSoon($, live, { isNew: false })
}

/** At each load of the mod. A session takes up what one that ended too soon left unsaved. It is dropped only once the option was loaded with it, since
 *  Claude Code can say that it saved an option and end before it did. */
export async function takeUnsaved($: EngineInterface, live: Live): Promise<void> {
  const left = await $.store.get(UNSAVED) as Kept | undefined
  if (!left) return
  if (!live.look) {
    live.look = left
    await settleLook($, live)
  }
  const option = optionOf(live)
  // Another window can have put a later one there.
  if (onNow(left, option) === option || (live.look.isHeld && live.look.on === left.on)) await saves(() => $.store.delete(UNSAVED))
}
