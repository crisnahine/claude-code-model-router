// The cast: four figures that differ by their outline, what each does and when, and that they rest once nothing happens.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Agent } from '../../plugins/model-router/hooks/view/ladder.ts'
import type { Act, Stage } from '../../plugins/model-router/hooks/view/looks/cast-lines.ts'
import { all, kit, MOVING, said } from './drawing.ts'

const { cast } = await import('../../plugins/model-router/hooks/view/looks/cast.ts')
const { castRows, lengthOf } = await import('../../plugins/model-router/hooks/view/looks/cast-lines.ts')
const { gridOf, figureOf, NAP, pixelsOf, REST, SORRY } = await import('../../plugins/model-router/hooks/view/looks/figures.ts')
const { sceneOf } = await import('../../plugins/model-router/hooks/view/looks/scene.ts')

const NOW = 1_798_000_000_000
const FAMILIES = ['haiku', 'sonnet', 'opus', 'fable'] as const
const ALL = [...FAMILIES, 'a-model-of-another-kind']
const VIEW = { rungs: FAMILIES.map(name => ({ name })), routes: { moved: { model: 'haiku', was: 'opus', why: 'it only finds and reads' } } }
const agent = (id: string, model: string, more: Partial<Agent> = {}): Agent => ({ id, name: id, model: `claude-${model}-5-6`, status: 'completed', started: NOW - 60_000, ms: 30_000, usd: 0.5, ...more })
const working = { status: 'running', ms: undefined }
const scene = (agents: Agent[], more: Record<string, unknown> = {}) => sceneOf({ view: VIEW, board: { agents, ...(agents.some(({ status }) => status === 'running') ? { now: NOW } : {}) }, now: NOW, manner: 'bars', ...more })
const stageOf = (agents: Agent[]): Stage => all(cast.terminal(kit(), scene(agents), 57)[0]!.drawn, 'Client')[0]!.props.props

/** The figures as they move on: each picture as text, how many timers run and how often each fires. */
function playing(stage: Stage, more: { isMotionReduced?: boolean; isWindowFocused?: boolean } = {}) {
  const timers = new Map<number, [ms: number, tick: () => void]>()
  let [state, next] = [undefined as unknown, 0]
  const surface = { elements: kit(), isWindowFocused: true, isMotionReduced: false, ...more, get state() { return state }, setState: (to: unknown) => { state = to },
    every: (ms: number, tick: () => void) => { const id = next++; timers.set(id, [ms, tick]); return () => { timers.delete(id) } } }
  const draw = (props = stage): string => said(MOVING['./cast-moving.ts']!(props, surface)).join('\n')
  return { surface, draw, every: () => [...timers.values()].map(([ms]) => ms), tick: () => { for (const [, tick] of [...timers.values()]) tick() } }
}

