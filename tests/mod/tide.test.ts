// The tide: the session as a curve over time, in a terminal and in an app.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Agent, Board, Gone, Routes } from '../../plugins/model-router/hooks/view/ladder.ts'
import type { Manner } from '../../plugins/model-router/hooks/view/marks.ts'
import { all, kit, MINUTE, MOVING, NOW, raw, said, sizeOf } from './drawing.ts'

const { sceneOf } = await import('../../plugins/model-router/hooks/view/looks/scene.ts')
const { tide } = await import('../../plugins/model-router/hooks/view/looks/tide.ts')
const { endsOf, longOf, tideOf } = await import('../../plugins/model-router/hooks/view/looks/tide-curve.ts')

const [SECOND, HOUR] = [1000, 3_600_000]
const [HAIKU, SONNET, OPUS, FABLE] = ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6', 'claude-fable-5-2'] as const
const VIEW: Routes = { session: { model: 'opus' }, rungs: [{ name: 'haiku', work: 'finding one thing' }, { name: 'sonnet', work: 'clear briefs' }, { name: 'opus', work: 'design' }, { name: 'fable', work: 'when named' }], routes: { moved: { model: 'haiku', was: 'opus', why: 'x' } } }

type Given = [model: string, ago: number, ms?: number, status?: string, more?: Partial<Agent>]
/** Agents that began `ago` before now and took `ms`, or still work. All but the last 30 have no row any more. */
function session(given: readonly Given[]): { board: Board; gone: Gone[] } {
  const rows = given.map(([model, ago, ms, status = ms === undefined ? 'running' : 'completed', more], at): Agent => ({ id: `a${at}`, name: `task ${at}`, model, usd: 0.25, started: NOW - ago, status, ...(ms === undefined ? {} : { ms }), ...more }))
  const gone = rows.slice(0, -30).map(row => ({ row, past: { at: 0, status: row.status, model: row.model!.split('-')[1]!, count: 1, usd: 0.25 } }))
  return { board: { model: OPUS, routing: true, agents: rows.slice(-30), ...(rows.some(({ status }) => status === 'running') ? { now: NOW } : {}), ...(gone.length ? { past: gone.map(({ past }) => past) } : {}) }, gone }
}
type More = { manner?: Manner; now?: number; colorless?: true; seen?: string[] }
const scene = (given: readonly Given[], { manner = 'bars', now = NOW, colorless, seen = [] }: More = {}) => sceneOf({ ...session(given), view: { ...VIEW, ...(colorless ? { colorless } : {}) }, manner, now, seen })
const pictures = (given: readonly Given[], width = 80, more: More = {}): any[] => [...tide.terminal(kit(), scene(given, more), width)]
const lines = (given: readonly Given[], width = 80, more: More = {}): string[] => said(pictures(given, width, more)[0].drawn)
const app = (given: readonly Given[], width = 340, more: More = {}): any => tide.app(kit(), scene(given, { manner: 'app', ...more }), width)
const curve = (given: readonly Given[], width = 80, now = NOW) => tideOf(scene(given, { now }), width)
const heights = ({ columns }: ReturnType<typeof tideOf>): (number | null)[] => columns.map(column => column && column.counts.reduce((sum, one) => sum + one, 0))

const FIVE: Given[] = [[OPUS, 55 * MINUTE, 20 * MINUTE], [HAIKU, 50 * MINUTE, MINUTE], [SONNET, 40 * MINUTE, 12 * MINUTE, 'failed'], [OPUS, 30 * MINUTE], [HAIKU, 2 * MINUTE]]
const many = (count: number, working: number): Given[] => Array.from({ length: count }, (_, at): Given => {
  const model = [HAIKU, SONNET, OPUS, FABLE, OPUS][at % 5]!
  return at >= count - working ? [model, (count - at) * MINUTE] : [model, (count - at) * 2 * MINUTE, 7 * MINUTE, at % 19 === 7 ? 'failed' : at % 23 === 9 ? 'killed' : 'completed']
})

