// The board, a look of the pane: what its large figures and its table say, that everything keeps to its room, and when it flips.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Shown } from '../../plugins/model-router/hooks/view/facts.ts'
import type { Agent, Board, Past, Routes } from '../../plugins/model-router/hooks/view/ladder.ts'
import type { Manner } from '../../plugins/model-router/hooks/view/marks.ts'
import { ACTS, all, kit, listed, MINUTE, MOVING, NOW, past, raw, said } from './drawing.ts'
import type { Node } from './drawing.ts'

const { appPane } = await import('../../plugins/model-router/hooks/view/app.ts')
const { terminalPane } = await import('../../plugins/model-router/hooks/view/terminal.ts')
const { sumOf } = await import('../../plugins/model-router/hooks/core/usage.ts')
const { lookNamed } = await import('../../plugins/model-router/hooks/view/looks/index.ts')
const { cellsOf } = await import('../../plugins/model-router/hooks/view/marks.ts')
const { sceneOf } = await import('../../plugins/model-router/hooks/view/looks/scene.ts')
const { boardLines, faceOf } = await import('../../plugins/model-router/hooks/view/looks/board-lines.ts')
const [BOARD, LADDER] = [lookNamed('board'), lookNamed('ladder')]
const Moving = MOVING['./board-moving.ts']!

const MODELS = ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6', 'claude-fable-5-2']
const VIEW: Routes = { session: { model: 'opus', effort: 'medium' }, rungs: ['haiku', 'sonnet', 'opus', 'fable'].map(name => ({ name, work: `work for ${name}` })), routes: { t0: { model: 'haiku', was: 'opus', why: 'it only finds and reads' } } }
const shown = (more: Partial<Shown> = {}): Shown => ({ view: VIEW, manner: 'bars', now: NOW, look: BOARD, acts: ACTS, ...more })
/** A session of `count` agents, the last three at work. Those over 30 are counted alone. */
function session(count: number, usd = 0.25): Board {
  const agents = Array.from({ length: Math.min(30, count) }, (_, at): Agent => ({
    id: `a${at}`, name: `task ${at}`, model: MODELS[at % 4]!, call: `t${at % 4}`, usd, started: NOW - (31 - at) * MINUTE,
    ...(at >= Math.min(30, count) - 3 ? { status: 'running' } : { status: at % 11 === 4 ? 'failed' : 'completed', ms: MINUTE }),
  }))
  const gone = count - agents.length
  const over: Past[] = gone ? [{ at: new Date(NOW - 3 * 60 * MINUTE).setMinutes(0, 0, 0), status: 'completed', model: 'opus', count: gone, usd: gone * usd }] : []
  return { model: MODELS[2]!, routing: true, ...(count ? { now: NOW } : {}), agents, ...(over.length ? { past: over } : {}) }
}
const pane = (board: Board, columns: number, rows: number, more: Partial<Shown> = {}): any => terminalPane(kit(), shown({ board, ...more }), columns, rows)
const clientOf = (drawn: any): Node | undefined => all(drawn, 'Client')[0]

