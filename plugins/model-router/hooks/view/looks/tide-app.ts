// The tide in an app: the curve as a picture with no ground and no words of its own, since an app doesn't say whether its page is dark, and around it the words
// in the app's own text. The picture is the same until the curve changes.
import type { RenderElement } from 'claude-code'
import { FAMILIES, familyOf, modelName, money } from '../marks'
import type { Part } from '../marks'
import { endsOf, longOf, tideOf } from './tide-curve'
import type { Column, Tide } from './tide-curve'
import { scaleOf } from './tide-drawn'
import type { AppKit } from './look'
import type { Scene } from './scene'

const WIDEST = 2000 // pixels. An app shrinks the picture to the pane's own width
const [COLUMN, HIGH, FOOT] = [6, 112, 110] // pixels: a column, about, the picture and the ground in it
const TOP = 20 // free over the highest column, for a mark
const LOWEST = 3 // agents. A curve of one agent doesn't fill the picture
const [NEUTRAL, FAILED, STOPPED, ROUTE] = ['#8A8F98', '#D9505C', '#B97D12', '#C98A1B'] // each reads on a light page and a dark one
const EVENT_MS = 1000 // the pane is drawn again after a second, and what moved is over by then
const SVG = 'xmlns="http://www.w3.org/2000/svg"'

const colorOf = (name: string): string => { const family = familyOf(name); return family ? FAMILIES[family].mid : NEUTRAL }
// Fable's area has stripes: its color is too near Sonnet's to be told apart.
const isStriped = (name: string): boolean => familyOf(name) === 'fable'
const STRIPES = `<pattern id="s" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0 0h3.4v5h-3.4z" fill="${FAMILIES.fable.mid}"/></pattern>`
const fillOf = (name: string): string => (isStriped(name) ? 'url(#s)' : colorOf(name))

const swatch = (name: string, isOn: boolean): string =>
  `<svg ${SVG} width="12" height="12" viewBox="0 0 12 12"><defs>${isStriped(name) ? STRIPES : ''}</defs><rect x="1" y="1" width="10" height="10" rx="2.5" ${isOn ? `fill="${fillOf(name)}"` : `fill="none" stroke="${NEUTRAL}"`}/></svg>`

type Change = { kind: 'start' | 'end' | 'failed'; at: number; from?: number }
/** What happened in the last moment, for which the picture moves once. */
function changeOf({ runs, agents, now }: Scene): Change | undefined {
  const isNew = (time: number | undefined): time is number => time !== undefined && now - time < EVENT_MS && now >= time
  const started = agents.filter(one => one.state === 'working' && isNew(one.started)).at(-1)
  if (started) return { kind: 'start', at: started.at, ...(started.from === undefined ? {} : { from: started.from }) }
  const ended = runs.filter(one => isNew(one.ended)).at(-1)
  return ended && { kind: ended.state === 'failed' || ended.state === 'stopped' ? 'failed' : 'end', at: ended.at }
}

const round = (n: number): number => Math.round(n * 10) / 10
/** The areas of one stretch of columns, the weakest model's at the ground, each as the path around it. A thin gap parts two of them. */
function areasOf(columns: readonly NonNullable<Column>[], models: number, x: number, dx: number, each: number): string[] {
  const sums = columns.map(() => 0)
  return Array.from({ length: models }, (_, n) => models - 1 - n).map(model => {
    const low = [...sums]
    for (const [at, { counts }] of columns.entries()) sums[at] = sums[at]! + counts[model]!
    const points = (heights: readonly number[], isLow: boolean): [number, number][] => {
      const own = heights.map((sum, at): [number, number] => [round(x + (at + 0.5) * dx), round(FOOT - sum * each - (isLow && sum && sums[at]! > sum ? 1.6 : 0))])
      return [[round(x), own[0]![1]], ...own, [round(x + columns.length * dx), own.at(-1)![1]]]
    }
    const run = (list: readonly [number, number][]): string => list.slice(1).map(([a, b], at) => { const [p, q] = list[at]!; const mid = round((p + a) / 2); return `C${mid} ${q} ${mid} ${b} ${a} ${b}` }).join('')
    const [top, back] = [points(sums, false), points(low, true).reverse()]
    return `M${top[0]!.join(' ')}${run(top)}L${back[0]!.join(' ')}${run(back)}z`
  })
}

