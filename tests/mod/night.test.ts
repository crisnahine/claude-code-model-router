// The night shift: that its house counts each agent, keeps its size, shows a failure without color too, and moves only while something happens.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Shown } from '../../plugins/model-router/hooks/view/facts.ts'
import type { Agent, Board, Gone, Routes } from '../../plugins/model-router/hooks/view/ladder.ts'
import type { Look } from '../../plugins/model-router/hooks/view/looks/look.ts'
import type { Manner } from '../../plugins/model-router/hooks/view/marks.ts'
import { ACTS, all, kit, MINUTE, MOVING, NOW, past, raw, said, sizeOf } from './drawing.ts'

const { appPane } = await import('../../plugins/model-router/hooks/view/app.ts')
const { drawStatus } = await import('../../plugins/model-router/hooks/view/draw.ts')
const { sightOf } = await import('../../plugins/model-router/hooks/view/ladder.ts')
const { terminalPane } = await import('../../plugins/model-router/hooks/view/terminal.ts')
const { GROUND } = await import('../../plugins/model-router/hooks/view/svg.ts')
const { sceneOf } = await import('../../plugins/model-router/hooks/view/looks/scene.ts')
const { houseOf, night } = await import('../../plugins/model-router/hooks/view/looks/night.ts')
const { houseRows, lampOf, NIGHT, SAID, windowsOf } = await import('../../plugins/model-router/hooks/view/looks/night-house.ts')

const FAMILIES = ['haiku', 'sonnet', 'opus', 'fable']
const MODELS = ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6']
const VIEW: Routes = { session: { model: 'opus', effort: 'medium' }, rungs: FAMILIES.map(name => ({ name, work: `work for ${name}` })), routes: { moved: { model: 'haiku', was: 'opus', why: 'it only finds' } } }
/** `count` agents, the last `working` of them at work, as the board has them: 30 or more have a row and the others are counted. */
function session(count: number, working = Math.min(count, 3)): { board: Board; gone: Gone[] } {
  const agents = Array.from({ length: count }, (_, at): Agent => ({
    id: `a${at}`, name: `task ${at}`, model: MODELS[at % 3]!, usd: 6.25, started: NOW - (count - at) * 3 * MINUTE,
    ...(at >= count - working ? { status: 'running' } : { status: at % 11 === 4 ? 'failed' : at % 17 === 6 ? 'killed' : 'completed', ms: 2 * MINUTE }),
  }))
  const kept = Math.max(30, working)
  const gone = agents.slice(0, -kept).map(row => ({ row, past: { at: new Date(row.started! + row.ms!).setMinutes(0, 0, 0), status: row.status, model: FAMILIES[MODELS.indexOf(row.model!)]!, count: 1, usd: 6.25 } }))
  return { board: { model: 'claude-opus-5-6', routing: true, ...(working ? { now: NOW } : {}), agents: agents.slice(-kept), ...(gone.length ? { past: gone.map(({ past }) => past) } : {}) }, gone }
}
const COUNTS = [0, 1, 5, 45, 200, 500]
const scene = (count: number, manner: Manner = 'bars', working?: number, seen?: string[]) => sceneOf({ view: VIEW, ...session(count, working), now: NOW, manner, ...(seen ? { seen } : {}) })
const drawing = (count: number, width: number, size: 'tall' | 'low' = 'tall', manner: Manner = 'bars'): string[] | undefined => houseRows(houseOf(scene(count, manner)), width, size, manner)?.map(cells => cells.map(({ text }) => text).join(''))
const shown = (look: Look, more: Partial<Shown>): Shown => ({ view: VIEW, manner: 'bars', now: NOW, look, acts: ACTS, ...more })

