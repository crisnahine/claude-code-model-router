// What /model-router answers, drawn in a terminal from the answer's own Markdown, so one in a resumed conversation looks the same.
import type { Elements, RenderElement } from 'claude-code'
import { bare, claudeForm, isId } from '../core/ids'
import { chip, familyOf, modelName, ORDER, sign, size, textOf } from './marks'
import type { Manner, Part } from './marks'
import { line } from './parts'

type Kit = Elements['terminal']
type Table = { kind: 'table'; head: string[]; rows: string[][]; isRight: boolean[] }
/** `isApart`: a blank line stands before it. */
type Block = (Table | { kind: 'text' | 'item'; text: string }) & { isApart: boolean }

const INLINE = /\*\*(.+?)\*\*|`(.+?)`/g
const RUNS = /^(\S+|not reported|not a plain name)( x\d+)?$/ // a model alone in a cell, or with how often it ran, also where nobody knows it
const [GAP, WIDEST] = [2, 100]

const cellsOf = (row: string): string[] => row.replace(/^\||\|$/g, '').split('|').map(cell => cell.trim())

const TABLE = /^\|.*\n\|[\s:|-]+\|\n(?:\|.*(?:\n|$))+/gm
/** An answer with the rows of each table of models from the weakest to the strongest, and a name that is no model's last. */
export const inOrder = (text: string): string => text.replace(TABLE, table => {
  const [head, line, ...rows] = table.trimEnd().split('\n') as [string, string, ...string[]]
  const placeOf = (row: string): number => { const family = familyOf(cellsOf(row)[0]); return family ? ORDER.indexOf(family) : ORDER.length }
  return cellsOf(head)[0] !== 'Model' ? table : [head, line, ...rows.sort((a, b) => placeOf(a) - placeOf(b))].join('\n') + (table.endsWith('\n') ? '\n' : '')
})