/** A mark with its sign cut out of it, so that it needs no color of the page. */
const MARK = {
  failed: `<path fill-rule="evenodd" fill="${FAILED}" d="M-7 0a7 7 0 1 0 14 0a7 7 0 1 0-14 0zM-3.4-2.2l1.2-1.2L0-1.2l2.2-2.2 1.2 1.2L1.2 0l2.2 2.2-1.2 1.2L0 1.2l-2.2 2.2-1.2-1.2L-1.2 0z"/>`,
  stopped: `<path fill-rule="evenodd" fill="${STOPPED}" d="M-4-6.5h8a2.5 2.5 0 0 1 2.5 2.5v8a2.5 2.5 0 0 1-2.5 2.5h-8a2.5 2.5 0 0 1-2.5-2.5v-8a2.5 2.5 0 0 1 2.5-2.5zM-2.5-2.5v5h5v-5z"/>`,
}

function curveOf(tide: Tide, names: readonly string[], width: number, change: Change | undefined): string {
  const { columns, most, pauses, isLive } = tide
  const dx = width / columns.length
  const each = (FOOT - TOP) / Math.max(LOWEST, most)
  const starts = [0, ...pauses.map(({ at }) => at + 1)]
  const before = change && isLive ? columns.map((column, at) => (at < columns.length - 1 || !column ? column : { ...column, counts: column.counts.map((count, model) => (model === change.at ? Math.max(0, count + (change.kind === 'start' ? -1 : 1)) : count)) })) : undefined
  const styles: string[] = []
  const body = starts.map((start, n) => {
    const stretch = (all: readonly Column[]): NonNullable<Column>[] => all.slice(start, pauses[n]?.at ?? columns.length).filter(column => column !== null)
    const [now, was] = [areasOf(stretch(columns), names.length, start * dx, dx, each), before && n === starts.length - 1 ? areasOf(stretch(before), names.length, start * dx, dx, each) : undefined]
    return now.map((path, at) => {
      const model = names.length - 1 - at
      const isThere = (all: readonly Column[]): boolean => stretch(all).some(({ counts }) => counts[model])
      if (!isThere(columns) && !(was && isThere(before!))) return ''
      const isMoved = was && was[at] !== path
      if (isMoved) styles.push(`@keyframes a${at}{from{d:path("${was[at]}")}}`)
      return `<path fill="${fillOf(names[model]!)}" d="${path}"${isMoved ? ` style="animation:a${at} .7s ease-out"` : ''}/>`
    }).join('')
  }).join('')
  const ground = starts.map((start, n) => `M${round(start * dx)} ${FOOT + 0.5}H${round((pauses[n]?.at ?? columns.length) * dx)}`).join('')
  const breaks = pauses.map(({ at }) => { const x = round((at + 0.5) * dx); return `M${x - 3} ${FOOT + 1}l3-9M${x + 1} ${FOOT + 1}l3-9` }).join('')
  const newest = change?.kind === 'failed' ? columns.reduce((last, column, at) => (column?.mark ? at : last), -1) : -1
  const marks = columns.map((column, at) => {
    if (!column?.mark) return ''
    const near = Math.ceil(8 / dx) // columns that the mark is as wide as
    const top = Math.max(...columns.slice(Math.max(0, at - near), at + near + 1).map(one => (one?.counts ?? []).reduce((sum, count) => sum + count, 0)))
    const [x, y] = [Math.min(width - 8, Math.max(8, (at + 0.5) * dx)), FOOT - top * each - 10]
    const mark = at === newest ? `<g style="animation:drop .5s ease-in">${MARK[column.mark]}</g>` : MARK[column.mark]
    return `<g transform="translate(${round(x)} ${round(y)})"${column.isSeen ? ' opacity=".45"' : ''}>${mark}</g>`
  }).join('')
  if (newest >= 0) styles.push('@keyframes drop{from{transform:translateY(-16px);opacity:0}}')
  const last = columns.at(-1)
  let way = ''
  if (change?.from !== undefined && last) {
    const heightOf = (model: number): number => FOOT - last.counts.reduce((sum, count, at) => sum + (at > model ? count : at === model ? count / 2 : 0), 0) * each
    const [from, to] = [Math.max(6, heightOf(change.from) - (last.counts[change.from] ? 0 : 8)), heightOf(change.at)]
    styles.push(`@keyframes way{from{transform:translateY(${round(from - to)}px);opacity:1}70%{transform:none;opacity:1}to{opacity:0}}`)
    way = `<circle cx="${width - 6}" cy="${round(to)}" r="4" fill="${ROUTE}" opacity="0" style="animation:way .9s ease-in-out"/>`
  }
  return `<svg ${SVG} width="${width}" height="${HIGH}" viewBox="0 0 ${width} ${HIGH}">${styles.length ? `<style>${styles.join('')}@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>` : ''}<defs>${names.some(isStriped) ? STRIPES : ''}</defs>`
    + `${body}<path d="${ground}" stroke="${NEUTRAL}" opacity=".6"/><path d="${breaks}" stroke="${NEUTRAL}" stroke-width="1.5" fill="none"/>${marks}${way}</svg>`
}