test('each picture has the rows and the width it says, at any size, with any number of agents, in each manner', () => {
  for (const count of [0, 1, 5, 45, 200, 500]) {
    for (const manner of ['bars', 'plain'] as const) {
      for (const colorless of [undefined, true] as const) {
        for (const width of [20, 24, 36, 47, 48, 66, 96, 140]) {
          for (const working of new Set([0, Math.min(count, 4)])) {
            const drawn = pictures(many(count, working), width, { manner, ...(colorless ? { colorless } : {}) })
            const at = `${count} agents, ${working} at work, ${width} wide, ${manner}`
            assert.deepEqual([...drawn].map(({ rows }) => rows), [...drawn].map(({ rows }) => rows).sort((a, b) => b - a), at)
            for (const { rows, drawn: one } of drawn) {
              assert.equal(sizeOf(one, width).rows, rows, at)
              for (const line of raw(one)) assert.ok([...line].length <= width, `${at}: ${line}`)
              if (manner === 'plain') assert.match(said(one).join(''), /^[ -~]*$/, at)
            }
            if (count) assert.equal(drawn.at(-1)!.rows, 1, at)
          }
        }
      }
    }
  }
})

test('the scales are said: when it began and ends, how long it is, and the most agents at once', () => {
  const drawn = lines([[OPUS, 20 * SECOND], [HAIKU, 14 * SECOND, 6 * SECOND], [HAIKU, 9 * SECOND]])
  assert.match(drawn[0]!, /^At most 3 agents at once/)
  assert.match(drawn.at(-1)!, /15:19 +20s +now/)
  for (const [ago, before] of [[SECOND, 0], [SECOND / 4, 6]] as const) {
    const early = lines([[OPUS, ago]])
    assert.equal(early.at(-1)!.indexOf('15:19') + before, early.at(-2)!.search(/[▁-█]/), 'a curve of a second is short, and its start stands under it or right before it')
  }
  assert.match(lines(FIVE.slice(0, 3))[0]!, /At most 2 agents at once/)
  assert.match(lines(FIVE.slice(0, 3)).at(-1)!, /14:25 +27m +14:52/, 'one that has rested ends at a time of the clock, which stays true')
  assert.match(lines([[OPUS, MINUTE]])[0]!, /At most 1 agent at once/)
  assert.deepEqual([45 * SECOND, 17 * MINUTE, 9 * HOUR, 72 * HOUR].map(longOf), ['45s', '17m', '9h', '3 days'])
})

test('nights in which nothing ran are folded, and each says how long it was', () => {
  const day = (ago: number): Given[] => [[OPUS, ago, 3 * HOUR], [HAIKU, ago - HOUR, HOUR]]
  const given = [...day(54 * HOUR), ...day(30 * HOUR), ...day(6 * HOUR), [OPUS, MINUTE] as Given]
  const made = curve(given)
  assert.deepEqual(made.pauses.map(({ ms }) => longOf(ms)), ['21h', '21h', '3h'].slice(0, made.pauses.length))
  assert.ok(made.pauses.length >= 2 && made.pauses.every(({ at }) => made.columns[at] === null))
  assert.deepEqual(endsOf(made), ['26 Dec 09:20', 'now'])
  assert.match(lines(given, 110).at(-1)!, /26 Dec 09:20 .*21h.* now/)
  assert.match(lines([[OPUS, 12 * HOUR, 2 * HOUR], [OPUS, 3 * MINUTE]]).at(-1)!, /03:20 +10h idle +now/, 'also where that is right before now')
  assert.equal(curve([[OPUS, 60 * MINUTE, 25 * MINUTE], [OPUS, 31 * MINUTE]]).pauses.length, 0, 'a short wait stays in the curve')
  assert.ok(heights(curve([[OPUS, 60 * MINUTE, 25 * MINUTE], [OPUS, 31 * MINUTE]])).includes(0))
})

