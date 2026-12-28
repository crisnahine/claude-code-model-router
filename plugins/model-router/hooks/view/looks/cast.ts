// The cast: a small figure for each model, the weakest on the left. One with an agent at work has its colour and moves now and then, and one with nothing to do
// sleeps. A moved agent is a parcel that goes over their heads.
import { BAD, chip, cut, dollars, familyOf, isBad, MODEL, modelMark, modelName, money, NEUTRAL, ORDER, paneLine, rowsIn, sign, size, stateColor, stateMark, styleOf } from '../marks'
import type { Manner, Part, State } from '../marks'
import { shortSumOf, wrapped } from '../ladder'
import { altOf, plays, svg } from '../svg'
import { ASLEEP, castRows, lengthOf, moveOf, overOf, restOf } from './cast-lines'
import type { Act, Event, Player, Stage, Stance } from './cast-lines'
import { acrossOf, figureOf, REST, shapesOf, sizeOf, SORRY } from './figures'
import type { Eyes } from './figures'
import { MARKS } from './look'
import type { Icon, Look, Picture } from './look'
import type { Model, Scene } from './scene'

const LATELY = 3000 // an event this old is over. The pane is drawn once a second
const TOGETHER = 500 // events of an app that are no further apart play at once
const [WORDS, MOST] = [8, 16] // the cells beside a figure
const NONE = 'no agent'
const IDLE = 'asleep' // a model that rests is one that failed calls
const TOLD: readonly State[] = ['working', 'failed', 'stopped', 'waiting']

/** A sum in full, then in fewer letters: "$14.51", "$15". */
const briefly = (usd: number): string[] => [money(usd), ...(usd >= 0.01 && usd < 1 ? [`$${usd.toFixed(2)}`] : []), ...(usd >= 10 ? [dollars(usd)] : [])]
const costsOf = ({ usd, isShort }: Model): string[] => (usd ? briefly(usd).map(text => shortSumOf({ usd, isShort }, () => text)) : [''])
const fits = (words: readonly Part[], room: number): boolean => size(words) <= room
/** The first that has room, else the last, cut. */
function first(of: readonly (readonly Part[])[], room: number, manner: Manner): Part[] {
  const some = of.find(words => fits(words, room))
  return some ? [...some] : [{ ...of.at(-1)![0]!, text: cut(of.at(-1)!.map(({ text }) => text).join(''), room, manner) }]
}

/** How many of a model's agents work, failed, were stopped or wait, each number after its mark: with gaps, without, and with the last left out one by one. */
function statesIn({ name, states }: Model, manner: Manner): Part[][] {
  const each = (gap: string): Part[][] => TOLD.flatMap(state => {
    const color = stateColor(state) ?? styleOf(name)?.[manner === 'app' ? 'mid' : 'color'] // an app has no theme color for some of the models
    return states[state] ? [[{ text: `${stateMark(state, manner)}${gap}`, ...(color ? { color } : {}), strong: true as const }, { text: String(states[state]), strong: true as const }]] : []
  })
  const [wide, tight] = [each(' '), each('')]
  return [wide, ...tight.map((_, left) => tight.slice(0, tight.length - left))].filter(({ length }) => length).map(spaced)
}
const spaced = (groups: readonly Part[][]): Part[] => groups.flatMap((group, at) => (at ? [{ text: ' ' }, ...group] : group))
const unseen = ({ agents }: Scene, at: number, state: State): boolean => agents.some(one => one.at === at && one.state === state && !one.isSeen)
/** What a model's figure shows of its agents. */
function faceOf(scene: Scene, at: number): { isLit: boolean; isBusy: boolean; eyes: Eyes } {
  const { states } = scene.models[at]!
  const [isBusy, hasFailed] = [!!states.working, unseen(scene, at, 'failed')]
  return { isBusy, isLit: isBusy || hasFailed || unseen(scene, at, 'stopped'), eyes: isBusy ? 'open' : hasFailed ? 'cross' : states.waiting ? 'open' : 'shut' }
}

/** What happened since a moment, for the figures from left to right. */
function eventsIn({ models, agents, now }: Scene, since = now - LATELY): Event[] {
  const spot = (at: number): number => models.length - 1 - at
  const isNew = (time: number | undefined): boolean => time !== undefined && time > since && time <= now
  return agents.flatMap(({ id, at, from, state, started, ended }): Event[] => {
    if (ended === undefined && isNew(started)) return [{ id: `${id} ${started}`, at: spot(at), kind: 'start', ...(from === undefined ? {} : { from: spot(from) }) }]
    return isNew(ended) && (state === 'done' || state === 'failed') ? [{ id: `${id} ${ended}`, at: spot(at), kind: state }] : []
  })
}

