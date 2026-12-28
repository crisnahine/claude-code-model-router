// The looks of the pane: what each is given of the session, and that the list under it is the same whatever the look draws.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Shown } from '../../plugins/model-router/hooks/view/facts.ts'
import type { Agent, Board, Gone, Routes } from '../../plugins/model-router/hooks/view/ladder.ts'
import type { Look } from '../../plugins/model-router/hooks/view/looks/look.ts'
import type { Manner } from '../../plugins/model-router/hooks/view/marks.ts'
import { all, kit, listed, said, sizeOf } from './drawing.ts'
import type { Node } from './drawing.ts'

const { appPane } = await import('../../plugins/model-router/hooks/view/app.ts')
const { terminalPane } = await import('../../plugins/model-router/hooks/view/terminal.ts')
const { LOOKS, lookNamed, safe } = await import('../../plugins/model-router/hooks/view/looks/index.ts')
const { sceneOf } = await import('../../plugins/model-router/hooks/view/looks/scene.ts')

const NOW = new Date(2026, 11, 28, 15, 20).getTime()
const MINUTE = 60_000
const FAMILIES = ['haiku', 'sonnet', 'opus', 'fable'] as const
const VIEW: Routes = {
  session: { model: 'opus', effort: 'medium' }, rungs: FAMILIES.map(name => ({ name })),
  routes: { t0: { model: 'haiku', why: 'it only finds and reads' }, t1: { model: 'sonnet', was: 'opus', why: 'your limit is Sonnet' } },
}
const MODELS = ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6', 'claude-fable-5-2']
/** A session of `count` agents, the last `working` of them at work, as the board has it: 30 have a row and the others are counted. */
function session(count: number, working: number): { board: Board; gone: Gone[] } {
  const agents = Array.from({ length: count }, (_, at): Agent => ({
    id: `a${at}`, name: `task ${at}`, model: MODELS[at % 4]!, call: `t${at % 4}`, usd: 0.25, started: NOW - (count - at) * 3 * MINUTE,
    ...(at >= count - working ? { status: 'running' } : { status: at % 11 === 4 ? 'failed' : at % 17 === 6 ? 'killed' : 'completed', ms: 2 * MINUTE }),
  }))
  const gone = agents.slice(0, -30).map(row => ({ row, past: { at: new Date(row.started! + row.ms!).setMinutes(0, 0, 0), status: row.status, model: FAMILIES[MODELS.indexOf(row.model!)]!, count: 1, usd: 0.25 } }))
  return { board: { model: 'claude-opus-5-6', routing: true, ...(working ? { now: NOW } : {}), agents: agents.slice(-30), ...(gone.length ? { past: gone.map(({ past }) => past) } : {}) }, gone }
}
const none = async (): Promise<void> => {}
const shown = (look: Look, more: Partial<Shown> = {}): Shown => ({ view: VIEW, manner: 'bars', now: NOW, look, acts: { route: none, retry: none, close: none, unfold: none, open: none, putAway: none, look: none }, ...more })
const buttons = (pane: Node): string[] => all(pane, 'Button').map(({ props }) => String(props.key))
const text = (words: string): any => kit().Text({ children: words })
const LADDER = lookNamed('ladder')
/** Whether the pane has each agent, in a row or counted in a group, with those at work each in a row. */
function isAll(pane: any, { agents, past = [] }: Board): boolean {
  const { own, grouped } = listed(pane, agents)
  return own.length + grouped === agents.length + past.reduce((sum, { count }) => sum + count, 0) && agents.every(({ id, status }) => status !== 'running' || own.includes(id))
}

