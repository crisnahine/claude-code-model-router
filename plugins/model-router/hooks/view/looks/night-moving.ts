// The house while something happens in it: the lift rides to the floor where an agent started, a window lights up, goes dark or fails. Claude Code draws this
// file on its own drawing thread. Between two events no timer runs, so a house at rest costs nothing.
import type { ClientModule } from 'claude-code'
import type { Manner } from '../marks'
import { rowsIn } from '../marks'
import { houseRows } from './night-house'
import type { House, Light, Motion, Size } from './night-house'

const BEAT_MS = 120
// How far a light is up at each beat, from 0 to 2, and -1 for dark.
const STEPS = { start: [-1, 0, 1], over: [2, 1, 0], fail: [2, -1, 2, -1, -1] }
const WAY = 6 // beats that the way of a moved agent stays
const PER_FLOOR = 2 // beats that the lift takes

type Event = { kind: keyof typeof STEPS; at: number }
type Known = Map<string, { light: Light; floor: number }>
/** The floors that the lift goes to, one after the other, from the beat `at` on. `isMoved`: it fetches the agent `id` where its call would have run. */
type Ride = { stops: readonly number[]; at: number; id: string; isMoved: boolean }
/** What the drawing keeps between two calls. */
type Shift = { beat: number; known: Known; lift: number; ride?: Ride; events: Map<string, Event>; stop?: () => void }

const knownOf = ({ floors }: House): Known => new Map(floors.flatMap(({ rooms }, floor) => rooms.flatMap(({ id, light }) => (id === undefined ? [] : [[id, { light, floor }] as const]))))
const legs = ({ stops }: Ride): { from: number; to: number; beats: number }[] => stops.slice(1).map((to, at) => ({ from: stops[at]!, to, beats: Math.ceil(Math.abs(to - stops[at]!) * PER_FLOOR) }))
const lengthOf = (ride: Ride): number => legs(ride).reduce((sum, { beats }) => sum + beats, 0)

/** Where the lift is now. */
function liftOf({ ride, lift, beat }: Shift): number {
  let left = ride ? beat - ride.at : 0
  for (const { from, to, beats } of ride ? legs(ride) : []) {
    if (left < beats) return from + (Math.sign(to - from) * left) / PER_FLOOR
    left -= beats
  }
  return ride?.stops.at(-1) ?? lift
}

/** Notes what is new since the last house. */
function note(shift: Shift, house: House, isStill: boolean): void {
  const [next, was] = [knownOf(house), shift.known]
  const here = liftOf(shift)
  for (const [id, { light, floor }] of isStill ? [] : next) {
    const old = was.get(id)
    const isBrought = light === 'working' && (old?.light !== 'working' || old.floor !== floor)
    if (isBrought) {
      const from = old?.light === 'working' ? old.floor : house.from[id]
      shift.events.set(id, { kind: 'start', at: shift.beat })
      if (id === house.last) shift.ride = { stops: from === undefined ? [here, floor] : [here, from, floor], at: shift.beat, id, isMoved: from !== undefined }
    } else if (old?.light === 'working' && light !== 'working') shift.events.set(id, { kind: light === 'failed' || light === 'stopped' ? 'fail' : 'over', at: shift.beat })
  }
  Object.assign(shift, { known: next, lift: house.lift })
}

/** What moves at this beat, or undefined once all of it is over. */
function motionOf(shift: Shift): Motion | undefined {
  const { ride, events, beat } = shift
  const lights: Record<string, number> = {}
  for (const [id, { kind, at }] of events) {
    const step = beat - at - (ride?.id === id && kind === 'start' ? lengthOf(ride) : 0)
    if (step >= STEPS[kind].length) events.delete(id)
    else lights[id] = STEPS[kind][step] ?? -1
  }
  const [gone, long] = ride ? [beat - ride.at, lengthOf(ride)] : [0, 0]
  const isWay = !!ride?.isMoved && long > 0 && gone < long + WAY
  if (ride && gone >= long && !isWay && !events.has(ride.id)) shift.ride = undefined
  if (!events.size && !shift.ride) return undefined
  return { lift: liftOf(shift), isRiding: !!ride && gone < long, ...(isWay ? { way: ride!.stops.slice(-2) as [number, number] } : {}), lights }
}

const Moving: ClientModule<{ house: House; width: number; size: Size; manner: Manner }, { shift: Shift; beat: number }> = ({ house, width, size, manner }, surface) => {
  const isStill = surface.isMotionReduced || !surface.isWindowFocused
  const shift: Shift = surface.state?.shift ?? { beat: 0, known: knownOf(house), lift: house.lift, events: new Map() }
  if (!surface.state) surface.setState({ shift, beat: 0 })
  note(shift, house, isStill)
  if (isStill) Object.assign(shift, { ride: undefined, events: new Map() })
  const motion = motionOf(shift)
  if (motion && !shift.stop) {
    shift.stop = surface.every(BEAT_MS, () => surface.setState({ shift, beat: ++shift.beat }))
  } else if (!motion) {
    shift.stop?.()
    shift.stop = undefined
  }
  return rowsIn(surface.elements, houseRows(house, width, size, manner, motion) ?? [])
}

export default Moving