test('the figures differ by their outline alone, and each pose stands on the ground in the same room', () => {
  const outline = (model: string): Set<string> => {
    const rows = pixelsOf(model, REST)
    const left = Math.floor((14 - rows[0]!.length) / 2)
    return new Set(rows.flatMap((row, y) => [...row].flatMap((pixel, x) => (pixel === '.' ? [] : [`${x + left} ${y}`]))))
  }
  for (const [at, one] of ALL.entries()) {
    for (const other of ALL.slice(at + 1)) {
      const [a, b] = [outline(one), outline(other)]
      const apart = [...a].filter(pixel => !b.has(pixel)).length + [...b].filter(pixel => !a.has(pixel)).length
      assert.ok(apart >= 12, `${one} and ${other}: ${apart} pixels`)
    }
    const { poses, works, gives, glad } = figureOf(one)
    for (const [name, rows] of Object.entries(poses)) {
      assert.equal(rows.length, 6, `${one} ${name}`)
      assert.equal(new Set(rows.map(row => row.length)).size, 1, `${one} ${name}`)
      assert.equal(rows.join('').replace(/[^o]/g, ''), 'oo', `${one} ${name}`)
      assert.match(rows[5]!, /#/, `${one} ${name} stands on the ground`)
    }
    for (const step of [REST, SORRY, ...works, ...gives, ...glad]) {
      const pixels = pixelsOf(one, step)
      assert.equal(pixels.length, 8)
      // A cell has two colors, so a gap beside an eye would be drawn as a part of it.
      for (let y = 0; y < 8; y += 2) for (let x = 0; x < pixels[0]!.length; x += 2) {
        const cell = pixels[y]!.slice(x, x + 2) + pixels[y + 1]!.slice(x, x + 2)
        assert.ok(!cell.includes('o') || !cell.includes('.'), `${one} ${step[0]}: a gap beside an eye`)
      }
    }
    assert.deepEqual([works.at(-1), gives.at(-1), glad.at(-1)], [REST, REST, REST], `${one} ends at rest`)
    assert.ok(new Set(['open', 'shut', 'cross'].map(eyes => JSON.stringify(gridOf(one, REST, eyes as 'open').flat().map(({ text }) => text)))).size === 3, 'the eyes tell the states apart without color')
  }
})

test('a figure works in its color, sleeps with no agent at work, and is sorry for a failure until the person has seen it', () => {
  const failed = agent('b', 'opus', { status: 'failed' })
  const faces = (agents: Agent[], more = {}): string[] => {
    const { players } = all(cast.terminal(kit(), scene(agents, more), 57)[0]!.drawn, 'Client')[0]!.props.props as Stage
    return players.map(({ eyes, isLit }) => `${eyes}${isLit ? ' in color' : ''}`)
  }
  assert.deepEqual(faces([agent('a', 'haiku', working), failed]), ['open in color', 'shut', 'cross in color', 'shut'])
  assert.deepEqual(faces([agent('a', 'haiku'), failed], { seen: ['b 30000'] }), ['shut', 'shut', 'shut', 'shut'])
  assert.deepEqual(faces([agent('a', 'opus', working), failed]), ['shut', 'shut', 'open in color', 'shut'])
  const rows = (eyes: 'cross' | 'open'): string => castRows({ isUnder: false, events: [], players: [{ name: 'opus', x: 0, isLit: true, isBusy: false, eyes, says: [] }] }).map(runs => runs.map(({ text }) => text).join('')).join('\n')
  assert.match(rows('cross'), /××/)
  assert.notEqual(rows('cross').replaceAll('×', ''), rows('open'))
})

test('a moved agent is a parcel from the figure that hands it on to the one that then hops, and an end shows its mark for a moment', () => {
  const stage = stageOf([agent('a', 'opus', working)])
  const at = (act: Act): string[] => castRows(stage, [act]).map(runs => runs.map(({ text }) => text).join('').trimEnd())
  const still = castRows(stage).map(runs => runs.map(({ text }) => text).join('').trimEnd())
  const move = { at: 0, from: 2, kind: 'start' } as const
  const parcel = Array.from({ length: 9 }, (_, beat) => at({ ...move, beat })[0]!.indexOf('▪'))
  assert.deepEqual(parcel, [...parcel].sort((a, b) => b - a), 'it goes one way')
  assert.ok(parcel[0]! > stage.players[2]!.x && parcel[8]! < stage.players[1]!.x, String(parcel))
  assert.notDeepEqual(at({ ...move, beat: 1 }).slice(1), still.slice(1), 'the one that hands it on moves')
  assert.deepEqual(at({ ...move, beat: 6 }).slice(1), still.slice(1), 'and then all rest while it is on its way')
  assert.notDeepEqual(at({ ...move, beat: 10 }), still, 'the one that gets it hops')
  assert.match(at({ at: 1, kind: 'done', beat: 6 })[0]!, /✓/)
  assert.match(at({ at: 1, kind: 'failed', beat: 0 })[0]!, /✗/)
  assert.match(at({ at: 1, kind: 'failed', beat: 0 }).join('\n'), /×/)
  assert.equal(lengthOf({ ...move, beat: 0 }), 15)
})

test('a start, a move and an end each play once, then the figures rest, with one timer at most and none once nothing works', () => {
  const idle = playing(stageOf([agent('a', 'opus')]))
  idle.draw()
  assert.deepEqual(idle.every(), [], 'nothing works and nothing just ended')

  const last = playing(stageOf([agent('a', 'opus', { started: NOW - 31_000 })]))
  const rest = playing(stageOf([agent('a', 'opus')])).draw()
  last.draw()
  assert.deepEqual(last.every(), [120], 'the last end is still seen')
  const seen = new Set<string>()
  for (let beat = 0; beat < 20; beat++) { last.tick(); seen.add(last.draw()) }
  assert.ok([...seen].some(one => one.includes('✓')))
  assert.deepEqual([last.every(), last.draw()], [[], rest], 'and then it is still, though the same end stays in what it is given')

  const busy = playing(stageOf([agent('a', 'opus', working), agent('b', 'haiku', working)]))
  busy.draw()
  assert.deepEqual(busy.every(), [2400], 'between two gestures one timer waits')
  busy.tick()
  assert.deepEqual(busy.every(), [120])
  for (let beat = 0; beat < 6; beat++) busy.tick()
  assert.deepEqual(busy.every(), [2400])
  busy.draw(stageOf([agent('a', 'opus'), agent('b', 'haiku')]))
  assert.deepEqual(busy.every(), [], 'the timer ends with the work')
})

test('nothing moves where the person asked for less motion or looks at another window', () => {
  const stage = stageOf([agent('a', 'haiku', { ...working, started: NOW - 500, call: 'moved' }), agent('b', 'opus', { started: NOW - 31_000 })])
  assert.deepEqual(stage.events.map(({ kind, at, from }) => [kind, at, from]), [['start', 0, 2], ['done', 2, undefined]])
  for (const more of [{ isMotionReduced: true }, { isWindowFocused: false }]) {
    const still = playing(stage, more)
    assert.doesNotMatch(still.draw(), /[▪✓]/)
    assert.deepEqual(still.every(), [])
  }
  const back = playing(stage, { isWindowFocused: false })
  back.draw()
  back.surface.isWindowFocused = true
  assert.doesNotMatch(back.draw(), /[▪✓]/, 'what happened meanwhile is not played later')
  assert.deepEqual(back.every(), [2400])
})

test('only marks and figures have a color, and the sign shows which models have an agent at work', () => {
  const agents = [agent('a', 'opus', working), agent('b', 'opus', { status: 'failed' }), agent('c', 'haiku')]
  for (const width of [30, 45, 57, 90]) {
    for (const { drawn } of cast.terminal(kit(), scene(agents), width)) {
      const shown = drawn as any
      const colored = [...all(shown, 'Text'), ...all(shown, 'Client').flatMap(({ props }) => all(MOVING[props.module]!(props.props, playing(props.props).surface), 'Text'))].filter(({ props }) => props.color && props.color !== 'text' && typeof props.children === 'string')
      for (const { props } of colored) if (/\d/.test(props.children)) assert.fail(`${width}: ${props.children}`)
    }
  }
  assert.deepEqual(cast.sign(scene(agents)).slice(0, 4).map(({ color, dim }) => color ?? dim), [true, true, 'claude', true])
  const app = cast.app(kit(), scene(agents, { manner: 'app' }), 400) as any
  assert.deepEqual([...new Set(all(app, 'Text').map(({ props }) => props.color).filter(Boolean))].sort(), ['#D06A45', 'error'])
})

test("in an app no words under a figure are wider than its part, so none wraps, and each model with a cost says it", () => {
  const states = ['running', 'failed', 'killed'].flatMap(status => [1, 2].map(n => agent(`${status}${n}`, 'opus', { status })))
  const agents = [...states, ...Array.from({ length: 4 }, (_, n) => agent(`h${n}`, 'haiku', { usd: 0.0955 })), ...Array.from({ length: 32 }, (_, n) => agent(`o${n}`, 'opus', { usd: 8.5 })), agent('x', 'nova')]
  for (const width of [240, 300, 380, 540]) {
    const drawn = cast.app(kit(), scene(agents, { manner: 'app' }), width) as any
    const columns = all(drawn, 'Box').filter(({ props }) => /%$/.test(String(props.width)))
    assert.ok(columns.length >= 4)
    for (const column of columns) for (const row of said(column)) assert.ok(row.length * (/\d/.test(row) ? 7.6 : 6.5) <= width / columns.length, `${width}: ${row}`)
    const words = said(drawn).join(' ')
    assert.match(words, /\$0\.38/, `${width}`)
    assert.match(words, /\$275/, `${width}`)
    assert.match(words, width >= 300 ? /no agent/ : /none/, `${width}`)
  }
})

test("in the narrowest side bar each model has a line, since words under four figures would lie on each other", () => {
  const agents = ['haiku', 'sonnet', 'opus'].map(model => agent(model, model))
  const columns = (width: number, room: number): any[] => all(cast.app(kit(), scene(agents, { manner: 'app' }), width, room) as any, 'Box').filter(({ props }) => /%$/.test(String(props.width)))
  assert.equal(columns(220, 112).length, 0)
  assert.equal(columns(220, 220).length, 4)
  const mixed = [agent('a', 'opus', working), agent('b', 'opus', { status: 'failed' }), agent('c', 'opus')]
  const said = JSON.stringify(cast.app(kit(), scene(mixed, { manner: 'app' }), 220, 100)).replace(/[^]*"Opus"/, '')
  for (const word of ['1"', 'error"', '\u00a0· 3 in all"']) assert.ok(said.includes(`"${word}`), `${word}: ${said.slice(0, 600)}`)
})

test('a model with nothing to do is asleep in each width, since resting is what one does after failed calls', () => {
  const agents = ['haiku', 'sonnet', 'opus'].map(model => agent(model, model))
  const drawn = [30, 45, 57, 90].map(width => cast.terminal(kit(), scene(agents), width).flatMap(({ drawn }) => [...said(drawn as any), ...all(drawn as any, 'Client').flatMap(({ props }) => said(MOVING[props.module]!(props.props, playing(props.props).surface)))]).join(' '))
  for (const words of [...drawn, said(cast.app(kit(), scene(agents, { manner: 'app' }), 400) as any).join(' ')]) assert.match(words, /asleep/), assert.doesNotMatch(words, /rest/)
})

test('who sleeps is dimmed with no color of its own, and the shut eyes are gaps, so that both show in 16 colors on dark and on light', () => {
  const at = (more: Partial<Agent>): any[] => {
    const stage = stageOf([agent('a', 'opus', more)])
    return castRows({ ...stage, players: stage.players.filter(({ name }) => name.includes('opus')).map(one => ({ ...one, says: [] })) }).flat().filter(({ text }) => text.trim())
  }
  const [awake, asleep] = [at(working), at({})]
  assert.ok(awake.every(({ color, dim }) => color && !dim))
  assert.ok(asleep.every(({ color, back, dim }) => dim && !color && !back), JSON.stringify(asleep))
  for (const name of [...FAMILIES, 'a-gateway/one']) assert.equal(gridOf(name, NAP, 'shut').map(row => row.map(({ text }) => text).join('')).join('\n').match(/(?<=[^ ▆])▆(?=[^ ▆])/g)?.length, 2, `${name}: two eyes, each with some of the face around it`)
})

test('an app\'s picture moves only while an agent works or has just ended, and rests with less motion', () => {
  const source = (agents: Agent[]): string => all(cast.app(kit(), scene(agents, { manner: 'app' }), 400) as any, 'Svg')[0]!.props.source
  assert.doesNotMatch(source([agent('a', 'opus'), agent('b', 'haiku', { status: 'failed' })]), /animation|<style/)
  assert.doesNotMatch(source([]), /animation|<style/)
  for (const agents of [[agent('a', 'opus', working)], [agent('a', 'opus', { started: NOW - 31_000 })], [agent('a', 'haiku', { ...working, started: NOW - 500, call: 'moved' })], ALL.map((name, at) => agent(`a${at}`, name, { ...working, started: NOW - at * 100 }))]) {
    const drawn = source(agents)
    assert.match(drawn, /@media \(prefers-reduced-motion:reduce\)\{\*\{animation:none!important\}\}<\/style>/)
    assert.ok(drawn.length < 60_000, `${drawn.length} letters`)
    const named = new Set([...drawn.matchAll(/@keyframes (\w+)/g)].map(([, name]) => name))
    for (const [, plays] of drawn.matchAll(/animation:([^;}!]+)[;}]/g)) for (const play of plays!.split(',')) assert.ok(named.has(play.split(' ')[0]!), play)
  }
  assert.equal(source([agent('a', 'opus', working)]), all(cast.app(kit(), { ...scene([agent('a', 'opus', working)], { manner: 'app' }), now: NOW + 9000 }, 400) as any, 'Svg')[0]!.props.source, 'the same a while later, so that no picture is drawn anew each second')
  const icons = (['working', 'done', 'failed', 'stopped'] as const).map(state => cast.stateIcon(state, 'claude-opus-5-6').source)
  assert.equal(new Set(icons).size, 4)
  assert.equal(new Set(FAMILIES.map(name => cast.stateIcon('done', name).source)).size, 4)
})

