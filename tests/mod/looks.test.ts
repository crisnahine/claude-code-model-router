// The looks of the pane: what each is given of the session, and that the list under it is the same whatever the look draws.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Shown } from '../../plugins/model-router/hooks/view/facts.ts'
import type { Agent, Board, Gone, Routes } from '../../plugins/model-router/hooks/view/ladder.ts'
import type { Look } from '../../plugins/model-router/hooks/view/looks/look.ts'
import { ACTS, all, below, kit, listed, MINUTE, MOVING, NOW, raw, said, sizeOf, stillOf } from './drawing.ts'
import type { Node } from './drawing.ts'

const { appPane } = await import('../../plugins/model-router/hooks/view/app.ts')
const { terminalPane } = await import('../../plugins/model-router/hooks/view/terminal.ts')
const { LOOKS, lookNamed, safe } = await import('../../plugins/model-router/hooks/view/looks/index.ts')
const { sceneOf } = await import('../../plugins/model-router/hooks/view/looks/scene.ts')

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
const shown = (look: Look, more: Partial<Shown> = {}): Shown => ({ view: VIEW, manner: 'bars', now: NOW, look, acts: ACTS, ...more })
const has = (pane: Node, key: string): boolean => buttons(pane).some(one => one.split('-')[0] === key)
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
  assert.deepEqual(runs.flatMap(({ isSeen }, at) => (isSeen ? [at] : [])), [26], 'and which failures the person has seen')
  assert.ok(runs.every(({ at, started, ended }) => models[at] && (ended ?? NOW) > started))
  assert.deepEqual([undefined, true as const].map(colorless => sceneOf({ view: { ...VIEW, ...(colorless ? { colorless } : {}) }, manner: 'bars' }).isColorless), [false, true])
  assert.equal(sceneOf({ view: undefined, board: undefined, manner: 'bars' }).models.length, 0)
})

test('a run that a message went on with is given from its first start, with when the agent was idle', () => {
  const [first, idle] = [NOW - 60 * MINUTE, 20 * MINUTE]
  const row: Agent = { id: 'a', name: 'task', model: MODELS[2]!, status: 'completed', started: first + idle, ms: 15 * MINUTE, runs: 2, rests: [[first + 10 * MINUTE, first + 30 * MINUTE]] }
  const { runs, agents } = sceneOf({ view: VIEW, board: { agents: [row] }, manner: 'bars' })
  assert.deepEqual(runs, [{ at: 1, state: 'done', started: first, ended: first + 35 * MINUTE, rests: row.rests }])
  assert.deepEqual([agents[0]!.started, agents[0]!.ended], [first + idle, first + 35 * MINUTE], 'a row says how long it worked')
})