// The large figures read back, by the shapes a person sees.
const SHAPES: Record<string, Record<string, string>> = {
  bars: { '▛▜▌▐▙▟': '0', '▗▌ ▌▗▙': '1', '▀▜▛▀▙▄': '2', '▀▜▝▜▄▟': '3', '▌▐▀▜ ▐': '4', '▛▀▀▜▄▟': '5', '▛▀▛▜▙▟': '6', '▀▜ ▞ ▌': '7', '▛▜▛▜▙▟': '8', '▛▜▀▜▄▟': '9' },
  plain: { ' _ | ||_|': '0', '     |  |': '1', ' _  _||_ ': '2', ' _  _| _|': '3', '   |_|  |': '4', ' _ |_  _|': '5', ' _ |_ |_|': '6', ' _   |  |': '7', ' _ |_||_|': '8', ' _ |_| _|': '9' },
}
function figures(rows: readonly string[], manner: 'bars' | 'plain'): string {
  const wide = manner === 'bars' ? 2 : 3
  let [text, at] = ['', 0]
  while (at < rows[0]!.length) {
    const mark = ({ '▖': '.', '.': '.', '▞': ',', ',': ',' } as Record<string, string>)[rows[2]![at]!]
    if (mark && rows[0]![at] === ' ' && rows[1]![at] === ' ') { text += mark; at += 2; continue }
    const one = SHAPES[manner]![rows.map(row => row.slice(at, at + wide)).join('')]
    assert.ok(one, `no figure: ${JSON.stringify(rows.map(row => row.slice(at, at + wide)))}`)
    text += one
    at += wide + 1
  }
  return text
}
/** The counts in the first three lines: each large number stands left of its word. */
function read(lines: readonly { text: string }[][], manner: 'bars' | 'plain'): Record<string, string> {
  const found: Record<string, string> = {}
  const parts = lines.slice(0, 3)
  const before = (at: number): number => at - (parts[2]![at - 1]!.text === ' ' ? 2 : 3) // a failure has its mark before the word
  parts[2]!.forEach(({ text }, at) => {
    if (!['working', 'failed', 'done'].includes(text)) return
    const start = parts[2]!.slice(0, before(at)).reduce((sum, one) => sum + one.text.length, 0)
    found[text] = figures(parts.map(row => row.map(one => one.text).join('').slice(start, start + parts[2]![before(at)]!.text.length)), manner)
  })
  const [last] = parts[2]!.slice(-1)
  const end = parts.map(row => row.map(one => one.text).join(''))
  if (end[0]!.includes('$')) found.cost = figures(end.map(row => row.slice(row.length - last!.text.length)), manner)
  return found
}

test('the large figures are the counts and the cost of the session, however many agents it has', () => {
  for (const manner of ['bars', 'plain'] as const) {
    for (const count of [5, 45, 200, 500]) {
      const { props } = clientOf(pane(session(count, 1.27), 160, 60, { manner }))!.props
      const failed = [...Array(Math.min(30, count) - 3).keys()].filter(at => at % 11 === 4).length
      assert.deepEqual(read(boardLines(props.face, 'airy', 110, manner), manner), { working: '3', failed: `${failed}`, done: `${count - 3 - failed}`, cost: (count * 1.27).toFixed(2) }, `${count} as ${manner}`)
    }
  }
})

test('the board reads each sum as `sumOf` writes it, one that is only the least too', () => {
  for (const usd of [0.42, 12, 1285.57]) for (const isOpen of [false, true]) {
    const lines = boardLines({ counts: { working: 3 }, spent: sumOf(usd, isOpen), models: [] }, 'airy', 110, 'bars')
    assert.deepEqual([Number(read(lines, 'bars').cost?.replace(',', '')), lines.flat().some(({ text }) => text === 'at least')], [usd, isOpen])
  }
})

test('a sum of thousands has a comma that nobody can read as a point, with its cents and without', () => {
  const face = { counts: { working: 3 }, spent: '$1,285.57', models: [] }
  for (const manner of ['bars', 'plain'] as const) {
    const widths = [...Array(90).keys()].map(at => at + 30)
    const costs = widths.map(width => boardLines(face, 'airy', width, manner)).filter(lines => lines[0]?.some(({ text }) => text === '$')).map(lines => read(lines, manner).cost)
    assert.deepEqual([...new Set(costs)], ['1,286', '1,285.57'], manner)
  }
})

const NAMES = ['short', '查找所有调用 keepCounted 的函数并且列出来', '🚀 Ship it 🎉 with 👩‍💻 and more', 'x'.repeat(300), 'été', '<b>&amp;"quotes"</b>', 'Test ❤️ hearts ⚠️ warn']
const COSTS = [0.0004, 0.42, 5400, 99.99, undefined, 1272.04, 12]
const odd: Board = { ...session(0), now: NOW, agents: NAMES.map((name, at): Agent => ({
  id: `o${at}`, name, ...(at === 4 ? {} : { model: at === 5 ? 'some-very-long-model-name-of-a-gateway' : MODELS[at % 4]! }), ...(COSTS[at] === undefined ? {} : { usd: COSTS[at]! }), started: NOW - (at + 1) * 99 * MINUTE, ...(at < 3 ? { status: 'running' } : { status: ['failed', 'killed', 'completed'][at % 3]!, ms: 98 * MINUTE }),
})) }