test('an agent that a message woke has its first run where it was, and none while it was idle', () => {
  const rests: [number, number][] = [[NOW - 170 * MINUTE, NOW - 30 * MINUTE]]
  const made = curve([[OPUS, 40 * MINUTE, 25 * MINUTE, 'completed', { runs: 2, rests }]])
  assert.deepEqual([made.from, made.to, made.pauses.map(({ ms }) => ms)], [NOW - 180 * MINUTE, NOW - 15 * MINUTE, [140 * MINUTE]])
})

test('agents with no time on record are said to be missing, and no zero is drawn for them', () => {
  const { board, gone } = session(many(500, 3))
  const past = sceneOf({ view: VIEW, board, gone: gone.slice(300), manner: 'bars', now: NOW })
  assert.equal(tideOf(past, 80).missing, 300)
  assert.match(said(tide.terminal(kit(), past, 80)[0]!.drawn)[0]!, /300 more ran earlier, at times not on record/)
  for (const width of [18, 30, 40, 60]) assert.match(said(tide.terminal(kit(), past, width)[0]!.drawn)[0]!, /300|Most/)
  assert.notEqual(heights(tideOf(past, 80))[0], 0, 'the curve begins where the record does')
  const none = sceneOf({ view: VIEW, board: { ...board, agents: [], now: undefined } as Board, gone: [], manner: 'bars', now: NOW })
  for (const { drawn } of tide.terminal(kit(), none, 60)) assert.doesNotThrow(() => said(drawn))
  assert.match(said(tide.terminal(kit(), none, 60)[0]!.drawn)[0]!, /No agent on record/)
  assert.doesNotThrow(() => tide.app(kit(), none, 340))
})

test('the curve counts each moment by its peak, and no model that ran is lost in it', () => {
  const made = curve([[OPUS, 9 * HOUR], [HAIKU, 5 * HOUR, 2 * SECOND], [HAIKU, 5 * HOUR - 3 * SECOND, 2 * SECOND], [SONNET, 3 * HOUR, 2 * SECOND]], 60)
  assert.equal(made.most, 2)
  assert.equal(heights(made).filter(height => height === 2).length, 2, 'two short agents one after the other are not two at once')
  const crowd: Given[] = [...Array.from({ length: 50 }, (): Given => [OPUS, HOUR]), [HAIKU, HOUR]]
  const [picture] = pictures(crowd)
  assert.ok(JSON.stringify(picture.drawn).includes('"color":"planMode"') || JSON.stringify(MOVING['./tide-moving.ts']!(picture.drawn.props.props, still())).includes('planMode'), 'one Haiku agent under fifty of Opus')
})

test('a failure and a stop are marked over the place where they ended, by shape and word, and quietly once seen', () => {
  const given: Given[] = [[OPUS, 60 * MINUTE, 50 * MINUTE], [SONNET, 40 * MINUTE, 10 * MINUTE, 'failed'], [SONNET, 25 * MINUTE, 10 * MINUTE, 'killed']]
  for (const [manner, failed, stopped] of [['bars', '✗', '■'], ['plain', 'x', '#']] as const) {
    const drawn = lines(given, 80, { manner }).slice(1, -1).map(line => line.slice(0, 55)).join('\n')
    assert.ok(drawn.includes(failed) && drawn.includes(stopped), manner)
    assert.ok(raw(pictures(given, 80, { manner }).at(-1)!.drawn).join('').includes(failed), 'also in one row')
  }
  const colors = (more: More): string[] => all(pictures(given, 80, more)[0].drawn, 'Text').filter(({ props }) => ['✗', '■'].includes(props.children)).map(({ props }) => props.color ?? (props.dimColor ? 'dim' : 'none'))
  assert.deepEqual(colors({}).sort(), ['error', 'warning'])
  assert.deepEqual(colors({ seen: [`a1 ${10 * MINUTE}`, `a2 ${10 * MINUTE}`] }), ['dim', 'dim'])
  const [svg] = all(app(given), 'Svg')
  assert.match(svg!.props.alt, /Marked where they ended: 1 failed, 1 stopped/)
})