/** What stands beside a figure: the name, how its agents do, and how many there were at what cost. `letters`: the room of words without a digit. */
function saysOf(model: Model, isLit: boolean, room: number, manner: Manner, isNew: boolean, letters = room): Part[][] {
  const { name, count, out } = model
  const dim = { dim: true } as const
  const title: Part = { text: cut(modelName(name), Math.min(MODEL, room), manner), ...(isLit ? { strong: true } : dim) }
  if (isNew && !out) return [[title]]
  const states = statesIn(model, manner)
  const quiet = (out ? [out, 'not used'] : [count ? IDLE : NONE]).map((text): Part[] => [{ text, ...dim }])
  const sums = costsOf(model).map((cost): Part[] => [{ text: String(count) }, ...(cost ? [{ text: ` ${cost}`, ...dim }] : [])])
  const isApart = manner === 'app' && !!model.usd && !sums.some(words => fits(words, room)) // an app has room for one more row
  const told = isApart ? [[{ text: String(count) }], first(costsOf(model).map(text => [{ text, ...dim }]), room, manner)] : count ? [first([...sums, [{ text: String(count) }]], room, manner)] : []
  return [[title], states.length ? first(states, room, manner) : first(quiet, letters, manner), ...told]
}

/** The figures side by side in `width` cells, with their words beside them or, where they have no room there, under them. Undefined where they have none at all. */
function stageOf(scene: Scene, width: number): Stage | undefined {
  const { models, manner } = scene
  const all = models.map((model, at) => ({ model, at, cells: acrossOf(model.name) / 2 })).reverse()
  const figures = all.reduce((sum, { cells }) => sum + cells, 0)
  const beside = Math.min(MOST, Math.floor((width - figures - all.length - 2 * (all.length - 1)) / all.length))
  const under = Math.min(MOST, Math.floor((width - 2 * (all.length - 1)) / all.length))
  const isUnder = beside < WORDS
  if (isUnder && under < WORDS) return undefined
  let x = 0
  const players = all.map(({ model, at, cells }): Player => {
    const [face, room] = [faceOf(scene, at), isUnder ? Math.max(cells, under) : beside]
    const player = { name: model.name, x, ...face, says: saysOf(model, face.isLit, room, manner, !scene.agents.length && !scene.counts.length) }
    x += (isUnder ? room : cells + 1 + room) + 2
    return player
  })
  return { players, isUnder, events: eventsIn(scene) }
}

/** Each model in a line of its own: how its agents do, or before the first one which work it gets. */
function linesOf({ models, manner, counts }: Scene, width: number): Part[][] {
  const names = Math.min(MODEL, Math.max(0, ...models.map(({ name }) => modelName(name).length)))
  const tallies = models.map(model => ({ count: model.count ? String(model.count) : '', cost: costsOf(model)[0]! }))
  const [most, costs] = [Math.max(0, ...tallies.map(({ count }) => count.length)), Math.max(0, ...tallies.map(({ cost }) => cost.length))]
  return models.flatMap((model, at): Part[][] => {
    const { name, work, out, count, states } = model
    const [mark, title] = chip(name, manner, !states.working)
    const head: Part[] = [mark!, { ...title!, text: `${cut(title!.text, names, manner).padEnd(names)}  ` }]
    const said = out ?? (counts.length ? NONE : work)
    if (!count) return wrapped(said ?? NONE, Math.max(WORDS, width - size(head))).map((text, n) => [...(n ? [{ text: ' '.repeat(size(head)) }] : head), { text, dim: true }])
    const sums: Part[] = [{ text: `  ${tallies[at]!.count.padStart(most)}` }, ...(costs && width >= 44 ? [{ text: `  ${tallies[at]!.cost.padStart(costs)}`, dim: true as const }] : [])]
    const room = width - size(head) - size(sums)
    const told = statesIn(model, manner)
    const does = first(told.length ? told : [[{ text: IDLE, dim: true as const }]], Math.max(0, room), manner)
    return [[...head, ...does, { text: ' '.repeat(Math.max(0, room - size(does))) }, ...sums]]
  })
}