test('a name that no look has gets the first, and each has a name for people', () => {
  for (const name of [undefined, null, 7, '', 'no such look', 'toString', '__proto__']) assert.equal(lookNamed(name).title, 'the cast', String(name))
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
      for (const key of ['route', 'close', 'seen']) assert.ok(has(is, key) || !has(was, key), `${count} at ${columns}x${rows}: ${key}`)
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

test('no agent at work goes out of sight for the figures, and many failed ones leave the figures there', () => {
  const listIn = (node: any): any => below(node).reduce((found: any, one: any) => found ?? (one.props?.key === 'agents' ? one : listIn(one)), undefined)
  const inSight = (look: Look, count: number, rows: number, failed = 0): number => {
    const { board } = session(count + failed + 1, count)
    board.agents.slice(0, failed).forEach(one => Object.assign(one, { status: 'failed' }))
    const pane: any = terminalPane(kit(), shown(look, { board }), 97, rows)
    const high = sizeOf(pane, 97).rows
    if (high <= rows) return count
    const list = listIn(pane)
    const room = rows - (high - sizeOf(list, 97).rows) - 1 // the last row counts what is below
    return Math.min(count, below(list).slice(0, room).filter(one => all({ type: 'Box', props: { children: one } } as any, 'Button').some(({ props }) => String(props.key).startsWith('agent-'))).length)
  }
  for (const look of [...Object.values(LOOKS), steps]) for (const [count, failed] of [[8, 0], [10, 3], [13, 0], [13, 1], [14, 0], [14, 3], [20, 0], [28, 1]] as const) for (let rows = 10; rows <= 40; rows++) {
    const [is, was] = [inSight(look, count, rows, failed), inSight(look, count, rows - 1, failed)]
    assert.ok(is >= was, `${look.name}, ${count} at work and ${failed} failed: ${is} in ${rows} rows, and ${was} in one less`)
  }
  const { board } = session(30, 3)
  board.agents.slice(0, 27).forEach(one => Object.assign(one, { status: 'failed' }))
  for (const rows of [20, 24, 28]) assert.match(said(terminalPane(kit(), shown(steps, { board }), 97, rows)).join('\n'), /picture of 1/, `${rows}`)
})

test('a pane with no room for the line on the session names the model that answers in its first line, and that takes no row, whatever the look', () => {
  const draw = (look: Look, board: Board, gone: Gone[], columns: number, rows: number): any => terminalPane(kit(), shown(look, { board, gone }), columns, rows)
  for (const look of Object.values(LOOKS)) for (const [count, working] of [[0, 0], [1, 0], [1, 1], [5, 2], [45, 4], [200, 8]] as const) for (const more of [{}, { routing: false }]) {
    const { board, gone } = session(count, working)
    for (const columns of [28, 40, 60, 80, 100]) for (let rows = 4; rows <= 40; rows++) {
      const [is, was] = [{ on: 'claude-sonnet-5-6' }, {}].map(on => draw(look, { ...board, ...more, ...on }, gone, columns, rows))
      const say = `${look.name}, ${count} agents, ${columns}x${rows}, ${JSON.stringify(more)}`
      if (columns >= 80 && !('routing' in more)) assert.match(said(is).join(' ').replaceAll('\u00a0', ' '), /this conversation: ▃ Sonnet 5\.6|Sonnet 5\.6 answers/, say)
      if (!said(was).join(' ').includes('This session:')) assert.deepEqual([listed(is, board.agents), buttons(is)], [listed(was, board.agents), buttons(was)], say) // that line can take a row more
      assert.ok(sizeOf(is, columns).rows <= Math.max(rows, sizeOf(was, columns).rows), say)
    }
  }
})

test('however low the pane is, an agent at work is in sight where one works, whatever the look', () => {
  const off = { routing: false }, blocked = { blocked: 'CLAUDE_CODE_SUBAGENT_MODEL is empty. Take it out' }
  for (const look of Object.values(LOOKS)) for (const manner of ['bars', 'plain'] as const) for (const [count, working] of [[1, 1], [5, 2], [45, 4], [500, 120]] as const) for (const more of [{}, off, blocked]) {
    const { board, gone } = session(count, working)
    for (const columns of [16, 28, 40, 60, 100]) for (let rows = 1; rows <= 24; rows++) {
      const { children }: any = (terminalPane(kit(), shown(look, { board: { ...board, ...more }, gone, manner }), columns, rows) as any).props
      const at = children.findIndex((one: any) => all(one, 'Button').some(({ props }) => props.key === `agent-a${count - 1}` || props.key === `agent-a${count - working}`))
      const over = children.slice(0, at).reduce((sum: number, one: any) => sum + sizeOf(one, columns).rows, 0)
      assert.ok(at >= 0 && over < rows, `${look.name}, ${count} agents, ${columns}x${rows}, ${manner}, ${JSON.stringify(more)}: ${over} rows stand over them`)
    }
  }
})

test('in a terminal a word is dimmed or has the color of text, no line has that of the ground, and a finished agent never has that of a failed one, whatever the look', () => {
  const { board } = session(45, 4)
  const marks = (node: Node): Node[] => all(node, 'Text').filter(({ props }) => typeof props.children === 'string' && props.children.trim())
  for (const look of Object.values(LOOKS)) {
    for (const [columns, rows] of [[28, 24], [80, 24], [100, 60]] as const) {
      const pane = terminalPane(kit(), shown(look, { board }), columns, rows) as any
      for (const { props } of [pane, ...all(pane, 'Client').map(stillOf)].flatMap(marks)) {
        const where = `${look.name} at ${columns}: ${props.children}`
        if (/[\p{L}\p{N}]/u.test(props.children)) assert.ok(props.dimColor ? !props.color : props.color === 'text', where)
        assert.notEqual(props.color, 'subtle', `${where}: in 16 colors that is the ground itself`)
        if (/[✓□]/.test(props.children)) assert.ok(!['error', 'warning', 'claude', 'planMode', 'suggestion', 'autoAccept'].includes(props.color), where)
      }
    }
  }
})

test('one failed agent of a short session has the button that puts it away in each pane with room for it, and it costs no agent its row', () => {
  const { board } = session(5, 2)
  const agents = board.agents.map((row, at) => (at === 1 ? { ...row, status: 'failed' as const } : row))
  const failed = agents[1]!
  for (const look of Object.values(LOOKS)) {
    const pressed: (readonly string[])[] = []
    const given = (seen?: string[]): Shown => { const some = shown(look, { board: { ...board, agents }, ...(seen ? { seen } : {}) }); return { ...some, acts: { ...some.acts, putAway: async sights => void pressed.push(sights) } } }
    const sizes = [[28, 24], [34, 5], [40, 12], [40, 24], [52, 24], [60, 20], [74, 6], [80, 12], [80, 24], [100, 60]] as const
    const panes = (seen?: string[]): [string, any][] => [...sizes.map(([columns, rows]): [string, any] => [`${look.name} at ${columns}x${rows}`, terminalPane(kit(), given(seen), columns, rows)]),
      ...(['desktop', 'vscode'] as const).flatMap(surface => [12, 60].map((rows): [string, any] => [`${look.name} in ${surface}, ${rows} rows`, appPane(kit(), { ...given(seen), manner: 'app' }, surface, 40, rows)]))]
    const before = panes([`${failed.id} ${failed.ms}`])
    for (const [at, [where, pane]] of panes().entries()) {
      assert.equal(buttons(pane).filter(key => key === 'seen').length, 1, where)
      assert.ok(!buttons(before[at]![1]).includes('seen'), `${where}: put away`)
      assert.ok(listed(pane, agents).own.length >= listed(before[at]![1], agents).own.length, where)
      all(pane, 'Button').find(({ props }) => props.key === 'seen')!.props.onPress()
    }
    assert.ok(pressed.every(sights => sights.join() === `${failed.id} ${failed.ms}`), JSON.stringify(pressed[0]))
  }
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

test('in the desktop app each picture stands in a box of its size, so that the pane keeps its place while the app takes the pictures out and puts them back', () => {
  const [WIDE, HIGH] = [8.81, 20] // pixels of a column and of a line there
  const heldIn = (node: any): [Node, Node][] => below(node).flatMap(one => [...(one.type === 'Svg' ? [[node, one] as [Node, Node]] : []), ...heldIn(one)])
  for (const look of Object.values(LOOKS)) for (const [count, working] of [[0, 0], [9, 2], [45, 4]] as const) for (const columns of [28, 36, 50, 64, 120]) {
    const given = shown(look, { ...session(count, working), manner: 'app' })
    const held = heldIn(appPane(kit(), given, 'desktop', columns))
    assert.ok(held.length, look.name)
    for (const [{ type, props }, { props: { source, width } }] of held) {
      const [, own, high] = /width="([\d.]+)" height="([\d.]+)"/.exec(source)!.map(Number) as [number, number, number]
      const isWhole = width === undefined || width > own // it is drawn as wide as the pane
      const drawn = (part: number): number => high * (isWhole ? (columns + part - 2) * WIDE / own : 1)
      const where = `${look.name}, ${count} agents, ${columns} columns: ${props.minHeight} for ${own}x${high}`
      assert.ok(type === 'Box' && props.minHeight * HIGH >= drawn(1) - 0.01 && props.minHeight * HIGH <= drawn(1) + 1, where)
      if (!isWhole) assert.ok(props.minWidth * WIDE >= own - 0.01 && props.flexShrink === 0 && props.justifyContent === 'center', where)
    }
    const inCode = appPane(kit(), given, 'vscode', columns) as any
    assert.ok(heldIn(inCode).every(([box]) => box === inCode || box.props.minHeight === undefined), look.name)
  }
})

test('in VS Code, which draws a step of `xs` or `sm` down as none, something stands between the parts of the pane whatever the look', () => {
  const { board } = session(9, 2)
  for (const look of Object.values(LOOKS)) for (const some of [session(0, 0).board, board]) for (const columns of [20, 28, 52]) {
    const pane: any = appPane(kit(), shown(look, { board: some, manner: 'app' }), 'vscode', columns)
    for (const { props } of all(pane, 'Box')) assert.ok(!['xs', 'sm'].includes(props.rowGap), `${look.name} at ${columns}: ${said(props.children).join(' / ')}`)
  }
})

test('in a card of VS Code the name and the state stand apart from the time, and the cost of all stays beside the counts', () => {
  const failed: Agent = { id: 'a', name: 'task', model: MODELS[2]!, status: 'failed', started: NOW - 60 * MINUTE, ms: 38 * MINUTE + 34_000, usd: 2.4 }
  const boxes = all(appPane(kit(), shown(LADDER, { board: { agents: [failed] }, manner: 'app' }), 'vscode', 52) as any, 'Box')
  assert.ok(boxes.filter(box => said(box).join('') === '38m 34s').at(-1)!.props.width > '38m 34s'.length, 'the time fills its column')
  assert.equal(boxes.find(box => said(box).join(' ').includes('1 failed') && box.props.justifyContent === 'space-between')!.props.flexWrap, 'nowrap')
})

test('a screen reader hears the same whatever the look, and no sign before the status line', () => {
  const { board, gone } = session(45, 4)
  const heard = [...Object.values(LOOKS), steps].map(look => said(terminalPane(kit(), shown(look, { board, gone, manner: 'spoken' }), 100, Infinity)))
  for (const lines of heard) assert.deepEqual(lines, heard[0])
  for (const manner of ['spoken', 'app'] as const) for (const look of Object.values(LOOKS)) assert.deepEqual(look.sign(sceneOf({ view: VIEW, board, gone, now: NOW, manner })), [], `${look.name}, ${manner}`)
})

/** The rows that a picture is drawn in, moving parts at rest. */
const rowsIn = (node: any): string[] => {
  if (node.type === 'Client') return rowsIn(stillOf(node))
  if (node.type === 'Text') return [raw(node).join('')]
  const parts = [node.props.children].flat().map(rowsIn)
  return node.props.flexDirection === 'column' ? parts.flat() : Array.from({ length: Math.max(...parts.map(one => one.length)) }, (_, row) => parts.map(one => one[row] ?? '').join(''))
}
/** Every picture that a moving part draws in its first `beats`, and how many timers it leaves. */
function playedOut({ props }: Node, beats: number): { drawn: any[]; timers: number } {
  const timers = new Map<number, () => void>()
  let [state, next, drawn] = [undefined as unknown, 0, [] as any[]]
  const surface = { elements: kit(), isWindowFocused: true, isMotionReduced: false, get state() { return state }, setState: (to: unknown) => { state = to }, every: (_: number, tick: () => void) => { const id = next++; timers.set(id, tick); return () => { timers.delete(id) } } }
  for (let beat = 0; beat < beats; beat++) {
    drawn.push(MOVING[props.module]!(props.props, surface))
    for (const tick of [...timers.values()]) tick()
  }
  return { drawn, timers: timers.size }
}
const SIZES = [[28, 12], [40, 24], [56, 48], [80, 24], [100, 30], [160, 50], [200, 60]] as const
const odd = (board: Board): Board => ({ ...board, agents: board.agents.map((one, at) => (at % 3 ? one : at % 2 ? { ...one, model: 'a-gateway/with-a-model-of-its-own' } : (({ usd: _, ...rest }) => rest)(one))) })
test('each look draws none to 500 agents in each size, whole, in its room and the same for all, also with a model or a price that nobody knows', () => {
  for (const look of Object.values(LOOKS)) {
    for (const [count, working] of [[0, 0], [1, 1], [5, 2], [45, 0], [45, 4], [200, 8], [500, 20]] as const) {
      const { board: plain, gone } = session(count, working)
      for (const board of [plain, odd(plain)]) {
        for (const manner of ['bars', 'plain'] as const) {
          const scene = sceneOf({ view: VIEW, board, gone, now: NOW, manner })
          for (const [columns, rows] of SIZES) {
            const say = `${look.name}, ${count} agents, ${columns}x${rows}, ${manner}`
            const pictures = look.terminal(kit(), scene, columns - 5)
            for (const { rows: high, drawn } of pictures) {
              const lines = rowsIn(drawn)
              assert.equal(lines.length, high, say)
              for (const line of lines) assert.ok(line.length <= columns - 5, `${say}: ${line}`)
              if (manner === 'plain') assert.match(lines.join('\n'), /^[\x20-\x7e\n]*$/, say)
              for (const moving of all(drawn, 'Client')) for (const one of playedOut(moving, 30).drawn) assert.equal(rowsIn(one).length, moving.props.height, say)
            }
            if (count && pictures.length && look.name !== 'ladder') assert.equal(pictures.at(-1)!.rows, 1, say) // the ladder has no lower picture, and with no agent there is nothing to count in one
            const pane: any = terminalPane(kit(), shown(look, { board, gone, manner }), columns, rows)
            if (rows > 12) assert.ok(isAll(pane, board), say)
            const [is, was] = [look, LADDER].map(one => listed(terminalPane(kit(), shown(one, { board, gone, manner }), columns, 200), board.agents))
            assert.deepEqual(is, was, say)
          }
        }
        for (const columns of [20, 28, 45, 60, 120]) {
          for (const surface of ['desktop', 'vscode'] as const) {
            const [is, was] = [look, LADDER].map(one => listed(appPane(kit(), shown(one, { board, gone, manner: 'app' }), surface, columns), board.agents))
            assert.deepEqual(is, was, `${look.name}, ${count} agents, ${surface} ${columns}`)
          }
        }
      }
    }
    assert.doesNotThrow(() => look.terminal(kit(), sceneOf({ manner: 'bars' }), 50), 'before anything is known')
  }
})

test('each picture for an app stays as small as Claude Code takes one, whatever the look and the number of agents', () => {
  for (const look of Object.values(LOOKS)) for (const [count, working] of [[45, 45], [500, 20], [2000, 40]] as const) {
    const { board, gone } = session(count, working)
    for (const surface of ['desktop', 'vscode'] as const) for (const columns of [20, 60, 240, 480]) {
      const sizes = all(appPane(kit(), shown(look, { board, gone, manner: 'app' }), surface, columns), 'Svg').map(({ props }) => String(props.source).length)
      assert.ok(sizes.length && Math.max(...sizes) < 131_072, `${look.name}, ${count} agents, ${surface} ${columns}: ${Math.max(...sizes)}`)
    }
  }
})

test('a pane with rows to spare says what all agents cost, whatever the look', () => {
  const { board } = session(5, 2)
  const long = { ...board, agents: board.agents.map((one, at) => ({ ...one, name: `${one.name}, with a name that takes two lines`, status: ['completed', 'failed', 'killed'][at] ?? one.status })) }
  for (const look of Object.values(LOOKS)) for (const columns of [36, 44]) for (let rows = 12; rows <= 60; rows++) {
    const pane = terminalPane(kit(), shown(look, { board: long }), columns, rows)
    const free = rows - sizeOf(pane, columns).rows
    assert.ok(free < 4 || said(pane).some(line => line.includes('$1.25')), `${look.name}, ${columns}x${rows}: ${free} rows free`)
  }
})

test('beside a chat of 120 columns the pane says how many are done and what all cost, also over a list too long for it, whatever the look', () => {
  for (const [count, working] of [[45, 4], [45, 0], [200, 4], [500, 6]] as const) {
    const { board, gone } = session(count, working)
    const late = new Set(board.agents.slice(-14).map(({ id }) => id)) // of the others none failed
    const agents = board.agents.map(one => (one.status === 'running' || late.has(one.id) ? one : { ...one, status: 'completed' }))
    const calm = { board: { ...board, agents, past: board.past!.map(one => ({ ...one, status: 'completed' })) }, gone: gone.map(({ row, past }) => ({ row: { ...row, status: 'completed' }, past: { ...past, status: 'completed' } })) }
    for (const look of Object.values(LOOKS)) for (const rows of [32, 34, 40]) {
      const pane = terminalPane(kit(), shown(look, calm), 45, rows)
      const drawn = said(pane).join(' ')
      assert.ok(drawn.includes(` ${sceneOf({ view: VIEW, ...calm, now: NOW, manner: 'bars' }).cost} `) && /\d+ done/.test(drawn), `${look.name}, ${count}, ${working} at ${rows}: ${drawn.slice(0, 200)}`)
      assert.ok(isAll(pane, calm.board), `${look.name}, ${count} at ${rows}`)
    }
  }
})

test('the buttons of a pane with no agent yet stand at its end as they do under a list, so in one place under each look', () => {
  for (const look of Object.values(LOOKS)) for (const [columns, rows] of [[45, 34], [80, 40], [100, 24], [45, 14]] as const) for (const more of [{}, { routing: false }]) {
    const pane: any = terminalPane(kit(), shown(look, { board: { routing: true, agents: [], ...more } }), columns, rows)
    const [grows, end] = all(pane, 'Box').find(one => below(one).length === 2 && below(one)[0].props?.overflowY)?.props.children ?? []
    assert.deepEqual([below(grows).length, all(end, 'Button').length], [0, buttons(pane).length], `${look.name}, ${columns} by ${rows}`)
    assert.ok(sizeOf(pane, columns).rows <= rows)
  }
})

test('a narrow pane with no agent keeps its three buttons where the sign, the name and what it is for leave them room', () => {
  for (const [columns, rows] of [[24, 12], [25, 11], [26, 10], [28, 10], [30, 10], [31, 8], [33, 8]] as const) {
    const pane = terminalPane(kit(), shown(LOOKS.cast!, { board: { model: 'claude-opus-5-6', routing: true, agents: [] } }), columns, rows)
    assert.equal(all(pane, 'Button').length, 3, `${columns} by ${rows}`)
  }
})

test('the button for the look comes right after the first one under each look, so a second click in its place puts no failure away', () => {
  for (const look of Object.values(LOOKS)) for (const [count, working] of [[5, 2], [45, 4], [200, 4]] as const) for (const columns of [44, 49, 80]) for (const rows of [24, 34, 50]) {
    const pane: any = terminalPane(kit(), shown(look, session(count, working)), columns, rows)
    const keys = buttons(pane)
    assert.deepEqual(keys.slice(keys.indexOf('route-off')).slice(0, 2), ['route-off', `look-${look.name}`], `${look.name}, ${count}, ${columns} by ${rows}`)
  }
})

test('beside a chat of 120 columns the board and the tide name each model, also with 200 agents', () => {
  const { board, gone } = session(200, 4)
  for (const look of [LOOKS.board, LOOKS.tide]) for (const colorless of [{}, { colorless: true as const }]) {
    const drawn = said(terminalPane(kit(), shown(look, { view: { ...VIEW, ...colorless }, board, gone }), 49, 60))
    assert.ok(drawn.some(line => ['Haiku 50', 'Sonnet 50', 'Opus 50', 'Fable 50'].every(one => line.includes(one))), `${look.name}\n${drawn.slice(0, 14).join('\n')}`)
  }
})

test("before the first agent the narrowest pane of an app has each look's words in lines of their own, with the mark on the first", () => {
  const rungs = FAMILIES.map(name => ({ name, work: `work for ${name}` }))
  for (const look of Object.values(LOOKS)) {
    const drawn = look.app(kit(), sceneOf({ view: { ...VIEW, rungs }, board: { agents: [] }, manner: 'app' }), 220, 104) as any
    const lines = all(drawn, 'Box').filter(({ props }) => props.flexWrap === 'nowrap')
    assert.deepEqual(lines.map(one => said(one).join('').replace(/\s*·?\s+(?=work)/, ': ').trim()), [...FAMILIES].reverse().map(name => `${name[0]!.toUpperCase()}${name.slice(1)}: work for ${name}`), look.name)
    assert.ok(lines.every(({ props }) => props.alignItems === 'flex-start' && all(props.children, 'Box').every(one => typeof one.props.width !== 'number')), `${look.name}: no column of a fixed width takes the room`)
    assert.ok(all(drawn, 'Svg').every(({ props }) => !props.source.includes('<text')), `${look.name}: no picture shrinks its words`)
  }
})

test("with agents too no look shrinks its words in an app's narrowest pane, and each says how many ran on a model", () => {
  const { board, gone } = session(45, 4)
  for (const look of Object.values(LOOKS)) {
    const drawn = look.app(kit(), sceneOf({ view: VIEW, board, gone, now: NOW, manner: 'app' }), 220, 104) as any
    assert.ok(all(drawn, 'Svg').every(({ props }) => !props.source.includes('<text') || props.width <= 104), `${look.name}: no picture shrinks its words`)
    for (const [name, count] of [['Opus', 11], ['Haiku', 12]] as const) assert.match(said(drawn).join(' ').split(name).at(-1)!, new RegExp(`^[^A-Z]*\\b${count}\\b`), look.name)
  }
})