test('nothing stands past its edge or is taller than it says, at any size and in any manner', () => {
  const sessions: Board[] = [0, 1, 5, 45, 200, 500].map(count => session(count, 11)).concat(odd)
  for (const board of sessions) {
    for (const manner of ['bars', 'plain'] as Manner[]) {
      for (const [columns, rows] of [[28, 12], [40, 24], [57, 24], [64, 20], [66, 50], [80, 24], [100, 30], [120, 50], [200, 60]] as const) {
        const drawn = pane(board, columns, rows, { manner })
        const where = `${board.agents.length} agents at ${columns}x${rows}, ${manner}`
        assert.ok(past(drawn, columns) <= 0, where)
        const { own, grouped } = listed(drawn, board.agents)
        assert.equal(own.length + grouped, board.agents.length + (board.past?.[0]?.count ?? 0), where)
        const client = clientOf(drawn)
        if (client) {
          const { face, size, width } = client.props.props
          const lines = boardLines(face, size, width, manner)
          assert.equal(lines.length, client.props.height, where)
          for (const line of lines) assert.ok(line.reduce((sum, { text }) => sum + cellsOf(text), 0) <= width, `${where}: ${line.map(({ text }) => text).join('')}`)
        }
        if (manner === 'plain') assert.doesNotMatch(raw(drawn).join('\n').replaceAll(/[\u00a0]/g, ' ').split('\n').filter(line => !NAMES.some(name => line.includes(name.slice(0, 4)))).join('\n'), /[^\x00-\x7f]/, where)
      }
    }
  }
})

test('the table has the agents of the pane\'s own list in the same order, and its columns keep their cells for any name and cost', () => {
  for (const board of [session(5), session(45), odd]) {
    const [is, was] = [BOARD, LADDER].map(look => all(pane(board, 100, 60, { look }), 'Button').map(({ props }) => String(props.key).replace(look.name, '')))
    assert.deepEqual(is, was)
  }
  const rows = all(pane(odd, 100, 60), 'Button').filter(({ props }) => String(props.key).startsWith('agent-')).map(button => all(button, 'Box').find(({ props }) => props.columnGap === 1)!)
  assert.equal(rows.length, NAMES.length)
  const widths = rows.map(({ props }) => props.children.map((one: Node) => one.props.width))
  for (const one of widths) assert.deepEqual(one, widths[0])
  assert.equal(widths[0].reduce((sum: number, one: number) => sum + one, 4), rows[0]!.props.width)
  for (const row of rows) {
    for (const cell of row.props.children) assert.ok(raw(cell).reduce((sum: number, text: string) => sum + cellsOf(text), 0) <= cell.props.width, raw(cell).join(''))
  }
  const costs = rows.map(row => raw(row).at(-1)!.trim())
  assert.deepEqual(new Set(costs), new Set(['<$0.001', '$0.420', '$5,400.00', '$99.99', '', '$1,272.04', '$12.00']))
})

test('a pane with no room for the table keeps its own list and says the counts once', () => {
  const own = said(pane(session(45), 50, 40)).join('\n')
  assert.match(own, /3 working ·/)
  assert.doesNotMatch(own, /Runs on|▛▜/)
  assert.equal([...said(pane(session(45), 100, 60)).join('\n').matchAll(/3 working ·/g)].length, 0)
})

test('before the first agent it says what each model is for, and without a price no cost', () => {
  assert.match(said(pane(session(0), 100, 40)).join('\n'), /work for haiku/)
  const free = session(5)
  assert.doesNotMatch(said(pane({ ...free, agents: free.agents.map(({ usd, ...agent }) => agent) }, 100, 40)).join('\n'), /\$|est\./)
})