/** All of it in one line, with as much of each model as has room. */
function lineOf({ models, manner }: Scene, width: number): Part[] {
  const all = [...models].reverse()
  const each = (draw: (model: Model) => Part[]): Part[] => all.flatMap((model, at) => [...(at ? [{ text: '  ' }] : []), ...draw(model)])
  const marked = (model: Model): Part => ({ ...chip(model.name, manner, !model.states.working)[0]!, text: modelMark(model.name, manner) })
  const named = (model: Model): Part[] => [...chip(model.name, manner, !model.states.working)]
  const states = (model: Model): Part[] => statesIn(model, manner)[1] ?? []
  const after = (model: Model): Part[] => { const said = states(model); return said.length ? [{ text: ' ' }, ...said] : [] }
  const count = (model: Model): Part[] => (model.count ? [{ text: ` ${model.count}` }] : [])
  const cost = (model: Model): Part[] => (model.count && model.usd ? [{ text: ` ${costsOf(model)[0]}`, dim: true }] : [])
  const some = [each(model => [...named(model), ...count(model), ...after(model), ...cost(model)]), each(model => [...named(model), ...after(model)]), each(model => [marked(model), ...states(model)]), each(model => [marked(model), ...(model.states.working ? [{ text: String(model.states.working) }] : [])])]
  return first(some, width, manner)
}

const PIXELS = 48 // the least an app's figure needs for itself and its name
const [DIGIT, LETTER, SPACE] = [7.6, 6.5, 4] // pixels, about: a digit or a mark of an app's small text, a letter, and between the words of two figures
const GROUND = 10 // under the figures
const [BEAT, TURN, EVENT] = [0.12, 2.4, 3] // seconds: a step, a turn of one figure at work, and how long an event stays in the picture
const [PARCEL, STRING] = ['#E0A21B', '#7A4B00']
const TICK = 'M-6 0l4 4 8-9'
const CROSS = 'M-4-4l8 8m0-8l-8 8'

type Shown = { stance: Stance; isLit: boolean }
/** An animation that has something in sight only at some beats of `lasts` seconds. */
function blink(name: string, beats: number, lasts: number, isOn: (beat: number) => boolean): string {
  const at = (beat: number): string => (beat * BEAT * 100 / lasts).toFixed(3)
  const stops = Array.from({ length: beats + 1 }, (_, beat) => [beat, isOn(beat)] as const).filter(([beat, on], n, all) => !n || all[n - 1]![1] !== on || beat === beats)
  return `@keyframes ${name}{${stops.map(([beat, on]) => `${at(beat)}%{opacity:${on ? 1 : 0}}`).join('')}to{opacity:${isOn(beats) ? 1 : 0}}}`
}

/** One figure of an app: at rest, and over it each step of what it does, in sight for its part of the time. First what just happened, then over and over its
 *  gesture where an agent works on it. */
function movingFigure(key: string, rest: Shown, once: readonly (Shown | undefined)[], loop: readonly Shown[], turn: number, turns: number, draw: (shown: Shown) => string): { style: string; drawn: string } {
  const still = draw(rest)
  const [now, over] = [once.map(one => (one ? draw(one) : still)), loop.map(draw)]
  const drawings = [...new Set([still, ...now, ...over])]
  const [first, lasts, wait] = [once.length > 0, TURN * turns, once.length ? EVENT : 0]
  const frames = drawings.map((drawn, n) => {
    const isAt = (some: readonly string[]) => (beat: number): boolean => (some[beat] ?? still) === drawn
    const [event, turns] = [`${key}${n}`, `${key}${n}t`]
    const plays = [...(first ? [[blink(event, once.length, EVENT, isAt(now)), `${event} ${EVENT}s step-end`]] : []), ...(loop.length ? [[blink(turns, loop.length, lasts, isAt(over)), `${turns} ${lasts.toFixed(1)}s step-end ${(wait + TURN * turn).toFixed(1)}s infinite`]] : [])]
    return { style: `${plays.map(([style]) => style).join('')}.${event}{animation:${plays.map(([, play]) => play).join(',')}${n ? ';opacity:0' : ''}}`, drawn: `<g class="${event}">${drawn}</g>` }
  })
  return { style: frames.map(({ style }) => style).join(''), drawn: frames.map(({ drawn }) => drawn).join('') }
}

