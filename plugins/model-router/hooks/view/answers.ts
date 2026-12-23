// What /model-router answers, drawn in a terminal from the answer's own Markdown, so one in a resumed conversation looks the same.
import type { Elements, RenderElement } from 'claude-code'
import { chip, familyOf, sign, size } from './marks'
import type { Look, Part } from './marks'
import { line } from './parts'

type Kit = Elements['terminal']
type Table = { kind: 'table'; head: string[]; rows: string[][]; isRight: boolean[] }
/** `isApart`: a blank line stands before it. */
type Block = (Table | { kind: 'text' | 'item'; text: string }) & { isApart: boolean }

const INLINE = /\*\*(.+?)\*\*|`(.+?)`/g
const RUNS = /^(\S+)( x\d+)?$/ // a model alone in a cell, or with how often it ran
const [GAP, NARROWEST, WIDEST] = [2, 6, 100]

const cellsOf = (row: string): string[] => row.replace(/^\||\|$/g, '').split('|').map(cell => cell.trim())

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
function inline(text: string, look: Look): Part[] {
  const parts: Part[] = []
  let from = 0
  for (const found of text.matchAll(INLINE)) {
    if (found.index > from) parts.push({ text: text.slice(from, found.index) })
    const [whole, bold, code] = found
    parts.push(...(bold === undefined ? [{ text: code!, color: 'suggestion' }] : RUNS.test(bold) && familyOf(bold) ? chip(bold, look) : [{ text: bold, strong: true as const }]))
    from = found.index + whole.length
  }
  return from < text.length ? [...parts, { text: text.slice(from) }] : parts
}

/** A cell that names models draws each as it is drawn everywhere. */
function cellParts(cell: string, look: Look): Part[] {
  const runs = cell.split(', ').map(one => RUNS.exec(one))
  if (!runs.every(run => run && familyOf(run[1]))) return inline(cell, look)
  return runs.flatMap((run, at): Part[] => [...(at ? [{ text: ', ' }] : []), ...chip(run![1]!, look), ...(run![2] ? [{ text: run![2], dim: true as const }] : [])])
}

/** The columns' widths: what each holds, with the widest giving way until the row fits. */
function widths(rows: readonly (readonly Part[][])[], room: number): number[] {
  const wide = rows[0]!.map((_, at) => Math.max(...rows.map(row => size(row[at] ?? []))))
  let over = wide.reduce((sum, one) => sum + one, GAP * (wide.length - 1)) - room
  while (over-- > 0) {
    const most = wide.indexOf(Math.max(...wide))
    if (wide[most]! <= NARROWEST) break
    wide[most]!--
  }
  return wide
}

function tableOf(kit: Kit, { head, rows, isRight }: Table, look: Look, room: number): RenderElement {
  const drawn = [...(head.some(Boolean) ? [head.map((text): Part[] => [{ text, dim: true }])] : []), ...rows.map(row => head.map((_, at) => cellParts(row[at] ?? '', look)))]
  const wide = widths(drawn, room)
  return kit.Box({ flexDirection: 'column', children: drawn.map(row => kit.Box({ columnGap: GAP, children: row.map((parts, at) =>
    kit.Box({ width: wide[at]!, flexShrink: 0, ...(isRight[at] ? { justifyContent: 'flex-end' as const } : {}), children: line(kit, parts, 'wrap') })) })) })
}

export function terminalAnswer(kit: Kit, text: string, look: Look, columns: number): RenderElement {
  const room = Math.min(WIDEST, Math.max(30, columns - 6))
  return kit.Box({ flexDirection: 'column', paddingLeft: 2, rowGap: 0, children: [
    line(kit, [...sign(look), { text: ' Model Router', strong: true }]),
    ...blocksOf(text).map(block => kit.Box({ marginTop: block.isApart ? 1 : 0, children: block.kind === 'table' ? tableOf(kit, block, look, room)
      : block.kind === 'item' ? kit.Box({ columnGap: 1, children: [line(kit, [{ text: look === 'plain' ? '-' : '·', dim: true }]), line(kit, inline(block.text, look), 'wrap')] })
        : line(kit, inline(block.text, look), 'wrap') })),
  ] })
}