test('without color each model has a texture of its own, in the curve as beside it', () => {
  const given: Given[] = [HAIKU, SONNET, OPUS, FABLE].map(model => [model, 30 * MINUTE, 30 * MINUTE - 1])
  for (const [more, textures] of [[{ colorless: true }, '░▚█▒'], [{ manner: 'plain' }, '.oO@']] as [More, string][]) {
    const drawn = lines(given, 80, more)
    for (const texture of textures) assert.ok(drawn.join('\n').split(/[^░▒█▚.oO@]+/).filter(run => run.startsWith(texture.repeat(2))).length >= 2, `${texture} in the curve and beside it`)
  }
  for (const width of [30, 80]) {
    for (const { rows, drawn } of pictures(given, width, { manner: 'plain' }).slice(0, -1)) for (const letter of '.oO@') assert.ok(said(drawn).slice(1, rows - 1).some(line => line.includes(letter.repeat(9))), `${letter} in the picture of ${rows} rows at ${width}`)
  }
  for (const count of [1, 2, 4, 5]) assert.doesNotMatch(lines(Array.from({ length: count }, (): Given => [FABLE, HOUR, HOUR - 1])).slice(1, -1).join(''), /[▁-█]/, `${count} agents take whole cells`)
  assert.ok(lines(given).some(line => line.includes('▒▒▒')), 'Fable has one with color too, since it looks like Sonnet to many')
})

test('the names stand in the color of text, and each row beside the curve names a model with its count', () => {
  const drawn = pictures(FIVE.slice(0, 3))[0].drawn
  for (const { props } of all(drawn, 'Text')) if (typeof props.children === 'string' && /[A-Za-z0-9]/.test(props.children)) assert.ok(props.dimColor || props.color === 'text', props.children)
  assert.match(said(drawn).join('\n'), /Fable +0[\s\S]*Opus +1 +\$0.250[\s\S]*Sonnet +1[\s\S]*Haiku +1/)
})

test('in a narrow pane the line under the curve names the models that ran, and only without room for that has marks alone', () => {
  const under = (width: number, more: More = {}): string => lines(FIVE.slice(0, 3), width, more).at(-1)!
  for (const more of [{}, { colorless: true }] as More[]) for (const width of [32, 38]) assert.match(under(width, more), /Opus 1 .*Sonnet 1 .*Haiku 1/, `${width}`)
  assert.doesNotMatch(under(24), /Opus/)
})

test('a curve keeps its shape while time goes on, and one that rests is drawn the same at any time', () => {
  const [now, later] = [curve(FIVE, 60), curve(FIVE, 60, NOW + 3 * SECOND)]
  assert.deepEqual(heights(now).slice(0, 40), heights(later).slice(0, 40))
  const [one, other] = [0, 5 * HOUR].map(more => JSON.stringify([pictures(FIVE.slice(0, 3), 80, { now: NOW + more }).map(({ drawn }) => drawn), app(FIVE.slice(0, 3), 340, { now: NOW + more })]))
  assert.equal(one, other)
  assert.deepEqual(all(pictures(FIVE.slice(0, 3))[0].drawn, 'Client'), [])
  let changes = 0
  for (let at = 1, last = ''; at <= 60; at++) {
    const source = all(app([[OPUS, 6 * HOUR]], 340, { now: NOW + at * SECOND }), 'Svg')[0]!.props.source
    if (source !== last && last) changes++
    last = source
  }
  assert.ok(changes <= 2, `an app loads a new picture ${changes} times in a minute in which nothing happens`)
})