test('a look is given the session worked out: sums and states for each model, who has a row, and each run from start to end', () => {
  const { board, gone } = session(45, 4)
  const { models, agents, runs, counts, cost, isWorking } = sceneOf({ view: VIEW, board, gone, now: NOW, manner: 'bars', seen: ['a26 120000'] })
  assert.deepEqual(models.map(({ name }) => name), ['fable', 'opus', 'sonnet', 'haiku'])
  assert.deepEqual([models.reduce((sum, { count }) => sum + count, 0), models.reduce((sum, { usd }) => sum + usd, 0), cost, isWorking], [45, 11.25, '$11.25', true])
  for (const { state, count } of counts) assert.equal(models.reduce((sum, { states }) => sum + (states[state] ?? 0), 0), count, state)
  assert.deepEqual([agents.length, agents[0]!.id, agents.at(-1)!.id], [30, 'a15', 'a44'], 'in the order they started')
  assert.deepEqual(agents.filter(({ isSeen }) => isSeen).map(({ id }) => id), ['a26'])
  assert.deepEqual(agents.filter(({ from }) => from !== undefined).map(({ at, from }) => `${models[from!]!.name} to ${models[at]!.name}`).at(-1), 'opus to sonnet')
  assert.deepEqual([runs.length, runs.filter(({ ended }) => ended === undefined).length], [45, 4], 'each agent once, with those that have no row')
  assert.ok(runs.every(({ at, started, ended }) => models[at] && (ended ?? NOW) > started))
  assert.equal(sceneOf({ view: undefined, board: undefined, manner: 'bars' }).models.length, 0)
})

test('a name that no look has gets the first, and each has a name for people', () => {
  for (const name of [undefined, null, 7, '', 'no such look', 'toString', '__proto__']) assert.equal(lookNamed(name).title, 'the ladder', String(name))
  assert.equal(new Set(Object.values(LOOKS).map(({ title }) => title)).size, Object.keys(LOOKS).length)
})

const throws = (): never => { throw new Error('a fault in the look') }
test('a look that throws leaves the list, the buttons and the marks as they are', () => {
  const broken = safe({ name: 'ladder', title: 'broken', terminal: throws, app: throws, sign: throws, mark: throws, stateIcon: throws, modelIcon: throws })
  const tabled = safe({ ...broken, table: { head: throws, row: throws } })
  assert.deepEqual(said(terminalPane(kit(), shown(tabled, session(2, 1)), 80, 40)).filter(line => line.startsWith('task')), ['task 1', 'task 0'])
  for (const count of [0, 5, 45]) {
    const { board, gone } = session(count, Math.min(count, 2))
    for (const [columns, rows] of [[28, 12], [80, 24], [100, 60]] as const) {
      const [is, was] = [broken, LADDER].map(look => terminalPane(kit(), shown(look, { board, gone }), columns, rows) as any)
      assert.equal(sizeOf(is, columns).rows <= Math.max(rows, sizeOf(was, columns).rows), true)
      assert.ok(isAll(is, board), `${count} at ${columns}x${rows}`)
      for (const key of ['route', 'close', 'seen']) assert.ok(buttons(is).includes(key) || !buttons(was).includes(key), `${count} at ${columns}x${rows}: ${key}`)
      if (count) assert.match(said(is).join('\n'), /●/)
    }
    const [is, was] = [broken, LADDER].map(look => appPane(kit(), shown(look, { board, gone, manner: 'app' }), 'desktop', 52) as any)
    assert.deepEqual(buttons(is), buttons(was))
    assert.deepEqual(said(is), said(was).filter(line => !line.startsWith('(Where the agents ran') && !line.startsWith('(The models')))
  }
  assert.deepEqual(broken.sign(sceneOf({ manner: 'bars' })), LADDER.sign(sceneOf({ manner: 'bars' })))
})

/** A look with pictures of 6, 3 and 1 rows. */
const steps: Look = { ...LADDER, title: 'steps', terminal: kit => [6, 3, 1].map(rows => ({ rows, drawn: kit.Box({ flexDirection: 'column', children: Array.from({ length: rows }, () => text(`picture of ${rows}`)) }) })) }
test('of the pictures of a look the pane takes the tallest that leaves its agents room, and none before the agents go', () => {
  const { board } = session(8, 3)
  let last = 0
  for (let rows = 4; rows <= 60; rows++) {
    const pane: any = terminalPane(kit(), shown(steps, { board }), 80, rows)
    const [, tall = 0] = /picture of (\d)/.exec(said(pane).join('\n')) ?? []
    assert.ok(Number(tall) >= last, `${rows}`)
    last = Number(tall)
    assert.ok(isAll(pane, board), `${rows}`)
    if (tall) assert.ok(sizeOf(pane, 80).rows <= rows, `${rows}: the picture pushes an agent out`)
  }
  assert.equal(last, 6)
  const many = session(45, 12)
  const at = (rows: number): number => Number(/picture of (\d)/.exec(said(terminalPane(kit(), shown(steps, many), 80, rows)).join('\n'))?.[1] ?? 0)
  assert.deepEqual([10, 24, 30].map(at), [0, 1, 6], 'where the list scrolls, those at work and the failed stay in sight')
})

