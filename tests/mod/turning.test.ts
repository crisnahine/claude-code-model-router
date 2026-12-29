// Going from one look of the pane to another in an open session: at once, saved once, and with nothing else changed by it.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import './load.ts'
import { all, kit, said } from './drawing.ts'
import type { Node } from './drawing.ts'
import { breaks, play } from './play.ts'

const { CHOICES } = await import('../../plugins/model-router/hooks/core/config.ts')
const { lookNamed } = await import('../../plugins/model-router/hooks/view/looks/index.ts')

type Session = Awaited<ReturnType<typeof play>>
type Saves = { row: { key: string; value: unknown; isLocked: boolean } | null; set: unknown[]; answer: () => Promise<object> }
const NAMES: readonly string[] = CHOICES.look.takes
const [FIRST, SECOND] = NAMES as [string, string]
/** The one that `presses` go to from `from`. */
const after = (from: string, presses: number): string => NAMES[(NAMES.indexOf(from) + presses) % NAMES.length]!
const SAVED = 500 // past the wait after a press
const wait = (ms: number): Promise<void> => new Promise(done => setTimeout(done, ms))

/** A session whose settings can be written. As in Claude Code, a value that is written loads the mod again. */
async function opened(options: Record<string, string> = {}, more: Record<string, unknown> = {}) {
  const s = await play({ isInteractive: true, options, ...more })
  const saves: Saves = { row: { key: 'model-router.look', value: options.look ?? FIRST, isLocked: false }, set: [], answer: async () => ({}) }
  const now: Record<string, string> = { ...options }
  s.$.config = {
    list: async () => [saves.row ?? { key: 'model-router.routing_mode' }],
    set: async ({ key, value }: { key: string; value: string }) => {
      saves.set.push([key, value])
      const answer = await saves.answer()
      if (!('deny' in answer)) { now.look = value; saves.row!.value = value; await s.reload(now) }
      return { value, ...answer }
    },
  }
  s.$.ui.resolve = () => kit()
  return { s, saves, options: now }
}
const draw = (s: Session, surface = 'terminal', columns = 100, rows = 40, how: Parameters<Session['fire']>[3] = {}): Promise<Node> =>
  s.fire('ui.render', { component: 'Pane', requestId: 'model-router', surface, viewport: { columns: 200 }, props: { placement: 'dock', bodyColumns: columns, scroll: { offset: 0, bodyRows: rows }, view: {} } }, undefined, how) as Promise<Node>
const button = (pane: Node): any => all(pane, 'Button').find(({ props }) => /^look(-|$)/.test(props.key))?.props
const onIn = async (s: Session): Promise<string> => button(await draw(s)).label.replace('look: ', '')
const press = async (s: Session): Promise<void> => { await button(await draw(s)).onPress() }
const waiting = async (s: Session): Promise<string[]> => (await s.store.keys()).filter((key: string) => key.startsWith('look'))
const ask = async (s: Session, args: string): Promise<string> => (await s.fire('command.run', { command: 'model-router', args })).text

test('the pane starts with the look of the option, a value that no look has counts as the first, and a change of it there takes hold at once', async () => {
  for (const [look, on] of [[SECOND, SECOND], ['none such', FIRST], ['', FIRST]] as const) assert.equal(await onIn((await opened({ look })).s), on, look)
  const { s } = await opened()
  assert.equal(await onIn(s), FIRST)
  await s.reload({ look: SECOND })
  assert.equal(await onIn(s), SECOND)
})

test('a press in a terminal keeps the focus on its button, under a key that only the next drawing has', async () => {
  const { s } = await opened()
  for (const _ of NAMES) {
    const was = button(await draw(s))
    await was.onPress()
    const { key } = button(await draw(s))
    assert.notEqual(key, was.key)
    assert.deepEqual(s.seen.focused.splice(0), [key])
  }
})

test('each press goes to the next look at once and round again, in a terminal and in both apps, and the last one alone is saved', async () => {
  const { s, saves } = await opened()
  for (const n of NAMES.keys()) {
    for (const surface of ['desktop', 'vscode']) assert.equal(button(await draw(s, surface, 45)).label, `Look: ${after(FIRST, n)}`, surface)
    await press(s)
    assert.equal(await onIn(s), after(FIRST, n + 1))
  }
  await press(s)
  await wait(50)
  assert.deepEqual(saves.set, [], 'nothing is written while the presses go on')
  await wait(SAVED)
  assert.deepEqual(saves.set, [['model-router.look', SECOND]])
  assert.equal(await onIn(s), SECOND)
  assert.deepEqual(s.seen.toasts, [])
})

