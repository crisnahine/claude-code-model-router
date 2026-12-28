// The board in an app: dark tiles with large figures, and a row for each agent with its state on a tile. A tile that changed turns over once, by the picture itself.
import type { RenderElement } from 'claude-code'
import { cut, familyOf, modelName, money } from '../marks'
import type { State } from '../marks'
import { modelIcon } from '../svg'
import { faceOf } from './board-lines'
import type { AppKit, Line } from './look'
import type { Scene } from './scene'

const [TILE, HINGE, INK, QUIET, FAILED, STOPPED] = ['#23262F', '#656C7C', '#F2EFE6', '#A3A6AE', '#FF7D8F', '#FFC94D'] // a tile has its own ground, so it reads on a light page and a dark one
const TINTS = { haiku: '#5FC7B6', sonnet: '#B1B9F9', opus: '#F09070', fable: '#C3A2FF' }
const RECENT_MS = 2_000 // for as long a change of a count is new
const FACE = 'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-weight="600" text-anchor="middle"'
// Without motion each tile shows the new text at once: what turns is drawn over it, and is hidden until it moves.
const TURN = '<style>.o{opacity:0}.a{animation:a .32s ease-in}.b{animation:b .32s linear}.c{animation:c .32s ease-out}'
  + '@keyframes a{0%{opacity:1;transform:none}50%{opacity:1;transform:scaleY(0)}100%{opacity:0;transform:scaleY(0)}}@keyframes b{0%,99%{opacity:1}}@keyframes c{0%,50%{transform:scaleY(0)}100%{transform:none}}'
  + '@media (prefers-reduced-motion:reduce){.a,.b,.c{animation:none}}</style>'

type Tile = { text: string; was?: string; fill: string }
/** Tiles side by side as one picture. */
function tiles(all: readonly Tile[], width: number, height: number, size: number, alt: string): { source: string; alt: string; width: number; height: number } {
  const mid = height / 2
  const isLarge = size > 20 // the hinge crosses a large figure, and lies behind a word so that it strikes none out
  const body = all.map(({ text, was = text, fill }, at) => {
    const x = at * (width + 2)
    const hinge = `<path d="M${x} ${mid}h${width}" stroke="#000" stroke-opacity=".5"/>`
    const face = (said: string): string => `<rect x="${x}" width="${width}" height="${height}" rx="3" fill="${TILE}"/>${isLarge ? '' : hinge}<text x="${x + width / 2}" y="${mid + size * 0.355}" font-size="${size}" fill="${said === text ? fill : INK}">${said}</text>`
    const half = (isTop: boolean, said: string, look: string): string => `<g clip-path="url(#${isTop ? 't' : 'l'})"><g class="${look}" style="transform-origin:0 ${mid}px">${face(said)}</g></g>`
    const turning = was === text ? '' : half(false, was, 'o b') + half(true, was, 'o a') + half(false, text, 'c')
    return face(text) + turning + `${isLarge ? hinge : ''}<path d="M${x} ${mid}h3m${width - 6} 0h3" stroke="${HINGE}" stroke-width="1.5"/>`
  }).join('')
  const whole = all.length * (width + 2) - 2
  const isTurning = all.some(({ text, was = text }) => was !== text)
  return { alt, width: whole, height, source: `<svg xmlns="http://www.w3.org/2000/svg" width="${whole}" height="${height}" viewBox="0 0 ${whole} ${height}">`
    + (isTurning ? `${TURN}<defs><clipPath id="t"><rect width="${whole}" height="${mid}"/></clipPath><clipPath id="l"><rect y="${mid}" width="${whole}" height="${mid}"/></clipPath></defs>` : '') + `<g ${FACE}>${body}</g></svg>` }
}

/** The counts as they were before the newest change, where that is only a moment ago. */
function countsBefore(scene: Scene, counts: Partial<Record<State, number>>): Partial<Record<State, number>> {
  const { news } = faceOf(scene)
  if (!news || scene.now < news.at || scene.now - news.at >= RECENT_MS) return counts
  return { ...counts, [news.state]: (counts[news.state] ?? 1) - 1, ...(news.state === 'working' ? {} : { working: (counts.working ?? 0) + 1 }) }
}

const [WIDE, HIGH] = [26, 40] // pixels, of a large figure's tile
const APART = 1.6 // columns. A number, since VS Code draws a named step as none
const LETTER = 8 // about, of the words beside them
const PAIRS = [['working', 'waiting'], ['failed', 'stopped'], ['done', 'ended']] as const