/** The figures of an app on one line of ground, each in the middle of its part of the width. */
function pictureOf(scene: Scene, width: number): { source: string; alt: string } {
  const all = scene.models.map((model, at) => ({ model, at })).reverse()
  const [part, { height }] = [width / all.length, sizeOf('haiku')]
  const busy = all.filter(({ model }) => model.states.working)
  const middle = (spot: number): number => Math.round(part * (spot + 0.5))
  // Each picture plays from its start, so an older event would play again as a newer one comes in or goes.
  const newest = Math.max(...scene.agents.map(({ started, ended }) => ended ?? started ?? 0))
  const events = scene.now - newest < LATELY ? eventsIn(scene, newest - TOGETHER) : []
  const beats = Math.max(0, ...events.map(event => lengthOf({ ...event, beat: 0 })))
  const actsAt = (beat: number): Act[] => events.map(event => ({ ...event, beat })).filter(act => beat < lengthOf(act))
  const styles: string[] = []
  const figures = all.map(({ model: { name }, at }, spot) => {
    const { isLit, isBusy, eyes } = faceOf(scene, at)
    const rest = { stance: restOf(eyes), isLit }
    const once = Array.from({ length: beats }, (_, beat): Shown | undefined => { const stance = moveOf(name, spot, actsAt(beat)); return stance && { stance, isLit: true } })
    const loop = isBusy ? figureOf(name).works.map((step): Shown => ({ stance: { step, eyes: 'open' }, isLit: true })) : []
    const draw = ({ stance: { step, eyes }, isLit }: Shown): string => `<g${isLit ? '' : ' opacity=".55"'}>${shapesOf(name, step, eyes, isLit ? figureOf(name).body : NEUTRAL)}</g>`
    const moves = loop.length || once.some(Boolean) ? movingFigure(`f${spot}x`, rest, once, loop, busy.findIndex(one => one.at === at), busy.length, draw) : undefined
    if (moves) styles.push(moves.style)
    return `<g transform="translate(${middle(spot) - sizeOf(name).width / 2} 0)">${moves?.drawn ?? draw(rest)}</g>`
  })
  const signs = events.map((event, n) => {
    const { at, from, kind } = event
    const x = middle(at)
    const shows = Array.from({ length: lengthOf({ ...event, beat: 0 }) }, (_, beat) => overOf({ ...event, beat }))
    if (from !== undefined) {
      const flight = shows.filter(one => typeof one === 'object').length * BEAT
      styles.push(`@keyframes w${n}{from{opacity:1;transform:translateX(${middle(from) - x}px)}99%{opacity:1}to{opacity:0;transform:none}}.w${n}{opacity:0;animation:w${n} ${flight.toFixed(2)}s linear}`)
      return `<g class="w${n}"><rect x="${x - 5}" y="2" width="10" height="9" rx="1.5" fill="${PARCEL}"/><path d="M${x} 2v9" stroke="${STRING}" stroke-width="2"/></g>`
    }
    if (kind === 'start') return ''
    styles.push(`${blink(`w${n}`, shows.length, EVENT, beat => !!shows[beat])}.w${n}{opacity:0;animation:w${n} ${EVENT}s step-end}`)
    return `<path class="w${n}" transform="translate(${x + sizeOf(all[at]!.model.name).width / 2 - 4} 8)" d="${kind === 'done' ? TICK : CROSS}" fill="none" stroke="${kind === 'done' ? figureOf(all[at]!.model.name).body : BADGE.failed}" stroke-width="2.6"/>`
  }).join('')
  const style = styles.length ? plays(styles.join('')) : ''
  return { alt: altOf({ rungs: scene.models, beads: scene.agents }),
    source: svg(width, height + GROUND, `${style}<path d="M0 ${height + 1}H${width}" stroke="${NEUTRAL}" stroke-opacity=".5" stroke-width="1.5"/>${figures.join('')}${signs}`) }
}

const FACE = { width: 22, height: 18 }
const BADGE = { failed: BAD, stopped: '#E0A21B' } as const
/** A figure's face before an agent of an app: awake at work, asleep once done, and with a badge where it failed or was stopped. */
function face(state: State, model: string | undefined): Icon {
  const name = model ?? ''
  const { width, height } = sizeOf(name)
  const isLit = state === 'working' || isBad(state)
  const scale = FACE.height / (height - 16)
  const drawn = shapesOf(name, state === 'failed' ? SORRY : REST, state === 'failed' ? 'cross' : state === 'working' || state === 'waiting' ? 'open' : 'shut', isLit ? figureOf(name).body : NEUTRAL)
  const badge = state === 'failed' ? `<circle cx="18" cy="4" r="4" fill="${BADGE.failed}"/><path d="M16.4 2.4l3.2 3.2m0-3.2l-3.2 3.2" stroke="#FFFFFF" stroke-width="1.3" stroke-linecap="round"/>`
    : state === 'stopped' ? `<circle cx="18" cy="4" r="4" fill="${BADGE.stopped}"/><rect x="16.5" y="2.5" width="3" height="3" fill="#000000"/>` : ''
  return { ...FACE, source: svg(FACE.width, FACE.height, `<g transform="translate(${((FACE.width - width * scale) / 2).toFixed(2)} ${(-16 * scale).toFixed(2)}) scale(${scale.toFixed(4)})"${isLit ? '' : ' opacity=".6"'}>${drawn}</g>${badge}`) }
}