type Surface = ReturnType<typeof still>
const still = (more: object = {}) => ({ elements: kit(), isWindowFocused: true, isMotionReduced: true, state: undefined as any, every: (_: number, __: () => void) => () => {}, setState: (_: unknown) => {}, ...more })
/** The moving part as Claude Code runs it: `beats` of its timers, and what it drew at each. */
function water(more: object = {}) {
  const timers = new Set<() => void>()
  let isAgain = false
  const surface: Surface = still({ isMotionReduced: false, every: (_: number, fn: () => void) => { timers.add(fn); return () => { timers.delete(fn) } }, setState: (to: unknown) => { surface.state = to; isAgain = true }, ...more })
  const draw = (given: readonly Given[], now = NOW): string => {
    const props = pictures(given, 80, { now })[0].drawn.props.props
    let [drawn, times] = ['', 0]
    do { isAgain = false; drawn = JSON.stringify(MOVING['./tide-moving.ts']!(props, surface)); times++ } while (isAgain && times < 4)
    assert.ok(times < 3, 'it sets its state once for a change, not on each drawing')
    return drawn
  }
  return { timers, draw, surface, beat: () => { for (const fn of [...timers]) fn() } }
}
const REST = 20 // beats, after which nothing moves any more

test('the water moves for an agent that starts, is moved, ends or fails, and then rests without a timer', () => {
  const first: Given[] = [[OPUS, HOUR]]
  const changes: [string, Given[]][] = [
    ['one starts', [...first, [SONNET, SECOND]]], ['one is moved', [...first, [HAIKU, SECOND, undefined, undefined, { call: 'moved' }]]],
    ['one ends', [[OPUS, HOUR], [SONNET, 9 * MINUTE, 9 * MINUTE - 1]]], ['one fails', [[OPUS, HOUR], [SONNET, 9 * MINUTE, 9 * MINUTE - 1, 'failed']]],
  ]
  for (const [what, then] of changes) {
    const one = water()
    one.draw(what === 'one ends' || what === 'one fails' ? [[OPUS, HOUR], [SONNET, 9 * MINUTE]] : first)
    assert.equal(one.timers.size, 0, 'at rest')
    const frames = [one.draw(then)]
    assert.equal(one.timers.size, 1, what)
    for (let n = 0; n < REST; n++) { one.beat(); frames.push(one.draw(then)) }
    assert.ok(new Set(frames).size > 4, `${what}: ${new Set(frames).size} frames`)
    assert.equal(one.timers.size, 0, `${what}: it rests`)
    assert.equal(frames.at(-1), JSON.stringify(MOVING['./tide-moving.ts']!(pictures(then)[0].drawn.props.props, still())), `${what}: it rests on what a still picture shows`)
    assert.equal(frames.some(frame => frame.includes('▸')), what === 'one is moved', what)
  }
})

test('time alone starts no motion, a second change takes the place of the first, and also the last agent is seen to end', () => {
  const one = water()
  one.draw([[OPUS, HOUR]])
  for (let at = 1; at < 200; at++) one.draw([[OPUS, HOUR]], NOW + at * SECOND)
  assert.equal(one.timers.size, 0)
  one.draw([[OPUS, HOUR], [SONNET, SECOND]])
  one.beat()
  one.draw([[OPUS, HOUR], [SONNET, SECOND], [HAIKU, 0]])
  assert.equal(one.timers.size, 1)
  one.draw([[OPUS, HOUR, HOUR - 1, 'failed']])
  assert.equal(one.timers.size, 1)
  for (let n = 0; n < REST; n++) one.beat()
  assert.equal(one.timers.size, 0)
})

test('nothing moves where less motion is asked for or another window has the person\'s eye, and the picture says the same', () => {
  for (const more of [{ isMotionReduced: true }, { isWindowFocused: false }]) {
    const one = water(more)
    one.draw([[OPUS, HOUR]])
    one.draw([[OPUS, HOUR], [SONNET, SECOND]])
    assert.equal(one.timers.size, 0)
  }
  const one = water()
  one.draw([[OPUS, HOUR]])
  one.draw([[OPUS, HOUR], [SONNET, SECOND]])
  one.surface.isWindowFocused = false
  one.beat()
  assert.equal(one.timers.size, 0, 'it ends in the middle too')
})