test('the house keeps its size from one agent to 500, and its windows with the number beside them are all of them', () => {
  for (const width of [34, 44, 66, 95, 160]) {
    const [few, ...others] = COUNTS.slice(1).map(count => drawing(count, width)!)
    for (const lines of others) assert.deepEqual([lines.length, lines[0]], [few!.length, few![0]], `${width}`)
  }
  for (const count of COUNTS) for (const width of [34, 66, 95]) for (const size of ['tall', 'low'] as const) for (const [at, model] of scene(count).models.entries()) {
    const line = drawing(count, width, size)!.find(text => text.slice(2).toLowerCase().startsWith(model.name))!
    const more = /\+(\d+)/.exec(line)?.[1]
    assert.equal((line.match(/[▆▂✗▬□]/g) ?? []).length + Number(more ?? 0), model.count, `floor ${at} of ${count} at ${width}, ${size}: ${line}`)
    if (model.count) assert.match(line, new RegExp(` ${model.count}(?: |$)`))
    if (more) assert.match(line, /\+\d+ +│/, 'the number stands clear of the wall')
  }
})

test('a narrow house is as high before the first agent as after it, with the work of each model in words under it', () => {
  const works: Routes = { ...VIEW, rungs: ['finding one thing, running checks', 'full lists, rules, clear briefs', 'design, review, research', 'when Claude names it'].map((work, at) => ({ name: FAMILIES[at]!, work })) }
  for (const width of [34, 44, 52, 95]) for (const at of [0, 1]) {
    const [empty, first] = [0, 1].map(count => night.terminal(kit(), sceneOf({ view: works, ...session(count), now: NOW, manner: 'bars' }), width)[at]!) as [any, any]
    assert.deepEqual(...([empty, first].map(({ drawn }) => all(drawn, 'Client').map(({ props }) => props.height)) as [number[], number[]]), `${width}`)
    assert.equal(sizeOf(empty.drawn, width).rows, empty.rows, `${width}`)
    for (const { work } of works.rungs!) assert.ok(said(empty.drawn).join(' ').replace(/[ │]+/g, ' ').includes(work!.split(' ')[0]!), `${width}: ${work}`)
  }
})

test('where windows run out, those at work and those that failed keep theirs, and the oldest dark ones go first', () => {
  const rooms = [...Array.from({ length: 12 }, (_, at) => ({ id: `d${at}`, light: 'dark' as const })), { id: 'bad', light: 'failed' as const }, { id: 'old', light: 'working' as const }]
  const { rooms: kept, more } = windowsOf({ rooms, count: 90 }, 8, () => 2)
  assert.deepEqual([kept.map(({ id }) => id), more], [['d0', 'd1', 'd2', 'd3', 'bad', 'old'], 84])
  const crowd = [...Array.from({ length: 40 }, (_, at) => ({ id: `w${at}`, light: 'working' as const })), { id: 'bad', light: 'failed' as const }]
  assert.ok(windowsOf({ rooms: crowd, count: 41 }, 10, () => 2).rooms.some(({ id }) => id === 'bad'), 'a failure is in sight on a floor full of work')
  const mixed = [{ id: 'old', light: 'stopped' as const }, { id: 'late', light: 'stopped' as const }, { id: 'bad', light: 'failed' as const }, { id: 'w', light: 'working' as const }]
  assert.deepEqual([1, 2].map(slots => windowsOf({ rooms: mixed, count: 160 }, slots, () => 0).rooms.map(({ id }) => id)), [['bad'], ['bad', 'w']], 'a stopped agent takes no window from a failed one')
  assert.deepEqual(windowsOf({ rooms: rooms.slice(0, 3), count: 3 }, 8, () => 2).more, 0)
})