export const cast: Look = {
  ...MARKS,
  name: 'cast',
  title: 'the cast',
  terminal: (kit, scene, width) => {
    const { models, manner, counts } = scene
    if (!models.length) return []
    const picture = (rows: readonly Part[][]): Picture => ({ rows: rows.length, drawn: rowsIn(kit, rows) })
    const [stage, lines] = [manner === 'bars' ? stageOf(scene, width) : undefined, linesOf(scene, width)]
    const small = [...(stage && counts.length ? [] : [picture(lines)]), picture([lineOf(scene, width)])]
    if (!stage) return small
    const rows = castRows(stage)
    // It stays a `Client` once nothing works, so that the last end is seen too. At rest that has no timer.
    const figures = counts.length ? kit.Client({ key: 'cast', module: './cast-moving.ts', props: stage, width, height: rows.length }) : rowsIn(kit, rows)
    // Before the first agent the lines say what work each figure gets.
    return [counts.length ? { rows: rows.length, drawn: figures } : { rows: rows.length + 1 + lines.length, drawn: kit.Box({ flexDirection: 'column', children: [figures, paneLine(kit, []), picture(lines).drawn] }) }, ...small]
  },
  app: (kit, scene, width, room = width) => {
    const all = [...scene.models].reverse()
    if (!all.length) return undefined
    const text = (parts: readonly Part[]) => kit.Text({ size: 'footnote', tabular: true, children: parts.map(({ text, color, dim, strong }) => kit.Text({ ...(color ? { color } : {}), ...(dim ? { dimColor: true } : {}), ...(strong ? { weight: 'semibold' as const } : {}), children: text })) })
    const isNew = !scene.counts.length
    const [cells, letters] = [DIGIT, LETTER].map(one => Math.floor((width / all.length - SPACE) / one)) as [number, number]
    const isNarrow = Math.min(width, room) / all.length < PIXELS
    if (isNarrow || isNew) {
      // Numbers, since down a column VS Code draws the steps `xs` and `sm` as none.
      const lines = kit.Box({ flexDirection: 'column', rowGap: 0.5, children: scene.models.map(model => {
        const [{ name, work, out, count }, [, told]] = [model, statesIn(model, 'app')]
        const rest = out ?? (count ? `${count} in all` : isNew ? work ?? NONE : NONE)
        return kit.Box({ alignItems: 'flex-start', columnGap: 0.6, flexWrap: 'nowrap', children: [kit.Svg({ ...face('working', name), alt: '' }),
          kit.Box({ flexDirection: 'column', flexShrink: 1, children: text([{ text: modelName(name), strong: true }, ...(told ? [{ text: ' ' }, ...told] : []), { text: `\u00a0· ${rest}`, dim: true }]) })] })
      }) })
      return isNarrow ? lines : kit.Box({ flexDirection: 'column', rowGap: 0.8, children: [kit.Svg(pictureOf(scene, width)), lines] })
    }
    return kit.Box({ flexDirection: 'column', children: [kit.Svg(pictureOf(scene, width)), kit.Box({ flexWrap: 'nowrap', alignItems: 'flex-start', children: all.map((model, spot) =>
      kit.Box({ flexDirection: 'column', alignItems: 'center', width: `${Math.floor(100 / all.length)}%`, flexShrink: 1, children: saysOf(model, faceOf(scene, scene.models.length - 1 - spot).isLit, cells, 'app', false, letters).map(text) })) })] })
  },
  sign: ({ manner, models }) => {
    const busy = new Set(models.filter(({ states }) => states.working).map(({ name }) => familyOf(name)))
    return sign(manner).map((part, at) => (part.color && !busy.has(ORDER[at]) ? { text: part.text, ...ASLEEP } : part))
  },
  stateIcon: face,
}