test('in an app the sums under the figures stand apart, however narrow the pane', () => {
  const agents = FAMILIES.flatMap((name, at) => Array.from({ length: at ? 15 : 8 }, (_, n) => agent(`${name}${n}`, name, { usd: [0.24, 0.0463, 0.0987, 4.52][at]! })))
  const sums = (width: number): string[] => all(cast.app(kit(), scene(agents, { manner: 'app' }), width) as any, 'Text').map(one => said(one).join('')).filter(text => /^\d+ \$/.test(text))
  for (let width = 220; width <= 420; width += 20) for (const text of sums(width)) assert.ok(text.length * 7.2 + 4 <= width / 4, `${width}: ${text}`) // a figure of this size takes 7.2 pixels (measured in the desktop app)
  assert.deepEqual([...new Set(sums(420))], ['8 $1.92', '15 $0.695', '15 $1.48', '15 $67.80'])
})

test('an app plays an event once, also where another comes while it is still in sight', () => {
  const [moved, next] = [NOW, NOW + 1500]
  const pictures = [0, 1, 1.5, 2, 3, 4, 5].map(seconds => {
    const now = NOW + seconds * 1000
    const agents = [agent('a', 'haiku', { ...working, started: moved, call: 'moved' }), ...(now >= next ? [agent('b', 'sonnet', { ...working, started: next })] : [])]
    return all(cast.app(kit(), { ...scene(agents, { manner: 'app' }), now }, 400) as any, 'Svg')[0]!.props.source as string
  })
  assert.equal([...new Set(pictures)].filter(one => one.includes('<rect') && one.includes('class="w')).length, 1)
})