const WORDS = /`[^`\n]*`|[\w.:@/-]+/g
/** A text with each whole ID of a model as the pane names it. One in code is there to be typed. */
export const named = (text: string): string => text.replace(WORDS, found => {
  const [word] = found.includes('claude-') ? /^.*\w/.exec(found)! : [found] // with no full stop behind it
  const id = claudeForm(bare(word))
  return isId(id) ? modelName(id) + found.slice(word.length) : found
})

function blocksOf(text: string): Block[] {
  const lines = text.split('\n')
  const blocks: Block[] = []
  for (let at = 0; at < lines.length; at++) {
    const now = lines[at]!
    const isApart = at > 0 && !lines[at - 1]!.trim()
    if (now.startsWith('|') && /^\|[\s:|-]+\|$/.test(lines[at + 1] ?? '')) {
      const table = { kind: 'table' as const, isApart, head: cellsOf(now), rows: [] as string[][], isRight: cellsOf(lines[at + 1]!).map(cell => /^-+:$/.test(cell)) }
      for (at += 2; lines[at]?.startsWith('|'); at++) table.rows.push(cellsOf(lines[at]!))
      at--
      blocks.push(table)
    } else if (now.startsWith('- ')) blocks.push({ kind: 'item', isApart, text: now.slice(2) })
    else if (now.trim()) blocks.push({ kind: 'text', isApart, text: now })
  }
  return blocks
}

/** Text with its bold and code told apart, the marks around them gone. A model in bold is drawn as it is drawn everywhere. */
function inline(text: string, manner: Manner): Part[] {
  const parts: Part[] = []
  let from = 0
  for (const found of text.matchAll(INLINE)) {
    if (found.index > from) parts.push({ text: named(text.slice(from, found.index)) })
    const [whole, bold, code] = found
    parts.push(...(bold === undefined ? [{ text: code!, color: 'suggestion' }] : RUNS.test(bold) && familyOf(bold) ? chip(bold, manner) : [{ text: bold, strong: true as const }]))
    from = found.index + whole.length
  }
  return from < text.length ? [...parts, { text: named(text.slice(from)) }] : parts
}

/** What a cell says: `pieces` is its text, or where it names models one for each, drawn as it is drawn everywhere. `least` is the width
 *  that breaks no word and no model's name. */
type Cell = { pieces: Part[][]; least: number }

const longest = (of: readonly number[]): number => Math.max(0, ...of)
const textCell = (parts: Part[]): Cell => ({ pieces: [parts], least: longest(textOf(parts).split(' ').map(word => word.length)) })

function cellOf(cell: string, manner: Manner): Cell {
  const runs = cell.split(', ').map(one => RUNS.exec(one))
  if (!runs.every(run => run && (familyOf(run[1]) || run[2]))) return textCell(inline(cell, manner))
  const pieces = runs.map(run => [...(run![1]!.includes(' ') ? [{ text: run![1]! }] : chip(run![1]!, manner)), ...(run![2] ? [{ text: run![2], dim: true as const }] : [])])
  return { pieces, least: longest(pieces.map(size)) }
}

const inOne = ({ pieces }: Cell): Part[] => pieces.flatMap((piece, at) => (at ? [{ text: ', ' }, ...piece] : piece))

/** The models of a cell in as few rows as hold them, with none of them broken. */
function flowed({ pieces }: Cell, width: number): Part[][] {
  const rows: Part[][] = []
  for (const piece of pieces) {
    const last = rows.at(-1)
    if (last && size(last) + 2 + size(piece) <= width) last.push({ text: ', ' }, ...piece)
    else rows.push([...piece])
  }
  return rows
}

/** The columns' widths: what each holds, with the widest giving way until the row fits. None where a word would have to break. */
function widths(rows: readonly (readonly Cell[])[], room: number): number[] | undefined {
  const most = (of: (cell: Cell) => number): number[] => rows[0]!.map((_, at) => longest(rows.map(row => of(row[at]!))))
  const [wide, floor] = [most(cell => size(inOne(cell))), most(cell => cell.least)]
  for (let over = wide.reduce((sum, one) => sum + one, GAP * (wide.length - 1)) - room; over > 0; over--) {
    const free = wide.map((one, at) => (one > floor[at]! ? one : 0))
    if (!free.some(Boolean)) return undefined
    wide[free.indexOf(longest(free))]!--
  }
  return wide
}

function tableOf(kit: Kit, { head, rows, isRight }: Table, manner: Manner, room: number): RenderElement {
  const titles = head.map(text => textCell([{ text, dim: true }]))
  // The first column names an agent or a level, but where its head says otherwise, and an agent can be named after a model.
  const cells = rows.map(row => head.map((_, at) => (at || head[0] === 'Model' ? cellOf(row[at] ?? '', manner) : textCell(inline(row[0] ?? '', manner)))))
  const drawn = [...(head.some(Boolean) ? [titles] : []), ...cells]
  const wide = manner === 'spoken' ? undefined : widths(drawn, room)
  const inside = (cell: Cell, width: number): RenderElement => (cell.pieces.length < 2 || size(inOne(cell)) <= width ? line(kit, inOne(cell), 'wrap')
    : kit.Box({ flexDirection: 'column', children: flowed(cell, width).map(row => line(kit, row, 'wrap')) }))
  if (wide) {
    return kit.Box({ flexDirection: 'column', children: drawn.map(row => kit.Box({ columnGap: GAP, children: row.map((cell, at) =>
      kit.Box({ width: wide[at]!, flexShrink: 0, ...(isRight[at] ? { justifyContent: 'flex-end' as const } : {}), children: inside(cell, wide[at]!) })) })) })
  }
  // Too narrow for the columns, or read out: each row is its first cell, and under it a line for each of the others, with its head. A value
  // that would break beside its head stands under it.
  const label = longest(head.slice(1).map(text => text.length))
  const beside = room - label - 2 * GAP
  const valued = (cell: Cell, title: RenderElement): RenderElement => (cell.least > beside
    ? kit.Box({ flexDirection: 'column', paddingLeft: GAP, children: [title, kit.Box({ paddingLeft: GAP, children: inside(cell, room - 2 * GAP) })] })
    : kit.Box({ columnGap: GAP, paddingLeft: GAP, children: [kit.Box({ width: label, flexShrink: 0, children: title }), inside(cell, beside)] }))
  return kit.Box({ flexDirection: 'column', children: cells.map(([first, ...rest]) => kit.Box({ flexDirection: 'column', children: [
    line(kit, inOne(first!), 'wrap'), ...rest.map((cell, at) => valued(cell, line(kit, inOne(titles[at + 1]!)))),
  ] })) })
}

export function terminalAnswer(kit: Kit, text: string, manner: Manner, columns: number): RenderElement {
  const room = Math.min(WIDEST, Math.max(12, columns - 6))
  return kit.Box({ flexDirection: 'column', width: room + 2, paddingLeft: 2, rowGap: 0, children: [
    line(kit, [...sign(manner), { text: 'Model Router', strong: true }]),
    ...blocksOf(text).map(block => kit.Box({ marginTop: block.isApart ? 1 : 0, children: block.kind === 'table' ? tableOf(kit, block, manner, room)
      : block.kind === 'item' ? kit.Box({ columnGap: 1, children: [line(kit, [{ text: manner === 'bars' ? '·' : '-', dim: true }]), line(kit, inline(block.text, manner), 'wrap')] })
        : line(kit, inline(block.text, manner), 'wrap') })),
  ] })
}
