// What one look of the pane is: the picture over the list, and how it marks a model and a state. The list, its order, the buttons and the text for a
// screen reader are the pane's own, the same under each look.
import type { Elements, RenderElement } from 'claude-code'
import type { LookName } from '../../core/config'
import { markOf, modelName, sign, stateColor, stateMark, styleOf } from '../marks'
import type { Manner, Part, State } from '../marks'
import { modelIcon, stateIcon } from '../svg'
import type { Model, Scene } from './scene'

export type TerminalKit = Elements['terminal']
export type AppKit = Elements[Exclude<keyof Elements, 'terminal'>]
/** A picture and the rows it takes, whatever it shows. `hasSums`: it says the counts and the cost, so the pane leaves its own line of them out. */
export type Picture = { rows: number; drawn: RenderElement; hasSums?: true }
export type Icon = { source: string; width: number; height: number }

export const NARROW = 52 // with fewer cells than this an agent's time and cost leave the row of its name, and no list is a table

/** An agent as a line of a table says it. `isQuiet`: it is done, or the person has seen how it ended. */
export type Line = { name: string; state: State; model?: string; time: string; cost: string; isQuiet: boolean }

export type Look = {
  name: LookName
  /** For people, as part of a sentence. */
  title: string
  /** In a terminal: the picture in at most `width` cells, and after it lower ones for a pane with fewer rows, down to one line. None is asked for a
   *  screen reader. A `Client` in it has a `key` of its own, so that the timers of one look end as another is drawn. */
  terminal: (kit: TerminalKit, scene: Scene, width: number) => readonly Picture[]
  /** In an app: the picture, about `width` pixels wide. A pane with less `room` than that scales a picture down, but not the words beside it. */
  app: (kit: AppKit, scene: Scene, width: number, room?: number) => RenderElement | undefined
  /** Before the line under a terminal's prompt. */
  sign: (scene: Scene) => readonly Part[]
  /** Before an agent in the list of a terminal, one cell. */
  mark: (state: State, model: string | undefined, manner: Manner) => Part
  /** The same in an app. */
  stateIcon: (state: State, model: string | undefined) => Icon
  /** Beside a model's name in an app, in the list and under a call. */
  modelIcon: (model: string) => Icon
  /** The picture in an app says the counts and the cost of the agents. */
  hasAppSums?: true
  /** The list as a table in a terminal: what a line for an agent shows, in one row, and the head over them. The pane makes each line a button, so no `Client`
   *  can stand in it. A pane under `NARROW` cells has its own lines. */
  table?: { head: (kit: TerminalKit, width: number) => RenderElement; row: (kit: TerminalKit, line: Line, width: number, manner: Manner) => RenderElement }
  /** The same in an app: an agent in one row of about `columns`, in place of a card. A pane under 40 columns keeps the cards. `was`: the state it had until
   *  a moment ago, where that is known. */
  appRow?: (kit: AppKit, line: Line & { was?: State | 'none' }, columns: number) => RenderElement
  /** The picture needs `scene.runs` with the agents that have no row any more. */
  isOverTime?: true
}

/** Small words of an app's picture. */
export const smallText = (kit: AppKit, parts: readonly Part[]): RenderElement => kit.Text({ size: 'footnote', tabular: true, children: parts.map(({ text, color, dim, strong }) =>
  kit.Text({ ...(color ? { color } : {}), ...(dim ? { dimColor: true } : {}), ...(strong ? { weight: 'semibold' as const } : {}), children: text })) })

export const NONE = 'no agent'
const TOLD: readonly State[] = ['working', 'failed', 'stopped', 'waiting']
/** How many of a model's agents work, failed, were stopped or wait, each number after its mark: with gaps, without, and with the last left out one by one. */
export function statesIn({ name, states }: Model, manner: Manner): Part[][] {
  const each = (gap: string): Part[][] => TOLD.flatMap(state => {
    const color = stateColor(state) ?? styleOf(name)?.[manner === 'app' ? 'mid' : 'color'] // an app has no theme color for some of the models
    return states[state] ? [[{ text: `${stateMark(state, manner)}${gap}`, ...(color ? { color } : {}), strong: true as const }, { text: String(states[state]), strong: true as const }]] : []
  })
  const [wide, tight] = [each(' '), each('')]
  return [wide, ...tight.map((_, left) => tight.slice(0, tight.length - left))].filter(({ length }) => length).map(spaced)
}
const spaced = (groups: readonly Part[][]): Part[] => groups.flatMap((group, at) => (at ? [{ text: ' ' }, ...group] : group))

/** With less of an app's room than this, in pixels, two columns of words don't fit beside each other, nor does a picture with words keep them readable. */
export const SLIM = 176
/** Each model in a line of its own beside its mark, where an app has no room for more: how its agents do, or before the first one which work it gets. */
export const modelLines = (kit: AppKit, { models, counts }: Scene, iconOf: (name: string) => Icon = MARKS.modelIcon): RenderElement =>
  // Numbers, since down a column VS Code draws the steps `xs` and `sm` as none.
  kit.Box({ flexDirection: 'column', rowGap: 0.5, children: models.map(model => {
    const [{ name, work, out, count }, [, told]] = [model, statesIn(model, 'app')]
    const rest = out ?? (count ? `${count} in all` : counts.length ? NONE : work ?? NONE)
    const says: Part[] = [{ text: modelName(name), strong: true }, ...(told ? [{ text: ' ' }, ...told] : []), { text: `\u00a0· ${rest}`, dim: true }]
    return kit.Box({ alignItems: 'flex-start', columnGap: 0.6, flexWrap: 'nowrap', children: [kit.Svg({ ...iconOf(name), alt: '' }), kit.Box({ flexDirection: 'column', flexShrink: 1, children: smallText(kit, says) })] })
  }) })

/** The marks of a look that brings none of its own. */
export const MARKS: Pick<Look, 'sign' | 'mark' | 'stateIcon' | 'modelIcon'> = {
  sign: ({ manner }) => sign(manner),
  mark: markOf,
  stateIcon: (state, model) => ({ source: stateIcon(state, model), width: 18, height: 18 }),
  modelIcon: model => ({ source: modelIcon(model), width: 14, height: 17 }),
}
