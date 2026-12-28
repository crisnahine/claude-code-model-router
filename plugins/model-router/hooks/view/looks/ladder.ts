// The ladder: a rung for each model, the strongest on top, with a mark for each agent on the one it runs on.
import { ladderLines } from '../ladder'
import type { Ladder } from '../ladder'
import { line } from '../parts'
import { mapOf } from '../svg'
import { MARKS } from './look'
import type { Look } from './look'
import type { Scene } from './scene'

const WIDEST = 2000 // pixels. An app shrinks the map to the pane's own width, which no count of columns tells to the pixel

const ladderIn = ({ models, agents }: Scene): Ladder => ({ rungs: models, beads: agents.map(({ state, at, from }) => ({ state, at, ...(from === undefined ? {} : { from }) })) })

export const ladder: Look = {
  ...MARKS,
  name: 'ladder',
  title: 'the ladder',
  terminal: (kit, scene, width) => {
    const [ladder, { manner }] = [ladderIn(scene), scene]
    const lines = ladderLines(ladder, width, manner)
    return [{ rows: lines.length, drawn: scene.isWorking ? kit.Client({ key: 'ladder', module: './ladder-moving.ts', props: { ladder, width, manner }, width, height: lines.length })
      : kit.Box({ flexDirection: 'column', children: lines.map(parts => line(kit, parts)) }) }]
  },
  app: (kit, scene, width) => (scene.models.length ? kit.Svg({ ...mapOf(ladderIn(scene), width), width: WIDEST }) : undefined),
}