test('each state has a window of its own without color, and a failure that was seen goes dark', () => {
  for (const manner of ['bars', 'plain'] as const) {
    const rooms = (['working', 'waiting', 'failed', 'stopped', 'dark'] as const).map(light => ({ id: light, light }))
    const row = houseRows({ floors: [{ name: 'opus', isOut: false, count: 5, cost: '', rooms }], lift: 0, from: {} }, 60, 'tall', manner)![1]!.map(({ text }) => text).join('')
    assert.equal(new Set(manner === 'bars' ? row.match(/[▆▂✗▬□]/g) : /[*~x#.]( [*~x#.]){4}/.exec(row)?.[0].split(' ')).size, 5, row)
  }
  const lights = (seen?: string[]): string[] => houseOf(scene(45, 'bars', 3, seen)).floors.flatMap(({ rooms }) => rooms.filter(({ light }) => light === 'failed').map(({ id }) => id!))
  const [first] = lights()
  assert.ok(first)
  assert.ok(!lights([`${first} ${2 * MINUTE}`]).includes(first))
})

test('it keeps to its width in every pane, and draws ASCII alone where the terminal asks for that', () => {
  for (const count of COUNTS) for (const manner of ['bars', 'plain'] as const) for (const [columns, rows] of [[28, 12], [40, 24], [56, 50], [80, 24], [100, 30], [120, 60]] as const) {
    const [all, name] = [session(count), `${count} at ${columns}x${rows}, ${manner}`]
    const pane: any = terminalPane(kit(), shown(night, { ...all, manner }), columns, rows)
    assert.ok(past(pane, columns) <= 0, name)
    if (count <= 5 && rows >= 24) assert.ok(sizeOf(pane, columns).rows <= rows, name)
    for (const { drawn, rows: high } of night.terminal(kit(), scene(count, manner), columns)) {
      const lines = raw(drawn)
      assert.equal(lines.length, high, name)
      for (const line of lines) assert.ok(line.length <= columns && (manner === 'bars' || /^[\x20-\x7e]*$/.test(line)), `${name}: ${line}`)
    }
  }
  assert.deepEqual(night.terminal(kit(), scene(45), 95).map(({ rows }) => rows), [10, 4, 1])
  assert.deepEqual(night.terminal(kit(), scene(0), 24), [], 'a narrow pane with no agent has no picture')
})

type Told = Pick<Agent, 'id' | 'model'> & Partial<Agent>
/** The moving part as Claude Code runs it: one state, one timer, and `beat` for a beat of it. */
function moving(more: { isMotionReduced?: boolean; isWindowFocused?: boolean } = {}) {
  let [tick, timers] = [undefined as (() => void) | undefined, 0]
  const surface: any = { elements: kit(), isWindowFocused: true, isMotionReduced: false, state: undefined, setState(state: unknown) { this.state = state },
    every: (_: number, act: () => void) => { tick = act; timers++; return () => { tick = undefined; timers-- } }, ...more }
  let props: any
  const lines = (): string[] => raw(MOVING['./night-moving.ts']!(props, surface))
  return {
    surface,
    timers: () => timers,
    show(agents: Told[], size: 'tall' | 'low' = 'tall') {
      const board = { now: NOW, agents: agents.map(one => ({ name: one.id, status: 'running', started: NOW, ...one })) }
      props = { house: houseOf(sceneOf({ view: VIEW, board, now: NOW, manner: 'bars' })), width: 60, size, manner: 'bars' }
      return lines()
    },
    beat() { tick?.(); return lines() },
    /** The pictures until it rests. */
    rest() { const all: string[][] = []; while (timers && all.length < 100) all.push(this.beat()); return all },
  }
}
const [FIND, FIX, PLAN]: Told[] = [{ id: 'find', model: 'haiku' }, { id: 'fix', model: 'sonnet' }, { id: 'plan', model: 'opus' }] as const
/** The row that the porter's head is on. */
const porterAt = (lines: string[]): number => lines.findIndex(line => line.includes('▗▟█▙▖'))
const floorOf = (lines: string[], name: string): string => lines.find(line => line.includes(name))!

test('the lift brings an agent that starts to its floor, its window lights up there, and then nothing runs', () => {
  const house = moving()
  assert.equal(porterAt(house.show([FIND!])), 7)
  assert.equal(house.timers(), 0, 'what stood there before the pane opened does not move')
  const first = house.show([FIND!, PLAN!])
  assert.deepEqual([porterAt(first), house.timers()], [7, 1])
  assert.match(floorOf(first, 'Opus'), /□/)
  const ride = house.rest()
  assert.deepEqual([...new Set(ride.map(porterAt))], [6, 5, 4, 3], 'a row at a time')
  assert.match(floorOf(ride.at(-1)!, 'Opus'), /▆/)
  assert.ok(ride.slice(0, 3).every(lines => /□/.test(floorOf(lines, 'Opus'))), 'dark until he is there')
  assert.equal(house.timers(), 0)
  assert.deepEqual(house.show([FIND!, PLAN!]), ride.at(-1), 'the next picture of the same session is the same')
  assert.equal(house.timers(), 0)
})

test('he fetches a moved agent from the floor its call would have gone to, and the way stands for a moment', () => {
  const house = moving()
  house.show([FIX!])
  const ride = [house.show([FIX!, { ...FIND!, call: 'moved' }]), ...house.rest()]
  const stops = ride.map(porterAt).filter((row, at, rows) => row !== rows[at - 1])
  assert.deepEqual(stops, [5, 4, 3, 4, 5, 6, 7], 'from Sonnet up to Opus, then down to Haiku')
  assert.match(floorOf(ride[2]!, 'Opus'), /││/)
  assert.doesNotMatch(floorOf(ride[2]!, 'Fable'), /││/)
  assert.doesNotMatch(ride.at(-1)!.join('\n'), /││/)
})

test('a light goes out as an agent ends and flickers before a failure shows', () => {
  for (const [status, end] of [['completed', '□'], ['failed', '✗'], ['killed', '▬']] as const) {
    const house = moving()
    house.show([PLAN!, FIND!])
    const seen = [house.show([{ ...PLAN!, status, ms: 5 }, FIND!]), ...house.rest()].map(lines => /[▆▄▂□✗▬]/.exec(floorOf(lines, 'Opus'))![0])
    assert.deepEqual(seen, status === 'completed' ? ['▆', '▄', '▂', '□'] : ['▆', '□', '▆', '□', '□', end], status)
    assert.equal(house.timers(), 0)
  }
})

test('nothing moves where motion is reduced or the window is not in front, and it stops where that changes on the way', () => {
  for (const still of [{ isMotionReduced: true }, { isWindowFocused: false }]) {
    const house = moving(still)
    house.show([FIND!])
    const lines = house.show([FIND!, PLAN!])
    assert.deepEqual([porterAt(lines), house.timers()], [3, 0])
    assert.match(floorOf(lines, 'Opus'), /▆/)
  }
  const house = moving()
  house.show([FIND!])
  house.show([FIND!, PLAN!])
  house.surface.isWindowFocused = false
  assert.equal(porterAt(house.beat()), 3)
  assert.equal(house.timers(), 0)
})

test('many starts and ends in a row leave no timer and the picture that a fresh pane draws', () => {
  const house = moving()
  let agents: Told[] = []
  for (let at = 0; at < 40; at++) {
    agents = [...agents.map((one, n) => (n === at - 3 ? { ...one, status: n % 5 ? 'completed' : 'failed', ms: 5 } : one)), { id: `a${at}`, model: FAMILIES[(at * 7) % 4]!, ...(at % 4 === 0 ? { call: 'moved' } : {}) }]
    house.show(agents, at % 3 ? 'tall' : 'low')
    if (at % 2) house.beat()
    assert.ok(house.timers() <= 1)
  }
  house.show(agents)
  assert.deepEqual(house.rest().at(-1), moving().show(agents))
  assert.equal(house.timers(), 0)
})

// What stands in a picture for an app, read back from its source.
/** The house as it is drawn. A pane with no room for it has none. */
const pictureAt = (count: number, width: number, working?: number, agents?: Agent[]): any => {
  const props = (night.app(kit(), agents ? sceneOf({ view: VIEW, board: { now: NOW, agents }, now: NOW, manner: 'app' }) : scene(count, 'app', working), width) as any)?.props
  return props?.source ? props : undefined
}
const light = (color: string): number => [1, 3, 5].map(at => Number.parseInt(color.slice(at, at + 2), 16) / 255).map(one => (one <= 0.04045 ? one / 12.92 : ((one + 0.055) / 1.055) ** 2.4)).reduce((sum, one, at) => sum + one * [0.2126, 0.7152, 0.0722][at]!, 0)
const contrast = (a: string, b: string): number => { const [low, high] = [light(a), light(b)].sort((x, y) => x - y); return (high! + 0.05) / (low! + 0.05) }

test('in an app the house has its own night, says all it shows in words, and its words can be read', () => {
  for (const count of COUNTS) for (const width of [120, 220, 289, 400, 900, 1600]) {
    const [picture, { models }] = [pictureAt(count, width), scene(count, 'app')]
    if (!picture) { assert.ok(width < 280, `${count} at ${width}`); continue }
    const { source, alt } = picture
    const open: string[] = []
    for (const [, end, tag, own] of source.matchAll(/<(\/?)([a-z]\w*)[^>]*?(\/?)>/gi)) end ? assert.equal(open.pop(), tag) : own || open.push(tag)
    assert.deepEqual(open, [])
    assert.equal(new RegExp(`^<svg [^>]*width="${width}"`).test(source), true)
    for (const [, color] of source.matchAll(/<text [^>]*fill="(#\w+)"/g)) for (const ground of [GROUND, NIGHT]) assert.ok(contrast(color, ground) >= 4.5, `${color} on ${ground}`)
    for (const [, x] of source.matchAll(/<text x="([\d.]+)"/g)) assert.ok(Number(x) >= 0 && Number(x) < width)
    for (const { name, count: ran } of models) if (ran) assert.match(alt, new RegExp(`${name}: ${ran}[,.]| ${name}`, 'i'))
    assert.equal([...alt.matchAll(/(\d+) (?:working|failed|stopped|done)/g)].reduce((sum: number, [, n]: any) => sum + Number(n), 0), count, alt)
  }
  for (const color of [SAID, ...FAMILIES.map(lampOf)]) assert.ok(contrast(color, NIGHT) >= 4.5, color)
})

test('the words on the floors of an empty house stand apart in each pane of an app', () => {
  for (let width = 260; width <= 900; width += 7) {
    const source = pictureAt(0, width)?.source
    if (!source) continue
    const rows = [...source.matchAll(/<text x="([\d.]+)" y="([\d.]+)" font-size="11.5"/g)].map(([, , y]) => Number(y)).sort((a, b) => a - b)
    assert.ok(rows.length >= 4 && rows.every((y, at) => !at || y - rows[at - 1]! >= 13), `${width}: ${rows}`)
  }
})

test('before the first agent an app says what work each model gets, also in a pane with no room for the house', () => {
  const rungs = VIEW.rungs!.map(one => (one.name === 'fable' ? { name: 'fable', out: 'above your limit' } : one))
  for (const width of [120, 220, 240, 400, 700]) {
    const drawn = JSON.stringify(night.app(kit(), sceneOf({ view: { ...VIEW, rungs }, board: { agents: [] }, now: NOW, manner: 'app' }), width))
    for (const one of rungs) assert.ok(('out' in one ? one.out! : (one as { work: string }).work).split(' ').every(word => drawn.includes(word)), `${width}: ${one.name}`)
  }
})

test("in an app's narrow pane a line stands for the house, and in a low one the agents come first", () => {
  assert.ok(pictureAt(45, 240).source.includes('height="34"'))
  assert.equal(pictureAt(0, 240), undefined, 'before the first agent the models stand in lines')
  const counted = (width: number, ...counts: number[]): number => {
    const agents = counts.flatMap((count, at) => Array.from({ length: count }, (_, n): Agent => ({ id: `${at} ${n}`, name: 'a task', model: FAMILIES[at]!, status: 'completed', started: NOW - MINUTE, ms: 1000 })))
    return (night.app(kit(), sceneOf({ view: VIEW, board: { agents }, now: NOW, manner: 'app' }), width) as any).props.source.split('stroke-opacity').length - 1
  }
  for (let width = 220; width < 280; width += 20) assert.ok([0, 4].includes(counted(width, 8, 15, 15, 7)), `at ${width} each model has its window or none has`)
  const pane: any = appPane(kit(), shown(night, { ...session(45), manner: 'app' }), 'vscode', 28, 12)
  const order = JSON.stringify(pane)
  assert.ok(order.includes('A house with a floor'))
  assert.ok(order.indexOf('agent-a44') < order.indexOf('A house with a floor'))
})

test("in an app's line a model with a failed agent or one at work keeps its window where others lose theirs", () => {
  const ran = (model: string, count: number, status: string): Agent[] => Array.from({ length: count }, (_, at) => ({ id: `${model}${at}`, name: 'a task', model, status: at ? 'completed' : status, started: NOW - 9 * MINUTE, ms: MINUTE }))
  const agents = [...ran('claude-opus-5-6', 17, 'failed'), ...ran('claude-sonnet-5-6', 1, 'completed'), ...ran('claude-haiku-5-5', 1, 'completed'), ...ran('claude-fable-5-2', 1, 'completed'), ...ran('nova-9', 1, 'completed')]
  for (let width = 170; width < 280; width += 5) {
    const source = pictureAt(0, width, 0, agents)?.source
    if (!source) continue
    const [windows, crosses] = [[...source.matchAll(/stroke-opacity=".75"/g)].length, [...source.matchAll(/m0-4.6l-4.5 4.6/g)].length]
    assert.ok(crosses || !windows, `${width}: ${windows} dark windows and no cross`)
    if (width === 230) assert.equal(crosses, 1)
    assert.ok([...source.matchAll(/<text x="([\d.]+)"[^>]*>(\d+)</g)].every(([, x, count]) => Number(x) + 7.5 * count!.length <= width), `${width}`)
  }
})

test('an app plays only what has just happened, once, and draws the same picture while the clock and the cost of its work run on', () => {
  const agents = (ago: number): Agent[] => [{ id: 'old', name: 'old', model: 'sonnet', status: 'completed', started: NOW - MINUTE, ms: 1000 }, { id: 'new', name: 'new', model: 'haiku', call: 'moved', status: 'running', started: NOW - ago, usd: ago }]
  const [fresh, later, rest] = [100, 3900, 4100].map(ago => pictureAt(0, 400, 0, agents(ago)).source)
  assert.match(fresh, /class="lift"/)
  assert.match(fresh, /class="way"/)
  assert.match(fresh, /prefers-reduced-motion:reduce/)
  assert.doesNotMatch(fresh, /infinite/)
  assert.equal(later, fresh)
  assert.doesNotMatch(rest, /<style>/)
  assert.doesNotMatch(pictureAt(45, 400).source, /<style>/)
})

test('the sign has a lit window for each agent at work, a mark for each failure, and a dark window at rest', () => {
  const sign = (count: number, working: number, manner: Manner = 'bars'): string => night.sign(scene(count, manner, working)).map(({ text }) => text).join('')
  assert.equal(sign(0, 0), '□ ')
  assert.equal(sign(3, 3), '▌▌▌ ')
  assert.match(sign(20, 9), /^▌{6}[✗■]{1,3} $/)
  assert.match(sign(20, 9, 'plain'), /^[\x20-\x7e]+$/)
  assert.deepEqual(['app', 'spoken'].map(manner => sign(5, 2, manner as Manner)), ['', ''])
})

test('a failure that the person has seen leaves the line under the prompt, and is a dark window in the house of one line too', async () => {
  const failed = { ...session(1, 0).board.agents[0]!, status: 'failed' }
  const seen = [sightOf(failed)]
  const under = async (unfolded?: { id: null; seen: string[] }): Promise<string> => {
    const state: Record<string, unknown> = { routes: VIEW, board: { routing: true, agents: [failed] }, unfolded }
    const $ = { state: { get: async ({ key }: { key: string }) => ({ value: state[key] }) }, session: { info: async () => ({}) }, ui: { resolve: () => kit() } }
    return raw(await drawStatus($ as any, { surface: 'terminal', props: { text: null, maxRows: 3, columns: 100 } } as any, null as any, night) as any).join('')
  }
  assert.match(await under(), /^✗ /)
  assert.match(await under({ id: null, seen }), /^□ /)
  const line = (more: object): string => raw(night.terminal(kit(), sceneOf({ view: VIEW, board: { routing: true, agents: [failed] }, now: NOW, manner: 'bars', ...more }), 60).at(-1)!.drawn as any).join('')
  assert.deepEqual([line({}), line({ seen })], ['Haiku ✗1', 'Haiku □1'])
})