test('ten quick presses while agents start and end change the look alone', async () => {
  const [{ s, saves }, still] = [await opened(), await opened()]
  const agents = async (one: Session, between: () => Promise<void>): Promise<string[]> => {
    await one.turn()
    for (const [n, model] of ['haiku', 'sonnet', 'opus', 'haiku', 'sonnet'].entries()) {
      await one.agent({ description: `task ${n}`, model }, { background: n % 2 === 0, work: between, ...(n === 3 ? { fails: { status: 500 } } : {}) })
      await between()
    }
    return all(await draw(one), 'Button').map(({ props }) => String(props.key)).filter(key => key.startsWith('agent-'))
  }
  assert.deepEqual(await agents(s, () => press(s)), await agents(still.s, async () => {}))
  assert.equal(await onIn(s), after(FIRST, 10))
  await wait(SAVED)
  assert.equal(saves.set.length, 0, 'ten presses over five looks end on the one that is saved')
  assert.deepEqual(all(await draw(s), 'Button').filter(({ props }) => String(props.key).startsWith('agent-')).length, 5, 'and all are listed after the load that it brings')
  assert.deepEqual([s.seen.sorted, s.seen.prompts], [still.s.seen.sorted, still.s.seen.prompts])
})

test('a press while an hour is open leaves it open, and what the person has seen as well', async () => {
  const { s } = await opened()
  await s.$.state.set({ plugin: 'model-router', key: 'unfolded' }, { id: 'a1', group: 'hour-1', seen: ['a2 5'] })
  await press(s)
  await wait(SAVED)
  assert.deepEqual((await s.$.state.get({ plugin: 'model-router', key: 'unfolded' })).value, { id: 'a1', group: 'hour-1', seen: ['a2 5'] })
})

test('in an app the button keeps its place under the pointer, whichever look it names, and never leaves it to the one that turns routing off', async () => {
  const { s } = await opened()
  for (const surface of ['desktop', 'vscode']) for (const columns of [28, 45, 100]) {
    const places = new Set<string>()
    for (const name of NAMES) {
      await ask(s, `look ${name}`)
      const row = all(await draw(s, surface, columns), 'Box').find(({ props }) => [props.children].flat().some(one => one?.props?.key === 'route'))!
      const place = [row.props.children].flat().at(-1)
      assert.ok(place.props.width >= `Look: ${name}`.length && place.props.flexShrink === 0, `${surface} ${columns} ${name}`)
      places.add(JSON.stringify({ ...place.props, children: null }))
    }
    assert.equal(places.size, 1)
  }
})

test('a narrow and low pane has the button too', async () => {
  const { s } = await opened()
  await s.turn()
  for (let n = 0; n < 12; n++) await s.agent({ description: `a task with a long name ${n}`, model: 'haiku' }, {})
  for (const [columns, rows] of [[28, 12], [80, 24], [200, 60]] as const) {
    assert.ok(button(await draw(s, 'terminal', columns, rows)), `${columns}x${rows}`)
    for (const surface of ['desktop', 'vscode']) assert.ok(button(await draw(s, surface, columns, rows)), `${surface} ${columns}x${rows}`)
  }
})