/** The large numbers and a line of the models. With no agent yet, what each model is for. */
export function appBoard(kit: AppKit, scene: Scene, width: number): RenderElement | undefined {
  const { models, cost } = scene
  if (!models.length) return undefined
  const mark = (name: string): RenderElement => kit.Svg({ source: modelIcon(name), width: 14, height: 17, alt: '' })
  if (!scene.counts.length) {
    return kit.Box({ flexDirection: 'column', rowGap: 0.3, children: models.map(({ name, work, out }) => kit.Box({ columnGap: 0.6, alignItems: 'flex-start', flexWrap: 'nowrap', children: [mark(name),
      kit.Box({ width: 8, flexShrink: 0, children: kit.Text({ size: 'footnote', weight: 'medium', wrap: 'truncate-end', children: modelName(name) }) }),
      kit.Box({ flexDirection: 'column', flexShrink: 1, children: kit.Text({ size: 'footnote', dimColor: true, wrap: 'wrap', children: out ?? work ?? 'no agent yet' }) })] })) })
  }
  const counts: Partial<Record<State, number>> = Object.fromEntries(scene.counts.map(({ state, count }) => [state, count]))
  const before = countsBefore(scene, counts)
  const [, least, sum] = /^(at least )?(.+)$/.exec(cost) ?? []
  const digits = PAIRS.reduce((all, [state]) => all + String(counts[state] ?? 0).length, 0)
  const isBeside = digits * (WIDE + 2) + 'workingfaileddone'.length * LETTER + 60 + (sum ?? '').length * 12 <= width
  const numbers = PAIRS.map(([state, small]) => {
    const [count, less] = [counts[state] ?? 0, counts[small] ?? 0]
    const [text, fill] = [String(count), !count ? QUIET : state === 'failed' ? FAILED : state === 'done' ? QUIET : INK]
    const was = String(before[state] ?? 0).padStart(text.length).slice(-text.length)
    const words = [...(less ? [kit.Text({ size: 'footnote', dimColor: true, children: `${less} ${small}` })] : []), kit.Text({ size: 'footnote', ...(count && state !== 'done' ? { weight: 'semibold' as const } : { dimColor: true }), children: state })]
    return kit.Box({ flexDirection: isBeside ? 'row' : 'column', columnGap: 0.6, alignItems: isBeside ? 'flex-end' : 'flex-start', flexShrink: 0, children: [
      kit.Svg(tiles([...text].map((one, at) => ({ text: one, was: was[at]!, fill })), WIDE, HIGH, 28, text)), kit.Box({ flexDirection: isBeside ? 'column' : 'column-reverse', children: words })] })
  })
  const spent = sum ? [kit.Box({ flexDirection: 'column', alignItems: 'flex-end', flexGrow: 1, children: [kit.Text({ size: 'title', weight: 'semibold', tabular: true, children: sum }), kit.Text({ size: 'footnote', dimColor: true, children: `${least ?? ''}estimated` })] })] : []
  return kit.Box({ flexDirection: 'column', rowGap: 0.6, children: [
    kit.Box({ alignItems: 'flex-start', columnGap: APART, rowGap: 0.5, flexWrap: 'wrap', children: [...numbers, ...spent] }),
    kit.Box({ alignItems: 'center', columnGap: APART, rowGap: 0.3, flexWrap: 'wrap', children: models.map(({ name, count, usd, isShort, out, states }) => kit.Box({ alignItems: 'center', columnGap: 0.6, flexWrap: 'nowrap', flexShrink: 0, children: [mark(name),
      kit.Text({ size: 'footnote', tabular: true, children: [kit.Text({ ...(states.working ? { weight: 'semibold' as const } : {}), children: cut(modelName(name), 14, 'app') }), kit.Text({ dimColor: true, children: ` ${out && !count ? 'out' : count}${usd ? ` ${isShort ? 'at least ' : ''}${money(usd)}` : ''}` })] })] })) }),
  ] })
}

const [WORD, TALL] = [66, 20] // pixels, of a tile with a state
const ROOMY = 56 // columns. With fewer a row leaves out how long the agent took

export function appRow(kit: AppKit, { name, state, was = state, model, time, cost, isQuiet }: Line & { was?: State | 'none' }, columns: number): RenderElement {
  const family = familyOf(model)
  const fill = isQuiet ? QUIET : state === 'failed' ? FAILED : state === 'stopped' ? STOPPED : family ? TINTS[family] : INK
  const small = (text: string, width: number, isRight: boolean, isDim: boolean): RenderElement => kit.Box({ width, flexShrink: 0, ...(isRight ? { justifyContent: 'flex-end' as const } : {}),
    children: kit.Text({ size: 'footnote', tabular: true, wrap: 'truncate-end', ...(isDim ? { dimColor: true } : {}), children: text || ' ' }) })
  return kit.Box({ alignItems: 'center', columnGap: 1, flexWrap: 'nowrap', children: [
    kit.Svg(tiles([{ text: state, was: was === 'none' ? '' : was, fill }], WORD, TALL, 11.5, state)),
    kit.Box({ flexDirection: 'column', flexGrow: 1, flexShrink: 1, minWidth: 0, children: kit.Text({ wrap: 'truncate-end', ...(isQuiet ? { dimColor: true } : { weight: 'semibold' as const }), children: name }) }),
    small(model ? cut(modelName(model), 12, 'app') : '', columns < ROOMY ? 8 : 9, false, true), ...(columns < ROOMY ? [] : [small(time, 7, true, true)]), small(cost, 8, true, isQuiet),
  ] })
}