test('a look can say the counts itself and draw the list as a table of the same agents', () => {
  const { board, gone } = session(9, 2)
  const head = { head: () => text('NAME STATE'), row: (_: unknown, { name, state, model, time, cost }: any) => text([name, state, model, time, cost].join('|')) }
  const own: Look = { ...steps, terminal: (...given) => steps.terminal(...given).map(one => ({ ...one, hasSums: true })), table: head }
  const draw = (columns: number, more: Partial<Shown> = {}): any => terminalPane(kit(), shown(own, { board, gone, ...more }), columns, 60)
  const lines = said(draw(80))
  assert.deepEqual(lines.filter(line => /working|picture|NAME/.test(line)).slice(0, 8), [...Array(6).fill('picture of 6'), 'NAME STATE', 'task 8|working|claude-haiku-5-5|3m 0s|$0.250'])
  assert.deepEqual(listed(draw(80), board.agents), listed(terminalPane(kit(), shown(LADDER, { board, gone }), 80, 60), board.agents))
  assert.ok(said(draw(80, { unfolded: 'a5' })).some(line => line.includes('from Opus: your limit is Sonnet')), 'a press says the reason')
  assert.ok(!said(draw(48)).join('\n').includes('NAME'), 'a narrow pane keeps its own lines')
  assert.ok(lines[0]!.startsWith('▁▃▅▇ Model Router'), 'its name stays over the picture')
  const says = (rows: number): string => said(terminalPane(kit(), shown(own, { board, gone }), 80, rows)).join('\n')
  for (let rows = 4; rows <= 60; rows++) assert.equal(/picture of/.test(says(rows)), !/2 working ·/.test(says(rows)), `${rows} rows: the counts once`)
  assert.match(says(9), /2 working ·/)
})

test('a look can draw the list of an app in rows, and is told what an agent was a moment ago', () => {
  const { board, gone } = session(9, 2)
  const past = board.agents[0]!
  const given: object[] = []
  const own: Look = { ...steps, app: () => text('SUMS'), hasAppSums: true, appRow: (_, { name, state, was, isQuiet }) => { given.push({ name, state, was, isQuiet }); return text(`${name}|${state}`) } }
  const draw = (columns: number, more: Partial<Shown> = {}, rows = 40): string[] => { given.length = 0; return said(appPane(kit(), shown(own, { board, gone, manner: 'app', ...more }), 'desktop', columns, rows)) }
  const lines = draw(52)
  assert.ok(lines.includes('SUMS') && lines.includes('task 8|working'), lines.join('\n'))
  assert.ok(!lines.join('\n').includes('2 working'), 'the counts once')
  assert.deepEqual(buttons(appPane(kit(), shown(own, { board, gone, manner: 'app' }), 'desktop', 52) as any), buttons(appPane(kit(), shown(LADDER, { board, gone, manner: 'app' }), 'desktop', 52) as any))
  assert.ok(given.every(one => (one as { was?: string }).was === undefined))
  const [started, ended] = [NOW - 500, past.started! + past.ms! + 500]
  draw(52, { board: { ...board, agents: [{ ...board.agents[8]!, started }] } })
  assert.deepEqual(given, [{ name: 'task 8', state: 'working', was: 'none', isQuiet: false }])
  draw(52, { board: { agents: [past] }, gone: [], now: ended })
  assert.deepEqual(given, [{ name: 'task 0', state: 'done', was: 'working', isQuiet: true }])
  assert.ok(draw(52, { unfolded: 'a5' }).some(line => line.includes('from Opus: your limit is Sonnet')), 'a press says the reason')
  assert.ok(!draw(36).includes('task 8|working'), 'a narrow pane keeps its cards')
  assert.match(draw(52, {}, 14).join('\n'), /2 working/, 'a low one its counts on top')
})

test('a screen reader hears the same whatever the look', () => {
  const { board, gone } = session(45, 4)
  const heard = [LADDER, steps].map(look => said(terminalPane(kit(), shown(look, { board, gone, manner: 'spoken' as Manner }), 100, Infinity)))
  assert.deepEqual(heard[1], heard[0])
})