test('where the look can\'t be saved it holds for this session, over a load of the mod too, and one line says so once', async () => {
  const cases: [change: (saves: Saves, s: Session) => void, says: RegExp][] = [
    [saves => { saves.answer = async () => ({ deny: 'an administrator said no' }) }, /^Only this session shows the \w[\w ]*\. Claude Code didn't save it: an administrator said no$/],
    [saves => { saves.answer = async () => { throw new Error('EACCES') } }, /^Only this session shows .*\. Claude Code didn't save it\.$/],
    [saves => { saves.row!.isLocked = true }, /^Only this session shows .*\. A locked setting names the look of new ones\.$/],
    [(saves, s) => { saves.row = null; const { set } = s.$.store; s.$.store.set = (key: string, value: unknown) => (key.startsWith('look') ? Promise.reject(new Error('ENOSPC')) : set(key, value)) },
      /^Only this session shows .*\. To keep it for new ones, set `?look`? to `?\w+`? in \/config\.$/],
  ]
  for (const [change, says] of cases) {
    const { s, saves } = await opened()
    change(saves, s)
    await press(s)
    await wait(SAVED)
    assert.equal(await onIn(s), SECOND)
    assert.equal(s.seen.toasts.length, 1)
    assert.match(s.seen.toasts[0]!, says)
    for (const [how, goes] of Object.entries({ reload: () => s.reload({}), clear: () => s.clear(), branch: () => s.branch(), resume: () => s.resume('other') })) {
      await goes()
      await s.rest()
      await wait(SAVED)
      assert.equal(await onIn(s), SECOND, how)
    }
    await press(s)
    await wait(SAVED)
    assert.equal(s.seen.toasts.length, 1, 'said once')
    assert.match(await ask(s, `look ${SECOND}`), says)
    assert.deepEqual(await waiting(s), [], 'and the next session starts with the option')
  }
})

test('a press is saved where the mod is loaded again before that, which ends the clock of the load before', async () => {
  const { s, saves } = await opened()
  const [clockAfter, clocks] = [s.$.clock.after, [] as { cancel(): void }[]]
  s.$.clock.after = (...args: unknown[]) => { const one = clockAfter(...args); clocks.push(one); return one }
  await press(s)
  for (const one of clocks) one.cancel()
  s.$.clock.after = clockAfter
  assert.deepEqual(saves.set, [])
  await s.reload({ max_tier: 'opus' })
  await wait(SAVED)
  assert.deepEqual([saves.set, await onIn(s)], [[['model-router.look', SECOND]], SECOND])
})

test('a press while the last one is being saved stands, and is saved next', async () => {
  const { s, saves } = await opened()
  await press(s)
  saves.answer = async () => { saves.answer = async () => ({}); await press(s); return {} }
  await wait(SAVED)
  assert.equal(await onIn(s), after(FIRST, 2))
  await wait(SAVED)
  assert.deepEqual([await onIn(s), saves.row!.value], [after(FIRST, 2), after(FIRST, 2)])
})

/** The next session on the machine, with what the one before left in the store. `hasRow`: Claude Code has the option's row there, which neither app's has. */
const nextAfter = async (one: Session, options = {}, { isInteractive = true, hasRow = true } = {}) => {
  const next = await opened(options, { begin: false, isInteractive })
  if (!hasRow) next.saves.row = null
  for (const key of await one.store.keys()) await next.s.store.set(key, await one.store.get(key))
  await next.s.starts()
  await next.s.rest()
  return next
}

test('where Claude Code has no row for the option, as in both apps, new sessions start with the look that was chosen last', async () => {
  const chosen = async (s: Session, saves: Saves, to: string): Promise<void> => {
    saves.row = null
    assert.equal(await ask(s, `look ${to}`), `The pane isn't open. It shows ${lookNamed(to).title} once it is, and in new sessions too.`)
  }
  const { s, saves } = await opened()
  saves.row = null
  await press(s)
  await wait(1500)
  assert.deepEqual([await onIn(s), saves.set, s.seen.toasts], [SECOND, [], []], 'nothing is refused, so nothing is said')
  const next = await nextAfter(s, {}, { hasRow: false })
  await wait(1500)
  assert.deepEqual([await onIn(next.s), next.s.seen.toasts], [SECOND, []])
  const third = await nextAfter(next.s, {}, { hasRow: false })
  assert.equal(await onIn(third.s), SECOND, 'and the one after it too')
  await chosen(third.s, third.saves, after(FIRST, 3))
  const fourth = await nextAfter(third.s, {}, { hasRow: false })
  assert.equal(await onIn(fourth.s), after(FIRST, 3))
  assert.equal(await onIn((await nextAfter(third.s, { look: after(FIRST, 4) }, { hasRow: false })).s), after(FIRST, 4), 'an option that was set since counts')
  const terminal = await nextAfter(third.s)
  await wait(SAVED)
  assert.deepEqual([await onIn(terminal.s), terminal.saves.set], [after(FIRST, 3), [['model-router.look', after(FIRST, 3)]]], 'a session that can save it does')
  assert.deepEqual(await waiting(terminal.s), [])
  await chosen(fourth.s, fourth.saves, FIRST)
  assert.deepEqual([await onIn((await nextAfter(fourth.s, {}, { hasRow: false })).s), await waiting(fourth.s)], [FIRST, []], 'back at the option itself nothing is kept')
})

test('of two windows of an app new sessions get the look chosen last, whatever the other one does after', async () => {
  const goesOn: Record<string, (s: Session) => Promise<unknown>> = { clear: s => s.clear(), rewind: s => s.rewind(), branch: s => s.branch(), reload: s => s.reload() }
  for (const [name, does] of Object.entries(goesOn)) for (const last of [after(FIRST, 2), FIRST]) {
    const { s, saves } = await opened()
    saves.row = null
    await ask(s, `look ${SECOND}`)
    const other = await nextAfter(s, {}, { hasRow: false })
    other.s.$.store = s.$.store
    await wait(SAVED)
    await ask(other.s, `look ${last}`)
    await does(s)
    await wait(SAVED)
    assert.equal(await onIn(s), SECOND, `${name}: the window itself keeps its own`)
    assert.equal(((await s.store.get('look-unsaved')) as { on: string } | undefined)?.on ?? FIRST, last, name)
  }
  const { s, saves } = await opened()
  saves.row = null
  await ask(s, `look ${SECOND}`)
  await ask(s, `look ${FIRST}`)
  await s.store.set('look-unsaved', { on: after(FIRST, 2), over: [FIRST] })
  await s.reload()
  await wait(SAVED)
  assert.equal(((await s.store.get('look-unsaved')) as { on: string } | undefined)?.on, after(FIRST, 2), 'one that went back to the option takes nothing away either')
})

test('a look that Claude Code refused to save is left to no new session, also where the mod loads again right after', async () => {
  const { s, saves, options } = await opened()
  saves.answer = async () => ({ deny: 'an administrator said no' })
  await press(s)
  await wait(SAVED)
  assert.deepEqual(await waiting(s), ['look-unsaved'], 'the session could be ending')
  await s.reload(options)
  await wait(100)
  assert.deepEqual([await onIn(s), await waiting(s)], [SECOND, []])
  // One that another window left there since is that one's.
  await s.store.set('look-unsaved', { on: after(FIRST, 2), over: [FIRST] })
  await s.reload(options)
  await wait(100)
  assert.deepEqual([await onIn(s), await waiting(s)], [SECOND, ['look-unsaved']])
})

test('a look pressed right before the window closes is the one of the next session, which saves it', async () => {
  const { s, saves } = await opened()
  await press(s)
  assert.deepEqual(saves.set, [], 'the window closes before the look is saved, or right then')
  saves.answer = async () => { throw new Error('the session is ending') }
  await wait(SAVED)
  const next = await nextAfter(s)
  assert.equal(await onIn(next.s), SECOND)
  await wait(SAVED)
  assert.deepEqual([next.saves.set, await onIn(next.s)], [[['model-router.look', SECOND]], SECOND])
  assert.equal(await onIn((await nextAfter(next.s, { look: FIRST })).s), FIRST, 'what is saved is no longer kept beside the option')
  const third = after(FIRST, 2)
  assert.equal(await onIn((await nextAfter(s, { look: third })).s), third, 'an option that was set since counts')
  const printed = await nextAfter(s, {}, { isInteractive: false })
  await wait(SAVED)
  assert.deepEqual(printed.saves.set, [], 'a run that nobody sees writes no setting')
  assert.deepEqual(await waiting(next.s), [])
  await wait(1000)
  assert.deepEqual(await waiting(s), [], 'where the session goes on after all, a refusal was meant')
})

test('what the person then sets in /config, or saves in another session, counts again', async () => {
  const { s } = await opened()
  await press(s)
  await wait(SAVED)
  await s.reload({ look: FIRST })
  assert.equal(await onIn(s), FIRST)
})

test('where the button has no room for the name of the look, a line says which one is on once the presses end', async () => {
  const { s } = await opened()
  await s.turn()
  for (let n = 0; n < 12; n++) await s.agent({ description: `part ${n}`, model: 'haiku' })
  await s.rest()
  const low = async (): Promise<any> => button(await draw(s, 'terminal', 76, 5))
  assert.equal((await low()).label, 'look')
  for (let n = 0; n < 3; n++) await (await low()).onPress()
  await wait(SAVED)
  assert.deepEqual(s.seen.toasts, [`The pane shows ${lookNamed(after(FIRST, 3) as typeof FIRST).title} now.`])
  await press(s)
  await wait(SAVED)
  assert.equal(s.seen.toasts.length, 1, 'a button that names it needs no line')
})

test('the command goes to the next look or to the one named and saves it, and a wrong name gets the names', async () => {
  const { s, saves } = await opened()
  s.engine.hasRoom = true
  await ask(s, 'view')
  assert.equal(await ask(s, 'look'), `The pane shows ${lookNamed(SECOND).title} now, and in new sessions too.`)
  assert.equal(await onIn(s), SECOND)
  for (const name of NAMES) {
    assert.equal(await ask(s, `look ${name}`), `The pane shows ${lookNamed(name).title} now, and in new sessions too.`)
    assert.deepEqual([await onIn(s), saves.row!.value], [name, name])
  }
  await ask(s, 'view')
  assert.equal(await ask(s, `look ${SECOND}`), `The pane isn't open. It shows ${lookNamed(SECOND).title} once it is, and in new sessions too.`)
  await ask(s, 'view')
  assert.equal(await onIn(s), SECOND)
  const before = await onIn(s)
  const no = await ask(s, 'look moonrise')
  for (const name of NAMES) assert.ok(no.includes(`\`${name}\``), no)
  assert.equal(await onIn(s), before)
  assert.ok(said(await draw(s)).length)
})

test('where the file that moves a picture fails, the pane goes on without it, until another look is chosen', async () => {
  const { s } = await opened()
  await s.turn()
  await s.agent({ description: 'map the module', model: 'haiku' })
  await s.rest()
  const pictures = async (): Promise<string[]> => all(await draw(s), 'Client').map(({ props }) => props.key)
  assert.deepEqual(await pictures(), ['cast'])
  await s.fire('ui.fault', { surface: 'terminal', component: 'Pane', requestId: 'model-router', element: 'cast', module: 'hooks/view/looks/cast-moving.ts', phase: 'render', reason: 'boom' }, async () => ({}))
  assert.deepEqual(await pictures(), [])
  assert.ok(said(await draw(s)).some(line => line.includes('map the module')))
  assert.ok(s.seen.debug.some(line => line.includes('cast-moving.ts') && line.includes('boom')))
  await press(s)
  assert.deepEqual(await pictures(), ['night'])
})

test('a picture that fails right after a press is left out of its own look, and the one that is on keeps its own', async () => {
  const { s } = await opened()
  await s.turn()
  await s.agent({ description: 'map the module', model: 'haiku' })
  await s.rest()
  const pictures = async (): Promise<string[]> => all(await draw(s), 'Client').map(({ props }) => props.key)
  assert.deepEqual(await pictures(), [FIRST])
  await press(s)
  await s.fire('ui.fault', { surface: 'terminal', component: 'Pane', requestId: 'model-router', element: FIRST, module: 'hooks/view/looks/cast-moving.ts', phase: 'run', reason: 'boom' }, async () => ({}))
  assert.deepEqual(await pictures(), [SECOND])
  await ask(s, `look ${FIRST}`)
  assert.deepEqual(await pictures(), [])
})

test("a drawing that Claude Code refuses leaves the pane with its list and its buttons, in every look, and the debug log says why", async () => {
  breaks(/timeout/)
  const { s } = await opened()
  await s.agent({ prompt: 'p', description: 'read the parser', subagentType: 'general-purpose', model: 'haiku' })
  await s.turn()
  await s.rest()
  for (const name of NAMES) {
    await ask(s, `look ${name}`)
    for (const surface of ['terminal', 'desktop', 'vscode']) {
      const told = s.seen.debug.length
      const pane = await draw(s, surface, 100, 40, { isLate: 'after' }) // what comes of a refusal too: its `.catch` is asked once the hook has answered
      assert.match(said(pane).join(' '), /read the parser/, `${name}, ${surface}`)
      assert.match(button(pane).label, new RegExp(`look: ${name}$`, 'i'), `${name}, ${surface}`)
      assert.deepEqual([all(pane, 'Client').length, s.seen.debug.length - told], [0, 1], `${name}, ${surface}`)
    }
  }
})