/** A `Client`'s surface with a clock that the test turns. */
function surfaceOf(more: object = {}): any {
  const surface: any = { elements: kit(), isWindowFocused: true, isMotionReduced: false, state: undefined, timers: new Set(), set: 0, setState: (state: unknown) => { surface.state = state; surface.set++ },
    every: (_: number, beat: () => void) => { surface.timers.add(beat); return () => surface.timers.delete(beat) }, ...more }
  return surface
}
const beat = (surface: any): void => { for (const one of [...surface.timers]) one() }
const propsOf = (board: Board, manner: Manner = 'bars'): any => clientOf(pane(board, 100, 60, { manner }))!.props.props
const ends = (board: Board, change: Partial<Agent>, at = -1): Board => ({ ...board, agents: board.agents.map((agent, n) => (n === (at + board.agents.length) % board.agents.length ? { ...agent, ...change } : agent)) })
const textOf = (surface: any, props: any): string => said(Moving(props, surface)).join('\n')

test('it flips when an agent starts, ends or fails, for less than a second, and then no timer runs', () => {
  const before = session(5)
  const after: [name: string, board: Board][] = [
    ['ends', ends(before, { status: 'completed', ms: 31 * MINUTE })], ['fails', ends(before, { status: 'failed', ms: 31 * MINUTE })],
    ['starts', { ...before, agents: [...before.agents, { id: 'new', name: '一张表 for both', model: MODELS[0]!, call: 't0', status: 'running', started: NOW }] }],
  ]
  for (const [name, board] of after) {
    const surface = surfaceOf()
    Moving(propsOf(before), surface)
    assert.equal(surface.timers.size, 0, 'the first picture stands still')
    const old = textOf(surface, propsOf(before))
    const props = propsOf(board)
    const frames = [textOf(surface, props)]
    assert.equal(surface.timers.size, 1, name)
    for (let n = 0; n < 40 && surface.timers.size; n++) {
      beat(surface)
      frames.push(textOf(surface, props))
      for (const line of boardLines(props.face, props.size, props.width, 'bars', surface.state.turn)) assert.ok(line.reduce((sum: number, { text }: { text: string }) => sum + cellsOf(text), 0) <= props.width)
    }
    assert.ok(frames.length * 70 < 1000, name)
    assert.equal(surface.timers.size, 0, name)
    const still = textOf(surfaceOf(), props)
    assert.equal(frames.at(-1), still)
    assert.notEqual(old, still)
    assert.ok(new Set(frames).size > 8, 'it turns in steps')
    const { set } = surface
    for (let n = 0; n < 5; n++) Moving(props, surface)
    assert.deepEqual([surface.set, surface.timers.size], [set, 0], 'and rests')
  }
})

test('two events in one second leave one timer, and what is said at the end is the last', () => {
  const [one, two] = [session(5), ends(session(5), { status: 'completed', ms: 31 * MINUTE })]
  const three = ends(two, { status: 'failed', ms: 32 * MINUTE }, -2)
  const surface = surfaceOf()
  for (const board of [one, two]) Moving(propsOf(board), surface)
  beat(surface)
  Moving(propsOf(three), surface)
  assert.equal(surface.timers.size, 1)
  while (surface.timers.size) beat(surface)
  assert.equal(textOf(surface, propsOf(three)), textOf(surfaceOf(), propsOf(three)))
})

test('a cost or a clock that grows, reduced motion and a window without focus flip nothing', () => {
  const board = session(5)
  const after = ends(board, { status: 'completed', ms: 31 * MINUTE })
  const quiet = surfaceOf()
  Moving(propsOf(board), quiet)
  Moving(propsOf({ ...ends(board, { usd: 9 }), now: NOW + 5000 }), quiet)
  assert.deepEqual([quiet.timers.size, quiet.set], [0, 1])
  for (const more of [{ isMotionReduced: true }, { isWindowFocused: false }]) {
    const surface = surfaceOf(more)
    Moving(propsOf(board), surface)
    assert.equal(textOf(surface, propsOf(after)), textOf(surfaceOf(), propsOf(after)))
    assert.equal(surface.timers.size, 0)
  }
})