test('an app moves the picture once, by CSS that a person can turn off, and draws nothing of a page\'s own', () => {
  const sourceOf = (given: readonly Given[]): string => all(app(given), 'Svg')[0]!.props.source
  const rest = sourceOf(FIVE)
  assert.doesNotMatch(rest, /@keyframes|<animate|<text|NaN|undefined/)
  for (const [last, says] of [[[SONNET, 400], '@keyframes a'], [[HAIKU, 400, undefined, undefined, { call: 'moved' }], '@keyframes way'], [[SONNET, 9 * MINUTE, 9 * MINUTE - 300, 'failed'], '@keyframes drop']] as [Given, string][]) {
    const source = sourceOf([...FIVE.slice(0, 4), last])
    assert.ok(source.includes(says), says)
    assert.match(source, /prefers-reduced-motion:reduce/)
    assert.doesNotMatch(source, /infinite|NaN|undefined/)
  }
  for (const count of [0, 1, 45, 500]) {
    for (const width of [220, 340, 900, 2000]) {
      for (const { props } of all(app(many(count, Math.min(count, 4)), width), 'Svg')) assert.ok(props.source.length < 131_072 && !/NaN|undefined/.test(props.source), `${count} at ${width}: ${props.source.length}`)
    }
  }
})

test('the picture of a long session in a wide app stays as small as Claude Code takes one, also while it moves and where most agents failed', () => {
  const long = (count: number, state: Given[3]): Given[] => [...Array.from({ length: count }, (_, at): Given =>
    [[HAIKU, SONNET, OPUS, FABLE, 'team/large-7'][at % 5]!, (count - at) * 2 * MINUTE, 9 * MINUTE, state]), [SONNET, 400]]
  for (const count of [200, 1000]) for (const width of [900, 1960, 3800]) for (const state of ['completed', 'failed'] as const) {
    const { source } = all(app(long(count, state), width), 'Svg')[0]!.props
    assert.ok(source.length < 131_072, `${count} ${state} at ${width}: ${source.length}`)
    if (state === 'completed') assert.match(source, /@keyframes a/, `${count} at ${width}: it still moves`)
  }
})

test('the sign is a small curve of the session, as wide as it is told, and the plugin\'s own before the first agent', () => {
  const sign = (given: readonly Given[], more: More = {}): string => tide.sign(scene(given, more)).map(({ text }) => text).join('')
  assert.match(sign(FIVE), /^[ ▁-█┊]{8} $/)
  assert.match(sign(FIVE, { manner: 'plain' }), /^[ -~]{8} $/)
  const two = sign([[OPUS, HOUR, HOUR], [HAIKU, HOUR / 2, HOUR / 2]])
  assert.match(two, /▄+█+/, 'two agents of two models are twice as high as one')
  assert.equal(sign([]).trim(), '▁▃▅▇')
})

test('a model that nobody knows and an agent with no price or start are drawn as well', () => {
  const given: Given[] = [['team/large-7', 30 * MINUTE, 20 * MINUTE], [OPUS, 9 * MINUTE, 5 * MINUTE, 'completed', { usd: undefined } as Partial<Agent>], [OPUS, 0, undefined, 'completed', { started: undefined } as Partial<Agent>]]
  for (const width of [24, 80]) for (const { drawn } of pictures(given, width)) assert.doesNotThrow(() => said(drawn))
  assert.match(lines(given).join('\n'), /Other +1|Large/i)
  assert.equal(curve(given).missing, 1)
  assert.doesNotThrow(() => app(given))
})

test('where no agent has a time on record, no picture gives one', () => {
  const none: Given[] = [[OPUS, HOUR, undefined, 'ended'], [HAIKU, HOUR, undefined, 'idle']]
  for (const width of [30, 60, 100]) for (const { drawn } of pictures(none, width)) assert.doesNotMatch(said(drawn).join('\n'), /\d:\d\d|\bnow\b/)
})
