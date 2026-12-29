// What a pane of each height has room for under each look. It stands apart from looks.test.ts, since both take long and Node.js runs files side by side.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Board, Gone } from '../../plugins/model-router/hooks/view/ladder.ts'
import type { Look } from '../../plugins/model-router/hooks/view/looks/look.ts'
import { all, kit, listed, said, session, shown, sizeOf } from './drawing.ts'
import type { Node } from './drawing.ts'

const { terminalPane } = await import('../../plugins/model-router/hooks/view/terminal.ts')
const { LOOKS } = await import('../../plugins/model-router/hooks/view/looks/index.ts')

const buttons = (pane: Node): string[] => all(pane, 'Button').map(({ props }) => String(props.key))

test('a pane with no room for the line on the session names the model that answers in its first line, and that takes no row, whatever the look', () => {
  const draw = (look: Look, board: Board, gone: Gone[], columns: number, rows: number): any => terminalPane(kit(), shown(look, { board, gone }), columns, rows)
  for (const look of Object.values(LOOKS)) for (const [count, working] of [[0, 0], [1, 0], [1, 1], [5, 2], [45, 4], [200, 8]] as const) for (const more of [{}, { routing: false }]) {
    const { board, gone } = session(count, working)
    for (const columns of [28, 40, 60, 80, 100]) for (let rows = 4; rows <= 40; rows++) {
      const [is, was] = [{ on: 'claude-sonnet-5-6' }, {}].map(on => draw(look, { ...board, ...more, ...on }, gone, columns, rows))
      const say = `${look.name}, ${count} agents, ${columns}x${rows}, ${JSON.stringify(more)}`
      if (columns >= 80 && !('routing' in more)) assert.match(said(is).join(' ').replaceAll('\u00a0', ' '), /this conversation: ▃ Sonnet 5\.6|Sonnet 5\.6 answers/, say)
      if (!said(was).join(' ').includes('This session:')) assert.deepEqual([listed(is, board.agents), buttons(is)], [listed(was, board.agents), buttons(was)], say) // that line can take a row more
      assert.ok(sizeOf(is, columns).rows <= Math.max(rows, sizeOf(was, columns).rows), say)
    }
  }
})

test('a pane with rows to spare says what all agents cost, whatever the look', () => {
  const { board } = session(5, 2)
  const long = { ...board, agents: board.agents.map((one, at) => ({ ...one, name: `${one.name}, with a name that takes two lines`, status: ['completed', 'failed', 'killed'][at] ?? one.status })) }
  for (const look of Object.values(LOOKS)) for (const columns of [36, 44]) for (let rows = 12; rows <= 60; rows++) {
    const pane = terminalPane(kit(), shown(look, { board: long }), columns, rows)
    const free = rows - sizeOf(pane, columns).rows
    assert.ok(free < 4 || said(pane).some(line => line.includes('$1.25')), `${look.name}, ${columns}x${rows}: ${free} rows free`)
  }
})
