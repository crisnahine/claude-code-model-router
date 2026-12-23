// The count of the main conversation's own tool calls, which brings the note that hands its work to agents and, under delegation:
// strict, the refusals after it. $ and events never enter it, and a handler that awaits between two reads of it reads it again.
import { HANDOFF } from '../core/notes'
import type { Gauge } from './board'

// Rounds of refusals with no agent started before they stop, so a setup that hides the Agent call's failure can't hold a turn shut.
const ROUNDS = 5
// Most refusals one round holds, so the refusals end even if no request is ever seen.
const BATCH = 8

type Hold = { id: string; release: () => void }

export class Counter {
  /** Whether the session is told to delegate, and whether refusals follow the note. */
  mode: 'off' | 'on' | 'strict' = 'off'
  private moved = 0 // characters sent and brought back since an agent last started
  private hasActed = false // a call edited a file or ran code, so what was read before it is spent
  private isLifted = false // no refusal until an agent starts or the turn ends
  private isOwed = false // Claude hasn't read yet that the refusals ended
  // A round is the refusals one request of the main conversation brings.
  private step = 0
  private rounds = 0
  private struckStep = -1
  private struck = 0
  private starting = 0 // the main conversation's agent starts under way
  private readonly holds: Hold[] = [] // the Agent calls that raised it, oldest first

  private get bar(): number { return this.hasActed ? HANDOFF.acted : HANDOFF.after }
  get acted(): boolean { return this.hasActed }

  restart(): void {
    this.moved = this.rounds = this.struck = 0
    this.struckStep = -1
    this.hasActed = this.isLifted = this.isOwed = false
  }

  /** The refusals end, and Claude is owed the word. */
  lift(): void {
    if (!this.isLifted && this.mode === 'strict') this.isOwed = true
    this.isLifted = true
  }

  /** Whether Claude is owed that word, which this pays. */
  paid(): boolean {
    const owed = this.isOwed
    this.isOwed = false
    return owed
  }

  /** An Agent call that fails now leaves the conversation refused with no agent to hand the work to. */
  get isRefusing(): boolean { return this.mode === 'strict' && this.moved >= this.bar }
  get mayRefuse(): boolean { return this.isRefusing && !this.isLifted && !this.starting }

  /** Whether this call is refused; with the rounds used up it goes through, and the refusals end. */
  strike(): boolean {
    if (this.step !== this.struckStep || this.struck >= BATCH) {
      this.rounds++
      this.struckStep = this.step
      this.struck = 0
    }
    this.struck++
    if (this.rounds <= ROUNDS) return true
    this.lift()
    return false
  }

  /** Counts a call, and whether the note is due with it. An acting call raises the bar before it counts. */
  count(chars: number, acts: boolean): boolean {
    this.hasActed ||= acts
    const was = this.moved
    this.moved += Math.min(chars, HANDOFF.each)
    return Math.floor(this.moved / this.bar) !== Math.floor(was / this.bar) && !this.isLifted
  }

  stepped(): void { this.step++ }

  /** A work call of the same message can be checked before the Agent call's spawn begins, so the call counts as a start from its
   *  beginning until that spawn begins or it settles. */
  async holding<T>(isHandOff: boolean, id: string, run: () => Promise<T>): Promise<T> {
    if (!isHandOff) return run()
    this.starting++
    const hold: Hold = { id, release: () => {
      const at = this.holds.indexOf(hold)
      if (at < 0) return
      this.holds.splice(at, 1)
      this.starting--
    } }
    this.holds.push(hold)
    try {
      return await run()
    } finally {
      hold.release()
    }
  }

  /** One spawn, which takes over the hold of the Agent call it carries the id of, or with no id the oldest. An agent that starts
   *  ends the count; one that is refused or fails ends nothing. */
  async spawning<T extends { deny?: string }>(isHandOff: boolean, id: string, run: () => Promise<T>): Promise<T> {
    if (isHandOff) this.starting++
    this.holds.find(hold => (id ? hold.id === id : isHandOff))?.release()
    try {
      const done = await run()
      if (isHandOff && done && done.deny === undefined) this.restart()
      return done
    } finally {
      if (isHandOff) this.starting--
    }
  }

  /** The count as the person's pane shows it. Between turns no refusal is in force, since the next turn counts from 0. */
  gauge(isResting: boolean): Gauge | undefined {
    if (this.mode === 'off') return undefined
    const over = isResting && (this.isLifted || this.moved >= this.bar)
    return { strict: this.mode === 'strict', moved: over ? 0 : this.moved, bar: this.bar, lifted: !over && this.isLifted }
  }
}
