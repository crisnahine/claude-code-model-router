// The count of the main conversation's own tool calls, which under delegation: on brings one note about handing work to agents.
// $ and events never enter it.
import { HANDOFF } from '../core/notes'

export class Counter {
  /** Whether the session gets the note. */
  isOn = false
  private moved = 0 // characters sent and brought back since an agent last started
  private hasActed = false // a call edited a file or ran code, so what was read before it is spent

  get acted(): boolean { return this.hasActed }

  /** A turn began, or an agent started. */
  restart(): void {
    this.moved = 0
    this.hasActed = false
  }

  /** Counts a call, and whether the note is due with it. An acting call raises the bar before it counts. */
  count(chars: number, acts: boolean): boolean {
    this.hasActed ||= acts
    const bar = this.hasActed ? HANDOFF.acted : HANDOFF.after
    const was = this.moved
    this.moved += Math.min(chars, HANDOFF.each)
    return was < bar && this.moved >= bar
  }
}