const inApp = (board: Board, more: Partial<Shown> = {}, columns = 60): any => appPane(kit(), shown({ board, manner: 'app', ...more }), 'desktop', columns, 60)
const pictures = (drawn: any): { source: string; alt: string }[] => all(drawn, 'Svg').map(({ props }) => props as { source: string; alt: string })

test('an app has the same figures and the same rows, each state a tile that turns once where it changed', () => {
  const board = session(45)
  const drawn = inApp(board)
  const [working, failed, done] = pictures(drawn).filter(({ alt }) => /^\d+$/.test(alt)).map(({ alt }) => alt)
  assert.deepEqual([working, failed, Number(done)], ['3', '3', 39])
  assert.deepEqual(all(drawn, 'Button').map(({ props }) => props.key), all(inApp(board, { look: LADDER }), 'Button').map(({ props }) => props.key))
  assert.ok(pictures(drawn).every(({ source }) => !source.includes('animation')), 'what changed long ago stands still')
  const now = NOW + 31 * MINUTE
  const fresh = pictures(inApp(ends(session(5), { status: 'failed', ms: now - 500 - session(5).agents[4]!.started! }), { now }))
  assert.deepEqual(fresh.filter(({ source }) => source.includes('animation')).map(({ alt }) => alt), ['2', '1', 'failed'])
  for (const { source } of fresh.filter(({ source }) => source.includes('animation'))) assert.match(source, /prefers-reduced-motion:reduce\)\{[^}]*animation:none/)
  const narrow = said(inApp(board, {}, 34)).join('\n')
  assert.ok(narrow.includes('task 29'), 'a narrow one keeps its cards')
})

test("beside a large number of an app its own word comes first, and what waits or was stopped after it, at each width", () => {
  const board = ends(session(5), { status: 'killed' })
  for (const columns of [34, 48, 90]) {
    const words = said(inApp(board, {}, columns)).join(' ')
    assert.match(words, /failed.{0,3}1 stopped/, String(columns))
  }
})

test('no name of an agent or a model gets into a picture of an app', () => {
  const evil = '"/><script>x</script>'
  const drawn = inApp({ ...session(0), now: NOW, agents: [{ id: 'e', name: evil, model: evil, status: 'running', started: NOW }] })
  for (const { source } of pictures(drawn)) assert.doesNotMatch(source, /script/)
})

test('the last line names the model that an agent was moved from in full', () => {
  for (const [was, name] of [['sonnet', 'Sonnet'], ['opus', 'Opus'], ['fable', 'Fable']] as const) {
    const agents: Agent[] = [{ id: 'a', name: 'find it', model: MODELS[0]!, call: 't0', status: 'running', started: NOW }]
    const face = faceOf(sceneOf({ view: { ...VIEW, routes: { t0: { model: 'haiku', was, why: 'it only finds' } } }, board: { routing: true, now: NOW, agents }, now: NOW, manner: 'bars' }))
    assert.ok(boardLines(face, 'tight', 60, 'bars').some(cells => new RegExp(`from ${name} +15:20$`).test(cells.map(({ text }) => text).join(''))), name)
  }
})

test('a sum too small for large figures stands beside the counts, so that nothing under them moves once it has grown', () => {
  const lines = (spent: string): string[] => boardLines({ ...faceOf(sceneOf({ view: VIEW, board: session(5), now: NOW, manner: 'bars' })), spent }, 'airy', 81, 'bars').map(cells => cells.map(({ text }) => text).join(''))
  const [small, large] = ['<$0.001', '$12.00'].map(lines) as [string[], string[]]
  assert.match(small[2]!, /done .*<\$0\.001 est\.$/)
  assert.deepEqual(small.slice(3), large.slice(3))
})
