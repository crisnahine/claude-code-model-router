// The ladder: a rung for each model, the strongest on top, with a mark for each agent on the one it runs on.
import { ladderLines } from '../ladder'
import type { Ladder } from '../ladder'
import { paneLine } from '../marks'
import { mapOf, WIDEST } from '../svg'
import { MARKS, SLIM, workLines } from './look'
import type { Look } from './look'
import type { Scene } from './scene'

const ladderIn = ({ models, agents }: Scene): Ladder => ({ rungs: models, beads: agents.map(({ state, at, from }) => ({ state, at, ...(from === undefined ? {} : { from }) })) })

export const ladder: Look = {
  ...MARKS,
  name: 'ladder',
  title: 'the ladder',
  terminal: (kit, scene, width) => {
    const [ladder, { manner }] = [ladderIn(scene), scene]
    const lines = ladderLines(ladder, width, manner)
    return [{ rows: lines.length, drawn: scene.isWorking ? kit.Client({ key: 'ladder', module: './ladder-moving.ts', props: { ladder, width, manner }, width, height: lines.length })
      : kit.Box({ flexDirection: 'column', children: lines.map(parts => paneLine(kit, parts)) }) }]
  },
  app: (kit, scene, width, room = width) => {
    if (!scene.models.length) return undefined
    return !scene.counts.length && room < SLIM ? workLines(kit, scene.models) : kit.Svg({ ...mapOf(ladderIn(scene), width), width: WIDEST })
  },
}