/** What the picture says, for a reader that can't see it. */
function toldOf(tide: Tide, { models, runs }: Scene): string {
  const [first, last] = endsOf(tide)
  const bad = (['failed', 'stopped'] as const).map(state => ({ state, count: runs.filter(run => run.state === state).length })).filter(({ count }) => count)
  return `How many agents worked at once, from ${first} to ${last}. ${scaleOf(tide)}. ${models.map(({ name, count }) => `${modelName(name)}: ${count}`).join(', ')}${bad.length ? `. Marked where they ended: ${bad.map(({ state, count }) => `${count} ${state}`).join(', ')}` : ''}.`
}

const small = (kit: AppKit, parts: readonly Part[]): RenderElement => kit.Text({ size: 'footnote', tabular: true, wrap: 'wrap', children: parts.map(({ text, dim, strong }) => kit.Text({ ...(dim ? { dimColor: true } : {}), ...(strong ? { weight: 'semibold' as const } : {}), children: text })) })
const quiet = (kit: AppKit, text: string): RenderElement => small(kit, [{ text, dim: true }])

/** One model with its swatch. */
const keyed = (kit: AppKit, name: string, isOn: boolean, parts: readonly Part[]): RenderElement => kit.Box({ alignItems: 'center', columnGap: 0.6, flexWrap: 'nowrap', children: [
  kit.Svg({ source: swatch(name, isOn), alt: '', width: 12, height: 12 }), kit.Box({ flexShrink: 1, children: small(kit, parts) }),
] })

export function tidePicture(kit: AppKit, scene: Scene, width: number): RenderElement | undefined {
  const { models } = scene
  if (!models.length) return undefined
  const tide = tideOf(scene, Math.round(width / COLUMN))
  if (!models.some(({ count }) => count)) {
    return kit.Box({ flexDirection: 'column', rowGap: 0.3, children: models.map(({ name, work, out }) => keyed(kit, name, !out, [{ text: modelName(name), strong: true }, { text: `  ${out ?? work ?? 'no agent'}`, dim: true }])) })
  }
  const [first, last] = endsOf(tide)
  const lengths = [...new Set(tide.pauses.map(({ ms }) => longOf(ms)))].slice(-3).join(', ')
  const middle = !lengths ? longOf(tide.to - tide.from) : `${tide.pauses.length === 1 ? 'a pause' : `${tide.pauses.length} pauses`} left out: ${lengths}`
  return kit.Box({ flexDirection: 'column', rowGap: 0.3, children: [
    quiet(kit, scaleOf(tide)),
    ...(tide.columns.length ? [
      kit.Svg({ source: curveOf(tide, models.map(({ name }) => name), width, changeOf(scene)), alt: toldOf(tide, scene), width: WIDEST }),
      kit.Box({ justifyContent: 'space-between', columnGap: 1, flexWrap: 'wrap', children: [first, middle, last].map(text => quiet(kit, text)) }),
    ] : []),
    kit.Box({ columnGap: 1.6, rowGap: 0.2, flexWrap: 'wrap', children: models.map(({ name, count, usd, isShort, out }) => keyed(kit, name, count > 0, [{ text: modelName(name), ...(count ? { strong: true as const } : { dim: true as const }) },
      { text: ` ${count || (out ? 'out' : 0)}`, ...(count ? {} : { dim: true as const }) }, ...(usd ? [{ text: `  ${isShort ? '>' : ''}${money(usd)}`, dim: true as const }] : [])])) }),
  ] })
}
